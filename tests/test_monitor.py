"""El monitor: el colchon entre dos relojes y el flujo que te devuelve la guitarra."""

import numpy as np
import pytest

from nucleo.captura import BufferCircular
from nucleo.monitor import (
    BLOQUE_DE_SALIDA,
    MAXIMO_DEL_COLCHON,
    MOTIVO_SIN_CABLE,
    OBJETIVO_DEL_COLCHON,
    Colchon,
    Monitor,
)


def rampa(inicio: int, n: int) -> np.ndarray:
    """Muestras que dicen su propio indice: asi se ve si algo se repite o se salta."""
    return (np.arange(inicio, inicio + n) / 1e6).astype(np.float32)


# --- Colchon ---------------------------------------------------------------


def test_ceba_antes_de_sonar():
    colchon = Colchon()
    colchon.meter(rampa(0, 512))
    assert not colchon.sacar(256).any()
    assert colchon.cebando
    colchon.meter(rampa(512, 512))
    sale = colchon.sacar(256)
    assert not colchon.cebando
    # La primera sale con rampa de entrada; pasada la rampa, en orden.
    assert np.allclose(sale[64:], rampa(64, 192))


def test_a_golpes_de_512_y_tirones_de_256_no_se_vacia_ni_repite():
    colchon = Colchon()
    entrada, salida = 0, []
    for paso in range(400):
        if paso % 2 == 0:
            colchon.meter(rampa(entrada, 512))
            entrada += 512
        salida.append(colchon.sacar(256))
    junto = np.concatenate(salida)
    sonando = junto[np.flatnonzero(junto)[0] + 64 :]
    assert colchon.subcargas == 0
    assert colchon.saltos == 0
    assert (np.diff(np.round(sonando.astype(np.float64) * 1e6)) == 1).all()


def test_si_la_entrada_va_mas_deprisa_se_tira_lo_viejo_y_la_latencia_no_crece():
    colchon = Colchon()
    for _ in range(2000):
        colchon.meter(np.ones(260, dtype=np.float32))  # 1,5 % mas deprisa
        colchon.sacar(256)
        assert colchon.pendientes <= MAXIMO_DEL_COLCHON
    assert colchon.saltos >= 1


def test_si_la_entrada_va_mas_despacio_se_queda_en_silencio_y_vuelve():
    colchon = Colchon()
    for _ in range(4000):
        colchon.meter(np.ones(250, dtype=np.float32))
        colchon.sacar(256)
    assert colchon.subcargas >= 1
    assert colchon.pendientes <= OBJETIVO_DEL_COLCHON + 2 * 256


def test_al_vaciarse_se_apaga_en_vez_de_cortar():
    colchon = Colchon(objetivo=8, maximo=64, capacidad=128)
    colchon.meter(np.ones(8 + 4, dtype=np.float32))
    colchon.sacar(4)  # ceba y suena
    colchon.meter(np.ones(3, dtype=np.float32))
    sale = colchon.sacar(16)
    assert colchon.subcargas == 1
    assert sale[0] > sale[min(10, colchon.objetivo)] >= 0.0


def test_lo_que_no_cabe_deja_lo_mas_nuevo():
    colchon = Colchon(objetivo=4, maximo=8, capacidad=16)
    colchon.meter(rampa(0, 10))
    colchon.meter(rampa(10, 10))
    assert colchon.pendientes == 16


def test_un_colchon_imposible_se_rechaza():
    with pytest.raises(ValueError):
        Colchon(objetivo=512, maximo=256)


# --- Monitor ---------------------------------------------------------------


class StreamFalso:
    def __init__(self, **argumentos):
        self.argumentos = argumentos
        self.latency = 0.006
        self.arrancado = False
        self.cerrado = False

    def start(self):
        self.arrancado = True

    def stop(self):
        pass

    def close(self):
        self.cerrado = True

    def pedir(self, cuadros: int = BLOQUE_DE_SALIDA) -> np.ndarray:
        salida = np.zeros((cuadros, 1), dtype=np.float32)
        self.argumentos["callback"](salida, cuadros, None, None)
        return salida[:, 0]


class Banco:
    """Una captura falsa con su buffer de verdad y un interruptor de cable."""

    def __init__(self):
        self.buffer = BufferCircular(48000)
        self.abierta = True
        self.cable = True
        self.streams: list[StreamFalso] = []

    def fuente(self, total_previo):
        if not self.abierta:
            return None, None
        if total_previo is None:
            return None, self.buffer.total_escrito
        return self.buffer.leer_desde(total_previo)

    def abrir_stream(self, **argumentos):
        stream = StreamFalso(**argumentos)
        self.streams.append(stream)
        return stream

    def monitor(self) -> Monitor:
        return Monitor(self.fuente, lambda: self.cable, abrir_stream=self.abrir_stream)


def tocar(banco: Banco, stream: StreamFalso, segundos: float, amplitud: float = 0.3):
    """Entrada a golpes de 512 y salida de 256 en 256, como los dos dispositivos."""
    salida = []
    for i in range(int(segundos * 48000 / 512)):
        t = (np.arange(512) + i * 512) / 48000
        banco.buffer.escribir((amplitud * np.sin(2 * np.pi * 220 * t)).astype(np.float32))
        salida += [stream.pedir(), stream.pedir()]
    return np.concatenate(salida)


def test_limpio_devuelve_la_guitarra_con_el_volumen():
    banco = Banco()
    monitor = banco.monitor()
    assert monitor.encender() == (True, None)
    stream = banco.streams[0]
    assert stream.arrancado
    assert stream.argumentos["blocksize"] == BLOQUE_DE_SALIDA
    sale = tocar(banco, stream, 1.0)
    assert np.max(np.abs(sale[-4800:])) == pytest.approx(0.3 * 0.5, rel=0.02)
    assert monitor.estado()["subcargas"] == 0


def test_sin_el_cable_no_se_enciende_y_lo_explica():
    banco = Banco()
    banco.cable = False
    ok, motivo = banco.monitor().encender()
    assert not ok
    assert motivo == MOTIVO_SIN_CABLE
    assert banco.streams == []


def test_si_la_entrada_deja_de_ser_el_cable_se_calla_al_momento():
    banco = Banco()
    monitor = banco.monitor()
    monitor.encender()
    stream = banco.streams[0]
    tocar(banco, stream, 0.5)
    banco.cable = False
    assert not tocar(banco, stream, 0.2).any()
    assert monitor.estado()["callado_por_la_entrada"]
    banco.cable = True
    assert tocar(banco, stream, 0.5)[-2400:].any()


def test_con_la_captura_cerrada_suena_silencio_y_al_volver_se_recupera():
    banco = Banco()
    monitor = banco.monitor()
    monitor.encender()
    stream = banco.streams[0]
    tocar(banco, stream, 0.3)
    banco.abierta = False
    assert not tocar(banco, stream, 0.2).any()
    # Se reabre el dispositivo: un buffer nuevo, con el contador en cero.
    banco.buffer = BufferCircular(48000)
    banco.abierta = True
    assert tocar(banco, stream, 0.5)[-2400:].any()


def test_la_distorsion_suena_distinta_pero_dentro_de_la_escala():
    banco = Banco()
    monitor = banco.monitor()
    monitor.encender()
    monitor.elegir_sonido("distorsion")
    monitor.ajustar_volumen(1.0)
    sale = tocar(banco, banco.streams[0], 1.0, amplitud=0.9)
    assert np.max(np.abs(sale)) <= 1.0
    assert monitor.estado()["sonido"] == "distorsion"


def test_un_sonido_o_un_volumen_malos_se_rechazan_sin_cambiar_nada():
    monitor = Banco().monitor()
    with pytest.raises(ValueError):
        monitor.elegir_sonido("fuzz")
    with pytest.raises(ValueError):
        monitor.ajustar_volumen(1.5)
    assert monitor.estado()["sonido"] == "limpio"
    assert monitor.estado()["volumen"] == 0.5


def test_un_fallo_dentro_de_la_llamada_da_silencio_y_no_mata_el_flujo():
    banco = Banco()
    monitor = Monitor(lambda total: 1 / 0, lambda: True, abrir_stream=banco.abrir_stream)
    monitor.encender()
    assert not banco.streams[0].pedir().any()
    assert "division" in monitor.estado()["error"]


def test_apagar_cierra_y_se_puede_repetir():
    banco = Banco()
    monitor = banco.monitor()
    monitor.encender()
    monitor.apagar()
    monitor.apagar()
    assert banco.streams[0].cerrado
    assert not monitor.estado()["encendido"]


def test_si_la_salida_no_abre_lo_dice():
    def falla(**_):
        raise OSError("sin salida")

    monitor = Monitor(lambda t: (None, 0), lambda: True, abrir_stream=falla)
    ok, motivo = monitor.encender()
    assert not ok and "sin salida" in motivo
    assert not monitor.encendido
