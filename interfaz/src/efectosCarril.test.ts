import { describe, expect, it } from "vitest";

import {
  ANTICIPACION_S,
  DESFASE_DE_RASGUEO_S,
  DURACION_IMPACTO_S,
  GRACIA_DE_LA_PERDIDA_S,
  IMPACTOS_MAXIMOS,
  anticipacion,
  apagadoDeLaPerdida,
  faseDelImpacto,
  impactosNuevos,
  impactosVivos,
  latido,
  salidaExponencial,
  type Impacto,
} from "./efectosCarril";

function impacto(parciales: Partial<Impacto> = {}): Impacto {
  return {
    indice: 0,
    cuerda: 6,
    desdeS: 10,
    color: "#34d17a",
    acertada: true,
    ...parciales,
  };
}

describe("la fase de un impacto", () => {
  it("empieza en cero justo cuando se acusa", () => {
    expect(faseDelImpacto(impacto(), 10)).toBe(0);
  });

  it("llega a la mitad a la mitad de su duración", () => {
    expect(faseDelImpacto(impacto(), 10 + DURACION_IMPACTO_S / 2)).toBeCloseTo(0.5);
  });

  it("es nula cuando ya acabó, que es lo que lo hace morir", () => {
    expect(faseDelImpacto(impacto(), 10 + DURACION_IMPACTO_S)).toBeNull();
  });

  it("es nula ANTES de su instante, porque el barrido lo pone en el futuro", () => {
    // Una cuerda barrida nace con su desfase: hasta que le toca, no se pinta. Sin
    // esto, el barrido no existiría y el acorde impactaría de bloque.
    expect(faseDelImpacto(impacto({ desdeS: 10.008 }), 10)).toBeNull();
  });
});

describe("la curva del impacto", () => {
  it("va de cero a uno", () => {
    expect(salidaExponencial(0)).toBe(0);
    expect(salidaExponencial(1)).toBe(1);
  });

  it("gana la mayor parte en el primer tercio: es un golpe, no un reloj", () => {
    // Lineal daría 0,33. La exponencial de salida pasa de 0,7, que es lo que lo
    // hace leerse como impacto y no como barra de progreso.
    expect(salidaExponencial(1 / 3)).toBeGreaterThan(0.7);
  });

  it("acota lo que se le pase fuera de rango en vez de extrapolar", () => {
    expect(salidaExponencial(-1)).toBe(0);
    expect(salidaExponencial(5)).toBe(1);
  });
});

describe("la anticipación de lo inminente", () => {
  it("no levanta nada mientras la nota está lejos", () => {
    expect(anticipacion(ANTICIPACION_S * 2)).toBe(0);
  });

  it("está entera en el cruce", () => {
    expect(anticipacion(0.0001)).toBeGreaterThan(0.99);
  });

  it("vuelve a cero pasada la línea, para no competir con el impacto", () => {
    // ESTO es lo que separa las dos señales: antes de la línea avisa, en la línea
    // manda el impacto. Si siguiera levantando, las dos pelearían por el ojo en
    // el único instante que importa.
    expect(anticipacion(-0.05)).toBe(0);
  });

  it("crece de forma monótona al acercarse", () => {
    const lejos = anticipacion(ANTICIPACION_S * 0.9);
    const medio = anticipacion(ANTICIPACION_S * 0.5);
    const cerca = anticipacion(ANTICIPACION_S * 0.1);
    expect(medio).toBeGreaterThan(lejos);
    expect(cerca).toBeGreaterThan(medio);
  });
});

describe("el latido del compás", () => {
  it("está entero justo en el pulso", () => {
    expect(latido(0, 1)).toBe(1);
    expect(latido(2, 1)).toBe(1);
  });

  it("casi se ha ido a mitad de pulso: un pulso es un golpe con cola", () => {
    // Con un seno valdría 1 o 0 según la fase y pasaría media vuelta CRECIENDO,
    // que es anunciar un pulso que no ha llegado.
    expect(latido(0.5, 1)).toBeLessThan(0.1);
  });

  it("respira más despacio al practicar lento", () => {
    // A medio tempo, el mismo instante cae en otro punto del pulso. Lo que se
    // afirma es que el tempo entra en la cuenta, que es lo que hace que la línea
    // enseñe el tempo además de que se oiga.
    expect(latido(0.5, 1)).not.toBeCloseTo(latido(0.5, 0.5));
  });

  it("un tempo imposible no late en vez de dividir entre cero", () => {
    // El paquete del carril apagado manda tempo 0, y pasa por aquí.
    expect(latido(1, 0)).toBe(0);
    expect(latido(1, Number.NaN)).toBe(0);
  });
});

describe("lo que se perdió", () => {
  it("no se apaga antes de cruzar", () => {
    expect(apagadoDeLaPerdida(-0.1)).toBe(0);
  });

  it("no acusa a una cuerda que todavía puede cobrarse", () => {
    expect(apagadoDeLaPerdida(GRACIA_DE_LA_PERDIDA_S)).toBe(0);
    expect(apagadoDeLaPerdida(1)).toBeCloseTo(1);
  });

  it("no pasa de uno por mucho que lleve pasada", () => {
    expect(apagadoDeLaPerdida(10)).toBeCloseTo(1);
  });
});

describe("los impactos nuevos", () => {
  const colorDe = () => "#34d17a";

  it("acusa una nota que todavía no tenía impacto", () => {
    const nuevos = impactosNuevos(
      [{ indice: 3, cuerda: 5, acertada: true }],
      new Set(),
      10,
      colorDe
    );
    expect(nuevos).toHaveLength(1);
    expect(nuevos[0].indice).toBe(3);
    expect(nuevos[0].desdeS).toBe(10);
  });

  it("no acusa dos veces la misma nota", () => {
    // El estado sigue trayendo `tocadas` en cada paquete mientras dure la vuelta:
    // sin esto, la nota destellaría treinta veces por segundo.
    expect(
      impactosNuevos([{ indice: 3, cuerda: 5, acertada: true }], new Set([3]), 10, colorDe)
    ).toEqual([]);
  });

  it("barre un acorde de grave a aguda, que es el gesto de verdad", () => {
    // EL APOYO 2 DE LA TESIS. Las cuerdas de un acorde comparten instante en la
    // pieza; sin barrido impactarían las seis a la vez y se verían como un golpe
    // de bloque en vez de como una mano.
    const nuevos = impactosNuevos(
      [
        { indice: 1, cuerda: 2, acertada: true },
        { indice: 2, cuerda: 6, acertada: true },
        { indice: 3, cuerda: 4, acertada: true },
      ],
      new Set(),
      10,
      colorDe
    );
    expect(nuevos.map((i) => i.cuerda)).toEqual([6, 4, 2]);
    expect(nuevos.map((i) => i.desdeS)).toEqual([
      10,
      10 + DESFASE_DE_RASGUEO_S,
      10 + 2 * DESFASE_DE_RASGUEO_S,
    ]);
  });

  it("el barrido entero cabe de sobra en lo que dura un impacto", () => {
    // Si no cupiera, la primera cuerda se habría apagado antes de que impactara
    // la última y el acorde no se leería como UN gesto, que es todo el punto.
    expect(5 * DESFASE_DE_RASGUEO_S).toBeLessThan(DURACION_IMPACTO_S);
  });

  it("una nota suelta no paga ningún desfase", () => {
    const nuevos = impactosNuevos(
      [{ indice: 7, cuerda: 3, acertada: true }],
      new Set(),
      10,
      colorDe
    );
    expect(nuevos[0].desdeS).toBe(10);
  });

  it("toma el color del veredicto de quien lo sabe", () => {
    const nuevos = impactosNuevos(
      [{ indice: 9, cuerda: 1, acertada: false }],
      new Set(),
      10,
      (indice) => `color-${indice}`
    );
    expect(nuevos[0].color).toBe("color-9");
    expect(nuevos[0].acertada).toBe(false);
  });
});

describe("los impactos vivos", () => {
  it("tira los que ya acabaron", () => {
    const vivos = impactosVivos(
      [impacto({ indice: 0, desdeS: 0 }), impacto({ indice: 1, desdeS: 10 })],
      10.1
    );
    expect(vivos.map((i) => i.indice)).toEqual([1]);
  });

  it("no deja crecer la lista sin cota, y conserva los más nuevos", () => {
    // El tope no es por rendimiento de un acorde -seis caben- sino para que un
    // defecto en otra parte no pueda convertir el bucle de dibujo en una lista
    // infinita.
    const muchos = Array.from({ length: IMPACTOS_MAXIMOS + 5 }, (_, i) =>
      impacto({ indice: i, desdeS: 10 })
    );
    const vivos = impactosVivos(muchos, 10.1);
    expect(vivos).toHaveLength(IMPACTOS_MAXIMOS);
    expect(vivos[vivos.length - 1].indice).toBe(IMPACTOS_MAXIMOS + 4);
  });

  it("conserva las cuerdas barridas que aún no empezaron", () => {
    // Regresión: se tiraban, y de cada acorde solo impactaba una cuerda.
    const acorde = impactosNuevos(
      [6, 5, 4, 3, 2].map((cuerda, indice) => ({ indice, cuerda, acertada: true })),
      new Set(),
      10,
      () => "#ffffff"
    );
    expect(impactosVivos(acorde, 10)).toHaveLength(5);
  });

  it("tira los que quedan descolgados cuando el bucle vuelve atrás", () => {
    expect(impactosVivos([impacto({ desdeS: 10 })], 0)).toEqual([]);
  });

  it("una lista vacía no revienta", () => {
    expect(impactosVivos([], 10)).toEqual([]);
  });
});
