"""La grabadora de la pasada: lo que entro por el cable, guardado EN MEMORIA.

Sirve para una sola cosa: oirte justo despues de tocar. Los numeros del informe
dicen que el compas 19 fue tarde; oirlo dice como sono, y eso no lo dice ningun
numero.

Vive en memoria y nada mas, y es una decision: no hay archivo, no hay carpeta
que crezca, y lo grabado desaparece al empezar la pasada siguiente y al cerrar
el programa. Guardar audio en disco es otro proyecto, con una decision de
privacidad que es del usuario; este modulo no la toma por el.
"""

import io
import threading
from collections import deque

import numpy as np
from scipy.io import wavfile

# Cuanto se guarda como mucho. Una sesion en bucle puede durar media hora, y
# media hora a 48 kHz son 170 MB: se guarda el final, que es lo que se acaba de
# tocar. Cinco minutos en int16 son 29 MB. El numero no esta medido contra nada:
# es "mas larga que casi cualquier cancion, y pequena al lado de la RAM".
MAXIMO_GRABADO_S = 300.0


class GrabadoraDePasada:
    """Acumula bloques de audio y los entrega como un WAV.

    `anotar` se llama desde el hilo de analisis, asi que no hace nada lento:
    convierte unas mil muestras a int16 y las deja en una cola. `wav` se llama
    desde el hilo HTTP y es quien paga el coste de juntarlo todo, fuera del
    candado.

    Se guarda en int16 y no en float32 porque es lo que va a sonar en el
    navegador de todas formas, y ocupa la mitad.
    """

    def __init__(
        self, frecuencia_muestreo: int = 48000, maximo_s: float = MAXIMO_GRABADO_S
    ) -> None:
        if frecuencia_muestreo < 1:
            raise ValueError("La frecuencia de muestreo debe ser positiva")
        if maximo_s <= 0:
            raise ValueError("El maximo de la grabacion debe ser positivo")
        self.frecuencia_muestreo = int(frecuencia_muestreo)
        self.maximo_s = float(maximo_s)
        self._maximo_muestras = int(self.maximo_s * self.frecuencia_muestreo)
        self._candado = threading.Lock()
        self._bloques: deque[np.ndarray] = deque()
        self._muestras = 0
        self._abierta = False
        self._recortada = False

    def empezar(self) -> None:
        """Tira lo grabado y empieza de cero."""
        with self._candado:
            self._bloques.clear()
            self._muestras = 0
            self._abierta = True
            self._recortada = False

    def cerrar(self) -> None:
        """Deja de aceptar audio. Lo grabado se queda para oirlo."""
        with self._candado:
            self._abierta = False

    @property
    def abierta(self) -> bool:
        return self._abierta

    def anotar(self, bloque: np.ndarray) -> None:
        """Anade un bloque de muestras en [-1, 1]. Cerrada, no hace nada.

            int16 = round(clip(x, -1, 1) · 32767)

        Lo que pase de la escala se recorta en vez de dar la vuelta: una muestra
        a 1,2 que desborda a negativo es un chasquido que no estaba en la
        guitarra.

        Al pasar del maximo se tira lo MAS VIEJO, bloque a bloque, y se anota que
        la grabacion ya no empieza donde empezo la pasada.
        """
        if bloque.size == 0:
            return
        enteros = np.round(np.clip(bloque, -1.0, 1.0) * 32767.0).astype(np.int16)
        with self._candado:
            if not self._abierta:
                return
            self._bloques.append(enteros)
            self._muestras += enteros.size
            while self._bloques and self._muestras - self._bloques[0].size >= self._maximo_muestras:
                self._muestras -= self._bloques.popleft().size
                self._recortada = True

    @property
    def duracion_s(self) -> float:
        with self._candado:
            return self._muestras / self.frecuencia_muestreo

    def resumen(self) -> dict:
        """Lo que la pantalla necesita saber antes de pedir el audio."""
        with self._candado:
            return {
                "disponible": self._muestras > 0,
                "duracion_s": round(self._muestras / self.frecuencia_muestreo, 2),
                # Si se tiro el principio: lo que se oye son los ultimos minutos.
                "recortada": self._recortada,
                "maximo_s": self.maximo_s,
            }

    def muestras(self) -> np.ndarray:
        """Todo lo grabado, en int16 y en orden (vacio si no hay nada)."""
        with self._candado:
            bloques = list(self._bloques)
        if not bloques:
            return np.zeros(0, dtype=np.int16)
        return np.concatenate(bloques)

    def wav(self) -> bytes | None:
        """Lo grabado como un archivo WAV mono de 16 bits, o None si no hay nada."""
        muestras = self.muestras()
        if muestras.size == 0:
            return None
        archivo = io.BytesIO()
        wavfile.write(archivo, self.frecuencia_muestreo, muestras)
        return archivo.getvalue()
