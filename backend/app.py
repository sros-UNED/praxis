"""
Creación de la aplicación Flask de teacherai.
"""
import logging

from flask import Flask
from flask_cors import CORS

import config
from api import ai_routes, auth_routes, course_routes, report_routes, session_routes
from models.database import init_db


def create_app(init_database: bool = True) -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}})

    for module in (auth_routes, course_routes, session_routes, report_routes, ai_routes):
        app.register_blueprint(module.bp)

    if init_database:
        init_db()

    return app
