"""El montaje del video: el orden de los cuadros y la banda sonora."""

import re
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from herramientas.video import montar

RENDER = Path(__file__).resolve().parents[1] / "interfaz" / "video" / "render.ts"


def test_los_tramos_son_los_mismos_en_los_dos_lados():
    # Si se separan, el sonido y la imagen dejan de coincidir sin que nada falle.
    leidos = re.findall(r'pasada: "(\w+)", desdeS: (-?\d+), duraS: (\d+)', RENDER.read_text())
    assert [(n, float(a), float(b)) for n, a, b in leidos] == montar.TRAMOS


def test_la_banda_sonora_dura_lo_que_los_tramos_y_no_satura(tmp_path):
    fs = 48000
    t = np.arange(fs * 36) / fs
    for nombre in ("melodia", "acordes"):
        wavfile.write(tmp_path / f"{nombre}.wav", fs, (0.4 * np.sin(2 * np.pi * 220 * t)).astype(np.float32))
    _, y = montar.mezclar(tmp_path)
    assert y.size == int(sum(tramo[2] for tramo in montar.TRAMOS) * fs)
    assert np.max(np.abs(y)) <= 0.9
    # El primer tramo empieza un segundo antes de la pasada: ahi no suena nada.
    assert not np.any(y[: fs - 1])


def test_los_trozos_desordenados_se_escriben_en_orden(tmp_path):
    tramo = montar.Tramo(tmp_path / "x.h264")
    for n in (2, 0, 1, 3):
        assert not tramo.hecho.is_set()
        tramo.poner(n, 4, bytes([n]))
    assert tramo.hecho.is_set()
    assert (tmp_path / "x.h264").read_bytes() == b"\0\1\2\3"
