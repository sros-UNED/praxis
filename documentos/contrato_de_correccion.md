# El contrato de correccion: que es, como funciona y que se le ha corregido

## Que se entiende aqui por contrato

El **contrato de salida** es el formulario que el sistema obliga a rellenar al
modelo. No es el texto de la instruccion, sino la **estructura de la respuesta**:
que campos hay, que puede ir en cada uno y cuantas filas se admiten.

En TeacherAI vive en `backend/prompts/correction.txt`. El modelo recibe ese
texto con la redaccion del alumno detras, en **una sola llamada**, y debe
devolver un JSON con esta forma:

```json
{
  "corrected_text": "...la redaccion entera reescrita...",
  "level": "B2",
  "level_explanation": "...",
  "errors_count": {"grammatical": 3, "orthographic": 1, "connectors": 0},
  "errors": [
    {"before": "...", "error": "...", "type": "...",
     "correction": "...", "description": "..."}
  ]
}
```

El contrato decide **que puede ver el sistema**, y esa es la afirmacion central
del trabajo: no es la capacidad del modelo la que fija el limite, sino el
formulario. Un error que no cabe en una ficha no llega nunca al alumno, aunque
el modelo lo haya detectado.

## El contrato de partida y sus cinco patologias

El contrato original tenia tres categorias de error y cuatro campos por ficha:
`error`, `type`, `correction` y `description`. Medido sobre las 526 redacciones
espanolas del FCE, encontraba **46,5 de cada 100 errores** con una precision de
76,3. Los cinco problemas, todos del formulario y ninguno del modelo:

1. **No decia que buscar.** Pedia «identifica errores» y acto seguido solo
   nombraba las tres categorias de SALIDA. Nunca decia que CLASES de error son
   tipicas de un hispanohablante.
2. **Las omisiones no caben.** El campo `error` debe contener «the incorrect
   text», y cuando falta una palabra no hay texto incorrecto que copiar. El
   modelo se callaba por falta de casilla, no por ignorancia.
3. **Una ficha podia tragarse varios errores.** Con un solo par
   `error`/`correction`, varios errores en la misma frase salian como una
   reescritura de la oracion entera.
4. **La ficha no tenia posicion.** Para saber donde estaba el error habia que
   buscar su texto en la redaccion. Si el fragmento aparecia dos veces no se
   sabia cual era; si el modelo parafraseaba, no se encontraba.
5. **El ejemplo del prompt mostraba dos errores** en una frase de dos lineas,
   mientras que una redaccion real trae unos 17.

## Las manipulaciones medidas

Cada una cambia **una sola cosa** del formulario, sin tocar el modelo, la
temperatura ni los datos. Todas se midieron sobre las mismas 150 redacciones,
con `gpt-4o-2024-08-06` a temperatura 0, contra el contrato original.

| | Que cambia | Efecto medido |
|---|---|---|
| **A1** Vocabulario | Nombra cinco familias de error tipicas del calco del espanol, con ejemplos inventados | Sustituciones 0,516 → **0,541** (p = 0,0001). Omisiones sin cambio |
| **A2** Expresabilidad | Permite citar el fragmento que rodea al hueco para expresar una omision | Omisiones 0,174 → **0,243** (p = 0,0003). Sustituciones sin cambio |
| **A3** Cantidad | Declara que un examen B2 trae unos 17 errores, entre 8 y 31 | Sube las dos: sustituciones 0,549 y omisiones 0,210, a costa de la precision (0,763 → 0,755) |
| **A5** Una fila por error | Exige una ficha por error y el fragmento mas corto posible | No declara mas (1.828 frente a 1.831) sino **mejor formados**: fragmentos de 2,18 palabras frente a 2,65 y 79 declaraciones no localizables frente a 133 |

**El resultado importante no es cual gana, sino que A1 y A2 son especificas**:
cada una mueve el grupo de errores al que apunta y no el otro, con el mismo
modelo y la misma temperatura. A1 nombra las omisiones con cuatro subcasos y
ejemplos, y aun asi no las mejora: decirle al modelo que busque algo no sirve si
el formulario no tiene donde apuntarlo. A3, que no cambia la estructura sino
solo el esfuerzo pedido, mueve las dos a la vez y paga precision, lo que
confirma que la especificidad de A1 y A2 no es un artefacto del metodo.

## Que se ha llevado al contrato de produccion

De las cuatro, se han incorporado **A1, A5 y el objetivo de A2**, mas un cambio
estructural que ninguna de ellas cubria. **A3 NO se ha incorporado**: es la
unica que empeora la precision, y en un tutor un error inventado cuesta mas que
uno no detectado.

### 1. Las cinco familias de error (A1)

El prompt nombra ahora explicitamente lo que debe buscar, con ejemplos
**inventados**, nunca copiados del corpus:

1. preposicion equivocada — *it depends **of** the weather*
2. palabra equivocada por parecido con el espanol — *I will **assist to** the meeting*
3. palabra que falta — *I am waiting **(for)** my friend*, *(**It**) is very important*
4. palabra que sobra — *I explained **him** the problem*
5. orden de palabras — *a car red*, *I like very much this city*

### 2. El campo `before`: la posicion, sin pedirle que cuente

Cada ficha lleva ahora un campo nuevo:

- **`before`**: las tres a seis palabras del alumno inmediatamente anteriores al
  error, copiadas literalmente **con sus faltas incluidas**.
- **`error`**: el fragmento erroneo, lo mas corto posible. **`null` cuando no
  hay nada mal sino que falta algo.**
- **`correction`**: el reemplazo, la palabra que falta, o cadena vacia si sobra.

El modelo **no calcula posiciones**: copia tres palabras. La posicion la calcula
el servidor en `teaching.tasks.locate_errors`, buscando `before + error` una
sola vez. Contar caracteres se le da mal a un modelo de lenguaje; copiar un
fragmento corto lo hace bien el 93-96% de las veces, segun lo medido en el
campo `error` de las tandas anteriores.

Esto resuelve de una vez las patologias 2, 3 y 4:

- una omision es un **span de longitud cero** situado exactamente en el hueco;
- el mismo error repetido se distingue porque **cada aparicion trae su ancla**;
- y el frontend ya no tiene que adivinar: recibe `start` y `end`.

### 3. Una fila por error (A5)

No es una mejora, es un **requisito de validez de la medida**: el corpus anota
un error minimo por anotacion, y si el sistema agrupa varios en una ficha, el
emparejador acredita uno y cuenta el resto como no encontrados. Se midio el
sesgo auditando los 381 errores en esa situacion: el recall real del contrato
original no era 0,466 sino **~0,506**.

## Lo que el contrato sigue sin poder expresar

**La puntuacion.** Son 1.680 de los 11.481 errores anotados, el 14,6%, y no hay
categoria donde ponerlos. Es una decision de diseno consciente: el contrato
declara tres tipos y la puntuacion no es ninguno. Mientras siga asi, esos
errores no se diagnostican ni se remedian, y las metricas no los cuentan en el
denominador porque no se puede penalizar al sistema por algo para lo que no
tiene casilla.

**Los conectores apenas existen.** Son 155 de los 9.801 errores en ambito, el
1,6%, y son ademas la categoria peor detectada (0,181). El contrato dedica una
de sus tres casillas a un fenomeno marginal en la escritura real de nivel B2,
mientras que la puntuacion, catorce veces mas frecuente, no tiene ninguna.
