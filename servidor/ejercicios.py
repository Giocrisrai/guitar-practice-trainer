"""La sesion de practica: une el generador, el evaluador, el metronomo y el tono."""

import threading
from datetime import datetime
from typing import Callable

from nucleo.afinaciones import PERFILES
from nucleo.analisis.acordes import VENTANA_ACORDES, DetectorAcordes
from nucleo.ejercicios.cambios import EvaluadorCambios
from nucleo.ejercicios.evaluacion import (
    SEGUNDOS_PARA_AYUDA,
    SEGUNDOS_PARA_AYUDA_DE_OIDO,
    EstadoEvaluacion,
    EvaluadorEjercicio,
)
from nucleo.ejercicios.generadores.acordes import generar_cambios
from nucleo.ejercicios.generadores.arpegios import generar_arpegio
from nucleo.ejercicios.generadores.escalas import generar_escala
from nucleo.ejercicios.generadores.intervalos import generar_intervalo
from nucleo.ejercicios.generadores.lectura import generar_lectura
from nucleo.ejercicios.generadores.oido import generar_eco
from nucleo.ejercicios.modelo import Ejercicio
from nucleo.sintesis import Metronomo, ReproductorTonos, SalidaAudio
from servidor.intentos import EscritorDeIntentos
from servidor.sesion import Sesion

GENERADORES: dict[str, Callable[..., Ejercicio]] = {
    "escala": generar_escala,
    "arpegio": generar_arpegio,
    "intervalo": generar_intervalo,
    "lectura": generar_lectura,
    "eco": generar_eco,
    "cambios": generar_cambios,
}



# Cuantos ejercicios terminados recuerda la sesion. Es un tope para que un
# servidor abierto dias no crezca sin fin, no un numero pensado: a un ejercicio
# por minuto son mas de tres horas.
MAXIMO_DE_INTENTOS_RECORDADOS = 200


class SesionPractica:
    """Propietaria del ejercicio en curso, su evaluador, su metronomo y su tono.

    Se suscribe al flujo de la sesion de audio en lugar de muestrearlo: la
    deteccion de ataques necesita todos los resultados, no el ultimo.
    """

    def __init__(
        self,
        sesion_audio: Sesion,
        salida: SalidaAudio | None = None,
        libreta: EscritorDeIntentos | None = None,
        reloj: Callable[[], datetime] | None = None,
    ) -> None:
        """`libreta` es quien guarda los intentos en disco; sin ella duran lo que
        el servidor. `reloj` fecha cada intento, y existe para las pruebas.
        """
        self._sesion_audio = sesion_audio
        self._libreta = libreta
        self._reloj = reloj or datetime.now
        self._salida = salida or SalidaAudio()
        self._ejercicio: Ejercicio | None = None
        self._evaluador: EvaluadorEjercicio | None = None
        # El de acordes va aparte del monofonico y nunca estan los dos a la vez:
        # un ejercicio trae notas o acordes, y el modelo lo valida al construirlo.
        self._evaluador_cambios: EvaluadorCambios | None = None
        self._detector_acordes: DetectorAcordes | None = None
        self._metronomo: Metronomo | None = None
        self._reproductor: ReproductorTonos | None = None
        # Indice de la nota cuya referencia ya se pidio, para no repetirla en
        # cada cuadro. -1 es "ninguna todavia": el indice 0 es una nota real.
        # Lo escriben dos hilos: el de analisis (por cada cuadro, via _observar)
        # y el del servidor (iniciar y detener), asi que va bajo candado junto
        # con el reproductor al que acompaña.
        self._indice_referencia = -1
        self._candado_referencia = threading.Lock()
        # Si el usuario pidio metronomo al arrancar. Sin esto, "metronomo: False"
        # no distingue "no hay salida de audio" (hay que avisar) de "no lo quise"
        # (no hay nada que avisar), y la interfaz no puede decir la verdad.
        self._metronomo_pedido = False
        # Los ejercicios de notas terminados desde que arrancó el servidor, del
        # más antiguo al más reciente. Vive en memoria y nada más: el hilo de
        # análisis no escribe en disco. Es una tupla que se sustituye entera, de
        # modo que quien la lee desde otro hilo ve la de antes o la de después,
        # nunca una a medias, y no hace falta candado.
        # Con libreta, arranca con lo que hay en disco: se lee aqui, una vez y
        # antes de que haya ejercicio, no en el hilo de analisis.
        self._intentos: tuple[dict, ...] = (
            ()
            if libreta is None
            else tuple(libreta.guardados()[-MAXIMO_DE_INTENTOS_RECORDADOS:])
        )
        # Si el ejercicio en curso ya dejó su intento apuntado.
        self._anotado = False

    @property
    def activa(self) -> bool:
        return self._evaluador is not None or self._evaluador_cambios is not None

    @property
    def ejercicio(self) -> Ejercicio | None:
        return self._ejercicio

    def generar(self, familia: str, **parametros) -> Ejercicio:
        """Genera un ejercicio de la familia pedida.

        Si nadie pide un perfil de afinacion se usa el que el usuario tiene
        activo en el afinador: pedir notas de guitarra en afinacion estandar a
        quien tiene el bajo enchufado, o la guitarra en Drop D, es pedir notas
        que no estan en su mastil. El perfil viaja igual que los demas
        parametros, asi que quien quiera otro puede mandarlo.

        Los errores de parametros suben tal cual desde el generador: sus mensajes
        ya explican que escala o que perfil no existe.
        """
        if familia not in GENERADORES:
            disponibles = ", ".join(sorted(GENERADORES))
            raise ValueError(f"La familia '{familia}' no existe. Opciones: {disponibles}")
        parametros.setdefault("perfil_clave", self._sesion_audio.configuracion.perfil)
        return GENERADORES[familia](**parametros)

    def _observar(self, resultado, instante: float) -> None:
        """Alimenta al evaluador y reacciona al estado que devuelve.

        Se invoca DENTRO del hilo de analisis, asi que nada de lo que hace aqui
        puede bloquear: pedir un tono deja una peticion en un buzon y vuelve, y
        pausar el metronomo levanta una bandera. Ninguna de las dos cosas espera
        a que la salida de audio escriba nada.
        """
        cambios = self._evaluador_cambios
        if cambios is not None:
            self._observar_acordes(instante)
            if not self._anotado and cambios.estado.completado:
                self._anotar_cambios(cambios)
            self._ajustar_metronomo()
            return
        evaluador = self._evaluador
        if evaluador is None:
            return
        estado = evaluador.procesar(resultado, instante)
        if estado.completado and not self._anotado:
            self._anotar(evaluador)
        self._sonar_referencia(estado)
        self._ajustar_metronomo()

    def _anotar(self, evaluador: EvaluadorEjercicio) -> None:
        """Apunta el ejercicio recién terminado entre los intentos de la sesión.

        Una vez por ejercicio, en el cuadro en que se completa. Solo los
        terminados: uno abandonado a medias no se compara con nada. Corre en el
        hilo de análisis, así que no espera ni escribe en ningún sitio: construye
        una tupla nueva, la publica y, si hay libreta, le deja el intento en su
        cola.
        """
        ejercicio = self._ejercicio
        if ejercicio is None:
            return
        resultado = evaluador.resultado()
        self._publicar(
            {
                "ejercicio": ejercicio.clave,
                "tempo": ejercicio.tempo,
                "notas": len(resultado.notas),
                "aciertos_a_la_primera": resultado.aciertos_a_la_primera,
                "fallos": resultado.resumen_de_fallos()["fallos"],
                "con_ayuda": sum(1 for nota in resultado.notas if nota.ayuda_mostrada),
            }
        )

    def _anotar_cambios(self, evaluador: EvaluadorCambios) -> None:
        """Lo mismo que `_anotar`, para un ejercicio de cambios de acorde.

        El intento tiene OTRA forma, porque el informe de cambios mide otra cosa:
        no hay notas ni fallos con nombre, hay acordes logrados y el tiempo de
        cambio, que es su cifra de cabecera. `tiempo_medio_de_cambio_s` es None
        si no se midió ningún cambio, que no es lo mismo que cero.
        """
        ejercicio = self._ejercicio
        if ejercicio is None:
            return
        informe = evaluador.resultado()
        self._publicar(
            {
                "ejercicio": ejercicio.clave,
                "tempo": ejercicio.tempo,
                "acordes": len(informe.acordes),
                "logrados": informe.logrados,
                "a_la_primera": informe.a_la_primera,
                "tiempo_medio_de_cambio_s": informe.tiempo_medio_de_cambio_s,
            }
        )

    def _publicar(self, intento: dict) -> None:
        """Fecha el intento, lo publica en memoria y lo deja a la libreta."""
        # Hora local y al segundo: es para leerla, no para ordenar.
        intento["cuando"] = self._reloj().isoformat(timespec="seconds")
        self._intentos = (*self._intentos, intento)[-MAXIMO_DE_INTENTOS_RECORDADOS:]
        self._anotado = True
        # Encola y vuelve: quien escribe es el hilo de la libreta.
        if self._libreta is not None:
            self._libreta.anotar(intento)

    def intentos_anteriores(self) -> list[dict]:
        """Las veces que YA se terminó este mismo ejercicio en la sesión.

        «El mismo» es la misma clave: la misma familia con los mismos
        parámetros. En lectura, eco e intervalos las notas se sortean cada vez,
        así que no es la misma secuencia sino la misma dificultad; el tempo sí
        puede cambiar de un intento a otro, y por eso cada intento dice el suyo.

        El que se acaba de terminar no cuenta como anterior: ese es el informe
        que se está leyendo.
        """
        ejercicio = self._ejercicio
        if ejercicio is None:
            return []
        intentos, anotado = self._intentos, self._anotado
        propios = [dict(i) for i in intentos if i["ejercicio"] == ejercicio.clave]
        return propios[:-1] if anotado and propios else propios

    def _observar_acordes(self, instante: float) -> None:
        """Alimenta al evaluador de cambios con su propia ventana de audio.

        No usa el `ResultadoAnalisis` que llega al observador, y no es un
        descuido: ese resultado se calculo sobre la ventana del perfil (4096
        muestras) y el detector de acordes necesita 8192 para separar semitonos
        graves. Asi que pide la ventana cruda a la sesion de audio.

        Si la ventana todavia no esta (buffer a medio llenar, o captura cerrada)
        no se inventa nada: se deja pasar el cuadro. El detector tiene su propia
        guarda equivalente, pero llamarlo con None seria un TypeError.
        """
        evaluador = self._evaluador_cambios
        detector = self._detector_acordes
        if evaluador is None or detector is None:
            return
        muestras = self._sesion_audio.leer_ventana_cruda(VENTANA_ACORDES)
        if muestras is None:
            return
        evaluador.procesar(detector.procesar(muestras, evaluador.midis_esperados), instante)

    def _sonar_referencia(self, estado: EstadoEvaluacion) -> None:
        """Hace sonar la nota de referencia al entrar en una nota nueva.

        Una sola vez por nota, no en cada cuadro: de eso se encarga
        `_indice_referencia`. Las familias sin entrenamiento de oido traen
        `referencia_midi = None` y aqui no suena nada.

        Sin esto, `referencia_midi` viajaba del generador al modelo, al `a_dict()`,
        al WebSocket y a la interfaz sin que nadie lo consumiera, y el ejercicio
        de intervalos que la spec §4.1 describe como entrenamiento de oido era en
        realidad uno de lectura con la respuesta escrita en la pantalla.
        """
        with self._candado_referencia:
            if estado.indice == self._indice_referencia:
                return
            self._indice_referencia = estado.indice
            # Se lee una sola vez dentro del candado: leerlo para comprobar que
            # no es None y otra vez para llamar a `pedir` deja hueco a que
            # `detener()` lo anule en medio, y eso es un AttributeError que el
            # guardian de observadores solo puede registrar.
            reproductor = self._reproductor
        nota = estado.nota_actual
        if nota is None or nota.referencia_midi is None or reproductor is None:
            return
        reproductor.pedir(nota.referencia_midi, self._sesion_audio.configuracion.referencia_a4)

    def repetir_referencia(self) -> bool:
        """Vuelve a hacer sonar la referencia de la nota actual. No bloquea.

        Es lo que hace practicable un ejercicio de oido: la referencia suena una
        vez al entrar en la nota y dura seis decimas, y quien la esta buscando en
        el mastil necesita oirla otra vez despues de tantear. Sin esto, la unica
        forma de volver a oirla era fallar hasta que la ayuda la escribiera.

        Devuelve False -y no lanza- cuando no hay nada que repetir: sin ejercicio
        de notas en curso, con el ejercicio ya terminado, en una nota sin
        referencia o sin salida de audio. Quien llama es un boton, y un boton
        pulsado a destiempo no es un error.

        No toca `_indice_referencia`: repetir no es entrar en una nota nueva, y
        moverlo haria que el siguiente cuadro la diera por no sonada.
        """
        evaluador = self._evaluador
        with self._candado_referencia:
            reproductor = self._reproductor
        if evaluador is None or reproductor is None:
            return False
        nota = evaluador.estado.nota_actual
        if nota is None or nota.referencia_midi is None:
            return False
        return reproductor.pedir(
            nota.referencia_midi, self._sesion_audio.configuracion.referencia_a4
        )

    def _ajustar_metronomo(self) -> None:
        """Pausa el metronomo mientras no hay senal, y lo reanuda al volver.

        La spec §5 pide que al perder la senal el ejercicio se pause. La otra
        mitad de esa pausa, el temporizador de la ayuda, ya no avanza sin senal
        creible (ver `EvaluadorEjercicio`); esta es la mitad audible: un
        metronomo marcando el compas con el cable desenchufado es la misma
        mentira que una pantalla congelada diciendo "ok".
        """
        metronomo = self._metronomo
        if metronomo is None:
            return
        if self._sesion_audio.senal_ausente:
            metronomo.pausar()
        else:
            metronomo.reanudar()

    def iniciar(self, ejercicio: Ejercicio, con_metronomo: bool = True) -> dict:
        """Arranca un ejercicio. Devuelve el estado inicial.

        Si se pide metronomo y no hay salida de audio, o el tempo del ejercicio
        no es uno que el metronomo acepte (por encima de TEMPO_MAXIMO_PPM), el
        ejercicio arranca igual sin el: la spec dice que quedarse sin metronomo
        degrada la experiencia, no la impide. Los cuatro generadores producen
        tempos de 60 a 95 por defecto, asi que esto ultimo no deberia ocurrir en
        la practica, pero un ejercicio con un tempo fuera de rango no debe poder
        tumbar `iniciar()`.
        """
        self.detener()
        self._metronomo_pedido = con_metronomo
        self._anotado = False
        self._ejercicio = ejercicio
        if ejercicio.acordes:
            self._evaluador_cambios = EvaluadorCambios(ejercicio)
            perfil = PERFILES.get(
                ejercicio.perfil, PERFILES[self._sesion_audio.configuracion.perfil]
            )
            # La frecuencia de muestreo se deja por defecto (48 kHz), que es la
            # misma que usan `Analizador` y `CapturaAudio`: no hay un ajuste de
            # usuario para eso, y poner aqui un numero distinto haria que el
            # detector midiera frecuencias que no son las que se capturaron.
            self._detector_acordes = DetectorAcordes(
                perfil,
                umbral_ruido_dbfs=self._sesion_audio.configuracion.umbral_ruido_dbfs,
                referencia_a4=self._sesion_audio.configuracion.referencia_a4,
            )
        else:
            # De oido la ayuda escribe la respuesta, asi que espera mas antes de
            # darla: ver SEGUNDOS_PARA_AYUDA_DE_OIDO.
            self._evaluador = EvaluadorEjercicio(
                ejercicio,
                segundos_para_ayuda=(
                    SEGUNDOS_PARA_AYUDA_DE_OIDO if ejercicio.de_oido else SEGUNDOS_PARA_AYUDA
                ),
            )
        with self._candado_referencia:
            self._indice_referencia = -1

        # La salida se abre tambien sin metronomo cuando el ejercicio trae notas
        # de referencia: es lo que hace sonar el entrenamiento de oido. Si el
        # ejercicio no necesita ninguna de las dos cosas no se toca el
        # dispositivo, para no reservar los altavoces sin motivo.
        quiere_referencias = any(n.referencia_midi is not None for n in ejercicio.notas)
        hay_salida = (con_metronomo or quiere_referencias) and self._salida.abrir()

        if quiere_referencias and hay_salida:
            self._reproductor = ReproductorTonos(salida=self._salida)
            self._reproductor.iniciar()

        sonando = False
        if con_metronomo and hay_salida:
            try:
                self._metronomo = Metronomo(ejercicio.tempo, salida=self._salida)
            except ValueError:
                self._metronomo = None
            else:
                sonando = self._metronomo.iniciar()

        # El observador se registra AL FINAL, cuando el metronomo y el reproductor
        # ya estan en su sitio: si se registrara antes, el primer cuadro podria
        # entrar en `_observar` con `_reproductor` todavia a None y la referencia
        # de la nota 0 no sonaria nunca (su indice ya estaria marcado como visto).
        self._sesion_audio.registrar_observador(self._observar)

        # La referencia de la primera nota se pide aqui y no desde `_observar`
        # porque `_observar` solo corre cuando llega audio: sin cable enchufado no
        # hay cuadros, y el alumno se quedaria esperando un tono que no llega.
        if self._evaluador is not None:
            self._sonar_referencia(self._evaluador.estado)
        return {**self.estado(), "metronomo": sonando}

    def detener(self) -> None:
        """Para el ejercicio y suelta todo. Seguro de llamar varias veces.

        El observador se quita PRIMERO: asi ningun cuadro posterior puede pedir un
        tono o tocar el metronomo que las lineas siguientes estan desmontando.
        """
        self._sesion_audio.quitar_observador(self._observar)
        if self._metronomo is not None:
            self._metronomo.detener()
            self._metronomo = None
        if self._reproductor is not None:
            self._reproductor.detener()
            self._reproductor = None
        self._salida.cerrar()
        self._evaluador = None
        self._evaluador_cambios = None
        self._detector_acordes = None
        self._ejercicio = None
        with self._candado_referencia:
            self._indice_referencia = -1

    def estado(self) -> dict:
        """Lo que la interfaz necesita: el ejercicio, el avance y el informe.

        Ajusta aqui la pausa del metronomo, ademas de en `_observar`, porque los
        dos sitios cubren mitades distintas del problema: `_observar` solo corre
        cuando llega audio, y el caso que hay que pausar es precisamente el de
        que deje de llegar. Al desaparecer el dispositivo la sesion publica un
        unico resultado de silencio y despues entra en el ciclo de reintento sin
        publicar nada mas, asi que sin esto el metronomo seguiria marcando el
        compas para siempre con el cable desenchufado. Este metodo, en cambio, lo
        llama el WebSocket a 30 Hz. Poner la bandera es idempotente y no
        bloquea, asi que llamarlo desde los dos hilos es seguro.
        """
        self._ajustar_metronomo()
        # Uno de los dos, nunca los dos: lo garantiza la validacion de Ejercicio.
        # La interfaz lee las mismas dos claves en los dos casos; lo que cambia es
        # la forma de lo que llega dentro, y "es_de_acordes" se lo dice.
        evaluador = self._evaluador or self._evaluador_cambios
        metronomo = self._metronomo
        with self._candado_referencia:
            reproductor = self._reproductor
        return {
            "ejercicio": None if self._ejercicio is None else self._ejercicio.a_dict(),
            "es_de_acordes": self._evaluador_cambios is not None,
            "evaluacion": None if evaluador is None else evaluador.estado.a_dict(),
            "informe": None if evaluador is None else evaluador.resultado().a_dict(),
            "metronomo": metronomo is not None and metronomo.sonando,
            # Pausado por falta de senal (spec §5). Se publica aparte de
            # "metronomo" para no cambiar el significado de un campo que la
            # interfaz ya lee: el hilo sigue vivo, solo no emite.
            "metronomo_pausado": metronomo is not None and metronomo.pausado,
            # Si se pidio, para que la interfaz sepa si "metronomo: False" es un
            # problema del que avisar o simplemente lo que el usuario eligio.
            "metronomo_pedido": self._metronomo_pedido,
            # Si hay con que hacer sonar la referencia. Un ejercicio de oido sin
            # salida de audio no se puede hacer de oido, y la pantalla tiene que
            # saberlo para escribir la nota en vez de pedir una que nadie oyo.
            "referencia_disponible": reproductor is not None and reproductor.activo,
            # Las veces anteriores que se termino este mismo ejercicio, para que
            # el informe pueda decir si esta fue mejor. Solo de esta sesion.
            "intentos_anteriores": self.intentos_anteriores(),
        }
