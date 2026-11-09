#!/usr/bin/env python3
"""
Pruebas del control de versión del esquema.

Por qué existen
---------------
Hasta octubre de 2026 las columnas nuevas se añadían con un parche manual en
`models/database.py`. Si alguien olvidaba añadir una columna a esa lista, la
aplicación arrancaba igual y fallaba más tarde, al tocar la columna que faltaba,
normalmente con un alumno delante.

El mecanismo que lo sustituye tiene que cumplir tres cosas, y son las tres que se
comprueban aquí:

  1. Una base nueva se sella con la revisión actual, para que las migraciones
     futuras arranquen del punto correcto y no intenten recrear tablas.
  2. Una base que viene de antes de las migraciones (sin `alembic_version`) se
     sella en la revisión inicial, no en la cabeza: lo que falte lo aplicará
     `alembic upgrade head`.
  3. Una base por detrás de la cabeza ABORTA el arranque. Servir con un esquema
     viejo es peor que no servir.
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
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")

from sqlalchemy import create_engine, inspect, text  # noqa: E402

import models.database as db_mod  # noqa: E402

REVISION_INICIAL = "630749b23dbb"


class ControlDeVersionDelEsquema(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ruta = os.path.join(self.dir.name, "prueba.db")
        self.engine = create_engine(f"sqlite:///{self.ruta}")
        parche = mock.patch.object(db_mod, "engine", self.engine)
        parche.start()
        self.addCleanup(parche.stop)
        self.cabeza = db_mod._revision_de_cabeza()

    def _version(self):
        with self.engine.begin() as con:
            if not inspect(self.engine).has_table("alembic_version"):
                return None
            fila = con.execute(text("SELECT version_num FROM alembic_version")).fetchone()
            return fila[0] if fila else None

    def test_el_historial_de_migraciones_es_legible(self):
        """Si esto falla, las otras pruebas no comprueban nada."""
        self.assertIsNotNone(self.cabeza, "no se encontró la revisión de cabeza")

    def test_una_base_nueva_se_sella_en_la_cabeza(self):
        db_mod.Base.metadata.create_all(bind=self.engine)
        db_mod._verificar_esquema(base_recien_creada=True)
        self.assertEqual(self._version(), self.cabeza)

    def test_una_base_anterior_a_las_migraciones_se_sella_en_la_inicial(self):
        # Base con tablas pero sin alembic_version, como las de antes
        db_mod.Base.metadata.create_all(bind=self.engine)
        with self.assertRaises(RuntimeError) as ctx:
            db_mod._verificar_esquema(base_recien_creada=False)
        # Se sella en la inicial y se exige migrar, no se sella en la cabeza
        self.assertEqual(self._version(), REVISION_INICIAL)
        self.assertIn("alembic upgrade head", str(ctx.exception))

    def test_una_base_desfasada_aborta_el_arranque(self):
        db_mod.Base.metadata.create_all(bind=self.engine)
        with self.engine.begin() as con:
            con.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            con.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": REVISION_INICIAL})
        with self.assertRaises(RuntimeError) as ctx:
            db_mod._verificar_esquema(base_recien_creada=False)
        self.assertIn(REVISION_INICIAL, str(ctx.exception))
        self.assertIn(self.cabeza, str(ctx.exception))

    def test_una_base_al_dia_no_protesta(self):
        db_mod.Base.metadata.create_all(bind=self.engine)
        with self.engine.begin() as con:
            con.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            con.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": self.cabeza})
        db_mod._verificar_esquema(base_recien_creada=False)  # no debe lanzar

    def test_sellar_no_pisa_una_version_existente(self):
        """Con varios workers de gunicorn, dos procesos pueden sellar a la vez."""
        db_mod.Base.metadata.create_all(bind=self.engine)
        db_mod._sellar(REVISION_INICIAL)
        db_mod._sellar(self.cabeza)
        self.assertEqual(self._version(), REVISION_INICIAL)


    # --- Arranque de verdad (init_db), no solo la comprobación suelta -------
    #
    # Las pruebas de arriba llaman a _verificar_esquema directamente y pasaban,
    # pero init_db envolvía todo en un `except Exception` que registraba el
    # error y seguía adelante: el servicio arrancaba igual con el esquema viejo.
    # Un despliegue desde cero lo saca a la luz; una prueba de la función suelta,
    # no.

    def test_init_db_aborta_de_verdad_con_el_esquema_viejo(self):
        db_mod.Base.metadata.create_all(bind=self.engine)
        with self.engine.begin() as con:
            con.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            con.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": REVISION_INICIAL})
        with mock.patch.dict(os.environ, {"SEED_DEMO_COURSE": "false"}):
            with self.assertRaises(db_mod.EsquemaDesfasado):
                db_mod.init_db()

    def test_init_db_no_recrea_tablas_en_una_base_que_ya_existe(self):
        """
        Con Alembic gobernando el esquema, un create_all en cada arranque vuelve
        a crear lo que una migración acaba de quitar: el esquema deja de ser el
        que dicen las migraciones sin que nadie se entere.
        """
        db_mod.Base.metadata.create_all(bind=self.engine)
        with self.engine.begin() as con:
            con.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            con.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": self.cabeza})
            con.execute(text("DROP TABLE llm_usage"))
        with mock.patch.dict(os.environ, {"SEED_DEMO_COURSE": "false"}):
            db_mod.init_db()
        self.assertNotIn("llm_usage", inspect(self.engine).get_table_names())

    def test_una_base_nueva_si_se_crea_entera(self):
        with mock.patch.dict(os.environ, {"SEED_DEMO_COURSE": "false"}):
            db_mod.init_db()
        tablas = inspect(self.engine).get_table_names()
        for esperada in ("users", "essays", "detected_errors", "llm_usage",
                         "session_exercises", "alembic_version"):
            self.assertIn(esperada, tablas)
        self.assertEqual(self._version(), self.cabeza)


if __name__ == "__main__":
    unittest.main()
