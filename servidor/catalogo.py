"""Cómo se llaman en pantalla las cosas que el núcleo nombra con claves.

El núcleo identifica una escala como `pentatonica_menor` y un intervalo como
`septima_mayor`: son claves, sin acentos y con guiones bajos, y están bien así
porque viajan en peticiones y en nombres de ejercicio. Pero el configurador las
enseñaba tal cual en los desplegables, y un alumno no elige «pentatonica_menor».

Los nombres viven aquí, en el servidor, y no en la interfaz: la interfaz no debe
tener una tabla que haya que corregir a mano cada vez que el núcleo gane una
escala. Y no viven en el núcleo porque son texto para una pantalla.

Una clave que no esté en su tabla no rompe nada: `nombre_legible` saca un nombre
pasable de la propia clave. Que ninguna se quede sin nombre escrito lo vigila una
prueba, no este módulo.
"""

from collections.abc import Iterable, Mapping

NOMBRES_DE_ESCALAS: dict[str, str] = {
    "mayor": "Mayor",
    "menor_natural": "Menor natural",
    "pentatonica_mayor": "Pentatónica mayor",
    "pentatonica_menor": "Pentatónica menor",
    "blues": "Blues",
}

NOMBRES_DE_ARPEGIOS: dict[str, str] = {
    "mayor": "Mayor",
    "menor": "Menor",
    "septima": "Séptima",
    "menor_septima": "Menor séptima",
}

NOMBRES_DE_INTERVALOS: dict[str, str] = {
    "unisono": "Unísono",
    "segunda_menor": "Segunda menor",
    "segunda_mayor": "Segunda mayor",
    "tercera_menor": "Tercera menor",
    "tercera_mayor": "Tercera mayor",
    "cuarta_justa": "Cuarta justa",
    "tritono": "Tritono",
    "quinta_justa": "Quinta justa",
    "sexta_menor": "Sexta menor",
    "sexta_mayor": "Sexta mayor",
    "septima_menor": "Séptima menor",
    "septima_mayor": "Séptima mayor",
    "octava": "Octava",
}

NOMBRES_DE_DIRECCIONES: dict[str, str] = {
    "ascendente": "Ascendente",
    "descendente": "Descendente",
    "ambas": "Sube y baja",
}


def nombre_legible(clave: str, nombres: Mapping[str, str]) -> str:
    """El nombre de pantalla de una clave, o uno deducido si no tiene.

    El deducido es la clave con espacios y mayúscula inicial: `menor_armonica`
    sale «Menor armonica», sin su acento. No es bonito, pero se entiende, y es
    mejor que no ofrecer una escala recién añadida al núcleo.
    """
    return nombres.get(clave) or clave.replace("_", " ").capitalize()


def nombres_de(claves: Iterable[str], nombres: Mapping[str, str]) -> dict[str, str]:
    """De cada clave a su nombre de pantalla, en el orden en que llegan."""
    return {clave: nombre_legible(clave, nombres) for clave in claves}


def opciones_de(claves: Iterable[str], nombres: Mapping[str, str]) -> list[dict]:
    """Los valores admitidos de un parámetro cerrado, con su nombre de pantalla."""
    return [{"valor": clave, "nombre": nombre_legible(clave, nombres)} for clave in claves]
