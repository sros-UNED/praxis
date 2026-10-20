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
