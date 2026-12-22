import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Mastil } from "./Mastil";
import type { PerfilAfinacion } from "./tipos";

const PERFIL: PerfilAfinacion = {
  clave: "guitarra_estandar",
  nombre: "Guitarra estandar",
  trastes: 22,
  cuerdas: [{ numero: 1, nota: "E4", frecuencia: 329.63 }],
};

describe("Mastil", () => {
  it("numera cada traste en la misma columna que su celda", () => {
    const { container } = render(<Mastil perfil={PERFIL} posiciones={[]} />);
    const celdas = [...container.querySelectorAll(".traste")];
    const numeros = [...container.querySelectorAll(".numero")];

    // Mismo número de columnas y la misma columna estrecha (cuerda al aire): es
    // lo que mantiene alineadas las dos filas, que reparten el ancho por separado.
    expect(numeros).toHaveLength(celdas.length);
    expect(numeros.map((n) => n.classList.contains("al-aire"))).toEqual(
      celdas.map((c) => c.classList.contains("al-aire"))
    );
    expect(numeros[12].textContent).toBe("12");
  });
});
