"""
Cliente único para el modelo de lenguaje.

OpenAI, Ollama y Together exponen la misma API de "chat completions", así que
basta con un cliente de OpenAI apuntando a la URL de cada proveedor
(ver config.py). Todas las tareas de teacherai piden JSON, por eso la función
principal es `complete_json`, que garantiza devolver un dict o lanzar LLMError.
"""
import json
import logging
import time

import config

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """El modelo no respondió o no devolvió un JSON válido."""


_client = None


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI  # import diferido: los tests no necesitan la librería

        _client = OpenAI(
            api_key=config.LLM_API_KEY,
            base_url=config.LLM_BASE_URL,
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
    return _client


def _extract_json(raw: str) -> dict:
    """Convierte la respuesta en dict, tolerando texto alrededor del objeto JSON."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        start, end = (raw or "").find("{"), (raw or "").rfind("}")
        if start == -1 or end <= start:
            raise LLMError("La respuesta del modelo no contiene JSON")
        try:
            data = json.loads(raw[start : end + 1])
        except json.JSONDecodeError as e:
            raise LLMError(f"JSON inválido en la respuesta del modelo: {e}") from e
    if not isinstance(data, dict):
        raise LLMError("La respuesta del modelo no es un objeto JSON")
    return data


def complete_text(system_prompt: str, user_prompt: str, json_mode: bool = False,
                  temperature: float = None) -> str:
    """
    Una llamada al modelo. Devuelve el texto de la respuesta.

    `temperature` permite ajustarla por tarea (ver config.temperature_for); si
    no se indica, se usa config.LLM_TEMPERATURE.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        # Algunos proveedores rechazan mensajes vacíos
        {"role": "user", "content": user_prompt or "Start."},
    ]
    kwargs = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    start = time.time()
    try:
        response = _get_client().chat.completions.create(**kwargs)
    except Exception as e:
        if json_mode:
            # Algún modelo local puede no admitir response_format: se reintenta sin él
            logger.warning("Fallo con modo JSON (%s); reintentando sin response_format", e)
            kwargs.pop("response_format")
            try:
                response = _get_client().chat.completions.create(**kwargs)
            except Exception as e2:
                raise LLMError(f"Error llamando al modelo: {e2}") from e2
        else:
            raise LLMError(f"Error llamando al modelo: {e}") from e

    logger.info(
        "LLM %s/%s t=%.2f respondió en %.1fs",
        config.LLM_PROVIDER, config.LLM_MODEL, kwargs["temperature"], time.time() - start
    )
    return response.choices[0].message.content or ""


def complete_json(system_prompt: str, user_prompt: str,
                  temperature: float = None) -> dict:
    """Llama al modelo en modo JSON y devuelve un dict. Reintenta una vez si el JSON es inválido."""
    system_prompt = (
        system_prompt.rstrip()
        + "\n\nIMPORTANT: Answer ONLY with a valid JSON object. No greetings, no explanations."
    )
    raw = complete_text(system_prompt, user_prompt, json_mode=True, temperature=temperature)
    try:
        return _extract_json(raw)
    except LLMError:
        logger.warning("JSON inválido del modelo, reintentando una vez")
        raw = complete_text(system_prompt, user_prompt, json_mode=True, temperature=temperature)
        return _extract_json(raw)
