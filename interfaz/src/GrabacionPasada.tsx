/** Lo que el servidor dice de la grabación de la pasada, dentro del informe. */
export interface ResumenGrabacion {
  disponible: boolean;
  duracion_s: number;
  /** Si se tiró el principio: lo que hay son los últimos `maximo_s` segundos. */
  recortada: boolean;
  maximo_s: number;
  /** Los compases de los que hay audio, para ofrecer oírlos sueltos. */
  compases: number[];
}

interface Propiedades {
  grabacion: ResumenGrabacion;
  /** El arranque de la pasada: cambia la dirección del audio de una pieza a otra. */
  arranque: number;
  /** El compás que se quiere oír suelto. Sin él, la pasada entera. */
  compas?: number | null;
  /** Vuelve a la pasada entera. Lo resuelve quien guarda qué compás se oye. */
  alVolver?: () => void;
}

/** Duración en palabras: «42 s», «1 min 05 s». */
export function textoDeDuracion(segundos: number): string {
  const enteros = Math.max(0, Math.round(segundos));
  if (enteros < 60) return `${enteros} s`;
  const resto = enteros % 60;
  return `${Math.floor(enteros / 60)} min ${String(resto).padStart(2, "0")} s`;
}

/**
 * El reproductor de la pasada que se acaba de tocar.
 *
 * El informe dice que el compás 19 fue 40 ms tarde; esto deja oír cómo sonó, que
 * no lo dice ningún número.
 *
 * El audio de la pasada entera se pide al pulsar y no antes (`preload="none"`):
 * son megas, y quien abre el informe para mirar la tabla no los ha pedido. La
 * dirección lleva el arranque y la duración para que, al actualizar el informe a
 * media pasada o al cambiar de pieza, el navegador pida el audio nuevo en vez de
 * repetir el que tenía.
 *
 * Con `compas` suena solo ese compás, y arranca solo: quien pulsa «Oír» en la
 * fila del 19 ya ha pedido oírlo, y hacerle buscar el botón de reproducir sería
 * pedírselo dos veces. La `key` hace que el reproductor se monte de nuevo en cada
 * cambio; sin ella el navegador se queda con el audio anterior cargado.
 */
export function GrabacionPasada({ grabacion, arranque, compas = null, alVolver }: Propiedades) {
  if (!grabacion.disponible) return null;
  const version = `${arranque}-${grabacion.duracion_s}`;
  const suelto = compas !== null && grabacion.compases.includes(compas);
  const direccion = suelto
    ? `/api/piezas/grabacion?v=${version}&compas=${compas}`
    : `/api/piezas/grabacion?v=${version}`;

  return (
    <section className="grabacion-pasada" aria-label="Cómo sonó la pasada">
      <h3>{suelto ? `Cómo sonó el compás ${compas}` : "Cómo sonó"}</h3>
      <audio key={direccion} controls preload={suelto ? "auto" : "none"} autoPlay={suelto} src={direccion}>
        Tu navegador no puede reproducir el audio.
      </audio>
      {suelto ? (
        <>
          <p className="nota-grabacion">
            La última vez que lo tocaste, con un segundo de entrada para oír cómo llegas.
          </p>
          {alVolver && (
            <button type="button" onClick={alVolver}>
              Oír la pasada entera
            </button>
          )}
        </>
      ) : (
        <p className="nota-grabacion">
          {textoDeDuracion(grabacion.duracion_s)} de lo que entró por la entrada de audio, tal
          cual: sin el fondo ni el metrónomo. Está solo en memoria; se borra al empezar otra
          pasada y al cerrar el programa.
        </p>
      )}
      {grabacion.recortada && (
        <p className="aviso-informe">
          La sesión duró más de {textoDeDuracion(grabacion.maximo_s)}: solo se conserva el
          final.
        </p>
      )}
    </section>
  );
}
