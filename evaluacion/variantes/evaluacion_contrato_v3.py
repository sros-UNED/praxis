#!/usr/bin/env python3
"""
evaluacion_contrato_v3.py -- mide las dos modificaciones de contrato_v3.py, por
separado o juntas, sin tocar el prompt de produccion.

    --cambio ejemplo      solo sustituye la demostracion defectuosa
    --cambio contencion   solo añade la clausula de contencion
    --cambio ambos        las dos (es lo que iria a produccion si funcionan)

Uso
---
    # 1. Control: el contrato de produccion sobre la cata de diez
    python evaluacion/evaluacion.py \
        --ids evaluacion/variantes/cata_sin_familias.txt \
        --split all --etapas correccion --sin-contraste --guardar-crudo \
        --salida evaluacion/resultados/cata_control.json

    # 2. Solo el ejemplo arreglado
    python evaluacion/variantes/evaluacion_contrato_v3.py --cambio ejemplo \
        --ids evaluacion/variantes/cata_sin_familias.txt \
        --split all --etapas correccion --sin-contraste --guardar-crudo

    # 3. Ejemplo arreglado mas clausula de contencion
    python evaluacion/variantes/evaluacion_contrato_v3.py --cambio ambos \
        --ids evaluacion/variantes/cata_sin_familias.txt \
        --split all --etapas correccion --sin-contraste --guardar-crudo

Treinta llamadas en total. La medida primaria no es la precision (con 358
ediciones de oro tiene un margen de unos ocho puntos y no decide nada), sino la
proporcion de declaraciones que se pronuncian sobre palabra funcional, que es un
recuento y se cuenta sin juicio humano con contrato_v3.toca_palabra_funcional.
La secundaria son las siete correcciones que la revision a ciegas marco como
incorrectas: siete de las diez redacciones de la cata contienen una.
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
import contrato_v3               # noqa: E402

CAMBIO = "ambos"   # lo fija main() antes de instanciar el pipeline


class PipelineContratoV3(Pipeline):
    """Pipeline de produccion con el ejemplo arreglado y/o la contencion."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._longitudes = {}
        self._instalar()

    def _instalar(self) -> None:
        from teaching import tasks  # noqa: E402

        original = tasks.load_prompt

        def load_prompt_v3(name: str) -> str:
            base = original(name)
            if name != "correction":
                return base
            p = base
            # El orden importa: la contencion se inserta justo antes de la
            # demostracion, asi que se añade primero y el ejemplo se sustituye
            # despues, sobre el texto ya ampliado.
            if CAMBIO in ("contencion", "ambos"):
                p = contrato_v3.anadir_contencion(p)
            if CAMBIO in ("ejemplo", "ambos"):
                p = contrato_v3.arreglar_ejemplo(p)
            self._longitudes = {"produccion": len(base), "variante": len(p)}
            return p

        tasks.load_prompt = load_prompt_v3

    def info(self) -> dict:
        datos = super().info()
        datos.update({
            "variante": f"contrato_v3:{CAMBIO}",
            "intervencion": {
                "ejemplo": "se sustituye la demostracion entrada->salida, que "
                           "enseñaba dos correcciones malas sobre palabras "
                           "funcionales y una omision inventada",
                "contencion": "se añade el criterio de cuando NO marcar, "
                              "dirigido a las palabras funcionales, dejando "
                              "fuera ortografia y morfologia",
                "ambos": "las dos a la vez",
            }[CAMBIO],
            "factor_unico": CAMBIO != "ambos",
            "motivacion": "siete de las ocho correcciones incorrectas de la "
                          "revision a ciegas tocan palabra funcional; sobre "
                          "ortografia y morfologia no hay ninguna",
            "longitudes_prompt": self._longitudes,
        })
        return datos


def main(argv=None) -> int:
    global CAMBIO
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--cambio" in argv:
        i = argv.index("--cambio")
        CAMBIO = argv[i + 1]
        del argv[i:i + 2]
        if CAMBIO not in ("ejemplo", "contencion", "ambos"):
            print(f"error: --cambio debe ser ejemplo, contencion o ambos "
                  f"(recibido {CAMBIO!r})", file=sys.stderr)
            return 2
    ev.Pipeline = PipelineContratoV3
    if "--salida" not in argv:
        from datetime import datetime
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        argv += ["--salida",
                 str(DIR_MODULO / "resultados" / f"v3_{CAMBIO}_{marca}.json")]
    print(f"[contrato_v3] cambio={CAMBIO}; el prompt de produccion no se toca, "
          "se parchea en memoria durante la medicion")
    return ev.main(argv)


if __name__ == "__main__":
    sys.exit(main())
