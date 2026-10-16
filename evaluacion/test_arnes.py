#!/usr/bin/env python3
"""
Pruebas de regresion del arnes de evaluacion.

No llaman a ningun proveedor: sustituyen la unica funcion que sale a la red
(`llm.client.complete_text`) y dejan intacta toda la cadena que hay por encima
(teaching.tasks -> config.temperature_for -> llm.client.complete_json -> el
envoltorio de instrumentacion del arnes).

Por que existen
---------------
El 16/10/2026 una tanda de 526 llamadas se perdio entera. Al anadir temperatura
por tarea, el backend empezo a pasar `temperature=` al cliente; el envoltorio
con el que el arnes instrumenta las llamadas tenia la firma cerrada y las 526
fallaron con TypeError. Peor aun: el arnes escribio un informe con ceros, que
parecia una medicion legitima.

De ahi las dos pruebas:
  1. El envoltorio deja pasar cualquier parametro que el backend anada.
  2. Si fallan las primeras llamadas, la ejecucion aborta y NO escribe informe.

Uso:
    teacher/bin/python -m unittest discover -s evaluacion -p 'test_*.py'
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

DIR_MODULO = Path(__file__).resolve().parent
DIR_REPO = DIR_MODULO.parent
for ruta in (str(DIR_MODULO), str(DIR_REPO / "backend")):
    if ruta not in sys.path:
        sys.path.insert(0, ruta)

os.environ.setdefault("OPENAI_API_KEY", "clave-de-prueba")
os.environ.setdefault("JWT_SECRET_KEY", "clave-de-prueba-suficientemente-larga")

RESPUESTA = json.dumps({
    "corrected_text": "The answer is correct.",
    "errors": [{"error": "are", "type": "grammatical",
                "correction": "is", "description": "concordancia"}],
    "errors_count": {"grammatical": 1, "orthographic": 0, "connectors": 0},
    "level": "B2", "level_explanation": "x", "first_evaluation": "x",
    "answer": "x", "evaluation": "x",
})


class ArnesContraBackend(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["DATABASE_URL"] = f"sqlite:///{self.tmp}/arnes.db"
        self.salida = f"{self.tmp}/informe.json"

    def test_el_envoltorio_deja_pasar_la_temperatura(self):
        """La temperatura por tarea debe llegar intacta al cliente real."""
        import llm.client as cliente
        import evaluacion as ev

        visto = []

        def falso(system_prompt, user_prompt, json_mode=False, temperature=None):
            visto.append(temperature)
            return RESPUESTA

        original = cliente.complete_text
        cliente.complete_text = falso
        try:
            ev.main(["--n", "2", "--l1", "es,ca", "--split", "dev",
                     "--etapas", "correccion", "--salida", self.salida,
                     "--silencioso"])
        finally:
            cliente.complete_text = original

        self.assertEqual(len(visto), 2, "no se ha llamado al cliente dos veces")
        # correction esta fijada a 0.0 en config._TASK_TEMPERATURE_DEFAULTS.
        self.assertTrue(all(t == 0.0 for t in visto),
                        f"la temperatura no llego bien al cliente: {visto}")

        informe = json.loads(Path(self.salida).read_text(encoding="utf-8"))
        etapas = [b["etapas"]["correccion"] for b in informe["por_redaccion"]]
        self.assertTrue(all(e["ok"] for e in etapas), "alguna etapa fallo")
        self.assertEqual(informe["meta"]["advertencias"], [])
        self.assertTrue(
            all(b["metricas"]["deteccion"]["n_detectados"] == 1
                for b in informe["por_redaccion"]),
            "no se han contabilizado los errores declarados",
        )

    def test_aborta_y_no_escribe_informe_si_fallan_todas(self):
        """Un informe de ceros parece una medicion; no debe llegar a escribirse."""
        import pipeline
        import evaluacion as ev

        original = pipeline.Pipeline.correccion
        pipeline.Pipeline.correccion = lambda self, texto: pipeline.Respuesta(
            "correccion", False, 0.0, error="TypeError: firma incompatible")
        try:
            with self.assertRaises(SystemExit) as caso:
                ev.main(["--n", "20", "--l1", "es,ca", "--split", "dev",
                         "--etapas", "correccion", "--dry-run",
                         "--salida", self.salida, "--silencioso"])
        finally:
            pipeline.Pipeline.correccion = original

        self.assertIn("ABORTADO", str(caso.exception))
        self.assertIn("firma incompatible", str(caso.exception))
        self.assertFalse(Path(self.salida).exists(),
                         "se ha escrito un informe pese a fallar todas las llamadas")


if __name__ == "__main__":
    unittest.main()
