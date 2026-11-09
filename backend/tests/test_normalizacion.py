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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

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


class QuePracticaCadaEjercicio(unittest.TestCase):
    """La clase que ejercita una tarea, deducida de su forma."""

    def test_correccion_de_frase_da_la_clase_del_cambio(self):
        c = normalizacion.clase_del_ejercicio
        self.assertEqual(c("textFree", "She go to school every day.",
                           "She goes to school every day."), "flexion")
        self.assertEqual(c("textFree", "I depend of my parents.",
                           "I depend on my parents."), "equivocada")
        self.assertEqual(c("textFree", "He bought a car red yesterday.",
                           "He bought a red car yesterday."), "orden")

    def test_opcion_multiple_da_la_clase_si_los_distractores_coinciden(self):
        c = normalizacion.clase_del_ejercicio
        self.assertEqual(c("multiple", "She arrived ___ the airport.", "at",
                           ["in", "on", "at"]), "equivocada")
        self.assertEqual(c("multiple", "Tom ___ a small dog.", "has",
                           ["have", "haves", "has"]), "flexion")

    def test_rellenar_huecos_no_determina_la_clase(self):
        """No hay dos versiones que comparar: se deja nula y se dice por qué."""
        self.assertIsNone(normalizacion.clase_del_ejercicio(
            "fillBlank", "She arrived ___ the airport.", "at"))

    def test_el_skill_declarado_evita_confundir_ortografia_con_flexion(self):
        """
        'beleive'/'believe' comparten raíz y distancia corta, igual que
        'go'/'goes': sin la categoría del generador saldría flexión.
        """
        c = normalizacion.clase_del_ejercicio
        self.assertEqual(c("multiple", "I ___ in you.", "believe",
                           ["beleive", "believe", "believee"]), "flexion")
        self.assertEqual(c("multiple", "I ___ in you.", "believe",
                           ["beleive", "believe", "believee"],
                           skill="Orthographic: Correct spelling"), "ortografia")

    def test_una_reescritura_entera_no_se_clasifica(self):
        self.assertIsNone(normalizacion.clase_del_ejercicio(
            "textFree", "Me and him going to the shop for to buy some breads.",
            "He and I are going to the shop to buy some bread."))


class AnotarLosEjercicios(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        u = md.User(email=f"e{id(self)}@t.es", password_hash="x", name="E", role="student")
        self.db.add(u)
        self.db.commit()
        self.uid = u.id

    _TAREAS = [{
        "skill": "Orthographic: Correct spelling", "type": "multiple",
        "exercises": [{"exercise": "I ___ in you.", "solution": "believe",
                       "options": ["beleive", "believe", "believee"]},
                      {"exercise": "He got a ___.", "solution": "receipt",
                       "options": ["reciept", "receipt", "receit"]}],
    }, {
        "skill": "Grammatical: Verb agreement", "type": "textFree",
        "exercises": [{"exercise": "She go to school.", "solution": "She goes to school."}],
    }]

    def _guardar(self, tareas, n_preguntas=3):
        ejercicios = [{"question": f"q{i}", "order_index": i} for i in range(n_preguntas)]
        s, err = exercise_service.save_exercise_session(
            self.db, user_id=self.uid, topic="t", score=1.0,
            responses={"original_text": "un texto cualquiera", "exercises": tareas},
            exercises=ejercicios, essay_id="E", attempt=1)
        self.assertIsNone(err)
        return s

    def _filas(self, sid):
        return (self.db.query(md.SessionExercise)
                .filter(md.SessionExercise.session_id == sid)
                .order_by(md.SessionExercise.order_index).all())

    def test_se_guarda_el_skill_y_la_clase(self):
        s = self._guardar(self._TAREAS)
        filas = self._filas(s["id"])
        self.assertEqual([f.target_class for f in filas],
                         ["ortografia", "ortografia", "flexion"])
        self.assertEqual(filas[0].skill, "Orthographic: Correct spelling")
        self.assertEqual(filas[2].skill, "Grammatical: Verb agreement")

    def test_si_no_cuadra_el_numero_de_preguntas_no_se_anota_nada(self):
        """Anotar mal es peor que no anotar: el emparejamiento va por posición."""
        s = self._guardar(self._TAREAS, n_preguntas=2)
        self.assertEqual([f.target_class for f in self._filas(s["id"])], [None, None])

    def test_actualizar_la_sesion_no_duplica_la_redaccion(self):
        """
        Una sesión se guarda al terminar la primera ronda y se actualiza en cada
        ronda siguiente, así que esto se llama varias veces sobre la misma.
        """
        s = self._guardar(self._TAREAS)
        exercise_service.update_session_score(
            self.db, session_id=s["id"], user_id=self.uid, score=9.0,
            responses={"original_text": "un texto cualquiera", "exercises": self._TAREAS,
                       "correction": {"errors": [{"error": "go", "correction": "goes",
                                                  "type": "grammatical"}]}})
        essays = self.db.query(md.Essay).filter(md.Essay.session_id == s["id"]).all()
        self.assertEqual(len(essays), 1)
        self.assertEqual(essays[0].error_count, 1)
        self.assertEqual(len(essays[0].errors), 1)


class InformeDelProfesor(unittest.TestCase):
    """
    El informe tiene que leer de las tablas y, sobre todo, tiene que decir
    cuándo no sabe algo en vez de pintar un guion mudo.
    """

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)

    def setUp(self):
        from services import analytics_service
        self.an = analytics_service
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        prof = md.User(email=f"p{id(self)}@t.es", password_hash="x", name="P", role="teacher")
        alu = md.User(email=f"a{id(self)}@t.es", password_hash="x", name="A", role="student")
        self.db.add_all([prof, alu])
        self.db.commit()
        curso = md.Course(name="C", teacher_id=prof.id)
        self.db.add(curso)
        self.db.commit()
        self.db.add(md.CourseEnrollment(course_id=curso.id, student_id=alu.id))
        self.db.commit()
        self.prof, self.alu, self.curso = prof, alu, curso

    def _sesion(self, texto, errores, essay_id="E", **extra):
        r = {"original_text": texto, "level": "B1"}
        if errores is not None:
            r["correction"] = {"errors": errores}
        r.update(extra)
        s, err = exercise_service.save_exercise_session(
            self.db, user_id=self.alu.id, topic="t", score=5.0, responses=r,
            course_id=self.curso.id, essay_id=essay_id, attempt=1)
        self.assertIsNone(err)
        return s

    def _textos(self):
        datos, err = self.an.course_analytics(self.db, self.curso.id, self.prof.id)
        self.assertIsNone(err)
        return {t["essay_id"]: t for t in datos["students"][0]["texts"]}, \
               datos["students"][0]["errors"]

    def test_el_recuento_sale_de_las_tablas(self):
        self._sesion("I goed to the school and I am agree with you now",
                     [{"error": "goed", "correction": "went", "type": "grammatical"},
                      {"error": "the", "correction": "", "type": "grammatical"}], "E1")
        textos, errores = self._textos()
        self.assertEqual(textos["E1"]["metric_source"], "tables")
        self.assertEqual(textos["E1"]["error_count"], 2)
        self.assertEqual(sorted(e["error_class"] for e in errores), ["equivocada", "sobra"])

    def test_sin_datos_de_errores_se_dice_y_no_se_cuenta_como_cero(self):
        self._sesion("A text whose correction was never recorded at all", None, "E2")
        textos, _ = self._textos()
        self.assertEqual(textos["E2"]["metric_source"], "tables_no_errors")
        self.assertIsNone(textos["E2"]["error_count"])
        self.assertIsNone(textos["E2"]["e100"])

    def test_cero_errores_si_es_un_cero(self):
        self._sesion("This text is perfectly written and has no mistakes", [], "E3")
        textos, _ = self._textos()
        self.assertEqual(textos["E3"]["error_count"], 0)
        self.assertEqual(textos["E3"]["e100"], 0.0)

    def test_el_recuento_del_modelo_no_se_tira_si_es_lo_unico_que_hay(self):
        """Un dato aproximado vale más que ninguno; lo que no vale es no decirlo."""
        self._sesion("He have twenty years and he live in Madrid now", None, "E4",
                     errors_count={"grammatical": 2})
        textos, _ = self._textos()
        self.assertEqual(textos["E4"]["metric_source"], "errors_count")
        self.assertEqual(textos["E4"]["error_count"], 2)

    def test_una_sesion_sin_normalizar_sigue_leyendose_del_blob(self):
        s = self._sesion("I goed to the school with my friend yesterday",
                         [{"error": "goed", "correction": "went", "type": "grammatical"}], "E5")
        self.db.query(md.Essay).filter(md.Essay.session_id == s["id"]).delete()
        self.db.commit()
        self.db.expire_all()
        textos, _ = self._textos()
        self.assertEqual(textos["E5"]["metric_source"], "errors_list")
        self.assertEqual(textos["E5"]["error_count"], 1)

    def test_la_tabla_del_pdf_explica_la_fila_sin_datos(self):
        from services import progress_report_service as pr
        self._sesion("A text whose correction was never recorded at all", None, "E6")
        bundle, err = self.an.student_analytics(self.db, self.alu.id, self.prof.id)
        self.assertIsNone(err)
        capturadas = []
        original = pr._table
        pr._table = lambda rows, *a, **k: (capturadas.append(rows), original(rows, *a, **k))[1]
        try:
            pr.student_progress_pdf(bundle)
        finally:
            pr._table = original
        tabla = next(r for r in capturadas if r and r[0][0] == "#")
        self.assertIn("sin lista de errores", "; ".join(str(c) for c in tabla[1]))


if __name__ == "__main__":
    unittest.main()
