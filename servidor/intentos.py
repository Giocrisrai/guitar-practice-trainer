"""Guarda en disco los ejercicios terminados, para que sobrevivan al servidor.

La etapa 4g apuntaba en memoria cada ejercicio terminado y el informe listaba
las veces anteriores; al cerrar el servidor se perdían. Esto las escribe en
`intentos.json`, al lado del historial de pasadas, y las vuelve a leer al
arrancar.

Sigue el patrón de `servidor/historial.py` y por la misma razón: el intento se
apunta en el hilo de análisis, que no puede escribir un archivo, así que el aviso
solo **encola** y escribe un hilo demonio aparte. La cola no tiene tope: entra un
registro de cien bytes por ejercicio terminado.

Es un archivo aparte y no una sección de `historial.json` porque aquel tiene su
formato, su versión y su recorte por antigüedad, pensados para pasadas del
carril; meter aquí otra cosa obligaría a tocar un lector que hoy aparta como
roto lo que no entiende.
"""

import json
import logging
import os
import queue
import threading
import time
from pathlib import Path

_registro = logging.getLogger(__name__)

NOMBRE_DEL_ARCHIVO = "intentos.json"
VERSION = 1

# Cuántos intentos conserva el archivo, contando todos los ejercicios. Es un tope
# para que no crezca sin fin, no un número pensado: a veinte ejercicios al día es
# casi un año.
MAXIMO_EN_DISCO = 5000

ESPERA_AL_PARAR_S = 2.0

# Lo que tiene que traer un intento para que el informe sepa pintarlo. Hay dos
# formas, porque hay dos informes: el de notas y el de cambios de acorde. Las
# distingue traer `acordes`.
_CAMPOS_DE_NOTAS = {
    "ejercicio": str,
    "tempo": int,
    "notas": int,
    "aciertos_a_la_primera": int,
    "fallos": int,
    "con_ayuda": int,
}
_CAMPOS_DE_CAMBIOS = {
    "ejercicio": str,
    "tempo": int,
    "acordes": int,
    "logrados": int,
    "a_la_primera": int,
}


def _es_intento(dato: object) -> bool:
    """Si un elemento del archivo tiene la forma de un intento.

    `cuando` es opcional: es la fecha, y un intento sin ella se sigue pudiendo
    listar. `bool` se rechaza donde va un entero aunque Python lo acepte.
    """
    if not isinstance(dato, dict):
        return False
    de_cambios = "acordes" in dato
    for campo, tipo in (_CAMPOS_DE_CAMBIOS if de_cambios else _CAMPOS_DE_NOTAS).items():
        valor = dato.get(campo)
        if not isinstance(valor, tipo) or isinstance(valor, bool):
            return False
    if de_cambios:
        # None es «no se midio ningun cambio»; si trae algo, es un numero.
        medio = dato.get("tiempo_medio_de_cambio_s")
        if medio is not None and (isinstance(medio, bool) or not isinstance(medio, (int, float))):
            return False
    return dato.get("cuando") is None or isinstance(dato["cuando"], str)


def cargar_intentos(ruta: Path) -> list[dict]:
    """Los intentos guardados, del más antiguo al más reciente.

    Un archivo que no existe es el primer día: lista vacía. Uno que no se
    entiende NO se borra: se aparta como `.roto` y se empieza de nuevo, igual que
    el historial de pasadas. Un elemento suelto con mala forma se salta sin
    tirar los demás.
    """
    if not ruta.exists():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(datos, dict) or datos.get("version") != VERSION:
            raise ValueError("formato o version desconocidos")
        intentos = datos["intentos"]
        if not isinstance(intentos, list):
            raise TypeError("'intentos' no es una lista")
    except (ValueError, KeyError, TypeError, OSError) as error:
        apartado = ruta.with_name(ruta.name + ".roto")
        try:
            os.replace(ruta, apartado)
            _registro.error(
                "No se entiende %s (%s). Se aparta como %s.", ruta, error, apartado.name
            )
        except OSError as fallo:
            _registro.error("No se entiende %s ni se pudo apartar: %s", ruta, fallo)
        return []
    return [dict(i) for i in intentos if _es_intento(i)]


def guardar_intentos(intentos: list[dict], ruta: Path) -> None:
    """Escribe el archivo ENTERO o no escribe nada (temporal y `os.replace`).

    Indentado, para que se entienda abriéndolo sin el programa.
    """
    datos = {"version": VERSION, "intentos": intentos[-MAXIMO_EN_DISCO:]}
    temporal = ruta.with_name(ruta.name + ".parcial")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)


class EscritorDeIntentos:
    """Recibe intentos terminados y los guarda en disco desde su propio hilo."""

    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta
        self._cola: queue.Queue[dict | None] = queue.Queue()
        self._hilo: threading.Thread | None = None
        self._fallo_anunciado = False

    def guardados(self) -> list[dict]:
        """Lo que hay en disco. Se lee al arrancar, antes de que haya audio."""
        return cargar_intentos(self.ruta)

    def anotar(self, intento: dict) -> None:
        """Encola y vuelve. Es lo único que se llama desde el hilo de análisis."""
        self._cola.put(dict(intento))

    def arrancar(self) -> None:
        """Pone en marcha el hilo que escribe. Seguro de llamar varias veces."""
        if self._hilo is not None and self._hilo.is_alive():
            return
        self._hilo = threading.Thread(target=self._trabajar, name="intentos", daemon=True)
        self._hilo.start()

    def detener(self) -> None:
        """Pide al hilo que acabe lo encolado y se vaya. Seguro de repetir."""
        hilo = self._hilo
        if hilo is None:
            return
        self._cola.put(None)
        hilo.join(timeout=ESPERA_AL_PARAR_S)
        self._hilo = None

    def vaciar(self, plazo_s: float = ESPERA_AL_PARAR_S) -> bool:
        """Espera a que lo encolado esté escrito. La usan las pruebas."""
        limite = time.monotonic() + plazo_s
        while self._cola.unfinished_tasks and time.monotonic() < limite:
            time.sleep(0.005)
        return self._cola.unfinished_tasks == 0

    def _trabajar(self) -> None:
        """Lee la cola y escribe. Una excepción no mata el hilo."""
        while True:
            pendiente = self._cola.get()
            try:
                if pendiente is None:
                    return
                # Se relee en cada intento: una edición a mano del archivo entre
                # dos ejercicios no se pierde, y no hay dos versiones de la verdad.
                guardar_intentos([*cargar_intentos(self.ruta), pendiente], self.ruta)
            except Exception as error:  # noqa: BLE001 - se registra y se sigue
                self._anunciar_una_vez(error)
            finally:
                self._cola.task_done()

    def _anunciar_una_vez(self, error: Exception) -> None:
        """Un fallo de disco se dice UNA vez, no una por ejercicio."""
        if self._fallo_anunciado:
            return
        self._fallo_anunciado = True
        _registro.error(
            "No se pudieron guardar los intentos en %s: %s: %s. El ejercicio sigue.",
            self.ruta,
            type(error).__name__,
            error,
        )
