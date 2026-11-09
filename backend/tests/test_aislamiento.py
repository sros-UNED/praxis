"""
La suite no puede tocar la base de desarrollo.

Esta prueba existe porque ya pasó: durante un tiempo el aislamiento dependía
de qué fichero cargase `unittest discover` primero, y al añadir uno que
alfabéticamente iba delante la suite entera empezó a escribir en
backend/instance/teacher_ai.db. Nadie se enteró hasta que una prueba de otra
cosa empezó a fallar por los datos acumulados.

Si este fichero falla, NO lo arregles cambiándole el umbral: busca qué módulo
importa models.database antes de que tests/__init__.py haya fijado la ruta.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import models.database as md  # noqa: E402

BASE_DE_TRABAJO = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "instance", "teacher_ai.db")


class Aislamiento(unittest.TestCase):

    def test_la_suite_no_apunta_a_la_base_de_desarrollo(self):
        en_uso = md.engine.url.database or ""
        self.assertNotEqual(os.path.abspath(en_uso), os.path.abspath(BASE_DE_TRABAJO),
                            f"la suite está escribiendo en la base de trabajo: {en_uso}")

    def test_la_base_de_pruebas_es_temporal(self):
        en_uso = md.engine.url.database or ""
        self.assertIn("teacherai_pruebas_", en_uso,
                      f"se esperaba la base temporal de tests/__init__.py, y es {en_uso}")

    def test_no_quedan_datos_de_pruebas_en_la_base_de_desarrollo(self):
        """
        Mira la base de verdad, no la de pruebas.

        Los correos @t.es solo los crean las pruebas. Si aparecen ahí, alguien
        ha vuelto a escribir donde no debía. Se salta si no hay base de
        desarrollo, que es lo normal en un servidor de integración.
        """
        if not os.path.exists(BASE_DE_TRABAJO):
            self.skipTest("no hay base de desarrollo en esta máquina")
        import sqlite3
        con = sqlite3.connect(f"file:{BASE_DE_TRABAJO}?mode=ro", uri=True)
        try:
            n = con.execute("select count(*) from users where email like '%@t.es'").fetchone()[0]
        except sqlite3.OperationalError:
            self.skipTest("la base de desarrollo no tiene tabla de usuarios")
        finally:
            con.close()
        self.assertEqual(n, 0, f"hay {n} usuarios de prueba en la base de desarrollo")


if __name__ == "__main__":
    unittest.main()
