import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { StrictMode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { detenerEjercicioAlSalir } from "./detencionAlSalir";
import { Ejercicios } from "./Ejercicios";
import type { EstadoEjercicioAcordes, EstadoEjercicioNotas } from "./tiposEjercicio";

/**
 * Las cuatro familias con los parametros REALES que publica
 * `/api/ejercicios/familias` (ver servidor/app.py).
 *
 * Omitir `intervalo` de este fixture es lo que dejo pasar el 500 de la familia de
 * intervalos: el Configurador mandaba `tipo` y ese generador solo acepta
 * `intervalo`. Recortar los parametros tampoco es gratis: los controles se
 * derivan de este array.
 */
const DIRECCIONES = [
  { valor: "ascendente", nombre: "Ascendente" },
  { valor: "descendente", nombre: "Descendente" },
  { valor: "ambas", nombre: "Sube y baja" },
];

const FAMILIAS = [
  {
    clave: "escala",
    nombre: "Escalas",
    descripcion: "Una escala en una posicion del mastil",
    tipos: ["mayor", "pentatonica_menor"],
    parametros: ["raiz_midi", "tipo", "traste_minimo", "traste_maximo", "tempo", "direccion"],
    clave_de_tipos: "tipo",
    nombres_de_tipos: { mayor: "Mayor", pentatonica_menor: "Pentatónica menor" },
    opciones: { direccion: DIRECCIONES },
  },
  {
    clave: "arpegio",
    nombre: "Arpegios",
    descripcion: "Las notas de un acorde, una a una",
    tipos: ["mayor", "menor_septima"],
    parametros: ["raiz_midi", "tipo", "traste_minimo", "traste_maximo", "tempo", "direccion"],
    clave_de_tipos: "tipo",
    nombres_de_tipos: { mayor: "Mayor", menor_septima: "Menor séptima" },
    opciones: { direccion: DIRECCIONES },
  },
  {
    clave: "intervalo",
    nombre: "Intervalos",
    descripcion: "Suena una nota y tocas la que esta al intervalo pedido",
    tipos: ["tercera_mayor", "quinta_justa"],
    parametros: ["intervalo", "traste_minimo", "traste_maximo", "tempo", "repeticiones"],
    clave_de_tipos: "intervalo",
    nombres_de_tipos: { tercera_mayor: "Tercera mayor", quinta_justa: "Quinta justa" },
    opciones: {},
  },
  {
    clave: "lectura",
    nombre: "Lectura del mastil",
    descripcion: "Se nombra una nota y tienes que encontrarla",
    tipos: [],
    parametros: ["cuerda", "traste_minimo", "traste_maximo", "tempo", "repeticiones"],
    clave_de_tipos: null,
    nombres_de_tipos: {},
    opciones: {},
  },
];

const PERFILES = [
  {
    clave: "guitarra_estandar",
    nombre: "Guitarra estandar",
    trastes: 22,
    cuerdas: [
      { numero: 6, nota: "E2", frecuencia: 82.41 },
      { numero: 1, nota: "E4", frecuencia: 329.63 },
    ],
  },
];

/** El instrumento ACTIVO que publica /api/ejercicios/instrumento. */
const INSTRUMENTO = {
  clave: "guitarra_estandar",
  nombre: "Guitarra estandar",
  trastes: 22,
  cuerdas: [
    { numero: 6, nota: "E2" },
    { numero: 1, nota: "E4" },
  ],
};

const ESTADO_VACIO = {
  ejercicio: null,
  evaluacion: null,
  informe: null,
  metronomo: false,
  metronomo_pausado: false,
  metronomo_pedido: false,
};

class WebSocketFalso {
  static ultimo: WebSocketFalso | null = null;
  url: string;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((evento: { data: string }) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    WebSocketFalso.ultimo = this;
  }

  close() {}

  enviar(datos: unknown) {
    this.onmessage?.({ data: JSON.stringify(datos) });
  }
}

/**
 * Pulsa "Empezar" y espera a que el POST y sus cambios de estado terminen.
 *
 * Dentro de `act` porque `empezar()` es asincrono: sin esto el `setEnviando(false)`
 * cae fuera de la prueba y React avisa de una actualizacion sin envolver.
 */
async function pulsarEmpezar() {
  await act(async () => {
    screen.getByRole("button", { name: /empezar/i }).click();
  });
}

function responder(cuerpo: unknown, ok = true, estado = 200) {
  return Promise.resolve({
    ok,
    status: estado,
    json: () => Promise.resolve(cuerpo),
  } as Response);
}

/** Estado de un ejercicio en curso, con lo que cada prueba quiera cambiar. */
function estadoEnCurso(
  cambios: Partial<EstadoEjercicioNotas> = {}
): EstadoEjercicioNotas {
  const nota = {
    midi: 48,
    nombre: "C3",
    posiciones: [{ cuerda: 6, traste: 8 }],
    pulsos: 1,
    referencia_midi: null,
  };
  return {
    es_de_acordes: false,
    ejercicio: {
      clave: "e",
      nombre: "Escala de Do mayor",
      descripcion: "",
      tempo: 80,
      perfil: "guitarra_estandar",
      de_oido: false,
      acordes: [],
      notas: [
        { midi: 40, nombre: "E2", posiciones: [{ cuerda: 6, traste: 0 }], pulsos: 1, referencia_midi: null },
        nota,
      ],
    },
    evaluacion: {
      indice: 1,
      total: 2,
      intentos: 0,
      ayuda_visible: false,
      completado: false,
      nota_actual: nota,
      ultimo_fallo: null,
    },
    informe: {
      ejercicio: "e",
      completado: false,
      notas: [
        { indice: 0, midi: 40, nombre: "E2", intentos: 1, cents: 3.0, instante: 0, ayuda_mostrada: false, fallos: [] },
      ],
      aciertos_a_la_primera: 1,
      desviacion_mediana_cents: 3.0,
      regularidad_ms: null,
      notas_dificiles: [],
      resumen_de_fallos: { fallos: 0, por_arriba: 0, por_abajo: 0, de_octava: 0, a_un_semitono: 0, distancia_mediana: null },
    },
    metronomo: true,
    metronomo_pausado: false,
    metronomo_pedido: true,
    referencia_disponible: false,
    intentos_anteriores: [],
    ...cambios,
  };
}

describe("Ejercicios", () => {
  let fetchFalso: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.stubGlobal("WebSocket", WebSocketFalso);
    fetchFalso = vi.fn((url: string) => {
      if (url.includes("/api/ejercicios/familias")) return responder(FAMILIAS);
      if (url.includes("/api/ejercicios/instrumento")) return responder(INSTRUMENTO);
      if (url.includes("/api/perfiles")) return responder(PERFILES);
      if (url.includes("/api/ejercicios/estado")) return responder(ESTADO_VACIO);
      return responder(ESTADO_VACIO);
    });
    vi.stubGlobal("fetch", fetchFalso);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    // Sin esto el espía de `programar` sobrevive a su prueba y deja la detención
    // como un no-op para las siguientes.
    vi.restoreAllMocks();
  });

  /** El cuerpo del ultimo POST a /api/ejercicios/iniciar, ya parseado. */
  function ultimoCuerpoEnviado(): Record<string, unknown> {
    const llamadas = fetchFalso.mock.calls.filter(
      ([url, opciones]) =>
        String(url).includes("/api/ejercicios/iniciar") &&
        (opciones as RequestInit | undefined)?.method === "POST"
    );
    expect(llamadas.length).toBeGreaterThan(0);
    const ultima = llamadas[llamadas.length - 1];
    return JSON.parse(String((ultima[1] as RequestInit).body));
  }

  it("el configurador se construye con las familias del servidor", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    expect(screen.getByText("Lectura del mastil")).toBeTruthy();
    expect(screen.getByText("Intervalos")).toBeTruthy();
  });

  it("con el bajo activo no ofrece cuerdas ni raices que solo tiene la guitarra", async () => {
    // El defecto: el Configurador derivaba las opciones de TODOS los perfiles
    // que el servidor conoce (/api/perfiles), no del que el usuario tiene
    // activo. Aqui /api/perfiles sigue publicando la guitarra (la necesita el
    // mastil), pero el instrumento ACTIVO es un bajo de 4 cuerdas: las opciones
    // deben salir de ese, o "Empezar" termina en un 400 al pedir la 5a/6a
    // cuerda o una raiz que el bajo no alcanza.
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
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/api/ejercicios/familias")) return responder(FAMILIAS);
        if (url.includes("/api/ejercicios/instrumento")) return responder(BAJO_4);
        if (url.includes("/api/perfiles")) return responder(PERFILES);
        return responder(ESTADO_VACIO);
      })
    );

    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    await waitFor(() => {
      const opciones = [...screen.getByLabelText("Raíz").querySelectorAll("option")];
      expect(opciones.length).toBeGreaterThan(1);
    });

    const opcionesRaiz = [...screen.getByLabelText("Raíz").querySelectorAll("option")]
      .map((o) => o.textContent)
      .filter((texto) => texto !== "Por defecto");
    // Del E1 del bajo al G2 (su cuerda mas aguda) mas sus 24 trastes: G4. La
    // guitarra sube hasta D6, que aqui no debe aparecer.
    expect(opcionesRaiz[opcionesRaiz.length - 1]).toBe("G4");
    expect(opcionesRaiz).not.toContain("D6");

    fireEvent.change(screen.getByLabelText("Ejercicio"), { target: { value: "lectura" } });
    await waitFor(() => expect(screen.getByLabelText("Cuerda")).toBeTruthy());
    const opcionesCuerda = [...screen.getByLabelText("Cuerda").querySelectorAll("option")]
      .map((o) => o.textContent)
      .filter((texto) => texto !== "Por defecto");
    expect(opcionesCuerda).toEqual(["1ª", "2ª", "3ª", "4ª"]);
  });

  it("muestra los tipos de la familia elegida, no una lista escrita a mano", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    // Con el nombre que publica el servidor, no con la clave.
    expect(screen.getByText("Pentatónica menor")).toBeTruthy();
  });

  it("los controles salen de los parametros que declara la familia", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    // Escala declara raiz_midi y direccion, y no declara repeticiones.
    expect(screen.getByLabelText("Raíz")).toBeTruthy();
    expect(screen.getByLabelText("Dirección")).toBeTruthy();
    expect(screen.queryByLabelText("Repeticiones")).toBeNull();

    fireEvent.change(screen.getByLabelText("Ejercicio"), { target: { value: "lectura" } });

    // Lectura declara cuerda y repeticiones, y no declara raiz_midi ni direccion.
    expect(screen.getByLabelText("Cuerda")).toBeTruthy();
    expect(screen.getByLabelText("Repeticiones")).toBeTruthy();
    expect(screen.queryByLabelText("Raíz")).toBeNull();
    expect(screen.queryByLabelText("Dirección")).toBeNull();
    // Sin tipos publicados no hay desplegable de tipos.
    expect(screen.queryByLabelText("Tipo")).toBeNull();
  });

  it("sin tocar nada no se manda ningun parametro, para que el nucleo aplique sus defectos", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    await pulsarEmpezar();

    await waitFor(() => expect(ultimoCuerpoEnviado()).toBeTruthy());
    expect(ultimoCuerpoEnviado()).toEqual({
      familia: "escala",
      parametros: {},
      con_metronomo: true,
    });
  });

  it("escala manda el tipo bajo la clave 'tipo' y la raiz por nombre de nota", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    // "Sol mayor en la quinta posicion" (spec §4.2): G3 es el MIDI 55.
    fireEvent.change(screen.getByLabelText("Raíz"), { target: { value: "55" } });
    fireEvent.change(screen.getByLabelText("Tipo"), { target: { value: "mayor" } });
    fireEvent.change(screen.getByLabelText("Traste mínimo"), { target: { value: "5" } });
    await pulsarEmpezar();

    await waitFor(() =>
      expect(ultimoCuerpoEnviado().parametros).toEqual({
        raiz_midi: 55,
        tipo: "mayor",
        traste_minimo: 5,
      })
    );
    // Se elige G3 por su nombre; el numero MIDI no se escribe a mano.
    expect(screen.getByRole("option", { name: "G3" })).toBeTruthy();
  });

  it("intervalo manda 'intervalo' y nunca 'tipo': es la clave que esa familia declara", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    fireEvent.change(screen.getByLabelText("Ejercicio"), { target: { value: "intervalo" } });
    fireEvent.change(screen.getByLabelText("Tipo"), { target: { value: "quinta_justa" } });
    await pulsarEmpezar();

    await waitFor(() =>
      expect(ultimoCuerpoEnviado().parametros).toEqual({ intervalo: "quinta_justa" })
    );
    expect(ultimoCuerpoEnviado().parametros).not.toHaveProperty("tipo");
  });

  it("la clave del tipo no se adivina: no se confunde con otro parametro sin control propio", async () => {
    // La clave la publica el servidor en `clave_de_tipos` (etapa 4e). Si la
    // pantalla la "adivinara" tomando el primer parametro sin control, esta
    // familia (con un parametro extra, sin control, declarado ANTES de 'tipo')
    // elegiria el equivocado en silencio: pintaria "Tipo" sobre
    // 'extra_sin_control' y el verdadero 'tipo' -que tampoco tiene control
    // propio- desaparecia sin mandarse nunca.
    const escalaConParametroExtra = {
      ...FAMILIAS[0],
      parametros: ["raiz_midi", "extra_sin_control", "tipo", "traste_minimo"],
    };
    const fetchDeEstaPrueba = vi.fn((url: string, _opciones?: RequestInit) => {
      if (url.includes("/api/ejercicios/familias")) return responder([escalaConParametroExtra]);
      if (url.includes("/api/ejercicios/instrumento")) return responder(INSTRUMENTO);
      if (url.includes("/api/perfiles")) return responder(PERFILES);
      return responder(ESTADO_VACIO);
    });
    vi.stubGlobal("fetch", fetchDeEstaPrueba);

    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    // Solo debe existir un desplegable "Tipo", y debe ser el del parametro 'tipo'.
    fireEvent.change(screen.getByLabelText("Tipo"), { target: { value: "mayor" } });
    await pulsarEmpezar();

    await waitFor(() => {
      const llamadas = fetchDeEstaPrueba.mock.calls.filter(
        ([url, opciones]) =>
          String(url).includes("/api/ejercicios/iniciar") &&
          (opciones as RequestInit | undefined)?.method === "POST"
      );
      expect(llamadas.length).toBeGreaterThan(0);
      const cuerpo = JSON.parse(String((llamadas[llamadas.length - 1][1] as RequestInit).body));
      expect(cuerpo.parametros).toEqual({ tipo: "mayor" });
    });
  });

  it("los tipos se enseñan con su nombre y se mandan con su clave", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    const tipo = screen.getByLabelText("Tipo") as HTMLSelectElement;
    const textos = Array.from(tipo.options).map((o) => o.textContent);
    expect(textos).toEqual(["Por defecto", "Mayor", "Pentatónica menor"]);
    expect(textos).not.toContain("pentatonica_menor");

    fireEvent.change(tipo, { target: { value: "pentatonica_menor" } });
    await pulsarEmpezar();
    await waitFor(() =>
      expect(ultimoCuerpoEnviado().parametros).toEqual({ tipo: "pentatonica_menor" })
    );
  });

  it("un tipo sin nombre publicado se enseña con su clave, no desaparece", async () => {
    const sinNombres = { ...FAMILIAS[0], nombres_de_tipos: {} };
    fetchFalso.mockImplementation((url: string) => {
      if (url.includes("/api/ejercicios/familias")) return responder([sinNombres]);
      if (url.includes("/api/ejercicios/instrumento")) return responder(INSTRUMENTO);
      if (url.includes("/api/perfiles")) return responder(PERFILES);
      return responder(ESTADO_VACIO);
    });
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    const tipo = screen.getByLabelText("Tipo") as HTMLSelectElement;
    expect(Array.from(tipo.options).map((o) => o.textContent)).toContain("pentatonica_menor");
  });

  it("las direcciones son las que publica la familia, con su nombre", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    const direccion = screen.getByLabelText("Dirección") as HTMLSelectElement;
    expect(Array.from(direccion.options).map((o) => [o.value, o.textContent])).toEqual([
      ["", "Por defecto"],
      ["ascendente", "Ascendente"],
      ["descendente", "Descendente"],
      ["ambas", "Sube y baja"],
    ]);
    fireEvent.change(direccion, { target: { value: "ambas" } });
    await pulsarEmpezar();
    await waitFor(() => expect(ultimoCuerpoEnviado().parametros).toEqual({ direccion: "ambas" }));
  });

  it("si la familia no publica las direcciones no se inventa ninguna", async () => {
    const sinOpciones = { ...FAMILIAS[0], opciones: {} };
    fetchFalso.mockImplementation((url: string) => {
      if (url.includes("/api/ejercicios/familias")) return responder([sinOpciones]);
      if (url.includes("/api/ejercicios/instrumento")) return responder(INSTRUMENTO);
      if (url.includes("/api/perfiles")) return responder(PERFILES);
      return responder(ESTADO_VACIO);
    });
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    const direccion = screen.getByLabelText("Dirección") as HTMLSelectElement;
    expect(Array.from(direccion.options).map((o) => o.value)).toEqual([""]);
  });

  it("una familia sin clave de tipos no pinta el desplegable de tipo", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Ejercicio"), { target: { value: "lectura" } });
    expect(screen.queryByLabelText("Tipo")).toBeNull();
  });

  it("cada familia manda solo claves que ella declara", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    for (const familia of FAMILIAS) {
      fireEvent.change(screen.getByLabelText("Ejercicio"), { target: { value: familia.clave } });
      // Se toca todo lo que la familia ofrezca, para que el cuerpo lleve el maximo
      // de claves posible y cualquier clave ajena salte aqui.
      if (familia.tipos.length > 0) {
        fireEvent.change(screen.getByLabelText("Tipo"), { target: { value: familia.tipos[0] } });
      }
      for (const [etiqueta, valor] of [
        ["Raíz", "55"],
        ["Cuerda", "6"],
        ["Dirección", "ascendente"],
        ["Tempo (ppm)", "70"],
        ["Traste mínimo", "2"],
        ["Traste máximo", "9"],
        ["Repeticiones", "4"],
      ] as const) {
        const control = screen.queryByLabelText(etiqueta);
        if (control !== null) fireEvent.change(control, { target: { value: valor } });
      }
      await pulsarEmpezar();

      await waitFor(() => expect(ultimoCuerpoEnviado().familia).toBe(familia.clave));
      const parametros = ultimoCuerpoEnviado().parametros as Record<string, unknown>;
      expect(Object.keys(parametros).length).toBeGreaterThan(0);
      for (const clave of Object.keys(parametros)) {
        expect(familia.parametros).toContain(clave);
      }
    }
  });

  it("cambiar de familia no arrastra los parametros de la anterior", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());

    fireEvent.change(screen.getByLabelText("Raíz"), { target: { value: "55" } });
    fireEvent.change(screen.getByLabelText("Ejercicio"), { target: { value: "lectura" } });
    await pulsarEmpezar();

    await waitFor(() => expect(ultimoCuerpoEnviado().familia).toBe("lectura"));
    expect(ultimoCuerpoEnviado().parametros).toEqual({});
  });

  it("muestra la nota que toca ahora cuando hay ejercicio en curso", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoEnCurso());
    await waitFor(() => expect(screen.getByText("C3")).toBeTruthy());
  });

  it("avisa de que nota sono cuando fallas", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoEnCurso();
    estado.evaluacion!.ultimo_fallo = "A2";
    WebSocketFalso.ultimo!.enviar(estado);
    await waitFor(() => expect(screen.getByText(/A2/)).toBeTruthy());
  });

  it("avisa de que el ejercicio va sin metronomo cuando se pidio y no sono", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoEnCurso({ metronomo: false, metronomo_pedido: true }));
    await waitFor(() => expect(screen.getByText(/Sin metrónomo/)).toBeTruthy());
    expect(screen.queryByText(/en pausa/)).toBeNull();
  });

  it("no avisa de falta de metronomo cuando el usuario lo desmarco", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    // metronomo_pedido: false es "el usuario lo desmarco": no hubo salida de
    // audio que faltara, asi que no hay nada que avisar (a diferencia del caso
    // de arriba, donde se pidio y no sono).
    WebSocketFalso.ultimo!.enviar(estadoEnCurso({ metronomo: false, metronomo_pedido: false }));
    await waitFor(() => expect(screen.getByText("C3")).toBeTruthy());
    expect(screen.queryByText(/Sin metrónomo/)).toBeNull();
  });

  it("la pausa del metronomo se distingue de no tenerlo", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    // metronomo sigue siendo true mientras esta pausado: la pausa se lee en
    // metronomo_pausado, y son avisos distintos.
    WebSocketFalso.ultimo!.enviar(estadoEnCurso({ metronomo_pausado: true }));
    await waitFor(() => expect(screen.getByText(/en pausa/)).toBeTruthy());
    expect(screen.queryByText(/Sin metrónomo/)).toBeNull();
  });

  it("el mastil rotula la nota actual siempre y solo revela su posicion con la ayuda", async () => {
    const { container } = render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());

    WebSocketFalso.ultimo!.enviar(estadoEnCurso());
    await waitFor(() => expect(screen.getByText("Ahora: C3")).toBeTruthy());
    expect(container.querySelectorAll(".traste.activo").length).toBe(0);
    // Las ya acertadas se quedan en tenue: E2 al aire en la sexta.
    expect(container.querySelectorAll(".traste.tenue").length).toBe(1);

    const conAyuda = estadoEnCurso();
    conAyuda.evaluacion!.ayuda_visible = true;
    WebSocketFalso.ultimo!.enviar(conAyuda);
    await waitFor(() => expect(container.querySelectorAll(".traste.activo").length).toBe(1));
    expect(container.querySelectorAll(".traste.tenue").length).toBe(1);
  });

  /** Un ejercicio de oido en curso: suena G2 y se pide C3 (una cuarta). */
  function estadoDeOido(cambios: Partial<EstadoEjercicioNotas> = {}): EstadoEjercicioNotas {
    const estado = estadoEnCurso({ referencia_disponible: true, ...cambios });
    estado.ejercicio = { ...estado.ejercicio!, nombre: "Intervalo: cuarta justa", de_oido: true };
    estado.evaluacion!.nota_actual = { ...estado.evaluacion!.nota_actual!, referencia_midi: 43 };
    return estado;
  }

  it("un ejercicio de oido no escribe la nota ni la rotula en el mastil", async () => {
    const { container } = render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoDeOido());

    await waitFor(() => expect(screen.getByLabelText("Nota oculta")).toBeTruthy());
    expect(screen.queryByText("C3")).toBeNull();
    expect(screen.queryByText(/Ahora:/)).toBeNull();
    expect(container.querySelectorAll(".traste.activo").length).toBe(0);
    expect(screen.getByText(/nota de partida/)).toBeTruthy();
    // La que ya se acerto si se dice: une el sonido con el nombre.
    expect(screen.getByText("La anterior era E2")).toBeTruthy();
  });

  it("en el eco la instruccion es tocar lo que suena", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoDeOido();
    estado.evaluacion!.nota_actual!.referencia_midi = 48;
    WebSocketFalso.ultimo!.enviar(estado);
    await waitFor(() => expect(screen.getByText("Toca la nota que suena.")).toBeTruthy());
  });

  it("de oido el fallo da una pista y no nombra la nota pedida", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoDeOido();
    estado.evaluacion!.ultimo_fallo = "A2";
    WebSocketFalso.ultimo!.enviar(estado);

    await waitFor(() =>
      expect(screen.getByText("Sonó A2: la que buscas es más aguda")).toBeTruthy()
    );
    expect(screen.queryByText(/Esperaba/)).toBeNull();
    expect(screen.queryByText(/C3/)).toBeNull();
  });

  it("volver a oir pide la referencia al servidor", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoDeOido());

    fireEvent.click(await screen.findByRole("button", { name: "Volver a oír" }));
    expect(
      fetchFalso.mock.calls.some(
        ([url, opciones]) =>
          url === "/api/ejercicios/referencia" &&
          (opciones as RequestInit | undefined)?.method === "POST"
      )
    ).toBe(true);
  });

  it("de oido la ayuda si escribe la nota y su sitio, y se puede seguir oyendo", async () => {
    const { container } = render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoDeOido();
    estado.evaluacion!.ayuda_visible = true;
    WebSocketFalso.ultimo!.enviar(estado);

    await waitFor(() => expect(screen.getByText("C3")).toBeTruthy());
    expect(screen.queryByLabelText("Nota oculta")).toBeNull();
    expect(container.querySelectorAll(".traste.activo").length).toBe(1);
    expect(screen.getByRole("button", { name: "Volver a oír" })).toBeTruthy();
  });

  it("de oido sin salida de audio la nota va escrita y se avisa", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoDeOido({ referencia_disponible: false }));

    await waitFor(() => expect(screen.getByText(/Sin sonido/)).toBeTruthy());
    expect(screen.getByText("C3")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Volver a oír" })).toBeNull();
  });

  it("un ejercicio que no es de oido no ofrece volver a oir ni calla nada", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoEnCurso({ referencia_disponible: true }));

    await waitFor(() => expect(screen.getByText("C3")).toBeTruthy());
    expect(screen.queryByRole("button", { name: "Volver a oír" })).toBeNull();
    expect(screen.queryByText(/La anterior era/)).toBeNull();
  });

  /** Un ejercicio completado, con una nota a la primera y otra tras dos fallos. */
  function estadoCompletado(deOido: boolean): EstadoEjercicioNotas {
    const estado = estadoEnCurso();
    estado.ejercicio = { ...estado.ejercicio!, de_oido: deOido };
    estado.evaluacion = { ...estado.evaluacion!, indice: 2, completado: true, nota_actual: null };
    estado.informe = {
      ...estado.informe!,
      completado: true,
      notas: [
        { indice: 0, midi: 40, nombre: "E2", intentos: 1, cents: 3, instante: 0, ayuda_mostrada: false, fallos: [] },
        { indice: 1, midi: 48, nombre: "C3", intentos: 3, cents: -2, instante: 1, ayuda_mostrada: false, fallos: ["C#3", "C2"] },
      ],
      resumen_de_fallos: {
        fallos: 2, por_arriba: 1, por_abajo: 1, de_octava: 1, a_un_semitono: 1, distancia_mediana: 6.5,
      },
    };
    return estado;
  }

  it("el informe de un ejercicio de oido dice con que se confundio cada nota", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoCompletado(true));

    await waitFor(() => expect(screen.getByText("Con qué las confundiste")).toBeTruthy());
    expect(screen.getByText("C3 — antes sonaron C#3 y C2")).toBeTruthy();
    expect(screen.getByText("E2 — a la primera")).toBeTruthy();
    expect(
      screen.getByText("2 notas equivocadas antes de acertar: 1 por arriba y 1 por abajo.")
    ).toBeTruthy();
    expect(screen.getByText("1 era la nota pedida, pero en otra octava.")).toBeTruthy();
    expect(screen.getByText("Distancia típica del fallo: 6.5 semitonos.")).toBeTruthy();
  });

  it("acertar con la nota enseñada se dice en el informe de oido", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoCompletado(true);
    estado.informe!.notas[1].ayuda_mostrada = true;
    WebSocketFalso.ultimo!.enviar(estado);
    await waitFor(() =>
      expect(
        screen.getByText("C3 — antes sonaron C#3 y C2 (con la nota enseñada)")
      ).toBeTruthy()
    );
  });

  it("el informe enseña las veces anteriores, con su dia y su tempo", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoCompletado(false);
    estado.intentos_anteriores = [
      { ejercicio: "e", tempo: 60, notas: 8, aciertos_a_la_primera: 5, fallos: 4, con_ayuda: 0 },
      {
        ejercicio: "e", tempo: 90, notas: 8, aciertos_a_la_primera: 6, fallos: 2, con_ayuda: 1,
        cuando: "2026-12-14T18:30:05",
      },
    ];
    WebSocketFalso.ultimo!.enviar(estado);

    await waitFor(() =>
      expect(screen.getByText("Las veces anteriores")).toBeTruthy()
    );
    expect(screen.getByText("5 de 8 a la primera, a 60 ppm")).toBeTruthy();
    expect(screen.getByText("14 dic — 6 de 8 a la primera, a 90 ppm (1 nota con ayuda)")).toBeTruthy();
  });

  it("el informe de notas no pinta un intento de cambios colado", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoCompletado(false);
    estado.intentos_anteriores = [
      {
        ejercicio: "c", tempo: 60, acordes: 8, logrados: 7, a_la_primera: 5,
        tiempo_medio_de_cambio_s: 2,
      },
    ];
    WebSocketFalso.ultimo!.enviar(estado);
    await waitFor(() => expect(screen.getByText("Afinación nota a nota")).toBeTruthy());
    expect(screen.queryByText("Las veces anteriores")).toBeNull();
  });

  it("la primera vez el informe no habla de veces anteriores", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoCompletado(false));
    await waitFor(() => expect(screen.getByText("Afinación nota a nota")).toBeTruthy());
    expect(screen.queryByText("Las veces anteriores")).toBeNull();
  });

  it("el informe de un ejercicio que no es de oido no habla de confusiones", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoCompletado(false));

    await waitFor(() => expect(screen.getByText("Afinación nota a nota")).toBeTruthy());
    expect(screen.queryByText("Con qué las confundiste")).toBeNull();
  });

  it("muestra el informe al completar el ejercicio, con la desviacion de cada nota", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar({
      ejercicio: null,
      evaluacion: {
        indice: 3,
        total: 3,
        intentos: 0,
        ayuda_visible: false,
        completado: true,
        nota_actual: null,
        ultimo_fallo: null,
      },
      informe: {
        ejercicio: "e",
        completado: true,
        notas: [
          { indice: 0, midi: 40, nombre: "E2", intentos: 1, cents: 0.0, instante: 0, ayuda_mostrada: false, fallos: [] },
          { indice: 1, midi: 42, nombre: "F#2", intentos: 4, cents: -8.0, instante: 1, ayuda_mostrada: false, fallos: [] },
          { indice: 2, midi: 43, nombre: "G2", intentos: 6, cents: null, instante: null, ayuda_mostrada: true },
        ],
        aciertos_a_la_primera: 1,
        desviacion_mediana_cents: -3.0,
        regularidad_ms: null,
        notas_dificiles: [
          { indice: 1, midi: 42, nombre: "F#2", intentos: 4, cents: -8.0, instante: 1, ayuda_mostrada: false, fallos: [] },
        ],
      },
      metronomo: false,
      metronomo_pausado: false,
      metronomo_pedido: false,
    });

    await waitFor(() => expect(screen.getByText(/-8.0 cents/)).toBeTruthy());
    // cents 0.0 es acertada y afinada; cents null es no acertada. No se confunden.
    expect(screen.getByText(/E2 — 0.0 cents/)).toBeTruthy();
    expect(screen.getByText(/G2 — no acertada/)).toBeTruthy();
  });

  it("un error del servidor al generar se muestra al usuario", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, opciones?: RequestInit) => {
        if (url.includes("/api/ejercicios/familias")) return responder(FAMILIAS);
        if (url.includes("/api/ejercicios/instrumento")) return responder(INSTRUMENTO);
        if (url.includes("/api/perfiles")) return responder(PERFILES);
        if (opciones?.method === "POST") {
          return responder({ detail: "No cae ninguna nota de la escala" }, false, 400);
        }
        return responder(ESTADO_VACIO);
      })
    );
    render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    await pulsarEmpezar();
    await waitFor(() => expect(screen.getByText(/No cae ninguna nota/)).toBeTruthy());
  });

  const rutasLlamadas = () => fetchFalso.mock.calls.map(([url]) => String(url));

  it("detiene el ejercicio al desmontar, o su metronomo se queda sonando", async () => {
    const { unmount } = render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    expect(rutasLlamadas()).not.toContain("/api/ejercicios/detener");
    unmount();
    await waitFor(() => expect(rutasLlamadas()).toContain("/api/ejercicios/detener"));
    const llamada = fetchFalso.mock.calls.find(([url]) => url === "/api/ejercicios/detener")!;
    expect((llamada[1] as RequestInit).method).toBe("POST");
  });

  it("cierra el WebSocket ANTES de programar el detener", async () => {
    const orden: string[] = [];
    class SocketQueApunta extends WebSocketFalso {
      close() {
        orden.push("cerrar");
      }
    }
    vi.stubGlobal("WebSocket", SocketQueApunta);
    vi.spyOn(detenerEjercicioAlSalir, "programar").mockImplementation(() => {
      orden.push("programar");
    });
    const { unmount } = render(<Ejercicios />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    unmount();
    expect(orden).toEqual(["cerrar", "programar"]);
  });

  it("remontar por key nueva no detiene el ejercicio del montaje nuevo", async () => {
    const { rerender } = render(<Ejercicios key="uno" />);
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    rerender(<Ejercicios key="dos" />);
    await act(async () => {});
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    expect(rutasLlamadas()).not.toContain("/api/ejercicios/detener");
  });

  it("montar en StrictMode no detiene el ejercicio", async () => {
    render(
      <StrictMode>
        <Ejercicios />
      </StrictMode>
    );
    await waitFor(() => expect(screen.getByText("Escalas")).toBeTruthy());
    await act(async () => {});
    expect(rutasLlamadas()).not.toContain("/api/ejercicios/detener");
  });
  // --- Ejercicios de acordes (etapa 2b) ---

  /** Estado de un ejercicio de cambios en curso. */
  function estadoDeAcordes(
    cambios: Partial<EstadoEjercicioAcordes> = {}
  ): EstadoEjercicioAcordes {
    const acorde = {
      nombre: "Do mayor",
      posiciones: [
        { cuerda: 5, traste: 3 },
        { cuerda: 4, traste: 2 },
        { cuerda: 3, traste: 0 },
        { cuerda: 2, traste: 1 },
        { cuerda: 1, traste: 0 },
      ],
      midis: [48, 52, 55, 60, 64],
      nombres: ["C3", "E3", "G3", "C4", "E4"],
      pulsos: 4,
    };
    return {
      es_de_acordes: true,
      ejercicio: {
        clave: "cambios_do_sol",
        nombre: "Cambios: Do mayor, Sol mayor",
        descripcion: "",
        tempo: 60,
        perfil: "guitarra_estandar",
        de_oido: false,
        notas: [],
        acordes: [acorde, acorde],
      },
      evaluacion: {
        indice: 0,
        total: 2,
        intentos: 0,
        ayuda_visible: false,
        completado: false,
        acorde_actual: acorde,
        faltan: [],
        ultimo_cambio_s: null,
      },
      informe: null,
      metronomo: true,
      metronomo_pausado: false,
      metronomo_pedido: true,
      referencia_disponible: false,
      intentos_anteriores: [],
      ...cambios,
    };
  }

  it("un ejercicio de acordes muestra el diagrama del acorde que toca", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoDeAcordes());
    await waitFor(() => expect(screen.getByText("Do mayor")).toBeTruthy());
    expect(document.querySelectorAll(".cuerda-acorde").length).toBeGreaterThan(0);
  });

  it("senala la cuerda que no suena mientras tocas", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoDeAcordes();
    estado.evaluacion!.faltan = [64];
    WebSocketFalso.ultimo!.enviar(estado);
    await waitFor(() => expect(screen.getByText("no suena")).toBeTruthy());
  });

  it("no revela los trastes del acorde hasta que toca ayudar", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(estadoDeAcordes());
    await waitFor(() => expect(screen.getByText("Do mayor")).toBeTruthy());
    expect(screen.getByText(/aparecen si te atascas/)).toBeTruthy();
  });

  it("muestra el tiempo del ultimo cambio cuando lo hay", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    const estado = estadoDeAcordes();
    estado.evaluacion!.ultimo_cambio_s = 1.37;
    WebSocketFalso.ultimo!.enviar(estado);
    await waitFor(() => expect(screen.getByText(/1.37 s/)).toBeTruthy());
  });

  it("al completarse muestra el informe de cambios y no el de notas", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(
      estadoDeAcordes({
        evaluacion: {
          indice: 2,
          total: 2,
          intentos: 0,
          ayuda_visible: false,
          completado: true,
          acorde_actual: null,
          faltan: [],
          ultimo_cambio_s: 1.2,
        },
        informe: {
          ejercicio: "cambios_do_sol",
          completado: true,
          acordes: [],
          logrados: 2,
          a_la_primera: 2,
          tiempo_medio_de_cambio_s: 1.2,
          cambio_mas_lento_s: 1.2,
          cuerdas_problematicas: [],
        },
      })
    );
    await waitFor(() => expect(screen.getByText(/1.20 s por cambio/)).toBeTruthy());
    // El informe monofonico habla de notas a la primera; este, de acordes.
    expect(screen.queryByText(/notas a la primera/)).toBeNull();
  });

  it("el informe de cambios lista las veces anteriores, y solo las de cambios", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(
      estadoDeAcordes({
        evaluacion: {
          indice: 2,
          total: 2,
          intentos: 0,
          ayuda_visible: false,
          completado: true,
          acorde_actual: null,
          faltan: [],
          ultimo_cambio_s: 1.2,
        },
        informe: {
          ejercicio: "cambios_do_sol",
          completado: true,
          acordes: [],
          logrados: 2,
          a_la_primera: 2,
          tiempo_medio_de_cambio_s: 1.2,
          cambio_mas_lento_s: 1.2,
          cuerdas_problematicas: [],
        },
        intentos_anteriores: [
          {
            ejercicio: "cambios_do_sol", tempo: 60, acordes: 8, logrados: 7, a_la_primera: 5,
            tiempo_medio_de_cambio_s: 2.345, cuando: "2026-12-14T18:30:05",
          },
          {
            ejercicio: "cambios_do_sol", tempo: 60, acordes: 8, logrados: 0, a_la_primera: 0,
            tiempo_medio_de_cambio_s: null,
          },
          // Uno de notas colado no debe pintarse aqui con campos que no tiene.
          { ejercicio: "x", tempo: 60, notas: 8, aciertos_a_la_primera: 5, fallos: 1, con_ayuda: 0 },
        ],
      })
    );
    await waitFor(() => expect(screen.getByText("Las veces anteriores")).toBeTruthy());
    expect(
      screen.getByText("14 dic — 2.35 s por cambio, 7 de 8 acordes, a 60 ppm")
    ).toBeTruthy();
    expect(screen.getByText("sin cambios medidos, 0 de 8 acordes, a 60 ppm")).toBeTruthy();
    expect(screen.queryByText(/a la primera, a 60 ppm/)).toBeNull();
  });

  it("el aviso del metronomo tambien sale en los ejercicios de acordes", async () => {
    render(<Ejercicios />);
    await waitFor(() => expect(WebSocketFalso.ultimo).not.toBeNull());
    WebSocketFalso.ultimo!.enviar(
      estadoDeAcordes({ metronomo: false, metronomo_pedido: true })
    );
    await waitFor(() => expect(screen.getByText(/Sin metrónomo/)).toBeTruthy());
  });
});
