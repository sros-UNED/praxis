"""
Configuración central del backend. Todo se lee de variables de entorno (.env).
"""
import os
from dotenv import load_dotenv

load_dotenv()

# --- Flask / servidor ---
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "False").lower() in ("true", "1", "yes")
PORT = int(os.getenv("PORT", "5000"))
# Por defecto solo el frontend local. El comodin sigue siendo posible poniendo
# CORS_ORIGINS=* a mano, pero no puede ser lo que pase si nadie configura nada:
# un despliegue al que se le olvida esta variable no debe quedar abierto a que
# cualquier pagina llame a su API desde el navegador de un alumno con sesion.
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:8081").split(",")
                if o.strip()]

# --- Modelo de lenguaje ---
# LLM_PROVIDER: openai | ollama | together
# Los tres exponen una API compatible con OpenAI, así que se usa un único cliente.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()

_PROVIDER_DEFAULTS = {
    "openai": {
        "model": "gpt-4o-2024-08-06",
        "base_url": None,
        "api_key_env": "OPENAI_API_KEY",
    },
    "ollama": {
        "model": "llama3",
        "base_url": "http://localhost:11434/v1",
        "api_key_env": None,  # Ollama no necesita clave
    },
    "together": {
        "model": "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo",
        "base_url": "https://api.together.xyz/v1",
        "api_key_env": "TOGETHER_API_KEY",
    },
    # Servidor vLLM propio. Expone la misma API de chat completions, asi que
    # basta con apuntar la URL base. El modelo hay que darlo en LLM_MODEL con
    # el mismo nombre con el que se sirve (el que devuelve GET /v1/models), y
    # la clave es un relleno: vLLM acepta cualquiera salvo que se arranque con
    # --api-key.
    "vllm": {
        "model": None,
        "base_url": "http://localhost:8000/v1",
        "api_key_env": None,
    },
}

if LLM_PROVIDER not in _PROVIDER_DEFAULTS:
    raise ValueError(
        f"LLM_PROVIDER='{LLM_PROVIDER}' no válido. Usa: {', '.join(_PROVIDER_DEFAULTS)}"
    )

_defaults = _PROVIDER_DEFAULTS[LLM_PROVIDER]
LLM_MODEL = os.getenv("LLM_MODEL", _defaults["model"])
if not LLM_MODEL:
    raise ValueError(
        f"LLM_PROVIDER='{LLM_PROVIDER}' no tiene modelo por defecto: indica "
        "LLM_MODEL con el nombre exacto con el que lo sirve el servidor "
        "(el que aparece en GET /v1/models)."
    )
LLM_BASE_URL = os.getenv("LLM_BASE_URL", _defaults["base_url"])
LLM_API_KEY = (
    os.getenv(_defaults["api_key_env"]) if _defaults["api_key_env"] else "ollama"
)
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.8"))
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))

# --- Temperatura por tarea ---
# No todas las tareas quieren lo mismo. Diagnosticar y calificar deben ser
# reproducibles: el mismo texto debería recibir el mismo veredicto, así que van
# a 0. Generar ejercicios agradece variedad, porque tres ejercicios calcados
# sobre el mismo error son peor material didáctico; los textos de cortesía,
# igual.
#
# Cada tarea se puede forzar con LLM_TEMPERATURE_<TAREA>, por ejemplo
# LLM_TEMPERATURE_CORRECTION=0.3. Las tareas no listadas usan LLM_TEMPERATURE.
# Para volver al comportamiento anterior (una sola temperatura para todo) basta
# con exportar LLM_TEMPERATURE_CORRECTION, _EVALUATION y _EXERCISE_CORRECTION
# con el mismo valor que LLM_TEMPERATURE.
_TASK_TEMPERATURE_DEFAULTS = {
    "correction": 0.0,           # diagnóstico: reproducible
    "evaluation": 0.0,           # calificación: reproducible
    "exercise_correction": 0.0,  # corrección de respuestas: reproducible
    "exercises": LLM_TEMPERATURE,    # generación: variedad deseable
    "introduction": LLM_TEMPERATURE,
    "summary": LLM_TEMPERATURE,
}

LLM_TEMPERATURE_BY_TASK = {
    tarea: float(os.getenv(f"LLM_TEMPERATURE_{tarea.upper()}", defecto))
    for tarea, defecto in _TASK_TEMPERATURE_DEFAULTS.items()
}


def temperature_for(task: str) -> float:
    """Temperatura configurada para una tarea, con LLM_TEMPERATURE de reserva."""
    return LLM_TEMPERATURE_BY_TASK.get(task, LLM_TEMPERATURE)


# --- Puerta de los ejercicios --------------------------------------------
# Proporcion de ejercicios acertados a partir de la cual el alumno deja de
# practicar y pasa a reescribir la redaccion. El prompt se la pide tambien al
# modelo, pero quien decide es teaching.tasks.correct_exercises con este valor:
# el modelo juzga cada respuesta, el servidor cuenta.
EXERCISE_PASS_RATIO = float(os.getenv("EXERCISE_PASS_RATIO", "0.75"))
