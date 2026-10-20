"""pasar a essays las redacciones ya guardadas

Revision ID: 504b10266c0c
Revises: 3dc19be484ca
Create Date: 2026-10-20 09:53:56.567519

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '504b10266c0c'
down_revision: Union[str, Sequence[str], None] = '3dc19be484ca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Rellena `essays` con las redacciones que ya estaban guardadas dentro del blob
    `exercise_sessions.responses`.

    Se hace en Python y no en SQL porque hay que parsear JSON y contar palabras, y
    porque `json_extract` solo existe en SQLite: la aplicacion declara tambien
    psycopg2 entre sus dependencias, asi que la migracion tiene que funcionar en
    los dos.

    Lo que NO se puede recuperar: los errores concretos. Las sesiones anteriores
    al frontend que guarda `correction` solo conservan el recuento por tipo, de
    modo que `detected_errors` arranca vacia para lo historico y
    `essays.error_count` queda NULO, que significa «no se sabe» y no «cero».
    Esa distincion es justo la que se quiere dejar de perder.

    Es tolerante a propósito: una sesion con el blob roto no debe impedir la
    migracion de las demas, pero se informa de cuantas se quedaron fuera.
    """
    conexion = op.get_bind()
    filas = conexion.execute(sa.text(
        "SELECT id, user_id, essay_id, attempt, responses, created_at "
        "FROM exercise_sessions WHERE responses IS NOT NULL"
    )).fetchall()

    migradas = ilegibles = sin_texto = con_errores = 0
    for sid, uid, eid, attempt, crudo, creada in filas:
        # Se capturan SOLO los fallos de parseo. Un `except Exception` aqui
        # convierte cualquier error de programacion de esta migracion en
        # «blob ilegible» y la deja sin hacer nada en silencio.
        try:
            datos = json.loads(crudo)
        except (json.JSONDecodeError, TypeError, UnicodeDecodeError):
            ilegibles += 1
            continue
        if not isinstance(datos, dict):
            ilegibles += 1
            continue

        texto = datos.get("original_text") or datos.get("redaction")
        if not texto:
            sin_texto += 1
            continue

        correccion = datos.get("correction") if isinstance(datos.get("correction"), dict) else {}
        errores = datos.get("errors")
        if not isinstance(errores, list):
            errores = correccion.get("errors")
        tiene_errores = isinstance(errores, list)
        if tiene_errores:
            con_errores += 1

        conexion.execute(sa.text(
            "INSERT INTO essays (session_id, user_id, essay_id, attempt, original_text, "
            "corrected_text, writing_prompt, level, word_count, error_count, created_at) "
            "VALUES (:sid, :uid, :eid, :att, :txt, :corr, :prompt, :lvl, :wc, :ec, :cre)"
        ), {
            "sid": sid, "uid": uid,
            "eid": eid or datos.get("essay_id"),
            "att": attempt or datos.get("attempt"),
            "txt": texto,
            "corr": datos.get("corrected_text") or correccion.get("corrected_text"),
            "prompt": datos.get("writing_prompt"),
            "lvl": datos.get("level") or correccion.get("level"),
            "wc": len(texto.split()),
            "ec": len(errores) if tiene_errores else None,
            "cre": creada,
        })
        migradas += 1

    print(f"[migracion] redacciones pasadas a essays: {migradas} de {len(filas)} sesiones "
          f"(con lista de errores: {con_errores}; sin texto: {sin_texto}; "
          f"blob ilegible: {ilegibles})")


def downgrade() -> None:
    """Vacia essays. Los datos siguen en el blob `responses`, que no se tocó."""
    op.execute("DELETE FROM detected_errors")
    op.execute("DELETE FROM essays")
