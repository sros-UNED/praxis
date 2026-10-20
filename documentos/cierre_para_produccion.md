# Qué falta para poner TeacherAI en producción

Auditoría del repositorio a 19/10/2026, rama `praxis`, árbol limpio y publicado.
Cada punto dice qué pasa hoy, qué habría que hacer y cuánto cuesta. El orden es
de riesgo, no de dificultad.

---

## A. Bloqueantes: desplegar hoy saldría mal

### A1. El `docker-compose.yml` no despliega este código

Apunta a dos imágenes publicadas en Docker Hub por un tercero:

```
image: linhdpostdata/tfg_septiembre_2025-main-backend:latest
image: linhdpostdata/tfg_septiembre_2025-main-frontend:latest
```

Son las del proyecto original de septiembre de 2025. Levantar ese compose pone
en producción **otro código**: sin el contrato con ancla, sin la puerta del 75 %
calculada en el servidor, sin el proveedor vLLM. Y con la etiqueta `:latest`, que
además cambia bajo los pies sin avisar.

El repositorio ya tiene `backend/Dockerfile` (python:3.12-slim) y
`frontend/Dockerfile` (node:20-alpine), que son los correctos y no se usan.

**Qué hacer:** cambiar las dos entradas a `build: ./backend` y `build:
./frontend`, o publicar imágenes propias con una etiqueta de versión. Media hora.
Es el punto más grave de toda la lista.

### A2. Ninguna dependencia tiene versión fijada

`backend/requirements.txt` son diez nombres sueltos: `flask`, `openai`,
`SQLAlchemy`, `PyJWT`… Un `pip install` dentro de seis meses traerá versiones
mayores nuevas y el backend puede dejar de arrancar sin que nadie haya tocado una
línea. El entorno que funciona hoy tiene openai 3.16.2, SQLAlchemy y pydantic en
versiones concretas, y esa información no está escrita en ninguna parte.

**Qué hacer:** `pip freeze` del venv que funciona, fijar al menos la versión
mayor y menor de cada paquete, y commitear. Quince minutos, y evita un día
perdido más adelante.

### A3. Sin límite de uso ni tope de gasto

No hay rate limiting en ningún endpoint. Cada corrección es una llamada de pago,
y un alumno —o un bucle mal escrito en el frontend— puede encadenar cientos sin
que nada lo impida. Con sesenta alumnos y la API comercial esto es una factura
sin techo.

**Qué hacer:** un límite por usuario y hora en los cuatro endpoints de IA (por
ejemplo 20 correcciones/hora, 60/día), más un contador de llamadas por usuario en
la base de datos para poder ver el gasto. Flask-Limiter lo resuelve en una tarde;
un contador propio en media. Si se usa el servidor propio de la universidad el
riesgo económico desaparece, pero sigue el de saturar la GPU.

### A4. Sin migraciones de base de datos

Las tablas se crean con `create_all(checkfirst=True)` y las columnas añadidas
después se parchean a mano en `models/database.py`. Funciona, pero cada cambio
futuro de esquema es una intervención manual que no deja rastro y que no se puede
deshacer.

**Qué hacer:** introducir Alembic antes de tocar más el esquema —y en el punto
B1 hay que tocarlo—. Media jornada, y a partir de ahí los cambios son
reproducibles.

### A5. Detalles de configuración

- **CORS** por defecto es `*`. En producción debe ser la lista de orígenes reales.
- **No hay healthcheck.** Un `GET /api/health` que compruebe base de datos y
  proveedor de modelo permite que Apache, Docker o un monitor sepan si el
  servicio está vivo. Veinte minutos.
- **El log no rota.** `logging.basicConfig` escribe a `backend.log` en el
  directorio del código y crece sin límite. Un `RotatingFileHandler` y moverlo
  fuera del árbol de la aplicación.
- **Token de 24 horas** sin refresco ni revocación. Aceptable para un aula; hay
  que saberlo.

### A6. Restos de otro proyecto dentro del repositorio

Están **trackeados en git**: `image_detection/`, `resumen.txt` y un modelo de
reconocimiento facial de 688 KB
(`ds_model_vggface_detector_opencv_aligned_normalization_base_expand_0.pkl`).
No los usa nada de esta aplicación. El `.git` pesa 92 MB.

**Qué hacer:** `git rm` de los tres. Si además se quiere adelgazar el histórico,
es una reescritura con `filter-repo` que conviene hacer antes de que haya más
gente clonando. Diez minutos lo primero.

---

## B. Para poder medir la eficacia

Esta es la parte que condiciona el estudio de aula, y hay un problema de fondo.

### B1. El dato que importa no está en columnas, está en un blob

El texto de la redacción, los errores que el sistema detecta y el nivel CEFR
estimado **no tienen columnas propias**. Viven dentro de `exercise_sessions.
responses`, un campo de texto con un JSON que rellena el frontend y que el
modelo de datos marca literalmente como *deprecated*. El backend no valida su
contenido.

Las consecuencias son tres, y la tercera es la seria:

1. Las métricas de progreso (palabras, errores, errores por cada cien palabras)
   **se recalculan en cada consulta** parseando ese JSON. No se guardan.
2. Si el frontend cambia el nombre de una clave, los datos antiguos dejan de ser
   legibles. No hay versión de esquema que avise.
3. Cuando una clave falta, la métrica sale nula y **el informe del profesor
   muestra un hueco en silencio**, sin distinguir «no hubo errores» de «no se
   pudo leer el dato».

**Qué hacer:** normalizar. Dos tablas nuevas:

- `essays`: identificador, sesión, alumno, intento, texto original, texto
  corregido, nivel estimado, recuento de palabras, fecha.
- `detected_errors`: sesión, posición de inicio y fin, fragmento, corrección,
  etiqueta del sistema, **clase de error** (palabra equivocada, falta, sobra,
  flexión, ortografía, orden) y si se llegó a generar un ejercicio sobre ella.

Con eso la analítica pasa a ser una consulta SQL en vez de un parseo, el informe
del profesor deja de depender del frontend, y se puede calcular el reparto de
ejercicios corregido por clase. Es la tarea de más valor de toda la lista: una
jornada larga, incluida la migración de los datos que ya existan.

### B2. No se registra qué se ejercitó

El sistema genera tres tareas por sesión, pero no queda constancia de **qué
clases de error atacaba cada una**. Sin ese dato no se puede comparar la mejora
en las clases practicadas frente a las no practicadas, que es el contraste que
separa el efecto de la herramienta del simple paso del tiempo.

**Qué hacer:** una columna `target_class` en los ejercicios generados, rellenada
a partir del error que los originó. Dos horas, y se apoya en B1.

### B3. No se guarda con qué se corrigió

Ni el modelo, ni el proveedor, ni la versión del prompt, ni el commit. Dentro de
seis meses, mirando una redacción de hoy, no habrá forma de saber si la corrigió
GPT-4o o el Llama del servidor propio, ni con qué contrato. Para un estudio que
dura un trimestre y en el que puede cambiarse de proveedor a mitad, esto
invalidaría la comparación.

**Qué hacer:** cuatro columnas en la tabla de sesiones —`model`, `provider`,
`prompt_version`, `app_commit`— rellenadas por el backend. Una hora. Es lo más
barato de toda la lista y lo que más se agradece después.

### B4. No hay exportación de datos

Todo sale en PDF. Para analizar sesenta alumnos hace falta una tabla.

**Qué hacer:** un endpoint de exportación a CSV, solo para profesores,
seudonimizado —la función `pseudonym()` ya existe en `analytics_service`— con una
fila por redacción y otra por error. Media jornada.

### B5. Dosis más fina

Hoy se puede saber cuántas sesiones hizo un alumno y si acertó cada ejercicio.
No se sabe cuánto tiempo dedicó ni cuántos intentos hizo. Para relacionar uso con
mejora, el tiempo es mejor medida que el recuento de sesiones.

**Qué hacer:** marcas de tiempo de inicio y fin de sesión, y un contador de
intentos por ejercicio. Dos horas.

---

## C. Lo que ya está bien

Conviene decirlo, para no rehacerlo:

- **Autenticación y roles** funcionan y están probados; el `JWT_SECRET_KEY` es
  obligatorio y la aplicación se niega a arrancar sin él, que es lo correcto.
- **El reparto modelo/servidor** está resuelto en las dos etapas críticas: el
  modelo copia el ancla y el servidor calcula las posiciones; el modelo juzga
  cada respuesta y el servidor cuenta la puerta del 75 %.
- **Proveedor configurable** por variable de entorno, con el servidor propio
  (vLLM) ya soportado, que es lo que permite trabajar con menores sin que los
  textos salgan de la red de la universidad.
- **44 pruebas automáticas** (35 del backend, 9 del arnés) que pasan y que cubren
  los fallos que ya nos costaron caros.
- **Despliegue con Apache** documentado y con fichero de configuración.
- **Temperatura por tarea**, con el diagnóstico y la calificación a 0.

---

## Orden sugerido

| Paso | Tareas | Esfuerzo |
|---|---|---|
| 1 | A1, A2, A6 — que lo que se despliegue sea este código y sea reproducible | Una mañana |
| 2 | B3, A5 — trazabilidad y los detalles de configuración | Una mañana |
| 3 | A4 + B1 + B2 — migraciones y normalizar los datos | Dos jornadas |
| 4 | A3, B4, B5 — límites de uso, exportación y dosis | Una jornada |

Los pasos 1 y 2 son requisito para poner la aplicación delante de alumnos. El 3
es requisito para que el estudio de eficacia se pueda analizar. El 4 se puede
hacer con el curso ya empezado.
