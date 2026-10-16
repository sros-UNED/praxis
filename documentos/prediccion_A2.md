# Prediccion para A2, escrita ANTES de ver el resultado

Fecha: 16/10/2026. La tanda de A2 esta en ejecucion mientras se escribe esto.
El informe de A2 aun no existe en `resultados/`.

## De donde sale la prediccion

A1 (nombrar las familias de error) nombra **explicitamente los dos grupos** en su
clausula: las sustituciones (preposicion equivocada, eleccion lexica, orden de
palabras, palabra sobrante) y las omisiones (falta preposicion, falta articulo,
falta pronombre sujeto, falta verbo), con ejemplos de cada una.

Resultado medido sobre 150 redacciones, mismas que el control:

| Grupo | Anotados | Control | A1 | Neto | p (McNemar) |
|---|---|---|---|---|---|
| Expresable (hay fragmento que citar) | 2.391 | 0,516 | 0,541 | +60 | 0,0001 |
| No expresable (omision) | 420 | 0,174 | 0,162 | -5 | 0,56 |

Misma clausula, misma llamada, mismo modelo. Nombrar una familia funciona
**solo cuando el contrato puede expresar el hallazgo**. En una omision el campo
`error` debe contener "the incorrect text" y no hay texto incorrecto que poner.

## Prediccion

A2 cambia exactamente eso: permite citar el fragmento que rodea al hueco. Si la
lectura anterior es correcta:

1. **Las omisiones suben.** Exhaustividad del grupo no expresable por encima de
   0,174; la prediccion puntual es **0,25-0,35**. Es la prediccion que decide.
2. **Las sustituciones NO suben.** El grupo expresable se queda en torno a 0,516
   (+/- el ruido). A2 no les da nada que no tuvieran.
3. **La precision global baja algo.** Abrir una forma nueva de declarar errores
   deberia producir mas declaraciones dudosas. Se espera entre 0,72 y 0,76,
   frente al 0,763 del control.
4. **El total de errores declarados sube**, porque se hacen decibles casos que
   antes no cabian en el formulario.

## Que pasa si falla

- Si las omisiones **no** suben, la expresabilidad no era el limite, y hay que
  buscar la causa en la deteccion y no en el contrato. La tesis del articulo se
  debilita y hay que decirlo.
- Si suben **tambien las sustituciones**, el efecto no es especifico y A2 esta
  actuando como un recordatorio generico de buscar mas, no como un cambio de
  expresabilidad. Habria que separar ambas cosas con una variante de control.
