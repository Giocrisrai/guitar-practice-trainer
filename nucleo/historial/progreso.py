"""Si un compas va mejor que antes, peor, o todavia no se puede decir.

LO QUE ESTE MODULO PROMETE NO HACER es nombrar ruido. Es el anti objetivo de la
spec (§2): un «vas mejorando» falso es peor que el silencio, porque el usuario
decide con el que practicar.

Tres reglas, y las tres quitan respuestas en vez de darlas:

* **Solo se compara lo comparable**: misma huella, mismo tramo y mismo tempo
  (`RegistroDePasada.clave_comparable`). No se corrige por tempo, porque el modelo
  de como escala el error con el tempo no existe medido.
* **Solo lo que el recorte dejo entero.** De lo anterior a `DIAS_COMPLETOS` queda
  LA MEJOR pasada de cada dia; compararla con las de hoy, que estan todas, diria
  «empeoraste» a quien toca igual. Esas pasadas no entran.
* **La diferencia tiene que superar lo que bailan las propias pasadas.**

DOS MEDIDAS QUE NO SE SUMAN (spec §4.2.1). En un compas sin acordes, las notas
limpias sobre las medibles; en uno con acordes, las acertadas sobre las escritas,
porque ahi el ritmo se mide una vez por rasgueo y solo puede dar 0 % o 100 %. El
desfase va aparte y solo en los compases sin acordes, por lo mismo.

LO QUE NO SE SABE: si detecta progreso DE VERDAD. El gemelo toca siempre igual de
bien, asi que aqui solo se prueba la aritmetica y cuanto se equivoca con ruido.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

import numpy as np

from nucleo.historial.registro import (
    DIAS_COMPLETOS,
    CompasDelRegistro,
    Historial,
    RegistroDePasada,
)

# Cuantas pasadas lleva cada lado: las ultimas N contra las N anteriores.
#
# NO ESTA CALIBRADO con nadie tocando. Lo unico medido es cuanto se equivoca con
# RUIDO PURO (series normales independientes sin cambio, 200000 simulaciones,
# K = 2,5): con N = 3 nombra un cambio falso el 24 % de las veces, con N = 5 el
# 6,4 % y con N = 8 el 1 %. Una pieza tiene decenas de compases, asi que un 6 %
# seria una noticia falsa en cada informe. El precio de 8 es esperar a tener 16.
PASADAS_POR_LADO = 8

# Cuantas dispersiones tiene que superar la diferencia. Misma simulacion y misma
# advertencia. Con las dos medidas de abajo, un musico simulado que no cambia sale
# «cambiado» como mucho un 2 % de las veces. Las pasadas reales de una tarde NO son
# independientes (se calienta, se cansa), y cuanto sube eso solo lo dira un
# historial lleno.
DISPERSIONES_PARA_NOMBRAR = 2.5

# Lo que separa dos desfases por debajo de lo que el instrumento distingue: un
# cuadro de analisis (21 ms). Con pasadas identicas la dispersion es cero y sin
# este suelo un milisegundo ya seria noticia.
SUELO_DEL_DESFASE_MS = 21.0

# Pasa la desviacion absoluta mediana a la escala de una desviacion tipica.
ESCALA_NORMAL_DE_LA_MAD = 1.4826

Veredicto = Literal["mejor", "peor", "sin cambio", "faltan pasadas"]
Medida = Literal["a tiempo", "suenan", "desfase"]


@dataclass(frozen=True)
class CambioDelCompas:
    """Una medida de un compas, antes y ahora.

    `antes` y `ahora` son proporciones medias de 0 a 1, o la mediana de los
    milisegundos CON SIGNO si la medida es el desfase. Son None cuando faltan pasadas. `umbral` es lo que
    la diferencia tenia que superar.
    """

    numero: int
    medida: Medida
    veredicto: Veredicto
    pasadas: int
    antes: float | None = None
    ahora: float | None = None
    umbral: float | None = None


def _dispersion(antes: np.ndarray, ahora: np.ndarray) -> float:
    """Lo que bailan las pasadas alrededor de la mediana de SU lado.

    Cada lado contra la suya: contra una comun, una mejora de verdad se contaria
    como dispersion y se taparia a si misma.
    """
    residuos = np.concatenate([antes - np.median(antes), ahora - np.median(ahora)])
    return float(ESCALA_NORMAL_DE_LA_MAD * np.median(np.abs(residuos)))


def _error_de_la_diferencia(
    antes: np.ndarray, ahora: np.ndarray, notas: int
) -> float:
    """El error tipico de la diferencia de las dos proporciones medias.

    **AQUI SE USA LA MEDIA Y NO LA MEDIANA, y se aparta de la spec (§4.4) porque la
    mediana MENTIA.** Una proporcion de una o dos notas solo da unos pocos valores:
    su mediana salta de 0 a 1 con dispersion cero. Medido con un musico simulado que
    no cambia: hasta el 6 % de las medidas nombraban un cambio.

    Se toma la MAYOR de dos dispersiones por pasada. La binomial,
    sqrt(p (1 - p) / notas), es lo minimo que puede bailar aunque por casualidad
    salieran todas iguales. La observada sube con una pasada atipica, que es lo que
    la mediana buscaba: una sola ya no basta para nombrar un cambio.
    """
    p = float(np.mean(np.concatenate([antes, ahora])))
    binomial = p * (1.0 - p) / notas
    observada = float(np.var(antes, ddof=1) + np.var(ahora, ddof=1)) / 2.0
    return float(np.sqrt(2.0 * max(binomial, observada) / PASADAS_POR_LADO))


def _cambio(
    numero: int, medida: Medida, valores: list[float], notas: int
) -> CambioDelCompas:
    """Compara los dos lados de una serie ya ordenada en el tiempo."""
    if len(valores) < 2 * PASADAS_POR_LADO:
        return CambioDelCompas(numero, medida, "faltan pasadas", len(valores))
    ultimos = np.asarray(valores[-2 * PASADAS_POR_LADO :], dtype=float)
    antes, ahora = ultimos[:PASADAS_POR_LADO], ultimos[PASADAS_POR_LADO:]
    if medida == "desfase":
        m_antes, m_ahora = float(np.median(antes)), float(np.median(ahora))
        umbral = max(
            SUELO_DEL_DESFASE_MS,
            DISPERSIONES_PARA_NOMBRAR * _dispersion(antes, ahora),
        )
        # Mejorar es acercarse a cero: de -60 a -10 se mejora, y de -10 a +60 no.
        mejora = abs(m_antes) - abs(m_ahora)
    else:
        m_antes, m_ahora = float(np.mean(antes)), float(np.mean(ahora))
        # Sin suelo: la binomial solo vale cero cuando todo salio igual.
        umbral = DISPERSIONES_PARA_NOMBRAR * _error_de_la_diferencia(
            antes, ahora, notas
        )
        mejora = m_ahora - m_antes
    if abs(mejora) <= umbral:
        veredicto: Veredicto = "sin cambio"
    else:
        veredicto = "mejor" if mejora > 0 else "peor"
    return CambioDelCompas(
        numero, medida, veredicto, len(valores), m_antes, m_ahora, umbral
    )


def _proporcion(compas: CompasDelRegistro, repeticiones: int) -> tuple[float, int] | None:
    """La proporcion que manda en este compas y sobre cuantas notas, o None."""
    buenas, total = (
        (compas.acertadas, compas.escritas)
        if compas.tiene_acordes
        else (compas.limpias, compas.medibles)
    )
    notas = total * max(1, repeticiones)
    return None if notas == 0 else (buenas / notas, notas)


def progreso(
    historial: Historial, clave: tuple[str, int, int, float], ahora: datetime
) -> tuple[CambioDelCompas, ...]:
    """Como va cada compas de una serie comparable, en orden de compas.

    `clave` es la `clave_comparable` de la serie. Un compas del que no hay nada que
    medir no sale: no es «faltan pasadas», es que no hay nota que contar.
    """
    frontera = ahora - timedelta(days=DIAS_COMPLETOS)
    serie: list[RegistroDePasada] = sorted(
        (
            p
            for p in historial.pasadas
            if p.clave_comparable == clave and p.instante >= frontera
        ),
        key=lambda p: p.instante,
    )
    cambios: list[CambioDelCompas] = []
    for numero in sorted({c.numero for p in serie for c in p.compases}):
        proporciones: list[float] = []
        desfases: list[float] = []
        notas: list[int] = []
        con_acordes = False
        for pasada in serie:
            for compas in pasada.compases:
                if compas.numero != numero:
                    continue
                con_acordes = compas.tiene_acordes
                medido = _proporcion(compas, pasada.repeticiones)
                if medido is not None:
                    proporciones.append(medido[0])
                    notas.append(medido[1])
                if not compas.tiene_acordes and compas.desfase_medio_ms is not None:
                    desfases.append(compas.desfase_medio_ms)
        if proporciones:
            cambios.append(
                _cambio(
                    numero,
                    "suenan" if con_acordes else "a tiempo",
                    proporciones,
                    notas=min(notas),
                )
            )
        if desfases:
            cambios.append(_cambio(numero, "desfase", desfases, notas=1))
    return tuple(cambios)
