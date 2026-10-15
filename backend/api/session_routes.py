import json

from flask import Blueprint, jsonify

from api.common import current_user_id, db_session, error, get_json, token_required
from models.database import Course
from services.exercise_service import (
    get_session_by_id,
    get_user_sessions,
    get_user_stats,
    list_sessions_with_progress,
    save_exercise_session,
    update_session_score,
)

bp = Blueprint("sessions", __name__, url_prefix="/api")


@bp.route("/exercises/session", methods=["POST"])
@token_required
def save_session():
    """Guarda el resultado de una sesión de ejercicios."""
    data = get_json()
    with db_session() as db:
        session, err = save_exercise_session(
            db,
            user_id=current_user_id(),
            course_id=data.get("course_id"),
            topic=data.get("topic"),
            score=data.get("score"),
            exercise_type=data.get("exercise_type"),
            responses=data.get("responses"),
            exercises=data.get("exercises"),
            essay_id=data.get("essay_id"),
            attempt=data.get("attempt"),
        )
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "session": session}), 201


@bp.route("/exercises/session/<int:session_id>", methods=["GET"])
@token_required
def session_detail(session_id):
    with db_session() as db:
        session, err = get_session_by_id(db, session_id, current_user_id())
        if err:
            return error(err, 404)

        course_name = None
        if session.get("course_id"):
            course = db.query(Course).filter(Course.id == session["course_id"]).first()
            course_name = course.name if course else None
        session["course_name"] = course_name

        if isinstance(session.get("responses"), str):
            session["responses"] = json.loads(session["responses"])

        return jsonify({"status": "success", "session": session}), 200


@bp.route("/exercises/session/<int:session_id>", methods=["PUT"])
@token_required
def update_session(session_id):
    """Actualiza nota y ejercicios de una sesión (solo si pertenece al usuario)."""
    data = get_json()
    with db_session() as db:
        session, err = update_session_score(
            db,
            session_id=session_id,
            user_id=current_user_id(),
            score=data.get("score"),
            exercises=data.get("exercises"),
            responses=data.get("responses"),
        )
        if err:
            return error(err, 404)
        return jsonify({"status": "success", "session": session}), 200


@bp.route("/sessions", methods=["GET"])
@token_required
def sessions_with_progress():
    """Sesiones del usuario con nombre de curso y progreso (para el panel del alumno)."""
    with db_session() as db:
        return jsonify(
            {"status": "success", "sessions": list_sessions_with_progress(db, current_user_id())}
        ), 200


@bp.route("/exercises/sessions", methods=["GET"])
@token_required
def sessions():
    with db_session() as db:
        return jsonify({"status": "success", "sessions": get_user_sessions(db, current_user_id())}), 200


@bp.route("/exercises/stats", methods=["GET"])
@token_required
def stats():
    with db_session() as db:
        return jsonify({"status": "success", "stats": get_user_stats(db, current_user_id())}), 200
