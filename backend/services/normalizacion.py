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

FALTA = "falta"              # falta una palabra (insercion)
SOBRA = "sobra"              # palabra sobrante (borrado)
ORTOGRAFIA = "ortografia"    # como se escribe la palabra
FLEXION = "flexion"          # misma palabra, otra forma: go/went, child/children
ORDEN = "orden"              # las mismas palabras en otro orden
EQUIVOCADA = "equivocada"    # otra palabra: preposicion, verbo, sustantivo

CLASES = (FALTA, SOBRA, ORTOGRAFIA, FLEXION, ORDEN, EQUIVOCADA)

_PALABRA = re.compile(r"[^\W\d_]+", re.UNICODE)


def _palabras(texto: str | None) -> list[str]:
    return _PALABRA.findall((texto or "").lower())


def _distancia(a: str, b: str) -> int:
    """Levenshtein, iterativo y sin dependencias."""
    if a == b:
        return 0
    if not a or not b:
        return len(a) or len(b)
    previa = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        actual = [i]
        for j, cb in enumerate(b, 1):
            actual.append(min(previa[j] + 1,          # borrar
                              actual[j - 1] + 1,      # insertar
                              previa[j - 1] + (ca != cb)))  # sustituir
        previa = actual
    return previa[-1]


def _misma_raiz(a: str, b: str) -> bool:
    """
    True si dos palabras parecen formas de la misma.

    Dos condiciones a la vez, y hacen falta las dos:

      - comparten al menos dos letras iniciales, lo que descarta las
        preposiciones intercambiadas ('in'/'on' difieren en una letra pero no
        son formas de nada);
      - la distancia de edicion no llega a la mitad de la palabra mas larga, lo
        que descarta el cambio de palabra ('of'/'for', 'which'/'that',
        'assist'/'attend').

    Asi entran go/goes, have/had, child/children, happy/happily y fun/funny.

    Limite conocido: las formas supletivas no se detectan. 'is'/'are' o
    'be'/'was' no comparten letras y acaban en EQUIVOCADA, no en FLEXION.
    Ninguna heuristica de superficie las distingue, y para resolverlo haria
    falta un lematizador, que es una dependencia que no compensa aqui.
    """
    if not a or not b or a == b:
        return False
    prefijo = 0
    for ca, cb in zip(a, b):
        if ca != cb:
            break
        prefijo += 1
    if prefijo < 2:
        return False
    return _distancia(a, b) <= max(len(a), len(b)) / 2


def clase_de_error(fragmento: str | None, correccion: str | None,
                   tipo_sistema: str | None = None) -> str:
    """
    Clase lingüística de un error, deducida de sus campos.

    El orden de las reglas importa: primero las que el contrato marca de forma
    inequívoca (omisión y palabra sobrante), luego la etiqueta del sistema para
    la ortografía, y solo al final las heurísticas.
    """
    frag = (fragmento or "").strip()
    corr = (correccion or "").strip()

    if not frag:
        return FALTA
    if not corr:
        return SOBRA
    if (tipo_sistema or "").lower().startswith("ortho"):
        return ORTOGRAFIA

    pf, pc = _palabras(frag), _palabras(corr)
    if len(pf) > 1 and sorted(pf) == sorted(pc) and pf != pc:
        return ORDEN
    if len(pf) == 1 and len(pc) == 1 and _misma_raiz(pf[0], pc[0]):
        return FLEXION
    return EQUIVOCADA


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
    """
    if not isinstance(responses, dict):
        return None
    texto = responses.get("original_text") or responses.get("redaction")
    if not texto:
        return None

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
