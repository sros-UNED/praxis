# Plan experimental del articulo 1

## La afirmacion que hay que sostener

> **El contrato de salida, y no la capacidad del modelo, determina que puede
> diagnosticar y remediar un tutor basado en un modelo de lenguaje.**

Un contrato es el formulario que el sistema obliga al modelo a rellenar. El de
TeacherAI (`prompts/correction.txt`) tiene tres casillas de tipo de error
—gramatical, ortografico, conectores— y cuatro campos por error. No hay casilla
para la puntuacion ni campo para la posicion.

Todo el experimento consiste en **cambiar el formulario sin tocar el modelo** y
medir que cambia. Mismo `gpt-4o-2024-08-06`, mismos datos, misma temperatura,
misma muestra. Si lo detectable cambia, la afirmacion queda demostrada.

La afirmacion tiene dos mitades, y el plan tiene por tanto dos bloques:

- **Bloque A — el contrato decide que se puede DIAGNOSTICAR.**
- **Bloque B — el contrato decide que se puede REMEDIAR.**

---

## Lo ya hecho

| | Objetivo | Resultado | Coste gastado |
|---|---|---|---|
| **0.1** Arnes de evaluacion | Poder medir sin tocar produccion | Modulo `evaluacion/`, 2 pruebas propias | 0 € |
| **0.2** Ruido y temperatura | Saber si el instrumento mide o inventa | A 0,8 el 27% de los aciertos cambian entre dos ejecuciones iguales; a 0 solo el 8%. La etiqueta de nivel pasa de cambiar en 5 de 15 redacciones a 1 de 15 | 60 llamadas, ~1 € |
| **0.3** Linea base | Condicion de control del experimento | 526 redacciones: P=0,761 R=0,473 F0,5=0,679. Ortografia 0,85, gramatical 0,41, conectores 0,18 | 526 llamadas, 61 min, ~5 € |

**0.3 es la condicion de control.** Todas las manipulaciones se comparan contra
ella, sobre las mismas redacciones.

---

## Bloque A — el contrato decide que se puede diagnosticar

Cuatro manipulaciones, **una por cada cosa que un contrato puede fijar**. Se
ejecutan de una en una, sobre las mismas 150 redacciones (subconjunto exacto de
las 526, comprobado), a temperatura 0.

| | Que cambia del contrato | Pregunta que responde | Llamadas | Tiempo | Coste |
|---|---|---|---|---|---|
| **A1** | **Vocabulario**: se le nombran las familias de error que se le escapan | ¿Basta con nombrar lo que debe buscar? | 150 | 25 min | 1,5 € |
| **A2** | **Expresabilidad**: se le permite citar las dos palabras entre las que falta algo | ¿El sistema no ve las omisiones, o no puede escribirlas? | 150 | 25 min | 1,5 € |
| **A3** | **Cantidad esperada**: se le dice cuantos errores suele haber | ¿Se esta anclando en el ejemplo de dos errores del prompt? | 150 | 25 min | 1,5 € |
| **A4** | **Estructura**: un contrato pasa a ser dos, una pasada para forma y otra para lexico | ¿El limite es el contrato unico, que obliga a mirarlo todo a la vez? | 300 | 50 min | 3 € |
| | | **Bloque A** | **750** | **~2 h** | **~7,5 €** |

Lo que produce para el articulo: una tabla de cinco filas (control + cuatro
manipulaciones) con exhaustividad por familia de error, y la figura de puntos
ciegos repetida bajo cada contrato.

**El resultado interesante no es cual gana.** Es que cada manipulacion recupera
una familia distinta de errores, lo que demuestra que el limite estaba en el
formulario. Si ninguna moviera nada, la afirmacion del articulo seria falsa y
habria que decirlo.

---

## Bloque B — el contrato decide que se puede remediar

Esta es la contribucion que nadie ha publicado. El bucle solo puede ejercitar
los errores que entraron en el perfil, asi que el 0,473 de la linea base **es el
techo de cobertura de la remediacion**, no una nota del corrector.

| | Objetivo | Llamadas | Tiempo | Coste |
|---|---|---|---|---|
| **B0** | Prueba de 5 redacciones: comprobar que las tres etapas encadenan en real (nunca lo han hecho) y leer cinco ejercicios con ojos de docente | 15 | 3 min | 0,2 € |
| **B1** | **Alineacion**: de los ejercicios generados, cuantos atacan un error que el alumno cometio de verdad, y cuantos uno que el sistema habia diagnosticado | 450 | 50 min | 5 € |
| **B2** | **Puerta del 75%**: si la decision de dejar pasar o repetir es coherente con los aciertos del alumno | *(incluido en B1)* | — | — |
| | | **Bloque B** | **465** | **~1 h** | **~5 €** |

Lo que produce: la metrica original del articulo, con el cruce que sostiene la
contribucion —**que proporcion de los ejercicios ataca un error realmente
diagnosticado**— y el sesgo de lo que se ejercita frente a lo que el alumno
necesita.

**Limite que hay que declarar y no disimular:** no se mide ganancia de
aprendizaje. El FCE no trae un segundo borrador del mismo candidato tras recibir
la correccion, asi que la reescritura del bucle no se puede evaluar contra nada.

---

## Total pendiente

| | Llamadas | Tiempo de maquina | Coste |
|---|---|---|---|
| Bloque A | 750 | ~2 h | ~7,5 € |
| Bloque B | 465 | ~1 h | ~5 € |
| **Total** | **1.215** | **~3 h** | **~13 €** |

Tres horas de ordenador y trece euros para tener el articulo medido entero.

---

## Orden de ejecucion

1. **A1** (ya programada) — es la mas barata y la que mejor pintaba.
2. **A2** (ya programada).
3. **A3** y **A4** — hay que programarlas; se escriben mientras corren las anteriores.
4. **B0**, prueba de cinco, y lectura conjunta de los ejercicios.
5. **B1**.
6. Redaccion, empezando por la seccion de diseno de evaluacion.

Regla de trabajo que ya nos ha evitado un disgusto: **antes de cada tanda larga,
la misma orden con `--n 3` en modo real.** El modo en seco no vale como
comprobacion previa porque recorre un camino distinto.

Y la segunda regla: **las predicciones se escriben antes de medir**. Es lo que
luego se cuenta en el articulo como metodo, y es lo que impide contar como
hallazgo lo que fue una sorpresa.
