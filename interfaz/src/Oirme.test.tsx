import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Oirme, REFRESCO_MS, type EstadoMonitor } from "./Oirme";

const ESTADO: EstadoMonitor = {
  encendido: false,
  permitido: true,
  callado_por_la_entrada: false,
  sonido: "limpio",
  sonidos: [
    { clave: "limpio", nombre: "Limpio" },
    { clave: "crunch", nombre: "Crunch" },
    { clave: "distorsion", nombre: "Distorsión" },
  ],
  volumen: 0.5,
  colchon_ms: 10.7,
  latencia_salida_ms: null,
  subcargas: 0,
  saltos: 0,
  error: null,
};

/** Un servidor con un monitor de verdad en miniatura: aplica lo que le mandan. */
function servidor(inicial: Partial<EstadoMonitor> = {}, fallo?: { status: number; detail: string }) {
  let estado = { ...ESTADO, ...inicial };
  const fetchFalso = vi.fn(async (_url: string, opciones?: RequestInit) => {
    if (opciones?.method === "POST") {
      if (fallo) return { ok: false, status: fallo.status, json: async () => ({ detail: fallo.detail }) };
      estado = { ...estado, ...JSON.parse(String(opciones.body)) };
    }
    return { ok: true, status: 200, json: async () => estado };
  });
  vi.stubGlobal("fetch", fetchFalso);
  return fetchFalso;
}

const posts = (fetchFalso: ReturnType<typeof servidor>) =>
  fetchFalso.mock.calls
    .filter(([, opciones]) => opciones?.method === "POST")
    .map(([, opciones]) => JSON.parse(String(opciones!.body)));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("Oírme", () => {
  it("empieza apagado y sin controles de sonido", async () => {
    servidor();
    render(<Oirme />);
    const boton = await screen.findByRole("button", { name: /Oírme/ });
    expect(boton.getAttribute("aria-pressed")).toBe("false");
    expect(screen.queryByLabelText("Sonido")).toBeNull();
  });

  it("al encender aparecen el sonido y el volumen, y se mandan", async () => {
    const fetchFalso = servidor();
    render(<Oirme />);
    fireEvent.click(await screen.findByRole("button", { name: /Oírme/ }));
    const sonido = (await screen.findByLabelText("Sonido")) as HTMLSelectElement;
    expect(screen.getByRole("button", { name: /Oírme/ }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.change(sonido, { target: { value: "distorsion" } });
    await screen.findByDisplayValue("Distorsión");
    const volumen = screen.getByLabelText("Volumen de la guitarra");
    fireEvent.change(volumen, { target: { value: "80" } });
    fireEvent.pointerUp(volumen);
    await vi.waitFor(() =>
      expect(posts(fetchFalso)).toEqual([{ encendido: true }, { sonido: "distorsion" }, { volumen: 0.8 }]),
    );
  });

  it("arrastrar el volumen no manda nada hasta soltarlo", async () => {
    const fetchFalso = servidor({ encendido: true });
    render(<Oirme />);
    const volumen = await screen.findByLabelText("Volumen de la guitarra");
    fireEvent.change(volumen, { target: { value: "20" } });
    fireEvent.change(volumen, { target: { value: "30" } });
    expect(posts(fetchFalso)).toEqual([]);
    fireEvent.keyUp(volumen, { key: "ArrowRight" });
    await vi.waitFor(() => expect(posts(fetchFalso)).toEqual([{ volumen: 0.3 }]));
  });

  it("sin el cable enseña el motivo que da el servidor", async () => {
    servidor({}, { status: 409, detail: "Solo se puede oírte con el cable Rocksmith" });
    render(<Oirme />);
    fireEvent.click(await screen.findByRole("button", { name: /Oírme/ }));
    expect((await screen.findByRole("alert")).textContent).toContain("cable Rocksmith");
  });

  it("dice cuándo se ha callado porque la entrada dejó de ser el cable", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const fetchFalso = servidor({ encendido: true });
    render(<Oirme />);
    await screen.findByLabelText("Sonido");
    fetchFalso.mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ...ESTADO, encendido: true, callado_por_la_entrada: true }),
    }));
    await act(async () => {
      vi.advanceTimersByTime(REFRESCO_MS);
    });
    expect((await screen.findByRole("status")).textContent).toContain("ya no es el cable");
  });

  it("con un servidor sin monitor no aparece", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ estado: "x" }) })));
    const { container } = render(<Oirme />);
    await act(async () => {});
    expect(container.innerHTML).toBe("");
  });
});
