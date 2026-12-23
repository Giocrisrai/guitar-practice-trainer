"""El amplificador en Rust, si esta compilado.

Es OPCIONAL a proposito: quien no tenga Rust instala y usa todo lo demas igual, con
los tres sonidos de `nucleo/efectos.py`. Con el motor compilado aparecen cuatro mas:

    cargo build --release --manifest-path motor/Cargo.toml

Se llama por `ctypes.PyDLL`, que NO suelta el GIL, y es a proposito. Con `CDLL` lo
soltaria durante el bloque (una fraccion de milisegundo) y despues tendria que esperar
a que otro hilo se lo devolviera, hasta 5 ms: medido con un hilo ocupado, 6,3 ms por
bloque de 5,3 ms, es decir, sonido cortado siempre.
"""

from __future__ import annotations

import ctypes
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

VERSION = 1

# Clave y nombre de pantalla, en el mismo orden que `SONIDOS` en `motor/src/lib.rs`.
SONIDOS_DEL_MOTOR: dict[str, str] = {
    "ampli_limpio": "Ampli limpio",
    "ampli_crunch": "Ampli crunch",
    "solista": "Solista (con eco)",
    "ambiente": "Ambiente",
}

_ARCHIVO = {"darwin": "libmotor.dylib", "win32": "motor.dll"}.get(sys.platform, "libmotor.so")
RUTA = Path(__file__).resolve().parents[1] / "motor" / "target" / "release" / _ARCHIVO


@lru_cache(maxsize=1)
def biblioteca() -> ctypes.PyDLL | None:
    """La biblioteca cargada, o None si no esta compilada o es de otra version."""
    try:
        motor = ctypes.PyDLL(str(RUTA))
        motor.motor_version.restype = ctypes.c_uint32
        if motor.motor_version() != VERSION:
            return None
        motor.motor_crear.argtypes = [ctypes.c_uint32, ctypes.c_float]
        motor.motor_crear.restype = ctypes.c_void_p
        motor.motor_procesar.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
        motor.motor_procesar.restype = ctypes.c_int32
        motor.motor_destruir.argtypes = [ctypes.c_void_p]
        motor.motor_destruir.restype = None
    except (OSError, AttributeError):
        return None
    return motor


class CadenaDelMotor:
    """Un sonido del motor con su estado. Misma forma que `CadenaDeEfectos`.

    Una cadena por flujo: no se puede llamar a `procesar` desde dos hilos a la vez.
    """

    def __init__(self, clave: str, frecuencia_muestreo: int = 48000) -> None:
        # Antes de nada que pueda lanzar: `__del__` corre tambien si esto falla.
        self._ampli = None
        self._motor = biblioteca()
        if self._motor is None:
            raise RuntimeError("El motor de sonido no esta compilado (ver nucleo/motor.py)")
        if clave not in SONIDOS_DEL_MOTOR:
            raise ValueError(f"El motor no tiene un sonido \u00ab{clave}\u00bb")
        self.clave = clave
        self._ampli = self._motor.motor_crear(
            list(SONIDOS_DEL_MOTOR).index(clave), float(frecuencia_muestreo)
        )
        if not self._ampli:
            raise ValueError(f"El motor no admite {frecuencia_muestreo} Hz")

    def procesar(self, bloque: np.ndarray) -> np.ndarray:
        """Un bloque de muestras -> uno nuevo con el sonido, en float32."""
        salida = np.array(bloque, dtype=np.float32, order="C").reshape(-1)
        if self._motor.motor_procesar(self._ampli, salida.ctypes.data, salida.size) != 0:
            raise RuntimeError("El motor de sonido no pudo procesar el bloque")
        return salida

    def __del__(self) -> None:
        if self._ampli:
            self._motor.motor_destruir(self._ampli)
            self._ampli = None


def nombres_de_sonidos() -> dict[str, str]:
    """Todos los sonidos que se pueden elegir en esta maquina: clave -> nombre."""
    from nucleo.efectos import SONIDOS

    basicos = {clave: sonido.nombre for clave, sonido in SONIDOS.items()}
    return basicos if biblioteca() is None else basicos | SONIDOS_DEL_MOTOR


def crear_cadena(clave: str, frecuencia_muestreo: int = 48000):
    """La cadena de un sonido, sea de Python o del motor. ValueError si no existe."""
    from nucleo.efectos import CadenaDeEfectos

    if clave in SONIDOS_DEL_MOTOR and biblioteca() is not None:
        return CadenaDelMotor(clave, frecuencia_muestreo)
    return CadenaDeEfectos(clave, frecuencia_muestreo)
