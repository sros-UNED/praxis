"""
Punto de entrada del backend (se mantiene el nombre para no romper Docker,
gunicorn "hello:app" ni el script de instalación).

    python hello.py            -> servidor de desarrollo
    gunicorn hello:app         -> producción
"""
import config
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=config.FLASK_DEBUG)
