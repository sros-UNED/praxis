"""
Comprobación de salud del servicio.

Para qué sirve
--------------
Que el proceso esté vivo no quiere decir que el servicio funcione: lo que suele
romperse es la base de datos —el volumen no montado, la base por detrás de las
migraciones— y eso un `docker ps` no lo ve. Esta ruta lo comprueba de verdad,
y es la que usa el healthcheck del compose para no dar por bueno un contenedor
que arranca y no sirve.

Qué NO devuelve: ni el modelo, ni el proveedor, ni nada que no haga falta para
saber si hay que mirar los logs. Es una ruta sin autenticación.
"""

import logging

from flask import Blueprint, jsonify

from models.database import SessionLocal, _revision_de_cabeza
from utils import procedencia

logger = logging.getLogger(__name__)
bp = Blueprint("health", __name__, url_prefix="/api")


@bp.route("/health", methods=["GET"])
def health():
    from sqlalchemy import text as sql

    detalle = {"app_commit": procedencia.app_commit(),
               "schema_revision": None, "schema_up_to_date": None}
    db = SessionLocal()
    try:
        # Dos comprobaciones distintas y conviene no mezclarlas: que la base
        # responda, y en que revision esta. Que no se sepa la segunda no
        # significa que falle la primera.
        db.execute(sql("SELECT 1"))
        detalle["database"] = "ok"
    except Exception as e:
        logger.error("Healthcheck: la base de datos no responde: %s", e)
        detalle["database"] = "error"
        return jsonify({"status": "error", **detalle}), 503
    else:
        try:
            revision = db.execute(sql("SELECT version_num FROM alembic_version")).scalar()
            esperada = _revision_de_cabeza()
            detalle["schema_revision"] = revision
            detalle["schema_up_to_date"] = (revision == esperada) if esperada else None
        except Exception:
            # Base sin Alembic: no esta gestionada, pero responde. Se informa
            # como desconocido, que es lo que es.
            logger.info("Healthcheck: la base no tiene tabla de revisiones")
    finally:
        db.close()

    if detalle["schema_up_to_date"] is False:
        # El servicio responde, pero con un esquema viejo: hay que verlo.
        return jsonify({"status": "degraded", **detalle}), 503
    return jsonify({"status": "ok", **detalle}), 200
