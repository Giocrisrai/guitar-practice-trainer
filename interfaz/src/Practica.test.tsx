import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Practica } from "./Practica";
import type { CompasDelMapa, RespuestaPractica, TempoDePractica } from "./tiposPractica";

const compas = (numero: number, buenas: number, extra: Partial<CompasDelMapa> = {}): CompasDelMapa => ({
  numero,
  medida: "a tiempo",
  buenas,
  total: 16,
  pasadas: 2,
  desfase_ms: 42,
  ...extra,
});

const TEMPO: TempoDePractica = {
  factor_tempo: 0.7,
  pasadas: 2,
  ultima: "2026-11-30T18:00:00",
  tramo: [18, 19],
  mapa: [compas(17, 16), compas(18, 15), compas(19, 3), compas(21, 16)],
  peores: [19],
  series: [
    {
      tramo: [17, 21],
      puntos: [
        { instante: "2026-11-30T17:50:00", a_tiempo: 0.5, suenan: 1 },
        { instante: "2026-11-30T18:00:00", a_tiempo: 0.75, suenan: 1 },
      ],
      pasadas: 2,
      cambios: [],
    },
  ],
};

const respuesta = (tempos: TempoDePractica[], extra: Partial<RespuestaPractica> = {}): RespuestaPractica => ({
  guardado: false,
  dias: 90,
  umbral: 0.9,
  pasadas_necesarias: 16,
  piezas: [{ nombre: "Estudio", huella: "a3f9c1d2", se_puede_abrir: true, tempos }],
  ...extra,
});

async function pintar(datos: RespuestaPractica) {
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => datos })));
  const irA = vi.fn();
  const tocar = vi.fn();
  render(<Practica irA={irA} tocar={tocar} />);
  await screen.findByRole("heading", { name: "Qué practicar" });
  return { irA, tocar };
}

afterEach(() => vi.unstubAllGlobals());

describe("la pantalla de qué practicar", () => {
  it("propone el tramo con su motivo y lo lleva al carril en bucle y a su tempo", async () => {
    const { tocar } = await pintar(respuesta([TEMPO]));
    expect(screen.getByText("Compases 18 a 19, al 70 %")).toBeTruthy();
    expect(
      screen.getByText(
        "El 19 es el que peor va: 3 de 16 notas limpias, 42 ms tarde en las últimas 2 pasadas."
      )
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Repetir este tramo en bucle" }));
    expect(tocar).toHaveBeenCalledWith({
      huella: "a3f9c1d2",
      plan: { primer_compas: 18, ultimo_compas: 19, factor_tempo: 0.7, en_bucle: true },
    });
  });

  it("señala el tramo en el mapa y deja el hueco de lo que no se midió", async () => {
    await pintar(respuesta([TEMPO]));
    const celdas = [...document.querySelectorAll(".compas-del-mapa")];
    expect(celdas).toHaveLength(5);
    expect(celdas.map((c) => c.classList.contains("propuesto"))).toEqual([
      false, true, true, false, false,
    ]);
    expect(celdas.map((c) => c.classList.contains("flojo"))).toEqual([
      false, false, true, false, false,
    ]);
    expect(celdas[3].getAttribute("aria-label")).toBe("Compás 20: nada que medir");
    expect(celdas[3].querySelector(".barra-del-mapa")).toBeNull();
  });

  it("pone el mapa delante de la tendencia", async () => {
    await pintar(respuesta([TEMPO]));
    const titulos = screen.getAllByRole("heading", { level: 4 }).map((t) => t.textContent);
    expect(titulos).toEqual(["Compás a compás", "Con el tiempo"]);
  });

  it("no insinúa progreso con pocas pasadas: puntos sueltos y lo que falta", async () => {
    await pintar(respuesta([TEMPO]));
    expect(document.querySelectorAll(".puntos-practica path, .puntos-practica polyline")).toHaveLength(0);
    expect(document.querySelectorAll(".puntos-practica circle")).toHaveLength(4);
    expect(screen.getByText(/hay 2 de 16 pasadas/)).toBeTruthy();
  });

  it("nombra los cambios que el servidor da por buenos", async () => {
    const serie = {
      ...TEMPO.series[0],
      pasadas: 16,
      cambios: [
        { numero: 19, medida: "desfase" as const, veredicto: "mejor" as const, antes: 90, ahora: 40 },
        { numero: 18, medida: "a tiempo" as const, veredicto: "peor" as const, antes: 0.9, ahora: 0.4 },
      ],
    };
    await pintar(respuesta([{ ...TEMPO, series: [serie] }]));
    expect(screen.getByText("Compás 19: mejor, de 90 ms tarde a 40 ms tarde")).toBeTruthy();
    expect(screen.getByText("Compás 18: peor, de 90 % a 40 % a tiempo")).toBeTruthy();
  });

  it("dice que nada supera el ruido cuando ya hay pasadas de sobra", async () => {
    await pintar(respuesta([{ ...TEMPO, series: [{ ...TEMPO.series[0], pasadas: 16 }] }]));
    expect(screen.getByText(/Ningún cambio por encima/)).toBeTruthy();
  });

  it("en acordes habla de lo que suena y avisa de que el ritmo no cuenta", async () => {
    const acorde = compas(1, 11, { medida: "suenan", desfase_ms: null, pasadas: 1 });
    await pintar(respuesta([{ ...TEMPO, tramo: [1, 1], mapa: [acorde], peores: [1] }]));
    expect(screen.getByText(/11 de 16 notas suenan en la única pasada que hay/)).toBeTruthy();
    expect(screen.getByText(/se cuentan las notas que suenan y no el ritmo/)).toBeTruthy();
  });

  it("sin compases flojos no propone nada, y por debajo del tempo escrito dice que suba", async () => {
    await pintar(respuesta([{ ...TEMPO, tramo: null, peores: [] }]));
    expect(screen.getByText(/ningún compás por debajo del 90 %. Puedes subir el tempo/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Repetir/ })).toBeNull();
  });

  it("cada tempo tiene su mapa", async () => {
    const lento = { ...TEMPO, factor_tempo: 0.5, tramo: null, peores: [] };
    await pintar(respuesta([TEMPO, lento]));
    fireEvent.click(screen.getByRole("button", { name: "50 %" }));
    expect(screen.getByText(/Al 50 % no hay ningún compás/)).toBeTruthy();
  });

  it("una pieza que el servidor ya no tiene no ofrece un botón que fallaría", async () => {
    const datos = respuesta([TEMPO]);
    datos.piezas[0].se_puede_abrir = false;
    const { irA } = await pintar(datos);
    expect(screen.queryByRole("button", { name: /Repetir/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Ir a canciones" }));
    expect(irA).toHaveBeenCalledWith("canciones");
  });

  it("sin pasadas dice cómo conseguir la primera y de qué habla", async () => {
    const { irA } = await pintar(respuesta([], { piezas: [] }));
    expect(screen.getByText(/Todavía no hay ninguna pasada/)).toBeTruthy();
    expect(screen.getByText(/no se guarda nada en disco/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Ir al carril" }));
    expect(irA).toHaveBeenCalledWith("carril");
  });

  it("un fallo del servidor se dice", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: false, status: 500, json: async () => null })));
    render(<Practica irA={vi.fn()} tocar={vi.fn()} />);
    expect(await screen.findByText("El servidor respondio 500")).toBeTruthy();
  });
});
