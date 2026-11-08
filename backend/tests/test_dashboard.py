#!/usr/bin/env python3
"""
Pruebas de los números del dashboard del profesor.

El informe anterior giraba entero alrededor de los errores por 100 palabras.
Aquí el eje es la clase de error y la tasa queda como contexto, así que lo que
hay que comprobar es distinto: que el perfil por clase se parta bien, que el
reparto declare sobre cuántos ejercicios se calcula, y que la comparación con el
grupo se calle cuando no hay grupo suficiente.
"""

from __future__ import annotations

import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL",
                      f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'dash.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ.setdefault("LLM_LIMIT_ENABLED", "false")
os.environ["SEED_DEMO_COURSE"] = "false"

import models.database as md            # noqa: E402
from services import dashboard_service as ds, exercise_service  # noqa: E402

_ERRORES = [("have", "has", "grammatical"), ("recieve", "receive", "orthographic"),
            ("of", "on", "grammatical"), ("the", "", "grammatical"),
            (None, "a", "grammatical")]
_TAREAS = [{"skill": "Orthographic: spelling", "type": "multiple", "exercises": [
    {"exercise": "I ___ in you.", "solution": "believe",
     "options": ["beleive", "believe", "believee"]},
    {"exercise": "He got a ___.", "solution": "receipt",
     "options": ["reciept", "receipt", "receit"]}]}]


class _Escenario(unittest.TestCase):
    """Una clase con alumnos de verdad, construida una sola vez."""

    N_ALUMNOS = 12
    N_TEXTOS = 4

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)
        random.seed(11)
        db = md.SessionLocal()
        marca = id(cls)
        prof = md.User(email=f"p{marca}@t.es", password_hash="x", name="Profe",
                       role="teacher")
        otro = md.User(email=f"o{marca}@t.es", password_hash="x", name="Otra profe",
                       role="teacher")
        db.add_all([prof, otro])
        db.commit()
        curso = md.Course(name="2.º B", teacher_id=prof.id)
        db.add(curso)
        db.commit()
        alumnos = []
        for i in range(cls.N_ALUMNOS):
            a = md.User(email=f"a{marca}_{i}@t.es", password_hash="x",
                        name=f"Alumno {i}", role="student")
            db.add(a)
            db.commit()
            db.add(md.CourseEnrollment(course_id=curso.id, student_id=a.id))
            db.commit()
            for j in range(cls.N_TEXTOS):
                n = max(1, int(random.gauss(7 - j, 2)))
                errores = [dict(zip(("error", "correction", "type"),
                                    random.choice(_ERRORES))) for _ in range(n)]
                palabras = 150 + j * 20
                exercise_service.save_exercise_session(
                    db, user_id=a.id, topic="t", score=5.0, course_id=curso.id,
                    essay_id=f"E{j}", attempt=1,
                    responses={"original_text": " ".join(["word"] * palabras),
                               "level": "B1", "exercises": _TAREAS,
                               "started_at": f"2026-02-{10 + j * 4:02d}T10:00:00",
                               "correction": {"errors": errores}},
                    exercises=[{"question": f"q{k}", "order_index": k,
                                "student_answer": "x", "is_correct": 1 - k % 2}
                               for k in range(2)])
            alumnos.append(a)
        cls.prof_id, cls.otro_id = prof.id, otro.id
        cls.curso_id = curso.id
        cls.alumno_id = alumnos[0].id
        db.close()

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)

    def _dash(self, **kw):
        datos, err = ds.dashboard_alumno(self.db, self.alumno_id, self.prof_id, **kw)
        self.assertIsNone(err)
        return datos


class Dashboard(_Escenario):

    def test_trae_los_cinco_bloques(self):
        d = self._dash()
        for bloque in ("actividad", "mejora", "reparto", "evolucion", "grupo"):
            self.assertIn(bloque, d)
        self.assertEqual(d["curso"]["nombre"], "2.º B")

    def test_un_profesor_no_ve_al_alumno_de_otro(self):
        datos, err = ds.dashboard_alumno(self.db, self.alumno_id, self.otro_id)
        self.assertIsNone(datos)
        self.assertIn("permiso", err)

    def test_la_mejora_parte_las_redacciones_por_la_mitad(self):
        """Con cuatro textos, dos y dos; no un corte fijo que deje fuera el medio."""
        m = self._dash()["mejora"]
        self.assertTrue(m["disponible"])
        self.assertEqual(m["n_primeras"], self.N_TEXTOS // 2)
        self.assertEqual(m["n_ultimas"], self.N_TEXTOS - self.N_TEXTOS // 2)
        self.assertEqual(len(m["clases"]), 6)

    def test_la_mejora_da_recuento_y_tasa(self):
        """La tasa para comparar, el recuento para saber de cuántos se habla."""
        c = self._dash()["mejora"]["clases"][0]
        self.assertIsInstance(c["primeras_n"], int)
        self.assertIsInstance(c["primeras_tasa"], float)
        self.assertEqual(c["nombre"], ds.NOMBRE_CLASE[c["clase"]])

    def test_el_reparto_declara_sobre_cuantos_ejercicios_se_calcula(self):
        """
        De los de rellenar huecos no se deduce qué practican. Fingir que están
        todos daría un reparto falso.
        """
        r = self._dash()["reparto"]
        self.assertLessEqual(r["ejercicios_con_clase"], r["ejercicios_total"])
        self.assertEqual(sum(c["errores"] for c in r["clases"]), r["errores_total"])

    def test_la_evolucion_lleva_la_longitud_junto_a_la_tasa(self):
        """
        Las dos juntas o ninguna: una tasa que baja mientras el texto encoge no
        es una mejora, es un alumno que ha dejado de arriesgar.
        """
        ev = self._dash()["evolucion"]
        self.assertEqual(len(ev), self.N_TEXTOS)
        for punto in ev:
            self.assertIn("palabras", punto)
            self.assertIn("e100", punto)
        self.assertEqual([p["orden"] for p in ev], list(range(1, self.N_TEXTOS + 1)))

    def test_el_grupo_se_compara_con_su_clase(self):
        g = self._dash()["grupo"]
        self.assertTrue(g["disponible"])
        self.assertEqual(g["n_alumnos"], self.N_ALUMNOS)
        self.assertLessEqual(g["q1"], g["mediana"])
        self.assertLessEqual(g["mediana"], g["q3"])
        self.assertEqual(len(g["e100_grupo"]), self.N_ALUMNOS)

    def test_el_minimo_de_alumnos_lo_elige_el_profesor(self):
        self.assertTrue(self._dash(min_alumnos=5)["grupo"]["disponible"])
        apretado = self._dash(min_alumnos=self.N_ALUMNOS + 5)["grupo"]
        self.assertFalse(apretado["disponible"])
        self.assertIn("hacen falta", apretado["motivo"])

    def test_la_diferencia_con_el_grupo_va_por_clase(self):
        por_clase = self._dash()["grupo"]["por_clase"]
        self.assertTrue(por_clase)
        for c in por_clase:
            self.assertIn(c["clase"], ds.NOMBRE_CLASE)
            if c["alumno"] is not None:
                self.assertAlmostEqual(c["diferencia"],
                                       round(c["alumno"] - c["mediana_grupo"], 2), places=2)


class CasosLimite(_Escenario):
    N_ALUMNOS = 3
    N_TEXTOS = 1

    def test_con_una_sola_redaccion_no_hay_mejora_que_mostrar(self):
        m = self._dash()["mejora"]
        self.assertFalse(m["disponible"])
        self.assertIn("dos redacciones", m["motivo"])

    def test_con_una_clase_pequena_no_se_compara_y_se_dice_por_que(self):
        g = self._dash()["grupo"]
        self.assertFalse(g["disponible"])
        self.assertIn("redacciones", g["motivo"])
        self.assertEqual(g["min_alumnos"], ds.MIN_ALUMNOS_GRUPO)


if __name__ == "__main__":
    unittest.main()
