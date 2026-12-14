# Etapa 4c — Oír la pasada que acabas de tocar

> **Escrito por Claude sin conversación de diseño previa**, como la 4a y la 4b: se
> pidió seguir con la siguiente mejora. Las decisiones que podrían haber salido
> distintas van marcadas **DECISIÓN MÍA**. Ninguna está acordada.

## 1. Qué parte de «grabación de audio» es esta

La spec de la 4a separó la grabación de audio del historial porque «una es
datos, la otra son megabytes de audio y una decisión de privacidad». Esa decisión
—si el programa guarda en disco cómo tocas— es del usuario y sigue sin tomar.

**DECISIÓN MÍA: se construye solo la mitad que no la necesita.** La pasada del
carril se graba **en memoria** y se puede oír al terminar. No se escribe ningún
archivo, lo grabado se borra al empezar la pasada siguiente y desaparece al
cerrar el programa. Guardar en disco, exportar y oír pasadas de otros días quedan
fuera, esperando esa decisión.

Por qué vale la pena aun así: el informe dice «el compás 19 fue 40 ms tarde», y
no dice cómo sonó. Oírse justo después de tocar es lo que un alumno no puede
hacer mientras toca.

## 2. Qué hace

- Mientras hay una pieza en el carril, lo que entra por la entrada de audio se
  acumula en una grabadora en memoria (`nucleo/grabacion.py`).
- `GET /api/piezas/grabacion` lo sirve como WAV mono de 16 bits. Sin nada
  grabado, 404.
- El informe de la pasada trae `grabacion` (si hay, cuánto dura, si está
  recortada) y la pantalla pone un reproductor **Cómo sonó** encima de la tabla.

## 3. Decisiones mías

1. **Está encendida siempre, sin interruptor.** No toca el disco, así que no le
   veo la decisión de privacidad que sí tenía el historial. Si aun así se
   prefiere pedirla con una bandera, como `--guardar-historial`, es poco cambio.
2. **Como mucho cinco minutos; de una sesión más larga se conserva el final**
   (`MAXIMO_GRABADO_S`). Son 29 MB. El número no está medido.
3. **Se graba el reloj de pared, no la pieza**: la cuenta atrás, las pausas y
   todas las vueltas de un bucle están dentro, seguidas. No hay «oír solo la
   vuelta 3» ni «oír desde el compás 19»; eso pide alinear el audio con el reloj
   de la pasada y es el paso siguiente natural.
4. **Al terminar la pieza se graban dos segundos más y se para**
   (`COLA_DE_GRABACION_S`), para que la última nota no quede cortada y quien se
   queda mirando el informe no llene la grabación de silencio. No está medido.
5. **Solo el carril.** Los ejercicios sueltos no se graban.
6. **Se graba la entrada, no la mezcla**: ni el fondo ni el metrónomo. Por el
   cable eso es la guitarra sola, en seco. Si la entrada es un micrófono, lo que
   suene por los altavoces entra también, como entra en el análisis.
7. **El reproductor va encima de la tabla del informe**, y no descarga el audio
   hasta que se pulsa.

## 4. Lo que se tocó de la captura, y por qué

Hasta ahora nadie necesitaba el audio seguido: el afinador y el carril miran una
ventana del presente. La grabadora lo necesita entero, así que el buffer circular
gana `leer_desde(total_previo)`, que entrega lo escrito desde la lectura anterior
sin repetir ni saltar una muestra.

El callback de audio **no espera a nadie**: no hay candado nuevo. La posición y el
total se publican juntos en una tupla. Leer del buffer y anotar en la grabadora
ocurre en el hilo de análisis y es copiar unas mil muestras por cuadro; nada de
esto escribe en disco.

## 5. Pruebas

- La grabadora: orden, recorte al máximo, saturación sin dar la vuelta, WAV
  legible.
- El buffer: lecturas encadenadas con varias vueltas; un lector parado; un total
  de otro buffer.
- El carril: graba desde el arranque y no desde antes; para tras la cola;
  `detener` conserva y otra pasada vacía.
- **La sesión completa del gemelo**, por el camino de producción: lo grabado
  coincide muestra a muestra con un tramo seguido del audio que el gemelo tocó.

## 6. Lo que no se puede afirmar desde aquí

- **Nadie lo ha oído.** Las pruebas dicen que las muestras son las que entraron,
  no que la guitarra en seco por el cable resulte agradable o útil de escuchar.
- La prueba con dos hilos **no demuestra** que la tupla haga falta: comprobado
  por mutación, leer los dos campos por separado también pasa, porque CPython no
  cambia de hilo entre dos asignaciones seguidas. La tupla evita depender de eso.
- Que cinco minutos y dos segundos sean los números buenos.
