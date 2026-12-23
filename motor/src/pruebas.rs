use super::*;

const FS: f32 = 48_000.0;

fn seno(hz: f32, amplitud: f32, segundos: f32) -> Vec<f32> {
    (0..(segundos * FS) as usize).map(|n| amplitud * (TAU * hz * n as f32 / FS).sin()).collect()
}

/// Amplitud de una frecuencia concreta, con ventana de Hann.
fn tono(x: &[f32], hz: f32) -> f32 {
    let n = x.len() as f64;
    let (mut re, mut im) = (0.0f64, 0.0f64);
    for (i, y) in x.iter().enumerate() {
        let i = i as f64;
        let v = 0.5 - 0.5 * (std::f64::consts::TAU * i / n).cos();
        let f = std::f64::consts::TAU * hz as f64 * i / FS as f64;
        re += *y as f64 * v * f.cos();
        im += *y as f64 * v * f.sin();
    }
    (4.0 * (re * re + im * im).sqrt() / n) as f32
}

fn pico(x: &[f32]) -> f32 {
    x.iter().fold(0.0, |m, y| m.max(y.abs()))
}

#[test]
fn nada_sale_de_la_escala_ni_con_entradas_absurdas() {
    for ajustes in SONIDOS {
        let mut ampli = Ampli::nuevo(ajustes, FS);
        let mut x = seno(110.0, 6.0, 1.0);
        x[1000] = f32::NAN;
        x[2000] = f32::INFINITY;
        ampli.procesar(&mut x);
        assert!(x.iter().all(|y| y.is_finite() && y.abs() <= 1.0));
        assert!(pico(&x[40_000..]) > 0.05, "despues de un NaN tiene que seguir sonando");
    }
}

#[test]
fn el_sobremuestreo_quita_las_notas_falsas() {
    // Un tono de 5 kHz solo tiene armonicos en multiplos de 5 kHz. Todo lo demas que
    // aparezca es reflejo. Se mira la PEOR frecuencia audible, no una elegida.
    let x = seno(5_000.0, 0.9, 0.5);
    let ganancia = db(30.0);
    let directa: Vec<f32> = x.iter().map(|y| (y * ganancia).tanh()).collect();
    let mut valvula = Valvula::nueva(ganancia, 0.0);
    let cuidada: Vec<f32> = x.iter().map(|y| valvula.paso(*y)).collect();
    let peor = |y: &[f32]| {
        (1..=18).filter(|k| k % 5 != 0).map(|k| tono(&y[4800..], k as f32 * 1000.0)).fold(0.0, f32::max)
    };
    let (antes, despues) = (peor(&directa), peor(&cuidada));
    let mejora_db = 20.0 * (antes / despues.max(1e-9)).log10();
    println!("peor nota falsa: {antes:.4} -> {despues:.5} ({mejora_db:.1} dB menos)");
    assert!(antes > 0.05);
    assert!(mejora_db > 30.0, "solo {mejora_db} dB");
}

#[test]
fn da_lo_mismo_cortar_en_bloques_grandes_o_pequenos() {
    for ajustes in SONIDOS {
        let mut grandes = seno(196.0, 0.3, 0.5);
        let mut pequenos = grandes.clone();
        Ampli::nuevo(ajustes, FS).procesar(&mut grandes);
        let mut otro = Ampli::nuevo(ajustes, FS);
        pequenos.chunks_mut(37).for_each(|b| otro.procesar(b));
        assert_eq!(grandes, pequenos);
    }
}

#[test]
fn la_puerta_calla_el_soplido_y_la_cola_se_apaga() {
    for ajustes in SONIDOS {
        let mut ampli = Ampli::nuevo(ajustes, FS);
        let mut soplido = seno(3_000.0, db(-95.0), 1.0);
        ampli.procesar(&mut soplido);
        assert!(pico(&soplido) < db(-90.0));
        ampli.procesar(&mut seno(220.0, 0.4, 0.5));
        let mut silencio = vec![0.0; (FS * 12.0) as usize];
        ampli.procesar(&mut silencio);
        assert!(pico(&silencio[(FS * 11.0) as usize..]) < db(-80.0), "la cola no se apaga");
    }
}

#[test]
fn el_eco_repite_a_su_tiempo() {
    let ajustes = Ajustes { sala_mezcla: 0.0, ..SONIDOS[2] };
    let mut ampli = Ampli::nuevo(ajustes, FS);
    let mut x = seno(440.0, 0.5, 0.05);
    x.resize(FS as usize, 0.0);
    ampli.procesar(&mut x);
    let en = |ms: f32| (ms / 1000.0 * FS) as usize;
    let hueco = pico(&x[en(330.0)..en(370.0)]);
    let repeticion = pico(&x[en(385.0)..en(430.0)]);
    assert!(repeticion > 0.03 && repeticion > hueco * 5.0, "{repeticion} contra {hueco}");
}

#[test]
fn la_sala_dura_mas_en_ambiente_que_en_crunch() {
    let cola = |ajustes: Ajustes| {
        let mut sala = Sala::nueva(ajustes.sala_s, FS);
        let y: Vec<f32> = (0..FS as usize * 2).map(|n| sala.paso(if n == 0 { 1.0 } else { 0.0 })).collect();
        pico(&y[(FS * 1.5) as usize..])
    };
    assert!(cola(SONIDOS[3]) > cola(SONIDOS[1]) * 10.0);
}
