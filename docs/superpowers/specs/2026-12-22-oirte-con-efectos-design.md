# Etapa 4j: oírte por los altavoces, con efectos

## Por qué

El cable Rocksmith no tiene salida (spec de la etapa 1, §2): la guitarra entra al
Mac y **no vuelve a salir por ningún sitio**. Con una eléctrica sin amplificador,
lo que el usuario oye mientras toca es el rasgueo seco de las cuerdas y el fondo de
la pieza encima. Rocksmith te devuelve tu guitarra por un amplificador; este
programa, hasta ahora, no te la devolvía de ninguna manera.

De la antigua etapa 4 quedaban «los efectos», sin diseño. Los efectos sin
monitoreo no tienen dónde sonar, así que esta etapa es las dos cosas: **oírte** y
**oírte con un sonido**.

## Qué hace

- Un control en la cabecera, **Oírme**, visible desde cualquier pantalla.
  Encendido, lo que entra por el cable sale por los altavoces o auriculares del
  Mac, pasado por un sonido elegido.
- Tres sonidos: **Limpio**, **Crunch** y **Distorsión**. Y un volumen.
- El análisis sigue escuchando la señal **seca**: los efectos son para tus oídos,
  nunca para el detector. Una distorsión cambia los armónicos que mira el detector
  de acordes, y eso no puede depender de qué sonido te guste.

## Decisiones (de Claude, sin acordar)

Esta spec la escribió Claude sin conversación previa, con la autorización general
de avanzar. Cada decisión dice qué cuesta si está mal.

1. **Apagado al arrancar, siempre.** No se guarda en la configuración. Encender el
   programa y que salga sonido por los altavoces sin pedirlo es peor que pulsar un
   botón cada vez. Si molesta, guardarlo es un cambio pequeño.
2. **Solo con el cable.** Con otra entrada (el micrófono del Mac), oírte por los
   altavoces realimenta: el micrófono capta el altavoz y acopla. Es la misma regla
   que ya sigue el fondo (`acompanamiento_posible`). Si la entrada deja de ser el
   cable con el monitoreo encendido, se calla al momento y lo dice; vuelve solo
   cuando el cable vuelve. Coste si está mal: quien use una interfaz de audio que
   no sea el cable Rocksmith no puede oírse.
3. **Sin reverb.** Una reverb decente en Python, dentro de la llamada de salida,
   cuesta demasiado: un filtro peine de 30 ms es un IIR de 1.500 coeficientes por
   muestra. Mejor sin reverb que con una que da tirones.
4. **Tres sonidos fijos, sin perillas.** Ganancia, tono y puerta están dentro de
   cada sonido. Un panel de amplificador con perillas es otro proyecto: antes hay
   que saber si oírse sirve.
5. **El colchón es de un bloque de entrada (512 muestras, 10,7 ms).** La entrada y
   la salida son dos dispositivos con relojes distintos (el USB del cable y la
   salida del Mac), y nada los sincroniza. El colchón absorbe que la entrada llegue
   a golpes de 512 y la salida pida de 256 en 256. Si se queda vacío, suena
   silencio y se vuelve a cebar; si crece por encima de tres bloques (los relojes
   derivan), se tira lo viejo hasta volver al objetivo. Cada caso se cuenta.
6. **La llamada de salida asigna memoria (arrays pequeños de numpy).** La regla de
   «el callback no asigna» es de la CAPTURA, donde un retraso pierde muestras del
   análisis. En la salida, un retraso es un chasquido en lo que oyes y nada más.
7. **Tope de volumen y limitador.** El volumen va de 0 a 1 y empieza en 0,5; detrás
   de todo hay un recorte a ±1 para que una distorsión nunca salga por encima de la
   escala.

## Lo que no se sabe

- **La latencia total, que es lo que decide si sirve.** Suma la del cable (13,8 ms
  según la medición anotada en el código), el bloque de entrada (10,7 ms), el
  colchón (10,7 ms) y la de la salida del Mac (lo que diga CoreAudio, ~5–10 ms):
  unos **40 ms sobre el papel**. Rocksmith en Mac anda en los 20–40. Si se nota
  demasiado, lo primero es bajar el bloque de entrada a 256, que toca a todo el
  análisis y hay que medirlo.
- **Si los sonidos suenan bien.** Están hechos con números (ganancia, filtros),
  no con oído. Distorsión y Crunch son una saturación `tanh` con filtros antes y
  después; nadie los ha oído.
- **Cuántos chasquidos da la deriva de relojes.** Con 100 ppm de diferencia, un
  salto cada pocos minutos. No medido.

## Lo que sí está medido

El coste de la llamada de salida con la distorsión, en el M1 Pro y sin audio de
verdad (`tests/test_monitor.py` con un flujo falso, 4000 llamadas): **26 µs de
mediana, 59 µs en el percentil 99**, con un pico aislado de 2,7 ms. El
presupuesto de cada llamada son 5,3 ms (256 muestras a 48 kHz).

## Lo que hace falta del usuario

- Encender **Oírme** con el cable y auriculares, y decir si la latencia deja tocar.
- Decir si los tres sonidos valen, o cuál falta.
