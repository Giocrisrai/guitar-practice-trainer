/** Lo que publica `GET /api/practica` (`servidor/practica.py`). */

/** «a tiempo»: notas limpias sobre medibles. «suenan»: cuerdas acertadas sobre
 * escritas, que es lo que manda en un compás con acordes. */
export type MedidaDeCompas = "a tiempo" | "suenan";

export interface CompasDelMapa {
  numero: number;
  medida: MedidaDeCompas;
  buenas: number;
  total: number;
  pasadas: number;
  /** Mediana con signo: negativo es adelantarse. `null` si no se midió. */
  desfase_ms: number | null;
}

/** Un cambio que supera el ruido. Los que no, no viajan. */
export interface CambioNombrado {
  numero: number;
  medida: MedidaDeCompas | "desfase";
  veredicto: "mejor" | "peor";
  antes: number;
  ahora: number;
}

export interface PuntoDeLaSerie {
  instante: string;
  a_tiempo: number | null;
  suenan: number | null;
}

export interface SerieDePractica {
  tramo: [number, number];
  puntos: PuntoDeLaSerie[];
  /** Cuántas de las `pasadas_necesarias` hay para poder decir si algo cambió. */
  pasadas: number;
  cambios: CambioNombrado[];
}

export interface TempoDePractica {
  factor_tempo: number;
  pasadas: number;
  ultima: string;
  /** `null`: no hay ningún compás flojo a este tempo. */
  tramo: [number, number] | null;
  /** En orden de compás. Los que no tienen nada que medir no salen. */
  mapa: CompasDelMapa[];
  /** Los números de los flojos, del peor al mejor. */
  peores: number[];
  series: SerieDePractica[];
}

export interface PiezaDePractica {
  nombre: string;
  huella: string;
  /** Si el servidor tiene la pieza a mano para volver a tocarla. */
  se_puede_abrir: boolean;
  tempos: TempoDePractica[];
}

export interface RespuestaPractica {
  /** Si hay historial en disco o solo lo tocado desde que arrancó el programa. */
  guardado: boolean;
  dias: number;
  umbral: number;
  pasadas_necesarias: number;
  piezas: PiezaDePractica[];
}
