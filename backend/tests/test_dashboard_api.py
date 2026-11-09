#!/usr/bin/env python3
"""
Pruebas de las rutas del dashboard del profesor.

Lo que más importa aquí son los permisos: el informe de un alumno incluye sus
textos completos, así que una ruta mal protegida no filtra una estadística, sino
lo que ese alumno escribió.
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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL",
                      f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'dashapi.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ.setdefault("OPENAI_API_KEY", "test")
os.environ.setdefault("LLM_LIMIT_ENABLED", "false")
os.environ["SEED_DEMO_COURSE"] = "false"

import app as app_mod          # noqa: E402
import models.database as md   # noqa: E402
from services import exercise_service  # noqa: E402

try:
    import matplotlib  # noqa: F401
    HAY_MATPLOTLIB = True
except ImportError:
    HAY_MATPLOTLIB = False


class RutasDelDashboard(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)
        cls.client = app_mod.create_app(init_database=False).test_client()
        cls.marca = os.getpid()

    @classmethod
    def _alta(cls, correo, rol):
        cls.client.post("/api/auth/register", json={
            "username": correo.split("@")[0], "email": correo,
            "password": "pw123456", "role": rol})
        tok = cls.client.post("/api/auth/login", json={
            "email": correo, "password": "pw123456"}).get_json()["token"]
        return {"Authorization": f"Bearer {tok}"}

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        m = f"{self.marca}{id(self)}"
        self.h_prof = self._alta(f"p{m}@t.es", "teacher")
        self.h_otro = self._alta(f"o{m}@t.es", "teacher")
        self.h_alum = self._alta(f"a{m}@t.es", "student")
        prof = self.db.query(md.User).filter(md.User.email == f"p{m}@t.es").first()
        alu = self.db.query(md.User).filter(md.User.email == f"a{m}@t.es").first()
        curso = md.Course(name="2.º B", teacher_id=prof.id)
        self.db.add(curso)
        self.db.commit()
        self.db.add(md.CourseEnrollment(course_id=curso.id, student_id=alu.id))
        self.db.commit()
        self.alumno_id, self.curso_id = alu.id, curso.id
        for j in range(3):
            exercise_service.save_exercise_session(
                self.db, user_id=alu.id, topic="t", score=5.0, course_id=curso.id,
                essay_id=f"E{j}", attempt=1,
                responses={"original_text": "I have twenty years and I goed to school " * 6,
                           "level": "B1", "started_at": f"2026-02-1{j}T10:00:00",
                           "correction": {"errors": [
                               {"error": "have", "correction": "am", "type": "grammatical"},
                               {"error": "goed", "correction": "went", "type": "grammatical"}]}},
                exercises=[{"question": "q0", "order_index": 0, "student_answer": "x",
                            "is_correct": 1}])

    def test_el_profesor_recibe_los_cinco_bloques(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/dashboard", headers=self.h_prof)
        self.assertEqual(r.status_code, 200)
        d = r.get_json()["dashboard"]
        for bloque in ("actividad", "mejora", "reparto", "evolucion", "grupo"):
            self.assertIn(bloque, d)

    def test_otro_profesor_no_puede_verlo(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/dashboard", headers=self.h_otro)
        self.assertEqual(r.status_code, 403)

    def test_un_alumno_no_puede_pedir_informes(self):
        for ruta in ("dashboard", "dashboard.png", "essays"):
            r = self.client.get(f"/api/students/{self.alumno_id}/{ruta}", headers=self.h_alum)
            self.assertEqual(r.status_code, 403, ruta)

    def test_sin_token_no_se_sirve_nada(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/essays")
        self.assertEqual(r.status_code, 401)

    def test_el_minimo_de_alumnos_viaja_en_la_peticion(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/dashboard?min_alumnos=3",
                            headers=self.h_prof)
        self.assertEqual(r.get_json()["dashboard"]["grupo"]["min_alumnos"], 3)
        # Un valor absurdo no revienta: se acota.
        r = self.client.get(f"/api/students/{self.alumno_id}/dashboard?min_alumnos=perro",
                            headers=self.h_prof)
        self.assertEqual(r.status_code, 200)

    def test_las_redacciones_vienen_con_los_errores_situados(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/essays", headers=self.h_prof)
        self.assertEqual(r.status_code, 200)
        redacciones = r.get_json()["essays"]
        self.assertEqual(len(redacciones), 3)
        primera = redacciones[0]
        self.assertTrue(primera["original_text"])
        self.assertEqual(len(primera["errors"]), 2)
        e = primera["errors"][0]
        for clave in ("error", "correction", "type", "error_class", "start", "end"):
            self.assertIn(clave, e)
        # La posición tiene que servir para subrayar: el texto en ese tramo es
        # el fragmento declarado.
        if e["start"] is not None:
            self.assertEqual(primera["original_text"][e["start"]:e["end"]], e["error"])

    @unittest.skipUnless(HAY_MATPLOTLIB, "matplotlib no está instalado")
    def test_el_png_se_sirve_como_imagen(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/dashboard.png",
                            headers=self.h_prof)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "image/png")
        self.assertTrue(r.data.startswith(b"\x89PNG"))

    @unittest.skipIf(HAY_MATPLOTLIB, "solo aplica cuando matplotlib falta")
    def test_sin_matplotlib_se_responde_503_y_no_un_error_opaco(self):
        r = self.client.get(f"/api/students/{self.alumno_id}/dashboard.png",
                            headers=self.h_prof)
        self.assertEqual(r.status_code, 503)


if __name__ == "__main__":
    unittest.main()
