"""Oirte: lo que entra por el cable, de vuelta por los altavoces y con un sonido.

Son dos piezas:

* `Colchon`, que no sabe nada de audio de verdad: una cola de muestras que se
  llena a golpes de la entrada y se vacia a ritmo de la salida. Existe porque
  entrada y salida son dos dispositivos con DOS RELOJES (el USB del cable y la
  salida del Mac) y nada los sincroniza (spec 2026-12-22, decision 5).
* `Monitor`, que abre un flujo de salida con llamada propia y en cada llamada
  pide lo nuevo a la captura, lo pasa por el colchon y por la cadena de efectos, y
  lo escribe.

La llamada de salida ASIGNA arrays pequenos de numpy, y es una decision (spec,
decision 6): un retraso aqui es un chasquido en lo que se oye; el analisis no
pasa por aqui y no pierde nada.

Lo que esto no sabe es la latencia de verdad, que es lo que decide si sirve. Ver
la spec, «Lo que no se sabe».
"""

from __future__ import annotations

import threading
from typing import Callable

import numpy as np

from nucleo.efectos import SONIDO_POR_DEFECTO
from nucleo.motor import crear_cadena, nombres_de_sonidos

FRECUENCIA_MUESTREO = 48000

# Lo que pide la salida en cada llamada. Mas pequeno es menos latencia y mas
# llamadas; 256 a 48 kHz son 5,3 ms.
BLOQUE_DE_SALIDA = 256

# Lo que el colchon intenta tener dentro: un bloque de entrada (512, 10,7 ms),
# porque la entrada llega a golpes de ese tamano. Con menos, cada golpe que se
# retrasa un poco deja a la salida sin nada.
OBJETIVO_DEL_COLCHON = 512

# Por encima de esto, los relojes han derivado y lo que se oye va cada vez mas
# tarde: se tira lo viejo hasta volver al objetivo.
MAXIMO_DEL_COLCHON = 3 * 512

# Muestras de rampa al volver a sonar tras un silencio o un salto. Un salto de la
# senal es un chasquido; 64 muestras (1,3 ms) lo convierten en un roce.
RAMPA = 64

VOLUMEN_POR_DEFECTO = 0.5

# Lo que devuelve `encender` cuando la entrada no es el cable (spec, decision 2).
MOTIVO_SIN_CABLE = "sin_cable"


class Colchon:
    """Cola de muestras entre una entrada a golpes y una salida regular.

    Tres estados, y cada paso de uno a otro se cuenta:

    * **cebando**: aun no hay bastante; sale silencio hasta tener
      `objetivo + n` (asi la primera llamada no deja el colchon vacio).
    * **sonando**: sale lo mas viejo, en orden.
    * **vaciado** (`subcargas`): la salida pidio mas de lo que habia. Sale lo que
      quedaba, apagandose, y se vuelve a cebar.

    Y aparte, `saltos`: el colchon paso de `maximo` y se tiro lo viejo.
    """

    def __init__(
        self,
        objetivo: int = OBJETIVO_DEL_COLCHON,
        maximo: int = MAXIMO_DEL_COLCHON,
        capacidad: int = 8192,
    ) -> None:
        if not 0 < objetivo < maximo <= capacidad:
            raise ValueError("Hace falta 0 < objetivo < maximo <= capacidad")
        self.objetivo = objetivo
        self.maximo = maximo
        self._datos = np.zeros(capacidad, dtype=np.float32)
        self._pendientes = 0
        self._cebando = True
        self._rampa_pendiente = True
        self.subcargas = 0
        self.saltos = 0

    @property
    def pendientes(self) -> int:
        return self._pendientes

    @property
    def cebando(self) -> bool:
        return self._cebando

    def vaciar(self) -> None:
        """Tira todo y vuelve a cebar: el dispositivo se reabrio, o se encendio."""
        self._pendientes = 0
        self._cebando = True
        self._rampa_pendiente = True

    def meter(self, muestras: np.ndarray) -> None:
        """Anade al final. Si no cabe, se queda lo mas nuevo."""
        n = muestras.size
        if n == 0:
            return
        capacidad = self._datos.size
        if n >= capacidad:
            self._datos[:] = muestras[-capacidad:]
            self._pendientes = capacidad
            return
        sobran = self._pendientes + n - capacidad
        if sobran > 0:
            self._descartar(sobran)
        self._datos[self._pendientes : self._pendientes + n] = muestras
        self._pendientes += n

    def _descartar(self, n: int) -> None:
        resto = self._pendientes - n
        self._datos[:resto] = self._datos[n : self._pendientes]
        self._pendientes = resto

    def sacar(self, n: int) -> np.ndarray:
        """Las `n` muestras que tocan ahora, o silencio. Siempre `n` muestras."""
        salida = np.zeros(n, dtype=np.float32)
        if self._cebando:
            if self._pendientes < self.objetivo + n:
                return salida
            self._cebando = False
        if self._pendientes < n:
            # Se queda corto: lo que haya, apagandose, y a cebar otra vez.
            hay = self._pendientes
            if hay:
                salida[:hay] = self._datos[:hay] * np.linspace(1.0, 0.0, hay)
            self._pendientes = 0
            self._cebando = True
            self._rampa_pendiente = True
            self.subcargas += 1
            return salida
        salida[:] = self._datos[:n]
        self._descartar(n)
        if self._rampa_pendiente:
            r = min(RAMPA, n)
            salida[:r] *= np.linspace(0.0, 1.0, r)
            self._rampa_pendiente = False
        if self._pendientes > self.maximo:
            self._descartar(self._pendientes - self.objetivo)
            self.saltos += 1
            self._rampa_pendiente = True
        return salida


def _abrir_stream_real(**argumentos):
    """Abre un OutputStream de sounddevice con llamada. Aislado para sustituirlo."""
    import sounddevice

    return sounddevice.OutputStream(**argumentos)


Fuente = Callable[[int | None], tuple[np.ndarray | None, int | None]]


class Monitor:
    """El flujo de salida que te devuelve la guitarra.

    `fuente` es `Sesion.leer_desde`: pasandole el total de la vez anterior da lo
    capturado desde entonces, y `(None, None)` si no hay captura abierta.
    `permitido` dice si la entrada es el cable (spec, decision 2); se pregunta en
    cada llamada, asi que cambiar de entrada calla el monitor al momento.
    """

    def __init__(
        self,
        fuente: Fuente,
        permitido: Callable[[], bool],
        abrir_stream: Callable | None = None,
        frecuencia_muestreo: int = FRECUENCIA_MUESTREO,
    ) -> None:
        self._fuente = fuente
        self._permitido = permitido
        self._abrir_stream = abrir_stream or _abrir_stream_real
        self.frecuencia_muestreo = frecuencia_muestreo
        self._candado = threading.Lock()
        self._stream = None
        self._colchon = Colchon()
        self._cadena = crear_cadena(SONIDO_POR_DEFECTO, frecuencia_muestreo)
        self._volumen = VOLUMEN_POR_DEFECTO
        self._total: int | None = None
        self._ultimo_error: str | None = None
        self._callado_por_la_entrada = False

    @property
    def encendido(self) -> bool:
        return self._stream is not None

    def encender(self) -> tuple[bool, str | None]:
        """Abre la salida. Devuelve (exito, motivo si no).

        El motivo es `MOTIVO_SIN_CABLE` o el texto del error de la salida; las
        frases para el usuario las pone el servidor.
        """
        with self._candado:
            if self._stream is not None:
                return True, None
            if not self._permitido():
                return False, MOTIVO_SIN_CABLE
            self._colchon.vaciar()
            self._total = None
            try:
                stream = self._abrir_stream(
                    samplerate=self.frecuencia_muestreo,
                    channels=1,
                    dtype="float32",
                    blocksize=BLOQUE_DE_SALIDA,
                    latency="low",
                    callback=self._llamada,
                )
                stream.start()
            except Exception as error:  # noqa: BLE001 - se cuenta y se devuelve
                self._ultimo_error = str(error)
                return False, str(error)
            self._stream = stream
            self._ultimo_error = None
            return True, None

    def apagar(self) -> None:
        """Cierra la salida. Seguro de llamar varias veces."""
        with self._candado:
            stream, self._stream = self._stream, None
        if stream is None:
            return
        try:
            stream.stop()
            stream.close()
        except Exception as error:  # noqa: BLE001 - apagar no puede fallar hacia fuera
            self._ultimo_error = str(error)

    def elegir_sonido(self, clave: str) -> None:
        """Cambia el sonido. Lanza ValueError si no existe.

        La cadena nueva se construye fuera y se cambia de golpe: la llamada de
        salida ve la vieja o la nueva, nunca una a medias.
        """
        self._cadena = crear_cadena(clave, self.frecuencia_muestreo)

    def ajustar_volumen(self, volumen: float) -> None:
        if not 0.0 <= volumen <= 1.0:
            raise ValueError("El volumen va de 0 a 1")
        self._volumen = float(volumen)

    def _llamada(self, salida, cuadros, tiempo, estado) -> None:
        """La llamada de la salida. Nunca lanza: una excepcion aqui mata el flujo."""
        try:
            salida[:, 0] = self._siguiente(cuadros)
        except Exception as error:  # noqa: BLE001 - silencio y se anota
            self._ultimo_error = str(error)
            salida.fill(0)

    def _siguiente(self, cuadros: int) -> np.ndarray:
        """Las muestras que tocan ahora. Separado de la llamada para probarlo."""
        if not self._permitido():
            self._callado_por_la_entrada = True
            self._colchon.vaciar()
            self._total = None
            return np.zeros(cuadros, dtype=np.float32)
        self._callado_por_la_entrada = False
        muestras, total = self._fuente(self._total)
        if total is None:
            # Sin captura abierta: cuando vuelva, su contador empieza de cero.
            self._colchon.vaciar()
        elif self._total is not None and muestras is not None:
            self._colchon.meter(muestras)
        self._total = total
        bloque = self._colchon.sacar(cuadros)
        return self._cadena.procesar(bloque) * np.float32(self._volumen)

    def estado(self) -> dict:
        latencia_salida = None
        stream = self._stream
        if stream is not None:
            try:
                latencia_salida = round(float(stream.latency) * 1000.0, 1)
            except Exception:  # noqa: BLE001 - un doble sin latencia
                latencia_salida = None
        return {
            "encendido": stream is not None,
            "permitido": bool(self._permitido()),
            "callado_por_la_entrada": self._callado_por_la_entrada,
            "sonido": self._cadena.clave,
            "sonidos": [{"clave": c, "nombre": n} for c, n in nombres_de_sonidos().items()],
            "volumen": self._volumen,
            "colchon_ms": round(self._colchon.objetivo / self.frecuencia_muestreo * 1000, 1),
            "latencia_salida_ms": latencia_salida,
            "subcargas": self._colchon.subcargas,
            "saltos": self._colchon.saltos,
            "error": self._ultimo_error,
        }
