"""Lo que enseña la pantalla de qué practicar, armado para el navegador.

Aquí no se mide nada: el mapa y el tramo salen de `nucleo.historial.practica`, y si
algo cambió de verdad lo dice `nucleo.historial.progreso`. Este módulo agrupa las
pasadas por pieza y tempo y las pone en el orden en que se leen.
"""

from datetime import datetime

from nucleo.historial.practica import (
    UMBRAL_DE_FLOJO,
    CompasDelMapa,
    proporcion_acertada,
    proporcion_limpia,
    que_practicar,
    recientes,
)
from nucleo.historial.progreso import PASADAS_POR_LADO, CambioDelCompas, progreso
from nucleo.historial.registro import DIAS_COMPLETOS, Historial, RegistroDePasada


def _compas(compas: CompasDelMapa) -> dict:
    return {
        "numero": compas.numero,
        "medida": compas.medida,
        "buenas": compas.buenas,
        "total": compas.total,
        "pasadas": compas.pasadas,
        "desfase_ms": compas.desfase_ms,
    }


def _cambio(cambio: CambioDelCompas) -> dict:
    return {
        "numero": cambio.numero,
        "medida": cambio.medida,
        "veredicto": cambio.veredicto,
        "antes": cambio.antes,
        "ahora": cambio.ahora,
    }


def _serie(pasadas: list[RegistroDePasada], ahora: datetime) -> dict:
    """La tendencia de un tramo a un tempo: los puntos y lo que cambió de verdad.

    Solo los cambios NOMBRADOS viajan. `pasadas` y `pasadas_necesarias` dicen si el
    silencio es «todavía no se puede decir» o «nada por encima del ruido».
    """
    cambios = progreso(Historial(tuple(pasadas)), pasadas[0].clave_comparable, ahora)
    return {
        "tramo": list(pasadas[0].tramo),
        "puntos": [
            {
                "instante": p.instante.isoformat(timespec="seconds"),
                "a_tiempo": proporcion_limpia(p),
                "suenan": proporcion_acertada(p),
            }
            for p in pasadas
        ],
        # De las medidas, la que MÁS tiene: es la primera de la que se podrá decir
        # algo. Una pasada sin notas medibles no cuenta, y por eso no es len().
        "pasadas": max((c.pasadas for c in cambios), default=0),
        "cambios": [
            _cambio(c) for c in cambios if c.veredicto in ("mejor", "peor")
        ],
    }


def _por_tempo(pasadas: list[RegistroDePasada], ahora: datetime) -> dict:
    practica = que_practicar(tuple(pasadas))
    series: dict[tuple, list[RegistroDePasada]] = {}
    for pasada in pasadas:
        series.setdefault(pasada.clave_comparable, []).append(pasada)
    return {
        "factor_tempo": pasadas[0].clave_comparable[3],
        "pasadas": len(pasadas),
        "ultima": pasadas[-1].instante.isoformat(timespec="seconds"),
        "tramo": None if practica.tramo is None else list(practica.tramo),
        "mapa": [_compas(c) for c in practica.mapa],
        "peores": [c.numero for c in practica.peores],
        # La más tocada primero: es de la que antes se podrá decir algo.
        "series": [
            _serie(serie, ahora)
            for serie in sorted(series.values(), key=len, reverse=True)
        ],
    }


def resumen_de_practica(
    historial: Historial, ahora: datetime, se_puede_abrir, guardado: bool
) -> dict:
    """Todo lo que la pantalla enseña, la pieza tocada más recientemente primero.

    `se_puede_abrir(huella)` dice si el servidor tiene esa pieza a mano: del
    historial solo sale una huella, y con ella no se puede volver a tocar nada.
    """
    piezas: dict[str, dict[float, list[RegistroDePasada]]] = {}
    nombres: dict[str, str] = {}
    for pasada in recientes(historial, ahora):
        huella, _, _, factor = pasada.clave_comparable
        piezas.setdefault(huella, {}).setdefault(factor, []).append(pasada)
        # El último nombre gana: si se renombró el archivo, vale el de ahora.
        nombres[huella] = pasada.nombre_de_la_pieza

    def ultima(tempos: dict[float, list[RegistroDePasada]]) -> datetime:
        return max(pasadas[-1].instante for pasadas in tempos.values())

    return {
        "guardado": guardado,
        "dias": DIAS_COMPLETOS,
        "umbral": UMBRAL_DE_FLOJO,
        "pasadas_necesarias": 2 * PASADAS_POR_LADO,
        "piezas": [
            {
                "nombre": nombres[huella],
                "huella": huella,
                "se_puede_abrir": se_puede_abrir(huella),
                # El tempo tocado más recientemente, primero: es en el que se está.
                "tempos": [
                    _por_tempo(pasadas, ahora)
                    for pasadas in sorted(
                        tempos.values(), key=lambda p: p[-1].instante, reverse=True
                    )
                ],
            }
            for huella, tempos in sorted(
                piezas.items(), key=lambda par: ultima(par[1]), reverse=True
            )
        ],
    }
