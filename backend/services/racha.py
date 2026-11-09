"""
La racha de semanas en que el alumno ha trabajado.

Es lo único de la vista del alumno que mide constancia y no resultado, y está
ahí a propósito: premia la conducta que queremos —volver a escribir— y no el
punto de partida, que el alumno no eligió.

Una semana cuenta si entregó una redacción o si respondió ejercicios. Las dos
fechas hacen falta y son distintas: `created_at` es cuándo entregó y
`updated_at` cuándo tocó la sesión por última vez, que es cuando contestó. Un
alumno que entrega el jueves y practica el lunes siguiente ha trabajado dos
semanas, y así se le cuenta.

No vale mirar `session_exercises.created_at`: esa es la fecha en que los
ejercicios se GENERARON, no en la que el alumno los respondió, y coincide al
minuto con la corrección.

Las vacaciones no son una excepción: una semana sin trabajar rompe la racha
aunque sea Navidad. Es una decisión del profesor, no del programa —- se puede
practicar en vacaciones.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

# Las fechas se guardan con utcnow(). Sin convertir, una entrega del domingo a
# las 23:30 en España ya es lunes en UTC y caería en la semana siguiente,
# rompiendo una racha que el alumno no rompió.
HUSO_AULA = timezone(timedelta(hours=1))


def _lunes(momento: datetime) -> date:
    """El lunes de la semana en que cae ese instante, en hora del aula."""
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    local = momento.astimezone(HUSO_AULA)
    return (local - timedelta(days=local.weekday())).date()


def semanas_trabajadas(sesiones) -> set[date]:
    """Los lunes de las semanas en que el alumno hizo algo."""
    fuera = set()
    for s in sesiones:
        for cuando in (getattr(s, "created_at", None), getattr(s, "updated_at", None)):
            if cuando is not None:
                fuera.add(_lunes(cuando))
    return fuera


def racha(sesiones, hoy: datetime | None = None) -> dict:
    """
    La racha del alumno. -> dict

    `actual` son las semanas seguidas hasta hoy. La semana en curso no rompe
    nada mientras no termine: si hoy es martes y todavía no ha entregado, su
    racha sigue viva y la cuenta parte de la semana pasada. Castigarle el
    martes por lo que aún puede hacer el viernes sería absurdo.

    `total` se cuenta desde su primera semana activa y no desde el principio
    del curso: un alumno que se incorpora en noviembre no arrastra ocho
    semanas en blanco que no son suyas.
    """
    vacio = {"semanas": [], "actual": 0, "mejor": 0, "activas": 0, "total": 0}
    trabajadas = semanas_trabajadas(sesiones)
    if not trabajadas:
        return vacio

    ahora = hoy or datetime.now(HUSO_AULA)
    esta = _lunes(ahora)
    primera = min(trabajadas)
    if esta < primera:          # reloj desfasado o sesión con fecha futura
        esta = primera

    semanas, cursor = [], primera
    while cursor <= esta:
        semanas.append({"inicio": cursor.isoformat(), "trabajo": cursor in trabajadas})
        cursor += timedelta(days=7)

    mejor = corriendo = 0
    for s in semanas:
        corriendo = corriendo + 1 if s["trabajo"] else 0
        mejor = max(mejor, corriendo)

    # Para la racha viva se mira hacia atrás desde hoy. La semana en curso solo
    # suma si ya trabajó en ella; si no, no cuenta pero tampoco corta.
    actual = 0
    for s in reversed(semanas):
        if s["trabajo"]:
            actual += 1
        elif s["inicio"] == esta.isoformat():
            continue            # la semana en curso aún puede salvarse
        else:
            break

    return {"semanas": semanas, "actual": actual, "mejor": mejor,
            "activas": sum(1 for s in semanas if s["trabajo"]),
            "total": len(semanas)}
