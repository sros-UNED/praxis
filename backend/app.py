"""
Creación de la aplicación Flask de teacherai.
"""
import logging

from flask import Flask, jsonify
from flask_cors import CORS

import config
from api import ai_routes, auth_routes, course_routes, report_routes, session_routes
from models.database import init_db
from services import uso_service


def create_app(init_database: bool = True) -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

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

    for module in (auth_routes, course_routes, session_routes, report_routes, ai_routes):
        app.register_blueprint(module.bp)

    if init_database:
        init_db()

    return app
