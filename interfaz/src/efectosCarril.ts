/**
 * El motion del carril: qué efectos hay vivos y en qué fase está cada uno.
 *
 * Es el `geometriaCarril` del movimiento. No sabe de canvas, no sabe de React y
 * no consulta el reloj: recibe el instante y devuelve números entre 0 y 1. Lo
 * que se pinta con ellos es de `Carril.tsx`, igual que con los rectángulos.
 *
 * LA TESIS, porque sin ella esto son efectos sueltos.
 *
 * El carril tenía un solo movimiento: las notas suben con el reloj. Nada acusaba
 * el único momento que importa, que es el impacto. Un acierto y un fallo se
 * distinguían por el color de un rectángulo que ya había pasado y por una línea
 * de texto debajo del lienzo. O sea que lo que el programa promete —«te voy
 * indicando si vas bien o mal»— llegaba tarde y fuera del sitio donde estás
 * mirando.
 *
 * Así que hay UN momento con autoría, el impacto, y cuatro apoyos que existen
 * para que ese momento se entienda:
 *
 * 1. **El impacto.** Donde cruzó y del color de su veredicto. Es el focal.
 * 2. **El rasgueo es un gesto.** Las cuerdas de un acorde impactan barridas de
 *    grave a aguda con el mismo desfase que usa el gemelo, así que se ve UN
 *    gesto y no cinco coincidencias.
 * 3. **La anticipación.** Lo inminente se levanta antes de llegar. Sin esto, una
 *    nota que llega y una que está lejos se diferencian solo en lo tenue, y el
 *    mecanismo de Guitar Hero es anticipar, no reaccionar.
 * 4. **El pulso.** La línea de ataque respira con el compás, que se sabe porque
 *    el tempo se sabe. Es lo que convierte la línea en un metrónomo que se ve.
 * 5. **Lo perdido.** Una nota sin cobrar se apaga cuando ya no puede cobrarse. Fallar tiene que leerse como fallar, no como ausencia.
 */

/** Lo que dura un impacto en pantalla, en segundos.
 *
 * 320 ms es una «entrada con autoría» corta (la tabla de motion pone 300-500 ms
 * para eso) y cabe de sobra entre dos corcheas a 120 ppm, que es lo que impide
 * que dos impactos seguidos se lean como uno solo y borroso. */
export const DURACION_IMPACTO_S = 0.32;

/** Cuánto antes de llegar a la línea empieza a levantarse una nota.
 *
 * 180 ms es el tiempo de reacción de alguien que ya sabe que viene: suficiente
 * para que el ojo lo registre como aviso y no como sobresalto. Más largo y la
 * mitad del carril está «inminente», que es no decir nada. */
export const ANTICIPACION_S = 0.18;

/** El desfase del barrido de un rasgueo, en segundos por cuerda.
 *
 * **ES EL MISMO NÚMERO QUE `DESFASE_DE_RASGUEO_S` DEL GEMELO**, y no es una
 * coincidencia estética: ahí vale 8 ms porque es la velocidad de una mano
 * rasgueando, medida contra el techo del detector de ataques. Si la pantalla
 * barriera a otra velocidad, estaría dibujando un gesto que nadie hace.
 *
 * No se importa de ninguna parte porque el núcleo es Python y esto TypeScript:
 * es un número duplicado a sabiendas: quien cambie el de
 * `nucleo/gemelo/interprete.py` tiene que cambiar este. */
export const DESFASE_DE_RASGUEO_S = 0.008;

/** Cuántos impactos pueden estar vivos a la vez.
 *
 * Un acorde de seis cuerdas son seis, y a 320 ms de vida solo se solapan los de
 * medio segundo: 24 es cuatro acordes seguidos, que ya es más de lo que cabe
 * tocar. El tope existe para que un defecto en otra parte -un paquete que
 * repitiera notas- no pueda convertir el bucle de dibujo en una lista infinita. */
export const IMPACTOS_MAXIMOS = 24;

/** Un impacto: qué cuerda, cuándo cruzó y de qué color se acusa. */
export interface Impacto {
  /** La nota de la pieza, para no acusar dos veces la misma. */
  indice: number;
  /** La cuerda, 1 a 6, que es la que decide el carril donde se pinta. */
  cuerda: number;
  /** Cuándo se acusó, en segundos del reloj de pantalla. */
  desdeS: number;
  /** El color del veredicto: ya lo decide `colorDeDesviacion`. */
  color: string;
  /** Si la nota se acertó. Un fallo se acusa igual -fallar es información- pero
   * con menos fuerza: el premio es para el acierto. */
  acertada: boolean;
}

/**
 * La fase de un impacto, de 0 (justo ahora) a 1 (acabado).
 *
 * Devuelve `null` cuando ya no hay nada que pintar, que es lo que usa el bucle
 * para tirarlo: así la decisión de cuándo muere un efecto está en un sitio y no
 * repartida entre el dibujo y la limpieza.
 */
export function faseDelImpacto(impacto: Impacto, instanteS: number): number | null {
  const transcurrido = instanteS - impacto.desdeS;
  if (transcurrido < 0 || transcurrido >= DURACION_IMPACTO_S) return null;
  return transcurrido / DURACION_IMPACTO_S;
}

/**
 * La curva del impacto: sale rápido y se va frenando.
 *
 * Es la exponencial de salida que pide el oficio (`cubic-bezier(0.16, 1, 0.3,
 * 1)` es su versión en CSS): el anillo gana casi todo su tamaño en el primer
 * tercio y luego se asienta. Una curva lineal parece un reloj; esta parece un
 * golpe.
 */
export function salidaExponencial(fase: number): number {
  const acotada = Math.min(Math.max(fase, 0), 1);
  return 1 - Math.pow(1 - acotada, 3);
}

/**
 * Cuánto se ha levantado una nota que está a punto de llegar, de 0 a 1.
 *
 * `segundosHastaLaLinea` es lo que le falta para cruzar. Por encima de
 * `ANTICIPACION_S` vale 0 -todavía no es inminente-; en el cruce vale 1. Pasada
 * la línea vuelve a 0: ya sonó, y seguir levantándola competiría con el impacto,
 * que es el que manda en ese instante.
 */
export function anticipacion(segundosHastaLaLinea: number): number {
  if (segundosHastaLaLinea <= 0 || segundosHastaLaLinea > ANTICIPACION_S) return 0;
  return salidaExponencial(1 - segundosHastaLaLinea / ANTICIPACION_S);
}

/**
 * El latido del compás, de 0 (entre pulsos) a 1 (justo en el pulso).
 *
 * `pulsosPorSegundo` sale del tempo efectivo, así que la línea respira más
 * despacio cuando se practica al 70 % y el usuario ve el tempo además de oírlo.
 *
 * La forma es una caída exponencial y no un seno: un pulso es un golpe seco con
 * cola, no una onda. Con un seno la línea pasa la mitad del tiempo creciendo,
 * que es anunciar un pulso que todavía no ha llegado.
 */
export function latido(instanteS: number, pulsosPorSegundo: number): number {
  if (!Number.isFinite(pulsosPorSegundo) || pulsosPorSegundo <= 0) return 0;
  const fraccion = instanteS * pulsosPorSegundo;
  const desdeElPulso = fraccion - Math.floor(fraccion);
  return Math.pow(1 - desdeElPulso, 4);
}

/** Lo que se espera antes de dar una nota por perdida: `VENTANA_DE_RASGUEO_S`
 * del nucleo. Hasta entonces una cuerda de acorde todavia puede cobrarse, y
 * agrisarla antes acusaria de un fallo que no ha ocurrido. */
export const GRACIA_DE_LA_PERDIDA_S = 0.8;
/** Cabe en lo que queda de estela (1 s) despues de la gracia. */
const APAGADO_S = 0.2;

/** Lo apagada que sale una nota sin cobrar, de 0 (nada) a 1 (del todo). */
export function apagadoDeLaPerdida(segundosDesdeLaLinea: number): number {
  const pasado = segundosDesdeLaLinea - GRACIA_DE_LA_PERDIDA_S;
  if (pasado <= 0) return 0;
  return salidaExponencial(Math.min(pasado / APAGADO_S, 1));
}

/**
 * Los impactos que hay que añadir al ver un estado nuevo, ya barridos.
 *
 * `yaAcusadas` son los índices que ya tienen impacto: una nota se acusa UNA vez,
 * y el estado la sigue trayendo en `tocadas` mientras dure la vuelta.
 *
 * **EL BARRIDO SE CALCULA AQUÍ Y NO AL PINTAR**, porque es una propiedad del
 * gesto y no del cuadro: las cuerdas de un acorde comparten `instante` en la
 * pieza, así que sin esto impactarían las seis exactamente a la vez y el rasgueo
 * se vería como un golpe de bloque. Se ordenan por cuerda de la más grave a la
 * más aguda -que es el orden físico de un rasgueo hacia abajo- y cada una sale
 * `DESFASE_DE_RASGUEO_S` después de la anterior.
 */
export function impactosNuevos(
  tocadas: readonly { indice: number; cuerda: number; acertada: boolean }[],
  yaAcusadas: ReadonlySet<number>,
  instanteS: number,
  colorDe: (indice: number) => string
): Impacto[] {
  const pendientes = tocadas.filter((t) => !yaAcusadas.has(t.indice));
  if (pendientes.length === 0) return [];
  // De grave a aguda. La cuerda 6 es la más grave en la numeración de la
  // guitarra, así que el barrido va de mayor a menor número.
  const barridas = [...pendientes].sort((una, otra) => otra.cuerda - una.cuerda);
  return barridas.map((tocada, puesto) => ({
    indice: tocada.indice,
    cuerda: tocada.cuerda,
    desdeS: instanteS + puesto * DESFASE_DE_RASGUEO_S,
    color: colorDe(tocada.indice),
    acertada: tocada.acertada,
  }));
}

/**
 * Los impactos que siguen vivos, con tope.
 *
 * El tope se aplica quedándose con los MÁS NUEVOS: si alguna vez hubiera más de
 * los que caben, lo que el usuario está mirando es lo que acaba de pasar.
 */
export function impactosVivos(impactos: readonly Impacto[], instanteS: number): Impacto[] {
  // Uno que aun no empezo SIGUE VIVO: las cuerdas barridas nacen en el futuro, y
  // tirarlas por no tener fase dejaba cada acorde con un solo anillo. El tope por
  // delante tira los que quedaron descolgados al volver atras el reloj (bucle).
  const vivos = impactos.filter((i) => {
    const transcurrido = instanteS - i.desdeS;
    return transcurrido < DURACION_IMPACTO_S && transcurrido > -DURACION_IMPACTO_S;
  });
  if (vivos.length <= IMPACTOS_MAXIMOS) return vivos;
  return vivos.slice(vivos.length - IMPACTOS_MAXIMOS);
}
