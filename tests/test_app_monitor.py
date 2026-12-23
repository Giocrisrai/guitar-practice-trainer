"""Las puertas HTTP del monitor: GET y POST /api/monitor."""

from fastapi.testclient import TestClient

from nucleo.monitor import Monitor
from servidor.app import crear_app
from tests.test_monitor import Banco


def cliente(banco: Banco):
    from servidor.configuracion import Configuracion
    from servidor.sesion import Sesion

    # Una sesion que nunca arranca su hilo: aqui solo cuenta el monitor.
    sesion = Sesion(Configuracion(), listar=lambda: [], crear_captura=lambda **kw: None)
    monitor = Monitor(banco.fuente, lambda: banco.cable, abrir_stream=banco.abrir_stream)
    return TestClient(crear_app(sesion, monitor=monitor), base_url="http://localhost"), monitor


def test_empieza_apagado_y_en_limpio():
    http, _ = cliente(Banco())
    estado = http.get("/api/monitor").json()
    assert estado["encendido"] is False
    assert estado["sonido"] == "limpio"
    # Los del motor en Rust van detras y solo si esta compilado.
    assert [s["clave"] for s in estado["sonidos"]][:3] == ["limpio", "crunch", "distorsion"]


def test_encender_con_sonido_y_volumen_de_una_vez():
    banco = Banco()
    http, _ = cliente(banco)
    r = http.post("/api/monitor", json={"encendido": True, "sonido": "crunch", "volumen": 0.8})
    assert r.status_code == 200
    assert r.json()["encendido"] and r.json()["sonido"] == "crunch"
    assert r.json()["volumen"] == 0.8
    assert len(banco.streams) == 1
    assert http.post("/api/monitor", json={"encendido": False}).json()["encendido"] is False
    assert banco.streams[0].cerrado


def test_sin_el_cable_es_un_409_que_lo_explica():
    banco = Banco()
    banco.cable = False
    http, _ = cliente(banco)
    r = http.post("/api/monitor", json={"encendido": True})
    assert r.status_code == 409
    assert "cable" in r.json()["detail"]


def test_un_pedido_malo_no_cambia_nada():
    banco = Banco()
    http, monitor = cliente(banco)
    for cuerpo in (
        {"encendido": True, "sonido": "fuzz"},
        {"encendido": True, "volumen": 2},
        {"encendido": "si"},
        {"volumen": True},
    ):
        assert http.post("/api/monitor", json=cuerpo).status_code == 400
    assert banco.streams == []
    assert monitor.estado()["sonido"] == "limpio"
    assert monitor.estado()["volumen"] == 0.5
