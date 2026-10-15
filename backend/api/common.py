"""
Utilidades compartidas por las rutas: autenticación, sesión de BD y respuestas de error.
"""
from contextlib import contextmanager
from functools import wraps

from flask import jsonify, request

from models.database import SessionLocal
from services.auth_service import decode_token


def error(message: str, status: int):
    return jsonify({"status": "error", "message": message}), status


def get_json() -> dict:
    """Cuerpo JSON de la petición, o {} si no hay (evita errores con request.json = None)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@contextmanager
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def token_required(f):
    """Exige un JWT válido en la cabecera Authorization: Bearer <token>."""

    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = auth_header[7:] if auth_header.startswith("Bearer ") else None
        if not token:
            return error("Token missing", 401)

        user_data = decode_token(token)
        if not user_data:
            return error("Invalid token", 401)

        request.current_user = user_data
        return f(*args, **kwargs)

    return decorated


def teacher_required(message: str = "Only teachers can perform this action"):
    """Exige token válido y rol de profesor. Úsalo en lugar de token_required:

        @teacher_required("Only teachers can create courses")
    """

    def decorator(f):
        @wraps(f)
        @token_required
        def decorated(*args, **kwargs):
            if request.current_user.get("role") != "teacher":
                return error(message, 403)
            return f(*args, **kwargs)

        return decorated

    return decorator


def current_user_id() -> int:
    return request.current_user["user_id"]
