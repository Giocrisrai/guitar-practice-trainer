/**
 * La geometría del carril en 3D: de tiempo y cuerda a unidades de la escena.
 *
 * Es el `geometriaCarril` del escenario. Módulo puro: ni three.js, ni canvas, ni
 * reloj. Las reglas son las mismas que en el carril plano, y se reutilizan de
 * allí en vez de copiarlas: qué notas se ven, de qué color es cada cuerda y
 * cuándo se da una nota por perdida.
 *
 * Ejes: X reparte las cuerdas (la 1.ª a la izquierda, como en el plano), Y es la
 * altura y Z el tiempo. La línea de ataque está en Z = 0; lo que viene tiene Z
 * negativa y lo que ya sonó, positiva: pasa de largo hacia la cámara.
 */

import { colorDeCuerda, colorDeDesviacion } from "./geometriaCarril";
import type { NotaDePieza, NotaTocada } from "./tiposPieza";

/** Unidades de escena por segundo de pieza. */
export const VELOCIDAD = 5.5;
/** Ancho del carril de una cuerda. */
export const ANCHO_CUERDA = 1.15;
/** Lo que mide de largo la cabeza de una nota: el ataque, no la duración. */
export const LARGO_CABEZA = 0.95;
const HUECO_ENTRE_NOTAS = 0.08;

export function xDeCuerda(cuerda: number, cuerdas: number): number {
  return (cuerda - (cuerdas + 1) / 2) * ANCHO_CUERDA;
}

export interface Tramo {
  /** El borde de ATAQUE, el que llega primero a la línea. */
  frente: number;
  /** El borde de atrás: donde deja de sonar. */
  fondo: number;
  /** Segundos hasta la línea; negativo si ya la cruzó. */
  faltanS: number;
}

export function tramoDeNota(nota: NotaDePieza, instanteS: number, tempo: number): Tramo {
  const inicioS = (nota.inicio_pulsos * 60) / tempo;
  const duracionS = (nota.duracion_pulsos * 60) / tempo;
  const faltanS = inicioS - instanteS;
  const frente = -faltanS * VELOCIDAD || 0;
  const largo = Math.max(duracionS * VELOCIDAD - HUECO_ENTRE_NOTAS, 0.12);
  return { frente, fondo: frente - largo, faltanS };
}

/** El color de una nota: el de su cuerda, o el de su veredicto si ya sonó. */
export function colorDeNota(nota: NotaDePieza, tocada: NotaTocada | undefined): string {
  if (tocada === undefined) return colorDeCuerda(nota.cuerda);
  return tocada.acertada && tocada.cents === null
    ? colorDeCuerda(nota.cuerda)
    : colorDeDesviacion(tocada);
}

/**
 * Cuántas notas seguidas llevas acertadas, contando hacia atrás desde la última.
 *
 * Es lo que enciende el escenario. Se cuenta en orden ESCRITO: las cuerdas de un
 * acorde llegan desordenadas. Una nota que se dio por perdida no aparece en
 * `tocadas`, así que un hueco en los índices también corta la racha.
 */
export function rachaDeAciertos(tocadas: readonly NotaTocada[]): number {
  const enOrden = [...tocadas].sort((una, otra) => otra.indice - una.indice);
  let racha = 0;
  let esperado: number | null = null;
  for (const tocada of enOrden) {
    if (!tocada.acertada || (esperado !== null && tocada.indice !== esperado)) break;
    racha += 1;
    esperado = tocada.indice - 1;
  }
  return racha;
}

/** De racha a luz, de 0 a 1: sube rápido al principio y se asienta. */
export function energiaDeRacha(racha: number): number {
  return 1 - Math.exp(-Math.max(racha, 0) / 10);
}

/** Los pulsos que se ven ahora, para pintar sus líneas en el suelo. */
export function pulsosVisibles(
  instanteS: number,
  tempo: number,
  porDelanteS: number,
  porDetrasS: number
): number[] {
  const desde = Math.max(0, Math.ceil(((instanteS - porDetrasS) * tempo) / 60));
  const hasta = Math.floor(((instanteS + porDelanteS) * tempo) / 60);
  return Array.from({ length: Math.max(0, hasta - desde + 1) }, (_, i) => desde + i);
}
