/**
 * El escenario 3D del carril. Todo lo que se ve está hecho con código: no hay
 * modelos, texturas ni fuentes que descargar.
 *
 * Como `pintarCuadro` en el carril plano, no decide nada: recibe el instante, el
 * estado y los impactos, y pinta. La posición de cada nota la da `escena3d`.
 *
 * Se carga aparte (`import()`), así que quien use el carril plano no paga three.js.
 */

import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";

import {
  ANCHO_CUERDA,
  LARGO_CABEZA,
  VELOCIDAD,
  colorDeNota,
  energiaDeRacha,
  pulsosVisibles,
  rachaDeAciertos,
  tramoDeNota,
  xDeCuerda,
} from "./escena3d";
import {
  anticipacion,
  apagadoDeLaPerdida,
  faseDelImpacto,
  latido,
  salidaExponencial,
  type Impacto,
} from "./efectosCarril";
import {
  ESTELA_S,
  VENTANA_VISIBLE_S,
  acordesVisibles,
  colorDeCuerda,
  notasVisibles,
} from "./geometriaCarril";
import type { EstadoEstudio } from "./tiposEstudio";
import type { NotaDePieza, NotaTocada, Pieza } from "./tiposPieza";

export interface CuadroDelCarril {
  pieza: Pieza;
  estado: EstadoEstudio | null;
  tempo: number;
  cuerdas: number;
  instanteS: number;
  indices: Map<NotaDePieza, number>;
  impactos: readonly Impacto[];
  movimientoReducido: boolean;
  relojPantallaS: number;
  enMarcha: boolean;
}

export interface Escenario {
  pintar(cuadro: CuadroDelCarril): void;
  destruir(): void;
}

const COLOR_NOCHE = 0x070b14;
const LARGO_CARRIL = VENTANA_VISIBLE_S * VELOCIDAD;
const LARGO_ESTELA = ESTELA_S * VELOCIDAD;
const ALTO_NOTA = 0.3;
const CHISPAS = 480;
const CHISPAS_POR_ACIERTO = 26;
const VIDA_CHISPA_S = 0.75;

const RUIDO = /* glsl */ `
  float azar(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float ruido(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(azar(i), azar(i + vec2(1, 0)), f.x), mix(azar(i + vec2(0, 1)), azar(i + vec2(1, 1)), f.x), f.y);
  }
  float montes(vec2 p) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) { s += a * ruido(p); p = p * 2.03 + 17.1; a *= 0.5; }
    return s;
  }`;

/** El cielo: estrellas quietas y una aurora que crece con la racha. */
function crearCielo() {
  const material = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: { tiempo: { value: 0 }, energia: { value: 0 } },
    vertexShader: /* glsl */ `
      varying vec3 dir;
      void main() { dir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: /* glsl */ `
      varying vec3 dir; uniform float tiempo, energia; ${RUIDO}
      void main() {
        vec3 d = normalize(dir); float h = max(d.y, 0.0);
        vec3 color = mix(vec3(0.030, 0.060, 0.095), vec3(0.006, 0.010, 0.026), smoothstep(0.0, 0.45, h));
        vec2 u = vec2(d.x / (h + 0.28), h);
        float cortina = montes(vec2(u.x * 1.6 + tiempo * 0.035, u.y * 2.2 - tiempo * 0.02));
        float banda = smoothstep(0.46, 0.80, cortina) * smoothstep(0.03, 0.12, h) * smoothstep(0.60, 0.18, h);
        float rayos = 0.6 + 0.4 * ruido(vec2(u.x * 14.0 + tiempo * 0.12, 1.0));
        vec3 aurora = mix(vec3(0.04, 0.55, 0.46), vec3(0.95, 0.46, 0.14), smoothstep(0.12, 0.5, h) * (0.35 + 0.65 * energia));
        color += aurora * banda * rayos * (0.45 + 1.0 * energia);
        color += vec3(0.34, 0.15, 0.05) * exp(-h * 11.0) * (0.16 + 0.45 * energia);
        vec2 celda = d.xy / (abs(d.z) + 0.15) * 70.0;
        float estrella = step(0.985, azar(floor(celda))) * smoothstep(0.32, 0.0, length(fract(celda) - 0.5));
        gl_FragColor = vec4(color + estrella * smoothstep(0.05, 0.3, h) * 0.7, 1.0);
      }`,
  });
  return { malla: new THREE.Mesh(new THREE.SphereGeometry(90, 32, 20), material), material };
}

/** El valle: montes a los lados con curvas de nivel que laten con el pulso. */
function crearValle() {
  const geometria = new THREE.PlaneGeometry(90, 96, 150, 150);
  geometria.rotateX(-Math.PI / 2);
  geometria.translate(0, -0.9, -36);
  const material = new THREE.ShaderMaterial({
    uniforms: {
      avance: { value: 0 }, energia: { value: 0 }, pulso: { value: 0 }, claro: { value: 4 },
      noche: { value: new THREE.Color(COLOR_NOCHE) },
    },
    vertexShader: /* glsl */ `
      uniform float avance, energia, claro; varying float alto, lejos, lado; ${RUIDO}
      void main() {
        vec3 p = position;
        lado = max(abs(p.x) - claro, 0.0);
        float sierra = montes(vec2(p.x * 0.13, (p.z - avance) * 0.13));
        alto = pow(sierra, 2.0) * smoothstep(0.0, 24.0, lado) * (15.0 + 3.0 * energia);
        p.y += alto;
        vec4 v = modelViewMatrix * vec4(p, 1.0); lejos = -v.z;
        gl_Position = projectionMatrix * v;
      }`,
    fragmentShader: /* glsl */ `
      uniform float energia, pulso; uniform vec3 noche; varying float alto, lejos, lado;
      void main() {
        float n = alto * 2.2, ancho = fwidth(n);
        float curva = 1.0 - smoothstep(0.0, 1.6, abs(fract(n - 0.5) - 0.5) / max(ancho, 1e-4));
        curva *= 1.0 - smoothstep(0.35, 0.9, ancho);
        vec3 tono = mix(vec3(0.05, 0.42, 0.40), vec3(1.0, 0.50, 0.16), smoothstep(0.4, 5.5, alto));
        vec3 color = mix(vec3(0.010, 0.020, 0.032), vec3(0.030, 0.045, 0.060), smoothstep(0.0, 5.0, alto));
        color += tono * curva * (0.22 + 0.65 * energia + 0.22 * pulso) * smoothstep(0.0, 3.0, lado);
        gl_FragColor = vec4(mix(color, noche, smoothstep(18.0, 74.0, lejos)), 1.0);
      }`,
  });
  return { malla: new THREE.Mesh(geometria, material), material };
}

/** El suelo del carril: cada cuerda con su tinte y su brillo al acertar. */
function crearSuelo(cuerdas: number) {
  const ancho = cuerdas * ANCHO_CUERDA;
  const largo = LARGO_CARRIL + LARGO_ESTELA;
  const geometria = new THREE.PlaneGeometry(ancho, largo);
  geometria.rotateX(-Math.PI / 2);
  geometria.translate(0, 0, (LARGO_ESTELA - LARGO_CARRIL) / 2);
  const colores = Array.from({ length: 8 }, (_, i) => new THREE.Color(colorDeCuerda(i + 1)));
  const material = new THREE.ShaderMaterial({
    transparent: true,
    uniforms: {
      cuerdas: { value: cuerdas }, ancho: { value: ancho }, colores: { value: colores },
      luces: { value: new Float32Array(8) }, largo: { value: LARGO_CARRIL },
    },
    vertexShader: /* glsl */ `
      varying vec3 p; void main() { p = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0); }`,
    fragmentShader: /* glsl */ `
      uniform float cuerdas, ancho, largo; uniform vec3 colores[8]; uniform float luces[8]; varying vec3 p;
      void main() {
        float c = clamp((p.x / ancho + 0.5) * cuerdas, 0.0, cuerdas - 0.001); int i = int(c); float f = fract(c);
        vec3 tono = colores[i];
        vec3 color = vec3(0.013, 0.018, 0.029) + tono * 0.035;
        float borde = smoothstep(0.035, 0.0, min(f, 1.0 - f));
        color = mix(color, vec3(0.055, 0.070, 0.095), borde);
        float subida = exp(p.z * 0.22) * step(p.z, 0.0);
        color += tono * luces[i] * (subida * 0.9 + step(0.0, p.z) * 0.15) * (1.0 - borde);
        color *= p.z > 0.0 ? 0.55 : 1.0;
        gl_FragColor = vec4(color, 0.94 * smoothstep(-largo, -largo * 0.7, p.z));
      }`,
  });
  return { malla: new THREE.Mesh(geometria, material), material, ancho };
}

/** Un número de traste pintado una vez y reutilizado. */
function crearRotulos() {
  const hechos = new Map<string, THREE.CanvasTexture>();
  return {
    // Blanco con borde oscuro: se lee sobre cualquier cuerda y también fuera de la ficha.
    de(texto: string): THREE.CanvasTexture {
      const hecho = hechos.get(texto);
      if (hecho !== undefined) return hecho;
      const lienzo = document.createElement("canvas");
      lienzo.width = lienzo.height = 128;
      const contexto = lienzo.getContext("2d")!;
      contexto.font = "800 88px system-ui, sans-serif";
      contexto.textAlign = "center";
      contexto.textBaseline = "middle";
      contexto.lineJoin = "round";
      contexto.lineWidth = 18;
      contexto.strokeStyle = "#0a0e16";
      contexto.strokeText(texto, 64, 70);
      contexto.fillStyle = "#ffffff";
      contexto.fillText(texto, 64, 70);
      const textura = new THREE.CanvasTexture(lienzo);
      textura.colorSpace = THREE.SRGBColorSpace;
      textura.anisotropy = 4;
      hechos.set(texto, textura);
      return textura;
    },
    destruir: () => hechos.forEach((textura) => textura.dispose()),
  };
}

interface FichaDeNota {
  grupo: THREE.Group;
  cabeza: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  cola: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
  rotulo: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
}

/** Las chispas de un acierto, en un solo dibujo y con la física en el sombreador. */
function crearChispas() {
  const geometria = new THREE.BufferGeometry();
  const origen = new THREE.BufferAttribute(new Float32Array(CHISPAS * 3), 3);
  const impulso = new THREE.BufferAttribute(new Float32Array(CHISPAS * 3), 3);
  const color = new THREE.BufferAttribute(new Float32Array(CHISPAS * 3), 3);
  const nace = new THREE.BufferAttribute(new Float32Array(CHISPAS).fill(-1e6), 1);
  geometria.setAttribute("position", origen);
  geometria.setAttribute("impulso", impulso);
  geometria.setAttribute("tinte", color);
  geometria.setAttribute("nace", nace);
  const material = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { ahora: { value: 0 }, escala: { value: 1 } },
    vertexShader: /* glsl */ `
      attribute vec3 impulso, tinte; attribute float nace; uniform float ahora, escala; varying vec4 color;
      void main() {
        float t = ahora - nace, vida = 1.0 - t / ${VIDA_CHISPA_S.toFixed(2)};
        bool viva = t >= 0.0 && vida > 0.0;
        vec4 v = modelViewMatrix * vec4(position + impulso * t + vec3(0.0, -4.5 * t * t, 0.0), 1.0);
        color = vec4(tinte * 2.6, viva ? vida * vida : 0.0);
        gl_PointSize = viva ? escala * (0.6 + vida) / -v.z : 0.0;
        gl_Position = projectionMatrix * v;
      }`,
    fragmentShader: /* glsl */ `
      varying vec4 color;
      void main() { float r = length(gl_PointCoord - 0.5); gl_FragColor = vec4(color.rgb, color.a * smoothstep(0.5, 0.05, r)); }`,
  });
  const malla = new THREE.Points(geometria, material);
  malla.frustumCulled = false;
  let siguiente = 0;
  const tinte = new THREE.Color();
  return {
    malla,
    material,
    soltar(x: number, colorCss: string, desdeS: number) {
      tinte.set(colorCss);
      for (let i = 0; i < CHISPAS_POR_ACIERTO; i += 1) {
        const n = siguiente;
        siguiente = (siguiente + 1) % CHISPAS;
        const angulo = Math.random() * Math.PI * 2;
        const fuerza = 0.6 + Math.random() * 1.8;
        origen.setXYZ(n, x, 0.25, 0);
        impulso.setXYZ(n, Math.cos(angulo) * fuerza, 1.6 + Math.random() * 3, Math.sin(angulo) * fuerza);
        color.setXYZ(n, tinte.r, tinte.g, tinte.b);
        nace.setX(n, desdeS);
      }
      origen.needsUpdate = impulso.needsUpdate = color.needsUpdate = nace.needsUpdate = true;
    },
  };
}

/** Monta el escenario. Lanza si el navegador no da un contexto WebGL. */
export function crearEscenario(lienzo: HTMLCanvasElement): Escenario {
  const pintor = new THREE.WebGLRenderer({ canvas: lienzo, antialias: false, powerPreference: "high-performance" });
  pintor.toneMapping = THREE.ACESFilmicToneMapping;
  pintor.toneMappingExposure = 1.15;

  const escena = new THREE.Scene();
  escena.background = new THREE.Color(COLOR_NOCHE);
  escena.fog = new THREE.Fog(COLOR_NOCHE, 16, 34);
  const camara = new THREE.PerspectiveCamera(46, 1, 0.1, 200);

  const cielo = crearCielo();
  const valle = crearValle();
  escena.add(cielo.malla, valle.malla);
  escena.add(new THREE.HemisphereLight(0xbfd8ff, 0x1a1208, 1.1));
  const foco = new THREE.DirectionalLight(0xfff0dc, 1.7);
  foco.position.set(-3, 9, 5);
  escena.add(foco);
  const destello = new THREE.PointLight(0xffffff, 0, 9, 1.6);
  destello.position.set(0, 1.4, 0.4);
  escena.add(destello);

  // Lo que depende de cuántas cuerdas haya se rehace al cambiar de instrumento.
  const tablero = new THREE.Group();
  escena.add(tablero);
  let suelo: ReturnType<typeof crearSuelo> | null = null;
  let hilos: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>[] = [];
  let dianas: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>[] = [];
  let ondas: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>[] = [];
  let barra: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial> | null = null;
  let cuerdasMontadas = 0;

  const vaciar = (grupo: THREE.Object3D) => {
    grupo.traverse((objeto) => {
      if (objeto instanceof THREE.Mesh) {
        objeto.geometry.dispose();
        (objeto.material as THREE.Material).dispose();
      }
    });
    grupo.clear();
  };

  const montarTablero = (cuerdas: number) => {
    vaciar(tablero);
    cuerdasMontadas = cuerdas;
    suelo = crearSuelo(cuerdas);
    tablero.add(suelo.malla);
    valle.material.uniforms.claro.value = suelo.ancho / 2 + 0.6;
    hilos = [];
    dianas = [];
    ondas = [];
    const largo = LARGO_CARRIL + LARGO_ESTELA;
    for (let i = 0; i < cuerdas; i += 1) {
      const color = new THREE.Color(colorDeCuerda(i + 1));
      const x = xDeCuerda(i + 1, cuerdas);
      // Las graves, más gruesas: como en el instrumento.
      const hilo = new THREE.Mesh(
        new THREE.CylinderGeometry(0.012 + 0.005 * i, 0.012 + 0.005 * i, largo, 6),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55 })
      );
      hilo.rotation.x = Math.PI / 2;
      hilo.position.set(x, 0.05, (LARGO_ESTELA - LARGO_CARRIL) / 2);
      const diana = new THREE.Mesh(
        new THREE.RingGeometry(0.34, 0.41, 40),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.9 })
      );
      diana.rotation.x = -Math.PI / 2;
      diana.position.set(x, 0.06, 0);
      const onda = new THREE.Mesh(
        new THREE.RingGeometry(0.42, 0.5, 48),
        new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending })
      );
      onda.rotation.x = -Math.PI / 2;
      onda.position.set(x, 0.09, 0);
      tablero.add(hilo, diana, onda);
      hilos.push(hilo);
      dianas.push(diana);
      ondas.push(onda);
    }
    barra = new THREE.Mesh(
      new THREE.BoxGeometry(suelo.ancho, 0.03, 0.05),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true })
    );
    barra.position.y = 0.05;
    tablero.add(barra);
  };

  const formaCabeza = new RoundedBoxGeometry(ANCHO_CUERDA * 0.84, ALTO_NOTA, LARGO_CABEZA, 4, 0.1);
  const formaCola = new THREE.BoxGeometry(ANCHO_CUERDA * 0.3, 0.07, 1);
  const formaRotulo = new THREE.PlaneGeometry(0.74, 0.74);
  const formaTrazo = new THREE.BoxGeometry(1, 0.012, 1);
  const rotulos = crearRotulos();
  const chispas = crearChispas();
  escena.add(chispas.malla);

  const fichas: FichaDeNota[] = [];
  const ficha = (i: number): FichaDeNota => {
    if (fichas[i] !== undefined) return fichas[i];
    const cabeza = new THREE.Mesh(
      formaCabeza, new THREE.MeshStandardMaterial({ roughness: 0.32, metalness: 0.1, transparent: true })
    );
    const cola = new THREE.Mesh(formaCola, new THREE.MeshBasicMaterial({ transparent: true }));
    const rotulo = new THREE.Mesh(
      formaRotulo, new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, depthTest: false, toneMapped: false, color: 0xc4ccd8 })
    );
    rotulo.renderOrder = 2;
    const grupo = new THREE.Group();
    grupo.add(cabeza, cola, rotulo);
    escena.add(grupo);
    return (fichas[i] = { grupo, cabeza, cola, rotulo });
  };

  // Trazos planos: las líneas de pulso del suelo y las ligaduras de los acordes.
  const trazos: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>[] = [];
  const trazo = (i: number) => {
    if (trazos[i] === undefined) {
      trazos[i] = new THREE.Mesh(formaTrazo, new THREE.MeshBasicMaterial({ transparent: true }));
      escena.add(trazos[i]);
    }
    return trazos[i];
  };

  const compositor = new EffectComposer(
    pintor, new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 })
  );
  const brillo = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.42, 0.55, 0.82);
  compositor.addPass(new RenderPass(escena, camara));
  compositor.addPass(brillo);
  compositor.addPass(new OutputPass());

  let ancho = 0;
  let alto = 0;
  let densidad = 0;
  let densidadMaxima = 2;
  const ajustar = () => {
    const nueva = Math.min(window.devicePixelRatio || 1, densidadMaxima);
    if (lienzo.clientWidth === ancho && lienzo.clientHeight === alto && nueva === densidad) return;
    ancho = lienzo.clientWidth;
    alto = lienzo.clientHeight;
    densidad = nueva;
    if (ancho <= 0 || alto <= 0) return;
    pintor.setPixelRatio(densidad);
    pintor.setSize(ancho, alto, false);
    compositor.setPixelRatio(densidad);
    compositor.setSize(ancho, alto);
    camara.aspect = ancho / alto;
  };

  // Si el equipo no llega a 40 cuadros por segundo, menos píxeles antes que tirones.
  let cuadroAnteriorS = 0;
  let lentos = 0;
  const vigilarRitmo = (ahoraS: number) => {
    const paso = ahoraS - cuadroAnteriorS;
    cuadroAnteriorS = ahoraS;
    if (paso <= 0 || paso > 0.25) return; // la pestaña estuvo oculta: no cuenta
    lentos = Math.max(0, lentos + (paso > 0.025 ? 1 : -2));
    if (lentos < 45) return;
    lentos = 0;
    if (densidadMaxima > 1) densidadMaxima = Math.max(1, densidadMaxima - 0.5);
    else brillo.enabled = false;
  };

  const acusados = new Map<number, number>();
  const luces = new Float32Array(8);
  const blanco = new THREE.Color(0xffffff);
  const gris = new THREE.Color("#4a5260");
  const color = new THREE.Color();
  let energia = 0;
  let tiempoCieloS = 0;
  let relojS = 0;

  const pintar = (c: CuadroDelCarril) => {
    ajustar();
    if (ancho <= 0 || alto <= 0) return;
    vigilarRitmo(c.relojPantallaS);
    if (c.cuerdas !== cuerdasMontadas) montarTablero(c.cuerdas);
    const pasoS = Math.min(Math.max(c.relojPantallaS - relojS, 0), 0.1);
    relojS = c.relojPantallaS;

    const tocadas = new Map((c.estado?.tocadas ?? []).map((t): [number, NotaTocada] => [t.indice, t]));
    const objetivo = energiaDeRacha(rachaDeAciertos(c.estado?.tocadas ?? []));
    energia += (objetivo - energia) * (1 - Math.exp(-pasoS * 2.5));
    const pulso = c.movimientoReducido || !c.enMarcha ? 0 : latido(c.instanteS, c.tempo / 60);
    if (!c.movimientoReducido) tiempoCieloS += pasoS;

    cielo.material.uniforms.tiempo.value = tiempoCieloS;
    cielo.material.uniforms.energia.value = energia;
    valle.material.uniforms.avance.value = c.movimientoReducido ? 0 : c.instanteS * VELOCIDAD;
    valle.material.uniforms.energia.value = energia;
    valle.material.uniforms.pulso.value = pulso;

    // La cámara: más lejos cuanto más estrecho es el lienzo, para que siempre
    // quepan todas las cuerdas. El vaivén es de centímetros: se nota y no marea.
    const lejania = Math.max(1, 1.45 / camara.aspect) * Math.max(1, c.cuerdas / 6);
    const vaiven = c.movimientoReducido ? 0 : Math.sin(tiempoCieloS * 0.35) * 0.16;
    camara.position.set(vaiven, 4.3 * lejania, 6.7 * lejania);
    camara.lookAt(vaiven * 0.4, 0, -8.2);
    camara.updateProjectionMatrix();

    // Las notas.
    const visibles = notasVisibles(c.pieza.notas, c.instanteS, c.tempo, VENTANA_VISIBLE_S);
    let usadas = 0;
    for (const nota of visibles) {
      const f = ficha(usadas);
      usadas += 1;
      const { frente, fondo, faltanS } = tramoDeNota(nota, c.instanteS, c.tempo);
      const indice = c.indices.get(nota);
      const tocada = indice === undefined ? undefined : tocadas.get(indice);
      const colorCss = colorDeNota(nota, tocada);
      const perdida = tocada === undefined && faltanS < 0 ? apagadoDeLaPerdida(-faltanS) : 0;
      const aviso = c.movimientoReducido ? 0 : anticipacion(faltanS);
      const aparece = Math.min(Math.max((VENTANA_VISIBLE_S - faltanS) / 0.5, 0), 1);
      color.set(colorCss).lerp(gris, perdida);

      const largo = frente - fondo;
      const largoCabeza = Math.min(largo, LARGO_CABEZA);
      const altura = 0.2 + aviso * 0.12;
      f.grupo.visible = true;
      f.grupo.position.set(xDeCuerda(nota.cuerda, c.cuerdas), 0, 0);
      // El borde de ataque manda: la cabeza va de él hacia atrás.
      f.cabeza.position.set(0, altura, frente - largoCabeza / 2);
      f.cabeza.scale.set(1, 1, largoCabeza / LARGO_CABEZA);
      f.cabeza.material.color.copy(color);
      f.cabeza.material.emissive.copy(color);
      f.cabeza.material.emissiveIntensity = perdida > 0 ? 0.1 : 0.32 + aviso * 0.9 + (tocada?.acertada ? 0.5 : 0);
      f.cabeza.material.opacity = aparece * (1 - perdida * 0.35);
      f.cola.visible = largo > largoCabeza + 0.05;
      if (f.cola.visible) {
        const largoCola = largo - largoCabeza;
        f.cola.position.set(0, 0.1, fondo + largoCola / 2);
        f.cola.scale.z = largoCola;
        f.cola.material.color.copy(color);
        f.cola.material.opacity = 0.5 * aparece;
      }
      const textura = rotulos.de(String(nota.traste));
      if (f.rotulo.material.map !== textura) {
        f.rotulo.material.map = textura;
        f.rotulo.material.needsUpdate = true;
      }
      f.rotulo.material.opacity = aparece;
      f.rotulo.position.set(0, altura + ALTO_NOTA / 2 + 0.1, frente - largoCabeza / 2 + 0.14);
      f.rotulo.rotation.x = -1.02; // algo levantado: tumbado del todo, de lejos no se lee
      
    }
    for (let i = usadas; i < fichas.length; i += 1) fichas[i].grupo.visible = false;

    // Líneas de pulso, y la del compás más marcada cuando el compás no cambia.
    let trazados = 0;
    const anchoTotal = c.cuerdas * ANCHO_CUERDA;
    for (const n of pulsosVisibles(c.instanteS, c.tempo, VENTANA_VISIBLE_S, ESTELA_S)) {
      const z = (c.instanteS - (n * 60) / c.tempo) * VELOCIDAD;
      const deCompas = !c.pieza.compas_variable && n % c.pieza.compas[0] === 0;
      const t = trazo(trazados);
      trazados += 1;
      t.visible = true;
      t.position.set(0, 0.012, z);
      t.scale.set(anchoTotal, 1, deCompas ? 0.05 : 0.02);
      t.material.color.set(deCompas ? 0x8fa3bd : 0x4a586c);
      t.material.opacity = (deCompas ? 0.75 : 0.5) * Math.min(1, (z + LARGO_CARRIL) / 5);
    }
    // La ligadura: un acorde es un gesto, no varias notas que coinciden.
    for (const grupo of acordesVisibles(visibles)) {
      const xs = grupo.map((nota) => xDeCuerda(nota.cuerda, c.cuerdas));
      const { frente, faltanS } = tramoDeNota(grupo[0], c.instanteS, c.tempo);
      const t = trazo(trazados);
      trazados += 1;
      t.visible = true;
      t.position.set((Math.min(...xs) + Math.max(...xs)) / 2, 0.2, frente - LARGO_CABEZA / 2);
      t.scale.set(Math.max(...xs) - Math.min(...xs), 6, 0.14);
      t.material.color.set(0xdfe7f2);
      t.material.opacity = 0.8 * Math.min(Math.max((VENTANA_VISIBLE_S - faltanS) / 0.5, 0), 1);
    }
    for (let i = trazados; i < trazos.length; i += 1) trazos[i].visible = false;

    // Los impactos: onda, luz por el carril, cuerda que vibra y chispas.
    luces.fill(0);
    for (const onda of ondas) onda.material.opacity = 0;
    let fuerzaDestello = 0;
    for (const impacto of c.impactos) {
      const fase = faseDelImpacto(impacto, c.relojPantallaS);
      if (fase === null) continue;
      const i = impacto.cuerda - 1;
      const onda = ondas[i];
      if (onda === undefined) continue;
      const fuerza = Math.pow(1 - fase, 2) * (impacto.acertada ? 1 : 0.45);
      onda.material.color.set(impacto.color);
      onda.material.opacity = Math.max(onda.material.opacity, fuerza);
      onda.scale.setScalar(c.movimientoReducido ? 1 : 0.8 + salidaExponencial(fase) * 0.75);
      if (!impacto.acertada) continue;
      luces[i] = Math.max(luces[i], fuerza);
      if (fuerza > fuerzaDestello) {
        fuerzaDestello = fuerza;
        destello.color.set(impacto.color);
        destello.position.x = xDeCuerda(impacto.cuerda, c.cuerdas);
      }
      if (!c.movimientoReducido && acusados.get(impacto.indice) !== impacto.desdeS) {
        chispas.soltar(xDeCuerda(impacto.cuerda, c.cuerdas), impacto.color, impacto.desdeS);
      }
      acusados.set(impacto.indice, impacto.desdeS);
    }
    if (acusados.size > 200) acusados.clear();
    suelo!.material.uniforms.luces.value = luces;
    destello.intensity = c.movimientoReducido ? 0 : fuerzaDestello * 14;
    chispas.material.uniforms.ahora.value = c.relojPantallaS;
    chispas.material.uniforms.escala.value = alto * densidad * 0.2;

    hilos.forEach((hilo, i) => {
      const temblor = c.movimientoReducido ? 0 : luces[i] * 0.055 * Math.sin(c.relojPantallaS * 190);
      hilo.position.x = xDeCuerda(i + 1, c.cuerdas) + temblor;
      hilo.material.opacity = 0.5 + luces[i] * 0.5;
      dianas[i].material.color.set(colorDeCuerda(i + 1)).lerp(blanco, luces[i] * 0.8);
    });
    // Late la presencia de la línea, no su posición: es la referencia.
    barra!.material.opacity = 0.7 + 0.3 * pulso;
    barra!.scale.z = 1 + pulso * 1.6;

    compositor.render();
  };

  return {
    pintar,
    destruir() {
      vaciar(tablero);
      for (const f of fichas) {
        f.cabeza.material.dispose();
        f.cola.material.dispose();
        f.rotulo.material.dispose();
      }
      for (const t of trazos) t.material.dispose();
      for (const g of [formaCabeza, formaCola, formaRotulo, formaTrazo]) g.dispose();
      for (const parte of [cielo, valle, chispas]) {
        parte.malla.geometry.dispose();
        parte.material.dispose();
      }
      rotulos.destruir();
      brillo.dispose();
      compositor.dispose();
      pintor.dispose();
    },
  };
}
