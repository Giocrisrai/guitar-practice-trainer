# Etapa 4g — Los intentos de la sesión

> **Escrito por Claude sin conversación de diseño previa.** Las decisiones que
> podrían haber salido distintas van marcadas **DECISIÓN MÍA**. Ninguna está
> acordada.

## 1. Qué faltaba

Un ejercicio terminado no dejaba rastro. Quien repetía la misma escala tres veces
no tenía cómo saber si la tercera fue mejor que la primera: el informe solo
hablaba de la que acababa de tocar.

## 2. Qué hace

- `SesionPractica` apunta cada ejercicio de notas **terminado**: clave, tempo,
  notas, aciertos a la primera, notas equivocadas y notas con la ayuda enseñada.
- El estado trae `intentos_anteriores`: los del mismo ejercicio (misma clave),
  del más antiguo al más reciente, sin el que se acaba de terminar.
- El informe los lista: «5 de 8 a la primera, a 60 ppm».

## 3. Decisiones mías

1. **En memoria, no en disco.** Se pierde al cerrar el servidor. Guardarlo
   pediría un formato de archivo y un hilo escritor como el del historial del
   carril; es el paso siguiente si esto sirve.
2. **«El mismo ejercicio» es la misma clave**: familia y parámetros. En lectura,
   eco e intervalos las notas se sortean, así que se compara la misma dificultad,
   no la misma secuencia.
3. **El tempo no separa**: el mismo ejercicio a otro tempo se lista junto, y cada
   línea dice el suyo.
4. **Se lista, no se juzga.** No hay «mejoraste»: con notas sorteadas y tempos
   distintos, la comparación es de quien lee.
5. **Solo los terminados.** En la 4g, solo los de notas; los cambios de acorde
   entraron en la 4i (ver §5).
6. **Tope de 200 intentos** (`MAXIMO_DE_INTENTOS_RECORDADOS`), sin pensar: es para
   que un servidor abierto días no crezca sin fin.

## 4. Hilos

El intento se apunta en el hilo de análisis, en el cuadro en que el ejercicio se
completa. No escribe en disco ni espera: construye una tupla nueva y la publica
de una asignación, y quien lee desde el WebSocket ve la anterior o la nueva.

## 5. Añadido en la etapa 4i: los cambios de acorde

Un ejercicio de cambios terminado deja también su intento, con **otra forma**:
acordes, logrados, a la primera y la mediana del tiempo de cambio (`null` si no
se midió ninguno). Lo distingue traer `acordes`; el archivo de la 4h acepta las
dos formas sin cambiar de versión, porque un archivo anterior sigue siendo
válido.

**DECISIÓN MÍA**: la línea del informe empieza por el tiempo de cambio —«1.50 s
por cambio, 8 de 8 acordes, a 60 ppm»— porque es la cifra de cabecera de ese
informe. No se guardan las notas que faltaron.

Lo que no se ha comprobado: el intento se ha probado dando al evaluador acordes
ya reconocidos, no con audio pasando por el detector.
