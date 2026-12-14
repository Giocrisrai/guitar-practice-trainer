# Etapa 4f — El informe de oído dice con qué confundiste cada nota

> **Escrito por Claude sin conversación de diseño previa.** Las decisiones que
> podrían haber salido distintas van marcadas **DECISIÓN MÍA**. Ninguna está
> acordada.

## 1. Qué faltaba

El informe de un ejercicio decía cuántos intentos costó cada nota. En un
ejercicio de lectura basta. En uno de oído (eco, intervalos) lo que enseña algo
es **cuál** fue la nota equivocada: fallar un Mi tocando un Fa no es lo mismo que
fallarlo tocando el Mi de la octava de abajo. El evaluador veía esas notas y las
tiraba.

## 2. Qué hace

- `IntentoNota.fallos`: las notas equivocadas que sonaron antes de acertar, por
  su nombre y en orden. Viaja en el informe.
- `ResultadoEjercicio.resumen_de_fallos()`: con d = midi(sonada) − midi(pedida),
  cuántos fallos tuvieron d > 0 y cuántos d < 0, cuántos |d| ≡ 0 (mod 12),
  cuántos |d| = 1, y la mediana de |d|.
- En la pantalla, solo si el ejercicio es de oído: un bloque «Con qué las
  confundiste» con esas cuentas en frases y, nota a nota, «C3 — antes sonaron
  C#3 y C2».

## 3. Decisiones mías

1. **Cuentas, no veredictos.** El informe dice «3 por arriba y 1 por abajo» y no
   «tiendes a irte por arriba»: cuánta diferencia es casualidad no está medido, y
   con ocho notas casi cualquier reparto lo es.
2. **Solo en los ejercicios de oído.** Los datos se guardan en todos; el bloque
   no se enseña en lectura, donde fallar es no saber dónde está la nota.
3. **La nota que se acertó con la respuesta enseñada se marca** («con la nota
   enseñada»), no se esconde ni se descuenta.
4. **Una nota en otra octava cuenta como fallo**, igual que antes; solo que ahora
   se dice que era la nota correcta en otra octava.
5. **Nada se guarda en el historial.** El resumen vive en el informe de esa
   sesión; ver si mejoras de una semana a otra queda fuera.

## 4. Lo que no se puede afirmar desde aquí

- Los fallos son lo que el detector creyó oír. Un armónico leído como la octava
  de arriba saldría aquí como «la nota pedida, en otra octava» sin que el alumno
  la haya tocado. No se ha medido cuánto pasa con una guitarra real.
- Nadie ha comprobado que estas frases le sirvan a un alumno.
