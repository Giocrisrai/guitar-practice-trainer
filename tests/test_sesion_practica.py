import time

import numpy as np
import pytest

from nucleo.captura import NOMBRE_ROCKSMITH, DispositivoAudio
from nucleo.gemelo.salida import SalidaCapturada
from nucleo.musica import midi_a_frecuencia
from servidor.configuracion import Configuracion
from servidor.ejercicios import GENERADORES, SesionPractica
from servidor.sesion import Sesion

CABLE = DispositivoAudio(3, NOMBRE_ROCKSMITH, 1, 48000.0)
FS = 48000


def frecuencia_dominante(muestras: np.ndarray, fs: int = FS) -> float:
    """Frecuencia del pico del espectro, para comprobar que el tono suena donde debe."""
    espectro = np.abs(np.fft.rfft(np.asarray(muestras, dtype=np.float64)))
    return float(np.fft.rfftfreq(np.size(muestras), 1 / fs)[np.argmax(espectro)])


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


def practica(perfil: str = "guitarra_estandar") -> SesionPractica:
    sesion = Sesion(
        Configuracion(dispositivo=3, perfil=perfil),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion.iniciar()
    return SesionPractica(sesion, salida=SalidaCapturada().salida)


def test_las_seis_familias_estan_registradas():
    # "cambios" la anade la etapa 2b, y es la unica que produce acordes. "eco" la
    # anade la 4b: suena una nota y hay que encontrarla.
    assert set(GENERADORES) == {"escala", "arpegio", "intervalo", "lectura", "eco", "cambios"}


def test_generar_devuelve_un_ejercicio_de_la_familia_pedida():
    sesion = practica()
    ejercicio = sesion.generar("escala", raiz_midi=48, tipo="mayor")
    assert len(ejercicio) > 0
    assert "escala" in ejercicio.clave
    sesion.detener()


def test_el_ejercicio_hereda_el_perfil_activo_del_afinador():
    """Con el bajo enchufado, las notas pedidas tienen que estar en su mastil.

    El bajo de 4 cuerdas llega hasta E1 (MIDI 28) y no pasa de G3 (MIDI 55) en
    el traste 24; la guitarra estandar empieza en E2 (MIDI 40). Si el generador
    ignorase el perfil, pediria notas que el instrumento no tiene.
    """
    sesion = practica(perfil="bajo_4")
    ejercicio = sesion.generar("lectura")
    assert ejercicio.perfil == "bajo_4"
    assert all(28 <= nota.midi <= 55 for nota in ejercicio.notas)
    sesion.detener()


def test_quien_pide_un_perfil_concreto_manda_sobre_el_activo():
    sesion = practica(perfil="bajo_4")
    ejercicio = sesion.generar("lectura", perfil_clave="guitarra_estandar")
    assert ejercicio.perfil == "guitarra_estandar"
    sesion.detener()


def test_una_familia_inexistente_se_rechaza():
    sesion = practica()
    with pytest.raises(ValueError, match="familia"):
        sesion.generar("solfeo")
    sesion.detener()


def test_un_parametro_invalido_se_propaga_con_su_mensaje():
    sesion = practica()
    with pytest.raises(ValueError, match="escala"):
        sesion.generar("escala", tipo="inventada")
    sesion.detener()


def test_iniciar_suscribe_el_evaluador_al_flujo_de_audio():
    sesion = practica()
    ejercicio = sesion.generar("escala", traste_maximo=4)
    sesion.iniciar(ejercicio, con_metronomo=False)
    assert sesion.activa is True
    time.sleep(0.3)
    assert sesion.estado()["evaluacion"]["total"] == len(ejercicio)
    sesion.detener()


def test_detener_desuscribe_y_para_el_metronomo():
    sesion = practica()
    ejercicio = sesion.generar("escala", traste_maximo=4)
    sesion.iniciar(ejercicio)
    sesion.detener()
    assert sesion.activa is False
    assert sesion.ejercicio is None


def test_el_estado_sin_ejercicio_lo_dice_sin_reventar():
    sesion = practica()
    estado = sesion.estado()
    assert estado["ejercicio"] is None
    assert estado["evaluacion"] is None
    sesion.detener()


def test_el_estado_trae_ejercicio_evaluacion_e_informe():
    sesion = practica()
    ejercicio = sesion.generar("lectura", repeticiones=3, semilla=1)
    sesion.iniciar(ejercicio, con_metronomo=False)
    estado = sesion.estado()
    assert set(estado) >= {"ejercicio", "evaluacion", "informe", "metronomo"}
    sesion.detener()


def test_sin_salida_de_audio_el_ejercicio_arranca_igual_sin_metronomo():
    """La spec es explicita: quedarse sin altavoces degrada, no aborta."""
    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()

    sesion = SesionPractica(sesion_audio, salida=SalidaCapturada(fallar_al_abrir=True).salida)
    ejercicio = sesion.generar("lectura", repeticiones=2, semilla=1)
    estado = sesion.iniciar(ejercicio, con_metronomo=True)
    assert sesion.activa is True
    assert estado["metronomo"] is False
    sesion.detener()


def test_iniciar_dos_veces_reemplaza_el_ejercicio_anterior():
    sesion = practica()
    primero = sesion.generar("lectura", repeticiones=2, semilla=1)
    segundo = sesion.generar("lectura", repeticiones=5, semilla=2)
    sesion.iniciar(primero, con_metronomo=False)
    sesion.iniciar(segundo, con_metronomo=False)
    assert sesion.estado()["evaluacion"]["total"] == 5
    sesion.detener()


def test_detener_dos_veces_no_falla():
    sesion = practica()
    sesion.detener()
    sesion.detener()


def test_el_ejercicio_de_intervalos_hace_sonar_la_nota_de_referencia():
    """Spec §4.5 y §4.1: el software suena la referencia antes de pedir la nota
    objetivo. Sin eso el ejercicio de intervalos es uno de lectura con la
    respuesta escrita en pantalla, y el entrenamiento de oido no existe.
    """
    captura = SalidaCapturada()

    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    sesion = SesionPractica(
        sesion_audio, salida=captura.salida
    )
    ejercicio = sesion.generar("intervalo", repeticiones=3, semilla=1)
    assert ejercicio.notas[0].referencia_midi is not None

    sesion.iniciar(ejercicio, con_metronomo=False)
    for _ in range(100):
        if captura.bloques:
            break
        time.sleep(0.01)
    sesion.detener()

    assert len(captura.bloques) == 1
    esperada = midi_a_frecuencia(ejercicio.notas[0].referencia_midi)
    assert frecuencia_dominante(captura.muestras) == pytest.approx(esperada, rel=0.03)


def test_la_referencia_suena_una_sola_vez_por_nota():
    """Se pide al entrar en la nota, no en cada cuadro de analisis."""
    captura = SalidaCapturada()

    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    sesion = SesionPractica(
        sesion_audio, salida=captura.salida
    )
    ejercicio = sesion.generar("intervalo", repeticiones=3, semilla=2)
    sesion.iniciar(ejercicio, con_metronomo=False)
    time.sleep(0.5)  # unos 24 cuadros de analisis
    sesion.detener()

    assert len(captura.bloques) == 1


def test_el_ejercicio_de_lectura_no_hace_sonar_nada():
    """En lectura `referencia_midi` es None: no se abre la salida ni suena nada."""
    captura = SalidaCapturada()

    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    sesion = SesionPractica(
        sesion_audio, salida=captura.salida
    )
    ejercicio = sesion.generar("lectura", repeticiones=3, semilla=1)
    sesion.iniciar(ejercicio, con_metronomo=False)
    time.sleep(0.3)
    sesion.detener()

    assert captura.bloques == ()


def test_sin_salida_de_audio_el_ejercicio_de_intervalos_sigue_sin_tono():
    """Degrada suave, igual que el metronomo: la spec dice que quedarse sin
    altavoces no impide practicar.
    """
    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    sesion = SesionPractica(sesion_audio, salida=SalidaCapturada(fallar_al_abrir=True).salida)
    ejercicio = sesion.generar("intervalo", repeticiones=2, semilla=1)
    sesion.iniciar(ejercicio, con_metronomo=False)
    assert sesion.activa is True
    time.sleep(0.2)
    assert sesion.estado()["evaluacion"]["total"] == 2
    sesion.detener()


def test_al_perder_la_senal_el_metronomo_se_pausa_y_al_volver_se_reanuda():
    """Spec §5: al perder la senal el ejercicio se pausa. La otra mitad de la
    pausa (el temporizador de la ayuda) vive en el evaluador.
    """
    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.segundos_sin_senal = 0.05
    sesion_audio.iniciar()
    sesion = SesionPractica(sesion_audio, salida=SalidaCapturada().salida)
    ejercicio = sesion.generar("escala", traste_maximo=4)
    estado = sesion.iniciar(ejercicio)
    assert estado["metronomo"] is True

    # La captura falsa entrega una senoide a -10 dBFS: hay senal, nada se pausa.
    time.sleep(0.2)
    assert sesion.estado()["metronomo_pausado"] is False

    # Se desenchufa el cable: el hilo de analisis publica silencio.
    sesion_audio._listar = lambda: []
    for _ in range(200):
        if sesion.estado()["metronomo_pausado"]:
            break
        time.sleep(0.02)
    assert sesion.estado()["metronomo_pausado"] is True

    # Y al volver a aparecer, se reanuda solo.
    sesion_audio._listar = lambda: [CABLE]
    for _ in range(300):
        if not sesion.estado()["metronomo_pausado"]:
            break
        time.sleep(0.02)
    assert sesion.estado()["metronomo_pausado"] is False
    sesion.detener()


# --- Etapa 4b: el oido ---------------------------------------------------------


def practica_con_captura() -> tuple[SesionPractica, SalidaCapturada]:
    captura = SalidaCapturada()
    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    return SesionPractica(sesion_audio, salida=captura.salida), captura


def esperar_bloques(captura: SalidaCapturada, cuantos: int) -> None:
    for _ in range(200):
        if len(captura.bloques) >= cuantos:
            return
        time.sleep(0.01)


def test_el_eco_hace_sonar_la_misma_nota_que_pide():
    """En el eco la referencia ES la respuesta: lo que suena es lo que se toca."""
    sesion, captura = practica_con_captura()
    ejercicio = sesion.generar("eco", repeticiones=3, semilla=1)
    sesion.iniciar(ejercicio, con_metronomo=False)
    esperar_bloques(captura, 1)
    sesion.detener()

    assert len(captura.bloques) == 1
    esperada = midi_a_frecuencia(ejercicio.notas[0].midi)
    assert frecuencia_dominante(captura.muestras) == pytest.approx(esperada, rel=0.03)


def test_volver_a_oir_hace_sonar_otra_vez_la_referencia_de_la_nota_actual():
    """Sin esto la referencia suena seis decimas y no vuelve: buscar una nota de
    oido pide oirla mas de una vez.
    """
    sesion, captura = practica_con_captura()
    ejercicio = sesion.generar("intervalo", repeticiones=3, semilla=1)
    sesion.iniciar(ejercicio, con_metronomo=False)
    esperar_bloques(captura, 1)

    assert sesion.repetir_referencia() is True
    esperar_bloques(captura, 2)
    sesion.detener()

    assert len(captura.bloques) == 2
    esperada = midi_a_frecuencia(ejercicio.notas[0].referencia_midi)
    # Dos veces el mismo tono: cada mitad de lo escrito suena en la referencia.
    mitad = captura.bloques[0]
    assert frecuencia_dominante(captura.muestras[:mitad]) == pytest.approx(esperada, rel=0.03)
    assert frecuencia_dominante(captura.muestras[mitad:]) == pytest.approx(esperada, rel=0.03)


def test_volver_a_oir_no_hace_que_la_referencia_se_repita_sola_despues():
    """Repetir no es entrar en una nota nueva: no desarma el "ya sono"."""
    sesion, captura = practica_con_captura()
    sesion.iniciar(sesion.generar("eco", repeticiones=3, semilla=1), con_metronomo=False)
    esperar_bloques(captura, 1)
    sesion.repetir_referencia()
    esperar_bloques(captura, 2)
    time.sleep(0.4)  # unos veinte cuadros de analisis mas
    sesion.detener()

    assert len(captura.bloques) == 2


def test_volver_a_oir_sin_nada_que_repetir_dice_que_no_y_no_falla():
    sesion, captura = practica_con_captura()
    assert sesion.repetir_referencia() is False  # sin ejercicio

    sesion.iniciar(sesion.generar("lectura", repeticiones=2, semilla=1), con_metronomo=False)
    assert sesion.repetir_referencia() is False  # lectura no tiene referencia
    sesion.detener()

    sesion.iniciar(sesion.generar("cambios"), con_metronomo=False)
    assert sesion.repetir_referencia() is False  # los acordes tampoco
    sesion.detener()
    assert captura.bloques == ()


def test_el_estado_dice_si_hay_con_que_hacer_sonar_la_referencia():
    """Un ejercicio de oido sin altavoces no se puede hacer de oido, y la
    pantalla tiene que saberlo para escribir la nota en vez de callarla.
    """
    sesion, _ = practica_con_captura()
    assert sesion.estado()["referencia_disponible"] is False  # sin ejercicio

    sesion.iniciar(sesion.generar("eco", repeticiones=2, semilla=1), con_metronomo=False)
    assert sesion.estado()["referencia_disponible"] is True
    sesion.detener()

    sesion.iniciar(sesion.generar("lectura", repeticiones=2, semilla=1), con_metronomo=False)
    assert sesion.estado()["referencia_disponible"] is False
    sesion.detener()


def test_sin_salida_de_audio_el_eco_arranca_y_dice_que_no_hay_referencia():
    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    sesion = SesionPractica(sesion_audio, salida=SalidaCapturada(fallar_al_abrir=True).salida)
    sesion.iniciar(sesion.generar("eco", repeticiones=2, semilla=1), con_metronomo=False)

    assert sesion.activa is True
    assert sesion.estado()["referencia_disponible"] is False
    assert sesion.repetir_referencia() is False
    sesion.detener()


def test_de_oido_la_ayuda_por_tiempo_espera_mas():
    """La ayuda de un ejercicio de oido escribe la respuesta, asi que tarda mas."""
    from nucleo.ejercicios.evaluacion import SEGUNDOS_PARA_AYUDA, SEGUNDOS_PARA_AYUDA_DE_OIDO

    assert SEGUNDOS_PARA_AYUDA_DE_OIDO > SEGUNDOS_PARA_AYUDA
    sesion, _ = practica_con_captura()
    sesion.iniciar(sesion.generar("eco", repeticiones=2, semilla=1), con_metronomo=False)
    assert sesion._evaluador.segundos_para_ayuda == SEGUNDOS_PARA_AYUDA_DE_OIDO
    sesion.detener()
    sesion.iniciar(sesion.generar("lectura", repeticiones=2, semilla=1), con_metronomo=False)
    assert sesion._evaluador.segundos_para_ayuda == SEGUNDOS_PARA_AYUDA
    sesion.detener()


# --- Etapa 4c: leer el audio seguido ------------------------------------------


def test_una_captura_que_no_sabe_leer_seguido_contesta_que_no_hay():
    """Los dobles que solo fingen una ventana siguen sirviendo: no se graba."""
    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    assert sesion_audio.leer_desde(None) == (None, None)
    assert sesion_audio.leer_desde(100) == (None, None)
    sesion_audio.detener()


def test_la_sesion_deja_leer_seguido_lo_que_la_captura_entrega():
    from nucleo.captura import CapturaAudio

    callbacks = []

    class StreamMudo:
        def start(self): pass
        def stop(self): pass
        def close(self): pass

    def abrir(callback, **kw):
        callbacks.append(callback)
        return StreamMudo()

    sesion_audio = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaAudio(abrir_stream=abrir, **kw),
        listar=lambda: [CABLE],
    )
    sesion_audio.iniciar()
    entregar = lambda bloque: callbacks[-1](bloque.reshape(-1, 1), bloque.size, None, None)

    entregar(np.full(256, 0.1, dtype=np.float32))
    # Con None no hay audio: solo desde donde contar.
    muestras, total = sesion_audio.leer_desde(None)
    assert muestras is None and total == 256

    entregar(np.full(256, 0.2, dtype=np.float32))
    entregar(np.full(256, 0.3, dtype=np.float32))
    muestras, total = sesion_audio.leer_desde(total)
    assert total == 768
    assert np.allclose(muestras, np.concatenate((np.full(256, 0.2), np.full(256, 0.3))))

    sesion_audio.detener()
    # Con la captura cerrada el total viejo ya no significa nada.
    assert sesion_audio.leer_desde(total) == (None, None)


# --- Etapa 4g: los intentos de la sesion ---------------------------------------


def practica_sin_hilo() -> SesionPractica:
    """Una sesion de practica cuyo audio no corre: los cuadros los da la prueba.

    Con `practica()` el hilo de analisis alimenta al evaluador por su cuenta con
    el Mi grave de `CapturaFalsa`, y aqui hace falta decidir cada nota.
    """
    sesion = Sesion(
        Configuracion(dispositivo=3),
        crear_captura=lambda **kw: CapturaFalsa(**kw),
        listar=lambda: [CABLE],
    )
    return SesionPractica(sesion, salida=SalidaCapturada().salida)


class Guitarrista:
    """Toca notas sobre una `SesionPractica`, cuadro a cuadro, con su reloj."""

    PASO = 0.021

    def __init__(self, sesion: SesionPractica) -> None:
        self.sesion = sesion
        self.instante = 0.0

    def _cuadros(self, resultado, cuantos: int) -> None:
        for _ in range(cuantos):
            self.sesion._observar(resultado, self.instante)
            self.instante += self.PASO

    def tocar(self, midi: int) -> None:
        from nucleo.analisis.pipeline import ResultadoAnalisis
        from nucleo.musica import Posicion, nombre_de_midi

        self._cuadros(
            ResultadoAnalisis(estado="silencio", frecuencia=0.0, confianza=0.0, nivel_db=-95.0), 3
        )
        self._cuadros(
            ResultadoAnalisis(
                estado="nota",
                frecuencia=110.0,
                confianza=0.95,
                nivel_db=-30.0,
                nota=nombre_de_midi(midi),
                cents=0.0,
                posiciones=[Posicion(cuerda=6, traste=0)],
                cuerda_objetivo=6,
                afinada=True,
            ),
            8,
        )

    def completar(self, fallando_la_primera: int = 0) -> None:
        """Toca el ejercicio entero; antes de la primera nota, tantos fallos."""
        notas = self.sesion.ejercicio.notas
        for _ in range(fallando_la_primera):
            self.tocar(notas[0].midi + 1)
        for nota in notas:
            self.tocar(nota.midi)


def test_sin_haber_terminado_nada_no_hay_intentos_anteriores():
    sesion = practica_sin_hilo()
    assert sesion.estado()["intentos_anteriores"] == []
    sesion.iniciar(sesion.generar("escala"), con_metronomo=False)
    assert sesion.estado()["intentos_anteriores"] == []
    sesion.detener()


def test_el_intento_que_se_acaba_de_terminar_no_es_un_anterior():
    """El informe que se esta leyendo no se compara consigo mismo."""
    sesion = practica_sin_hilo()
    sesion.iniciar(sesion.generar("escala"), con_metronomo=False)
    Guitarrista(sesion).completar()
    estado = sesion.estado()
    assert estado["evaluacion"]["completado"] is True
    assert estado["intentos_anteriores"] == []
    sesion.detener()


def test_repetir_el_mismo_ejercicio_trae_el_intento_anterior():
    sesion = practica_sin_hilo()
    ejercicio = sesion.generar("escala", tempo=70)
    sesion.iniciar(ejercicio, con_metronomo=False)
    Guitarrista(sesion).completar(fallando_la_primera=2)

    sesion.iniciar(ejercicio, con_metronomo=False)
    # Ya al empezar la segunda vez se sabe como fue la primera.
    (primero,) = sesion.estado()["intentos_anteriores"]
    assert primero.pop("cuando")
    assert [primero] == [
        {
            "ejercicio": ejercicio.clave,
            "tempo": 70,
            "notas": len(ejercicio.notas),
            "aciertos_a_la_primera": len(ejercicio.notas) - 1,
            "fallos": 2,
            "con_ayuda": 0,
        }
    ]
    Guitarrista(sesion).completar()
    # Terminada la segunda, el anterior sigue siendo solo la primera.
    anteriores = sesion.estado()["intentos_anteriores"]
    assert [i["fallos"] for i in anteriores] == [2]

    sesion.iniciar(ejercicio, con_metronomo=False)
    assert [i["fallos"] for i in sesion.estado()["intentos_anteriores"]] == [2, 0]
    sesion.detener()


def test_un_ejercicio_distinto_no_ve_los_intentos_de_otro():
    sesion = practica_sin_hilo()
    sesion.iniciar(sesion.generar("escala"), con_metronomo=False)
    Guitarrista(sesion).completar()
    sesion.iniciar(sesion.generar("arpegio"), con_metronomo=False)
    assert sesion.estado()["intentos_anteriores"] == []
    sesion.detener()


def test_el_mismo_ejercicio_a_otro_tempo_si_se_compara_y_dice_su_tempo():
    sesion = practica_sin_hilo()
    sesion.iniciar(sesion.generar("escala", tempo=60), con_metronomo=False)
    Guitarrista(sesion).completar()
    sesion.iniciar(sesion.generar("escala", tempo=90), con_metronomo=False)
    assert [i["tempo"] for i in sesion.estado()["intentos_anteriores"]] == [60]
    sesion.detener()


def test_un_ejercicio_abandonado_a_medias_no_deja_intento():
    sesion = practica_sin_hilo()
    ejercicio = sesion.generar("escala")
    sesion.iniciar(ejercicio, con_metronomo=False)
    Guitarrista(sesion).tocar(ejercicio.notas[0].midi)
    sesion.iniciar(ejercicio, con_metronomo=False)
    assert sesion.estado()["intentos_anteriores"] == []
    sesion.detener()


def test_un_ejercicio_terminado_se_apunta_una_sola_vez():
    """Los cuadros que siguen llegando tras completarlo no lo duplican."""
    sesion = practica_sin_hilo()
    ejercicio = sesion.generar("escala")
    sesion.iniciar(ejercicio, con_metronomo=False)
    guitarrista = Guitarrista(sesion)
    guitarrista.completar()
    guitarrista.tocar(ejercicio.notas[0].midi)
    guitarrista.tocar(ejercicio.notas[0].midi)
    sesion.iniciar(ejercicio, con_metronomo=False)
    assert len(sesion.estado()["intentos_anteriores"]) == 1
    sesion.detener()


def test_la_sesion_no_recuerda_mas_intentos_que_su_tope(monkeypatch):
    import servidor.ejercicios as modulo

    monkeypatch.setattr(modulo, "MAXIMO_DE_INTENTOS_RECORDADOS", 2)
    sesion = practica_sin_hilo()
    ejercicio = sesion.generar("escala")
    for fallos in (3, 2, 1):
        sesion.iniciar(ejercicio, con_metronomo=False)
        Guitarrista(sesion).completar(fallando_la_primera=fallos)
    sesion.iniciar(ejercicio, con_metronomo=False)
    assert [i["fallos"] for i in sesion.estado()["intentos_anteriores"]] == [2, 1]
    sesion.detener()


def test_detenido_el_ejercicio_no_hay_anteriores_que_ensenar():
    sesion = practica_sin_hilo()
    sesion.iniciar(sesion.generar("escala"), con_metronomo=False)
    Guitarrista(sesion).completar()
    sesion.detener()
    assert sesion.estado()["intentos_anteriores"] == []
