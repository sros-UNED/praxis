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


class AmbitoDeclarado(unittest.TestCase):
    """
    Solo se puntuan las tres categorias del contrato. Lo que queda fuera
    —puntuacion y mayusculas— no entra en ninguna metrica, ni a favor ni en
    contra: el contrato no tiene casilla donde expresarlo y no se puede exigir
    lo que no se puede decir. La exclusion tiene que ser simetrica.
    """

    def test_la_puntuacion_no_entra_por_ninguno_de_los_dos_lados(self):
        import metricas as m
        from corpus import Edicion
        dentro = lambda e: e.tipo in ("S", "MT", "RN")      # UP queda fuera

        oro = [Edicion(8, 11, "more", "S"),       # en ambito, detectada
               Edicion(26, 27, "", "UP"),         # FUERA, pero la detecta
               Edicion(45, 45, "for", "MT"),      # en ambito, omision detectada
               Edicion(12, 18, "persons", "RN")]  # en ambito, NO detectada
        det = [{"error": "mor", "correccion": "more", "tipo_sistema": "orthographic",
                "ini": 8, "fin": 11, "localizado": True},
               {"error": ",", "correccion": "", "tipo_sistema": "grammatical",
                "ini": 26, "fin": 27, "localizado": True},
               {"error": "", "correccion": "for", "tipo_sistema": "grammatical",
                "ini": 45, "fin": 45, "localizado": True},
               {"error": "use", "correccion": "uses", "tipo_sistema": "grammatical",
                "ini": 19, "fin": 22, "localizado": True}]
        r = m.emparejar(oro, det, en_ambito=dentro)

        self.assertEqual(r["n_oro"], 3, "la edicion de puntuacion no debe estar "
                                        "en el denominador")
        self.assertEqual(r["n_detectados"], 3, "acertar algo fuera de ambito no "
                                               "debe penalizar como declaracion de mas")
        self.assertEqual(r["laxo"]["tp"], 2)
        self.assertEqual(r["laxo"]["fp"], 1)   # solo el 'use'->'uses' inventado
        self.assertEqual(r["laxo"]["fn"], 1)   # solo el 'persons' no encontrado

    def test_sin_ambito_se_puntua_todo(self):
        """Por defecto no se filtra nada: el filtro es explicito."""
        import metricas as m
        from corpus import Edicion
        r = m.emparejar([Edicion(0, 1, "x", "UP")], [])
        self.assertEqual(r["n_oro"], 1)


class ParchesDelContrato(unittest.TestCase):
    """
    Las variantes parchean el prompt en memoria. Si un parche falla en silencio
    la tanda corre midiendo otro contrato y el informe parece legitimo, que es
    exactamente el fallo que costo 526 llamadas en octubre.
    """

    def setUp(self):
        sys.path.insert(0, str(DIR_MODULO / "variantes"))
        import contrato_v3
        self.c3 = contrato_v3
        self.prod = (DIR_REPO / "backend" / "prompts" / "correction.txt").read_text(
            encoding="utf-8")

    def _demostracion(self, prompt):
        linea = [l for l in prompt.splitlines() if "example of the output" in l][0]
        return json.loads(linea[linea.index("{"):linea.rindex("}") + 1])

    def test_la_demostracion_de_produccion_es_incoherente(self):
        # Documenta el defecto que motiva el cambio: la tercera ficha propone
        # insertar un articulo que no aparece en corrected_text.
        d = self._demostracion(self.prod)
        sueltas = [f for f in d["errors"]
                   if f["correction"] and f["correction"] not in d["corrected_text"]]
        self.assertTrue(sueltas, "si esto falla, el ejemplo ya se arreglo en "
                                 "produccion y esta prueba sobra")

    def test_el_ejemplo_corregido_es_coherente(self):
        d = self._demostracion(self.c3.arreglar_ejemplo(self.prod))
        for f in d["errors"]:
            if f["correction"]:
                self.assertIn(f["correction"], d["corrected_text"])
        self.assertTrue(any(f["error"] is None for f in d["errors"]),
                        "el ejemplo debe seguir ilustrando error: null")
        self.assertEqual(len(d["errors"]), d["errors_count"]["grammatical"])

    def test_la_contencion_conserva_el_resto_del_contrato(self):
        p = self.c3.anadir_contencion(self.prod)
        for marca in ("WHERE THE ERROR IS", "ONE ROW PER ERROR", '"before"'):
            self.assertIn(marca, p)
        self.assertLess(p.index("WHEN NOT TO FLAG"),
                        p.index("Here is an example of the input"))

    def test_los_parches_abortan_si_el_contrato_cambia(self):
        for fn in (self.c3.arreglar_ejemplo, self.c3.anadir_contencion):
            with self.assertRaises(SystemExit):
                fn("un prompt cualquiera sin las marcas esperadas")

    def test_palabra_funcional_mira_lo_que_cambia_no_lo_que_se_cita(self):
        f = self.c3.toca_palabra_funcional
        self.assertTrue(f("of", "for"))
        self.assertTrue(f(None, "and"))
        self.assertTrue(f("to", ""))
        # sintagma del contrato antiguo: lo que cambia es una preposicion
        self.assertTrue(f("listen the music", "listen to the music"))
        self.assertFalse(f("fun", "funny"))
        self.assertFalse(f("Cranberies", "Cranberries"))
        self.assertFalse(f("changed", "replaced"))
        self.assertFalse(f(None, None))


if __name__ == "__main__":
    unittest.main()
