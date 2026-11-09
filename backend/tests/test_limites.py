#!/usr/bin/env python3
"""
Pruebas del límite de uso del modelo y del contador de gasto.

Van en un fichero aparte porque necesitan el límite ACTIVO, mientras que el
resto de la suite lo desactiva: una prueba de cualquier otra cosa no debe
romperse porque alguien añada una llamada más a una ruta de IA.

Como el límite depende de variables que se leen al importar el módulo, este
fichero las fija antes y se ejecuta en su propio proceso de importación.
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
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{os.path.join(_tmp, 'limites.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ.setdefault("OPENAI_API_KEY", "test")
os.environ["LLM_LIMIT_ENABLED"] = "true"
os.environ["LLM_LIMIT_PER_DAY"] = "3"
os.environ["LLM_LIMIT_PER_HOUR"] = "1000"   # el de hora se prueba aparte
os.environ["SEED_DEMO_COURSE"] = "false"

import app as app_mod          # noqa: E402
import models.database as md   # noqa: E402
from services import uso_service  # noqa: E402


class _RespuestaFalsa:
    """Lo que devolvería el proveedor, con su recuento de tokens."""

    class _Uso:
        prompt_tokens, completion_tokens, total_tokens = 800, 200, 1000

    class _Mensaje:
        content = '{"corrected_text": "ok", "errors": [], "level": "B1"}'

    def __init__(self):
        opcion = type("Opcion", (), {"message": self._Mensaje()})()
        self.choices = [opcion]
        self.usage = self._Uso()


class LimiteYContador(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)
        cls.app = app_mod.create_app(init_database=False)
        cls.client = cls.app.test_client()

    def setUp(self):
        self.db = md.SessionLocal()
        self.addCleanup(self.db.close)
        correo = f"l{id(self)}@t.es"
        self.client.post("/api/auth/register", json={
            "username": correo.split("@")[0], "email": correo,
            "password": "pw123456", "role": "student"})
        token = self.client.post("/api/auth/login", json={
            "email": correo, "password": "pw123456"}).get_json()["token"]
        self.h = {"Authorization": f"Bearer {token}"}

    def _corregir(self, n=1):
        codigos = []
        with mock.patch("llm.client._get_client") as cliente:
            cliente.return_value.chat.completions.create.return_value = _RespuestaFalsa()
            for _ in range(n):
                r = self.client.post("/api/correction",
                                     json={"user_prompt": "I goed to school."}, headers=self.h)
                codigos.append(r.status_code)
        return codigos

    def test_al_pasarse_del_limite_diario_se_responde_429(self):
        codigos = self._corregir(5)
        self.assertEqual(codigos, [200, 200, 200, 429, 429])

    def test_cada_llamada_queda_apuntada_con_lo_que_costo(self):
        self._corregir(1)
        fila = (self.db.query(md.LlmUsage)
                .order_by(md.LlmUsage.id.desc()).first())
        self.assertEqual(fila.route, "/api/correction")
        self.assertEqual(fila.total_tokens, 1000)
        self.assertEqual(fila.prompt_tokens, 800)
        self.assertIsNotNone(fila.user_id)
        self.assertIsNotNone(fila.model)

    def test_la_llamada_rechazada_no_se_apunta(self):
        """Lo que no se llama no se paga, y no debe contarse como gasto."""
        antes = self.db.query(md.LlmUsage).count()
        self._corregir(5)
        self.db.expire_all()
        self.assertEqual(self.db.query(md.LlmUsage).count() - antes, 3)

    def test_el_limite_es_por_usuario_y_no_por_ip(self):
        """
        En un aula los sesenta alumnos salen por la misma IP del centro: un
        límite por IP los dejaría sin servicio a los diez minutos.
        """
        self._corregir(3)
        otro = f"o{id(self)}@t.es"
        self.client.post("/api/auth/register", json={
            "username": otro.split("@")[0], "email": otro,
            "password": "pw123456", "role": "student"})
        token = self.client.post("/api/auth/login", json={
            "email": otro, "password": "pw123456"}).get_json()["token"]
        self.h = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self._corregir(1), [200])

    def test_el_resumen_de_gasto_cuadra(self):
        self._corregir(2)
        r = uso_service.resumen_de_gasto(self.db, dias=1)
        self.assertGreaterEqual(r["llamadas"], 2)
        self.assertEqual(r["tokens_por_llamada"], 1000.0)
        self.assertIn("/api/correction", r["por_ruta"])

    def test_un_error_del_modelo_tambien_cuenta_si_hubo_llamada(self):
        """
        Si el proveedor responde y luego el JSON no vale, la llamada se hizo y
        se pagó: tiene que constar en el gasto.
        """
        antes = self.db.query(md.LlmUsage).count()
        with mock.patch("llm.client._get_client") as cliente:
            mala = _RespuestaFalsa()
            mala.choices[0].message.content = "esto no es json"
            cliente.return_value.chat.completions.create.return_value = mala
            r = self.client.post("/api/correction",
                                 json={"user_prompt": "I goed to school."}, headers=self.h)
        self.assertEqual(r.status_code, 502)
        self.db.expire_all()
        self.assertGreater(self.db.query(md.LlmUsage).count(), antes)


if __name__ == "__main__":
    unittest.main()
