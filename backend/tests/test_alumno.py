"""
Pruebas de lo que el alumno ve de su propio progreso.

Lo que se fija aquí no es solo que las cifras salgan: es que la comparación
con la clase NO sea una clasificación y que un alumno no pueda ver la de otro.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("JWT_SECRET_KEY", "pruebas")

import models.database as md  # noqa: E402
from services import exercise_service  # noqa: E402
from services.alumno_service import MIN_COMPANEROS, mi_progreso  # noqa: E402

_ERRORES = [
    {"error": "goed", "correction": "went", "type": "grammatical"},
    {"error": "recieve", "correction": "receive", "type": "orthographic"},
    {"error": "a apple", "correction": "an apple", "type": "grammatical"},
]


class _Clase(unittest.TestCase):
    """Una clase con alumnos suficientes para que haya comparación."""

    N_ALUMNOS = MIN_COMPANEROS + 3
    N_TEXTOS = 4

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)
        db = md.SessionLocal()
        marca = id(cls)
        prof = md.User(email=f"pa{marca}@t.es", password_hash="x", name="Profe",
                       role="teacher")
        db.add(prof)
        db.commit()
        curso = md.Course(name=f"Clase {marca}", teacher_id=prof.id)
        db.add(curso)
        db.commit()
        base = datetime(2026, 9, 7, 10, 0)          # lunes
        cls.ids = []
        for i in range(cls.N_ALUMNOS):
            a = md.User(email=f"al{marca}_{i}@t.es", password_hash="x",
                        name=f"Alumno {i}", role="student")
            db.add(a)
            db.commit()
            db.add(md.CourseEnrollment(course_id=curso.id, student_id=a.id))
            db.commit()
            for j in range(cls.N_TEXTOS):
                # Van mejorando: menos errores en los textos posteriores.
                n = max(1, 6 - j)
                fecha = base + timedelta(days=j * 7)
                guardada = exercise_service.save_exercise_session(
                    db, user_id=a.id, topic="t", score=5.0, course_id=curso.id,
                    essay_id=f"E{j}", attempt=1,
                    responses={"original_text": " ".join(["word"] * 120),
                               "level": "B1",
                               "started_at": fecha.isoformat(),
                               "correction": {"errors": [_ERRORES[k % 3] for k in range(n)]}},
                    exercises=[{"question": f"q{k}", "order_index": k,
                                "student_answer": "x", "is_correct": 1}
                               for k in range(2)])
                # save_exercise_session pone la fecha de hoy; se corrige para
                # que las semanas de la racha sean las del escenario.
                sid = guardada[0]["id"] if isinstance(guardada, tuple) else guardada["id"]
                fila = db.query(md.ExerciseSession).filter(
                    md.ExerciseSession.id == sid).first()
                fila.created_at = fecha
                fila.updated_at = fecha
                db.commit()
            cls.ids.append(a.id)
        cls.curso_id, cls.prof_id = curso.id, prof.id
        db.close()

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)


class MiProgreso(_Clase):

    def test_trae_su_mejora_y_su_racha(self):
        d, err = mi_progreso(self.db, self.ids[0])
        self.assertIsNone(err)
        self.assertEqual(d["n_redacciones"], self.N_TEXTOS)
        self.assertIsNotNone(d["antes"])
        self.assertIsNotNone(d["ahora"])
        self.assertGreater(d["bajada_pct"], 0, "el escenario mejora, debe salir positivo")
        self.assertEqual(d["racha"]["mejor"], self.N_TEXTOS)

    def test_la_comparacion_no_es_una_clasificacion(self):
        d, _ = mi_progreso(self.db, self.ids[0])
        c = d["clase"]
        self.assertTrue(c["disponible"])
        # Solo cifras sueltas: ni nombres, ni identificadores, ni puestos.
        self.assertIsInstance(c["bajadas"], list)
        self.assertTrue(all(isinstance(v, (int, float)) for v in c["bajadas"]))
        self.assertNotIn("puesto", c)
        self.assertNotIn("posicion", c)
        self.assertNotIn("nombres", c)

    def test_el_alumno_no_aparece_entre_sus_companeros(self):
        d, _ = mi_progreso(self.db, self.ids[0])
        self.assertEqual(d["clase"]["n"], self.N_ALUMNOS - 1)

    def test_con_pocos_companeros_no_se_compara_y_se_dice_por_que(self):
        db = md.SessionLocal()
        self.addCleanup(db.close)
        marca = id(self) + 1
        prof = md.User(email=f"pb{marca}@t.es", password_hash="x", name="P", role="teacher")
        sola = md.User(email=f"sola{marca}@t.es", password_hash="x", name="Sola",
                       role="student")
        db.add_all([prof, sola])
        db.commit()
        curso = md.Course(name=f"Pequena {marca}", teacher_id=prof.id)
        db.add(curso)
        db.commit()
        db.add(md.CourseEnrollment(course_id=curso.id, student_id=sola.id))
        db.commit()
        d, err = mi_progreso(db, sola.id)
        self.assertIsNone(err)
        self.assertFalse(d["clase"]["disponible"])
        self.assertIn("pocos", d["clase"]["motivo"])

    def test_un_alumno_sin_nada_no_revienta(self):
        db = md.SessionLocal()
        self.addCleanup(db.close)
        nuevo = md.User(email=f"nuevo{id(self)}@t.es", password_hash="x",
                        name="Nuevo", role="student")
        db.add(nuevo)
        db.commit()
        d, err = mi_progreso(db, nuevo.id)
        self.assertIsNone(err)
        self.assertEqual(d["n_redacciones"], 0)
        self.assertIsNone(d["antes"])
        self.assertFalse(d["mejora_disponible"])
        self.assertEqual(d["racha"]["actual"], 0)
        self.assertIsNone(d["curso"])


if __name__ == "__main__":
    unittest.main()


class RutaDeMiProgreso(unittest.TestCase):
    """
    La ruta no lleva id: cada uno ve el suyo.

    Lo que se comprueba aquí es justamente eso, que no hay forma de pedir el
    progreso de otro, porque la ruta no acepta a quién mirar.
    """

    @classmethod
    def setUpClass(cls):
        import app as app_mod
        md.Base.metadata.create_all(bind=md.engine)
        cls.client = app_mod.create_app(init_database=False).test_client()

    def _alta(self, correo, rol="student"):
        self.client.post("/api/auth/register", json={
            "username": correo.split("@")[0], "email": correo,
            "password": "pw123456", "role": rol})
        tok = self.client.post("/api/auth/login", json={
            "email": correo, "password": "pw123456"}).get_json()["token"]
        return {"Authorization": f"Bearer {tok}"}

    def test_sin_token_no_se_responde(self):
        self.assertIn(self.client.get("/api/me/progress").status_code, (401, 403))

    def test_cada_uno_recibe_el_suyo(self):
        a = self._alta(f"r1_{id(self)}@t.es")
        b = self._alta(f"r2_{id(self)}@t.es")
        da = self.client.get("/api/me/progress", headers=a).get_json()["progress"]
        db_ = self.client.get("/api/me/progress", headers=b).get_json()["progress"]
        self.assertNotEqual(da["alumno"]["id"], db_["alumno"]["id"])

    def test_un_alumno_recien_llegado_recibe_una_respuesta_vacia_pero_valida(self):
        h = self._alta(f"r3_{id(self)}@t.es")
        r = self.client.get("/api/me/progress", headers=h)
        self.assertEqual(r.status_code, 200)
        p = r.get_json()["progress"]
        self.assertEqual(p["n_redacciones"], 0)
        self.assertFalse(p["mejora_disponible"])
        self.assertEqual(p["racha"]["total"], 0)
