"""El motor en Rust desde Python, y que sin el todo siga funcionando."""

import ctypes
import threading

import numpy as np
import pytest

from nucleo import motor
from nucleo.efectos import SONIDOS
from nucleo.monitor import Monitor

compilado = pytest.mark.skipif(
    motor.biblioteca() is None,
    reason="motor sin compilar: cargo build --release --manifest-path motor/Cargo.toml",
)
FS = 48000


def nota(segundos: float = 0.5, amplitud: float = 0.3) -> np.ndarray:
    t = np.arange(int(segundos * FS)) / FS
    return (amplitud * np.sin(2 * np.pi * 196 * t)).astype(np.float32)


def test_sin_compilar_quedan_los_sonidos_de_python(monkeypatch):
    monkeypatch.setattr(motor, "biblioteca", lambda: None)
    assert list(motor.nombres_de_sonidos()) == list(SONIDOS)
    assert motor.crear_cadena("crunch").clave == "crunch"
    with pytest.raises(ValueError):
        motor.crear_cadena("solista")
    with pytest.raises(RuntimeError, match="compilado"):
        motor.CadenaDelMotor("solista")


@compilado
def test_hay_tantos_sonidos_en_rust_como_en_python():
    # El orden es el contrato entre los dos lados: uno de mas en Rust seria inalcanzable.
    n = len(motor.SONIDOS_DEL_MOTOR)
    lib = motor.biblioteca()
    ultimo = lib.motor_crear(n - 1, FS)
    assert ultimo
    lib.motor_destruir(ultimo)
    assert not lib.motor_crear(n, FS)


@compilado
@pytest.mark.parametrize("clave", list(motor.SONIDOS_DEL_MOTOR))
def test_suena_y_no_toca_el_bloque_de_entrada(clave):
    x = nota()
    copia = x.copy()
    cadena = motor.crear_cadena(clave, FS)
    y = np.concatenate([cadena.procesar(x[i : i + 256]) for i in range(0, x.size, 256)])
    assert np.array_equal(x, copia)
    assert y.dtype == np.float32 and y.size == x.size
    assert 0.05 < np.max(np.abs(y)) <= 1.0
    assert cadena.procesar(np.zeros(0, dtype=np.float32)).size == 0


@compilado
def test_los_sonidos_salen_a_un_volumen_parecido():
    niveles = []
    for clave in motor.SONIDOS_DEL_MOTOR:
        y = motor.crear_cadena(clave, FS).procesar(nota(2.0))[FS:]
        niveles.append(20 * np.log10(np.sqrt(np.mean(y**2))))
    assert max(niveles) - min(niveles) < 8.0, dict(zip(motor.SONIDOS_DEL_MOTOR, niveles))


@compilado
def test_una_frecuencia_sin_sentido_se_rechaza():
    with pytest.raises(ValueError):
        motor.CadenaDelMotor("solista", 0)
    assert motor.biblioteca().motor_procesar(None, ctypes.c_void_p(0), 256) == 1


@compilado
def test_varias_cadenas_en_hilos_distintos_no_se_mezclan():
    x = nota(1.0)
    esperado = motor.crear_cadena("solista", FS).procesar(x)
    salidas: list[np.ndarray] = []
    hilos = [
        threading.Thread(target=lambda: salidas.append(motor.crear_cadena("solista", FS).procesar(x)))
        for _ in range(4)
    ]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert len(salidas) == 4
    assert all(np.array_equal(esperado, y) for y in salidas)


@compilado
def test_el_monitor_ofrece_y_usa_los_sonidos_del_motor():
    monitor = Monitor(fuente=lambda total: (None, None), permitido=lambda: True)
    monitor.elegir_sonido("ambiente")
    estado = monitor.estado()
    assert estado["sonido"] == "ambiente"
    assert {"clave": "solista", "nombre": "Solista (con eco)"} in estado["sonidos"]
