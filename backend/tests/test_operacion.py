#!/usr/bin/env python3
"""
Pruebas de los detalles de operación: salud del servicio, CORS y registro.

Son las cosas que no se notan hasta que el servicio está desplegado y algo va
mal, que es justo cuando ya no se pueden comprobar con calma.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import logging
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL",
                      f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'op.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")
os.environ.setdefault("OPENAI_API_KEY", "test")
os.environ.setdefault("LLM_LIMIT_ENABLED", "false")
os.environ["SEED_DEMO_COURSE"] = "false"

import app as app_mod          # noqa: E402
import config                  # noqa: E402
import models.database as md   # noqa: E402


class Salud(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        md.Base.metadata.create_all(bind=md.engine)
        cls.client = app_mod.create_app(init_database=False).test_client()

    def test_responde_sin_token(self):
        """La usa el healthcheck de Docker, que no tiene credenciales."""
        r = self.client.get("/api/health")
        self.assertIn(r.status_code, (200, 503))
        self.assertIn("database", r.get_json())

    def test_dice_en_que_revision_esta_el_esquema(self):
        cuerpo = self.client.get("/api/health").get_json()
        self.assertIn("schema_revision", cuerpo)
        self.assertIn("schema_up_to_date", cuerpo)
        self.assertIn("app_commit", cuerpo)

    def test_una_base_sin_alembic_responde_pero_no_sabe_su_revision(self):
        """
        Una base creada sin Alembic no tiene tabla de revisiones. Que no se sepa
        la revisión no es lo mismo que que la base falle: sigue siendo 200, con
        la revisión como desconocida.
        """
        real = md.SessionLocal

        def sin_revisiones():
            sesion = real()
            ejecutar = sesion.execute

            def falla_solo_en_la_revision(consulta, *a, **k):
                if "alembic_version" in str(consulta):
                    raise RuntimeError("no such table: alembic_version")
                return ejecutar(consulta, *a, **k)

            sesion.execute = falla_solo_en_la_revision
            return sesion

        with mock.patch("api.health_routes.SessionLocal", sin_revisiones):
            r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["database"], "ok")
        self.assertIsNone(r.get_json()["schema_up_to_date"])

    def test_no_filtra_la_configuracion_del_modelo(self):
        """No hace falta para diagnosticar, así que no se publica."""
        cuerpo = self.client.get("/api/health").get_json()
        for clave in ("model", "provider", "api_key", "database_url"):
            self.assertNotIn(clave, cuerpo)

    def test_si_la_base_no_responde_devuelve_503(self):
        # Se parchea donde se usa: health_routes importó el nombre, así que
        # cambiarlo en models.database no afectaría a la copia ya importada.
        with mock.patch("api.health_routes.SessionLocal") as fake:
            fake.return_value.execute.side_effect = RuntimeError("sin base")
            with self.assertLogs("api.health_routes", level="ERROR"):
                r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.get_json()["status"], "error")
        self.assertEqual(r.get_json()["database"], "error")


class CorsYRegistro(unittest.TestCase):

    def test_sin_configurar_no_se_abre_a_cualquier_origen(self):
        """
        Un despliegue al que se le olvida CORS_ORIGINS no debe quedar abierto.
        El comodín sigue siendo posible, pero hay que pedirlo.
        """
        self.assertNotIn("*", config.CORS_ORIGINS)

    def test_el_comodin_queda_avisado_en_el_log(self):
        with mock.patch.object(config, "CORS_ORIGINS", ["*"]):
            with self.assertLogs("app", level="WARNING") as reg:
                app_mod.create_app(init_database=False)
        self.assertIn("cualquier origen", "\n".join(reg.output))

    def test_el_log_a_fichero_rota(self):
        ruta = os.path.join(tempfile.mkdtemp(), "sub", "teacherai.log")
        with mock.patch.dict(os.environ, {"LOG_FILE": ruta, "LOG_MAX_BYTES": "2048",
                                          "LOG_BACKUPS": "2"}):
            app_mod.create_app(init_database=False)
        raiz = logging.getLogger()
        rotadores = [h for h in raiz.handlers
                     if h.__class__.__name__ == "RotatingFileHandler"]
        try:
            self.assertTrue(rotadores, "no se instaló el manejador con rotación")
            self.assertEqual(rotadores[-1].maxBytes, 2048)
            self.assertEqual(rotadores[-1].backupCount, 2)
            self.assertTrue(os.path.exists(ruta))
        finally:
            for h in rotadores:
                raiz.removeHandler(h)
                h.close()

    def test_un_log_que_no_se_puede_abrir_no_impide_arrancar(self):
        with mock.patch.dict(os.environ, {"LOG_FILE": "/no/existe/ni/puede/x.log"}):
            with self.assertLogs("app", level="ERROR"):
                self.assertIsNotNone(app_mod.create_app(init_database=False))

    def test_el_texto_del_alumno_no_llega_al_log(self):
        """
        Una redacción es un dato personal y un fichero de log no es sitio para
        guardarla. De cada llamada al modelo se registra cuánto costó, no qué
        decía.
        """
        texto = "Mi redaccion secreta sobre las vacaciones en el pueblo"

        class _Uso:
            prompt_tokens = completion_tokens = total_tokens = 10

        class _Mensaje:
            content = '{"corrected_text": "ok", "errors": [], "level": "B1"}'

        respuesta = type("R", (), {"choices": [type("O", (), {"message": _Mensaje()})()],
                                   "usage": _Uso()})()
        cli = app_mod.create_app(init_database=False).test_client()
        correo = f"log{os.getpid()}@t.es"
        cli.post("/api/auth/register", json={"username": correo.split("@")[0], "email": correo,
                                             "password": "pw123456", "role": "student"})
        acceso = cli.post("/api/auth/login", json={"email": correo, "password": "pw123456"})
        self.assertEqual(acceso.status_code, 200, acceso.get_data(as_text=True)[:300])
        token = acceso.get_json()["token"]
        with self.assertLogs(level="INFO") as reg:
            with mock.patch("llm.client._get_client") as proveedor:
                proveedor.return_value.chat.completions.create.return_value = respuesta
                r = cli.post("/api/correction", json={"user_prompt": texto},
                             headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("redaccion secreta", "\n".join(reg.output))


if __name__ == "__main__":
    unittest.main()
