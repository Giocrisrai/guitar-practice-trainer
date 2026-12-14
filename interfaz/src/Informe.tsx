import {
  calificacion,
  frasesDeFallos,
  textoDeFallos,
  textoDeIntento,
  textoDesviacion,
} from "./presentacionEjercicio";
import type { InformeServidor, IntentoAnterior } from "./tiposEjercicio";

interface Props {
  informe: InformeServidor;
  onReiniciar: () => void;
  /**
   * Si el ejercicio era de oído. Entonces el informe dice además con qué se
   * confundió cada nota, que es lo que ese ejercicio entrena. En uno de lectura
   * no se enseña: ahí un fallo es no saber dónde está la nota, y «por arriba o
   * por abajo» no dice nada.
   */
  deOido?: boolean;
  /**
   * Las veces anteriores que se terminó este mismo ejercicio en la sesión. Se
   * enseñan tal cual, sin decir si esta fue mejor: con notas sorteadas y tempos
   * distintos, eso lo juzga quien las lee.
   */
  anteriores?: IntentoAnterior[];
}

/** Informe final de un ejercicio completado. */
export function Informe({ informe, onReiniciar, deOido = false, anteriores = [] }: Props) {
  const total = informe.notas.length;
  // Que nota cuenta como "dificil" (INTENTOS_NOTA_DIFICIL) lo decide el
  // nucleo, no la interfaz: notas_dificiles llega ya calculada en el informe.
  const dificiles = informe.notas_dificiles;

  return (
    <section className="informe">
      <h2>{calificacion(informe.aciertos_a_la_primera, total)}</h2>

      <p className="resumen-informe">
        {informe.aciertos_a_la_primera} de {total} notas a la primera
      </p>

      {informe.desviacion_mediana_cents !== null && (
        <p className="desviacion-informe">
          Desviación mediana: {informe.desviacion_mediana_cents} cents
        </p>
      )}

      {informe.regularidad_ms !== null && (
        <p className="regularidad-informe">Regularidad: {informe.regularidad_ms} ms</p>
      )}

      {anteriores.length > 0 && (
        <div className="intentos-anteriores">
          <h3>Las veces anteriores en esta sesión</h3>
          <ol>
            {anteriores.map((intento, i) => (
              // El orden no cambia y no hay otra identidad: son intentos pasados.
              <li key={i}>{textoDeIntento(intento)}</li>
            ))}
          </ol>
        </div>
      )}

      {deOido && (
        <div className="confusiones">
          <h3>Con qué las confundiste</h3>
          {frasesDeFallos(informe.resumen_de_fallos).map((frase) => (
            <p key={frase} className="resumen-informe">
              {frase}
            </p>
          ))}
          <ul>
            {informe.notas.map((n) => (
              <li key={n.indice} className={n.fallos.length > 0 ? "con-fallos" : undefined}>
                {n.nombre} — {textoDeFallos(n.fallos)}
                {n.ayuda_mostrada && " (con la nota enseñada)"}
              </li>
            ))}
          </ul>
        </div>
      )}

      {dificiles.length > 0 && (
        <div className="notas-dificiles">
          <h3>Notas que costaron</h3>
          <ul>
            {dificiles.map((n) => (
              <li key={n.indice}>
                {n.nombre} — {n.intentos} intentos
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* "En que notas te fuiste" (spec §4.6). Se listan todas y cada una dice su
          desviacion, sin umbral propio: cuanto es "irse" de afinacion no lo decide
          esta pantalla. `cents === null` es "no acertada", no un cero afinado. */}
      {informe.notas.length > 0 && (
        <div className="desviaciones">
          <h3>Afinación nota a nota</h3>
          <ul>
            {informe.notas.map((n) => (
              <li key={n.indice} className={n.cents === null ? "no-acertada" : undefined}>
                {n.nombre} — {textoDesviacion(n.cents)}
              </li>
            ))}
          </ul>
        </div>
      )}

      <button type="button" onClick={onReiniciar}>
        Volver a empezar
      </button>
    </section>
  );
}
