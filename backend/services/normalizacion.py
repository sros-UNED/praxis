"""
Pasa la corrección de una redacción a tablas consultables.

Por qué
-------
Hasta ahora el texto del alumno, el nivel estimado y los errores señalados vivían
dentro de `exercise_sessions.responses`, un campo de texto con un JSON que
rellenaba el frontend. Para contar cualquier cosa había que leer todos los blobs
y parsearlos; si el frontend cambiaba una clave los datos viejos dejaban de ser
legibles; y cuando faltaba un dato la métrica salía nula y el informe del profesor
mostraba un hueco sin distinguir «no hubo errores» de «no se pudo leer».

Aquí se extrae eso a `essays` y `detected_errors`. El blob se sigue guardando: no
se borra nada, y durante un tiempo las dos cosas conviven para poder comparar.

La clase de error
-----------------
`clase_de_error` deduce la clase lingüística de la FORMA de los campos, sin
preguntarle nada al modelo. Es posible porque el contrato de corrección ya
distingue los casos: una omisión llega con `error` nulo y una palabra sobrante con
`correction` vacía. Esa clase es lo que permite comparar la mejora por clase de
error, que es el contraste que separa el efecto de la herramienta del paso del
tiempo.

Las seis clases son las mismas que usa el arnés de evaluación sobre el corpus del
First, para que las cifras del aula y las del corpus se puedan comparar.
"""

from __future__ import annotations

import logging
import re

from models.database import DetectedError, Essay

logger = logging.getLogger(__name__)

# La clasificación por clase lingüística vive en teaching/clases.py, que no
# depende de la base de datos: la necesitan tanto este módulo como el generador
# de ejercicios, y duplicar la heurística en dos sitios es pedir que se
# separen. Se reexporta para no romper a quien ya importaba de aquí.
from teaching.clases import (  # noqa: F401
    CLASES, EQUIVOCADA, FALTA, FLEXION, ORDEN, ORTOGRAFIA, SOBRA,
    clase_de_error, clase_del_ejercicio,
)


def _contar_palabras(texto: str | None) -> int | None:
    if not texto:
        return None
    return len(texto.split())


def _errores_del_blob(responses: dict | None) -> list[dict] | None:
    """
    Saca la lista de errores de la respuesta guardada.

    Se buscan dos sitios porque el frontend ha cambiado de forma por el camino:
    `errors` de primer nivel (lo que mandaría un cliente que los declare
    explícitamente) y `correction.errors` (lo que manda el frontend actual, que
    guarda la respuesta entera de la corrección). Devuelve None cuando no hay
    lista, que NO es lo mismo que una lista vacía: None significa «esta sesión no
    trae los errores», y así se registra.
    """
    if not isinstance(responses, dict):
        return None
    for ruta in (("errors",), ("correction", "errors")):
        nodo = responses
        for clave in ruta:
            nodo = nodo.get(clave) if isinstance(nodo, dict) else None
            if nodo is None:
                break
        if isinstance(nodo, list):
            return nodo
    return None


def normalizar(db, *, user_id: int, session_id: int | None, responses: dict | None,
               essay_id: str | None = None, attempt: int | None = None) -> Essay | None:
    """
    Crea la fila de `essays` y las de `detected_errors` a partir de una
    corrección ya guardada. Devuelve el Essay, o None si no había texto que
    normalizar. No hace commit: lo hace quien llama, en la misma transacción que
    la sesión.

    Es idempotente: una sesión se guarda al terminar la primera ronda y se
    actualiza en cada ronda siguiente, de modo que esto se llama varias veces
    sobre la misma sesión. Si ya había una redacción normalizada se sustituye,
    porque la corrección de la que sale es la misma y lo que puede haber
    cambiado es que ahora venga más completa.
    """
    if not isinstance(responses, dict):
        return None
    texto = responses.get("original_text") or responses.get("redaction")
    if not texto:
        return None

    if session_id is not None:
        previa = db.query(Essay).filter(Essay.session_id == session_id).all()
        for vieja in previa:
            db.delete(vieja)   # cascade borra tambien sus detected_errors
        if previa:
            db.flush()

    correccion = responses.get("correction") if isinstance(responses.get("correction"), dict) else {}
    errores = _errores_del_blob(responses)

    essay = Essay(
        session_id=session_id,
        user_id=user_id,
        essay_id=essay_id or responses.get("essay_id"),
        attempt=attempt or responses.get("attempt"),
        original_text=texto,
        corrected_text=responses.get("corrected_text") or correccion.get("corrected_text"),
        writing_prompt=responses.get("writing_prompt"),
        level=responses.get("level") or correccion.get("level"),
        word_count=_contar_palabras(texto),
        error_count=len(errores) if errores is not None else None,
    )
    db.add(essay)
    db.flush()  # necesitamos el id para las filas de errores

    if errores is None:
        # Se deja constancia: una sesion sin lista de errores no es una sesion
        # sin errores, y el informe no debe confundirlas.
        logger.info("Sesion %s: la respuesta no trae lista de errores; "
                    "essays.error_count queda nulo", session_id)
        return essay

    for i, e in enumerate(errores):
        if not isinstance(e, dict):
            continue
        frag = e.get("error")
        corr = e.get("correction")
        db.add(DetectedError(
            essay_id_fk=essay.id,
            position=i,
            start=e.get("start"),
            end=e.get("end"),
            fragment=frag,
            correction=corr,
            system_type=e.get("type"),
            error_class=clase_de_error(frag, corr, e.get("type")),
            description=e.get("description"),
        ))
    return essay


# ---------------------------------------------------------------------------
# Anotar que practica cada ejercicio. Vive aqui y no en teaching/clases.py
# porque escribe en session_exercises; la deduccion de la clase, que es pura,
# esta alli.

def _tareas_del_blob(responses: dict | None) -> list[dict]:
    tareas = (responses or {}).get("exercises")
    return [t for t in tareas if isinstance(t, dict)] if isinstance(tareas, list) else []


def anotar_ejercicios(db, *, session_id: int, responses: dict | None) -> int:
    """
    Copia a `session_exercises` el `skill` de cada tarea y la clase deducida.

    El emparejamiento va por recorrido plano -- las preguntas en el mismo orden
    en que el frontend las aplana -- y no por aritmetica sobre order_index,
    porque el paso entre grupos ha cambiado de 3 a 100 y esa cuenta no vale para
    las sesiones viejas. Si el numero de preguntas no cuadra no se anota nada:
    anotar mal es peor que no anotar.
    """
    from models.database import SessionExercise  # local: evita un ciclo de import

    plano = []
    for tarea in _tareas_del_blob(responses):
        preguntas = tarea.get("exercises")
        if not isinstance(preguntas, list):
            continue
        for q in preguntas:
            if isinstance(q, dict):
                plano.append((tarea, q))
    if not plano:
        return 0

    filas = (db.query(SessionExercise)
             .filter(SessionExercise.session_id == session_id)
             .order_by(SessionExercise.order_index).all())
    if len(filas) != len(plano):
        logger.info("Sesion %s: %s preguntas guardadas frente a %s en la respuesta; "
                    "no se anota la clase ejercitada", session_id, len(filas), len(plano))
        return 0

    anotadas = 0
    for fila, (tarea, q) in zip(filas, plano):
        fila.skill = (tarea.get("skill") or None)
        fila.target_class = clase_del_ejercicio(
            tarea.get("type") or fila.exercise_type,
            q.get("exercise") or fila.question,
            q.get("solution") or fila.correct_answer,
            q.get("options"),
            skill=fila.skill)
        if fila.target_class:
            anotadas += 1
    return anotadas
