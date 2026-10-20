"""
Rutas de IA (corrección, ejercicios, evaluación...).

Contrato con el frontend (sin cambios respecto a la versión anterior):
  petición:  {"user_prompt": "<texto o JSON en string>", "sys_prompt": "<se ignora>"}
  respuesta: {"status": "success", "question": ..., "answer": "<JSON en string>"}

Los prompts de sistema viven solo en el servidor (carpeta prompts/).
"""
import json
import logging

from flask import Blueprint, jsonify

from api.common import error, get_json, token_required
from llm import LLMError
from services.uso_service import con_limite, limitador, limite_por_hora
from teaching import tasks

logger = logging.getLogger(__name__)
bp = Blueprint("ai", __name__, url_prefix="/api")


def _user_prompt() -> str:
    value = get_json().get("user_prompt", "")
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _parse_json_prompt(user_prompt: str) -> dict:
    try:
        data = json.loads(user_prompt) if user_prompt else {}
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _answer(question: str, run):
    """Ejecuta la tarea y devuelve la respuesta con el formato que espera el frontend."""
    try:
        result = run()
    except LLMError as e:
        logger.error("Error del modelo: %s", e)
        return error("The language model did not return a valid answer", 502)
    return jsonify(
        {
            "status": "success",
            "question": question,
            "answer": json.dumps(result, ensure_ascii=False),
        }
    )


@bp.route("/introduction", methods=["POST"])
@token_required
@limitador.limit(limite_por_hora)
@con_limite
def introduction():
    return _answer(_user_prompt(), tasks.introduction)


@bp.route("/correction", methods=["POST"])
@token_required
@limitador.limit(limite_por_hora)
@con_limite
def correction():
    text = _user_prompt()
    if not text.strip():
        return error("Text to correct is required", 400)
    return _answer(text, lambda: tasks.correct_text(text))


@bp.route("/exercises", methods=["POST"])
@token_required
@limitador.limit(limite_por_hora)
@con_limite
def exercises():
    # El frontend envía los datos dentro de user_prompt como JSON en string.
    # También se aceptan como campos de primer nivel.
    body = get_json()
    user_prompt = _user_prompt()
    data = body if "original_text" in body else _parse_json_prompt(user_prompt)
    return _answer(
        user_prompt,
        lambda: tasks.generate_exercises(
            data.get("original_text", ""),
            data.get("corrected_text", ""),
            data.get("errors_count", {}),
            # Sin esto el generador solo recibe CUANTOS errores hubo de cada
            # tipo, no cuales, y no puede dirigir un ejercicio a un error
            # concreto del alumno. generate_exercises ya sanea la lista.
            data.get("errors"),
        ),
    )


@bp.route("/exercise_correction", methods=["POST"])
@token_required
@limitador.limit(limite_por_hora)
@con_limite
def exercise_correction():
    user_prompt = _user_prompt()
    return _answer(user_prompt, lambda: tasks.correct_exercises(user_prompt))


@bp.route("/evaluation", methods=["POST"])
@token_required
@limitador.limit(limite_por_hora)
@con_limite
def evaluation():
    user_prompt = _user_prompt()
    return _answer(user_prompt, lambda: tasks.evaluate(user_prompt))


@bp.route("/summary", methods=["POST"])
@token_required
@limitador.limit(limite_por_hora)
@con_limite
def summary():
    user_prompt = _user_prompt()
    return _answer(user_prompt, lambda: tasks.summarize(user_prompt))
