/**
 * El cuerpo de una respuesta, o un `Error` con el `detail` que mandó el servidor.
 *
 * El `detail` viene escrito para el usuario -los nombres que valen, por qué el
 * nombre no pasa el guardia, cuántos bytes pasa del techo- y se muestra TAL CUAL.
 * Reescribirlo aquí sería perder lo único que le dice al usuario qué arreglar.
 */
export async function pedir<T>(url: string, opciones?: RequestInit): Promise<T> {
  const respuesta = await fetch(url, opciones);
  const cuerpo = (await respuesta.json().catch(() => null)) as
    | (T & { detail?: string })
    | null;
  if (!respuesta.ok || cuerpo === null) {
    throw new Error(cuerpo?.detail ?? `El servidor respondio ${respuesta.status}`);
  }
  return cuerpo;
}

/** El mensaje de una excepción, con un respaldo para lo que no es un `Error`. */
export function mensajeDe(excepcion: unknown, respaldo: string): string {
  return excepcion instanceof Error ? excepcion.message : respaldo;
}
