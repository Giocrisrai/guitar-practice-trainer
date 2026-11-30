"""Los endpoints y el WebSocket del carril: el puente entre la sesion y el navegador.

Mismo doble de captura y misma `SalidaAudio` de mentira que
`tests/test_app_ejercicios.py`: ninguna prueba abre el dispositivo de audio real.
"""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from nucleo.captura import NOMBRE_ROCKSMITH, DispositivoAudio
from nucleo.gemelo.salida import SalidaCapturada
from servidor.app import crear_app
from servidor.configuracion import Configuracion
from servidor.piezas import SesionCarril
from servidor.sesion import Sesion

# El servidor solo atiende peticiones dirigidas a localhost (ver
# `guardia_de_peticiones`), asi que las pruebas llaman por localhost y no por el
# "testserver" que pone TestClient de serie: probar contra un anfitrion que el
# servidor de verdad rechazaria seria probar otro servidor.
BASE_LOCAL = "http://127.0.0.1:8420"

# Y los WebSocket se piden con la URL ENTERA: `websocket_connect` de Starlette no
# mira el `base_url` del cliente, resuelve las rutas relativas contra
# "ws://testserver" y manda ese `Host`, que el guardia rechaza con razon (lo
# rechazaria tambien el servidor de verdad).
WS_LOCAL = "ws://127.0.0.1:8420"

CABLE = DispositivoAudio(3, NOMBRE_ROCKSMITH, 1, 48000.0)
FS = 48000


class CapturaFalsa:
    def __init__(self, **kwargs):
        self.ultimo_error = None
        self.latencia_ms = 12.0
        self.total_capturado = 0

    def iniciar(self) -> bool:
        return True

    def detener(self) -> None:
        pass

    def leer_ventana(self, n: int):
        self.total_capturado += n
        t = np.arange(n) / FS
        return (0.3 * np.sin(2 * np.pi * 82.41 * t)).astype(np.float32)


@pytest.fixture
def cliente(tmp_path):
    sesion = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion.iniciar()
    # La salida del fondo, capturada: desde que `/api/piezas/iniciar` carga el
    # acompanamiento solo, un carril sin ella intenta abrir el dispositivo de
    # audio DE VERDAD en la primera instantanea de cada pasada. Esta prueba no
    # va de audio y no tiene por que tocarlo.
    carril = SesionCarril(
        sesion, salida_fondo=SalidaCapturada(fallar_al_abrir=True).salida
    )
    app = crear_app(sesion, carril=carril)
    app.state.ruta_config = tmp_path / "config.json"
    with TestClient(app, base_url=BASE_LOCAL) as cliente:
        yield cliente
    carril.detener()
    sesion.detener()


def test_desde_ejercicio_devuelve_una_pieza_con_cuerda_y_traste(cliente):
    respuesta = cliente.post(
        "/api/piezas/desde-ejercicio",
        json={"familia": "escala", "parametros": {"tipo": "mayor"}},
    )
    assert respuesta.status_code == 200
    pieza = respuesta.json()
    assert pieza["notas"]
    primera = pieza["notas"][0]
    assert 1 <= primera["cuerda"] <= 6
    assert primera["traste"] >= 0
    assert primera["inicio_pulsos"] == 0.0


def test_una_familia_inexistente_da_400_y_no_500(cliente):
    respuesta = cliente.post("/api/piezas/desde-ejercicio", json={"familia": "solfeo"})
    assert respuesta.status_code == 400
    assert "solfeo" in respuesta.json()["detail"]


def test_un_parametro_mal_escrito_da_400(cliente):
    respuesta = cliente.post(
        "/api/piezas/desde-ejercicio",
        json={"familia": "escala", "parametros": {"traste_minimo": "x"}},
    )
    assert respuesta.status_code == 400


def test_iniciar_devuelve_la_pieza_y_el_estado_no_la_repite(cliente):
    respuesta = cliente.post(
        "/api/piezas/iniciar",
        json={"familia": "lectura", "parametros": {"repeticiones": 3}},
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["pieza"]["notas"]
    estado = cliente.get("/api/piezas/estado").json()
    assert "pieza" not in estado
    assert estado["indice_actual"] == 0
    cliente.post("/api/piezas/detener")


def test_el_estado_trae_el_instante_para_que_el_navegador_interpole(cliente):
    cliente.post("/api/piezas/iniciar", json={"familia": "lectura", "parametros": {"repeticiones": 2}})
    estado = cliente.get("/api/piezas/estado").json()
    assert "instante_s" in estado
    assert "pausado" in estado
    cliente.post("/api/piezas/detener")


def test_el_modulo_carril_aparece_junto_a_los_otros(cliente):
    claves = [m["clave"] for m in cliente.get("/api/modulos").json()]
    assert {"afinador", "ejercicios", "carril"} <= set(claves)


def test_el_websocket_emite_estado_sin_la_pieza(cliente):
    cliente.post(
        "/api/piezas/iniciar",
        json={"familia": "lectura", "parametros": {"repeticiones": 2}},
    )
    with cliente.websocket_connect(WS_LOCAL + "/ws/piezas") as ws:
        mensaje = ws.receive_json()
    assert "pieza" not in mensaje
    assert "instante_s" in mensaje
    assert "pausado" in mensaje
    cliente.post("/api/piezas/detener")


def test_el_websocket_etiqueta_los_paquetes_con_el_arranque_de_la_pieza(cliente):
    """El paquete dice de que arranque habla, y es el mismo que devolvio `iniciar`.

    Sin esto el navegador no puede distinguir un paquete de la pieza que acaba de
    pedir de uno de la anterior que todavia venia por el canal, y acaba pintando
    el resumen de una pieza sobre otra.
    """
    arranque = cliente.post(
        "/api/piezas/iniciar",
        json={"familia": "lectura", "parametros": {"repeticiones": 2}},
    ).json()["arranque"]
    with cliente.websocket_connect(WS_LOCAL + "/ws/piezas") as ws:
        mensaje = ws.receive_json()
    assert mensaje["arranque"] == arranque
    assert cliente.get("/api/piezas/estado").json()["arranque"] == arranque

    cliente.post("/api/piezas/detener")
    assert cliente.get("/api/piezas/estado").json()["arranque"] == 0


def test_cambiar_de_afinacion_detiene_el_carril(cliente):
    """La spec §7, aplicada tambien cuando la afinacion cambia a mitad de pieza.

    Una pieza escrita en otra afinacion que la activa se rechaza con 400 al
    iniciar; pero el perfil tambien se puede cambiar con la pieza ya en marcha, y
    entonces el carril seguia dibujando los trastes de la afinacion vieja y todas
    las notas restantes salian falladas sin que nada lo explicara.
    """
    inicio = cliente.post(
        "/api/piezas/iniciar", json={"familia": "lectura", "parametros": {"repeticiones": 2}}
    )
    assert inicio.status_code == 200
    assert inicio.json()["pieza"]["perfil"] == "guitarra_estandar"

    respuesta = cliente.put("/api/config", json={"perfil": "bajo_4"})
    assert respuesta.status_code == 200

    estado = cliente.get("/api/piezas/estado").json()
    assert estado["total"] == 0
    assert estado["arranque"] == 0


def test_cambiar_otra_cosa_de_la_configuracion_no_detiene_el_carril(cliente):
    """Solo la afinacion detiene la pieza: el umbral de ruido o el dispositivo no.

    Detener el carril con cualquier PUT convertiria un ajuste de volumen en una
    pieza perdida.
    """
    inicio = cliente.post(
        "/api/piezas/iniciar", json={"familia": "lectura", "parametros": {"repeticiones": 2}}
    )
    arranque = inicio.json()["arranque"]

    assert cliente.put("/api/config", json={"umbral_ruido_dbfs": -42.0}).status_code == 200

    estado = cliente.get("/api/piezas/estado").json()
    assert estado["total"] > 0
    assert estado["arranque"] == arranque
    cliente.post("/api/piezas/detener")


class CarrilQueNoEsperaNotas:
    """Doble con lo UNICO que `/api/diagnostico` le pregunta al carril.

    Un doble y no una pasada de verdad porque lo que se vigila aqui es el cable
    entre las dos piezas: que el endpoint le pregunte al carril si la sesion
    espera notas y se lo pase al diagnostico. Que el carril contesta bien lo
    vigila `tests/test_sesion_carril.py`, y que el diagnostico hace lo correcto
    con la respuesta, `tests/test_diagnostico.py`.
    """

    esperando_notas = False


def test_el_endpoint_del_diagnostico_le_pasa_si_la_sesion_espera_notas(cliente):
    """Sin esto, el aviso naranja «sube el volumen de la guitarra» seguia saliendo
    con la pasada ya terminada: la regla existia y nadie se la contaba."""
    visto = {}
    sesion = cliente.app.state.sesion
    original = sesion.diagnostico

    def espia(nivel_db=None, esperando_notas=True):
        visto["esperando_notas"] = esperando_notas
        return original(nivel_db, esperando_notas)

    sesion.diagnostico = espia
    try:
        assert cliente.get("/api/diagnostico").status_code == 200
        assert visto["esperando_notas"] is True, "sin pieza, el usuario puede estar tocando"

        cliente.app.state.carril = CarrilQueNoEsperaNotas()
        assert cliente.get("/api/diagnostico").status_code == 200
        assert visto["esperando_notas"] is False
    finally:
        del sesion.diagnostico


class TestLaFamiliaDeCambiosEnElCarril:
    """«Cambios de acorde» es elegible en el selector del carril, porque el carril
    se alimenta del mismo catalogo (`/api/ejercicios/familias`).

    Y devolvia 200 con una pieza VACIA: `pieza_desde_ejercicio` solo recorria
    `ejercicio.notas`, que en un ejercicio de acordes esta vacio. El alumno veia
    cuatro segundos de cuenta atras y despues un lienzo en blanco con un informe
    vacio, sin un solo mensaje. Ahora los acordes se traducen a grupos de notas
    simultaneas, que es lo que el carril sabe cobrar.
    """

    def test_desde_ejercicio_trae_el_acorde_como_notas_simultaneas(self, cliente):
        respuesta = cliente.post(
            "/api/piezas/desde-ejercicio",
            json={"familia": "cambios", "parametros": {"repeticiones": 1}},
        )
        assert respuesta.status_code == 200
        notas = respuesta.json()["notas"]
        assert notas, "una pieza de acordes no puede salir vacia"
        del_primer_acorde = [n for n in notas if n["inicio_pulsos"] == 0.0]
        assert len(del_primer_acorde) > 1, "un acorde son varias notas a la vez"

    def test_iniciar_arranca_una_pieza_de_verdad(self, cliente):
        respuesta = cliente.post(
            "/api/piezas/iniciar",
            json={"familia": "cambios", "parametros": {"repeticiones": 1}},
        )
        assert respuesta.status_code == 200
        cuerpo = respuesta.json()
        assert cuerpo["pieza"]["notas"]
        assert cuerpo["total"] == len(cuerpo["pieza"]["notas"])
        # Y no sale terminada antes de empezar, que es lo que pasaba con cero notas.
        assert cuerpo["completado"] is False
        cliente.post("/api/piezas/detener")


class TestElCatalogoDeAcordes:
    """`/api/ejercicios/acordes`: lo que el selector necesita para no escribir
    nada a mano. Las claves que publica `familias` son identificadores (`do`,
    `la_menor`) y no se le pueden mostrar a nadie."""

    def test_publica_los_ocho_con_nombre_y_digitacion(self, cliente):
        respuesta = cliente.get("/api/ejercicios/acordes")
        assert respuesta.status_code == 200
        catalogo = respuesta.json()
        assert len(catalogo) == 8
        primero = catalogo[0]
        assert primero["clave"] == "do"
        assert primero["nombre"] == "Do mayor"
        # La misma forma que ya viaja en el estado del ejercicio de cambios: el
        # diagrama que se dibuja mientras tocas sirve tambien para elegir.
        assert set(primero) >= {"clave", "nombre", "posiciones", "midis", "nombres", "pulsos"}
        assert len(primero["posiciones"]) == len(primero["midis"])
        cuerdas = {p["cuerda"] for p in primero["posiciones"]}
        assert cuerdas == {5, 4, 3, 2, 1}, "el Do abierto no toca la sexta"

    def test_las_claves_son_las_mismas_que_publica_la_familia(self, cliente):
        """Si las dos listas se separan, el selector ofrece un acorde que
        `generar_cambios` rechaza, o se calla uno que acepta."""
        catalogo = cliente.get("/api/ejercicios/acordes").json()
        familias = cliente.get("/api/ejercicios/familias").json()
        cambios = next(f for f in familias if f["clave"] == "cambios")
        assert sorted(a["clave"] for a in catalogo) == sorted(cambios["tipos"])


def test_una_pieza_ya_abierta_se_vuelve_a_pedir_por_su_huella(cliente):
    """La MISMA, con sus notas: un ejercicio al azar no sale dos veces igual."""
    from nucleo.historial.registro import huella_de_la_pieza

    primera = cliente.post(
        "/api/piezas/iniciar",
        json={"familia": "lectura", "parametros": {"repeticiones": 8}},
    ).json()["pieza"]
    huella = huella_de_la_pieza(cliente.app.state.carril._pieza)
    respuesta = cliente.post(
        "/api/piezas/iniciar",
        json={
            "huella": huella,
            "plan": {"primer_compas": 1, "ultimo_compas": 1, "factor_tempo": 0.7, "en_bucle": True},
        },
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["pieza"]["notas"] == primera["notas"]
    assert respuesta.json()["ultimo_compas"] == 1
    cliente.post("/api/piezas/detener")


@pytest.mark.parametrize(
    "cuerpo", [{"huella": "00000000"}, {"huella": 7}, {"huella": "x", "familia": "lectura"}]
)
def test_una_huella_que_no_se_tiene_da_400(cliente, cuerpo):
    assert cliente.post("/api/piezas/iniciar", json=cuerpo).status_code == 400
