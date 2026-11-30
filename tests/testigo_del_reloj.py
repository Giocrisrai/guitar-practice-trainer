"""Un testigo de si la maquina sostuvo el tiempo real mientras corria una prueba.

Las pruebas que pagan reloj de pared solo dicen algo del programa si el equipo
despierta a los hilos a tiempo. En un runner compartido a veces no lo hace, y
entonces lo que se pierde lo pierde el reloj y no el programa.

El testigo es un hilo que pide dormir 10 ms y apunta cuanto se pasa, SIN tocar
nada del programa: no juzga el resultado de la prueba, juzga el equipo. Por eso
no es «reintentar hasta que salga verde»: una pasada que sale mal con el testigo
tranquilo es un fallo y se ve.

LO QUE NO DISTINGUE: un hilo del propio programa que acaparase el interprete
tambien lo haria saltar. El salto queda escrito en el informe (`-rs`).
"""

import threading
import time

PASO_S = 0.010

# Por encima de esto el equipo no sostuvo el tiempo real. MEDIDO, 24 pasadas de cada
# tipo con el equipo en reposo y con 16 y 24 procesos disputandole la CPU. Son DOS
# porque las pruebas aguantan distinto:
#
# * La sesion completa solo perdio notas con esperas de 118 ms o mas, y a 105 las
#   reporto todas. Con 40 se saltaba en un equipo apenas cargado (esperas de 40 a
#   85 ms): una prueba que casi nunca corre no vigila nada.
# * El fondo se salio de su cota con 50 o mas.
RETRASO_MAXIMO_DE_LA_SESION_MS = 100.0
RETRASO_MAXIMO_DEL_FONDO_MS = 40.0


class TestigoDelReloj:
    """Con `with`: al salir, `peor_retraso_ms` es lo mas que se paso una espera."""

    __test__ = False  # que pytest no lo tome por una clase de pruebas

    def __init__(self) -> None:
        self.peor_retraso_ms = 0.0
        self._parar = threading.Event()
        self._hilo = threading.Thread(target=self._mirar, daemon=True)

    def __enter__(self) -> "TestigoDelReloj":
        self._hilo.start()
        return self

    def __exit__(self, *_) -> None:
        self._parar.set()
        self._hilo.join(timeout=1.0)

    def sostuvo(self, retraso_maximo_ms: float) -> bool:
        return self.peor_retraso_ms <= retraso_maximo_ms

    def _mirar(self) -> None:
        antes = time.monotonic()
        while not self._parar.wait(PASO_S):
            ahora = time.monotonic()
            retraso_ms = 1000.0 * (ahora - antes - PASO_S)
            self.peor_retraso_ms = max(self.peor_retraso_ms, retraso_ms)
            antes = ahora
