"""
Tareas pedagógicas de teacherai.

Cada función recibe datos del alumno, carga su prompt de `prompts/` y devuelve
un dict con la respuesta del modelo. Es el núcleo que usan las rutas HTTP y que
usará también el agente A2A de teacherai.
"""
import json
import os
import re
from functools import lru_cache

import config
from llm import LLMError, complete_json
from teaching import clases
from teaching.metrics import count_words, text_metrics

PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    """Lee prompts/<name>.txt y sustituye {role} por el contenido de role.txt."""
    with open(os.path.join(PROMPTS_DIR, f"{name}.txt"), encoding="utf-8") as f:
        prompt = f.read()
    if "{role}" in prompt:
        with open(os.path.join(PROMPTS_DIR, "role.txt"), encoding="utf-8") as f:
            prompt = prompt.replace("{role}", f.read().strip())
    return prompt


def _run(prompt_name: str, user_input) -> dict:
    if not isinstance(user_input, str):
        user_input = json.dumps(user_input, ensure_ascii=False)
    # Cada tarea tiene su propia temperatura: el diagnóstico y la calificación
    # van a 0 para ser reproducibles, la generación de ejercicios más alta para
    # que no salgan tres ejercicios calcados. Ver config.temperature_for.
    return complete_json(
        load_prompt(prompt_name), user_input,
        temperature=config.temperature_for(prompt_name),
    )


def introduction() -> dict:
    """Saludo inicial y petición de redacción. -> {introduction, redaction_request}"""
    return _run("introduction", "")


def _es_palabra(ch: str | None) -> bool:
    """True si el caracter forma parte de una palabra (letra, digito o apostrofo)."""
    return bool(ch) and (ch.isalnum() or ch == "'")


def _en_frontera(texto: str, ini: int, fragmento: str) -> bool:
    """
    True si `fragmento` ocupa [ini, ini+len) sin partir una palabra.

    Sin esta comprobacion, un fragmento corto se situa en la primera coincidencia
    que haya, que casi siempre esta dentro de otra palabra: la 'a' de 'had', el
    'it' de 'writing', el 'in' de 'individual'. La posicion es valida como
    subcadena y completamente falsa como error, y el alumno acaba viendo
    subrayada media palabra que no tiene nada que ver.

    La frontera solo se exige en el lado donde el fragmento empieza o acaba en
    caracter de palabra: un fragmento que empieza por coma (', and what') puede
    ir pegado a la palabra anterior sin que eso sea un error.
    """
    fin = ini + len(fragmento)
    if not fragmento:
        return True
    if _es_palabra(fragmento[0]) and _es_palabra(texto[ini - 1] if ini > 0 else None):
        return False
    if _es_palabra(fragmento[-1]) and _es_palabra(texto[fin] if fin < len(texto) else None):
        return False
    return True


def _buscar_en_frontera(texto: str, fragmento: str, desde: int):
    """Primera aparicion de `fragmento` desde `desde` que no parta una palabra."""
    pos = texto.find(fragmento, desde)
    while pos != -1:
        if _en_frontera(texto, pos, fragmento):
            return pos
        pos = texto.find(fragmento, pos + 1)
    return None


def _tras_el_ancla(texto: str, ancla: str, fragmento: str, desde: int):
    """
    Posición del fragmento erróneo inmediatamente detrás del ancla, o None.

    Recorre TODAS las apariciones del ancla, no solo la primera: el mismo texto
    puede repetirse y solo una de las veces lleva el error detrás. Se admiten
    espacios entre ambos. Con `fragmento` vacío (una palabra que falta) basta
    con encontrar el ancla: el hueco está justo a continuación.
    """
    pos = texto.find(ancla, desde)
    while pos != -1:
        i = pos + len(ancla)
        j = i
        while j < len(texto) and texto[j].isspace():
            j += 1
        if not fragmento:
            return i
        if texto.startswith(fragmento, i) and _en_frontera(texto, i, fragmento):
            return i
        if texto.startswith(fragmento, j) and _en_frontera(texto, j, fragmento):
            return j
        pos = texto.find(ancla, pos + 1)
    return None


def locate_errors(text: str, errors) -> list:
    """
    Calcula la posición de cada error dentro del texto del alumno.

    El modelo no devuelve posiciones: devuelve el fragmento erróneo y, desde el
    contrato con ancla, las palabras que lo preceden (`before`). Contar
    caracteres se le da mal a un modelo de lenguaje, así que la cuenta la hace
    aquí el servidor buscando `before + error` una sola vez.

    Añade a cada error `start` y `end` (None si no se ha podido localizar) y
    normaliza `error: null` a cadena vacía: una omisión es un span de longitud
    cero situado exactamente en el hueco. El mismo error repetido se distingue
    porque cada aparición trae su propio `before`.
    """
    if not isinstance(errors, list):
        return []
    texto = text or ""
    cursor: dict = {}
    for err in errors:
        if not isinstance(err, dict):
            continue
        fragmento = err.get("error")
        err["error"] = "" if fragmento is None else str(fragmento)
        fragmento = err["error"]
        ancla = str(err.get("before") or "")
        err["start"] = err["end"] = None

        if ancla:
            # Se exige que el fragmento erroneo aparezca REALMENTE detras del
            # ancla (separado como mucho por espacios). Si no, el ancla no
            # sirve para este error — el modelo la cito mal o apunta a otra
            # aparicion — y se cae a la busqueda por subcadena, que al menos
            # garantiza que la posicion contiene el texto declarado.
            clave = (ancla, fragmento)
            desde = cursor.get(clave, 0)
            ini = _tras_el_ancla(texto, ancla, fragmento, desde)
            if ini is None:
                ini = _tras_el_ancla(texto, ancla, fragmento, 0)
            if ini is not None:
                err["start"], err["end"] = ini, ini + len(fragmento)
                cursor[clave] = ini + max(len(fragmento), 1)
                continue
            # El ancla no vale: se sigue por el camino de subcadena de abajo.

        # Sin ancla (respuesta antigua o campo ausente): búsqueda por subcadena.
        if not fragmento.strip():
            continue
        desde = cursor.get(fragmento, 0)
        pos = _buscar_en_frontera(texto, fragmento, desde)
        if pos is None:
            pos = _buscar_en_frontera(texto, fragmento, 0)
        if pos is None:
            # No hay ninguna aparicion que no parta una palabra. Se deja sin
            # posicion a proposito: el error sigue en la lista de la correccion
            # y no se subraya nada. Subrayar la letra equivocada le enseña algo
            # falso a un alumno que no tiene criterio para rebatirlo.
            continue
        err["start"], err["end"] = pos, pos + len(fragmento)
        cursor[fragmento] = pos + max(len(fragmento), 1)
    return errors


def correct_text(text: str) -> dict:
    """Corrige una redacción. -> {corrected_text, errors, errors_count, level, ...}"""
    result = _run("correction", text)
    if isinstance(result, dict):
        result["errors"] = locate_errors(text, result.get("errors"))
    # Métricas objetivas (las muestra el alumno y las usa el análisis de progreso)
    if isinstance(result, dict):
        m = text_metrics(text, result.get("errors"), result.get("errors_count"))
        result.setdefault("original_text", text)
        result["word_count"] = m["word_count"]
        result["error_count"] = m["error_count"] if m["error_count"] is not None else 0
        result["errors_per_100_words"] = m["errors_per_100_words"] if m["errors_per_100_words"] is not None else 0
        result["score"] = m["score"] if m["score"] is not None else 10.0
    return result


# Nombres de las clases tal como los entiende el prompt, que esta en ingles.
_CLASE_EN_INGLES = {
    clases.FALTA: "missing word",
    clases.SOBRA: "unnecessary word",
    clases.ORTOGRAFIA: "spelling",
    clases.FLEXION: "wrong form of the right word",
    clases.ORDEN: "word order",
    clases.EQUIVOCADA: "wrong word choice",
}


def generate_exercises(original_text: str, corrected_text: str, errors_count: dict,
                       errors: list = None) -> dict:
    """
    Genera ejercicios centrados en los tipos de error más frecuentes. -> {tasks: [...]}
    `errors` (opcional) es la lista de errores de la corrección: ayuda al modelo a
    practicar exactamente las reglas que el alumno falló.
    """
    payload = {
        "original_text": original_text or "",
        "corrected_text": corrected_text or "",
        "errors_count": errors_count or {},
    }
    if errors:
        payload["errors"] = [
            {k: e.get(k) for k in ("error", "type", "correction", "description")}
            for e in errors if isinstance(e, dict)
        ]
        # Que practicar lo decide el servidor, no el modelo. El recuento por las
        # tres categorias de pantalla no distingue una errata de un problema de
        # concordancia -- el 86 % de los errores cae en "grammatical" -- asi que
        # con el solo delante el generador se quedaba sin criterio. El reparto
        # va por clase linguistica y corregido por el recall de cada una.
        reparto = clases.reparto_de_ejercicios(
            payload["errors"], count_words(original_text or ""))
        payload["focus"] = {
            "n_exercises": reparto["n_ejercicios"],
            "classes": [_CLASE_EN_INGLES.get(c, c) for c in reparto["clases"]],
            "share": {_CLASE_EN_INGLES.get(c, c): v
                      for c, v in reparto["perfil"].items()},
            "few_errors": reparto["pocos_errores"],
        }
    result = _fix_fill_blanks(_run("exercises", payload))
    if not result.get("tasks"):
        # El modelo no devolvió ejercicios utilizables: se reintenta una vez
        result = _fix_fill_blanks(_run("exercises", payload))
        if not result.get("tasks"):
            raise LLMError("El modelo no devolvió ejercicios válidos")
    return result


# Marcas de hueco que a veces usa el modelo en lugar de ___
_BLANK = re.compile(r"_{2,}|\.{3,}|…|\(\s*\)|\[\s*\]")


def _fix_fill_blanks(result: dict) -> dict:
    """
    Garantiza que cada ejercicio de rellenar hueco (fillBlank) tenga el hueco "___"
    en el enunciado. Si el modelo escribió la solución dentro de la frase, se
    sustituye por el hueco; si no hay forma de saber dónde va, se descarta la frase.
    """
    tasks = result.get("tasks")
    if not isinstance(tasks, list):
        return {**result, "tasks": []}

    fixed_tasks = []
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get("exercises"), list):
            continue
        if task.get("type") != "fillBlank":
            fixed_tasks.append(task)
            continue

        items = []
        for item in task["exercises"]:
            if not isinstance(item, dict):
                continue
            sentence = str(item.get("exercise") or "")
            solution = str(item.get("solution") or "").strip()
            if _BLANK.search(sentence):
                sentence = _BLANK.sub("___", sentence, count=1)
            elif solution:
                pattern = re.compile(r"(?<!\w)" + re.escape(solution) + r"(?!\w)", re.IGNORECASE)
                if not pattern.search(sentence):
                    continue  # no se sabe dónde va el hueco
                sentence = pattern.sub("___", sentence, count=1)
            else:
                continue
            items.append({**item, "exercise": sentence})

        if items:
            fixed_tasks.append({**task, "exercises": items})

    return {**result, "tasks": fixed_tasks}


def _n_respuestas(exercises) -> int | None:
    """Cuantas respuestas se mandaron a corregir, o None si no se puede saber."""
    datos = exercises
    if isinstance(datos, str):
        try:
            datos = json.loads(datos)
        except json.JSONDecodeError:
            return None
    if isinstance(datos, list):
        return len(datos)
    if isinstance(datos, dict):
        for clave in ("exercises", "answers", "items"):
            if isinstance(datos.get(clave), list):
                return len(datos[clave])
    return None


def exercise_gate(corrections, n_respuestas: int | None = None) -> dict:
    """
    Cuenta los aciertos y decide la puerta a partir de los veredictos que el
    modelo ha puesto en cada ficha.

    El modelo juzga si una respuesta vale, que es trabajo linguistico y suyo:
    en los ejercicios de reescritura hay varias formas correctas de responder y
    comparar cadenas no sirve. Pero contar cuantos veredictos dicen `correct` y
    dividir entre el total es aritmetica, y pedirsela al modelo es el mismo
    error que pedirle que contara caracteres para situar un error en el texto.
    De ahi que `correct_answers` y `continue_practice` se recalculen aqui y
    sustituyan a lo que haya declarado.

    El denominador es el numero de respuestas ENVIADAS, no el de fichas
    devueltas: si el modelo deja respuestas sin corregir, esas cuentan como no
    superadas en lugar de desaparecer del porcentaje.
    """
    fichas = corrections if isinstance(corrections, list) else []
    aciertos = sum(
        1 for f in fichas
        if isinstance(f, dict)
        and str(f.get("definitive_correction", "")).strip().lower().startswith("correct")
    )
    total = n_respuestas if isinstance(n_respuestas, int) and n_respuestas > 0 else len(fichas)
    if not total:
        # Sin nada que contar no se puede dar por superada la practica.
        return {"correct_answers": 0, "continue_practice": True,
                "correct_count": 0, "answers_count": 0}
    porcentaje = round(100 * aciertos / total)
    return {
        "correct_answers": porcentaje,
        "continue_practice": aciertos < config.EXERCISE_PASS_RATIO * total,
        "correct_count": aciertos,
        "answers_count": total,
    }


def correct_exercises(exercises) -> dict:
    """Corrige las respuestas del alumno a los ejercicios. -> {corrections, continue_practice, ...}"""
    result = _run("exercise_correction", exercises)
    if isinstance(result, dict):
        result.update(exercise_gate(result.get("corrections"),
                                    _n_respuestas(exercises)))
    return result


def evaluate(evaluation_input) -> dict:
    """Evaluación final de la nueva redacción. -> {correction_summary, evaluation, score}"""
    return _run("evaluation", evaluation_input)


def summarize(summary_input) -> dict:
    """Resumen de una corrección. -> {summary}"""
    return _run("summary", summary_input)
