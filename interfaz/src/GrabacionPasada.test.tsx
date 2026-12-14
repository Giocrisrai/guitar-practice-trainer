import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { GrabacionPasada, textoDeDuracion } from "./GrabacionPasada";

const GRABACION = { disponible: true, duracion_s: 42.3, recortada: false, maximo_s: 300 };

describe("textoDeDuracion", () => {
  it("por debajo del minuto son segundos", () => {
    expect(textoDeDuracion(42.3)).toBe("42 s");
    expect(textoDeDuracion(0)).toBe("0 s");
  });

  it("del minuto en adelante, minutos y segundos con dos cifras", () => {
    expect(textoDeDuracion(65)).toBe("1 min 05 s");
    expect(textoDeDuracion(300)).toBe("5 min 00 s");
  });

  it("59,6 segundos son un minuto, no «60 s»", () => {
    expect(textoDeDuracion(59.6)).toBe("1 min 00 s");
  });
});

describe("GrabacionPasada", () => {
  it("sin grabación no pinta nada", () => {
    const { container } = render(
      <GrabacionPasada grabacion={{ ...GRABACION, disponible: false, duracion_s: 0 }} arranque={3} />,
    );
    expect(container.firstChild).toBeNull();
  });

  it("ofrece el audio de la pasada sin descargarlo hasta que se pulse", () => {
    render(<GrabacionPasada grabacion={GRABACION} arranque={3} />);
    const audio = screen.getByLabelText("Cómo sonó la pasada").querySelector("audio")!;
    expect(audio.getAttribute("src")).toBe("/api/piezas/grabacion?v=3-42.3");
    expect(audio.getAttribute("preload")).toBe("none");
    expect(audio.hasAttribute("controls")).toBe(true);
  });

  it("dice cuánto dura y que no se guarda en disco", () => {
    render(<GrabacionPasada grabacion={GRABACION} arranque={3} />);
    expect(screen.getByText(/42 s de lo que entró/)).toBeTruthy();
    expect(screen.getByText(/solo en memoria/)).toBeTruthy();
  });

  it("la dirección cambia con la pieza y con lo grabado, para no oír la anterior", () => {
    const { rerender } = render(<GrabacionPasada grabacion={GRABACION} arranque={3} />);
    const direccion = () => document.querySelector("audio")!.getAttribute("src");
    const primera = direccion();
    rerender(<GrabacionPasada grabacion={GRABACION} arranque={4} />);
    expect(direccion()).not.toBe(primera);
    rerender(<GrabacionPasada grabacion={{ ...GRABACION, duracion_s: 50 }} arranque={3} />);
    expect(direccion()).not.toBe(primera);
  });

  it("avisa cuando solo queda el final de una sesión larga", () => {
    render(<GrabacionPasada grabacion={{ ...GRABACION, duracion_s: 300, recortada: true }} arranque={3} />);
    expect(screen.getByText(/más de 5 min 00 s: solo se conserva el final/)).toBeTruthy();
  });

  it("sin recorte no hay aviso", () => {
    render(<GrabacionPasada grabacion={GRABACION} arranque={3} />);
    expect(screen.queryByText(/solo se conserva el final/)).toBeNull();
  });
});
