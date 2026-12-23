/**
 * Paso 2 del video: dibuja cada cuadro con el MISMO escenario de la aplicación.
 *
 * El tiempo lo pone el número de cuadro y no el reloj, así que el video sale a 60
 * cuadros por segundo exactos aunque dibujar uno tarde más. Los estados son los que
 * publicó la aplicación en `herramientas/video/grabar.py`.
 *
 * `?tramo=N` renderiza un tramo y lo manda a `herramientas/video/montar.py`;
 * `?tramo=N&ver=S` dibuja solo el segundo S, para revisarlo.
 */
import { colorDeCuerda, colorDeDesviacion } from "../src/geometriaCarril";
import { impactosNuevos, impactosVivos, type Impacto } from "../src/efectosCarril";
import { crearEscenario } from "../src/escenario3d";
import type { EstadoEstudio } from "../src/tiposEstudio";
import type { NotaDePieza, Pieza } from "../src/tiposPieza";

interface Pasada {
  pieza: Pieza;
  resumen: { notas: number; acertadas: number };
  estados: { t: number; estado: EstadoEstudio }[];
}
interface Tramo {
  pasada: "acordes" | "melodia";
  /** Dónde empieza el cabezal de la pasada, en segundos. */
  desdeS: number;
  duraS: number;
}

const FPS = 60;
const SERVIDOR = "http://127.0.0.1:8431";
const TRAMOS: Tramo[] = [
  { pasada: "acordes", desdeS: -1, duraS: 17 },
  { pasada: "melodia", desdeS: -1, duraS: 33 },
  { pasada: "acordes", desdeS: 16, duraS: 14 },
];

// Dos píxeles por punto: 1280x720 puntos son 2560x1440 píxeles.
Object.defineProperty(window, "devicePixelRatio", { value: 2 });

const escena = document.querySelector<HTMLCanvasElement>("#escena")!;
const salida = document.querySelector<HTMLCanvasElement>("#salida")!;
const aviso = document.querySelector("#estado")!;
const g = salida.getContext("2d")!;
g.scale(2, 2);

const LETRA = '-apple-system, "SF Pro Display", Inter, system-ui, sans-serif';
const MONO = 'ui-monospace, "SF Mono", Menlo, monospace';
const TURQUESA = "#5fe0c4";

const suave = (x: number) => {
  const t = Math.min(1, Math.max(0, x));
  return t * t * (3 - 2 * t);
};
/** Opacidad de algo que se ve de `a` a `b`, con entrada y salida de medio segundo. */
const visible = (s: number, a: number, b: number) => suave((s - a) / 0.5) * suave((b - s) / 0.5);

function texto(
  cadena: string, x: number, y: number, tamano: number,
  { peso = 500, color = "#f2f5fa", alinear = "left" as CanvasTextAlign, letra = LETRA } = {}
) {
  g.font = `${peso} ${tamano}px ${letra}`;
  g.fillStyle = color;
  g.textAlign = alinear;
  g.fillText(cadena, x, y);
}
function ficha(x: number, y: number, ancho: number, alto: number, fondo = "rgba(10,16,26,0.82)") {
  g.beginPath();
  g.roundRect(x, y, ancho, alto, 14);
  g.fillStyle = fondo;
  g.fill();
  g.strokeStyle = "rgba(160,190,220,0.22)";
  g.lineWidth = 1;
  g.stroke();
}
function velo(alfa: number) {
  g.fillStyle = `rgba(7,11,18,${alfa})`;
  g.fillRect(0, 0, 1280, 720);
}
function con(alfa: number, dibujar: () => void) {
  if (alfa <= 0) return;
  g.save();
  g.globalAlpha = alfa;
  dibujar();
  g.restore();
}
function subtitulo(cadena: string) {
  g.font = `500 25px ${LETRA}`;
  const ancho = g.measureText(cadena).width + 56;
  ficha(640 - ancho / 2, 122, ancho, 52);
  texto(cadena, 640, 156, 25, { alinear: "center" });
}

const PASOS = [
  ["1", "Listen", "Reads the guitar through", "a USB cable at 48 kHz"],
  ["2", "Detect", "Finds the pitch of each note", "and the strings of a chord"],
  ["3", "Judge", "Compares pitch and timing", "with the written music"],
  ["4", "Show", "Draws the result on a stage", "generated entirely in code"],
];
const SONIDOS = ["Clean amp", "Crunch amp", "Lead with delay", "Ambient"];
const FRASES = [
  "Play each note when its block reaches the line. The number is the fret.",
  "The app checks the pitch and the timing of every note.",
  "Hits throw sparks. Missed notes go dark.",
  "The sky brightens as your streak grows.",
];
const ORDENES = [
  "git clone https://github.com/Giocrisrai/guitar-practice-trainer",
  "cd guitar-practice-trainer && uv sync",
  "(cd interfaz && pnpm install && pnpm build)",
  "uv run python -m herramientas.gemelo",
];

const capas: ((s: number, estado: EstadoEstudio | null, p: Pasada) => void)[] = [
  (s) => {
    con(visible(s, 0.3, 5.6), () => {
      velo(0.52);
      texto("Guitar Practice Trainer", 640, 318, 74, { peso: 700, alinear: "center" });
      texto("Plug in, play, and see every note judged in real time", 640, 372, 29, {
        alinear: "center", color: "#cfd9e6",
      });
    });
    con(visible(s, 5.6, 17.4), () => {
      velo(0.62);
      texto("How it works", 640, 170, 50, { peso: 700, alinear: "center" });
      PASOS.forEach(([numero, titulo, uno, dos], i) => {
        con(suave((s - 6.2 - i * 1.5) / 0.6), () => {
          const x = 52 + i * 298;
          ficha(x, 236, 282, 226, "rgba(14,22,35,0.92)");
          texto(numero, x + 24, 290, 34, { peso: 700, color: TURQUESA });
          texto(titulo, x + 24, 344, 32, { peso: 650 });
          texto(uno, x + 24, 390, 18.5, { color: "#cfd9e6" });
          texto(dos, x + 24, 418, 18.5, { color: "#cfd9e6" });
        });
      });
      con(suave((s - 12.6) / 0.6), () =>
        texto("Python for the analysis · Rust for the amp · three.js for the stage", 640, 536, 24, {
          alinear: "center", color: "#cfd9e6",
        })
      );
    });
  },
  (s, estado, p) => {
    con(visible(s, 0.4, 32.8), () => {
      const cabezal = s - 1;
      const seccion = Math.min(3, Math.max(0, Math.floor(cabezal / 7.826)));
      ficha(32, 30, 270, 76);
      texto("AMP SOUND (RUST ENGINE)", 52, 56, 13, { peso: 650, color: TURQUESA });
      texto(SONIDOS[seccion], 52, 89, 26, { peso: 650 });
      const aciertos = (estado?.tocadas ?? []).filter((t) => t.acertada).length;
      ficha(1048, 30, 200, 76);
      texto("NOTES ON TARGET", 1068, 56, 13, { peso: 650, color: TURQUESA });
      texto(`${aciertos} / ${p.resumen.notas}`, 1068, 89, 26, { peso: 650 });
      ficha(464, 686, 352, 28);
      texto("Synthetic guitarist, judged live by the real app", 640, 705, 14, {
        alinear: "center", color: "#e1eaf5",
      });
    });
    FRASES.forEach((frase, i) =>
      con(visible(s, 1 + i * 7.826, 1 + (i + 1) * 7.826), () => subtitulo(frase))
    );
  },
  (s) => {
    con(visible(s, 0.1, 9.8), () => {
      velo(0.62);
      texto("Try it without a guitar", 640, 156, 50, { peso: 700, alinear: "center" });
      ficha(150, 204, 980, 252, "rgba(8,12,20,0.95)");
      ORDENES.forEach((orden, i) =>
        con(suave((s - 0.7 - i * 0.7) / 0.4), () => {
          texto("$", 186, 262 + i * 52, 22, { letra: MONO, color: TURQUESA });
          texto(orden, 212, 262 + i * 52, 22, { letra: MONO });
        })
      );
      con(suave((s - 3.9) / 0.5), () => {
        texto("Then open http://127.0.0.1:8420 and choose Carril (the lane)", 640, 520, 25, { alinear: "center" });
        texto("With a Rocksmith USB cable plugged in: uv run guitarra", 640, 562, 22, {
          alinear: "center", color: "#cfd9e6",
        });
      });
    });
    con(suave((s - 9.8) / 0.6), () => {
      velo(0.5);
      texto("Guitar Practice Trainer", 640, 322, 62, { peso: 700, alinear: "center" });
      texto("github.com/Giocrisrai/guitar-practice-trainer", 640, 374, 27, { alinear: "center", color: TURQUESA });
      texto("MIT license · giocrisrai.com", 640, 414, 21, { alinear: "center", color: "#cfd9e6" });
    });
    con(suave((s - 13.4) / 0.55), () => velo(1));
  },
];

async function renderizar(numero: number, soloS: number | null) {
  const tramo = TRAMOS[numero];
  const pasada: Pasada = await (await fetch(`${SERVIDOR}/${tramo.pasada}.json`)).json();
  const { pieza, estados } = pasada;
  const indices = new Map<NotaDePieza, number>(pieza.notas.map((n, i) => [n, i]));
  const escenario = crearEscenario(escena);
  const acusadas = new Set<number>();
  let impactos: Impacto[] = [];
  let leidos = 0;
  let sembrado = false;
  const total = Math.round(tramo.duraS * FPS);
  let enviados = 0;
  const envios: Promise<void>[] = [];
  let fallo: unknown = null;
  // Codifica el chip de vídeo, sin sacar cada cuadro de la gráfica: leerlos de vuelta
  // para mandarlos como JPEG iba a 2 cuadros por segundo. El caudal es alto porque
  // `montar.py` lo vuelve a comprimir.
  const codificador = new VideoEncoder({
    output: (trozo) => {
      const datos = new Uint8Array(trozo.byteLength);
      trozo.copyTo(datos);
      envios.push(fetch(`${SERVIDOR}/trozo/${numero}/${enviados++}/${total}`, { method: "POST", body: datos })
        .then((r) => {
          if (!r.ok) throw new Error(`el servidor dijo ${r.status}`);
        })
        .catch((error) => { fallo = error; }));
    },
    error: (error) => (fallo = error),
  });
  codificador.configure({
    codec: "avc1.640034", width: 2560, height: 1440, framerate: FPS, bitrate: 80_000_000,
    avc: { format: "annexb" }, hardwareAcceleration: "prefer-hardware",
  });
  const empezo = performance.now();

  const hasta = soloS === null ? total : Math.min(total, Math.round(soloS * FPS) + 1);
  for (let n = 0; n < hasta; n++) {
    const s = n / FPS;
    const instanteS = tramo.desdeS + s;
    while (leidos < estados.length && estados[leidos].t <= instanteS) leidos++;
    const estado = leidos > 0 ? estados[leidos - 1].estado : null;
    const tocadas = estado?.tocadas ?? [];
    if (!sembrado && estado !== null) {
      sembrado = true;
      tocadas.forEach((t) => acusadas.add(t.indice));
    }
    const nuevos = impactosNuevos(
      tocadas.map((t) => ({ indice: t.indice, cuerda: pieza.notas[t.indice].cuerda, acertada: t.acertada })),
      acusadas, s,
      (indice) => {
        const t = tocadas.find((x) => x.indice === indice)!;
        if (!t.acertada) return "#9aa3af";
        return t.cents === null ? colorDeCuerda(pieza.notas[indice].cuerda) : colorDeDesviacion(t);
      }
    );
    nuevos.forEach((i) => acusadas.add(i.indice));
    impactos = impactosVivos([...impactos, ...nuevos], s);
    escenario.pintar({
      pieza, estado, tempo: pieza.tempo, cuerdas: 6, instanteS, indices, impactos,
      movimientoReducido: false, relojPantallaS: s, enMarcha: instanteS >= 0,
    });
    if (soloS !== null && n < hasta - 1) continue;
    // En la misma tarea que `pintar`: después el navegador vacía el lienzo 3D.
    g.drawImage(escena, 0, 0, 1280, 720);
    capas[numero](s, estado, pasada);
    if (numero === 0) con(1 - suave(s / 0.6), () => velo(1));
    if (soloS !== null) break;
    const foto = new VideoFrame(salida, { timestamp: Math.round((n * 1e6) / FPS) });
    codificador.encode(foto, { keyFrame: n % 120 === 0 });
    foto.close();
    // Sin freno, la cola de cuadros llenaría la memoria. Se espera por eventos y no con
    // `setTimeout`: en una pestaña tapada, el navegador deja los temporizadores en uno
    // por segundo.
    while (codificador.encodeQueueSize > 4)
      await new Promise((r) => codificador.addEventListener("dequeue", r, { once: true }));
    if (envios.length > 30) await envios.shift();
    if (fallo !== null) throw fallo;
    if (n % 60 === 0) aviso.textContent = `tramo ${numero}: ${n}/${total}`;
  }
  if (soloS === null) {
    await codificador.flush();
    await Promise.all(envios);
    if (fallo !== null) throw fallo;
  }
  codificador.close();
  escenario.destruir();
  aviso.textContent = `hecho tramo ${numero} en ${((performance.now() - empezo) / 1000).toFixed(0)} s`;
}

const opciones = new URLSearchParams(location.search);
(async () => {
  for (const numero of (opciones.get("tramo") ?? "0").split(",").map(Number)) {
    await renderizar(numero, opciones.has("ver") ? Number(opciones.get("ver")) : null);
  }
})().catch((error) => (aviso.textContent = `ERROR ${error}`));
