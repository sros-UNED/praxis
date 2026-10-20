"""
Con qué se corrigió cada redacción.

Sin esto, dentro de seis meses y mirando una sesión de hoy no hay forma de saber
si la corrigió GPT-4o o el Llama del servidor propio, ni con qué version del
contrato. Para un estudio que dura un trimestre y en el que puede cambiarse de
proveedor a mitad, eso invalidaría cualquier comparación entre el antes y el
después.

Son cuatro datos y los pone el servidor, nunca el frontend:

  provider        de dónde sale el modelo (openai, vllm, ollama, together...)
  model           el identificador exacto, p. ej. gpt-4o-2024-08-06
  prompt_version  hash corto del contrato de corrección. Es lo que de verdad
                  identifica el comportamiento: dos tandas con el mismo modelo y
                  distinto contrato no son comparables, y ya lo hemos medido.
  app_commit      el commit desplegado, para poder reproducir el resto del
                  camino (localización de errores, puerta del 75 %, métricas).

Todo se calcula una vez por proceso: ni el modelo ni el prompt ni el commit
cambian mientras la aplicación está levantada. Si se edita un prompt en caliente
hay que reiniciar, igual que ya pasa con `load_prompt`, que también cachea.
"""

from __future__ import annotations

import hashlib
import logging
import os
import subprocess
from functools import lru_cache

import config

logger = logging.getLogger(__name__)

_DIR_BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPTS_DIR = os.path.join(_DIR_BACKEND, "prompts")


@lru_cache(maxsize=None)
def prompt_version(nombre: str = "correction") -> str | None:
    """
    Hash corto del contenido de un prompt. None si el fichero no está.

    Se usa el contenido y no la fecha de modificación a propósito: un `git
    checkout` cambia la fecha sin cambiar el texto, y dos despliegues del mismo
    contrato deben dar el mismo identificador.
    """
    ruta = os.path.join(PROMPTS_DIR, f"{nombre}.txt")
    try:
        with open(ruta, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:12]
    except OSError as e:
        logger.warning("No se pudo leer %s para la version del prompt: %s", ruta, e)
        return None


@lru_cache(maxsize=1)
def app_commit() -> str | None:
    """
    Commit desplegado. De APP_COMMIT si está (es lo normal en un contenedor,
    donde no hay repositorio), y si no se pregunta a git.
    """
    del_entorno = os.getenv("APP_COMMIT")
    if del_entorno:
        return del_entorno.strip()[:12]
    try:
        salida = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=_DIR_BACKEND, capture_output=True, text=True, timeout=2, check=True)
        return salida.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        # Sin repositorio (contenedor) y sin APP_COMMIT: se queda sin registrar,
        # que es mejor que inventarse un valor.
        return None


def de_la_correccion() -> dict:
    """Los cuatro campos, listos para guardar con la sesión."""
    return {
        "provider": config.LLM_PROVIDER,
        "model": config.LLM_MODEL,
        "prompt_version": prompt_version("correction"),
        "app_commit": app_commit(),
    }
