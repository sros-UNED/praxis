# Praxis 
 
# Despliegue
## Backend
  
  Activar entorno virtual:
  ```
  python -m venv .venv
  .venv/Scripts/Activate.ps1
  python -m pip install --upgrade pip setuptools wheel
  ```
  Instalar requerimientos
  ```
  cd backend
  pip install -r requirements.txt
  ```
  Incluir en el directorio backend el archivo .env con la clave de OpenAI
  ```
  OPENAI_API_KEY=your_secret_key_here
  ```
  Levantar el backend
  ```
  python hello.py
  ```

## Base de datos y migraciones

El esquema lo gestiona Alembic. **Tras cada `git pull` que traiga migraciones, y
antes de arrancar:**

```
cd backend
alembic upgrade head
```

Si no se hace, la aplicación **se niega a arrancar** y dice en qué revisión está
la base y cuál espera el código. Es deliberado: servir con un esquema viejo
parece funcionar hasta que alguien toca la columna que falta, y para entonces hay
un alumno delante.

Una base nueva (primer arranque, o los tests) la crea la propia aplicación y
queda sellada en la revisión actual, así que ahí no hace falta hacer nada.

Para cambiar el esquema: tocar los modelos en `models/database.py` y después

```
alembic revision --autogenerate -m "lo que cambia, en una linea"
```

revisando SIEMPRE el fichero generado antes de aplicarlo —el autogenerado acierta
con las columnas pero no siempre con los tipos ni con los índices—. Las
migraciones de datos, como el relleno de matrículas que faltaban, se escriben a
mano con `alembic revision -m "..."` y en SQL, no con los modelos: una migración
tiene que seguir funcionando dentro de un año, cuando los modelos hayan cambiado.

La URL de la base sale de `models.database.DATABASE_URL` —la misma que usa la
aplicación, respetando `DATABASE_URL` del entorno—, así que no hay que
configurarla en `alembic.ini`. Para migrar otra base puntualmente:
`alembic -x url=sqlite:////ruta/otra.db upgrade head`.

Variables relacionadas: `DATABASE_URL` (por defecto SQLite en
`backend/instance/`) y `SEED_DEMO_COURSE`, que crea un «Curso Demo» al arrancar
y conviene poner a `false` en producción para que no aparezca un curso que nadie
ha creado en el panel del profesor.

## Despliegue

```
docker compose -f compose_praxis.yml up --build
```

La `-f` no es opcional: el nombre no es el que Docker busca por su cuenta, y se
llama así para no confundirlo con el `docker-compose.yml` heredado, que despliega
imágenes de terceros con el código de septiembre de 2025.

El arranque del contenedor aplica las migraciones pendientes y solo después
levanta gunicorn. Se hace ahí y no dentro de la aplicación porque gunicorn
arranca cuatro workers y cuatro procesos no deben tocar el esquema a la vez. Si
una migración falla, el contenedor muere: es preferible a servir sobre un esquema
a medio migrar.

Las versiones de las dependencias directas están fijadas en
`backend/requirements.txt`; `backend/requirements.lock.txt` guarda el entorno
completo para reproducirlo si algo se rompe.

## Operación

`GET /api/health` comprueba que la base responde y en qué revisión de esquema
está, sin pedir token: es la que usa el healthcheck del compose, que así no da
por bueno un contenedor que arranca y no sirve. Devuelve `200` si todo va,
`503` si la base no responde o si el esquema está por detrás de las migraciones.
Distingue los tres casos a propósito —la base falla, el esquema está viejo, no
se sabe en qué revisión está— porque no son lo mismo y el log que hay que mirar
es distinto en cada uno.

El registro va a la salida estándar, que es lo que corresponde en un contenedor:
de la rotación se encarga Docker y por eso el compose fija `max-size`. Fuera de
un contenedor, `LOG_FILE` pide un fichero con rotación propia. En ninguno de los
dos casos se registra el texto del alumno: una redacción es un dato personal y
un log no es sitio para guardarla. De cada llamada al modelo se registra cuánto
costó, no qué decía.

`CORS_ORIGINS` ya no vale `*` por defecto, sino el frontend local. El comodín
sigue siendo posible, pero hay que pedirlo y queda avisado en el log.

## Límite de uso y gasto del modelo

Cada corrección es una llamada a un modelo de lenguaje y se paga. Sin límite, un
reintento en bucle o una pestaña olvidada pueden gastar en una tarde lo previsto
para un trimestre, así que las seis rutas que llaman al modelo están limitadas.

Hay dos límites y no son lo mismo:

- El **diario** (`LLM_LIMIT_PER_DAY`, 60 por defecto) se cuenta sobre la tabla
  `llm_usage`, que es la misma para todos los procesos, de modo que es exacto.
  Es el que protege el gasto.
- El **horario** (`LLM_LIMIT_PER_HOUR`, 30) lo lleva Flask-Limiter y vive en la
  memoria de cada worker de gunicorn, que arranca cuatro: el límite efectivo es
  hasta cuatro veces el configurado. Sirve para cortar ráfagas, que es para lo
  que está. Para que sea exacto hay que apuntar `RATELIMIT_STORAGE_URI` a un
  Redis compartido.

Los dos se cuentan **por usuario y no por IP**: en un aula los sesenta alumnos
salen por la misma IP del centro y un límite por IP los dejaría sin servicio a
los diez minutos. Al pasarse se responde `429`. `LLM_LIMIT_ENABLED=false` lo
desactiva entero.

La tabla `llm_usage` guarda una fila por llamada con la ruta, el proveedor, el
modelo, los tokens y lo que tardó —ningún texto del alumno— y es la que permite
responder a «cuánto cuesta un grupo de 60 en un trimestre» con un dato en vez de
con una estimación. `services.uso_service.resumen_de_gasto(db)` lo resume.

## El informe del alumno para el profesor

Al pulsar sobre un alumno, el profesor ve un informe de cinco paneles dibujado
en el servidor, sus redacciones con los errores subrayados y un botón para
llevárselo en PDF.

    GET /api/students/<id>/dashboard        las cifras en JSON
    GET /api/students/<id>/dashboard.png    el mismo informe dibujado
    GET /api/students/<id>/report.pdf       el informe y las redacciones enteras
    GET /api/students/<id>/essays           las redacciones con sus errores

Las cuatro aceptan `?min_alumnos=N` (entre 2 y 200, por defecto 10) y las cuatro
exigen que quien pregunta sea profesor del alumno.

El dibujo se hace en el servidor con matplotlib —de ahí la dependencia— para que
la pantalla y el PDF no puedan decir cosas distintas. Si matplotlib no está
instalado, `dashboard.png` y `report.pdf` responden 503 con un mensaje claro y el
resto del sistema sigue funcionando.

Qué se dibuja y por qué:

1. **Mejora por tipo de error.** El eje del informe. Compara la primera mitad de
   las redacciones del alumno con la segunda, por cada clase de error. No es un
   corte en una fecha fija: así un alumno que entregó mucho en octubre y poco en
   noviembre no sale penalizado por el calendario.
2. **Reparto de los ejercicios que ha recibido.** Para poder ver si lo que el
   sistema le manda practicar tiene algo que ver con lo que falla.
3. **Contexto: errores por cada 100 palabras, con la longitud de cada
   redacción.** Las dos cosas van siempre juntas y a propósito: una tasa que baja
   mientras el texto encoge no es una mejora, es un alumno escribiendo menos.
   El e100 es contexto, no el eje.
4. **Su posición en la clase**, como nube de puntos sin nombres.
5. **Su evolución frente a la mediana de la clase.**

Los paneles 4 y 5 solo se dibujan si el grupo llega al mínimo de alumnos que
elige el profesor y si el alumno tiene al menos tres redacciones; si no, el panel
aparece con un marco y la razón escrita dentro, no en blanco.

**No hay fiabilidad por clase de error en el informe.** Es una decisión
deliberada. Lo que sí hay que saber al leerlo: la corrección automática detecta
en torno a nueve de cada diez faltas de ortografía, pero menos de la mitad de los
errores de gramática y menos de la cuarta parte de los de conectores. Un panel
que baja puede ser un alumno que mejora o un detector que se despista. Por eso
las redacciones están ahí al lado, para leerlas.

No se guarda ningún PNG ni ningún PDF: se generan al pedirlos, a partir de
`essays`, `detected_errors` y `session_exercises`. No hay instantáneas que
mantener sincronizadas ni que puedan quedarse viejas.

## Lo que ve el alumno de su propio progreso

    GET /api/me/progress

Sin identificador en la ruta, a propósito: cada uno ve el suyo. Una ruta
`/students/<id>/...` habría que proteger contra que un alumno pusiera el número
de otro, y la forma de no equivocarse en esa comprobación es no tener que
hacerla.

No es el informe del profesor recortado. Son dos lectores con necesidades
opuestas: el profesor necesita saber en quién fijarse de treinta, y el alumno
qué hacer mañana. De ahí tres diferencias:

- **El eje es su propia mejora, no su nivel.** Compararlo con su yo de
  septiembre premia el esfuerzo; compararlo con el mejor de la clase premia el
  punto de partida, que no eligió.
- **Hay una racha**, que no existe en el informe del profesor. Mide constancia y
  no resultado, y es lo único que puede subir un alumno que escribe mal.
- **La comparación con la clase va por cuánto ha mejorado cada uno**, en puntos
  sin nombre, sin orden y sin puestos.

**Por qué no hay un podio.** Se planteó, como medida de enganche, y se descartó
con motivo. Un ranking por errores por 100 palabras ordenaría a los alumnos por
cuántos de sus errores sabe ver el sistema —nueve de cada diez faltas de
ortografía, menos de la mitad de las de gramática— y no por lo bien que
escriben. Peor aún: el e100 es una tasa, así que se sube escribiendo menos y más
simple, justo lo contrario de lo que se busca. Y una competición introducida a
la vez que la herramienta impide saber después si la mejora vino de la
retroalimentación o del podio. Hay una prueba que comprueba que la comparación
no lleva puestos ni nombres; si alguna vez se ordenan y se numeran, deja de ser
esto.

**La racha** (`services/racha.py`) cuenta semanas, de lunes a domingo. Una semana
cuenta si el alumno entregó una redacción o si respondió ejercicios: `created_at`
es cuándo entregó y `updated_at` cuándo tocó la sesión por última vez. No sirve
`session_exercises.created_at`, que es cuándo se generaron los ejercicios y
coincide al minuto con la corrección.

Tres detalles que no son evidentes:

- Las fechas se convierten a hora del aula antes de asignar la semana. Se
  guardan en UTC, y una entrega del domingo a las 23:30 en España ya es lunes
  en UTC: partiría en dos una racha que el alumno no rompió.
- La semana en curso no rompe la racha mientras no termine.
- **Las vacaciones sí la rompen.** Es una decisión deliberada: se puede
  practicar en Navidad.

## Frontend:
  Instalar nodeenv para el despliegue del frontend:
  ```
  pip install nodeenv
  nodeenv -p --node=20
  ```
  Activar el entorno virtual
  ```
  cd C:/ruta/de/tu/eleccion/TFG_Septiembre_2025
  .venv/Scripts/Activate.ps1
  cd frontend
  ```
  Instalar dependencias
  ```
  npm install
  ```
  Ejecutar frontend
  ```
  npm run dev
  ```
La aplicación estará disponible en el puerto 8080: http://localhost:8080
  
DESPUESDE LA EEJCUION DEL SCRIPT INSTRUCCIIONES

18 vulnerabilities (1 low, 4 moderate, 13 high)

To address issues that do not require attention, run:
  npm audit fix

To address all issues (including breaking changes), run:
  npm audit fix --force

Run `npm audit` for details.
npm notice
npm notice New major version of npm available! 11.12.1 -> 12.0.2
npm notice Changelog: https://github.com/npm/cli/releases/tag/v12.0.2
npm notice To update run: npm install -g npm@12.0.2
npm notice
[ OK ] Dependencias del frontend instaladas.

[ OK ] Instalación completada en: /Users/salvador/GitHub/teacherai_V3

Antes de arrancar:
  - Edita /Users/salvador/GitHub/teacherai_V3/.env y añade tu OPENAI_API_KEY y JWT_SECRET_KEY.

Para arrancar el backend:
  cd /Users/salvador/GitHub/teacherai_V3
  source teacher/bin/activate
  cd backend && python hello.py
  -> http://localhost:5000

Para arrancar el frontend (en otra terminal):
  cd /Users/salvador/GitHub/teacherai_V3/frontend
  npm run dev
  -> http://localhost:8080
