import { useEffect, useState } from "react";

import { textoDelDesfase } from "./calculosInforme";
import { mensajeDe, pedir } from "./peticiones";
import type {
  CambioNombrado,
  CompasDelMapa,
  PiezaDePractica,
  RespuestaPractica,
  SerieDePractica,
  TempoDePractica,
} from "./tiposPractica";
import type { PeticionHuella } from "./useCarril";

/** Cuántos compases flojos se nombran. Con más, la lista deja de decir por dónde
 * empezar; el mapa los enseña todos. */
const PEORES_QUE_SE_NOMBRAN = 5;

/** Cuántas pasadas se dibujan de una serie: las últimas. */
const PUNTOS_QUE_SE_DIBUJAN = 40;

const ANCHO_PUNTOS = 400;
const ALTO_PUNTOS = 56;
const MARGEN_PUNTOS = 5;

const porciento = (proporcion: number) => `${Math.round(proporcion * 100)} %`;

const plural = (cuantas: number, una: string, varias: string) =>
  `${cuantas} ${cuantas === 1 ? una : varias}`;

function nombreDelTramo([primero, ultimo]: [number, number]): string {
  return primero === ultimo ? `Compás ${primero}` : `Compases ${primero} a ${ultimo}`;
}

/** «3 de 16 a tiempo» o «11 de 20 cuerdas suenan», y el desfase si se midió. */
function comoVa(compas: CompasDelMapa): string {
  const cuenta =
    compas.medida === "suenan"
      ? `${compas.buenas} de ${compas.total} notas suenan`
      : `${compas.buenas} de ${compas.total} notas limpias`;
  const desfase =
    compas.desfase_ms === null ? "" : textoDelDesfase(compas.desfase_ms / 1000);
  return desfase === "" ? cuenta : `${cuenta}, ${desfase}`;
}

function textoDelCambio(cambio: CambioNombrado): string {
  const cifras =
    cambio.medida === "desfase"
      ? `de ${textoDelDesfase(cambio.antes / 1000)} a ${textoDelDesfase(cambio.ahora / 1000)}`
      : `de ${porciento(cambio.antes)} a ${porciento(cambio.ahora)} ${cambio.medida}`;
  return `Compás ${cambio.numero}: ${cambio.veredicto}, ${cifras}`;
}

/**
 * Qué practicar hoy: el tramo propuesto, el mapa de compases y, detrás, la tendencia.
 *
 * El orden es una decisión (spec 2026-11-25, §4.7): la tendencia es la que da gusto
 * mirar, y el mapa el que dice qué hacer en los próximos veinte minutos.
 *
 * Aquí no se mide nada. El servidor publica el mapa, el tramo y los cambios que
 * superan el ruido; esta pantalla los pone en orden y en palabras.
 */
export function Practica({
  irA,
  tocar,
}: {
  irA: (clave: string) => void;
  tocar: (peticion: PeticionHuella) => void;
}) {
  const [datos, setDatos] = useState<RespuestaPractica | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [huella, setHuella] = useState<string | null>(null);
  const [factor, setFactor] = useState<number | null>(null);

  useEffect(() => {
    let vigente = true;
    pedir<RespuestaPractica>("/api/practica").then(
      (recibido) => {
        if (vigente) setDatos(recibido);
      },
      (excepcion: unknown) => {
        if (vigente) setError(mensajeDe(excepcion, "No pude leer tus pasadas"));
      }
    );
    return () => {
      vigente = false;
    };
  }, []);

  if (error !== null) return <p className="error-cancion">{error}</p>;
  if (datos === null) return <p className="descripcion-familia">Leyendo tus pasadas…</p>;

  // Sin elección, la primera: el servidor las manda con lo más reciente delante.
  const pieza = datos.piezas.find((p) => p.huella === huella) ?? datos.piezas[0];
  if (pieza === undefined) {
    return (
      <section className="practica">
        <h2>Qué practicar</h2>
        <p className="descripcion-familia">
          Todavía no hay ninguna pasada{datos.guardado ? ` de los últimos ${datos.dias} días` : ""}.
          Toca una pieza en el carril hasta el final, o una vuelta entera del bucle, y
          aquí verás qué compases conviene repetir.
        </p>
        <button type="button" className="boton-practica" onClick={() => irA("carril")}>
          Ir al carril
        </button>
        <AlcanceDeLosDatos datos={datos} />
      </section>
    );
  }
  const tempo = pieza.tempos.find((t) => t.factor_tempo === factor) ?? pieza.tempos[0];

  return (
    <section className="practica">
      <div className="lista-practica">
        <h2>Qué practicar</h2>
        <ul className="lista-canciones">
          {datos.piezas.map((p) => (
            <li key={p.huella}>
              <button
                type="button"
                aria-pressed={p.huella === pieza.huella}
                onClick={() => {
                  setHuella(p.huella);
                  setFactor(null);
                }}
              >
                {p.nombre}
              </button>
            </li>
          ))}
        </ul>
        <AlcanceDeLosDatos datos={datos} />
      </div>

      <div className="detalle-practica">
        <h3>{pieza.nombre}</h3>
        {pieza.tempos.length > 1 && (
          <div className="tempos-practica" role="group" aria-label="Tempo">
            {pieza.tempos.map((t) => (
              <button
                key={t.factor_tempo}
                type="button"
                aria-pressed={t.factor_tempo === tempo.factor_tempo}
                onClick={() => setFactor(t.factor_tempo)}
              >
                {porciento(t.factor_tempo)}
              </button>
            ))}
          </div>
        )}

        <TramoPropuesto pieza={pieza} tempo={tempo} umbral={datos.umbral} tocar={tocar} irA={irA} />
        <MapaDeCompases tempo={tempo} umbral={datos.umbral} />
        <Tendencia tempo={tempo} necesarias={datos.pasadas_necesarias} />
      </div>
    </section>
  );
}

/** De qué habla la pantalla. Sin disco solo de hoy, y hay que decirlo: si no, un
 * historial corto parece que el programa olvidó algo. */
function AlcanceDeLosDatos({ datos }: { datos: RespuestaPractica }) {
  return (
    <p className="alcance-practica">
      {datos.guardado
        ? `Cuenta tus pasadas de los últimos ${datos.dias} días.`
        : "Cuenta solo lo tocado desde que arrancaste el programa: no se guarda nada en disco."}
    </p>
  );
}

function TramoPropuesto({
  pieza,
  tempo,
  umbral,
  tocar,
  irA,
}: {
  pieza: PiezaDePractica;
  tempo: TempoDePractica;
  umbral: number;
  tocar: (peticion: PeticionHuella) => void;
  irA: (clave: string) => void;
}) {
  const alTempo = `al ${porciento(tempo.factor_tempo)}`;
  if (tempo.mapa.length === 0) {
    return (
      <p className="descripcion-familia">
        No hay ninguna nota que medir en lo que tocaste {alTempo}.
      </p>
    );
  }
  if (tempo.tramo === null) {
    return (
      <p className="tramo-propuesto">
        {alTempo.charAt(0).toUpperCase() + alTempo.slice(1)} no hay ningún compás por
        debajo del {porciento(umbral)}.
        {tempo.factor_tempo < 1 ? " Puedes subir el tempo." : ""}
      </p>
    );
  }
  const [primero, ultimo] = tempo.tramo;
  const peor = tempo.mapa.find((compas) => compas.numero === tempo.peores[0]);
  return (
    <div className="propuesta">
      <p className="tramo-propuesto">
        {nombreDelTramo(tempo.tramo)}, {alTempo}
      </p>
      {peor !== undefined && (
        <p className="motivo-propuesta">
          El {peor.numero} es el que peor va: {comoVa(peor)} en{" "}
          {peor.pasadas === 1
            ? "la única pasada que hay"
            : `las últimas ${peor.pasadas} pasadas`}
          .
        </p>
      )}
      {pieza.se_puede_abrir ? (
        <button
          type="button"
          className="boton-practica"
          onClick={() =>
            tocar({
              huella: pieza.huella,
              plan: {
                primer_compas: primero,
                ultimo_compas: ultimo,
                factor_tempo: tempo.factor_tempo,
                en_bucle: true,
              },
            })
          }
        >
          Repetir este tramo en bucle
        </button>
      ) : (
        <>
          <p className="motivo-propuesta">
            Esta pieza no se ha abierto desde que arrancó el programa. Ábrela en
            Canciones, o en el Carril si es un ejercicio, y márcale este tramo.
          </p>
          <button type="button" className="boton-practica" onClick={() => irA("canciones")}>
            Ir a canciones
          </button>
        </>
      )}
    </div>
  );
}

/**
 * Un hueco por compás, en el orden de la pieza, con la altura de lo que salió bien.
 *
 * Los que no tienen nada que medir dejan su hueco vacío: sin él, dos compases lejanos
 * parecerían contiguos y el tramo señalado no se entendería.
 */
function MapaDeCompases({ tempo, umbral }: { tempo: TempoDePractica; umbral: number }) {
  if (tempo.mapa.length === 0) return null;
  const primero = tempo.mapa[0].numero;
  const ultimo = tempo.mapa[tempo.mapa.length - 1].numero;
  const porNumero = new Map(tempo.mapa.map((compas) => [compas.numero, compas]));
  const numeros = Array.from({ length: ultimo - primero + 1 }, (_, i) => primero + i);
  const enElTramo = (n: number) =>
    tempo.tramo !== null && n >= tempo.tramo[0] && n <= tempo.tramo[1];
  const hayAcordes = tempo.mapa.some((compas) => compas.medida === "suenan");
  const peores = tempo.peores
    .slice(0, PEORES_QUE_SE_NOMBRAN)
    .flatMap((numero) => porNumero.get(numero) ?? []);

  return (
    <>
      <h4>Compás a compás</h4>
      <ol className="mapa-compases" aria-label="Mapa de compases">
        {numeros.map((numero) => {
          const compas = porNumero.get(numero);
          const proporcion = compas === undefined ? null : compas.buenas / compas.total;
          const clases = ["compas-del-mapa"];
          if (enElTramo(numero)) clases.push("propuesto");
          if (proporcion !== null && proporcion < umbral) clases.push("flojo");
          const texto =
            compas === undefined
              ? `Compás ${numero}: nada que medir`
              : `Compás ${numero}: ${comoVa(compas)}`;
          return (
            <li key={numero} className={clases.join(" ")} title={texto} aria-label={texto}>
              <span className="pista-del-mapa">
                {proporcion !== null && (
                  <span className="barra-del-mapa" style={{ height: `${proporcion * 100}%` }} />
                )}
              </span>
              <span className="numero-del-mapa">{numero}</span>
            </li>
          );
        })}
      </ol>
      {peores.length > 0 && (
        <ol className="peores-de-practica">
          {peores.map((compas) => (
            <li key={compas.numero}>
              <strong>Compás {compas.numero}</strong> {comoVa(compas)}
            </li>
          ))}
        </ol>
      )}
      {hayAcordes && (
        <p className="alcance-practica">
          En los compases con acordes se cuentan las notas que suenan y no el ritmo, que
          ahí solo se mide una vez por rasgueo.
        </p>
      )}
    </>
  );
}

function Tendencia({ tempo, necesarias }: { tempo: TempoDePractica; necesarias: number }) {
  return (
    <>
      <h4>Con el tiempo</h4>
      {tempo.series.map((serie) => (
        <div key={serie.tramo.join("-")} className="serie-practica">
          <p className="titulo-serie">
            {nombreDelTramo(serie.tramo)}, {plural(serie.puntos.length, "pasada", "pasadas")}
          </p>
          <Puntos serie={serie} clave="a_tiempo" nombre="a tiempo" />
          <Puntos serie={serie} clave="suenan" nombre="suenan" />
          {serie.cambios.length > 0 ? (
            <ul className="cambios-practica">
              {serie.cambios.map((cambio) => (
                <li key={`${cambio.numero}-${cambio.medida}`}>{textoDelCambio(cambio)}</li>
              ))}
            </ul>
          ) : (
            <p className="alcance-practica">
              {serie.pasadas < necesarias
                ? `Todavía no se puede decir si algo cambió: hay ${serie.pasadas} de ${necesarias} pasadas.`
                : "Ningún cambio por encima de lo que varían tus propias pasadas."}
            </p>
          )}
        </div>
      ))}
    </>
  );
}

/**
 * Las pasadas como puntos sueltos, en orden, de 0 a 100 %.
 *
 * Sin línea que los una y sin recta de tendencia, a propósito: las dos dibujan una
 * subida donde solo hay ruido. Lo que de verdad cambió va debajo, en palabras.
 */
function Puntos({
  serie,
  clave,
  nombre,
}: {
  serie: SerieDePractica;
  clave: "a_tiempo" | "suenan";
  nombre: string;
}) {
  const valores = serie.puntos
    .flatMap((punto) => (punto[clave] === null ? [] : [punto[clave]]))
    .slice(-PUNTOS_QUE_SE_DIBUJAN);
  if (valores.length === 0) return null;
  const paso = (ANCHO_PUNTOS - 2 * MARGEN_PUNTOS) / (PUNTOS_QUE_SE_DIBUJAN - 1);
  const y = (valor: number) =>
    ALTO_PUNTOS - MARGEN_PUNTOS - valor * (ALTO_PUNTOS - 2 * MARGEN_PUNTOS);
  return (
    <figure className="puntos-practica">
      <figcaption>
        {nombre}, de 0 a 100 %
        <span>la última, {porciento(valores[valores.length - 1])}</span>
      </figcaption>
      <svg
        viewBox={`0 0 ${ANCHO_PUNTOS} ${ALTO_PUNTOS}`}
        role="img"
        aria-label={`${nombre}: ${valores.map(porciento).join(", ")}`}
      >
        {[0, 1].map((guia) => (
          <line key={guia} x1={0} x2={ANCHO_PUNTOS} y1={y(guia)} y2={y(guia)} />
        ))}
        {valores.map((valor, i) => (
          <circle key={i} cx={MARGEN_PUNTOS + i * paso} cy={y(valor)} r={3.5} />
        ))}
      </svg>
    </figure>
  );
}
