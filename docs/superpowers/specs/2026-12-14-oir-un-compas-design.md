# Etapa 4d — Oír un compás suelto desde el informe

> **Escrito por Claude sin conversación de diseño previa**, como las tres
> anteriores. Las decisiones que podrían haber salido distintas van marcadas
> **DECISIÓN MÍA**. Ninguna está acordada.

## 1. Qué faltaba

La 4c dejaba oír la pasada entera, seguida. Pero el informe habla por compases
—«el 19 fue 40 ms tarde»— y para oír ese 19 había que buscarlo a mano en una
barra de reproducción de varios minutos. La 4c lo dejó escrito como el paso
siguiente; es este.

## 2. Qué hace

- Cada bloque de audio que se graba lleva anotado **qué compás estaba sonando y
  en qué vuelta** del bucle.
- `GET /api/piezas/grabacion?compas=19` sirve la última vez que se tocó ese
  compás. Si no está en la grabación, 404 nombrándolo.
- El informe trae la lista de compases con audio, y la tabla gana una columna
  **Oír** con un botón por fila. Al pulsarlo, el reproductor de arriba pasa a ese
  compás y arranca solo; un botón vuelve a la pasada entera.

## 3. Decisiones mías

1. **Se oye la última vez que se tocó el compás**, no todas ni la peor. En un
   bucle es la que se acaba de tocar. No hay forma de elegir otra vuelta.
2. **Un segundo de entrada y medio de salida** alrededor del compás
   (`ENTRADA_AL_COMPAS_S`, `SALIDA_DEL_COMPAS_S`). Un compás que arranca en seco
   no se reconoce, y el fallo de un compás suele empezar en cómo se llega a él.
   Ninguno de los dos números está medido.
3. **Lo que no es de ningún compás no se ofrece**: la cuenta atrás, las pausas,
   los tramos sin señal y la cola del final se graban en la pasada entera, pero
   no alargan el compás en el que el reloj estaba parado.
4. **El compás arranca solo al pulsar «Oír»**; la pasada entera sigue sin
   arrancar sola.
5. **Un solo reproductor**, el de arriba, que cambia de contenido. No hay un
   reproductor por fila.

## 4. Lo que hay que saber de la precisión

La frontera del compás en el audio tiene la precisión de un bloque de análisis
(unos 21 ms) más lo que tarda el audio en llegar del cable al análisis. Con un
segundo de entrada eso no se oye, pero **este recorte sirve para escuchar, no
para medir**: los milisegundos del informe salen del detector de ataques, no de
aquí.

## 5. Pruebas

La grabadora: el tramo de un compás, la última vuelta de un bucle, un bucle de un
solo compás sin juntar vueltas, los márgenes y sus límites, las marcas que se van
con su audio al recortar. El carril: una pasada de dos compases ofrece los dos,
la cuenta atrás no alarga el primero, el silencio sin señal tampoco. La interfaz:
la columna solo existe si hay audio, el botón pide su compás, el reproductor
cambia y vuelve.

## 6. Lo que no se puede afirmar desde aquí

- **Nadie lo ha oído.** Que un segundo de entrada sea lo que hace falta para
  reconocer el compás es un juicio de oído, y de profesor.
- Que la frontera caiga donde el oído la espera con una guitarra real: con el
  gemelo no se ha comprobado qué notas quedan dentro del recorte, solo cuánto
  dura.
