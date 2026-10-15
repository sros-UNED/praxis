from flask import Blueprint, jsonify

from api.common import current_user_id, db_session, error, get_json, token_required
from services.auth_service import get_user_by_id, login_user, register_user

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.route("/register", methods=["POST"])
def register():
    """Registra un usuario (profesor o alumno)."""
    data = get_json()
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    role = data.get("role", "student")
    course = data.get("course")

    if not username or not email or not password:
        return error("Missing required fields", 400)

    with db_session() as db:
        result, err = register_user(db, email, password, username, role, course)
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "user": result["user"]}), 201


@bp.route("/login", methods=["POST"])
def login():
    """Inicia sesión y devuelve un JWT."""
    data = get_json()
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return error("Missing email or password", 400)

    with db_session() as db:
        result, err = login_user(db, email, password)
        if err:
            return error(err, 401)
        return jsonify({"status": "success", "token": result["token"], "user": result["user"]}), 200


@bp.route("/me", methods=["GET"])
@token_required
def me():
    with db_session() as db:
        user = get_user_by_id(db, current_user_id())
        if not user:
            return error("User not found", 404)
        return jsonify({"status": "success", "user": user.to_dict()}), 200
