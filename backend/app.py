"""
Creación de la aplicación Flask de teacherai.
"""
import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, jsonify
from flask_cors import CORS

import config
from api import (ai_routes, auth_routes, course_routes, health_routes, report_routes,
                 session_routes)
from models.database import init_db
from services import uso_service


FORMATO_LOG = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def _configurar_log() -> None:
    """
    Registro de la aplicación.

    Por defecto escribe a la salida estándar, que es lo que corresponde dentro de
    un contenedor: de la rotación se encarga el demonio de Docker, y para eso el
    compose fija max-size. Fuera de un contenedor eso deja un fichero creciendo
    sin freno si alguien redirige la salida, asi que LOG_FILE permite pedir un
    fichero con rotacion de verdad.

    En ninguno de los dos casos se registra el texto del alumno: una redacción es
    un dato personal y un fichero de log no es sitio para guardarla. Lo que se
    registra de cada llamada al modelo es cuánto costó, no qué decía.
    """
    nivel = logging.DEBUG if config.FLASK_DEBUG else logging.INFO
    logging.basicConfig(level=nivel, format=FORMATO_LOG)

    ruta = os.getenv("LOG_FILE")
    if not ruta:
        return
    try:
        os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
        manejador = RotatingFileHandler(
            ruta,
            maxBytes=int(os.getenv("LOG_MAX_BYTES", 10 * 1024 * 1024)),
            backupCount=int(os.getenv("LOG_BACKUPS", 5)),
            encoding="utf-8",
        )
        manejador.setFormatter(logging.Formatter(FORMATO_LOG))
        logging.getLogger().addHandler(manejador)
    except OSError as e:
        # Si el log no se puede abrir, se sigue sin el: no arrancar por esto
        # dejaria el servicio caido por un permiso de un directorio.
        logging.getLogger(__name__).error("No se pudo abrir %s para el log: %s", ruta, e)


def create_app(init_database: bool = True) -> Flask:
    _configurar_log()
    if "*" in config.CORS_ORIGINS:
        logging.getLogger(__name__).warning(
            "CORS_ORIGINS permite cualquier origen; en produccion conviene "
            "poner las direcciones del frontend")

    app = Flask(__name__)
    CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}})
    # Limite de uso del modelo. El por hora lo lleva flask-limiter y es
    # aproximado (vive en la memoria de cada worker); el diario se cuenta sobre
    # la tabla llm_usage y es exacto. Ver services/uso_service.py.
    uso_service.limitador.init_app(app)

    @app.errorhandler(429)
    def _demasiadas_peticiones(e):
        return jsonify({"status": "error",
                        "message": "Too many requests. Please wait a moment and try again."}), 429

    for module in (auth_routes, course_routes, session_routes, report_routes, ai_routes,
                   health_routes):
        app.register_blueprint(module.bp)

    if init_database:
        init_db()

    return app
