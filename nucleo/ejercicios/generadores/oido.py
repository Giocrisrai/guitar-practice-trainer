"""Generador del ejercicio de eco: suena una nota y la buscas en el mastil.

Es el ejercicio de oido mas simple que hay, y el unico que este programa puede
corregir mejor que una aplicacion de movil: no se contesta pulsando un boton con
un nombre, se contesta TOCANDO la nota, que es para lo que un guitarrista quiere
el oido. El de intervalos pide un paso mas (oir una nota y tocar otra); este es
el de antes: oir una nota y encontrarla.
"""

from dataclasses import replace

from nucleo.ejercicios.generadores.lectura import generar_lectura
from nucleo.ejercicios.modelo import Ejercicio


def generar_eco(
    perfil_clave: str = "guitarra_estandar",
    cuerda: int | None = None,
    traste_minimo: int = 0,
    traste_maximo: int = 5,
    tempo: int = 60,
    repeticiones: int = 8,
    semilla: int | None = None,
) -> Ejercicio:
    """Genera notas sueltas que suenan y hay que encontrar sin verlas escritas.

    Es el ejercicio de lectura con dos cambios: cada nota es su propia
    referencia (`referencia_midi == midi`, suena exactamente lo que se pide) y el
    ejercicio va marcado `de_oido`, asi que la pantalla no la nombra. Por eso se
    construye SOBRE `generar_lectura` y no a su lado: el muestreo, la restriccion
    de cuerda, la regla de no repetir dos notas seguidas y los mensajes de error
    son los mismos, y copiarlos seria tener que corregirlos en pareja.

    El rango por defecto es mas corto que el de lectura (trastes 0 a 5 y no 0 a
    12): de oido, veintidos notas candidatas son muchas mas que escritas. No esta
    medido; es un punto de partida que el alumno ensancha cuando le sobre.
    """
    lectura = generar_lectura(
        perfil_clave=perfil_clave,
        cuerda=cuerda,
        traste_minimo=traste_minimo,
        traste_maximo=traste_maximo,
        tempo=tempo,
        repeticiones=repeticiones,
        semilla=semilla,
    )
    donde = f"en la cuerda {cuerda}" if cuerda is not None else "en cualquier cuerda"
    return replace(
        lectura,
        clave=f"eco_{cuerda or 'todas'}_{traste_minimo}_{traste_maximo}",
        nombre=f"Eco: toca lo que suena, {donde}",
        descripcion=(
            f"{len(lectura.notas)} notas que suenan y tienes que encontrar {donde}, "
            f"entre los trastes {traste_minimo} y {traste_maximo}, sin verlas escritas."
        ),
        notas=tuple(replace(nota, referencia_midi=nota.midi) for nota in lectura.notas),
        de_oido=True,
    )
