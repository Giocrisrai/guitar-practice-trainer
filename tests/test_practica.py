"""Qué practicar: el mapa de compases, el tramo propuesto y lo que sirve la app.

Que el tramo sea el que un profesor propondría no se puede probar (spec §6).
"""

from datetime import datetime, timedelta

import pytest
from starlette.testclient import TestClient

from nucleo.historial.practica import (
    COMPASES_MAXIMOS,
    que_practicar,
    recientes,
)
from nucleo.historial.progreso import PASADAS_POR_LADO
from nucleo.historial.registro import (
    DIAS_COMPLETOS,
    CompasDelRegistro,
    Historial,
    RegistroDePasada,
)
from nucleo.piezas.estudio import CompasDelInforme, InformeDePasada, PlanDePasada
from nucleo.piezas.modelo import NotaEnPieza, Pieza
from servidor.app import crear_app
from servidor.configuracion import Configuracion
from servidor.historial import HistorialDeLaSesion
from servidor.practica import resumen_de_practica
from servidor.sesion import Sesion

AHORA = datetime(2026, 11, 30, 18, 0)


def compas(numero, limpias=8, *, acertadas=8, acordes=False, medibles=8, desfase=10.0):
    return CompasDelRegistro(numero, 8, medibles, acertadas, limpias, desfase, acordes)


def pasada(*compases, hace_h=1.0, tempo=0.7, huella="a3f9c1d2", nombre="Estudio"):
    numeros = [c.numero for c in compases]
    return RegistroDePasada(
        instante=AHORA - timedelta(hours=hace_h),
        nombre_de_la_pieza=nombre,
        huella=huella,
        tramo=(min(numeros), max(numeros)),
        factor_tempo=tempo,
        repeticiones=1,
        compases=tuple(compases),
    )


def con_flojos(flojos, total=24):
    """Una pasada perfecta salvo `flojos`: {compás: limpias}."""
    return pasada(*(compas(n, flojos.get(n, 8)) for n in range(1, total + 1)))


@pytest.mark.parametrize(
    ("flojos", "tramo"),
    [
        ({}, None),
        ({19: 2}, (18, 19)),  # uno solo: se entra por el de antes
        ({1: 2}, (1, 2)),  # y si no hay antes, por el de después
        ({17: 5, 18: 4, 19: 1, 20: 5}, (17, 20)),
        ({17: 5, 19: 1}, (17, 19)),  # un compás bueno en medio no parte la frase
        ({10: 0, 13: 1}, (9, 10)),  # dos sí
        ({3: 5, 10: 0}, (9, 10)),  # manda el peor, no el primero
        ({n: 6 for n in range(1, 9)} | {4: 0, 5: 1}, (2, 5)),  # recorta la frase
    ],
)
def test_el_tramo_propuesto(flojos, tramo):
    assert que_practicar((con_flojos(flojos),)).tramo == tramo


def test_el_tramo_largo_contiene_al_peor_aunque_este_en_el_borde():
    flojos = {n: 1 for n in range(5, 12)} | {11: 0}
    primero, ultimo = que_practicar((con_flojos(flojos),)).tramo
    assert (primero, ultimo) == (8, 11)
    assert ultimo - primero + 1 == COMPASES_MAXIMOS


def test_una_pieza_de_un_compas_propone_ese_y_no_uno_que_no_existe():
    assert que_practicar((pasada(compas(1, 0)),)).tramo == (1, 1)


def test_los_peores_van_del_peor_al_mejor_y_el_mapa_en_orden():
    practica = que_practicar((con_flojos({2: 5, 7: 1, 9: 3}),))
    assert [c.numero for c in practica.peores] == [7, 9, 2]
    assert [c.numero for c in practica.mapa] == list(range(1, 25))


def test_en_acordes_mandan_las_cuerdas_y_no_el_rasgueo():
    """Un rasgueo a tiempo con todas las cuerdas mudas NO puede salir perfecto."""
    practica = que_practicar(
        (pasada(compas(1, 1, acertadas=1, medibles=1, acordes=True), compas(2)),)
    )
    peor = practica.peores[0]
    assert (peor.numero, peor.medida, peor.buenas, peor.total) == (1, "suenan", 1, 8)
    assert peor.desfase_ms is None


def test_solo_cuentan_las_ultimas_pasadas_de_cada_compas():
    viejas = [pasada(compas(1, 0), hace_h=100 - k) for k in range(5)]
    nuevas = [pasada(compas(1, 8), hace_h=50 - k) for k in range(PASADAS_POR_LADO)]
    practica = que_practicar(tuple(viejas + nuevas))
    assert practica.mapa[0].pasadas == PASADAS_POR_LADO
    assert practica.peores == ()


def test_un_compas_sin_nada_que_medir_no_sale_en_el_mapa():
    practica = que_practicar((pasada(compas(1), compas(2, 0, medibles=0)),))
    assert [c.numero for c in practica.mapa] == [1]


def test_lo_que_el_recorte_adelgazo_no_entra():
    vieja = pasada(compas(1), hace_h=24 * (DIAS_COMPLETOS + 1))
    nueva = pasada(compas(1))
    assert recientes(Historial((vieja, nueva)), AHORA) == (nueva,)


# -- lo que se sirve -------------------------------------------------------------


def resumen(*pasadas, abiertas=()):
    return resumen_de_practica(
        Historial(pasadas), AHORA, lambda huella: huella in abiertas, guardado=False
    )


def test_sin_pasadas_no_hay_piezas():
    assert resumen()["piezas"] == []


def test_dos_tempos_son_dos_mapas_y_el_reciente_va_primero():
    datos = resumen(
        pasada(compas(1, 0), tempo=1.0, hace_h=5), pasada(compas(1, 8), hace_h=1)
    )
    tempos = datos["piezas"][0]["tempos"]
    assert [t["factor_tempo"] for t in tempos] == [0.7, 1.0]
    assert [t["tramo"] for t in tempos] == [None, [1, 1]]


def test_los_tramos_de_un_mismo_tempo_comparten_mapa_pero_no_tendencia():
    entera = pasada(*(compas(n) for n in range(1, 5)), hace_h=2)
    trozo = pasada(compas(3, 0), compas(4))
    tempo = resumen(entera, trozo)["piezas"][0]["tempos"][0]
    assert tempo["mapa"][2]["pasadas"] == 2
    assert sorted(s["tramo"] for s in tempo["series"]) == [[1, 4], [3, 4]]


def test_una_pieza_editada_es_otra_y_la_reciente_va_primero():
    datos = resumen(
        pasada(compas(1), hace_h=3), pasada(compas(1), huella="otra"), abiertas=("otra",)
    )
    assert [(p["huella"], p["se_puede_abrir"]) for p in datos["piezas"]] == [
        ("otra", True),
        ("a3f9c1d2", False),
    ]


def test_solo_viajan_los_cambios_nombrados():
    n = PASADAS_POR_LADO
    plana = [pasada(compas(1, 4), hace_h=40 - k) for k in range(n)]
    sube = [pasada(compas(1, 8), hace_h=20 - k) for k in range(n)]
    serie = resumen(*plana, *sube)["piezas"][0]["tempos"][0]["series"][0]
    assert serie["pasadas"] == 2 * n
    assert [(c["medida"], c["veredicto"]) for c in serie["cambios"]] == [
        ("a tiempo", "mejor")
    ]
    pocas = resumen(*sube)["piezas"][0]["tempos"][0]["series"][0]
    assert (pocas["pasadas"], pocas["cambios"]) == (n, [])


# -- por la app entera -----------------------------------------------------------


def _app(ruta=None):
    return crear_app(
        Sesion(Configuracion(), crear_captura=lambda **_: None, listar=lambda: []),
        ruta_historial=ruta,
    )


def _pieza():
    return Pieza(
        nombre="Dos notas",
        perfil="guitarra_estandar",
        tempo=60,
        compas=(4, 4),
        notas=(
            NotaEnPieza(midi=40, cuerda=6, traste=0, inicio_pulsos=0.0, duracion_pulsos=1.0),
            NotaEnPieza(midi=45, cuerda=5, traste=0, inicio_pulsos=1.0, duracion_pulsos=1.0),
        ),
    )


def _informe():
    return InformeDePasada(
        compases=(
            CompasDelInforme(
                numero=1, notas_escritas=2, notas_medibles=2, acertadas=2, a_tiempo=0,
                pronto=0, tarde=2, limpias=0, desfase_medio_s=0.2, tiene_acordes=False,
            ),
        ),
        ritmo_aproximado=False,
        compas_variable=False,
        factor_tempo=1.0,
    )


def test_la_memoria_de_la_sesion_anota_sin_tocar_el_disco(monkeypatch):
    monkeypatch.setattr("pathlib.Path.write_text", lambda *a, **k: pytest.fail("disco"))
    memoria = HistorialDeLaSesion(reloj=lambda: AHORA)
    memoria.oyente_de(_pieza(), PlanDePasada())(_informe())
    memoria.oyente_de(_pieza(), PlanDePasada())(_informe())
    assert len(memoria.historial().pasadas) == 2


def test_sin_guardar_la_pantalla_habla_de_lo_tocado_en_este_arranque():
    app = _app()
    app.state.anotador.oyente_de(_pieza(), PlanDePasada())(_informe())
    with TestClient(app, base_url="http://127.0.0.1:8420") as cliente:
        datos = cliente.get("/api/practica").json()
    assert datos["guardado"] is False
    assert datos["piezas"][0]["nombre"] == "Dos notas"
    assert datos["piezas"][0]["tempos"][0]["tramo"] == [1, 1]


def test_guardando_la_pantalla_lee_el_disco(tmp_path):
    app = _app(tmp_path / "historial.json")
    try:
        app.state.anotador.oyente_de(_pieza(), PlanDePasada())(_informe())
        assert app.state.escritor_del_historial.vaciar()
        with TestClient(app, base_url="http://127.0.0.1:8420") as cliente:
            datos = cliente.get("/api/practica").json()
    finally:
        app.state.escritor_del_historial.detener()
    assert datos["guardado"] is True
    assert len(datos["piezas"]) == 1


def test_una_pasada_del_carril_sin_plan_y_sin_bucle_llega_a_la_memoria():
    """EL ENGANCHE ENTERO, en el caso más corriente: un ejercicio tal cual."""
    from tests.test_sesion_carril import (
        RelojFalso,
        SesionAudioFalsa,
        avanzar_mirando,
        pieza_de,
    )
    from servidor.piezas import SesionCarril

    planes = []

    class Espia(HistorialDeLaSesion):
        def oyente_de(self, pieza, plan):
            planes.append(plan)
            return super().oyente_de(pieza, plan)

    memoria, reloj, sesion = Espia(), RelojFalso(), SesionAudioFalsa()
    carril = SesionCarril(sesion, reloj=reloj, escritor_del_historial=memoria)
    try:
        carril.iniciar(pieza_de([40, 41, 42, 43]), None)
        avanzar_mirando(carril, reloj, 20.0)
        assert planes == [PlanDePasada()]
        assert len(memoria.historial().pasadas) == 1
    finally:
        carril.detener()
        sesion.detener()


def test_el_modulo_de_practica_se_anuncia():
    with TestClient(_app(), base_url="http://127.0.0.1:8420") as cliente:
        claves = [m["clave"] for m in cliente.get("/api/modulos").json()]
    assert "practica" in claves
