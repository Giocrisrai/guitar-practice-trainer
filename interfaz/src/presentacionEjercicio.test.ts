import { describe, expect, it } from "vitest";

import {
  calificacion,
  cuerdasElegibles,
  fraccionProgreso,
  diaDeIntento,
  esIntentoDeCambios,
  frasesDeFallos,
  instruccionDeOido,
  mensajeDeFallo,
  midiDeNombre,
  nombreDeLaAnterior,
  nombreDeMidi,
  pistaDeOido,
  posicionesAcertadas,
  raicesElegibles,
  textoDeFallos,
  textoDeIntento,
  textoDeIntentoDeCambios,
  textoDesviacion,
} from "./presentacionEjercicio";

describe("fraccionProgreso", () => {
  it("al empezar el progreso es cero", () => {
    expect(fraccionProgreso(0, 8)).toBe(0);
  });

  it("al terminar el progreso es uno", () => {
    expect(fraccionProgreso(8, 8)).toBe(1);
  });

  it("a mitad de camino es la mitad", () => {
    expect(fraccionProgreso(4, 8)).toBeCloseTo(0.5);
  });

  it("un ejercicio sin notas no divide por cero", () => {
    expect(fraccionProgreso(0, 0)).toBe(0);
  });

  it("nunca se sale de cero a uno", () => {
    expect(fraccionProgreso(12, 8)).toBe(1);
    expect(fraccionProgreso(-3, 8)).toBe(0);
  });
});

describe("mensajeDeFallo", () => {
  it("dice que esperaba y que sono", () => {
    expect(mensajeDeFallo("E2", "A2")).toContain("E2");
    expect(mensajeDeFallo("E2", "A2")).toContain("A2");
  });

  it("sin fallo no hay mensaje", () => {
    expect(mensajeDeFallo("E2", null)).toBeNull();
  });

  it("sin nota esperada tampoco", () => {
    expect(mensajeDeFallo(null, "A2")).toBeNull();
  });
});

describe("calificacion", () => {
  it("todo a la primera se reconoce", () => {
    expect(calificacion(8, 8).toLowerCase()).toContain("perfecto");
  });

  it("un ejercicio sin notas no divide por cero", () => {
    expect(calificacion(0, 0)).toBeTruthy();
  });

  it("pocos aciertos dan un mensaje distinto que muchos", () => {
    expect(calificacion(2, 10)).not.toBe(calificacion(9, 10));
  });
});

describe("textoDesviacion", () => {
  it("una nota no acertada no se pinta como afinada", () => {
    expect(textoDesviacion(null)).toBe("no acertada");
  });

  it("cero cents es acertada y perfectamente afinada, no ausente", () => {
    expect(textoDesviacion(0)).toBe("0.0 cents");
  });

  it("dice el signo de la desviacion", () => {
    expect(textoDesviacion(8)).toBe("+8.0 cents");
    expect(textoDesviacion(-8)).toBe("-8.0 cents");
  });
});

describe("nombres de nota", () => {
  it("el nombre en notacion cientifica coincide con el del nucleo", () => {
    expect(nombreDeMidi(40)).toBe("E2");
    expect(nombreDeMidi(55)).toBe("G3");
    expect(nombreDeMidi(69)).toBe("A4");
  });

  it("el nombre y el numero MIDI son la misma nota en los dos sentidos", () => {
    for (const midi of [40, 48, 55, 69, 88]) {
      expect(midiDeNombre(nombreDeMidi(midi))).toBe(midi);
    }
  });

  it("un nombre que no es una nota no se inventa un numero", () => {
    expect(midiDeNombre("H2")).toBeNull();
    expect(midiDeNombre("")).toBeNull();
  });
});

describe("raicesElegibles y cuerdasElegibles", () => {
  const GUITARRA = {
    clave: "guitarra_estandar",
    nombre: "Guitarra estandar",
    trastes: 22,
    cuerdas: [
      { numero: 6, nota: "E2" },
      { numero: 1, nota: "E4" },
    ],
  };

  // El bajo de 4 cuerdas: menos cuerdas y otro rango que la guitarra. Ningun
  // otro perfil que el servidor conozca debe filtrarse en estos calculos.
  const BAJO_4 = {
    clave: "bajo_4",
    nombre: "Bajo 4 cuerdas",
    trastes: 24,
    cuerdas: [
      { numero: 4, nota: "E1" },
      { numero: 3, nota: "A1" },
      { numero: 2, nota: "D2" },
      { numero: 1, nota: "G2" },
    ],
  };

  it("el rango de raices sale del instrumento activo, no de una constante", () => {
    const raices = raicesElegibles(GUITARRA);
    // De la cuerda mas grave (E2 = 40) a la mas aguda mas sus trastes (64 + 22).
    expect(raices[0]).toEqual({ midi: 40, nombre: "E2" });
    expect(raices[raices.length - 1].midi).toBe(86);
  });

  it("sin instrumento no se ofrece ninguna raiz inventada", () => {
    expect(raicesElegibles(null)).toEqual([]);
  });

  it("las cuerdas elegibles son las del instrumento activo", () => {
    expect(cuerdasElegibles(GUITARRA)).toEqual([1, 6]);
  });

  it("con el bajo activo no se ofrecen la 5a ni la 6a cuerda de la guitarra", () => {
    // Este es el defecto: antes se derivaba de TODOS los perfiles del
    // servidor, asi que con el bajo puesto la interfaz seguia ofreciendo
    // cuerdas y raices de la guitarra, que el bajo no tiene.
    expect(cuerdasElegibles(BAJO_4)).toEqual([1, 2, 3, 4]);
    const raices = raicesElegibles(BAJO_4);
    // De la cuerda mas grave del bajo (E1 = 28) a la mas aguda mas sus trastes
    // (43 + 24 = 67), nunca hasta E4 (64) de la guitarra.
    expect(raices[0]).toEqual({ midi: 28, nombre: "E1" });
    expect(raices[raices.length - 1].midi).toBe(67);
  });

  it("sin cuerdas en el instrumento no se ofrece ninguna raiz inventada", () => {
    expect(raicesElegibles({ ...GUITARRA, cuerdas: [] })).toEqual([]);
  });
});

describe("posicionesAcertadas", () => {
  const ejercicio = {
    clave: "e",
    nombre: "E",
    descripcion: "",
    tempo: 80,
    perfil: "guitarra_estandar",
    de_oido: false,
    acordes: [],
    notas: [
      { midi: 40, nombre: "E2", posiciones: [{ cuerda: 6, traste: 0 }], pulsos: 1, referencia_midi: null },
      { midi: 45, nombre: "A2", posiciones: [{ cuerda: 5, traste: 0 }], pulsos: 1, referencia_midi: null },
    ],
  };

  function informe(notas: { indice: number; cents: number | null }[]) {
    return {
      ejercicio: "e",
      completado: false,
      notas: notas.map((n) => ({
        indice: n.indice,
        midi: 40,
        nombre: "E2",
        intentos: 1,
        cents: n.cents,
        instante: 0,
        ayuda_mostrada: false,
        fallos: [],
      })),
      aciertos_a_la_primera: 0,
      desviacion_mediana_cents: null,
      regularidad_ms: null,
      notas_dificiles: [],
      resumen_de_fallos: { fallos: 0, por_arriba: 0, por_abajo: 0, de_octava: 0, a_un_semitono: 0, distancia_mediana: null },
    };
  }

  it("una nota acertada aporta sus posiciones", () => {
    expect(posicionesAcertadas(ejercicio, informe([{ indice: 0, cents: 0 }]))).toEqual([
      { cuerda: 6, traste: 0 },
    ]);
  });

  it("una nota no acertada (cents null) no aporta ninguna", () => {
    expect(posicionesAcertadas(ejercicio, informe([{ indice: 1, cents: null }]))).toEqual([]);
  });

  it("sin ejercicio o sin informe no hay capa tenue", () => {
    expect(posicionesAcertadas(null, informe([{ indice: 0, cents: 0 }]))).toEqual([]);
    expect(posicionesAcertadas(ejercicio, null)).toEqual([]);
  });
});

describe("pistaDeOido", () => {
  it("dice lo que sono y hacia donde buscar, sin nombrar la nota pedida", () => {
    expect(pistaDeOido(52, "F3")).toBe("Sonó F3: la que buscas es más grave");
    expect(pistaDeOido(52, "D#3")).toBe("Sonó D#3: la que buscas es más aguda");
    expect(pistaDeOido(52, "F3")).not.toContain("E3");
  });

  it("una octava equivocada tambien tiene sentido", () => {
    expect(pistaDeOido(52, "E2")).toBe("Sonó E2: la que buscas es más aguda");
    expect(pistaDeOido(52, "E4")).toBe("Sonó E4: la que buscas es más grave");
  });

  it("sin fallo o sin nota no hay pista", () => {
    expect(pistaDeOido(52, null)).toBeNull();
    expect(pistaDeOido(null, "F3")).toBeNull();
  });

  it("si no entiende lo que sono no se inventa un sentido", () => {
    expect(pistaDeOido(52, "???")).toBe("Sonó ???: no es esa");
  });
});

describe("instruccionDeOido", () => {
  it("en el eco se toca lo que suena", () => {
    expect(instruccionDeOido(52, 52)).toBe("Toca la nota que suena.");
  });

  it("en un intervalo lo que suena es la nota de partida", () => {
    expect(instruccionDeOido(52, 48)).toMatch(/nota de partida/);
  });
});

describe("nombreDeLaAnterior", () => {
  const informe = {
    ejercicio: "e",
    completado: false,
    notas: [
      { indice: 0, midi: 40, nombre: "E2", intentos: 1, cents: 2, instante: 0, ayuda_mostrada: false, fallos: [] },
    ],
    aciertos_a_la_primera: 1,
    desviacion_mediana_cents: 2,
    regularidad_ms: null,
    notas_dificiles: [],
    resumen_de_fallos: { fallos: 0, por_arriba: 0, por_abajo: 0, de_octava: 0, a_un_semitono: 0, distancia_mediana: null },
  };

  it("nombra la nota que se acaba de acertar", () => {
    expect(nombreDeLaAnterior(informe, 1)).toBe("E2");
  });

  it("en la primera nota no hay anterior", () => {
    expect(nombreDeLaAnterior(informe, 0)).toBeNull();
    expect(nombreDeLaAnterior(null, 1)).toBeNull();
  });
});

describe("textoDeFallos", () => {
  it("sin fallos es a la primera", () => {
    expect(textoDeFallos([])).toBe("a la primera");
  });

  it("un fallo va en singular", () => {
    expect(textoDeFallos(["F3"])).toBe("antes sonó F3");
  });

  it("varios fallos van en plural y en el orden en que sonaron", () => {
    expect(textoDeFallos(["F3", "D3"])).toBe("antes sonaron F3 y D3");
    expect(textoDeFallos(["F3", "D3", "E2"])).toBe("antes sonaron F3, D3 y E2");
  });
});

describe("frasesDeFallos", () => {
  const SIN = { fallos: 0, por_arriba: 0, por_abajo: 0, de_octava: 0, a_un_semitono: 0, distancia_mediana: null };

  it("sin fallos lo dice y no enseña ceros", () => {
    expect(frasesDeFallos(SIN)).toEqual(["Ninguna nota equivocada: todas a la primera."]);
  });

  it("dice cuántos fallos, hacia dónde, cuántos de octava y de semitono, y la distancia", () => {
    expect(
      frasesDeFallos({
        fallos: 5, por_arriba: 3, por_abajo: 2, de_octava: 2, a_un_semitono: 2, distancia_mediana: 2,
      })
    ).toEqual([
      "5 notas equivocadas antes de acertar: 3 por arriba y 2 por abajo.",
      "2 eran la nota pedida, pero en otra octava.",
      "2 se quedaron a un semitono.",
      "Distancia típica del fallo: 2 semitonos.",
    ]);
  });

  it("uno solo va en singular en todas sus frases", () => {
    expect(
      frasesDeFallos({
        fallos: 1, por_arriba: 1, por_abajo: 0, de_octava: 0, a_un_semitono: 1, distancia_mediana: 1,
      })
    ).toEqual([
      "1 nota equivocada antes de acertar: 1 por arriba y 0 por abajo.",
      "1 se quedó a un semitono.",
      "Distancia típica del fallo: 1 semitono.",
    ]);
    expect(
      frasesDeFallos({
        fallos: 1, por_arriba: 0, por_abajo: 1, de_octava: 1, a_un_semitono: 0, distancia_mediana: 12,
      })[1]
    ).toBe("1 era la nota pedida, pero en otra octava.");
  });

  it("no saca conclusiones: no hay ninguna frase de tendencia", () => {
    const frases = frasesDeFallos({
      fallos: 9, por_arriba: 9, por_abajo: 0, de_octava: 0, a_un_semitono: 0, distancia_mediana: 3,
    });
    expect(frases.join(" ")).not.toMatch(/tiendes|sueles|siempre/i);
  });

  it("lo que vale cero no ocupa una frase", () => {
    const frases = frasesDeFallos({
      fallos: 2, por_arriba: 1, por_abajo: 1, de_octava: 0, a_un_semitono: 0, distancia_mediana: 4,
    });
    expect(frases).toHaveLength(2);
  });
});

describe("textoDeIntento", () => {
  const intento = { ejercicio: "e", tempo: 60, notas: 8, aciertos_a_la_primera: 5, fallos: 4, con_ayuda: 0 };

  it("dice los aciertos, el total y el tempo", () => {
    expect(textoDeIntento(intento)).toBe("5 de 8 a la primera, a 60 ppm");
  });

  it("las notas con ayuda se dicen solo si las hubo, con su plural", () => {
    expect(textoDeIntento({ ...intento, con_ayuda: 1 })).toBe(
      "5 de 8 a la primera, a 60 ppm (1 nota con ayuda)"
    );
    expect(textoDeIntento({ ...intento, con_ayuda: 3 })).toBe(
      "5 de 8 a la primera, a 60 ppm (3 notas con ayuda)"
    );
  });
});

describe("diaDeIntento", () => {
  it("dice el día y el mes, sin año ni hora", () => {
    expect(diaDeIntento("2026-12-14T18:30:05")).toBe("14 dic");
    expect(diaDeIntento("2027-01-03T00:00:01")).toBe("3 ene");
  });

  it("no corre el día cerca de medianoche: se lee del texto", () => {
    expect(diaDeIntento("2026-12-14T23:59:59")).toBe("14 dic");
    expect(diaDeIntento("2026-12-14T00:00:00")).toBe("14 dic");
  });

  it("sin fecha, o con una que no se entiende, es null", () => {
    expect(diaDeIntento(null)).toBeNull();
    expect(diaDeIntento(undefined)).toBeNull();
    expect(diaDeIntento("ayer")).toBeNull();
    expect(diaDeIntento("2026-13-01T00:00:00")).toBeNull();
    expect(diaDeIntento("2026-12-00T00:00:00")).toBeNull();
  });
});

describe("textoDeIntento con fecha", () => {
  it("empieza por el día", () => {
    expect(
      textoDeIntento({
        ejercicio: "e", tempo: 60, notas: 8, aciertos_a_la_primera: 5, fallos: 4, con_ayuda: 0,
        cuando: "2026-12-14T18:30:05",
      })
    ).toBe("14 dic — 5 de 8 a la primera, a 60 ppm");
  });
});

describe("intentos de cambios de acorde", () => {
  const cambios = {
    ejercicio: "cambios_do_sol", tempo: 60, acordes: 8, logrados: 7, a_la_primera: 5,
    tiempo_medio_de_cambio_s: 2.345 as number | null,
  };
  const notas = { ejercicio: "e", tempo: 60, notas: 8, aciertos_a_la_primera: 5, fallos: 4, con_ayuda: 0 };

  it("se distinguen de los de notas por traer acordes", () => {
    expect(esIntentoDeCambios(cambios)).toBe(true);
    expect(esIntentoDeCambios(notas)).toBe(false);
  });

  it("la línea empieza por el tiempo de cambio, con dos decimales", () => {
    expect(textoDeIntentoDeCambios(cambios)).toBe("2.35 s por cambio, 7 de 8 acordes, a 60 ppm");
  });

  it("con fecha, empieza por el día", () => {
    expect(textoDeIntentoDeCambios({ ...cambios, cuando: "2026-12-15T09:00:00" })).toBe(
      "15 dic — 2.35 s por cambio, 7 de 8 acordes, a 60 ppm"
    );
  });

  it("sin cambios medidos no se escribe un cero", () => {
    const texto = textoDeIntentoDeCambios({ ...cambios, tiempo_medio_de_cambio_s: null });
    expect(texto).toBe("sin cambios medidos, 7 de 8 acordes, a 60 ppm");
    expect(texto).not.toMatch(/0\.00/);
  });
});
