# Comparativa antes / despues del refactor del backend

> **Aviso: estas cifras no son publicables y no deben usarse como resultado.**
>
> Se conservan como registro de trabajo, por tres motivos que las invalidan:
>
> 1. La columna «antes» procede de codigo que ya no existe (anterior al refactor
>    del 15/10/2026); no se puede volver a ejecutar ni, por tanto, verificar.
> 2. Las dos tandas se midieron a temperatura 0,8, donde el ruido entre dos
>    ejecuciones identicas es de 29 aciertos —27% de los detectados—. Todas las
>    diferencias de esta tabla caen dentro de ese ruido. Ver
>    `estabilidad_temperatura.md`.
> 3. Son 15 redacciones. La linea base del trabajo se mide sobre las 526
>    redacciones espanolas del FCE.

Misma muestra: las **mismas 15 redacciones** del FCE con L1 espanol o catalan, split `dev`,
semilla 42. Mismo modelo (`gpt-4o-2024-08-06`) y misma temperatura (0.8). Solo cambia el
camino de codigo: antes del refactor del 15/10/2026 y despues (`commit f7bd9a52`).

Puntuado **solo sobre el ambito declarado** por `prompts/correction.txt`: gramatical,
ortografico y conectores. Las ediciones de puntuacion y mayusculas (codigos MP, RP y UP)
quedan fuera del denominador porque el contrato del sistema no puede expresarlas.

## Deteccion de errores (criterio laxo, micro)

| Metrica | Antes (26 sep) | Despues (16 oct) | Cambio |
|---|---|---|---|
| Precision | 0.732 | 0.712 | -0.020 |
| Exhaustividad | 0.433 | 0.507 | **+0.074** |
| F0.5 | 0.643 | 0.659 | +0.016 |
| Exhaustividad sobre el techo alcanzable (0.831) | 52% | 61% | +9 pp |

## Recuentos

| | Antes | Despues |
|---|---|---|
| Ediciones de oro dentro de ambito | 215 | 215 |
| Errores declarados por el sistema | 133 | 166 |
| Aciertos dentro de ambito | 93 | 109 |
| Aciertos sobre ediciones fuera de ambito | 6 | 13 |

## Formato de la respuesta del modelo

| | Antes | Despues |
|---|---|---|
| JSON valido tal cual lo devolvio el modelo | 1 de 15 | **15 de 15** |
| Hubo que rescatarlo | 14 de 15 | 0 |
| Reintentos del cliente | n/d | 0 |
| Segundos por llamada | 6,16 | 6,06 |

## Nivel CEFR asignado a las mismas 15 redacciones

| | Antes | Despues |
|---|---|---|
| B1 | 12 | 2 |
| B2 | 3 | 13 |

## Errores declarados por tipo

| Tipo | Antes | Despues |
|---|---|---|
| grammatical | 65 | 99 |
| orthographic | 50 | 50 |
| connectors | 17 | 16 |
