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
# Que clase de error ejercita cada tarea
#
# El generador declara un `skill` por tarea ("Grammatical: Verb tense and
# agreement"), texto libre en ingles que se guarda tal cual. Para cruzar lo que
# se practica con lo que el alumno falla hace falta ademas una de las seis
# clases, y esa NO se le pide al modelo: se deduce de la forma del ejercicio
# cuando la forma la determina, y se deja nula cuando no.
#
#   textFree   el enunciado es una frase con un error y la solucion es la misma
#              frase corregida: comparando las dos sale la clase exacta.
#   multiple   la solucion frente a cada opcion incorrecta da un contraste
#              clasificable; solo se acepta si todas coinciden en la clase.
#   fillBlank  un hueco y la palabra que va en el. No hay dos versiones que
#              comparar, asi que la clase no es derivable y queda nula.
#
# De modo que la cobertura es parcial y conviene no olvidarlo al leer los
# recuentos: `target_class` nula no significa que la tarea no practique nada,
# significa que de su forma no se deduce que practica.

def _clase_por_diff(mala: str, buena: str) -> str | None:
    """
    Clase del cambio entre dos versiones de la misma frase.

    Recorta el prefijo y el sufijo de palabras que coinciden y clasifica lo que
    queda en medio. Devuelve None si no queda nada (frases iguales) o si el
    cambio afecta a mas de tres palabras por lado, que es donde un diff de
    palabras deja de identificar un error y empieza a ser una reescritura.
    """
    a, b = _palabras(mala), _palabras(buena)
    if not a or not b or a == b:
        return None
    if sorted(a) == sorted(b):
        return ORDEN
    ini = 0
    while ini < len(a) and ini < len(b) and a[ini] == b[ini]:
        ini += 1
    fin = 0
    while (fin < len(a) - ini and fin < len(b) - ini
           and a[len(a) - 1 - fin] == b[len(b) - 1 - fin]):
        fin += 1
    nucleo_a, nucleo_b = a[ini:len(a) - fin], b[ini:len(b) - fin]
    if len(nucleo_a) > 3 or len(nucleo_b) > 3:
        return None
    return clase_de_error(" ".join(nucleo_a), " ".join(nucleo_b))


def _categoria_del_skill(skill: str | None) -> str | None:
    """
    Saca del `skill` declarado la categoría del sistema.

    Hace falta porque la ortografía no se distingue por la forma: 'beleive' y
    'believe' comparten raíz y distancia corta, igual que 'go' y 'goes', de modo
    que sin esta pista un ejercicio de ortografía se clasificaría como flexión.
    El generador escribe el `skill` como 'Orthographic: Correct spelling' o
    'Grammatical: Verb tense and agreement', así que la categoría viene delante.
    """
    s = (skill or "").lower()
    if "orthograph" in s or "spelling" in s:
        return "orthographic"
    if "connector" in s or "linking" in s:
        return "connectors"
    if "grammat" in s:
        return "grammatical"
    return None


def clase_del_ejercicio(tipo: str | None, enunciado: str | None, solucion: str | None,
                        opciones=None, skill: str | None = None) -> str | None:
    """
    Clase de error que practica un ejercicio, o None si no se deduce.

    En `textFree` con hueco y pista entre paréntesis ('He ___ (to be) seven')
    el diff compara el hueco con la forma correcta, de modo que la categoría
    sale bien pero la clase fina es aproximada. Es un límite conocido y por eso
    `skill` se guarda aparte, sin interpretar.
    """
    tipo = (tipo or "").strip()
    categoria = _categoria_del_skill(skill)
    if categoria == "orthographic":
        # La declara el generador y no hay nada que deducir: practicar cómo se
        # escribe una palabra es ortografía sea cual sea la forma del ejercicio.
        return ORTOGRAFIA
    if tipo == "textFree":
        return _clase_por_diff(enunciado or "", solucion or "")
    if tipo == "multiple" and isinstance(opciones, list):
        sol = (solucion or "").strip()
        clases = {clase_de_error(o.strip(), sol, categoria)
                  for o in opciones if isinstance(o, str) and o.strip() and o.strip() != sol}
        # Una sola clase entre todos los distractores: el contraste es univoco.
        return clases.pop() if len(clases) == 1 else None
    return None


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
