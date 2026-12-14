# Etapa 4b — Entrenamiento de oído: tocar lo que suena sin verlo escrito

> **Escrito por Claude sin conversación de diseño previa**, igual que la 4a: se
> pidió seguir mejorando el proyecto sin más indicación. Las decisiones que
> podrían haber salido distintas van marcadas **DECISIÓN MÍA**. Ninguna está
> acordada.

## 1. Por qué esta y no otra

De la antigua etapa 4 quedaban tres proyectos: grabación de audio, entrenamiento
de oído y efectos. **DECISIÓN MÍA: el oído va primero.** La grabación arrastra una
decisión de privacidad que es del usuario; los efectos no los pide nada de lo
construido. El oído, en cambio, tenía un defecto abierto.

**El defecto.** El README decía que el ejercicio de intervalos era «entrenamiento
de oído» porque hace sonar la nota de referencia. Pero la pantalla escribía a la
vez la nota que había que tocar —en grande, y otra vez en el rótulo del mástil—.
Con la respuesta escrita, el ejercicio se resuelve leyendo: la referencia suena y
nadie necesita escucharla.

## 2. Qué hace

- **Un ejercicio puede ser «de oído»** (`Ejercicio.de_oido`). Lo decide el
  generador. La pantalla entonces calla el nombre de la nota y el rótulo del
  mástil, y enseña un «?».
- **El ejercicio de intervalos pasa a ser de oído.** Suena la nota de partida, el
  título dice el intervalo, y la nota objetivo no se escribe.
- **Familia nueva, «eco»**: suena una nota y la buscas en el mástil. Es el paso
  anterior al intervalo, y lo que este programa puede corregir y una aplicación
  de botones no: se contesta tocando.
- **«Volver a oír»** (`POST /api/ejercicios/referencia`). La referencia dura seis
  décimas y antes sonaba una sola vez.
- **El fallo da una pista, no la respuesta**: «Sonó F3: la que buscas es más
  grave». Al acertar, la pantalla dice cuál era.
- **Sin salida de audio, la nota se escribe y se avisa** (`referencia_disponible`
  en el estado). Callar una nota que nadie ha oído sería una adivinanza.

## 3. Decisiones mías

1. **El intervalo cambia de comportamiento sin interruptor.** Quien lo usaba
   leyendo la nota deja de verla. No hay casilla «mostrar la nota» porque con ella
   marcada el ejercicio es el de lectura, que ya existe.
2. **La pista dice el sentido** (más aguda / más grave). Sin ella, buscar una nota
   es tantear a ciegas; con ella se parece a lo que diría un profesor al lado. Si
   regala demasiado, es una línea.
3. **Se dice el nombre de lo que el alumno tocó.** El afinador ya lo enseña.
4. **La octava cuenta.** El evaluador compara la nota exacta, como en el resto de
   ejercicios; un Mi una octava abajo es un fallo, con su pista.
5. **La ayuda sigue existiendo y escribe la nota**, a los cinco fallos como
   siempre, pero por tiempo espera 30 s en vez de 12
   (`SEGUNDOS_PARA_AYUDA_DE_OIDO`). **No está calibrado.** Acertar con la ayuda
   puesta no cuenta como «a la primera», que es la cifra del informe.
6. **El eco parte de los trastes 0 a 5**, no 0 a 12 como la lectura. No está
   medido.
7. **El eco no se ofrece en el carril** (`sin_carril`): ahí las notas vienen
   escritas. El intervalo se sigue ofreciendo, como antes.
8. **No hay ejercicio de «reconocer» pulsando botones** (oír dos notas y decir el
   intervalo). Es lo que hace cualquier aplicación; aquí se contesta con la
   guitarra. Si se echa de menos, es un ejercicio aparte.
9. **El historial no guarda los ejercicios de oído.** La 4a guarda pasadas del
   carril; estos ejercicios no pasan por él.

## 4. Lo que no se puede afirmar desde aquí

- **Nadie lo ha oído.** El entorno de desarrollo no abre audio. Las pruebas
  comprueban que se escribe el tono de la frecuencia correcta en la salida, no
  que se distinga bien por unos altavoces de portátil —las notas graves de la
  sexta cuerda son las dudosas—.
- Que seis décimas de tono basten para retener la nota.
- Que la pista de sentido ayude sin regalar. Ese juicio es de quien enseña.

## 5. Pruebas

Núcleo y servidor: el eco hace sonar la misma nota que pide; volver a oír repite
la referencia y no desarma el «ya sonó»; sin nada que repetir contesta que no y no
falla; el estado dice si hay referencia; un ejercicio de oído sin referencias se
rechaza al construirlo. Interfaz: la nota no aparece en ningún sitio mientras va a
ciegas; aparece con la ayuda y sin sonido; el fallo no la nombra; el carril no
ofrece el eco.
