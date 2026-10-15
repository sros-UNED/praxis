# Learning analytics en teacher.ai

Informe de progreso del alumno y exportación de datos para investigación (oct-2026).

## Qué ve el profesor
En **Stats** de cada curso:
- Columna **Progreso** con el veredicto de cada alumno (*Progresa / Estable / Retrocede / Datos insuficientes*); al pasar el ratón se ve la justificación con números.
- **Informe de progreso (PDF)** del curso: tabla por alumno ordenada por necesidad de atención + metodología.
- **Datos para investigación**: ZIP con CSV seudonimizados y `codebook.md` (variables, metodología, parámetros, limitaciones). «sin textos» omite todo el texto libre.

En **View Report** de cada alumno: resumen del veredicto e **Informe de progreso (PDF)** (indicadores, gráfica, textos, perfil de errores, reescrituras, primer y último texto, metodología).

## Regla del veredicto
Indicador: errores por cada 100 palabras (e100) en los textos originales (versión 1), no en las reescrituras ni en los ejercicios.
Con ≥ 3 textos se compara la media de los 2 primeros con la de los 2 últimos: bajada ≥ 20 % → Progresa; subida ≥ 20 % → Retrocede; si no, Estable. Con < 3 textos: Datos insuficientes.
Los parámetros están en `backend/services/analytics_service.py` (MIN_TEXTS, WINDOW, THRESHOLD, PERSISTENT_SHARE, SHORT_TEXT_WORDS) y el texto de la metodología (`METHODOLOGY`) se copia tal cual en los PDF y en el libro de códigos.

## API (solo profesor, solo sus cursos)
| Ruta | Devuelve |
|---|---|
| `GET /api/courses/<id>/progress` | Veredicto por alumno (JSON) |
| `GET /api/students/<id>/progress` | Progreso y textos de un alumno (JSON, sin texto libre) |
| `GET /api/courses/<id>/progress/export` | PDF de progreso del curso |
| `GET /api/students/<id>/progress/export` | PDF de progreso del alumno |
| `GET /api/courses/<id>/dataset/export[?texts=0]` | ZIP: students, texts, errors, answers, rewrites (.csv) + codebook.md |

## Datos que se guardan desde ahora
- `exercise_sessions.updated_at`, `essay_id` (original y reescrituras comparten valor), `attempt` (versión). Se añaden automáticamente al arrancar (migración sin pérdida de datos).
- La sesión se guarda con el curso de la matrícula más reciente del alumno.
- En `responses`: corrección completa (lista de errores), consigna de la redacción y hora de envío del texto.
- La corrección devuelve `word_count`, `error_count`, `errors_per_100_words` y `score` (antes el frontend los mostraba a 0).

## Seudonimización
`student_code` = "S" + 8 caracteres de SHA-256(sal:id). Sal: variable de entorno `ANALYTICS_SALT` (o, si no existe, `JWT_SECRET_KEY`). Conviene fijar `ANALYTICS_SALT` y no cambiarla, para que los códigos sean estables entre exportaciones.

## Ejemplos
`ejemplos/` contiene un PDF de curso, un PDF de alumno y un ZIP generados con **datos sintéticos**.
