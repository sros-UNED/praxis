"""
Límites de uso del modelo y contador de gasto.

Por qué hace falta
------------------
Cada corrección es una llamada a un modelo de lenguaje y cuesta dinero. Sin
límite, un fallo del frontend que reintente en bucle, una pestaña olvidada o
alguien con ganas de probar pueden gastar en una tarde el presupuesto de un
trimestre. Y sin contador no hay forma de responder a la pregunta que hará
cualquiera antes de meter esto en un aula: cuánto cuesta un grupo de 60.

Dos límites, que no son lo mismo
--------------------------------
El límite POR HORA lo pone flask-limiter y es aproximado: vive en la memoria
de cada worker de gunicorn, que arranca cuatro, así que el límite efectivo es
hasta cuatro veces el configurado. Sirve para cortar ráfagas, que es para lo
que está. Quien quiera que sea exacto puede apuntar RATELIMIT_STORAGE_URI a un
Redis compartido.

El límite DIARIO se cuenta sobre la tabla `llm_usage`, que es la misma para
todos los workers, así que ese sí es exacto. Es el que protege el gasto.

Los dos se cuentan POR USUARIO y no por IP, porque en un aula los sesenta
alumnos salen por la misma IP del centro y un límite por IP los dejaría sin
servicio a los diez minutos.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from functools import wraps

from flask import request
from flask_limiter import Limiter

from llm import consumo_de_la_peticion
from models.database import LlmUsage, SessionLocal

logger = logging.getLogger(__name__)


def _entero(nombre: str, por_defecto: int) -> int:
    try:
        return int(os.getenv(nombre, por_defecto))
    except (TypeError, ValueError):
        logger.warning("%s no es un numero; se usa %s", nombre, por_defecto)
        return por_defecto


# Orientativos y pensados para un uso de clase: una redacción son 2 llamadas
# (corrección y ejercicios) más una por ronda de corrección de ejercicios, así
# que 60 al día da de sobra para una sesión larga y corta un bucle desbocado.
#
# Se leen en cada petición y no al importar el módulo. Cuesta una lectura de
# diccionario y a cambio los límites se pueden cambiar sin reconstruir la
# imagen, y las pruebas pueden fijarlos sin depender del orden de importación.
LIMITE_POR_HORA_POR_DEFECTO = 30
LIMITE_POR_DIA_POR_DEFECTO = 60


def limite_activo() -> bool:
    return os.getenv("LLM_LIMIT_ENABLED", "true").strip().lower() not in ("false", "0", "no")


def limite_por_dia() -> int:
    return _entero("LLM_LIMIT_PER_DAY", LIMITE_POR_DIA_POR_DEFECTO)


# El objeto es global porque los decoradores de las rutas se evaluan al importar
# el modulo; se ata a la aplicacion en create_app con limitador.init_app(app).
limitador = Limiter(
    key_func=lambda: clave_de_usuario(),
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    headers_enabled=True,   # devuelve X-RateLimit-* para que el frontend pueda avisar
)


def clave_de_usuario() -> str:
    """Identidad para el límite: el usuario del token y, si no hay, la IP."""
    usuario = getattr(request, "current_user", None) or {}
    uid = usuario.get("user_id") or usuario.get("id")
    return f"user:{uid}" if uid else f"ip:{request.remote_addr}"


def limite_por_hora() -> str:
    """Límite horario de flask-limiter. Desactivado = un número inalcanzable."""
    if not limite_activo():
        return "1000000 per hour"
    return f"{_entero('LLM_LIMIT_PER_HOUR', LIMITE_POR_HORA_POR_DEFECTO)} per hour"


def _usuario_actual():
    usuario = getattr(request, "current_user", None) or {}
    return usuario.get("user_id") or usuario.get("id")


def llamadas_del_dia(db, user_id: int) -> int:
    desde = datetime.utcnow() - timedelta(days=1)
    return (db.query(LlmUsage)
            .filter(LlmUsage.user_id == user_id, LlmUsage.created_at >= desde)
            .count())


def apuntar(db, *, user_id, route: str, consumo: list) -> None:
    """Guarda una fila por cada llamada al modelo hecha durante la petición."""
    for c in consumo or []:
        db.add(LlmUsage(user_id=user_id, route=route, **c))
    if consumo:
        db.commit()


def con_limite(f):
    """
    Cuenta el gasto de la ruta y corta cuando se pasa del límite diario.

    Va DESPUÉS de @token_required en el orden de decoradores, porque necesita
    saber qué usuario es. El contador se escribe aunque la llamada acabe en
    error del modelo: la llamada se hizo y se pagó igual.
    """
    @wraps(f)
    def envuelta(*args, **kwargs):
        from api.common import error  # local: evita un ciclo de import

        user_id = _usuario_actual()
        ruta = request.path
        if limite_activo() and user_id:
            db = SessionLocal()
            try:
                gastadas = llamadas_del_dia(db, user_id)
            finally:
                db.close()
            if gastadas >= limite_por_dia():
                logger.info("Usuario %s ha llegado al limite diario (%s llamadas)",
                            user_id, gastadas)
                return error(
                    "Daily usage limit reached. Please try again tomorrow.", 429)

        testigo = consumo_de_la_peticion.set([])
        try:
            return f(*args, **kwargs)
        finally:
            consumo = consumo_de_la_peticion.get() or []
            consumo_de_la_peticion.reset(testigo)
            if consumo:
                db = SessionLocal()
                try:
                    apuntar(db, user_id=user_id, route=ruta, consumo=consumo)
                except Exception:
                    db.rollback()
                    # Que no se pueda apuntar el gasto no es motivo para
                    # devolverle un error al alumno: la respuesta ya esta hecha.
                    logger.exception("No se pudo apuntar el consumo de %s", ruta)
                finally:
                    db.close()

    return envuelta


def resumen_de_gasto(db, *, dias: int = 30) -> dict:
    """Lo que ha costado el servicio, para saber lo que cuesta un aula."""
    desde = datetime.utcnow() - timedelta(days=dias)
    filas = db.query(LlmUsage).filter(LlmUsage.created_at >= desde).all()
    tokens = [f.total_tokens for f in filas if f.total_tokens]
    usuarios = {f.user_id for f in filas if f.user_id}
    por_ruta = {}
    for f in filas:
        r = por_ruta.setdefault(f.route, {"llamadas": 0, "tokens": 0})
        r["llamadas"] += 1
        r["tokens"] += f.total_tokens or 0
    return {
        "dias": dias,
        "llamadas": len(filas),
        "usuarios": len(usuarios),
        "tokens_totales": sum(tokens),
        "tokens_por_llamada": round(sum(tokens) / len(tokens), 1) if tokens else None,
        "llamadas_por_usuario": round(len(filas) / len(usuarios), 1) if usuarios else None,
        "sin_recuento_de_tokens": sum(1 for f in filas if not f.total_tokens),
        "por_ruta": por_ruta,
    }
