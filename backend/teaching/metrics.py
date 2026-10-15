"""
Métricas objetivas de una redacción, calculadas siempre igual para que sean
comparables entre textos, alumnos y sesiones (uso docente y de investigación).

- word_count: nº de palabras del texto original (secuencias de letras/dígitos,
  con apóstrofo o guion internos: "don't", "well-known" cuentan como 1).
- error_count: nº de errores detectados por la corrección automática.
- errors_per_100_words (e100): error_count / word_count * 100.
- score (0-10): 10 - e100 / 2, acotada a [0, 10]. Es la misma fórmula que ve el alumno.
- errors_by_type: recuento por tipo (grammatical, orthographic, connectors).
"""
import re

ERROR_TYPES = ("grammatical", "orthographic", "connectors")
CEFR_ORDER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}

_WORD = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*", re.UNICODE)


def count_words(text: str) -> int:
    return len(_WORD.findall(text or ""))


def score_from_e100(e100: float) -> float:
    return round(max(0.0, min(10.0, 10.0 - e100 / 2.0)), 1)


def cefr_to_number(level) -> int | None:
    if not level:
        return None
    m = re.search(r"\b([ABC][12])\b", str(level).upper())
    return CEFR_ORDER.get(m.group(1)) if m else None


def text_metrics(original_text: str, errors=None, errors_count=None) -> dict:
    """
    Calcula las métricas de un texto. Si hay lista de errores (sesiones nuevas) se usa
    esa lista; si no (sesiones antiguas), el recuento por tipo que dio el modelo.
    """
    words = count_words(original_text)
    by_type = {t: 0 for t in ERROR_TYPES}
    source = None

    if isinstance(errors, list) and (errors or errors_count is None):
        source = "errors_list"
        valid = [e for e in errors if isinstance(e, dict)]
        for e in valid:
            t = str(e.get("type") or "").strip().lower()
            if t in by_type:
                by_type[t] += 1
        error_count = len(valid)
    elif isinstance(errors_count, dict):
        source = "errors_count"
        for t in ERROR_TYPES:
            try:
                by_type[t] = int(errors_count.get(t) or 0)
            except (TypeError, ValueError):
                by_type[t] = 0
        error_count = sum(by_type.values())
    else:
        error_count = None

    e100 = round(error_count / words * 100, 2) if (words and error_count is not None) else None
    return {
        "word_count": words,
        "error_count": error_count,
        "errors_per_100_words": e100,
        "score": score_from_e100(e100) if e100 is not None else None,
        "errors_by_type": by_type if source else None,
        "metric_source": source,
    }
