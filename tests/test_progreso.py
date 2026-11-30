"""La medida de progreso: que no nombre ruido, y que nombre lo que si cambio.

Lo que aqui NO se puede probar es que detecte progreso real: el gemelo toca
siempre igual. Ver la cabecera de `nucleo/historial/progreso.py`.
"""

from datetime import datetime, timedelta

import numpy as np
import pytest

from nucleo.historial.progreso import (
    PASADAS_POR_LADO,
    SUELO_DEL_DESFASE_MS,
    progreso,
)
from nucleo.historial.registro import (
    DIAS_COMPLETOS,
    CompasDelRegistro,
    Historial,
    RegistroDePasada,
)

AHORA = datetime(2026, 11, 30, 18, 0)


def pasada(k, limpias=4, desfase=30.0, *, tempo=1.0, acordes=False, acertadas=8,
           escritas=8, medibles=8, huella="a3f9c1d2", instante=None, repeticiones=1):
    return RegistroDePasada(
        instante=instante or AHORA - timedelta(days=30) + timedelta(hours=k),
        nombre_de_la_pieza="Estudio",
        huella=huella,
        tramo=(1, 1),
        factor_tempo=tempo,
        repeticiones=repeticiones,
        compases=(
            CompasDelRegistro(1, escritas, medibles, acertadas, limpias, desfase, acordes),
        ),
    )


def medir(pasadas, clave=None):
    historial = Historial(tuple(pasadas))
    clave = clave or pasadas[0].clave_comparable
    return {c.medida: c for c in progreso(historial, clave, AHORA)}


def dos_lados(antes, ahora):
    """Las N de antes y las N de ahora, cada una con sus argumentos."""
    return [pasada(k, **antes) for k in range(PASADAS_POR_LADO)] + [
        pasada(PASADAS_POR_LADO + k, **ahora) for k in range(PASADAS_POR_LADO)
    ]


def test_con_una_pasada_de_menos_no_se_dice_nada():
    cambios = medir(dos_lados({"limpias": 1}, {"limpias": 8})[1:])
    assert cambios["a tiempo"].veredicto == "faltan pasadas"
    assert cambios["a tiempo"].ahora is None


def test_una_serie_que_mejora_se_lee_como_mejora_y_al_reves():
    assert medir(dos_lados({"limpias": 2}, {"limpias": 7}))["a tiempo"].veredicto == "mejor"
    assert medir(dos_lados({"limpias": 7}, {"limpias": 2}))["a tiempo"].veredicto == "peor"


def test_una_serie_plana_no_cambia():
    cambios = medir(dos_lados({}, {}))
    assert {c.veredicto for c in cambios.values()} == {"sin cambio"}


def test_el_orden_lo_pone_el_instante_y_no_el_archivo():
    cambios = medir(dos_lados({"limpias": 2}, {"limpias": 7})[::-1])
    assert cambios["a tiempo"].veredicto == "mejor"


def test_solo_cuentan_las_ultimas():
    """Un pasado desastroso no hace mejorar a quien lleva tiempo igual."""
    viejas = [pasada(-1 - k, limpias=0, desfase=200.0) for k in range(20)]
    cambios = medir(viejas + dos_lados({}, {}))
    assert {c.veredicto for c in cambios.values()} == {"sin cambio"}


def test_dos_tempos_nunca_se_comparan():
    """EL ANTI OBJETIVO: bajar el tempo no es mejorar."""
    rapidas = [pasada(k, limpias=1) for k in range(PASADAS_POR_LADO)]
    lentas = [pasada(20 + k, limpias=8, tempo=0.7) for k in range(PASADAS_POR_LADO)]
    for clave in (rapidas[0].clave_comparable, lentas[0].clave_comparable):
        assert medir(rapidas + lentas, clave)["a tiempo"].veredicto == "faltan pasadas"


def test_una_pieza_editada_es_otra_serie():
    editadas = [pasada(20 + k, huella="00000000") for k in range(PASADAS_POR_LADO)]
    antiguas = [pasada(k, limpias=1) for k in range(PASADAS_POR_LADO)]
    assert medir(antiguas + editadas)["a tiempo"].veredicto == "faltan pasadas"


def test_lo_recortado_no_entra():
    """De lo viejo queda la MEJOR del dia: compararla con todas las de hoy diria
    «peor» a quien toca igual."""
    viejas = [
        pasada(0, limpias=8, instante=AHORA - timedelta(days=DIAS_COMPLETOS + 1 + k))
        for k in range(PASADAS_POR_LADO)
    ]
    nuevas = [pasada(k, limpias=2) for k in range(PASADAS_POR_LADO)]
    assert medir(viejas + nuevas)["a tiempo"].veredicto == "faltan pasadas"


def test_un_desfase_que_se_acerca_a_cero_mejora_aunque_fuera_negativo():
    cambio = medir(dos_lados({"desfase": -90.0}, {"desfase": -40.0}))["desfase"]
    assert cambio.veredicto == "mejor"
    assert (cambio.antes, cambio.ahora) == (-90.0, -40.0), "el signo se conserva"


def test_pasar_de_adelantarse_un_poco_a_retrasarse_mucho_es_peor():
    cambios = medir(dos_lados({"desfase": -10.0}, {"desfase": 60.0}))
    assert cambios["desfase"].veredicto == "peor"


def test_por_debajo_de_lo_que_el_instrumento_distingue_no_se_nombra():
    menos = SUELO_DEL_DESFASE_MS - 1.0
    cambios = medir(dos_lados({"desfase": 60.0}, {"desfase": 60.0 - menos}))
    assert cambios["desfase"].veredicto == "sin cambio"


def test_una_diferencia_dentro_de_la_dispersion_no_se_nombra():
    antes = [pasada(k, desfase=60.0 + (25.0 if k % 2 else -25.0)) for k in range(8)]
    ahora = [pasada(8 + k, desfase=30.0 + (25.0 if k % 2 else -25.0)) for k in range(8)]
    assert medir(antes + ahora)["desfase"].veredicto == "sin cambio"


def test_la_dispersion_no_tapa_una_mejora_de_verdad():
    """Mata el mutante «una sola mediana para los dos lados»."""
    cambios = medir(dos_lados({"desfase": 120.0}, {"desfase": 20.0}))
    assert cambios["desfase"].umbral == SUELO_DEL_DESFASE_MS


def test_en_un_compas_con_acordes_mandan_las_cuerdas_que_suenan():
    """Un rasgueo a tiempo con cuerdas mudas no puede salir perfecto."""
    comun = {"acordes": True, "medibles": 1, "limpias": 1, "escritas": 5}
    cambios = medir(dos_lados({**comun, "acertadas": 1}, {**comun, "acertadas": 5}))
    assert set(cambios) == {"suenan"}, "ni ritmo ni desfase en un compas de acordes"
    assert cambios["suenan"].veredicto == "mejor"


def test_las_repeticiones_entran_en_el_denominador():
    cambios = medir([pasada(k, limpias=8, repeticiones=2) for k in range(16)])
    assert cambios["a tiempo"].ahora == 0.5


def test_un_compas_sin_nada_que_medir_no_sale():
    assert medir([pasada(0, medibles=0, limpias=0, desfase=None)]) == {}


def test_una_pasada_atipica_no_es_un_cambio():
    """Lo que la mediana protegia: un mal dia no es empeorar."""
    pasadas = dos_lados({"limpias": 8}, {"limpias": 8})
    pasadas[-1] = pasada(15, limpias=0)
    assert medir(pasadas)["a tiempo"].veredicto == "sin cambio"


@pytest.mark.parametrize("notas", [1, 2, 4, 8])
@pytest.mark.parametrize("acierto", [0.5, 0.8, 0.95])
def test_con_ruido_puro_casi_nunca_se_nombra_un_cambio(notas, acierto):
    """EL CANDADO DE LA ETAPA: el mismo musico, sin cambiar, y 400 informes."""
    azar = np.random.default_rng(7)
    falsos = 0
    for _ in range(400):
        pasadas = [
            pasada(k, limpias=int(azar.binomial(notas, acierto)), medibles=notas,
                   desfase=float(azar.normal(30.0, 25.0)))
            for k in range(2 * PASADAS_POR_LADO)
        ]
        falsos += sum(c.veredicto != "sin cambio" for c in medir(pasadas).values())
    # 800 medidas: el 3 % deja sitio al azar sobre el 1 % medido.
    assert falsos <= 24, f"{falsos} cambios nombrados de 800 sin que nada cambiara"
