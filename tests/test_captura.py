import numpy as np
import pytest

from nucleo.captura import (
    NOMBRE_ROCKSMITH,
    BufferCircular,
    CapturaAudio,
    DispositivoAudio,
    buscar_rocksmith,
)


def test_el_buffer_devuelve_none_hasta_tener_suficiente():
    buffer = BufferCircular(capacidad=100)
    buffer.escribir(np.arange(10, dtype=np.float32))
    assert buffer.leer_ultimas(20) is None


def test_el_buffer_devuelve_las_ultimas_muestras_en_orden():
    buffer = BufferCircular(capacidad=100)
    buffer.escribir(np.arange(50, dtype=np.float32))
    np.testing.assert_array_equal(buffer.leer_ultimas(5), np.arange(45, 50))


def test_el_buffer_sobrescribe_lo_mas_antiguo_al_dar_la_vuelta():
    """Perder muestras viejas es el comportamiento correcto: solo importa el presente."""
    buffer = BufferCircular(capacidad=10)
    buffer.escribir(np.arange(15, dtype=np.float32))
    np.testing.assert_array_equal(buffer.leer_ultimas(10), np.arange(5, 15))


def test_el_buffer_maneja_una_escritura_mayor_que_su_capacidad():
    buffer = BufferCircular(capacidad=8)
    buffer.escribir(np.arange(20, dtype=np.float32))
    np.testing.assert_array_equal(buffer.leer_ultimas(8), np.arange(12, 20))


def test_el_buffer_es_continuo_tras_varias_vueltas():
    buffer = BufferCircular(capacidad=16)
    for inicio in range(0, 100, 5):
        buffer.escribir(np.arange(inicio, inicio + 5, dtype=np.float32))
    np.testing.assert_array_equal(buffer.leer_ultimas(4), np.arange(96, 100))


def test_no_se_puede_pedir_mas_que_la_capacidad():
    buffer = BufferCircular(capacidad=10)
    buffer.escribir(np.arange(10, dtype=np.float32))
    assert buffer.leer_ultimas(11) is None


def test_reconoce_el_rocksmith_entre_otros_dispositivos():
    dispositivos = [
        DispositivoAudio(0, "MacBook Pro Microphone", 1, 48000.0),
        DispositivoAudio(1, "ZoomAudioDevice", 2, 48000.0),
        DispositivoAudio(3, NOMBRE_ROCKSMITH, 1, 48000.0),
    ]
    encontrado = buscar_rocksmith(dispositivos)
    assert encontrado is not None
    assert encontrado.indice == 3


def test_sin_rocksmith_devuelve_none():
    dispositivos = [DispositivoAudio(0, "MacBook Pro Microphone", 1, 48000.0)]
    assert buscar_rocksmith(dispositivos) is None


class StreamFalso:
    """Doble de sounddevice.InputStream para probar el hilo sin hardware."""

    def __init__(self, callback, **kwargs):
        self.callback = callback
        self.latency = 0.012
        self.cerrado = False

    def start(self):
        pass

    def stop(self):
        pass

    def close(self):
        self.cerrado = True

    def entregar(self, bloque: np.ndarray):
        """Simula que CoreAudio entrega un bloque."""
        self.callback(bloque.reshape(-1, 1), len(bloque), None, None)


def test_la_captura_acumula_los_bloques_entregados():
    creados = []

    def abrir(callback, **kwargs):
        stream = StreamFalso(callback, **kwargs)
        creados.append(stream)
        return stream

    captura = CapturaAudio(indice_dispositivo=3, capacidad_buffer=4096, abrir_stream=abrir)
    captura.iniciar()
    for _ in range(4):
        creados[0].entregar(np.full(512, 0.25, dtype=np.float32))

    ventana = captura.leer_ventana(2048)
    assert ventana is not None
    assert ventana.shape == (2048,)
    assert ventana.dtype == np.float32
    assert np.allclose(ventana, 0.25)
    captura.detener()
    assert creados[0].cerrado is True


def test_la_ganancia_multiplica_la_senal():
    """El cable entrega nivel bajo: la ganancia digital es parte del diseño."""
    creados = []

    def abrir(callback, **kwargs):
        stream = StreamFalso(callback, **kwargs)
        creados.append(stream)
        return stream

    captura = CapturaAudio(
        indice_dispositivo=3, capacidad_buffer=4096, ganancia=4.0, abrir_stream=abrir
    )
    captura.iniciar()
    creados[0].entregar(np.full(1024, 0.1, dtype=np.float32))
    assert np.allclose(captura.leer_ventana(1024), 0.4)
    captura.detener()


def test_la_latencia_se_reporta_en_milisegundos():
    captura = CapturaAudio(
        indice_dispositivo=3, abrir_stream=lambda callback, **kw: StreamFalso(callback)
    )
    captura.iniciar()
    assert captura.latencia_ms == pytest.approx(12.0, abs=0.1)
    captura.detener()


def test_un_fallo_al_abrir_se_guarda_en_lugar_de_reventar():
    def abrir_que_falla(callback, **kwargs):
        raise OSError("Device unavailable")

    captura = CapturaAudio(indice_dispositivo=99, abrir_stream=abrir_que_falla)
    captura.iniciar()
    assert captura.activa is False
    assert "Device unavailable" in captura.ultimo_error


# --- Etapa 4c: leer el audio seguido, para grabarlo ---------------------------


def test_leer_desde_encadena_los_bloques_sin_repetir_ni_saltar():
    """Bloques de tamano desigual, lecturas a destiempo y varias vueltas al
    buffer: lo leido, puesto en fila, es exactamente lo escrito.
    """
    # Capacidad de sobra para el retraso del lector (como mucho unas lecturas
    # saltadas de 30 muestras) y corta para que el buffer de muchas vueltas.
    buffer = BufferCircular(capacidad=1000)
    generador = np.random.default_rng(7)
    escrito: list[np.ndarray] = []
    leido: list[np.ndarray] = []
    visto = 0
    siguiente = 0
    for _ in range(400):
        n = int(generador.integers(1, 30))
        bloque = np.arange(siguiente, siguiente + n, dtype=np.float32)
        siguiente += n
        buffer.escribir(bloque)
        escrito.append(bloque)
        if generador.random() < 0.6:
            trozo, visto = buffer.leer_desde(visto)
            leido.append(trozo)
    trozo, visto = buffer.leer_desde(visto)
    leido.append(trozo)

    assert visto == buffer.total_escrito
    assert np.array_equal(np.concatenate(leido), np.concatenate(escrito))


def test_leer_desde_sin_nada_nuevo_devuelve_vacio():
    buffer = BufferCircular(capacidad=100)
    buffer.escribir(np.arange(10, dtype=np.float32))
    _, visto = buffer.leer_desde(0)
    trozo, otra_vez = buffer.leer_desde(visto)
    assert trozo.size == 0
    assert otra_vez == visto == 10


def test_leer_desde_tras_un_paron_devuelve_lo_que_queda_y_se_pone_al_dia():
    """Si se escribio mas de lo que cabe, lo viejo ya no existe: se entrega lo
    ultimo y el total queda al dia para la lectura siguiente.
    """
    buffer = BufferCircular(capacidad=100)
    buffer.escribir(np.arange(250, dtype=np.float32))
    trozo, visto = buffer.leer_desde(0)
    assert visto == 250
    assert np.array_equal(trozo, np.arange(150, 250, dtype=np.float32))


def test_leer_desde_con_un_total_de_otro_buffer_no_inventa_audio():
    """Al reabrir el dispositivo el contador vuelve a cero: el total viejo es
    mayor que el nuevo, y la respuesta es nada y desde donde volver a contar.
    """
    buffer = BufferCircular(capacidad=100)
    buffer.escribir(np.arange(10, dtype=np.float32))
    trozo, visto = buffer.leer_desde(5000)
    assert trozo.size == 0
    assert visto == 10


def test_leer_desde_no_se_descuadra_con_el_callback_escribiendo_a_la_vez():
    """Un lector que encadena lecturas mientras otro hilo escribe no ve nunca un
    trozo repetido ni un salto, con el buffer dando ocho vueltas.

    LO QUE ESTA PRUEBA NO DEMUESTRA: que haga falta publicar (posicion, total) en
    una sola tupla. Se comprobo por mutacion -leyendo los dos campos por
    separado- y sigue pasando, incluso con el intervalo de cambio de hilo a un
    microsegundo: CPython no cambia de hilo entre dos asignaciones seguidas, asi
    que ahi el descuadre no llega a ocurrir. La tupla es la forma de no depender
    de ese detalle del interprete, y eso no se puede probar desde aqui.
    """
    import threading

    import time

    buffer = BufferCircular(capacidad=48000)
    total = 400_000
    bloque = 512
    # Hasta donde ha leido el lector, para que el escritor no le saque mas de
    # medio buffer: lo que se prueba es que la marca no se descuadra, no que
    # pasa cuando el lector se queda un segundo entero sin leer.
    leido_hasta = [0]

    def escribir():
        for inicio in range(0, total, bloque):
            while inicio - leido_hasta[0] > 20_000:
                time.sleep(0)
            buffer.escribir(np.arange(inicio, inicio + bloque, dtype=np.float32))

    hilo = threading.Thread(target=escribir)
    leido: list[np.ndarray] = []
    visto = 0
    hilo.start()
    while hilo.is_alive():
        trozo, visto = buffer.leer_desde(visto)
        leido_hasta[0] = visto
        leido.append(trozo)
    hilo.join()
    trozo, visto = buffer.leer_desde(visto)
    leido.append(trozo)

    todo = np.concatenate(leido)
    # Float32 representa exactos los enteros hasta 2^24, de sobra para 400 000.
    assert np.array_equal(todo, np.arange(todo.size, dtype=np.float32))
    assert todo.size == buffer.total_escrito


def test_la_captura_deja_leer_seguido_lo_que_entrega_el_callback():
    captura = CapturaAudio(indice_dispositivo=3, abrir_stream=lambda callback, **kw: None)
    bloque = np.arange(8, dtype=np.float32).reshape(-1, 1)
    captura._callback(bloque, 8, None, None)
    captura._callback(bloque + 8, 8, None, None)
    trozo, visto = captura.leer_desde(0)
    assert np.array_equal(trozo, np.arange(16, dtype=np.float32))
    assert visto == captura.total_capturado == 16
