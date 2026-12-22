"""Los sonidos con los que te oyes: limpio, crunch y distorsion.

Esto NO lo escucha el analisis. El detector mira la senal seca del cable; lo de
aqui es solo para los oidos del usuario (spec 2026-12-22, «Que hace»).

Cada sonido es una cadena fija, en este orden:

    puerta de ruido -> paso alto -> ganancia -> saturacion -> paso bajo (tono) -> nivel

* La **puerta** calla el soplido del cable entre nota y nota. Con distorsion es
  imprescindible: 32 dB de ganancia convierten el ruido de fondo en un rugido.
* El **paso alto** antes de saturar quita graves que, distorsionados, embarran.
* La **saturacion** es una tangente hiperbolica: comprime suave en vez de
  recortar en seco, y nunca pasa de ±1.

        y = tanh(g · x)

* El **paso bajo** despues quita el chirrido de los armonicos altos que la
  saturacion fabrica; es lo que un altavoz de guitarra hace solo.

Los filtros guardan su estado entre bloques (`zi` de `lfilter`), asi que procesar
un bloque grande o diez pequenos da lo mismo. La puerta no: decide una vez por
bloque.

NADIE LOS HA OIDO. Los numeros de los sonidos salen de lo que suele llevar un
pedal de ese tipo, no de una escucha.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, lfilter, lfilter_zi


@dataclass(frozen=True)
class Sonido:
    """Los ajustes de una cadena. None en un filtro o en la puerta: no hay.

    `nombre` es el de pantalla; va con escape unicode porque los `.py` del nucleo
    no llevan tildes.
    """

    nombre: str
    puerta_dbfs: float | None
    paso_alto_hz: float | None
    ganancia_db: float
    saturacion: bool
    paso_bajo_hz: float | None
    # Lo que se multiplica al final para que los tres sonidos salgan a un volumen
    # parecido: una tanh saturada esta casi siempre cerca de 1, y la limpia no.
    nivel: float


SONIDOS: dict[str, Sonido] = {
    "limpio": Sonido("Limpio", None, None, 0.0, False, None, 1.0),
    "crunch": Sonido("Crunch", -62.0, 80.0, 20.0, True, 4500.0, 0.5),
    "distorsion": Sonido("Distorsi\u00f3n", -56.0, 120.0, 32.0, True, 3200.0, 0.4),
}
SONIDO_POR_DEFECTO = "limpio"

# La puerta abre de golpe (un bloque) y cierra despacio: cortar la cola de una
# nota de un tajo se oye como un fallo. Cuanto baja la ganancia por bloque al
# cerrar; con bloques de 256 a 48 kHz son unos 30 ms hasta el silencio.
PASO_DE_CIERRE = 0.18
# Cuanto por debajo del umbral hay que bajar para cerrar. Sin este margen, una
# nota que se apaga justo en el umbral abre y cierra en cada bloque y tartamudea.
HISTERESIS_DB = 6.0


# Por debajo de esto (-180 dBFS) una muestra es cero. Ver `_Filtro.aplicar`.
UMBRAL_DE_CERO = 1e-9


def _db(valor: float) -> float:
    return 20.0 * np.log10(max(valor, 1e-12))


class _Filtro:
    """Un Butterworth de orden 2 con su estado entre bloques."""

    def __init__(self, frecuencia_hz: float, tipo: str, frecuencia_muestreo: int) -> None:
        self._b, self._a = butter(2, frecuencia_hz, btype=tipo, fs=frecuencia_muestreo)
        self._zi = lfilter_zi(self._b, self._a) * 0.0

    def aplicar(self, x: np.ndarray) -> np.ndarray:
        y, zi = lfilter(self._b, self._a, x, zi=self._zi)
        # La cola de un filtro decae hacia numeros subnormales, que la CPU
        # calcula decenas de veces mas despacio. Por debajo de -180 dB es cero.
        zi[np.abs(zi) < UMBRAL_DE_CERO] = 0.0
        self._zi = zi
        return y


class CadenaDeEfectos:
    """Un sonido con su estado. Una cadena por flujo: el estado no se comparte."""

    def __init__(self, clave: str = SONIDO_POR_DEFECTO, frecuencia_muestreo: int = 48000) -> None:
        if clave not in SONIDOS:
            raise ValueError(
                f"No hay un sonido «{clave}». Los que hay: {', '.join(SONIDOS)}"
            )
        self.clave = clave
        self.sonido = SONIDOS[clave]
        s = self.sonido
        self._paso_alto = (
            _Filtro(s.paso_alto_hz, "highpass", frecuencia_muestreo) if s.paso_alto_hz else None
        )
        self._paso_bajo = (
            _Filtro(s.paso_bajo_hz, "lowpass", frecuencia_muestreo) if s.paso_bajo_hz else None
        )
        self._ganancia = 10.0 ** (s.ganancia_db / 20.0)
        self._puerta = 1.0
        self._puerta_abierta = True

    def _ganancia_de_puerta(self, x: np.ndarray) -> tuple[float, float]:
        """La ganancia de la puerta al empezar y al acabar el bloque."""
        antes = self._puerta
        umbral = self.sonido.puerta_dbfs
        nivel = _db(float(np.sqrt(np.mean(x * x))))
        if nivel >= umbral:
            self._puerta_abierta = True
        elif nivel < umbral - HISTERESIS_DB:
            self._puerta_abierta = False
        self._puerta = 1.0 if self._puerta_abierta else max(0.0, antes - PASO_DE_CIERRE)
        return antes, self._puerta

    def procesar(self, bloque: np.ndarray) -> np.ndarray:
        """Un bloque de muestras en [-1, 1] -> el mismo bloque con el sonido, en float32."""
        x = np.asarray(bloque, dtype=np.float64)
        if x.size == 0:
            return np.zeros(0, dtype=np.float32)
        s = self.sonido
        if s.puerta_dbfs is not None:
            antes, despues = self._ganancia_de_puerta(x)
            if antes == despues:
                if despues == 0.0:
                    x = np.zeros_like(x)
                elif despues != 1.0:
                    x = x * despues
            else:
                # Rampa dentro del bloque: un salto de ganancia es un chasquido.
                x = x * np.linspace(antes, despues, x.size)
        if self._paso_alto is not None:
            x = self._paso_alto.aplicar(x)
        if s.ganancia_db:
            x = x * self._ganancia
        if s.saturacion:
            x = np.tanh(x)
        if self._paso_bajo is not None:
            x = self._paso_bajo.aplicar(x)
        if s.nivel != 1.0:
            x = x * s.nivel
        # El limitador: pase lo que pase arriba, nada sale de la escala.
        x = np.clip(x, -1.0, 1.0)
        x[np.abs(x) < UMBRAL_DE_CERO] = 0.0
        return x.astype(np.float32)
