#!/usr/bin/env python3
"""
Pruebas del paso de la corrección a tablas consultables.

Por qué existen
---------------
El texto del alumno y los errores señalados vivían dentro de un campo de texto
con un JSON que rellenaba el frontend. Tres cosas tienen que cumplirse ahora y se
comprueban aquí:

  1. La clase lingüística de cada error se deduce bien de la forma de los campos,
     sin preguntarle nada al modelo. Es el dato que permite comparar la mejora
     por clase de error en el estudio de aula.
  2. Una sesión sin lista de errores deja `error_count` NULO, no cero. «No se
     sabe» y «no hubo errores» son cosas distintas y confundirlas es lo que
     producía huecos silenciosos en el informe del profesor.
  3. Un fallo normalizando no puede costarle al alumno su sesión.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL",
                      f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'norm.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ["SEED_DEMO_COURSE"] = "false"

import models.database as md  # noqa: E402
from services import exercise_service, normalizacion  # noqa: E402


class ClaseDeError(unittest.TestCase):
    """La frontera entre clases, con los casos que importan."""

    def test_omision_y_palabra_sobrante_salen_de_la_forma_del_campo(self):
        self.assertEqual(normalizacion.clase_de_error(None, "and"), "falta")
        self.assertEqual(normalizacion.clase_de_error("", "It"), "falta")
        self.assertEqual(normalizacion.clase_de_error("to", ""), "sobra")

    def test_la_ortografia_la_marca_la_etiqueta_del_sistema(self):
        self.assertEqual(
            normalizacion.clase_de_error("recieve", "receive", "orthographic"), "ortografia")

    def test_formas_de_la_misma_palabra_son_flexion(self):
        for a, b in (("go", "goes"), ("child", "children"), ("happy", "happily"),
                     ("have", "had"), ("fun", "funny")):
            self.assertEqual(normalizacion.clase_de_error(a, b), "flexion", f"{a}->{b}")

    def test_cambiar_de_palabra_no_es_flexion(self):
        for a, b in (("of", "for"), ("in", "by"), ("in", "on"), ("which", "that"),
                     ("assist", "attend"), ("a", "the")):
            self.assertEqual(normalizacion.clase_de_error(a, b), "equivocada", f"{a}->{b}")

    def test_las_mismas_palabras_en_otro_orden_son_orden(self):
        self.assertEqual(normalizacion.clase_de_error("a car red", "a red car"), "orden")
        self.assertEqual(
            normalizacion.clase_de_error("I like very much this city",
                                         "I like this city very much"), "orden")

    def test_toda_clase_devuelta_es_una_de_las_declaradas(self):
        casos = [(None, "x"), ("x", ""), ("recieve", "receive"), ("go", "goes"),
                 ("a b", "b a"), ("of", "for"), ("zzz", "qqq")]
        for a, b in casos:
            self.assertIn(normalizacion.clase_de_error(a, b), normalizacion.CLASES)


class NormalizarUnaSesion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        u = md.User(email=f"n{id(self)}@t.es", password_hash="x", name="N", role="student")
        self.db.add(u)
        self.db.commit()
        self.uid = u.id

    def _guardar(self, responses):
        s, err = exercise_service.save_exercise_session(
            self.db, user_id=self.uid, topic="t", score=1.0, responses=responses,
            essay_id="E", attempt=1)
        self.assertIsNone(err)
        return s

    def _essay(self, session_id):
        return self.db.query(md.Essay).filter(md.Essay.session_id == session_id).first()

    def test_la_redaccion_y_sus_errores_acaban_en_tablas(self):
        s = self._guardar({
            "original_text": "I goed to the school",
            "corrected_text": "I went to school",
            "level": "B1",
            "correction": {"errors": [
                {"error": "goed", "correction": "went", "type": "grammatical"},
                {"error": "the", "correction": "", "type": "grammatical"},
                {"error": None, "correction": "do", "type": "grammatical"},
            ]},
        })
        e = self._essay(s["id"])
        self.assertIsNotNone(e)
        self.assertEqual(e.word_count, 5)
        self.assertEqual(e.level, "B1")
        self.assertEqual(e.error_count, 3)
        clases = sorted(x.error_class for x in e.errors)
        self.assertEqual(clases, ["equivocada", "falta", "sobra"])

    def test_tambien_acepta_los_errores_en_primer_nivel(self):
        """Un cliente puede declararlos sin envolverlos en `correction`."""
        s = self._guardar({"original_text": "I goed", "errors": [
            {"error": "goed", "correction": "went", "type": "grammatical"}]})
        self.assertEqual(self._essay(s["id"]).error_count, 1)

    def test_sin_lista_de_errores_el_recuento_es_nulo_no_cero(self):
        """
        Las sesiones anteriores al frontend que guarda la corrección completa no
        traen los errores. Decir que tuvieron cero seria inventarse un dato.
        """
        s = self._guardar({"original_text": "I goed to the school",
                           "errors_count": {"grammatical": 3}})
        e = self._essay(s["id"])
        self.assertIsNotNone(e)
        self.assertIsNone(e.error_count)
        self.assertEqual(len(e.errors), 0)

    def test_sin_texto_no_se_crea_redaccion(self):
        s = self._guardar({"step": "finished"})
        self.assertIsNone(self._essay(s["id"]))

    def test_el_blob_se_conserva(self):
        """No se borra nada: las dos formas conviven durante la transición."""
        s = self._guardar({"original_text": "texto", "level": "B2"})
        fila = self.db.query(md.ExerciseSession).filter(
            md.ExerciseSession.id == s["id"]).first()
        self.assertIn("original_text", fila.responses)

    def test_un_fallo_normalizando_no_tumba_la_sesion(self):
        # El `assertLogs` cumple dos funciones: comprueba que el fallo queda
        # registrado (si no se registrara, seria un error silencioso) y se traga
        # el traceback para que no aparezca en la salida de la suite.
        with mock.patch.object(normalizacion, "normalizar", side_effect=RuntimeError("boom")):
            with self.assertLogs("services.exercise_service", level="ERROR") as reg:
                s = self._guardar({"original_text": "texto"})
        self.assertIsNotNone(s["id"])
        self.assertIsNone(self._essay(s["id"]))
        self.assertIn("No se pudo normalizar", "\n".join(reg.output))


if __name__ == "__main__":
    unittest.main()
