"""Los ejercicios terminados se guardan en disco y vuelven al arrancar (etapa 4h)."""

import json
import threading
from datetime import datetime

from servidor.intentos import (
    NOMBRE_DEL_ARCHIVO,
    EscritorDeIntentos,
    cargar_intentos,
    guardar_intentos,
)
from tests.test_sesion_practica import CABLE, CapturaFalsa, Guitarrista
from nucleo.gemelo.salida import SalidaCapturada
from servidor.configuracion import Configuracion
from servidor.ejercicios import SesionPractica
from servidor.sesion import Sesion


def intento(fallos: int = 0, ejercicio: str = "e") -> dict:
    return {
        "ejercicio": ejercicio,
        "tempo": 60,
        "notas": 8,
        "aciertos_a_la_primera": 8 - fallos,
        "fallos": fallos,
        "con_ayuda": 0,
        "cuando": "2026-12-14T10:00:00",
    }


def practica_con_libreta(ruta, reloj=None) -> tuple[SesionPractica, EscritorDeIntentos]:
    sesion = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    libreta = EscritorDeIntentos(ruta)
    libreta.arrancar()
    practica = SesionPractica(
        sesion, salida=SalidaCapturada().salida, libreta=libreta, reloj=reloj
    )
    return practica, libreta


# --- el archivo ----------------------------------------------------------------


def test_un_archivo_que_no_existe_es_el_primer_dia(tmp_path):
    assert cargar_intentos(tmp_path / NOMBRE_DEL_ARCHIVO) == []


def test_lo_guardado_se_lee_igual_y_en_el_mismo_orden(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    guardar_intentos([intento(3), intento(1)], ruta)
    assert cargar_intentos(ruta) == [intento(3), intento(1)]


def test_el_archivo_se_entiende_abriendolo(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    guardar_intentos([intento()], ruta)
    texto = ruta.read_text(encoding="utf-8")
    assert "\n" in texto
    assert json.loads(texto)["version"] == 1


def test_guardar_no_deja_el_temporal(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    guardar_intentos([intento()], ruta)
    assert [p.name for p in tmp_path.iterdir()] == [NOMBRE_DEL_ARCHIVO]


def test_un_archivo_ilegible_se_aparta_y_no_se_borra(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    ruta.write_text("{esto no es json", encoding="utf-8")
    assert cargar_intentos(ruta) == []
    assert not ruta.exists()
    assert (tmp_path / (NOMBRE_DEL_ARCHIVO + ".roto")).read_text() == "{esto no es json"


def test_una_version_desconocida_tambien_se_aparta(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    ruta.write_text(json.dumps({"version": 99, "intentos": []}), encoding="utf-8")
    assert cargar_intentos(ruta) == []
    assert (tmp_path / (NOMBRE_DEL_ARCHIVO + ".roto")).exists()


def test_un_elemento_con_mala_forma_se_salta_sin_tirar_los_demas(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    malos = [
        "texto",
        {"ejercicio": "e"},
        {**intento(), "tempo": "rapido"},
        {**intento(), "fallos": True},
        {**intento(), "cuando": 5},
    ]
    sin_fecha = {k: v for k, v in intento(2).items() if k != "cuando"}
    ruta.write_text(
        json.dumps({"version": 1, "intentos": [intento(1), *malos, sin_fecha]}),
        encoding="utf-8",
    )
    assert cargar_intentos(ruta) == [intento(1), sin_fecha]
    assert ruta.exists()


def test_el_archivo_no_crece_mas_alla_de_su_tope(tmp_path, monkeypatch):
    import servidor.intentos as modulo

    monkeypatch.setattr(modulo, "MAXIMO_EN_DISCO", 2)
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    guardar_intentos([intento(3), intento(2), intento(1)], ruta)
    assert [i["fallos"] for i in cargar_intentos(ruta)] == [2, 1]


# --- el escritor ---------------------------------------------------------------


def test_el_escritor_guarda_lo_que_se_le_anota_y_en_orden(tmp_path):
    escritor = EscritorDeIntentos(tmp_path / NOMBRE_DEL_ARCHIVO)
    escritor.arrancar()
    for fallos in (3, 2, 1):
        escritor.anotar(intento(fallos))
    assert escritor.vaciar()
    escritor.detener()
    assert [i["fallos"] for i in escritor.guardados()] == [3, 2, 1]


def test_anotar_no_escribe_en_el_hilo_que_llama(tmp_path):
    """Es lo unico que se llama desde el hilo de analisis."""
    hilos = []
    escritor = EscritorDeIntentos(tmp_path / NOMBRE_DEL_ARCHIVO)
    original = escritor._trabajar

    def espiar():
        hilos.append(threading.current_thread().name)
        original()

    escritor._trabajar = espiar
    escritor.arrancar()
    escritor.anotar(intento())
    assert escritor.vaciar()
    escritor.detener()
    assert hilos == ["intentos"]


def test_sin_arrancar_anotar_no_falla_ni_escribe(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    EscritorDeIntentos(ruta).anotar(intento())
    assert not ruta.exists()


def test_detener_escribe_lo_que_quedaba_encolado(tmp_path):
    escritor = EscritorDeIntentos(tmp_path / NOMBRE_DEL_ARCHIVO)
    escritor.anotar(intento(4))
    escritor.arrancar()
    escritor.detener()
    assert [i["fallos"] for i in escritor.guardados()] == [4]


def test_arrancar_y_detener_se_pueden_repetir(tmp_path):
    escritor = EscritorDeIntentos(tmp_path / NOMBRE_DEL_ARCHIVO)
    escritor.detener()
    escritor.arrancar()
    escritor.arrancar()
    escritor.detener()
    escritor.detener()


def test_un_fallo_de_disco_no_mata_el_hilo_y_se_dice_una_vez(tmp_path, caplog):
    carpeta = tmp_path / "no_existe"
    escritor = EscritorDeIntentos(carpeta / NOMBRE_DEL_ARCHIVO)
    escritor.arrancar()
    escritor.anotar(intento(1))
    escritor.anotar(intento(2))
    assert escritor.vaciar()
    assert len([r for r in caplog.records if "intentos" in r.getMessage()]) == 1
    # El hilo sigue vivo: en cuanto el disco vuelve, guarda.
    carpeta.mkdir()
    escritor.anotar(intento(3))
    assert escritor.vaciar()
    escritor.detener()
    assert [i["fallos"] for i in escritor.guardados()] == [3]


# --- la sesion de practica -----------------------------------------------------


def test_un_ejercicio_terminado_queda_en_disco_con_su_fecha(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    practica, libreta = practica_con_libreta(ruta, reloj=lambda: datetime(2026, 12, 14, 18, 30, 5))
    ejercicio = practica.generar("escala", tempo=70)
    practica.iniciar(ejercicio, con_metronomo=False)
    Guitarrista(practica).completar(fallando_la_primera=1)
    assert libreta.vaciar()
    practica.detener()
    libreta.detener()

    assert cargar_intentos(ruta) == [
        {
            "ejercicio": ejercicio.clave,
            "tempo": 70,
            "notas": len(ejercicio.notas),
            "aciertos_a_la_primera": len(ejercicio.notas) - 1,
            "fallos": 1,
            "con_ayuda": 0,
            "cuando": "2026-12-14T18:30:05",
        }
    ]


def test_al_volver_a_arrancar_los_intentos_guardados_son_anteriores(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    practica, libreta = practica_con_libreta(ruta)
    ejercicio = practica.generar("escala")
    practica.iniciar(ejercicio, con_metronomo=False)
    Guitarrista(practica).completar(fallando_la_primera=2)
    assert libreta.vaciar()
    practica.detener()
    libreta.detener()

    # Otro arranque del servidor: sesion y libreta nuevas, mismo archivo.
    otra, otra_libreta = practica_con_libreta(ruta)
    otra.iniciar(otra.generar("escala"), con_metronomo=False)
    anteriores = otra.estado()["intentos_anteriores"]
    assert [i["fallos"] for i in anteriores] == [2]
    otra.detener()
    otra_libreta.detener()


def test_sin_libreta_no_se_escribe_nada_y_el_intento_trae_fecha(tmp_path):
    from tests.test_sesion_practica import practica_sin_hilo

    practica = practica_sin_hilo()
    ejercicio = practica.generar("escala")
    practica.iniciar(ejercicio, con_metronomo=False)
    Guitarrista(practica).completar()
    practica.iniciar(ejercicio, con_metronomo=False)
    (anterior,) = practica.estado()["intentos_anteriores"]
    datetime.fromisoformat(anterior["cuando"])
    practica.detener()
    assert list(tmp_path.iterdir()) == []


def test_la_sesion_solo_carga_los_ultimos_que_caben_en_memoria(tmp_path, monkeypatch):
    import servidor.ejercicios as modulo

    monkeypatch.setattr(modulo, "MAXIMO_DE_INTENTOS_RECORDADOS", 2)
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    practica, libreta = practica_con_libreta(ruta)
    clave = practica.generar("escala").clave
    libreta.detener()
    guardar_intentos([intento(f, clave) for f in (3, 2, 1)], ruta)

    otra, otra_libreta = practica_con_libreta(ruta)
    otra.iniciar(otra.generar("escala"), con_metronomo=False)
    assert [i["fallos"] for i in otra.estado()["intentos_anteriores"]] == [2, 1]
    otra.detener()
    otra_libreta.detener()


# --- Etapa 4i: los cambios de acorde tambien dejan intento ----------------------


def intento_de_cambios(medio: float | None = 1.5) -> dict:
    return {
        "ejercicio": "cambios_do_sol",
        "tempo": 60,
        "acordes": 8,
        "logrados": 8,
        "a_la_primera": 6,
        "tiempo_medio_de_cambio_s": medio,
        "cuando": "2026-12-15T10:00:00",
    }


def terminar_los_cambios(practica: SesionPractica) -> None:
    """Da por tocados todos los acordes y deja pasar un cuadro por la sesion.

    El detector de acordes tiene sus pruebas; aqui se alimenta al evaluador con
    acordes ya reconocidos, cada uno tras un silencio y un segundo despues del
    anterior, y se comprueba lo que hace la sesion al verlo terminado.
    """
    from nucleo.analisis.acordes import ResultadoAcorde

    evaluador = practica._evaluador_cambios
    instante = 0.0
    for _ in range(200):
        estado = evaluador.estado
        if estado.completado:
            break
        for _ in range(5):
            evaluador.procesar(ResultadoAcorde(estado="silencio", nivel_db=-80.0), instante)
            instante += 0.021
        midis = evaluador.midis_esperados
        for _ in range(48):
            evaluador.procesar(
                ResultadoAcorde(
                    estado="completo",
                    nivel_db=-30.0,
                    presencias={m: 0.8 for m in midis},
                    faltan=(),
                ),
                instante,
            )
            instante += 0.021
    assert evaluador.estado.completado
    practica._observar(None, instante)


def test_un_intento_de_cambios_se_guarda_y_se_lee(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    guardar_intentos([intento_de_cambios(), intento_de_cambios(None), intento(1)], ruta)
    assert cargar_intentos(ruta) == [intento_de_cambios(), intento_de_cambios(None), intento(1)]


def test_un_intento_de_cambios_con_mala_forma_se_salta(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    malos = [
        {**intento_de_cambios(), "tiempo_medio_de_cambio_s": "rapido"},
        {**intento_de_cambios(), "tiempo_medio_de_cambio_s": True},
        {k: v for k, v in intento_de_cambios().items() if k != "logrados"},
    ]
    ruta.write_text(
        json.dumps({"version": 1, "intentos": [*malos, intento_de_cambios()]}), encoding="utf-8"
    )
    assert cargar_intentos(ruta) == [intento_de_cambios()]


def test_terminar_un_ejercicio_de_cambios_deja_su_intento(tmp_path):
    ruta = tmp_path / NOMBRE_DEL_ARCHIVO
    practica, libreta = practica_con_libreta(ruta, reloj=lambda: datetime(2026, 12, 15, 9, 0, 0))
    ejercicio = practica.generar("cambios", repeticiones=2)
    practica.iniciar(ejercicio, con_metronomo=False)
    assert practica.estado()["intentos_anteriores"] == []
    terminar_los_cambios(practica)
    # El que se acaba de terminar no es un anterior.
    assert practica.estado()["intentos_anteriores"] == []
    assert libreta.vaciar()

    practica.iniciar(ejercicio, con_metronomo=False)
    (anterior,) = practica.estado()["intentos_anteriores"]
    assert anterior["ejercicio"] == ejercicio.clave
    assert anterior["acordes"] == anterior["logrados"] == len(ejercicio.acordes)
    assert anterior["tiempo_medio_de_cambio_s"] > 0
    assert anterior["cuando"] == "2026-12-15T09:00:00"
    assert "notas" not in anterior
    practica.detener()
    libreta.detener()
    assert cargar_intentos(ruta) == [anterior]


def test_un_ejercicio_de_cambios_se_apunta_una_sola_vez(tmp_path):
    practica, libreta = practica_con_libreta(tmp_path / NOMBRE_DEL_ARCHIVO)
    ejercicio = practica.generar("cambios", repeticiones=2)
    practica.iniciar(ejercicio, con_metronomo=False)
    terminar_los_cambios(practica)
    for instante in (100.0, 100.1, 100.2):
        practica._observar(None, instante)
    practica.iniciar(ejercicio, con_metronomo=False)
    assert len(practica.estado()["intentos_anteriores"]) == 1
    practica.detener()
    libreta.detener()


def test_los_cambios_a_medias_no_dejan_intento(tmp_path):
    practica, libreta = practica_con_libreta(tmp_path / NOMBRE_DEL_ARCHIVO)
    ejercicio = practica.generar("cambios", repeticiones=2)
    practica.iniciar(ejercicio, con_metronomo=False)
    practica._observar(None, 0.0)
    practica.iniciar(ejercicio, con_metronomo=False)
    assert practica.estado()["intentos_anteriores"] == []
    practica.detener()
    libreta.detener()
