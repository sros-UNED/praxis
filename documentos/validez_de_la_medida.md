# A5: el formato de la salida frente al formato del corpus

No es una mejora del sistema. Es una comprobacion de **validez de la medida**, y
va en la seccion de metodo.

## El problema

El corpus anota **un error minimo por anotacion**. El contrato de TeacherAI tiene
un campo `error` y uno `correction` por fila, de modo que cuando varios errores
caen en la misma frase el modelo escribe una reescritura de la oracion entera.
El emparejador acredita esa fila a UN error del examinador y cuenta los demas
como no encontrados. Si eso ocurre a menudo, todas las cifras estan rebajadas.

## Cuanto afecta

En el control, **381 errores anotados** caen dentro de una fila del sistema que
ya se habia gastado en otro error. Esos son los casos en disputa.

No todos estan realmente corregidos: una reescritura puede cubrir un error sin
arreglarlo. Se auditaron **120 al azar** preguntando, caso por caso, si la
sustitucion del sistema implementa la correccion del examinador para ese error
concreto. Resultado: **36 de 120, el 30%** (IC 95%: 22,5% a 38,7%).

Extrapolado a los 381: entre **86 y 148 errores** (punto medio 114) estaban
corregidos y no se acreditaron.

| | Aciertos | Recall |
|---|---|---|
| Como se media (una fila = un error) | 1.309 | 0,466 |
| Corrigiendo el sesgo de agrupamiento | ~1.423 | **~0,506** (IC 0,496-0,518) |
| Criterio laxo de solapamiento (sobrestima) | 1.671 | 0,594 |

El sesgo real es de unos **4 puntos de recall**, no de 13. La tercera fila se
descarta: acredita cualquier error que caiga dentro de una reescritura, la
arregle o no, y la auditoria muestra que el 70% no se arreglan.

## Que hace A5 en la practica

| | Control | A5 una fila |
|---|---|---|
| Errores declarados | 1.831 | 1.828 |
| Palabras por fragmento citado | 2,65 | **2,18** |
| Declaraciones no localizables en el texto | 133 | **79** |
| Falsos positivos | 405 | **353** |
| Precision | 0,763 | **0,793** |
| Recall | 0,466 | 0,480 |
| F0.5 | 0,677 | **0,702** |

A5 **no declara mas errores**: declara los mismos mejor formados. Fragmentos mas
cortos, un 41% menos de declaraciones imposibles de localizar y 52 falsos
positivos menos. Es la mejor precision y el mejor F0.5 de las cinco condiciones.

## Consecuencias

1. **El recall de la linea base esta infravalorado en unos 4 puntos.** Donde
   decia 0,473 sobre las 526 redacciones, la deteccion real ronda 0,51. Hay que
   reportar las dos cifras y explicar la diferencia.
2. **Pero la cifra de 1-a-1 sigue siendo la pedagogicamente valida.** Una fila
   que agrupa cuatro errores es UN elemento en la interfaz y genera UN ejercicio:
   el alumno no recibe cuatro correcciones, recibe una. El hueco entre 0,47 y
   0,51 es precisamente lo que el contrato le cuesta al alumno.
3. **Una reescritura que parece completa no lo es.** El 70% de los errores
   cubiertos por una reescritura siguen sin corregir despues de ella.

## Limitacion de este analisis

La auditoria de los 120 casos la hizo un modelo de lenguaje, no un docente. Da
una proporcion con intervalo de confianza, no una verdad. Antes de publicar la
cifra conviene que una persona revise una submuestra de 30 y se compruebe el
acuerdo.
