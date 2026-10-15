# TFG_Septiembre_2025
Código para el TFG 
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
