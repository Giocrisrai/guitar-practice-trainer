/** Traducciones de datos a pantalla para los ejercicios. Funciones puras. */

import type { Posicion } from "./tipos";
import type {
  EjercicioServidor,
  InformeServidor,
  InstrumentoEjercicio,
  IntentoAnterior,
  IntentoDeCambiosAnterior,
  ResumenDeFallos,
} from "./tiposEjercicio";

/**
 * Nombres de las doce clases de nota, en el orden del estándar MIDI.
 *
 * No es una decisión musical de este proyecto (eso vive en el núcleo): es la
 * tabla del propio estándar, la misma que usa `nucleo/musica.py`, y hace falta
 * aquí solo para poder ofrecer la raíz por nombre en vez de por número MIDI. El
 * día que el servidor publique los valores admisibles de cada parámetro, este
 * par de funciones se borra.
 */
const NOMBRES_NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

/** Nombre en notación científica: 40 -> "E2". */
export function nombreDeMidi(midi: number): string {
  const octava = Math.floor(midi / 12) - 1;
  return `${NOMBRES_NOTAS[((midi % 12) + 12) % 12]}${octava}`;
}

/** Número MIDI de un nombre en notación científica: "E2" -> 40. null si no se entiende. */
export function midiDeNombre(nombre: string): number | null {
  const partes = /^([A-G]#?)(-?\d+)$/.exec(nombre.trim());
  if (partes === null) return null;
  const clase = NOMBRES_NOTAS.indexOf(partes[1]);
  if (clase < 0) return null;
  return clase + 12 * (Number(partes[2]) + 1);
}

/**
 * Raíces que se pueden ofrecer, derivadas del instrumento ACTIVO.
 *
 * El rango no se escribe aquí: va de la cuerda más grave del instrumento a la
 * más aguda más sus trastes, dato que el servidor publica en
 * `/api/ejercicios/instrumento`. Elegir a mano "de C2 a C6" sería inventar un
 * rango musical en la interfaz, que es justo el defecto que este proyecto ya
 * arrastró tres veces.
 *
 * Se deriva del instrumento activo, no de todos los perfiles que el servidor
 * conoce: los ejercicios se generan con el perfil que el usuario tiene puesto
 * en el afinador, así que ofrecer raíces de OTRO instrumento (por ejemplo la
 * guitarra, con el bajo enchufado) es ofrecer algo que luego el servidor
 * rechaza con un 400.
 */
export function raicesElegibles(
  instrumento: InstrumentoEjercicio | null
): { midi: number; nombre: string }[] {
  if (instrumento === null) return [];
  const midis: number[] = [];
  for (const cuerda of instrumento.cuerdas) {
    const midi = midiDeNombre(cuerda.nota);
    if (midi !== null) midis.push(midi);
  }
  if (midis.length === 0) return [];
  const desde = Math.min(...midis);
  const hasta = Math.max(...midis) + instrumento.trastes;
  return Array.from({ length: hasta - desde + 1 }, (_, i) => ({
    midi: desde + i,
    nombre: nombreDeMidi(desde + i),
  }));
}

/** Números de cuerda que tiene el instrumento activo, de aguda a grave. */
export function cuerdasElegibles(instrumento: InstrumentoEjercicio | null): number[] {
  if (instrumento === null) return [];
  return instrumento.cuerdas.map((cuerda) => cuerda.numero).sort((a, b) => a - b);
}

/** Fraccion completada del ejercicio, entre 0 y 1. */
export function fraccionProgreso(indice: number, total: number): number {
  if (total <= 0) return 0;
  return Math.max(0, Math.min(1, indice / total));
}

/**
 * Texto del ultimo fallo, o null si no lo hubo.
 *
 * Decir que sono ademas de que se esperaba es lo que convierte un "mal" en una
 * correccion util: el usuario ve si se equivoco de cuerda, de traste o de octava.
 */
export function mensajeDeFallo(esperada: string | null, sonada: string | null): string | null {
  if (esperada === null || sonada === null) return null;
  return `Esperaba ${esperada} y sono ${sonada}`;
}

/**
 * Desviacion de una nota del informe, en palabras.
 *
 * `cents === null` significa que la nota NO se acerto; `0.0` significa acertada y
 * perfectamente afinada. Son cosas distintas y aqui se dicen distintas: tratar
 * el null como un cero pintaria como impecable justo la nota que nunca salio.
 */
export function textoDesviacion(cents: number | null): string {
  if (cents === null) return "no acertada";
  const signo = cents > 0 ? "+" : "";
  return `${signo}${cents.toFixed(1)} cents`;
}

/**
 * Posiciones de las notas que ya se acertaron, para la capa tenue del mastil.
 *
 * Es un cruce de dos arrays que el servidor ya publica —el informe dice que
 * notas se acertaron y con que indice, y el ejercicio dice donde cae cada
 * indice—, no un calculo propio. Una nota puede valer en varias posiciones y el
 * servidor no publica en cual se toco, asi que se marcan todas las que valian.
 */
export function posicionesAcertadas(
  ejercicio: EjercicioServidor | null,
  informe: InformeServidor | null
): Posicion[] {
  if (ejercicio === null || informe === null) return [];
  const posiciones: Posicion[] = [];
  for (const intento of informe.notas) {
    if (intento.cents === null) continue;
    const nota = ejercicio.notas[intento.indice];
    if (nota !== undefined) posiciones.push(...nota.posiciones);
  }
  return posiciones;
}

/**
 * Resumen en una frase de como fue el ejercicio.
 *
 * Los 0,8 y 0,5 son umbrales de PRESENTACION: deciden el adjetivo de una frase y
 * nada mas. Cualquier umbral que afecte a la CORRECCION —cuantos intentos hacen
 * dificil una nota, cuantos fallos abren la ayuda, cuantos cents siguen siendo
 * acierto— vive en el nucleo y llega ya decidido en el payload. Esa frontera ya
 * se cruzo dos veces en este proyecto (la tolerancia de afinacion y el umbral de
 * notas dificiles acabaron migrando al nucleo): si algun dia uno de estos dos
 * numeros empieza a cambiar un veredicto, su sitio es el nucleo, no este archivo.
 */
export function calificacion(aciertosALaPrimera: number, total: number): string {
  if (total <= 0) return "Sin notas";
  if (aciertosALaPrimera === total) return "Perfecto: todas a la primera";
  const proporcion = aciertosALaPrimera / total;
  if (proporcion >= 0.8) return "Muy bien: casi todas a la primera";
  if (proporcion >= 0.5) return "Bien, con algunas que costaron";
  return "Hay material para practicar";
}

/**
 * La pista tras un fallo en un ejercicio de oído: qué sonó y hacia dónde buscar.
 *
 * Es el hermano de `mensajeDeFallo` para cuando la nota pedida no se puede
 * nombrar: «Esperaba E3 y sonó F3» escribiría la respuesta. Lo que sí se dice es
 * lo que el alumno tocó —el afinador ya lo enseña— y si la que busca queda más
 * arriba o más abajo, que es lo que un profesor diría al lado.
 *
 * No decide nada: compara dos alturas que el servidor ya publica. Si el nombre
 * de lo que sonó no se entiende, se dice que no es esa y no se inventa un
 * sentido.
 */
export function pistaDeOido(esperadaMidi: number | null, sonada: string | null): string | null {
  if (esperadaMidi === null || sonada === null) return null;
  const sonadaMidi = midiDeNombre(sonada);
  if (sonadaMidi === null || sonadaMidi === esperadaMidi) return `Sonó ${sonada}: no es esa`;
  const sentido = esperadaMidi > sonadaMidi ? "más aguda" : "más grave";
  return `Sonó ${sonada}: la que buscas es ${sentido}`;
}

/**
 * Qué se le pide al alumno en un ejercicio de oído, en una frase.
 *
 * En el eco la referencia ES la respuesta (`referencia_midi === midi`); en los
 * intervalos suena la nota de partida y el intervalo lo dice el título del
 * ejercicio, que viene del núcleo. Aquí no se nombra ningún intervalo: eso sería
 * repetir en la interfaz la tabla de `teoria.py`.
 */
export function instruccionDeOido(midi: number, referenciaMidi: number | null): string {
  if (referenciaMidi === midi) return "Toca la nota que suena.";
  return "Suena la nota de partida: toca la que está a ese intervalo por encima.";
}

/**
 * El nombre de la nota que se acaba de acertar, o null si la actual es la primera.
 *
 * En un ejercicio de oído la nota se calla mientras se busca; decirla en cuanto
 * se acierta es lo que une el sonido con el nombre, y ya no regala nada.
 */
export function nombreDeLaAnterior(
  informe: InformeServidor | null,
  indiceActual: number
): string | null {
  if (informe === null) return null;
  const anterior = informe.notas.find((n) => n.indice === indiceActual - 1 && n.cents !== null);
  return anterior?.nombre ?? null;
}

/** «1 fallo», «3 fallos»: el número con su palabra en singular o plural. */
function contar(cuantos: number, singular: string, plural: string): string {
  return `${cuantos} ${cuantos === 1 ? singular : plural}`;
}

/**
 * Lo que sonó antes de acertar una nota, en palabras.
 *
 * Es lo que un informe de oído tiene que decir y uno de lectura no necesitaba:
 * no cuántas veces se falló, sino CON QUÉ se confundió la nota.
 */
export function textoDeFallos(fallos: string[]): string {
  if (fallos.length === 0) return "a la primera";
  if (fallos.length === 1) return `antes sonó ${fallos[0]}`;
  return `antes sonaron ${fallos.slice(0, -1).join(", ")} y ${fallos[fallos.length - 1]}`;
}

/**
 * El resumen de los fallos, en frases. Una por dato, y solo las que dicen algo.
 *
 * No saca conclusiones: «4 por arriba y 1 por abajo» se dice tal cual, y si eso
 * es una tendencia o una casualidad lo decide quien lo lee. Las cuentas vienen
 * hechas del núcleo.
 */
export function frasesDeFallos(resumen: ResumenDeFallos): string[] {
  if (resumen.fallos === 0) return ["Ninguna nota equivocada: todas a la primera."];
  const frases = [
    `${contar(resumen.fallos, "nota equivocada", "notas equivocadas")} antes de acertar: ` +
      `${resumen.por_arriba} por arriba y ${resumen.por_abajo} por abajo.`,
  ];
  if (resumen.de_octava > 0) {
    frases.push(
      resumen.de_octava === 1
        ? "1 era la nota pedida, pero en otra octava."
        : `${resumen.de_octava} eran la nota pedida, pero en otra octava.`
    );
  }
  if (resumen.a_un_semitono > 0) {
    frases.push(
      resumen.a_un_semitono === 1
        ? "1 se quedó a un semitono."
        : `${resumen.a_un_semitono} se quedaron a un semitono.`
    );
  }
  if (resumen.distancia_mediana !== null) {
    frases.push(
      `Distancia típica del fallo: ${contar(resumen.distancia_mediana, "semitono", "semitonos")}.`
    );
  }
  return frases;
}

/**
 * Un intento anterior, en una línea: «14 dic — 5 de 8 a la primera, a 60 ppm».
 * Sin fecha, la línea empieza por la cuenta.
 *
 * El tempo va siempre: el mismo ejercicio se puede repetir más deprisa, y «6 de
 * 8» a 90 no es peor que «7 de 8» a 60. Las notas con la respuesta enseñada se
 * dicen solo si las hubo.
 */
export function textoDeIntento(intento: IntentoAnterior): string {
  const dia = diaDeIntento(intento.cuando);
  const cuenta = `${intento.aciertos_a_la_primera} de ${intento.notas} a la primera, a ${intento.tempo} ppm`;
  const base = dia === null ? cuenta : `${dia} — ${cuenta}`;
  if (intento.con_ayuda === 0) return base;
  return `${base} (${contar(intento.con_ayuda, "nota", "notas")} con ayuda)`;
}

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

/**
 * El día de un intento, «14 dic», o `null` si no trae fecha que se entienda.
 *
 * Se lee del texto y no con `Date`: el servidor escribe su hora local sin zona,
 * y pasarla por `Date` podría correr el día según dónde esté el navegador. El
 * año no se dice: lo que se compara son días cercanos.
 */
export function diaDeIntento(cuando: string | null | undefined): string | null {
  const partes = /^(\d{4})-(\d{2})-(\d{2})/.exec(cuando ?? "");
  if (partes === null) return null;
  const mes = MESES[Number(partes[2]) - 1];
  const dia = Number(partes[3]);
  if (mes === undefined || dia < 1 || dia > 31) return null;
  return `${dia} ${mes}`;
}

/** Si un intento anterior es de cambios de acorde y no de notas. */
export function esIntentoDeCambios(
  intento: IntentoAnterior | IntentoDeCambiosAnterior
): intento is IntentoDeCambiosAnterior {
  return "acordes" in intento;
}

/**
 * Un intento anterior de cambios de acorde, en una línea:
 * «14 dic — 1.50 s por cambio, 8 de 8 acordes, a 60 ppm».
 *
 * Empieza por el tiempo de cambio porque es la cifra de cabecera de ese informe.
 * Sin ningún cambio medido no se escribe un «0.00 s»: se dice que no hubo.
 */
export function textoDeIntentoDeCambios(intento: IntentoDeCambiosAnterior): string {
  const dia = diaDeIntento(intento.cuando);
  const medio = intento.tiempo_medio_de_cambio_s;
  const cambio = medio === null ? "sin cambios medidos" : `${medio.toFixed(2)} s por cambio`;
  const cuenta = `${cambio}, ${intento.logrados} de ${intento.acordes} acordes, a ${intento.tempo} ppm`;
  return dia === null ? cuenta : `${dia} — ${cuenta}`;
}
