"""Los sonidos del monitoreo: que hacen lo que dicen y nada mas."""

import numpy as np
import pytest

from nucleo.efectos import SONIDOS, CadenaDeEfectos

FS = 48000


def seno(frecuencia: float, segundos: float, amplitud: float) -> np.ndarray:
    t = np.arange(int(segundos * FS)) / FS
    return (amplitud * np.sin(2 * np.pi * frecuencia * t)).astype(np.float32)


def por_bloques(cadena: CadenaDeEfectos, x: np.ndarray, n: int = 256) -> np.ndarray:
    return np.concatenate([cadena.procesar(x[i : i + n]) for i in range(0, x.size, n)])


def distorsion_armonica(y: np.ndarray, fundamental: float) -> float:
    """Energia de los armonicos 2..10 sobre la de la fundamental."""
    espectro = np.abs(np.fft.rfft(y * np.hanning(y.size)))
    frecuencias = np.fft.rfftfreq(y.size, 1 / FS)

    def pico(f: float) -> float:
        return float(espectro[np.argmin(np.abs(frecuencias - f))])

    return sum(pico(k * fundamental) ** 2 for k in range(2, 11)) / pico(fundamental) ** 2


def test_limpio_no_toca_la_senal():
    x = seno(220, 0.5, 0.3)
    assert np.allclose(por_bloques(CadenaDeEfectos("limpio"), x), x, atol=1e-7)


def test_un_sonido_que_no_existe_dice_cuales_hay():
    with pytest.raises(ValueError, match="limpio"):
        CadenaDeEfectos("fuzz")


@pytest.mark.parametrize("clave", list(SONIDOS))
def test_nada_sale_de_la_escala_aunque_entre_saturado(clave):
    x = seno(110, 0.5, 1.0) * 4.0
    y = por_bloques(CadenaDeEfectos(clave), x)
    assert y.dtype == np.float32
    assert np.max(np.abs(y)) <= 1.0


def test_la_distorsion_fabrica_mas_armonicos_que_el_crunch():
    x = seno(110, 1.0, 0.2)
    crunch = por_bloques(CadenaDeEfectos("crunch"), x)[FS // 2 :]
    distorsion = por_bloques(CadenaDeEfectos("distorsion"), x)[FS // 2 :]
    limpio = por_bloques(CadenaDeEfectos("limpio"), x)[FS // 2 :]
    assert distorsion_armonica(limpio, 110) < 1e-4
    assert distorsion_armonica(crunch, 110) > 0.01
    assert distorsion_armonica(distorsion, 110) > distorsion_armonica(crunch, 110)


def test_los_filtros_no_dependen_de_como_se_corten_los_bloques():
    # Una nota fuerte, para que la puerta este abierta todo el rato y solo
    # cuenten los filtros.
    x = seno(196, 0.5, 0.4)
    grandes = por_bloques(CadenaDeEfectos("crunch"), x, n=4096)
    pequenos = por_bloques(CadenaDeEfectos("crunch"), x, n=128)
    assert np.allclose(grandes, pequenos, atol=1e-6)


@pytest.mark.parametrize("clave", ["crunch", "distorsion"])
def test_la_puerta_calla_el_soplido_del_cable(clave):
    ruido = (np.random.default_rng(1).standard_normal(FS) * 10 ** (-75 / 20)).astype(np.float32)
    y = por_bloques(CadenaDeEfectos(clave), ruido)
    assert np.max(np.abs(y[FS // 4 :])) == 0.0


def test_la_puerta_deja_pasar_una_nota_y_cierra_sin_tajo():
    nota = seno(220, 0.3, 0.3)
    silencio = np.zeros(FS // 2, dtype=np.float32)
    y = por_bloques(CadenaDeEfectos("distorsion"), np.concatenate([nota, silencio, nota]))
    n = nota.size
    assert np.max(np.abs(y[n // 2 : n])) > 0.2
    assert np.max(np.abs(y[n + FS // 4 : n + silencio.size])) == 0.0
    # La segunda nota vuelve a abrirla.
    assert np.max(np.abs(y[-n // 2 :])) > 0.2


def test_la_puerta_no_tartamudea_con_una_nota_que_se_apaga_en_el_umbral():
    # Un nivel que oscila 2 dB alrededor del umbral: sin histeresis abriria y
    # cerraria en cada bloque.
    cadena = CadenaDeEfectos("distorsion")
    umbral = SONIDOS["distorsion"].puerta_dbfs
    estados = []
    for i in range(40):
        nivel_db = umbral + (2.0 if i % 2 else -2.0)
        bloque = np.full(256, 10 ** (nivel_db / 20), dtype=np.float32)
        cadena.procesar(bloque)
        estados.append(cadena._puerta)
    assert all(e == 1.0 for e in estados)


def test_un_bloque_vacio_no_rompe_nada():
    assert CadenaDeEfectos("distorsion").procesar(np.zeros(0, dtype=np.float32)).size == 0
