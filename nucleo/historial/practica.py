"""Que practicar hoy: como va cada compas y que tramo proponer (spec §4.5).

Derivado, no inventado: sale de las pasadas guardadas y de nada mas.

* **Dentro de un mismo tempo y de una misma huella.** Los tramos SI se juntan: el
  compas 19 al 70 % es la misma tarea tocado dentro del 1-24 que dentro del 17-20.
* **Solo las ultimas pasadas de cada compas** (`PASADAS_POR_LADO`): lo que importa
  es como va hoy, no su media de tres meses.
* **Solo lo que el recorte dejo entero**, por lo mismo que en `progreso`: de lo
  viejo queda la MEJOR pasada de cada dia, y pintaria el compas mejor de lo que va.

Con una sola pasada ya se propone algo. No es la misma exigencia que en `progreso`:
alli un error es decirle a alguien que mejora, aqui es hacerle tocar cuatro compases
de mas. Por eso viaja siempre cuantas pasadas lo sostienen.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from nucleo.historial.progreso import PASADAS_POR_LADO, Medida
from nucleo.historial.registro import (
    DIAS_COMPLETOS,
    CompasDelRegistro,
    Historial,
    RegistroDePasada,
)
from nucleo.piezas.estudio import UMBRAL_PARA_SUBIR

# Por debajo de esto un compas esta flojo. Es el numero con el que el tempo
# automatico decide subir, y no otro: si los dos discreparan, el programa diria «sube
# el tempo» y «practica este compas» a la vez.
UMBRAL_DE_FLOJO = UMBRAL_PARA_SUBIR

# Un tramo propuesto tiene entre dos y cuatro compases. NO ESTA MEDIDO: dos es lo
# minimo para practicar la ENTRADA al compas flojo y no solo el compas, y cuatro es
# una frase corriente. Si un profesor cortaria por otro sitio, manda el profesor.
COMPASES_MINIMOS = 2
COMPASES_MAXIMOS = 4


@dataclass(frozen=True)
class CompasDelMapa:
    """Como va un compas al tempo del mapa.

    `buenas` de `total` son notas limpias sobre medibles o, si el compas tiene
    acordes, acertadas sobre escritas (`medida` dice cual). `desfase_ms` es la
    mediana con signo, y None si no se midio o si hay acordes.
    """

    numero: int
    medida: Medida
    buenas: int
    total: int
    pasadas: int
    desfase_ms: float | None

    @property
    def proporcion(self) -> float:
        return self.buenas / self.total


@dataclass(frozen=True)
class Practica:
    """Lo que hay que practicar de una pieza a un tempo.

    `mapa` va en orden de compas y `peores` del peor al mejor, solo los flojos.
    `tramo` es None cuando no hay ninguno flojo.
    """

    mapa: tuple[CompasDelMapa, ...]
    peores: tuple[CompasDelMapa, ...]
    tramo: tuple[int, int] | None


def recientes(historial: Historial, ahora: datetime) -> tuple[RegistroDePasada, ...]:
    """Las pasadas que el recorte deja enteras, en orden de instante."""
    frontera = ahora - timedelta(days=DIAS_COMPLETOS)
    return tuple(
        sorted(
            (p for p in historial.pasadas if p.instante >= frontera),
            key=lambda p: p.instante,
        )
    )


def proporcion_limpia(pasada: RegistroDePasada) -> float | None:
    """Que fraccion de lo medible salio limpia, 0 a 1, o None si no se puede medir.

    **Los compases con acordes quedan FUERA**, exactamente como hace
    `nucleo.piezas.estudio.proporcion_limpia` con el informe, y por la misma razon
    que su docstring explica. `None` es «no se puede medir» -una pieza entera de
    acordes- y hay que distinguirlo de 0,0, que es «lo fallaste todo».

    Esta exclusion no es purismo: se añadio porque sin ella la herramienta de
    terminal mentia. Un compas de acorde tiene UNA nota medible -un rasgueo, un
    ataque-, asi que la proporcion solo puede salir 0 % o 100 %. Al gemelo
    PRINCIPIANTE, que fallaba una cuerda de cinco y llegaba 650 ms tarde, le decia
    «100,0 % limpio». Ver `CompasDelRegistro.tiene_acordes`.

    El denominador son las notas medibles de TODAS las vueltas que la pasada resume
    (`medibles * repeticiones`): el numerador acumula vueltas y el denominador, sin
    eso, no.
    """
    sin_acordes = [c for c in pasada.compases if not c.tiene_acordes]
    medibles = sum(c.medibles for c in sin_acordes) * max(1, pasada.repeticiones)
    if medibles == 0:
        return None
    return sum(c.limpias for c in sin_acordes) / medibles


def proporcion_acertada(pasada: RegistroDePasada) -> float | None:
    """Que fraccion de lo ESCRITO sono, 0 a 1. Cuenta los acordes.

    Es la otra mitad, y en una pieza de acordes es la unica que habla: el carril
    cobra las demas cuerdas del acorde por presencia, asi que `acertadas` tiene
    sentido sobre `escritas` aunque el ritmo solo se mida una vez por rasgueo.
    «Suenan 4 de 5 cuerdas» es un diagnostico; «100 % limpio» con una cuerda muda
    es una mentira.

    No dice nada del ritmo, y eso tambien hay que saberlo: una pasada con todas las
    notas acertadas y medio segundo de retraso sale aqui al 100 %.
    """
    escritas = sum(c.escritas for c in pasada.compases) * max(1, pasada.repeticiones)
    if escritas == 0:
        return None
    return sum(c.acertadas for c in pasada.compases) / escritas


def _cuenta(compas: CompasDelRegistro, repeticiones: int) -> tuple[int, int]:
    """(buenas, total) de la medida que manda en este compas."""
    vueltas = max(1, repeticiones)
    if compas.tiene_acordes:
        return compas.acertadas, compas.escritas * vueltas
    return compas.limpias, compas.medibles * vueltas


def _compas_del_mapa(
    numero: int, suyas: list[tuple[CompasDelRegistro, int]]
) -> CompasDelMapa | None:
    """Un compas del mapa, o None si no hay nota que contar en el."""
    medidas = [(c, _cuenta(c, r)) for c, r in suyas]
    ultimas = [(c, cuenta) for c, cuenta in medidas if cuenta[1] > 0]
    ultimas = ultimas[-PASADAS_POR_LADO:]
    if not ultimas:
        return None
    con_acordes = ultimas[-1][0].tiene_acordes
    desfases = [
        c.desfase_medio_ms
        for c, _ in ultimas
        if not c.tiene_acordes and c.desfase_medio_ms is not None
    ]
    return CompasDelMapa(
        numero=numero,
        medida="suenan" if con_acordes else "a tiempo",
        buenas=sum(cuenta[0] for _, cuenta in ultimas),
        total=sum(cuenta[1] for _, cuenta in ultimas),
        pasadas=len(ultimas),
        desfase_ms=float(np.median(desfases)) if desfases else None,
    )


def _proponer_tramo(
    mapa: tuple[CompasDelMapa, ...], peores: tuple[CompasDelMapa, ...]
) -> tuple[int, int] | None:
    """El tramo de compases contiguos que rodea al peor.

    Se juntan los flojos que se tocan o que dejan UN compas en medio, y se toma el
    grupo del peor. Si es mas largo que una frase, la ventana de cuatro que lo
    contiene y que peor va. Si es uno solo, se le añade el de antes, que es por donde
    se entra; y el de despues si antes no hay ninguno medido.
    """
    if not peores:
        return None
    peor = peores[0].numero
    flojos = {c.numero for c in peores}
    primero = ultimo = peor
    while flojos & {primero - 1, primero - 2}:
        primero = primero - 1 if primero - 1 in flojos else primero - 2
    while flojos & {ultimo + 1, ultimo + 2}:
        ultimo = ultimo + 1 if ultimo + 1 in flojos else ultimo + 2

    if ultimo - primero + 1 > COMPASES_MAXIMOS:
        # Un compas sin nada que medir no va mal: cuenta como perfecto.
        proporciones = {c.numero: c.proporcion for c in mapa}
        ventanas = range(
            max(primero, peor - COMPASES_MAXIMOS + 1),
            min(peor, ultimo - COMPASES_MAXIMOS + 1) + 1,
        )
        primero = min(
            ventanas,
            key=lambda desde: sum(
                proporciones.get(n, 1.0)
                for n in range(desde, desde + COMPASES_MAXIMOS)
            ),
        )
        ultimo = primero + COMPASES_MAXIMOS - 1

    if ultimo - primero + 1 < COMPASES_MINIMOS:
        # Los limites son los de lo medido: de la pieza no se guarda el largo, y un
        # tramo que se saliera de ella lo rechazaria el carril.
        if primero > mapa[0].numero:
            primero -= 1
        elif ultimo < mapa[-1].numero:
            ultimo += 1
    return (primero, ultimo)


def que_practicar(pasadas: tuple[RegistroDePasada, ...]) -> Practica:
    """El mapa de una pieza a un tempo y el tramo que se propone.

    `pasadas` tienen que compartir huella y factor de tempo, en orden de instante.
    """
    por_compas: dict[int, list[tuple[CompasDelRegistro, int]]] = {}
    for pasada in pasadas:
        for compas in pasada.compases:
            por_compas.setdefault(compas.numero, []).append(
                (compas, pasada.repeticiones)
            )
    candidatos = (_compas_del_mapa(n, por_compas[n]) for n in sorted(por_compas))
    mapa = tuple(c for c in candidatos if c is not None)
    peores = tuple(
        sorted(
            (c for c in mapa if c.proporcion < UMBRAL_DE_FLOJO),
            key=lambda c: (c.proporcion, c.numero),
        )
    )
    return Practica(mapa, peores, _proponer_tramo(mapa, peores))
