import { useCallback, useEffect, useState } from "react";

import { mensajeDe, pedir } from "./peticiones";

/** Lo que responde `GET /api/monitor` (etapa 4j). */
export interface EstadoMonitor {
  encendido: boolean;
  permitido: boolean;
  callado_por_la_entrada: boolean;
  sonido: string;
  sonidos: { clave: string; nombre: string }[];
  volumen: number;
  colchon_ms: number;
  latencia_salida_ms: number | null;
  subcargas: number;
  saltos: number;
  error: string | null;
}

/** Cada cuánto se relee el estado con el monitor encendido. */
export const REFRESCO_MS = 3000;

type Cambio = Partial<{ encendido: boolean; sonido: string; volumen: number }>;

/**
 * El interruptor para oírte por los altavoces, con su sonido y su volumen.
 *
 * Vive en la cabecera y no en un módulo porque se usa DESDE los módulos: se
 * enciende una vez y se toca en el carril, en los ejercicios o en el afinador.
 *
 * El volumen se manda al SOLTAR el deslizador, no mientras se arrastra, igual
 * que el del fondo: arrastrar serían decenas de peticiones.
 */
export function Oirme() {
  const [estado, setEstado] = useState<EstadoMonitor | null>(null);
  const [volumen, setVolumen] = useState<number | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  const leer = useCallback(() => {
    // Sin monitor en el servidor (uno viejo), el control no aparece.
    pedir<EstadoMonitor>("/api/monitor")
      .then((leido) => setEstado(Array.isArray(leido.sonidos) ? leido : null))
      .catch(() => {});
  }, []);

  useEffect(leer, [leer]);

  const encendido = estado?.encendido ?? false;
  useEffect(() => {
    if (!encendido) return;
    const intervalo = window.setInterval(leer, REFRESCO_MS);
    return () => window.clearInterval(intervalo);
  }, [encendido, leer]);

  const cambiar = async (cambio: Cambio) => {
    try {
      const nuevo = await pedir<EstadoMonitor>("/api/monitor", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(cambio),
      });
      setEstado(nuevo);
      setAviso(null);
    } catch (excepcion) {
      setAviso(mensajeDe(excepcion, "No se pudo cambiar el sonido"));
    }
  };

  if (estado === null) return null;

  const volumenMostrado = Math.round((volumen ?? estado.volumen) * 100);
  const confirmarVolumen = () => {
    if (volumen === null) return;
    setVolumen(null);
    if (volumen !== estado.volumen) void cambiar({ volumen });
  };

  return (
    <div className="oirme">
      <button
        type="button"
        className={encendido ? "modulo activo" : "modulo"}
        aria-pressed={encendido}
        title="Oír la guitarra por los altavoces o los auriculares"
        onClick={() => void cambiar({ encendido: !encendido })}
      >
        <span aria-hidden="true">🎧</span> Oírme
      </button>
      {encendido && (
        <>
          <label className="oirme-control">
            <span className="oculto">Sonido</span>
            <select
              value={estado.sonido}
              onChange={(evento) => void cambiar({ sonido: evento.target.value })}
            >
              {estado.sonidos.map((sonido) => (
                <option key={sonido.clave} value={sonido.clave}>
                  {sonido.nombre}
                </option>
              ))}
            </select>
          </label>
          <label className="oirme-control">
            <span className="oculto">Volumen de la guitarra</span>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={volumenMostrado}
              onChange={(evento) => setVolumen(Number(evento.target.value) / 100)}
              onPointerUp={confirmarVolumen}
              onKeyUp={confirmarVolumen}
              onBlur={confirmarVolumen}
            />
          </label>
        </>
      )}
      {encendido && estado.callado_por_la_entrada && (
        <span className="oirme-nota" role="status">
          Callado: la entrada ya no es el cable
        </span>
      )}
      {aviso && (
        <span className="oirme-nota" role="alert">
          {aviso}
        </span>
      )}
    </div>
  );
}
