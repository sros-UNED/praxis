# Linea base del sistema: 526 redacciones

Las **526 redacciones del FCE escritas por candidatos con el espanol (398) o el catalan
(128) como lengua materna**, de las tres particiones del corpus (440 de entrenamiento, 50
de validacion, 36 de prueba). Una llamada por redaccion, solo la etapa de correccion.

| | |
|---|---|
| Informe | `resultados/evaluacion_20261016_151738.json` |
| Commit evaluado | `926228b3`, sin cambios sin confirmar |
| Modelo | `gpt-4o-2024-08-06` |
| Temperatura de correccion | 0,0 |
| Llamadas correctas | 526 de 526 |
| Duracion | 60,8 min |
| Advertencias | ninguna |

Puntuado **solo sobre el ambito declarado** por `prompts/correction.txt` (gramatical,
ortografico, conectores). Las ediciones de puntuacion y mayusculas quedan fuera del
denominador porque el contrato de salida no puede expresarlas.

## Resultado principal

| Metrica | Valor |
|---|---|
| Precision | **0.761** |
| Exhaustividad | **0.473** |
| F0.5 | **0.679** |
| Aciertos | 4633 |
| Falsos positivos | 1451 |
| Errores no encontrados | 5168 |
| Techo de exhaustividad alcanzable | 0,848 |
| Exhaustividad sobre ese techo | 56% |

De cada diez errores que senala, entre siete y ocho son errores de verdad. Pero de cada
diez que el examinador anoto, encuentra menos de cinco.

## Por categoria del contrato

| Categoria | Errores anotados | Encontrados | Exhaustividad |
|---|---|---|---|
| gramatical | 8160 | 3346 | **0.410** |
| ortografico | 1486 | 1259 | **0.847** |
| conectores | 155 | 28 | **0.181** |
| **total** | **9801** | **4633** | **0.473** |

Tres observaciones:

1. **La ortografia va bien y lo gramatical no.** 0,85 frente a 0,41. Y no es un problema
   de volumen: lo gramatical son 8160 de los 9801 errores en
   ambito, el 83%.
2. **La tercera categoria del contrato casi no existe.** Los conectores son
   155 casos de 9801, el 1.6%,
   y ahi la exhaustividad es 0.181, la peor de las tres. El
   contrato dedica una de sus tres casillas a un fenomeno marginal en los textos reales.
3. **El techo no es la explicacion.** Con el techo en 0,848, el sistema alcanza el
   56% de lo alcanzable. Queda mucho margen que no es
   atribuible a las limitaciones del contrato.

## Donde falla exactamente

| Familia de error | Anotados | Encontrados | Exhaustividad |
|---|---|---|---|
| Ortografia | 1193 | 1001 | 0.839 |
| Forma verbal | 422 | 239 | 0.566 |
| Tiempo verbal | 613 | 342 | 0.558 |
| Orden de palabras | 341 | 176 | 0.516 |
| Adjetivo equivocado | 184 | 93 | 0.505 |
| Verbo equivocado | 775 | 315 | 0.406 |
| Preposicion equivocada | 789 | 319 | 0.404 |
| Nombre equivocado | 447 | 172 | 0.385 |
| Pronombre equivocado | 212 | 61 | 0.288 |
| Falta pronombre | 290 | 69 | 0.238 |
| Determinante equivocado | 87 | 19 | 0.218 |
| Falta preposicion | 324 | 69 | 0.213 |
| Falta determinante | 314 | 51 | 0.162 |
| Falta verbo | 174 | 19 | 0.109 |

El patron es nitido y se repite en todas las clases de palabra: **el sistema detecta lo
que *parece* mal y se le escapa lo que *esta* mal**. Una palabra mal escrita o un verbo mal
conjugado saltan a la vista. Pero `depends of` en lugar de `depends on` son palabras
inglesas perfectamente validas colocadas donde no tocan, y eso solo se ve entendiendo el
contexto. Son, exactamente, los errores que comete un hispanohablante por calco del
espanol: la poblacion para la que el sistema esta hecho.

El segundo agujero son las **omisiones**: falta un verbo 0,11, falta un determinante 0,16,
falta una preposicion 0,21. Sumadas son 1.526 errores anotados, de los que encuentra 276.

## Nivel CEFR

El sistema asigna **B2 a 411 redacciones y B1 a 115**; ningun otro nivel. El corpus FCE no
trae etiqueta CEFR de referencia, asi que no hay matriz de confusion posible; lo que si hay
es la nota del examinador de Cambridge para cada redaccion, de 0 a 5.

| Nivel asignado | n | Nota media del examinador | Mediana |
|---|---|---|---|
| B1 | 109 | 2,70 | 2,3 |
| B2 | 391 | 3,81 | 4,1 |

Tomada una redaccion etiquetada B2 y otra B1 al azar, la B2 tiene **mejor nota el 83,5% de
las veces** (AUC 0,835; el azar seria 0,500). La correlacion de Spearman entre la etiqueta
y la nota es 0,482.

**Esto corrige la impresion que daba la muestra de 15 redacciones**, donde se veian casos
sueltos escandalosos (un B2 con nota 1,3) y se concluyo que la etiqueta no valia. Con 526
la etiqueta ordena bien, aunque es gruesa: solo usa dos valores y no distingue dentro de
cada uno.

## Lo que la muestra de 15 hacia creer

| Metrica | 15 redacciones | 526 | Diferencia |
|---|---|---|---|
| Precision | 0,768 | 0,761 | -0,007 |
| Exhaustividad | 0,533 | 0,473 | **-0,060** |
| F0.5 | 0,706 | 0,679 | -0,027 |
| Exhaustividad gramatical | 0,429 | 0,410 | -0,019 |
| Exhaustividad ortografica | 0,857 | 0,847 | -0,010 |
| Exhaustividad en conectores | sin datos | 0,181 | — |

La muestra pequena acertaba en la forma del problema pero era **optimista en seis
centesimas de exhaustividad**, mas que cualquiera de las diferencias que se intentaron
medir con ella. Y dejaba sin medir la tercera categoria del contrato.

