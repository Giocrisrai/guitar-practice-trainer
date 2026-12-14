/** Lo que el servidor dice de la grabación de la pasada, dentro del informe. */
export interface ResumenGrabacion {
  disponible: boolean;
  duracion_s: number;
  /** Si se tiró el principio: lo que hay son los últimos `maximo_s` segundos. */
  recortada: boolean;
  maximo_s: number;
}

interface Propiedades {
  grabacion: ResumenGrabacion;
  /** El arranque de la pasada: cambia la dirección del audio de una pieza a otra. */
  arranque: number;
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
 * El audio se pide al pulsar y no antes (`preload="none"`): son megas, y quien
 * abre el informe para mirar la tabla no los ha pedido. La dirección lleva el
 * arranque y la duración para que, al actualizar el informe a media pasada o al
 * cambiar de pieza, el navegador pida el audio nuevo en vez de repetir el que
 * tenía.
 */
export function GrabacionPasada({ grabacion, arranque }: Propiedades) {
  if (!grabacion.disponible) return null;
  const direccion = `/api/piezas/grabacion?v=${arranque}-${grabacion.duracion_s}`;

  return (
    <section className="grabacion-pasada" aria-label="Cómo sonó la pasada">
      <h3>Cómo sonó</h3>
      <audio controls preload="none" src={direccion}>
        Tu navegador no puede reproducir el audio.
      </audio>
      <p className="nota-grabacion">
        {textoDeDuracion(grabacion.duracion_s)} de lo que entró por la entrada de audio, tal
        cual: sin el fondo ni el metrónomo. Está solo en memoria; se borra al empezar otra
        pasada y al cerrar el programa.
      </p>
      {grabacion.recortada && (
        <p className="aviso-informe">
          La sesión duró más de {textoDeDuracion(grabacion.maximo_s)}: solo se conserva el
          final.
        </p>
      )}
    </section>
  );
}
