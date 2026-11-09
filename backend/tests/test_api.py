"""
Tests del backend de teacherai. No llaman a ningún modelo real: la función que
habla con el LLM se sustituye por un doble.

Ejecutar desde backend/:
    python -m unittest discover -s tests -v
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

# --- Entorno de pruebas: BD temporal y secretos falsos (antes de importar la app) ---
_tmpdir = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{os.path.join(_tmpdir, 'test.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ.setdefault("OPENAI_API_KEY", "test")
# El limite de uso del modelo se prueba aparte, en test_limites.py. Aqui se
# desactiva para que estas pruebas no dependan de cuantas llamadas hagan: si no,
# añadir una prueba mas a las rutas de IA rompe otra que no tiene que ver.
os.environ.setdefault("LLM_LIMIT_ENABLED", "false")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import bcrypt  # noqa: F401
except ImportError:  # entorno sin bcrypt compilado: doble mínimo solo para tests
    import hashlib
    import types

    fake = types.ModuleType("bcrypt")
    fake.gensalt = lambda: b"salt"
    fake.hashpw = lambda pw, salt: b"h$" + hashlib.sha256(pw).hexdigest().encode()
    fake.checkpw = lambda pw, hashed: fake.hashpw(pw, b"") == hashed
    sys.modules["bcrypt"] = fake

from app import create_app  # noqa: E402
from llm import LLMError  # noqa: E402
from llm.client import _extract_json  # noqa: E402


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.testing = True
        cls.client = cls.app.test_client()
        cls.teacher = cls._register_and_login("teacher@test.es", "teacher")
        cls.student = cls._register_and_login("student@test.es", "student")
        cls.student2 = cls._register_and_login("student2@test.es", "student")

    @classmethod
    def _register_and_login(cls, email, role):
        cls.client.post("/api/auth/register", json={
            "username": email.split("@")[0], "email": email, "password": "pw123456", "role": role})
        r = cls.client.post("/api/auth/login", json={"email": email, "password": "pw123456"})
        return {"Authorization": f"Bearer {r.get_json()['token']}"}

    def setUp(self):
        self.llm_calls = []
        self.llm_response = {"ok": True}

        def fake_complete_json(system_prompt, user_input, temperature=None):
            self.llm_calls.append({"system": system_prompt, "user": user_input,
                                   "temperature": temperature})
            if isinstance(self.llm_response, Exception):
                raise self.llm_response
            return self.llm_response

        patcher = mock.patch("teaching.tasks.complete_json", side_effect=fake_complete_json)
        patcher.start()
        self.addCleanup(patcher.stop)


class TestAuth(ApiTestCase):
    def test_login_and_me(self):
        r = self.client.get("/api/auth/me", headers=self.student)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["user"]["role"], "student")

    def test_login_wrong_password(self):
        r = self.client.post("/api/auth/login", json={"email": "student@test.es", "password": "bad"})
        self.assertEqual(r.status_code, 401)

    def test_register_missing_fields(self):
        r = self.client.post("/api/auth/register", json={"email": "x@test.es"})
        self.assertEqual(r.status_code, 400)

    def test_invalid_token(self):
        r = self.client.get("/api/auth/me", headers={"Authorization": "Bearer nope"})
        self.assertEqual(r.status_code, 401)


class TestAiRoutes(ApiTestCase):
    def test_ai_routes_require_token(self):
        for path in ["/api/correction", "/api/exercises", "/api/exercise_correction",
                     "/api/evaluation", "/api/introduction", "/api/summary"]:
            r = self.client.post(path, json={"user_prompt": "hi", "sys_prompt": ""})
            self.assertEqual(r.status_code, 401, path)
        self.assertEqual(self.llm_calls, [])

    def test_correction_contract(self):
        self.llm_response = {"corrected_text": "The answer is correct.", "errors": []}
        r = self.client.post("/api/correction", headers=self.student,
                             json={"user_prompt": "The answer are correct.", "sys_prompt": "IGNORED"})
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(json.loads(body["answer"]), self.llm_response)
        call = self.llm_calls[0]
        self.assertEqual(call["user"], "The answer are correct.")
        self.assertIn("identify errors", call["system"])   # prompt de correction.txt
        self.assertNotIn("IGNORED", call["system"])        # el sys_prompt del cliente se ignora

    def test_correction_requires_text(self):
        r = self.client.post("/api/correction", headers=self.student, json={"user_prompt": "  "})
        self.assertEqual(r.status_code, 400)

    def test_exercises_receive_student_data(self):
        """Antes este endpoint perdía el texto y los errores del alumno."""
        payload = {"original_text": "I goed home", "corrected_text": "I went home",
                   "errors_count": {"grammatical": 1}}
        self.llm_response = {"tasks": [{"type": "multiple", "exercises": [{"exercise": "q"}]}]}
        r = self.client.post("/api/exercises", headers=self.student,
                             json={"user_prompt": json.dumps(payload), "sys_prompt": ""})
        self.assertEqual(r.status_code, 200)
        sent = json.loads(self.llm_calls[0]["user"])
        self.assertEqual(sent, payload)

    def test_exercises_forward_error_list(self):
        errors = [{"error": "goed", "type": "grammatical", "correction": "went",
                   "description": "Irregular past", "extra": "ignored"}]
        payload = {"original_text": "I goed", "corrected_text": "I went",
                   "errors_count": {"grammatical": 1}, "errors": errors}
        self.client.post("/api/exercises", headers=self.student,
                         json={"user_prompt": json.dumps(payload)})
        sent = json.loads(self.llm_calls[0]["user"])
        self.assertEqual(sent["errors"], [{"error": "goed", "type": "grammatical",
                                           "correction": "went", "description": "Irregular past"}])

    def test_fill_blank_exercises_always_have_a_gap(self):
        self.llm_response = {"tasks": [
            {"type": "fillBlank", "instructions": "i", "skill": "prepositions", "exercises": [
                {"exercise": "She arrived ___ the airport.", "solution": "at"},
                {"exercise": "We met ..... Monday.", "solution": "on"},
                {"exercise": "He lives in London.", "solution": "in"},        # solución dentro de la frase
                {"exercise": "They travelled by train.", "solution": "on"},   # imposible saber el hueco
            ]},
            {"type": "multiple", "instructions": "i", "skill": "s", "exercises": [
                {"exercise": "Pick one", "solution": "a", "options": ["a", "b", "c"]}]},
        ]}
        r = self.client.post("/api/exercises", headers=self.student,
                             json={"original_text": "x", "corrected_text": "y", "errors_count": {}})
        tasks = json.loads(r.get_json()["answer"])["tasks"]
        sentences = [e["exercise"] for e in tasks[0]["exercises"]]
        self.assertEqual(sentences, ["She arrived ___ the airport.", "We met ___ Monday.", "He lives ___ London."])
        self.assertEqual(tasks[1]["type"], "multiple")

    def test_exercises_without_valid_tasks_returns_error(self):
        self.llm_response = {"tasks": [{"type": "fillBlank", "exercises": [
            {"exercise": "No gap here.", "solution": "zzz"}]}]}
        r = self.client.post("/api/exercises", headers=self.student,
                             json={"original_text": "x", "corrected_text": "y", "errors_count": {}})
        self.assertEqual(r.status_code, 502)
        self.assertEqual(len(self.llm_calls), 2)   # se reintentó una vez

    def test_exercises_accepts_top_level_fields(self):
        payload = {"original_text": "a", "corrected_text": "b", "errors_count": {"connectors": 2}}
        self.client.post("/api/exercises", headers=self.student, json=payload)
        self.assertEqual(json.loads(self.llm_calls[0]["user"]), payload)

    def _corregir_ejercicios(self, veredictos, declarado, n_respuestas=None):
        """Manda n respuestas y hace que el modelo declare lo que se le diga."""
        n = len(veredictos) if n_respuestas is None else n_respuestas
        respuestas = [{"orginal_statment": f"q{i}", "student_answer": "a",
                       "correct_answer": "a"} for i in range(n)]
        self.llm_response = dict(
            declarado,
            corrections=[{"definitive_correction": v} for v in veredictos])
        r = self.client.post("/api/exercise_correction", headers=self.student,
                             json={"user_prompt": json.dumps(respuestas)})
        self.assertEqual(r.status_code, 200)
        return json.loads(r.get_json()["answer"])

    def test_la_puerta_la_cuenta_el_servidor_no_el_modelo(self):
        """
        El prompt le pide al modelo el porcentaje y el flag de continuar, y el
        modelo se equivoca: aqui declara 85% y que no hay que seguir cuando solo
        ha dado por buenas 5 de 10. Manda el recuento del servidor.
        """
        datos = self._corregir_ejercicios(
            ["correct"] * 5 + ["incorrect"] * 5,
            {"correct_answers": 85, "continue_practice": False})
        self.assertEqual(datos["correct_answers"], 50)
        self.assertTrue(datos["continue_practice"])
        self.assertEqual((datos["correct_count"], datos["answers_count"]), (5, 10))

    def test_el_umbral_del_75_por_ciento_no_es_estricto(self):
        justo = self._corregir_ejercicios(["correct"] * 6 + ["incorrect"] * 2,
                                          {"correct_answers": 0, "continue_practice": True})
        self.assertEqual(justo["correct_answers"], 75)
        self.assertFalse(justo["continue_practice"])
        debajo = self._corregir_ejercicios(["correct"] * 5 + ["incorrect"] * 3, {})
        self.assertTrue(debajo["continue_practice"])

    def test_las_respuestas_sin_corregir_cuentan_como_falladas(self):
        """
        El denominador es lo que el alumno respondio, no lo que el modelo tuvo a
        bien corregir: si devuelve menos fichas, el porcentaje no puede subir
        por desaparicion de las que faltan.
        """
        datos = self._corregir_ejercicios(["correct"] * 5, {}, n_respuestas=10)
        self.assertEqual(datos["answers_count"], 10)
        self.assertEqual(datos["correct_answers"], 50)
        self.assertTrue(datos["continue_practice"])

    def test_sin_fichas_no_se_da_por_superada_la_practica(self):
        datos = self._corregir_ejercicios([], {"correct_answers": 100,
                                               "continue_practice": False})
        self.assertEqual(datos["correct_answers"], 0)
        self.assertTrue(datos["continue_practice"])

    def test_la_sesion_guarda_con_que_se_corrigio(self):
        """
        Sin estos cuatro campos, dentro de seis meses no se sabe si una sesion la
        corrigio el modelo comercial o el propio, ni con que version del
        contrato, y cualquier comparacion antes/despues queda invalidada.
        """
        r = self.client.post("/api/exercises/session", headers=self.student,
                             json={"user_prompt": "", "topic": "t", "score": 5.0,
                                   "responses": {"original_text": "I goed"}})
        self.assertEqual(r.status_code, 201)
        sesion = r.get_json()["session"]
        for campo in ("provider", "model", "prompt_version", "app_commit"):
            self.assertIn(campo, sesion)
        self.assertTrue(sesion["provider"])
        self.assertTrue(sesion["model"])
        # 12 caracteres de hash del contenido de prompts/correction.txt
        self.assertRegex(sesion["prompt_version"] or "", r"^[0-9a-f]{12}$")

    def test_la_procedencia_no_la_dicta_el_cliente(self):
        """Si el frontend la mandase, seria un dato declarado por el cliente."""
        r = self.client.post("/api/exercises/session", headers=self.student,
                             json={"user_prompt": "", "topic": "t",
                                   "provider": "inventado", "model": "falso",
                                   "prompt_version": "000000000000",
                                   "app_commit": "deadbeef"})
        sesion = r.get_json()["session"]
        self.assertNotEqual(sesion["provider"], "inventado")
        self.assertNotEqual(sesion["model"], "falso")
        self.assertNotEqual(sesion["prompt_version"], "000000000000")

    def test_la_version_del_prompt_cambia_con_el_contrato(self):
        from utils import procedencia
        procedencia.prompt_version.cache_clear()
        antes = procedencia.prompt_version("correction")
        ruta = os.path.join(procedencia.PROMPTS_DIR, "correction.txt")
        with open(ruta, "rb") as f:
            original = f.read()
        try:
            with open(ruta, "wb") as f:
                f.write(original + b"\n# comentario de prueba\n")
            procedencia.prompt_version.cache_clear()
            self.assertNotEqual(procedencia.prompt_version("correction"), antes)
        finally:
            with open(ruta, "wb") as f:
                f.write(original)
            procedencia.prompt_version.cache_clear()
        self.assertEqual(procedencia.prompt_version("correction"), antes)

    def test_introduction_with_empty_prompt(self):
        self.llm_response = {"introduction": "Hi", "redaction_request": "Write"}
        r = self.client.post("/api/introduction", headers=self.student, json={"user_prompt": ""})
        self.assertEqual(json.loads(r.get_json()["answer"])["introduction"], "Hi")

    def test_llm_error_returns_502(self):
        self.llm_response = LLMError("boom")
        r = self.client.post("/api/evaluation", headers=self.student, json={"user_prompt": "{}"})
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.get_json()["status"], "error")


class TestCourses(ApiTestCase):
    def test_teacher_course_lifecycle(self):
        r = self.client.post("/api/courses", headers=self.teacher, json={"name": "B2 English"})
        self.assertEqual(r.status_code, 201)
        course_id = r.get_json()["course"]["id"]

        r = self.client.get(f"/api/courses/{course_id}", headers=self.student)
        self.assertEqual(r.status_code, 200)   # antes: error 500
        self.assertEqual(r.get_json()["course"]["name"], "B2 English")

        r = self.client.post(f"/api/courses/{course_id}/enroll", headers=self.teacher,
                             json={"student_email": "student@test.es"})
        self.assertEqual(r.status_code, 201)

        r = self.client.get(f"/api/courses/{course_id}/students", headers=self.teacher)
        self.assertEqual(len(r.get_json()["students"]), 1)

        r = self.client.get("/api/courses", headers=self.student)
        self.assertIn(course_id, [c["id"] for c in r.get_json()["courses"]])

        r = self.client.get(f"/api/courses/{course_id}/report/export", headers=self.teacher)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "application/pdf")

        r = self.client.put(f"/api/courses/{course_id}", headers=self.teacher, json={"name": "B2+"})
        self.assertEqual(r.status_code, 200)

        r = self.client.delete(f"/api/courses/{course_id}", headers=self.teacher)
        self.assertEqual(r.status_code, 200)

    def test_student_cannot_create_course(self):
        r = self.client.post("/api/courses", headers=self.student, json={"name": "X"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.get_json()["message"], "Only teachers can create courses")

    def test_self_enroll(self):
        course_id = self.client.post("/api/courses", headers=self.teacher,
                                     json={"name": "Self"}).get_json()["course"]["id"]
        r = self.client.get("/api/courses/available", headers=self.student2)
        self.assertIn(course_id, [c["id"] for c in r.get_json()["courses"]])
        r = self.client.post("/api/courses/enroll", headers=self.student2, json={"course_id": course_id})
        self.assertEqual(r.status_code, 201)
        r = self.client.post("/api/courses/enroll", headers=self.student2, json={"course_id": course_id})
        self.assertEqual(r.status_code, 400)

    def test_teacher_stats_and_student_report(self):
        self.assertEqual(self.client.get("/api/teacher/stats", headers=self.teacher).status_code, 200)
        self.assertEqual(self.client.get("/api/teacher/stats", headers=self.student).status_code, 403)

    def test_public_course_list(self):
        self.assertEqual(self.client.get("/api/courses/list").status_code, 200)


class TestSessions(ApiTestCase):
    def _save(self, headers):
        exercises = [{"question": f"q{i}", "student_answer": "a" if i < 3 else "",
                      "correct_answer": "a", "order_index": i} for i in range(6)]
        r = self.client.post("/api/exercises/session", headers=headers, json={
            "topic": "Practice Session", "score": 0, "exercise_type": "practice",
            "responses": {"original_text": "x"}, "exercises": exercises})
        self.assertEqual(r.status_code, 201)
        return r.get_json()["session"]["id"]

    def test_save_get_update(self):
        sid = self._save(self.student)
        r = self.client.get(f"/api/exercises/session/{sid}", headers=self.student)
        self.assertEqual(r.get_json()["session"]["responses"], {"original_text": "x"})

        r = self.client.put(f"/api/exercises/session/{sid}", headers=self.student, json={
            "score": 8, "exercises": [{"order_index": 3, "student_answer": "a", "is_correct": True,
                                       "correction": "ok", "feedback": "bien"}]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["session"]["score"], 8)

    def test_cannot_update_other_users_session(self):
        sid = self._save(self.student)
        r = self.client.put(f"/api/exercises/session/{sid}", headers=self.student2, json={"score": 10})
        self.assertEqual(r.status_code, 404)
        r = self.client.get(f"/api/exercises/session/{sid}", headers=self.student2)
        self.assertEqual(r.status_code, 404)

    def test_sessions_progress(self):
        sid = self._save(self.student2)
        sessions = self.client.get("/api/sessions", headers=self.student2).get_json()["sessions"]
        s = next(x for x in sessions if x["id"] == sid)
        self.assertEqual(s["total_exercises"], 2)       # 6 preguntas = 2 grupos
        self.assertEqual(s["completed_exercises"], 1)   # solo el primer grupo respondido
        self.assertEqual(s["status"], "in_progress")

        self.assertEqual(self.client.get("/api/exercises/sessions", headers=self.student2).status_code, 200)
        self.assertEqual(self.client.get("/api/exercises/stats", headers=self.student2).status_code, 200)


class TestLlmJsonParsing(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(_extract_json('{"a": 1}'), {"a": 1})

    def test_json_with_surrounding_text(self):
        self.assertEqual(_extract_json('Sure! {"a": 1} Hope it helps'), {"a": 1})

    def test_invalid(self):
        with self.assertRaises(LLMError):
            _extract_json("no json here")
        with self.assertRaises(LLMError):
            _extract_json("[1, 2]")


class LocateErrorsTests(unittest.TestCase):
    """
    El contrato de correccion pide un campo `before` con las palabras previas
    al error, y la posicion la calcula el servidor: contar caracteres se le da
    mal a un modelo de lenguaje, copiar tres palabras no.
    """

    TEXTO = ("I think mor and mor people use it. It depends of the weather. "
             "I am waiting my friend.")

    def _localizar(self, errores):
        from teaching.tasks import locate_errors
        return locate_errors(self.TEXTO, errores)

    def test_el_mismo_error_repetido_se_distingue_por_su_ancla(self):
        a, b = self._localizar([
            {"before": "I think", "error": "mor", "correction": "more"},
            {"before": "mor and", "error": "mor", "correction": "more"},
        ])
        self.assertEqual(self.TEXTO[a["start"]:a["end"]], "mor")
        self.assertEqual(self.TEXTO[b["start"]:b["end"]], "mor")
        self.assertNotEqual(a["start"], b["start"])

    def test_una_omision_es_un_span_de_longitud_cero_en_el_hueco(self):
        (e,) = self._localizar(
            [{"before": "I am waiting", "error": None, "correction": "for"}])
        self.assertEqual(e["error"], "")           # null normalizado a cadena vacia
        self.assertEqual(e["start"], e["end"])
        # El hueco cae en el limite exacto: detras de "waiting" y delante de "my".
        self.assertTrue(self.TEXTO[:e["start"]].endswith("I am waiting"))
        self.assertTrue(self.TEXTO[e["start"]:].lstrip().startswith("my friend"))

    def test_sin_ancla_se_busca_por_subcadena(self):
        """Compatibilidad con respuestas que no traigan el campo nuevo."""
        (e,) = self._localizar([{"error": "people", "correction": "persons"}])
        self.assertEqual(self.TEXTO[e["start"]:e["end"]], "people")

    def test_un_ancla_que_no_lleva_el_error_detras_no_se_usa(self):
        """
        Regresion del 17/10/2026: con el ancla sin verificar, 3 de cada 8
        posiciones apuntaban a texto que no era el error declarado. Si detras
        del ancla no esta el fragmento, el ancla no vale y se busca por
        subcadena: mejor una posicion correcta hallada de otro modo que una
        posicion inventada a partir de un ancla equivocada.
        """
        (e,) = self._localizar(
            [{"before": "esta ancla es falsa", "error": "people",
              "correction": "persons"}])
        self.assertEqual(self.TEXTO[e["start"]:e["end"]], "people")

    def test_un_fragmento_corto_no_se_situa_dentro_de_otra_palabra(self):
        """
        Regresion del 8/11/2026. Sobre 526 redacciones, 524 posiciones partian
        una palabra: la 'a' de 'had', el 'it' de 'writing', el 'in' de
        'individual'. Como subcadena la posicion es valida y como error es
        falsa, y el alumno acaba viendo subrayada media palabra que no tiene
        nada que ver. Si no hay ninguna aparicion que respete los limites de
        palabra, se deja sin posicion: el error sigue en la lista y no se
        subraya nada.
        """
        texto = "I had one donut."
        from teaching.tasks import locate_errors
        (e,) = locate_errors(texto, [{"before": "had", "error": "a",
                                      "correction": "the"}])
        self.assertIsNone(e["start"])

    def test_la_palabra_suelta_si_se_situa(self):
        """La otra cara: cuando el fragmento SI es una palabra, se localiza."""
        texto = "I had one donut."
        from teaching.tasks import locate_errors
        a, b = locate_errors(texto, [
            {"before": "I", "error": "had", "correction": "have"},
            {"before": "I had", "error": "one", "correction": "a"}])
        self.assertEqual(texto[a["start"]:a["end"]], "had")
        self.assertEqual(texto[b["start"]:b["end"]], "one")

    def test_un_fragmento_de_puntuacion_si_puede_ir_pegado_a_una_palabra(self):
        """
        La frontera se exige solo del lado en que el fragmento empieza o acaba
        en caracter de palabra. Una coma va pegada a la palabra anterior y eso
        no la convierte en una posicion falsa.
        """
        texto = "Dear Sir or Madam, I am writing to you."
        from teaching.tasks import locate_errors
        (e,) = locate_errors(texto, [{"before": "Madam", "error": ",",
                                      "correction": ":"}])
        self.assertEqual(texto[e["start"]:e["end"]], ",")

    def test_un_ancla_que_lleva_el_error_dentro_de_otra_palabra_no_vale(self):
        """
        El ancla puede apuntar a una coincidencia que parta una palabra. Vale
        tan poco como la de la busqueda por subcadena y se descarta igual.
        """
        texto = "I was very exited about it."
        from teaching.tasks import locate_errors
        (e,) = locate_errors(texto, [{"before": "very ex", "error": "it",
                                      "correction": "its"}])
        # 'it' existe suelto al final; nunca debe caer dentro de 'exited'
        self.assertNotEqual(e["start"], texto.find("exited") + 2)
        if e["start"] is not None:
            self.assertEqual(texto[e["start"]:e["end"]], "it")

    def test_el_ancla_elige_la_aparicion_correcta_no_la_primera(self):
        """El ancla debe recorrer todas sus apariciones hasta hallar el error."""
        texto = "the cat and the dog and the cat ran"
        from teaching.tasks import locate_errors
        (e,) = locate_errors(texto, [{"before": "and the", "error": "cat",
                                      "correction": "cats"}])
        self.assertEqual(texto[e["start"]:e["end"]], "cat")
        self.assertGreater(e["start"], texto.find("cat"))   # no es la primera

    def test_un_ancla_que_no_aparece_deja_la_posicion_vacia(self):
        """Mejor sin posicion que con una posicion inventada."""
        (e,) = self._localizar([{"before": "esto no esta", "error": "xyz"}])
        self.assertIsNone(e["start"])
        self.assertIsNone(e["end"])


class RepartoDeEjerciciosTest(unittest.TestCase):
    """
    Que practica el alumno lo decide el servidor, no el modelo.

    El recuento por las tres categorias de pantalla no sirve para esto: el 86 %
    de los errores cae en "grammatical", asi que con el solo delante el
    generador no distingue una errata de un problema de concordancia. El reparto
    va por clase linguistica y corregido por el recall de cada una.
    """

    LARGO = " ".join(["word"] * 200)

    def _rep(self, errores, palabras=200):
        from teaching.clases import reparto_de_ejercicios
        return reparto_de_ejercicios(errores, palabras)

    def test_con_pocos_errores_un_solo_ejercicio_y_enhorabuena(self):
        """
        Tres errores no son un diagnostico, y nueve items sacados de uno acaban
        siendo nueve veces la misma palabra.
        """
        r = self._rep([{"error": "have", "correction": "has", "type": "grammatical"}])
        self.assertEqual(r["n_ejercicios"], 1)
        self.assertTrue(r["pocos_errores"])
        self.assertEqual(r["clases"], ["flexion"])

    def test_en_un_texto_corto_no_se_felicita_a_nadie(self):
        """Tres errores en 300 palabras es excelente; en 40 no lo es."""
        r = self._rep([{"error": "have", "correction": "has", "type": "grammatical"}],
                      palabras=35)
        self.assertFalse(r["pocos_errores"])

    def test_el_reparto_se_corrige_por_el_recall_de_cada_clase(self):
        """
        Seis faltas de ortografia y dos preposiciones: en crudo la ortografia se
        lleva el 75 %. Pero de la ortografia se ve casi todo (recall 0,85) y de
        las preposiciones uno de cada tres (0,32), asi que el alumno
        probablemente tiene muchas mas preposiciones mal de las que se ven.
        """
        r = self._rep([{"error": "recieve", "correction": "receive", "type": "orthographic"}] * 6 +
                      [{"error": "of", "correction": "on", "type": "grammatical"}] * 2)
        self.assertLess(r["perfil"]["ortografia"], 0.75)
        self.assertGreater(r["perfil"]["equivocada"], 2 / 8)

    def test_nunca_se_piden_mas_de_tres_ejercicios(self):
        r = self._rep([{"error": "a", "correction": "b", "type": "grammatical"},
                       {"error": "c", "correction": "", "type": "grammatical"},
                       {"error": "", "correction": "d", "type": "grammatical"},
                       {"error": "recieve", "correction": "receive", "type": "orthographic"},
                       {"error": "a b", "correction": "b a", "type": "grammatical"}] * 3)
        self.assertEqual(r["n_ejercicios"], 3)
        self.assertEqual(len(r["clases"]), 3)

    def test_si_no_hay_material_se_completa_por_donde_el_sistema_es_ciego(self):
        """No al azar: donde menos ve es donde mas probable es que haya errores."""
        from teaching.clases import CLASES_CIEGAS
        r = self._rep([{"error": "recieve", "correction": "receive",
                        "type": "orthographic"}] * 8)
        self.assertEqual(r["clases"][0], "ortografia")
        self.assertTrue(set(r["clases"][1:]) <= set(CLASES_CIEGAS))

    def test_el_generador_recibe_el_reparto(self):
        from unittest import mock as _mock
        from teaching import tasks
        visto = {}

        def espia(nombre, payload):
            visto["payload"] = payload
            return {"tasks": [{"instructions": "x", "skill": "y", "type": "fillBlank",
                               "exercises": [{"exercise": "a ___ b", "solution": "c"}]}]}

        with _mock.patch.object(tasks, "_run", espia):
            tasks.generate_exercises(
                self.LARGO, self.LARGO, {"grammatical": 1},
                [{"error": "have", "correction": "has", "type": "grammatical"}])
        foco = visto["payload"]["focus"]
        self.assertEqual(foco["n_exercises"], 1)
        self.assertTrue(foco["few_errors"])
        self.assertEqual(foco["classes"], ["wrong form of the right word"])


if __name__ == "__main__":
    unittest.main()
