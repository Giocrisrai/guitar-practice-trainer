# Etapa 4h — Los intentos se guardan en disco

> **Escrito por Claude sin conversación de diseño previa.** Las decisiones que
> podrían haber salido distintas van marcadas **DECISIÓN MÍA**. Ninguna está
> acordada.

## 1. Qué faltaba

La 4g listaba en el informe las veces anteriores que se terminó un ejercicio,
pero vivían en memoria: al cerrar el servidor se perdían, y «¿lo hago mejor que
la semana pasada?» no tenía respuesta.

## 2. Qué hace

- Con `--guardar-historial`, cada ejercicio de notas terminado se añade a
  `intentos.json`, al lado de `historial.json`, con su fecha.
- Al arrancar, la sesión de práctica lee ese archivo y el informe lista también
  los intentos de otros días: «14 dic — 5 de 8 a la primera, a 60 ppm».
- Sin la opción, todo sigue como en la 4g: en memoria y sin archivos.

## 3. Decisiones mías

1. **La misma opción que el historial**, no una nueva. Quien no pidió guardar no
   encuentra archivos nuevos en su carpeta.
2. **Un archivo aparte**, no una sección de `historial.json`: aquel tiene su
   formato, su versión y su recorte, y su lector aparta como roto lo que no
   entiende.
3. **Tope de 5000 intentos en disco** (`MAXIMO_EN_DISCO`) y 200 en memoria. Sin
   recorte por antigüedad. Ninguno de los dos números está pensado.
4. **Hora local, sin zona, al segundo.** Es para leerla; la pantalla enseña solo
   día y mes.
5. **Un archivo ilegible se aparta como `.roto`**, no se borra; un elemento
   suelto con mala forma se salta.
6. **No hay pantalla propia**: los intentos solo se ven en el informe del mismo
   ejercicio. Ni gráfica ni resumen por semanas.

## 4. Hilos

El intento se apunta en el hilo de análisis. Ahí solo se encola
(`EscritorDeIntentos.anotar`); escribe un hilo demonio propio, con temporal y
`os.replace`. Un fallo de disco se registra una vez y no mata el hilo. El archivo
se lee una vez, al construir la sesión de práctica.

## 5. Lo que no se puede afirmar desde aquí

- Se ha probado con archivos temporales, no arrancando el servidor real con
  `--guardar-historial`.
- Si el servidor muere sin pasar por su cierre, el último intento encolado puede
  no llegar al disco.
