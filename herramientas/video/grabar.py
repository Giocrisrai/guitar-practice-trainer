"""Paso 1 del video: graba pasadas REALES de la aplicacion.

El guitarrista es sintetico, pero nada mas: su audio entra por el cable simulado en
la aplicacion de produccion, y aqui se apunta lo que ella publica. Los aciertos y los
fallos que se ven en el video son los que decidio el programa, no un guion.

    uv run python -m herramientas.video.grabar SALIDA
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from herramientas.gemelo import _analizador_de_argumentos, _construir, armar_la_pasada
from nucleo.afinaciones import PERFILES
from nucleo.gemelo.dispositivo import esperar_la_cabecera
from nucleo.motor import crear_cadena
from nucleo.piezas.modelo import pulsos_a_segundos

BLOQUE = 256
# Un sonido por seccion de la pieza de demostracion.
SONIDOS_DE_LA_MELODIA = ("ampli_limpio", "ampli_crunch", "solista", "ambiente")
PASADAS = {
    "melodia": ["--perfil", "intermedio", "--semilla", "3"],
    "acordes": ["--acordes", "--perfil", "perfecto"],
}


def con_sonido(muestras: np.ndarray, clave: str, fs: int) -> np.ndarray:
    cadena = crear_cadena(clave, fs)
    return np.concatenate(
        [cadena.procesar(muestras[i : i + BLOQUE]) for i in range(0, muestras.size, BLOQUE)]
    )


def grabar(nombre: str, opciones: list[str], salida: Path) -> dict:
    """Corre una pasada entera y guarda sus estados y su sonido."""
    pieza, _, interpretacion, plan = armar_la_pasada(
        _analizador_de_argumentos().parse_args(opciones)
    )
    _, sesion, carril, capturas = _construir(pieza, interpretacion)
    fs = interpretacion.frecuencia_muestreo
    estados: list[dict] = []
    try:
        sesion.iniciar()
        ventana = PERFILES[pieza.perfil].tamano_ventana(fs)
        if not capturas or not esperar_la_cabecera(capturas[0], interpretacion, ventana):
            raise RuntimeError("El cable simulado no entrego audio")
        carril.iniciar(pieza, plan)
        limite = time.monotonic() + interpretacion.duracion_s + 5
        while time.monotonic() < limite:
            t = time.monotonic()
            estado = carril.estado()
            estados.append({"t": t, "estado": estado})
            if estado["completado"]:
                break
            time.sleep(1 / 60)
        else:
            raise RuntimeError(f"La pasada {nombre} no se completo")
    finally:
        carril.detener()
        sesion.detener()

    # El reloj del cabezal, en segundos: la mediana quita el temblor de las lecturas.
    segundos = [pulsos_a_segundos(e["estado"]["instante_pulsos"], pieza.tempo) for e in estados]
    origen = float(np.median([e["t"] - s for e, s in zip(estados, segundos) if s > 0]))
    for e in estados:
        e["t"] -= origen

    # El audio, puesto en el mismo eje: la muestra 0 es el cabezal en 0.
    seco = interpretacion.muestras[int(interpretacion.silencio_de_cabecera_s * fs) :]
    seco = np.concatenate([seco, np.zeros(fs * 4)]).astype(np.float32)
    if nombre == "melodia":
        cortes = [pulsos_a_segundos(s.inicio_pulsos, pieza.tempo) for s in pieza.secciones]
        y = np.zeros_like(seco)
        for k, clave in enumerate(SONIDOS_DE_LA_MELODIA):
            # Solo entra su seccion, y lo que sale -eco y sala- puede pasar a la siguiente.
            entrada = seco.copy()
            entrada[: int(cortes[k] * fs)] = 0
            if k + 1 < len(cortes):
                entrada[int(cortes[k + 1] * fs) :] = 0
            y += con_sonido(entrada, clave, fs)
    else:
        cortes = []
        y = con_sonido(seco, "ambiente", fs)
    wavfile.write(salida / f"{nombre}.wav", fs, y.astype(np.float32))

    tocadas = estados[-1]["estado"]["tocadas"]
    resumen = {
        "notas": len(pieza.notas),
        "duracion_s": pulsos_a_segundos(pieza.duracion_pulsos, pieza.tempo),
        "acertadas": sum(t["acertada"] for t in tocadas),
        "secciones_s": cortes,
    }
    (salida / f"{nombre}.json").write_text(
        json.dumps({"pieza": pieza.a_dict(), "resumen": resumen, "estados": estados})
    )
    print(nombre, resumen, len(estados), "estados")
    return resumen


if __name__ == "__main__":
    destino = Path(sys.argv[1])
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, opciones in PASADAS.items():
        grabar(nombre, opciones, destino)
