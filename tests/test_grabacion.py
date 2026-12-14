import io

import numpy as np
import pytest
from scipy.io import wavfile

from nucleo.grabacion import MAXIMO_GRABADO_S, GrabadoraDePasada

FS = 48000


def seno(segundos: float, frecuencia: float = 220.0, amplitud: float = 0.5) -> np.ndarray:
    t = np.arange(int(segundos * FS)) / FS
    return (amplitud * np.sin(2 * np.pi * frecuencia * t)).astype(np.float32)


def test_recien_creada_no_tiene_nada_que_oir():
    grabadora = GrabadoraDePasada()
    assert grabadora.wav() is None
    assert grabadora.resumen() == {
        "disponible": False,
        "duracion_s": 0.0,
        "recortada": False,
        "maximo_s": MAXIMO_GRABADO_S,
    }


def test_sin_empezar_no_graba():
    """Lo que llega fuera de una pasada no es de ninguna pasada."""
    grabadora = GrabadoraDePasada()
    grabadora.anotar(seno(0.1))
    assert grabadora.duracion_s == 0.0


def test_los_bloques_se_juntan_en_orden_y_sin_huecos():
    grabadora = GrabadoraDePasada()
    grabadora.empezar()
    audio = seno(0.5)
    for bloque in np.array_split(audio, 23):
        grabadora.anotar(bloque)
    esperado = np.round(audio * 32767.0).astype(np.int16)
    assert np.array_equal(grabadora.muestras(), esperado)
    assert grabadora.duracion_s == pytest.approx(0.5)


def test_el_wav_es_mono_de_16_bits_a_la_frecuencia_de_la_captura():
    grabadora = GrabadoraDePasada(frecuencia_muestreo=FS)
    grabadora.empezar()
    audio = seno(0.25)
    grabadora.anotar(audio)
    frecuencia, muestras = wavfile.read(io.BytesIO(grabadora.wav()))
    assert frecuencia == FS
    assert muestras.dtype == np.int16
    assert muestras.ndim == 1
    assert np.array_equal(muestras, np.round(audio * 32767.0).astype(np.int16))


def test_lo_que_se_pasa_de_escala_se_recorta_en_vez_de_dar_la_vuelta():
    """Un 1,5 que desborda a negativo es un chasquido que no estaba en la guitarra."""
    grabadora = GrabadoraDePasada()
    grabadora.empezar()
    grabadora.anotar(np.array([1.5, -1.5, 1.0, -1.0, 0.0], dtype=np.float32))
    assert grabadora.muestras().tolist() == [32767, -32767, 32767, -32767, 0]


def test_cerrada_no_graba_mas_y_lo_grabado_se_queda():
    grabadora = GrabadoraDePasada()
    grabadora.empezar()
    grabadora.anotar(seno(0.1))
    grabadora.cerrar()
    grabadora.anotar(seno(0.1))
    assert grabadora.abierta is False
    assert grabadora.duracion_s == pytest.approx(0.1)
    assert grabadora.wav() is not None


def test_empezar_tira_lo_de_la_pasada_anterior():
    grabadora = GrabadoraDePasada()
    grabadora.empezar()
    grabadora.anotar(seno(0.3))
    grabadora.empezar()
    assert grabadora.wav() is None
    grabadora.anotar(seno(0.1, frecuencia=440.0))
    assert grabadora.duracion_s == pytest.approx(0.1)


def test_al_pasar_del_maximo_se_queda_con_el_final_y_lo_dice():
    """Media hora en bucle no puede ser media hora en memoria: se guarda lo ultimo."""
    grabadora = GrabadoraDePasada(maximo_s=1.0)
    grabadora.empezar()
    bloque = FS // 10
    for numero in range(25):  # 2,5 segundos, marcados con su numero de bloque
        grabadora.anotar(np.full(bloque, numero / 100.0, dtype=np.float32))
    resumen = grabadora.resumen()
    assert resumen["recortada"] is True
    # Nunca menos que el maximo, y como mucho un bloque mas.
    assert 1.0 <= resumen["duracion_s"] <= 1.1
    muestras = grabadora.muestras()
    assert muestras[-1] == round(0.24 * 32767)
    assert muestras[0] > 0  # el bloque cero ya no esta


def test_por_debajo_del_maximo_no_se_recorta_nada():
    grabadora = GrabadoraDePasada(maximo_s=1.0)
    grabadora.empezar()
    grabadora.anotar(seno(0.9))
    assert grabadora.resumen()["recortada"] is False
    assert grabadora.duracion_s == pytest.approx(0.9)


def test_un_bloque_vacio_no_cuenta():
    grabadora = GrabadoraDePasada()
    grabadora.empezar()
    grabadora.anotar(np.zeros(0, dtype=np.float32))
    assert grabadora.resumen()["disponible"] is False


def test_parametros_imposibles_se_rechazan():
    with pytest.raises(ValueError):
        GrabadoraDePasada(frecuencia_muestreo=0)
    with pytest.raises(ValueError):
        GrabadoraDePasada(maximo_s=0)
