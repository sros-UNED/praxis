#!/usr/bin/env python3
"""
Pruebas de la exportación para el análisis del estudio de aula.

Dos cosas que tienen que cumplirse y que no se ven mirando el fichero por
encima: que la medida de uso (la dosis) cuente lo que dice que cuenta, y que de
la exportación no se pueda sacar quién es cada alumno.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import os
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL",
                      f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'exp.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ["SEED_DEMO_COURSE"] = "false"

import models.database as md  # noqa: E402
from services import analytics_service as an  # noqa: E402
from services import exercise_service, research_export_service as rx  # noqa: E402

_TAREAS = [{
    "skill": "Orthographic: spelling", "type": "multiple",
    "exercises": [{"exercise": "I ___ in you.", "solution": "believe",
                   "options": ["beleive", "believe", "believee"]},
                  {"exercise": "He got a ___.", "solution": "receipt",
                   "options": ["reciept", "receipt", "receit"]}],
}]


class Exportacion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        marca = id(self)
        self.nombre = f"Nombre Apellido {marca}"
        self.correo = f"alumno.real.{marca}@colegio.es"
        prof = md.User(email=f"prof{marca}@t.es", password_hash="x",
                       name=f"Profesora {marca}", role="teacher")
        alu = md.User(email=self.correo, password_hash="x", name=self.nombre, role="student")
        self.db.add_all([prof, alu])
        self.db.commit()
        curso = md.Course(name="1A", teacher_id=prof.id)
        self.db.add(curso)
        self.db.commit()
        self.db.add(md.CourseEnrollment(course_id=curso.id, student_id=alu.id))
        self.db.commit()
        self.prof, self.alu, self.curso = prof, alu, curso

    def _sesion(self, essay_id, dia=None, aciertos=2, preguntas=2):
        responses = {
            "original_text": "I goed to the school and I am agree with you today my friend",
            "level": "B1", "exercises": _TAREAS,
            "correction": {"errors": [{"error": "goed", "correction": "went",
                                       "type": "grammatical"}]},
        }
        if dia is not None:
            responses["started_at"] = (datetime(2026, 3, 1) + timedelta(days=dia)).isoformat()
        ejercicios = [{"question": f"q{j}", "order_index": j, "student_answer": "x",
                       "is_correct": 1 if j < aciertos else 0} for j in range(preguntas)]
        s, err = exercise_service.save_exercise_session(
            self.db, user_id=self.alu.id, topic="t", score=5.0, course_id=self.curso.id,
            essay_id=essay_id, attempt=1, responses=responses, exercises=ejercicios)
        self.assertIsNone(err)
        return s

    def _paquete(self, include_texts=False):
        datos, err = an.course_analytics(self.db, self.curso.id, self.prof.id)
        self.assertIsNone(err)
        return datos, zipfile.ZipFile(rx.course_dataset_zip(datos, include_texts))

    def test_el_paquete_trae_la_dosis(self):
        self._sesion("E1")
        _, z = self._paquete()
        self.assertIn("dose.csv", z.namelist())
        self.assertIn("dose.csv", z.read("codebook.md").decode())

    def test_la_dosis_cuenta_dias_distintos_y_no_sesiones(self):
        """
        Diez redacciones en una tarde no son diez días de práctica, y para un
        efecto de aprendizaje la diferencia importa.
        """
        self._sesion("E1", dia=0)
        self._sesion("E2", dia=0)
        self._sesion("E3", dia=5)
        datos, _ = self._paquete()
        dosis = datos["students"][0]["dose"]
        self.assertEqual(dosis["n_texts"], 3)
        self.assertEqual(dosis["n_active_days"], 2)
        self.assertEqual(dosis["span_days"], 5)

    def test_la_dosis_cuadra_con_lo_respondido(self):
        self._sesion("E1", aciertos=1, preguntas=2)
        dosis = self._paquete()[0]["students"][0]["dose"]
        self.assertEqual(dosis["n_questions"], 2)
        self.assertEqual(dosis["n_corrected"], 2)
        self.assertEqual(dosis["n_correct"], 1)
        self.assertEqual(dosis["exercise_accuracy_pct"], 50.0)
        self.assertEqual(dosis["classes_practised"], "ortografia")

    def test_un_alumno_sin_uso_no_desaparece_de_la_exportacion(self):
        """
        Quien no usó el sistema es un dato del estudio, no una fila que sobre:
        si solo se exporta a quien lo usó, la dosis cero no existe y la relación
        entre uso y mejora sale sesgada.
        """
        datos, z = self._paquete()
        codigos = [f.split(",")[0] for f in
                   z.read("dose.csv").decode().strip().split("\n")[1:]]
        self.assertEqual(codigos, [datos["students"][0]["code"]])
        self.assertEqual(datos["students"][0]["dose"]["n_texts"], 0)

    def test_no_se_filtra_quien_es_el_alumno(self):
        self._sesion("E1")
        datos, z = self._paquete(include_texts=True)
        todo = "\n".join(z.read(n).decode() for n in z.namelist())
        for identificador in (self.nombre, self.correo, "colegio.es",
                              str(self.alu.id) + "@"):
            self.assertNotIn(identificador, todo)
        self.assertIn(datos["students"][0]["code"], todo)

    def test_el_seudonimo_es_estable_y_propio_de_cada_alumno(self):
        otro = md.User(email=f"otro{id(self)}@t.es", password_hash="x", name="Otro",
                       role="student")
        self.db.add(otro)
        self.db.commit()
        from unittest import mock

        habitual = an.pseudonym(self.alu.id)
        # Estable: el mismo alumno sale con el mismo código en dos exportaciones,
        # que es lo que permite seguirlo a lo largo del curso.
        self.assertEqual(habitual, an.pseudonym(self.alu.id))
        self.assertNotEqual(habitual, an.pseudonym(otro.id))
        # Y depende de una sal: sin ella, reconstruir la correspondencia sería
        # cuestión de probar los id uno a uno.
        with mock.patch.dict(os.environ, {"ANALYTICS_SALT": "otra-sal-distinta"}):
            con_otra_sal = an.pseudonym(self.alu.id)
        self.assertNotEqual(habitual, con_otra_sal)


if __name__ == "__main__":
    unittest.main()
