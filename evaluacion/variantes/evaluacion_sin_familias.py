#!/usr/bin/env python3
"""
evaluacion_sin_familias.py -- el contrato de produccion menos la clausula de
familias de error.

Motivacion
----------
La revision a ciegas de 40 declaraciones no anotadas (20 por contrato) dio este
reparto de veredictos:

    contrato antiguo   A 10/20   B 9/20   C 1/20
    contrato nuevo     A  7/20   B 6/20   C 7/20   (Fisher exacto p = 0,044)

donde C es "la correccion es incorrecta". Es decir: el contrato nuevo localiza
mucho mejor (F0,5 estricto 0,296 -> 0,421) pero se inventa correcciones que el
antiguo no se inventaba, y no son cuestion de estilo: son juicios gramaticales
confiados sobre palabras funcionales (fun -> funny, which -> that, have -> had)
y una omision fabricada donde no faltaba nada.

De las tres cosas que se anadieron al contrato, solo una reparte sospechosos sin
repartir cautela: el bloque WHAT TO LOOK FOR, que enumera cinco familias de
calco del espanol y manda buscarlas explicitamente. Las otras dos (el campo
"before" y la regla de una fila por error) cambian donde se escribe la respuesta,
no cuantos errores se cree ver. La hipotesis es por tanto que la clausula de
familias es la causa de la sobrecorreccion.

Un solo factor
--------------
Esta variante parte del prompt de produccion y le QUITA el bloque que va desde
"WHAT TO LOOK FOR" hasta justo antes de "WHERE THE ERROR IS". Todo lo demas se
mantiene identico: el modelo y las temperaturas de config.py, el esquema de
respuesta, el campo "before", la regla de una fila por error, la taxonomia de
tres tipos y la muestra. Si la precision sube y la localizacion no se mueve, la
clausula sobra; si la precision no sube, la hipotesis era falsa y el contrato se
queda como esta.

El recorte se hace por marcadores de texto, no por numeros de linea, y aborta si
no encuentra exactamente lo que espera: mas vale que la tanda no arranque a que
corra midiendo un prompt que no es el que creemos.

Uso
---
    # La cata dirigida de 10 redacciones (las mismas que ya estan medidas con
    # el contrato de produccion en resultados/evaluacion_20261017_211658.json)
    python evaluacion/variantes/evaluacion_sin_familias.py \
        --ids evaluacion/variantes/cata_sin_familias.txt \
        --split all --etapas correccion --sin-contraste

    # Y el corpus entero, si la cata lo justifica
    python evaluacion/variantes/evaluacion_sin_familias.py \
        --n 526 --l1 es,ca --split all --etapas correccion --sin-contraste
"""

from __future__ import annotations

import sys
from pathlib import Path

DIR_VARIANTES = Path(__file__).resolve().parent
DIR_MODULO = DIR_VARIANTES.parent
for ruta in (str(DIR_MODULO), str(DIR_VARIANTES)):
    if ruta not in sys.path:
        sys.path.insert(0, ruta)

import evaluacion as ev          # noqa: E402
from pipeline import Pipeline    # noqa: E402

INICIO = "WHAT TO LOOK FOR"
FIN = "WHERE THE ERROR IS"


def recortar(prompt: str) -> str:
    """Devuelve el prompt sin el bloque de familias. Aborta si no esta."""
    i = prompt.find(INICIO)
    j = prompt.find(FIN)
    if i == -1:
        raise SystemExit(
            f"[sin-familias] el prompt de correccion no contiene '{INICIO}': "
            "o ya se quito la clausula o el contrato ha cambiado. No sigo.")
    if j == -1 or j < i:
        raise SystemExit(
            f"[sin-familias] no encuentro '{FIN}' despues de '{INICIO}'; "
            "el recorte dejaria el prompt sin la regla del campo 'before'. "
            "No sigo.")
    return (prompt[:i].rstrip() + "\n\n" + prompt[j:]).strip() + "\n"


class PipelineSinFamilias(Pipeline):
    """Pipeline de produccion con el bloque de familias eliminado."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._longitudes = {}
        self._instalar_recorte()

    def _instalar_recorte(self) -> None:
        from teaching import tasks  # noqa: E402

        original = tasks.load_prompt

        def load_prompt_sin_familias(name: str) -> str:
            base = original(name)
            if name != "correction":
                return base
            recortado = recortar(base)
            self._longitudes = {"produccion": len(base),
                                "recortado": len(recortado),
                                "quitado": len(base) - len(recortado)}
            return recortado

        tasks.load_prompt = load_prompt_sin_familias

    def info(self) -> dict:
        datos = super().info()
        datos.update({
            "variante": "sin_familias",
            "intervencion": "se elimina del prompt de produccion el bloque "
                            "WHAT TO LOOK FOR (cinco familias de calco)",
            "factor_unico": "solo cambia el texto del prompt de correccion; "
                            "se conservan el campo 'before' y la regla de una "
                            "fila por error",
            "hipotesis": "la clausula de familias es la causa de la "
                         "sobrecorreccion medida en la revision a ciegas "
                         "(C 7/20 frente a 1/20, p = 0,044)",
            "longitudes_prompt": self._longitudes,
        })
        return datos


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ev.Pipeline = PipelineSinFamilias
    if "--salida" not in argv:
        from datetime import datetime
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        argv += ["--salida",
                 str(DIR_MODULO / "resultados" / f"sin_familias_{marca}.json")]
    print("[sin-familias] se quita del prompt de correccion el bloque "
          "WHAT TO LOOK FOR; el resto del contrato queda igual")
    return ev.main(argv)


if __name__ == "__main__":
    sys.exit(main())
