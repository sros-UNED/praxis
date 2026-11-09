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
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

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


class SinDesglose(unittest.TestCase):
    """
    Redacciones de las que no consta la lista de errores, error a error.

    Pasa en producción: si el modelo no devuelve la lista, `essays.error_count`
    queda nulo y solo hay, como mucho, un total. Esas redacciones no pueden
    entrar en lo que se cuenta por clase, porque aportarían palabras al
    denominador y ningún error al numerador: la tasa bajaría sola y el alumno
    parecería mejorar por una redacción que no se registró.
    """

    def _texto(self, tid, palabras, fuente):
        return {"text_id": tid, "word_count": palabras, "is_rewrite": 0,
                "submitted_at": f"2026-03-{tid:02d}T10:00:00",
                "metric_source": fuente, "error_count": None,
                "e100": None}

    def _errores(self, tid, n, clase="ortografia"):
        return [{"text_id": tid, "error_class": clase} for _ in range(n)]

    def test_una_redaccion_sin_lista_no_diluye_la_tasa(self):
        # Dos redacciones con lista, 10 errores por cada 100 palabras, y una
        # tercera sin lista metida en medio. La tasa tiene que seguir siendo 10.
        textos = [self._texto(1, 100, "tables"), self._texto(2, 100, "errors_count"),
                  self._texto(3, 100, "tables")]
        errores = self._errores(1, 10) + self._errores(3, 10)
        m = ds._mejora(textos, errores)
        orto = next(c for c in m["clases"] if c["clase"] == "ortografia")
        # Sin el filtro serían 20 errores entre 300 palabras: 6,67 en vez de 10.
        self.assertEqual(orto["primeras_tasa"], 10.0)
        self.assertEqual(orto["ultimas_tasa"], 10.0)
        self.assertEqual(m["n_sin_desglose"], 1)

    def test_con_una_sola_redaccion_desglosada_se_dice_por_que(self):
        textos = [self._texto(1, 100, "tables"),
                  self._texto(2, 100, "tables_no_errors"),
                  self._texto(3, 100, "errors_count")]
        m = ds._mejora(textos, self._errores(1, 5))
        self.assertFalse(m["disponible"])
        self.assertIn("registrados uno a uno", m["motivo"])
        self.assertEqual(m["n_sin_desglose"], 2)

    def test_el_e100_por_clase_usa_solo_las_redacciones_con_lista(self):
        textos = [dict(self._texto(1, 100, "tables"), e100=10.0, error_count=10),
                  dict(self._texto(2, 100, "errors_count"), e100=8.0, error_count=8)]
        total, porclase = ds._e100_reciente(textos, self._errores(2, 0))
        # La segunda es la única de la segunda mitad y no tiene lista: el total
        # sale de su recuento, pero el reparto por clase se queda sin base.
        self.assertEqual(total, 8.0)
        self.assertIsNone(porclase["ortografia"])


class ProfesorMatriculado(unittest.TestCase):
    """
    Un profesor matriculado en su propio curso no cuenta como alumno.

    Es algo que conviene que haga —probar la herramienta antes de ponerla
    delante de una clase— pero sus redacciones de prueba no pueden entrar en
    las medias del grupo ni mover la mediana con la que se compara a los
    chavales.
    """

    def setUp(self):
        md.Base.metadata.create_all(bind=md.engine)
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        marca = id(self)
        self.profe = md.User(email=f"pm{marca}@t.es", password_hash="x",
                             name="Profe", role="teacher")
        self.alumno = md.User(email=f"am{marca}@t.es", password_hash="x",
                              name="Alumna", role="student")
        self.db.add_all([self.profe, self.alumno])
        self.db.commit()
        self.curso = md.Course(name=f"Curso {marca}", teacher_id=self.profe.id)
        self.db.add(self.curso)
        self.db.commit()
        # Los dos matriculados: el alumno y el propio profesor.
        self.db.add_all([
            md.CourseEnrollment(course_id=self.curso.id, student_id=self.alumno.id),
            md.CourseEnrollment(course_id=self.curso.id, student_id=self.profe.id)])
        self.db.commit()

    def test_solo_cuenta_el_alumno(self):
        from services.matriculas import alumnos_del_curso, matriculas_de_alumnos
        self.assertEqual([u.id for u in alumnos_del_curso(self.db, self.curso.id)],
                         [self.alumno.id])
        self.assertEqual(len(matriculas_de_alumnos(self.db, self.curso.id)), 1)

    def test_la_tabla_del_curso_no_lista_al_profesor(self):
        from services.course_service import get_course_students
        filas, err = get_course_students(self.db, self.curso.id, self.profe.id)
        self.assertIsNone(err)
        self.assertEqual([f["name"] for f in filas], ["Alumna"])
