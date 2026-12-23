import { describe, expect, it } from "vitest";

import {
  LARGO_CABEZA,
  VELOCIDAD,
  colorDeNota,
  energiaDeRacha,
  pulsosVisibles,
  rachaDeAciertos,
  tramoDeNota,
  xDeCuerda,
} from "./escena3d";
import { colorDeCuerda } from "./geometriaCarril";
import type { NotaDePieza, NotaTocada } from "./tiposPieza";

const nota = (cambios: Partial<NotaDePieza> = {}): NotaDePieza => ({
  midi: 64, nombre: "E4", cuerda: 1, traste: 0, inicio_pulsos: 4, duracion_pulsos: 1, ...cambios,
});
const tocada = (indice: number, cambios: Partial<NotaTocada> = {}): NotaTocada => ({
  indice, midi: 64, nombre: "E4", cents: 0, desfase_s: 0, clasificacion: "a_tiempo",
  acertada: true, afinada: true, por_presencia: false, ...cambios,
});

describe("dónde cae cada nota", () => {
  it("el borde de ataque está en la línea justo cuando suena", () => {
    expect(tramoDeNota(nota(), 4, 60).frente).toBe(0);
  });

  it("lo que viene está por delante y lo que sonó pasa hacia la cámara", () => {
    expect(tramoDeNota(nota(), 3, 60).frente).toBeCloseTo(-VELOCIDAD);
    expect(tramoDeNota(nota(), 5, 60).frente).toBeCloseTo(VELOCIDAD);
  });

  it("a más tempo la misma nota está más cerca", () => {
    expect(tramoDeNota(nota(), 0, 120).frente).toBeGreaterThan(tramoDeNota(nota(), 0, 60).frente);
  });

  it("dos notas seguidas de la misma cuerda no se tocan", () => {
    const primera = tramoDeNota(nota(), 0, 60);
    const segunda = tramoDeNota(nota({ inicio_pulsos: 5 }), 0, 60);
    expect(segunda.frente).toBeLessThan(primera.fondo);
    expect(LARGO_CABEZA).toBeLessThan(VELOCIDAD);
  });

  it("reparte las cuerdas centradas, la primera a la izquierda", () => {
    expect(xDeCuerda(1, 6)).toBeLessThan(xDeCuerda(6, 6));
    expect(xDeCuerda(1, 6)).toBeCloseTo(-xDeCuerda(6, 6));
    expect(xDeCuerda(3, 5)).toBe(0);
  });
});

describe("la racha enciende el escenario", () => {
  it("cuenta hacia atrás y se corta en el último fallo", () => {
    expect(rachaDeAciertos([tocada(0), tocada(1, { acertada: false }), tocada(2), tocada(3)])).toBe(2);
  });

  it("una nota perdida, que no llega en `tocadas`, también la corta", () => {
    expect(rachaDeAciertos([tocada(0), tocada(1), tocada(3)])).toBe(1);
  });

  it("no depende del orden en que llegan las cuerdas de un acorde", () => {
    expect(rachaDeAciertos([tocada(2), tocada(0), tocada(1)])).toBe(3);
    expect(rachaDeAciertos([])).toBe(0);
  });

  it("la luz va de 0 a 1 sin pasarse", () => {
    expect(energiaDeRacha(0)).toBe(0);
    expect(energiaDeRacha(5)).toBeLessThan(energiaDeRacha(20));
    expect(energiaDeRacha(1000)).toBeLessThanOrEqual(1);
  });
});

describe("colores y pulsos", () => {
  it("una nota pendiente lleva el color de su cuerda, igual que en el plano", () => {
    expect(colorDeNota(nota({ cuerda: 4 }), undefined)).toBe(colorDeCuerda(4));
    expect(colorDeNota(nota({ cuerda: 4 }), tocada(0, { cents: null }))).toBe(colorDeCuerda(4));
    expect(colorDeNota(nota(), tocada(0, { cents: 20, afinada: false }))).not.toBe(colorDeCuerda(1));
  });

  it("los pulsos visibles no empiezan antes de la pieza", () => {
    expect(pulsosVisibles(0, 60, 4, 1)).toEqual([0, 1, 2, 3, 4]);
    expect(pulsosVisibles(10, 120, 1, 0.5)).toEqual([19, 20, 21, 22]);
  });
});
