//! Un amplificador de guitarra en tiempo real, sin dependencias.
//!
//! Orden de la cadena:
//!
//! ```text
//! puerta -> paso alto -> [x8: ganancia -> valvula] -> tono -> caja -> eco -> reverberacion -> limitador
//! ```
//!
//! Por que existe si ya hay una cadena en Python (`nucleo/efectos.py`): no es por
//! velocidad, que alli sobra. Es por lo que numpy no sabe hacer bloque a bloque: la
//! saturacion con sobremuestreo y los efectos con realimentacion, que necesitan la
//! muestra anterior para calcular la siguiente.
//!
//! Regla del hilo de audio: `procesar` no reserva memoria, no espera y no entra en
//! panico. Todo lo que hace falta se reserva en `Ampli::nuevo`.

mod ffi;

use std::f32::consts::{PI, TAU};

const SOBREMUESTREO: usize = 8;
/// Coeficientes del filtro de sobremuestreo, 16 por fase.
const TOMAS: usize = 16 * SOBREMUESTREO;
const CERO: f32 = 1e-15;

#[derive(Clone, Copy)]
pub struct Ajustes {
    /// Nivel por debajo del cual se cierra la puerta, en dBFS.
    pub puerta_dbfs: f32,
    pub paso_alto_hz: f32,
    pub ganancia_db: f32,
    /// Asimetria de la valvula: fabrica armonicos pares, que suenan calidos.
    pub asimetria: f32,
    pub graves_db: f32,
    pub medios_db: f32,
    pub agudos_db: f32,
    pub eco_ms: f32,
    pub eco_mezcla: f32,
    pub eco_repeticion: f32,
    pub sala_mezcla: f32,
    /// Lo que tarda la sala en caer 60 dB, en segundos.
    pub sala_s: f32,
    pub nivel: f32,
}

/// Los sonidos, en el mismo orden que `SONIDOS_DEL_MOTOR` en `nucleo/motor.py`.
pub const SONIDOS: [Ajustes; 4] = [
    // Ampli limpio
    Ajustes {
        puerta_dbfs: -78.0, paso_alto_hz: 60.0, ganancia_db: 6.0, asimetria: 0.10,
        graves_db: 1.0, medios_db: -2.0, agudos_db: 3.0,
        eco_ms: 0.0, eco_mezcla: 0.0, eco_repeticion: 0.0, sala_mezcla: 0.14, sala_s: 1.1, nivel: 1.1,
    },
    // Ampli crunch
    Ajustes {
        puerta_dbfs: -66.0, paso_alto_hz: 90.0, ganancia_db: 24.0, asimetria: 0.18,
        graves_db: 1.0, medios_db: 2.0, agudos_db: 2.0,
        eco_ms: 0.0, eco_mezcla: 0.0, eco_repeticion: 0.0, sala_mezcla: 0.10, sala_s: 0.9, nivel: 0.42,
    },
    // Solista
    Ajustes {
        puerta_dbfs: -58.0, paso_alto_hz: 130.0, ganancia_db: 36.0, asimetria: 0.12,
        graves_db: 2.0, medios_db: 4.0, agudos_db: 1.0,
        eco_ms: 380.0, eco_mezcla: 0.24, eco_repeticion: 0.35, sala_mezcla: 0.14, sala_s: 1.6, nivel: 0.34,
    },
    // Ambiente
    Ajustes {
        puerta_dbfs: -80.0, paso_alto_hz: 80.0, ganancia_db: 4.0, asimetria: 0.05,
        graves_db: 0.0, medios_db: -3.0, agudos_db: 4.0,
        eco_ms: 460.0, eco_mezcla: 0.32, eco_repeticion: 0.48, sala_mezcla: 0.42, sala_s: 3.8, nivel: 1.0,
    },
];

fn db(valor: f32) -> f32 {
    10f32.powf(valor / 20.0)
}

/// Filtro de segundo orden (formulas de R. Bristow-Johnson), forma directa II traspuesta.
struct Biquad {
    b: [f32; 3],
    a: [f32; 2],
    z: [f32; 2],
}

enum Tipo {
    PasoBajo,
    PasoAlto,
    Campana(f32),
    EstanteAgudo(f32),
    EstanteGrave(f32),
}

impl Biquad {
    fn nuevo(tipo: Tipo, hz: f32, q: f32, fs: f32) -> Self {
        let w = TAU * hz.min(fs * 0.45) / fs;
        let (s, c) = w.sin_cos();
        let alfa = s / (2.0 * q);
        let (b, a) = match tipo {
            Tipo::PasoBajo => ([(1.0 - c) / 2.0, 1.0 - c, (1.0 - c) / 2.0], [1.0 + alfa, -2.0 * c, 1.0 - alfa]),
            Tipo::PasoAlto => ([(1.0 + c) / 2.0, -1.0 - c, (1.0 + c) / 2.0], [1.0 + alfa, -2.0 * c, 1.0 - alfa]),
            Tipo::Campana(g) => {
                let m = 10f32.powf(g / 40.0);
                ([1.0 + alfa * m, -2.0 * c, 1.0 - alfa * m], [1.0 + alfa / m, -2.0 * c, 1.0 - alfa / m])
            }
            Tipo::EstanteAgudo(g) => {
                let m = 10f32.powf(g / 40.0);
                let r = 2.0 * m.sqrt() * alfa;
                (
                    [m * ((m + 1.0) + (m - 1.0) * c + r), -2.0 * m * ((m - 1.0) + (m + 1.0) * c), m * ((m + 1.0) + (m - 1.0) * c - r)],
                    [(m + 1.0) - (m - 1.0) * c + r, 2.0 * ((m - 1.0) - (m + 1.0) * c), (m + 1.0) - (m - 1.0) * c - r],
                )
            }
            Tipo::EstanteGrave(g) => {
                let m = 10f32.powf(g / 40.0);
                let r = 2.0 * m.sqrt() * alfa;
                (
                    [m * ((m + 1.0) - (m - 1.0) * c + r), 2.0 * m * ((m - 1.0) - (m + 1.0) * c), m * ((m + 1.0) - (m - 1.0) * c - r)],
                    [(m + 1.0) + (m - 1.0) * c + r, -2.0 * ((m - 1.0) + (m + 1.0) * c), (m + 1.0) + (m - 1.0) * c - r],
                )
            }
        };
        Biquad { b: [b[0] / a[0], b[1] / a[0], b[2] / a[0]], a: [a[1] / a[0], a[2] / a[0]], z: [0.0; 2] }
    }

    fn paso(&mut self, x: f32) -> f32 {
        let y = self.b[0] * x + self.z[0];
        self.z[0] = limpio(self.b[1] * x - self.a[0] * y + self.z[1]);
        self.z[1] = limpio(self.b[2] * x - self.a[1] * y);
        y
    }
}

/// Los numeros subnormales cuestan decenas de veces mas: por debajo de -300 dB es cero.
fn limpio(x: f32) -> f32 {
    if x.abs() < CERO { 0.0 } else { x }
}

/// Satura a ocho veces la frecuencia de muestreo.
///
/// Saturar fabrica armonicos sin limite; los que pasan de la mitad de la frecuencia
/// de muestreo vuelven reflejados como notas que nadie toco (aliasing). Calculando a
/// x8 y filtrando antes de volver, casi todos se quitan.
struct Valvula {
    filtro: [f32; TOMAS],
    entrada: [f32; TOMAS / SOBREMUESTREO],
    salida: [f32; TOMAS],
    ganancia: f32,
    sesgo: f32,
    centro: f32,
}

impl Valvula {
    fn nueva(ganancia: f32, sesgo: f32) -> Self {
        let mut filtro = [0.0; TOMAS];
        let medio = (TOMAS - 1) as f32 / 2.0;
        // Seno cardinal con ventana de Blackman, corte algo por debajo de fs/2.
        let corte = 0.42 / SOBREMUESTREO as f32;
        for (n, h) in filtro.iter_mut().enumerate() {
            let t = n as f32 - medio;
            let u = n as f32 / (TOMAS - 1) as f32;
            let ventana = 0.42 - 0.5 * (TAU * u).cos() + 0.08 * (2.0 * TAU * u).cos();
            *h = (TAU * corte * t).sin() / (PI * t) * ventana;
        }
        let suma: f32 = filtro.iter().sum();
        filtro.iter_mut().for_each(|h| *h /= suma);
        Valvula { filtro, entrada: [0.0; TOMAS / SOBREMUESTREO], salida: [0.0; TOMAS], ganancia, sesgo, centro: sesgo.tanh() }
    }

    fn paso(&mut self, x: f32) -> f32 {
        self.entrada.copy_within(0..TOMAS / SOBREMUESTREO - 1, 1);
        self.entrada[0] = x;
        self.salida.copy_within(0..TOMAS - SOBREMUESTREO, SOBREMUESTREO);
        for fase in 0..SOBREMUESTREO {
            let mut interpolada = 0.0;
            for (k, muestra) in self.entrada.iter().enumerate() {
                interpolada += muestra * self.filtro[k * SOBREMUESTREO + fase];
            }
            interpolada *= SOBREMUESTREO as f32;
            // La mas nueva va al principio: la ultima fase es la ultima en el tiempo.
            self.salida[SOBREMUESTREO - 1 - fase] =
                (interpolada * self.ganancia + self.sesgo).tanh() - self.centro;
        }
        self.salida.iter().zip(&self.filtro).map(|(y, h)| y * h).sum()
    }
}

struct Retardo {
    datos: Vec<f32>,
    i: usize,
}

impl Retardo {
    fn nuevo(muestras: usize) -> Self {
        Retardo { datos: vec![0.0; muestras.max(1)], i: 0 }
    }
    fn leer(&self) -> f32 {
        self.datos[self.i]
    }
    fn escribir(&mut self, x: f32) {
        self.datos[self.i] = limpio(x);
        self.i += 1;
        if self.i == self.datos.len() {
            self.i = 0;
        }
    }
}

/// Reverberacion: ocho retardos que se alimentan entre si (matriz de Hadamard).
///
/// La matriz conserva la energia, asi que quien decide cuanto dura la sala es solo
/// la ganancia de cada linea, y el sistema no puede dispararse.
struct Sala {
    lineas: Vec<Retardo>,
    ganancias: [f32; 8],
    sordina: [f32; 8],
}

impl Sala {
    fn nueva(segundos: f32, fs: f32) -> Self {
        const MS: [f32; 8] = [29.7, 34.3, 39.1, 43.7, 50.3, 56.9, 62.3, 71.9];
        let mut ganancias = [0.0; 8];
        let lineas = MS
            .iter()
            .enumerate()
            .map(|(i, ms)| {
                ganancias[i] = 10f32.powf(-3.0 * (ms / 1000.0) / segundos);
                Retardo::nuevo((ms / 1000.0 * fs) as usize)
            })
            .collect();
        Sala { lineas, ganancias, sordina: [0.0; 8] }
    }

    fn paso(&mut self, x: f32) -> f32 {
        let mut v = [0.0f32; 8];
        for i in 0..8 {
            // Los agudos se apagan antes que los graves, como en una sala de verdad.
            self.sordina[i] = limpio(self.sordina[i] + 0.55 * (self.lineas[i].leer() - self.sordina[i]));
            v[i] = self.sordina[i] * self.ganancias[i];
        }
        let salida = v.iter().enumerate().map(|(i, y)| if i % 2 == 0 { *y } else { -*y }).sum::<f32>() * 0.35;
        for paso in [1, 2, 4] {
            for i in 0..8 {
                if i & paso == 0 {
                    let (a, b) = (v[i], v[i + paso]);
                    v[i] = a + b;
                    v[i + paso] = a - b;
                }
            }
        }
        for (linea, y) in self.lineas.iter_mut().zip(v) {
            linea.escribir(y * 0.353_553_4 + x * 0.5);
        }
        salida
    }
}

pub struct Ampli {
    ajustes: Ajustes,
    envolvente: f32,
    caida: f32,
    umbral: f32,
    puerta: f32,
    abierta: bool,
    paso_alto: Biquad,
    valvula: Valvula,
    tono: [Biquad; 3],
    caja: [Biquad; 5],
    eco: Retardo,
    sordina_eco: f32,
    sala: Sala,
    limitador: f32,
}

impl Ampli {
    pub fn nuevo(ajustes: Ajustes, fs: f32) -> Self {
        use Tipo::*;
        Ampli {
            ajustes,
            envolvente: 0.0,
            caida: (-1.0 / (0.030 * fs)).exp(),
            umbral: db(ajustes.puerta_dbfs),
            puerta: 0.0,
            abierta: false,
            paso_alto: Biquad::nuevo(PasoAlto, ajustes.paso_alto_hz, 0.707, fs),
            valvula: Valvula::nueva(db(ajustes.ganancia_db), ajustes.asimetria),
            tono: [
                Biquad::nuevo(EstanteGrave(ajustes.graves_db), 150.0, 0.707, fs),
                Biquad::nuevo(Campana(ajustes.medios_db), 700.0, 0.8, fs),
                Biquad::nuevo(EstanteAgudo(ajustes.agudos_db), 2200.0, 0.707, fs),
            ],
            // Un altavoz de guitarra de 12 pulgadas: corta por abajo, empuja el cuerpo
            // y la presencia, y cae en picado por encima de 5 kHz. El paso alto quita
            // ademas la componente continua que deja la asimetria de la valvula.
            caja: [
                Biquad::nuevo(PasoAlto, 75.0, 0.8, fs),
                Biquad::nuevo(Campana(3.0), 115.0, 1.2, fs),
                Biquad::nuevo(Campana(4.0), 2600.0, 1.1, fs),
                Biquad::nuevo(PasoBajo, 5000.0, 0.54, fs),
                Biquad::nuevo(PasoBajo, 5000.0, 1.31, fs),
            ],
            eco: Retardo::nuevo((ajustes.eco_ms / 1000.0 * fs) as usize),
            sordina_eco: 0.0,
            sala: Sala::nueva(ajustes.sala_s, fs),
            limitador: 1.0,
        }
    }

    fn paso(&mut self, cruda: f32) -> f32 {
        // Una muestra que no es un numero envenenaria todos los retardos para siempre.
        let x = if cruda.is_finite() { cruda.clamp(-8.0, 8.0) } else { 0.0 };

        self.envolvente = limpio(x.abs().max(self.envolvente * self.caida));
        if self.envolvente >= self.umbral {
            self.abierta = true;
        } else if self.envolvente < self.umbral * 0.5 {
            self.abierta = false;
        }
        // Abre en 1 ms y cierra en unos 60: un corte seco se oye como un fallo.
        let (meta, paso) = if self.abierta { (1.0, 0.02) } else { (0.0, 0.0006) };
        self.puerta += (meta - self.puerta) * paso;

        let mut y = self.paso_alto.paso(x * self.puerta);
        y = self.valvula.paso(y);
        for filtro in self.tono.iter_mut().chain(self.caja.iter_mut()) {
            y = filtro.paso(y);
        }
        y *= self.ajustes.nivel;

        if self.ajustes.eco_mezcla > 0.0 {
            // Cada repeticion pierde agudos, como en un eco de cinta.
            self.sordina_eco = limpio(self.sordina_eco + 0.35 * (self.eco.leer() - self.sordina_eco));
            self.eco.escribir(y + self.sordina_eco * self.ajustes.eco_repeticion);
            y += self.sordina_eco * self.ajustes.eco_mezcla;
        }
        y += self.sala.paso(y) * self.ajustes.sala_mezcla;

        // El limitador baja al instante y se recupera despacio: nada pasa de 0,98.
        let pico = y.abs() * self.limitador;
        if pico > 0.98 {
            self.limitador = 0.98 / y.abs();
        } else {
            self.limitador += (1.0 - self.limitador) * 0.0002;
        }
        (y * self.limitador).clamp(-1.0, 1.0)
    }

    pub fn procesar(&mut self, bloque: &mut [f32]) {
        for muestra in bloque {
            *muestra = self.paso(*muestra);
        }
    }
}

#[cfg(test)]
mod pruebas;
