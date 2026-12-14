import pytest

from nucleo.ejercicios.generadores.intervalos import generar_intervalo
from nucleo.ejercicios.generadores.lectura import generar_lectura
from nucleo.ejercicios.generadores.oido import generar_eco


def test_en_el_eco_cada_nota_es_su_propia_referencia():
    ejercicio = generar_eco(semilla=1)
    assert ejercicio.de_oido is True
    assert len(ejercicio.notas) == 8
    assert all(nota.referencia_midi == nota.midi for nota in ejercicio.notas)


def test_el_eco_elige_las_mismas_notas_que_la_lectura_con_los_mismos_parametros():
    """Se construye sobre el generador de lectura: mismo muestreo, misma semilla."""
    parametros = dict(traste_minimo=2, traste_maximo=7, repeticiones=6, semilla=5)
    eco = generar_eco(**parametros)
    lectura = generar_lectura(**parametros)
    assert [n.midi for n in eco.notas] == [n.midi for n in lectura.notas]
    assert [n.posiciones for n in eco.notas] == [n.posiciones for n in lectura.notas]


def test_el_eco_no_pide_dos_veces_seguidas_la_misma_nota():
    notas = generar_eco(repeticiones=60, semilla=3).notas
    assert all(a.midi != b.midi for a, b in zip(notas, notas[1:]))


def test_el_eco_por_defecto_se_queda_en_los_cinco_primeros_trastes():
    ejercicio = generar_eco(repeticiones=80, semilla=2)
    assert all(p.traste <= 5 for nota in ejercicio.notas for p in nota.posiciones)


def test_el_eco_restringido_a_una_cuerda_solo_ofrece_esa_cuerda():
    ejercicio = generar_eco(cuerda=5, repeticiones=10, semilla=1)
    assert all(p.cuerda == 5 for nota in ejercicio.notas for p in nota.posiciones)
    assert "cuerda 5" in ejercicio.nombre


def test_el_eco_se_distingue_de_la_lectura_en_clave_y_nombre():
    ejercicio = generar_eco(semilla=1)
    assert ejercicio.clave.startswith("eco_")
    assert "sin verlas escritas" in ejercicio.descripcion


def test_el_eco_hereda_los_rechazos_de_la_lectura():
    with pytest.raises(ValueError, match="cuerda 9"):
        generar_eco(cuerda=9)
    with pytest.raises(ValueError, match="tempo"):
        generar_eco(tempo=0)
    with pytest.raises(ValueError, match="repeticiones"):
        generar_eco(repeticiones=0)


def test_el_eco_respeta_el_perfil():
    ejercicio = generar_eco(perfil_clave="bajo_4", repeticiones=30, semilla=1)
    assert ejercicio.perfil == "bajo_4"
    assert all(28 <= nota.midi <= 55 for nota in ejercicio.notas)


def test_el_intervalo_es_de_oido_la_nota_objetivo_no_se_escribe():
    """Hacia sonar la referencia y a la vez rotulaba la respuesta: se resolvia
    leyendo. Marcado de oido, la pantalla la calla.
    """
    ejercicio = generar_intervalo(semilla=1)
    assert ejercicio.de_oido is True
    assert all(nota.referencia_midi is not None for nota in ejercicio.notas)
