"""
Clases lingüísticas de error, deducidas de la forma de la corrección.

Vive aquí y no en `services/` porque no toca la base de datos y la necesitan
dos sitios que no deben depender el uno del otro: el guardado de sesiones, que
clasifica cada error detectado, y el generador de ejercicios, que reparte las
tareas entre las clases que el alumno ha fallado.

La clase NO se le pregunta al modelo: se deduce de cómo es la corrección.
"""

from __future__ import annotations

import logging
import re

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


# ---------------------------------------------------------------------------
# Reparto de los ejercicios entre las clases de error
#
# Hasta ahora al generador se le mandaba el recuento por las tres categorías de
# la pantalla y se le pedían siempre tres ejercicios. Con el 86 % de los errores
# en «grammatical», ese recuento no distingue una errata de un problema de
# concordancia, así que el modelo se quedaba sin criterio: o se agarraba a las
# frases del alumno o se inventaba una categoría plausible que no era la suya.
#
# Lo que sí es fiable es la CLASE. Medido sobre 526 redacciones, el sistema
# encuentra uno de cada tres errores de palabra equivocada (recall 0,32) pero
# acierta en 83 de cada 100 alumnos al decir «este falla en eso» (cobertura
# 0,83). Para decidir qué practicar, la clase es un dato sólido; la palabra
# concreta, no.

# 1/recall de cada clase, medido sobre las 526 redacciones del FCE. Multiplicar
# lo detectado por este factor reconstruye lo que el alumno probablemente hizo:
# validado estimando los factores en las 440 de entrenamiento y aplicándolos a
# las 86 restantes, el error medio del reparto baja de 5,08 a 1,83 puntos.
FACTOR_POR_RECALL = {
    SOBRA: 3.66,        # recall 0,27: de cada cuatro, se ve uno
    EQUIVOCADA: 3.12,   # recall 0,32
    FALTA: 2.75,        # recall 0,36
    ORDEN: 1.86,        # recall 0,54
    FLEXION: 1.76,      # recall 0,57
    ORTOGRAFIA: 1.18,   # recall 0,85: casi todos
}

# Clases en las que el sistema es más ciego: cuando NO ve ninguna, es donde hay
# más probabilidad de que haya errores sin detectar. Sirven para completar
# cuando lo detectado no da para llenar los ejercicios, y es lo contrario de
# elegir al azar.
CLASES_CIEGAS = (SOBRA, FALTA, ORDEN)

MAX_EJERCICIOS = 3
UMBRAL_POCOS_ERRORES = 3     # con esto o menos, un solo ejercicio y enhorabuena
MIN_PALABRAS_PARA_FELICITAR = 50


def reparto_de_ejercicios(errores, n_palabras: int = 0) -> dict:
    """
    Decide cuántos ejercicios generar y de qué clase.

    Devuelve {"n_ejercicios", "clases", "pocos_errores", "perfil"}. `clases` va
    ordenada de más a menos peso: es lo que se le pide practicar al generador,
    en ese orden.

    Con tres errores o menos en un texto de cierta longitud se genera UN solo
    ejercicio y se felicita al alumno. Tres errores no son un diagnóstico, y
    nueve ítems sacados de un error acaban siendo nueve veces la misma palabra.
    La longitud importa: tres errores en 300 palabras es excelente y en 40 no,
    así que por debajo de 50 palabras no se felicita a nadie.
    """
    cuenta: dict = {}
    for e in errores or []:
        if not isinstance(e, dict):
            continue
        clase = clase_de_error(e.get("error"), e.get("correction"), e.get("type"))
        cuenta[clase] = cuenta.get(clase, 0) + 1

    total = sum(cuenta.values())
    pocos = total <= UMBRAL_POCOS_ERRORES and n_palabras >= MIN_PALABRAS_PARA_FELICITAR

    # Perfil corregido: lo detectado de cada clase, por su factor.
    perfil = {c: n * FACTOR_POR_RECALL.get(c, 2.0) for c, n in cuenta.items()}
    orden = sorted(perfil, key=lambda c: (-perfil[c], c))

    n = 1 if (pocos or total == 0) else min(MAX_EJERCICIOS, max(1, len(orden)))
    clases = orden[:n]

    # Si lo detectado no da para tantos ejercicios, se completa por donde el
    # sistema ve menos, no al azar.
    for c in CLASES_CIEGAS:
        if len(clases) >= n:
            break
        if c not in clases:
            clases.append(c)

    suma = sum(perfil.values()) or 1.0
    return {
        "n_ejercicios": n,
        "clases": clases,
        "pocos_errores": pocos,
        "perfil": {c: round(v / suma, 3) for c, v in sorted(
            perfil.items(), key=lambda kv: -kv[1])},
    }
