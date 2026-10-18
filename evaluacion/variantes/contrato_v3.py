#!/usr/bin/env python3
"""
contrato_v3.py -- las dos modificaciones del contrato que salieron del analisis
de las 40 declaraciones revisadas a ciegas, cada una por separado.

Por que estas dos y no otras
----------------------------
La reclasificacion a mano de las 40 declaraciones no anotadas (documentos/
revision_por_clase.md) localizo los fallos: siete de las ocho correcciones
incorrectas tocan una palabra funcional (preposicion, articulo, auxiliar,
relativo, conector o pronombre), y sobre ortografia (10 casos) y morfologia
(6 casos) no hay ni uno. Ademas, al comparar solo las declaraciones de una
unica palabra, la diferencia entre el contrato antiguo y el nuevo deja de ser
significativa (6/19 frente a 1/10, p = 0,37): lo que distingue a los dos
contratos no es que uno razone peor, sino que la regla de brevedad obliga al
nuevo a pronunciarse sobre palabras funcionales aisladas, que es donde el
juicio depende del contexto.

De ahi las dos modificaciones:

  arreglar_ejemplo(prompt)
      La unica demostracion entrada->salida del contrato enseñaba tres
      correcciones, dos de ellas malas: "travel in bus" -> "travel on bus"
      (lo correcto es "by bus") y una ficha con error:null que insertaba un
      articulo que el texto no necesita, contradiciendo ademas a la primera
      ficha y al corrected_text. Es decir, el unico ejemplo del prompt modelaba
      exactamente el fallo que luego medimos: juicios dudosos sobre palabras
      funcionales y una omision inventada. Esto es un defecto, no una
      manipulacion experimental, pero se mide aparte para poder atribuir.

  anadir_contencion(prompt)
      El contrato tiene once ejemplos de "marca esto" y ninguno de "no marques
      esto". La clausula añade el criterio que falta, dirigido a la clase de
      palabra donde estan los fallos, y deja fuera explicitamente la ortografia
      y la morfologia, que no fallan nunca y no conviene enfriar.

Las dos funciones abortan si no encuentran exactamente lo que esperan: mas vale
que la tanda no arranque a que corra midiendo un prompt que no es el que
creemos.

Los ejemplos de la clausula son inventados y de manual ("different to",
"at the weekend"), no salen del corpus: si vinieran de las redacciones
evaluadas estariamos filtrando la verdad-terreno dentro del prompt.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DIR = Path(__file__).resolve().parent
EJEMPLO = (DIR / "ejemplo_corregido.txt").read_text(encoding="utf-8")
CONTENCION = (DIR / "clausula_contencion.txt").read_text(encoding="utf-8")

MARCA_EJEMPLO = "    Here is an example of the input:"
MARCA_CONTENCION = "ONE ROW PER ERROR"


def _json_del_ejemplo(texto: str) -> dict:
    """Extrae y parsea el objeto JSON de la linea 'example of the output'."""
    i = texto.find("{")
    if i == -1:
        raise ValueError("el ejemplo no contiene ningun objeto JSON")
    return json.loads(texto[i:texto.rindex("}") + 1])


def arreglar_ejemplo(prompt: str) -> str:
    """Sustituye la demostracion defectuosa por la corregida."""
    i = prompt.find(MARCA_EJEMPLO)
    if i == -1:
        raise SystemExit(
            f"[contrato_v3] no encuentro {MARCA_EJEMPLO!r} en el prompt de "
            "correccion: el contrato ha cambiado. No sigo.")
    nuevo = prompt[:i] + EJEMPLO.rstrip() + "\n"
    # El ejemplo lleva un JSON dentro del prompt: si no es parseable, el modelo
    # aprende un formato invalido y la tanda no vale nada.
    datos = _json_del_ejemplo(EJEMPLO)
    fichas = datos["errors"]
    if len(fichas) != datos["errors_count"]["grammatical"]:
        raise SystemExit("[contrato_v3] el ejemplo corregido se contradice: "
                         "errors_count no cuadra con las fichas")
    if not any(f["error"] is None for f in fichas):
        raise SystemExit("[contrato_v3] el ejemplo corregido ya no ilustra el "
                         "mecanismo de omision (error: null)")
    # Cada correccion del ejemplo debe aparecer en corrected_text, que es lo que
    # fallaba en el original.
    for f in fichas:
        if f["correction"] and f["correction"] not in datos["corrected_text"]:
            raise SystemExit(
                f"[contrato_v3] la correccion {f['correction']!r} del ejemplo no "
                "aparece en corrected_text")
    return nuevo


def anadir_contencion(prompt: str) -> str:
    """Inserta la clausula de contencion antes de la demostracion final."""
    i = prompt.find(MARCA_EJEMPLO)
    if i == -1:
        raise SystemExit(
            f"[contrato_v3] no encuentro {MARCA_EJEMPLO!r}; no se donde poner "
            "la clausula de contencion. No sigo.")
    if MARCA_CONTENCION not in prompt:
        raise SystemExit(
            f"[contrato_v3] el prompt no contiene {MARCA_CONTENCION!r}: la "
            "clausula de contencion presupone el contrato con ancla. No sigo.")
    return (prompt[:i].rstrip() + "\n\n" + CONTENCION.strip() + "\n\n"
            + prompt[i:])


def clases_funcionales() -> set[str]:
    """
    Lexico cerrado usado para contar que declaraciones tocan palabra funcional.
    Es la medida primaria de la cata: es un recuento, no una tasa, y no
    necesita juicio humano.
    """
    return set("""
        in on at to of for with by from about into over under between through
        during after before against across among around behind below beside
        near since until upon within without off onto towards
        a an the this that these those some any no each every both all another
        is are was were be been being am have has had do does did
        will would shall should can could may might must
        which who whom whose what where when while and but because so although
        however therefore moreover besides though whereas or nor yet
        otherwise instead anyway furthermore nevertheless thus hence also then
        i you he she it we they me him her us them my your his its our their
    """.split())


def _palabras(campo: str | None) -> list[str]:
    if not campo:
        return []
    return [p for p in (re.sub(r"[^\w']", "", x).lower() for x in campo.split()) if p]


def toca_palabra_funcional(error: str | None, correccion: str | None) -> bool:
    """
    True si la declaracion se pronuncia sobre palabra funcional.

    Cuando los dos campos son sintagmas se comparan entre si y solo se miran las
    palabras que CAMBIAN, no las que el modelo ha copiado como contexto: el
    contrato antiguo citaba 2,7 palabras de media, asi que 'listen the music' ->
    'listen to the music' es una preposicion que falta, no una declaracion sobre
    'listen' y 'music'. Sin este paso el recuento favorece artificialmente al
    contrato que cita sintagmas.
    """
    cerrado = clases_funcionales()
    pe, pc = _palabras(error), _palabras(correccion)
    if len(pe) > 1 and len(pc) > 1:
        from difflib import SequenceMatcher
        cambian = []
        for etiqueta, i1, i2, j1, j2 in SequenceMatcher(None, pe, pc).get_opcodes():
            if etiqueta != "equal":
                cambian += pe[i1:i2] + pc[j1:j2]
        pal = cambian
    else:
        pal = pe + pc
    return bool(pal) and all(p in cerrado for p in pal)
