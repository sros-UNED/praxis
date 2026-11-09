"""
Lo que ve el alumno de su propio progreso.

Deliberadamente NO es el informe del profesor recortado. Son dos lectores con
necesidades opuestas: el profesor necesita saber en quién fijarse de treinta, y
el alumno necesita saber qué hacer mañana. De ahí tres diferencias:

  * El eje es su propia mejora, no su nivel. Comparar a un alumno con su yo de
    septiembre premia el esfuerzo; compararlo con el mejor de la clase premia
    el punto de partida, que no eligió.
  * Hay una racha, que no existe en el informe del profesor. Mide constancia y
    no resultado, y es lo único que puede subir un alumno que escribe mal.
  * La comparación con la clase va por CUÁNTO HA MEJORADO cada uno, sin
    nombres, sin orden y sin puestos. No es una clasificación: un ranking por
    errores por 100 palabras premiaria escribir poco y simple, que es lo
    contrario de lo que se busca, y además ordenaría a los alumnos por cuántos
    de sus errores sabe ver el sistema -- que detecta nueve de cada diez faltas
    de ortografía y menos de la mitad de las de gramática.

No se guarda nada: se calcula al pedirlo, como el resto de los informes.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from models.database import Course, CourseEnrollment, ExerciseSession, User
from services.analytics_service import _student_bundle
from services.dashboard_service import _con_desglose, _mejora, _originales
from services.matriculas import alumnos_del_curso
from services.racha import racha
from teaching.clases import CLASES

logger = logging.getLogger(__name__)

# Con menos de esto no se enseña la nube de compañeros: con cuatro puntos no se
# ve una distribución, se ven cuatro personas señaladas.
MIN_COMPANEROS = 8


def _tasa_global(mejora: dict) -> tuple[float | None, float | None]:
    """Errores por 100 palabras al empezar y ahora, sumando todas las clases."""
    if not mejora.get("disponible"):
        return None, None
    pp, pu = mejora.get("palabras_primeras"), mejora.get("palabras_ultimas")
    if not pp or not pu:
        return None, None
    antes = sum(c["primeras_n"] for c in mejora["clases"]) / pp * 100
    ahora = sum(c["ultimas_n"] for c in mejora["clases"]) / pu * 100
    return round(antes, 2), round(ahora, 2)


def _bajada(antes, ahora):
    """Cuánto han bajado sus errores, en porcentaje. Negativo = han subido."""
    if antes is None or ahora is None or antes <= 0:
        return None
    return round((antes - ahora) / antes * 100, 1)


def _sesiones(db: Session, alumno_id: int) -> list[ExerciseSession]:
    return db.query(ExerciseSession).filter(ExerciseSession.user_id == alumno_id).all()


def _mi_bajada(db: Session, alumno: User, curso_id) -> float | None:
    antes, ahora = _tasa_global(
        _mejora(*_textos_y_errores(db, alumno, curso_id)))
    return _bajada(antes, ahora)


def _textos_y_errores(db: Session, alumno: User, curso_id):
    b = _student_bundle(db, alumno, _sesiones(db, alumno.id), curso_id)
    return b["texts"], b["errors"]


def _companeros(db: Session, alumno: User, curso) -> dict:
    """
    Cuánto ha mejorado cada compañero, sin nombres y sin orden.

    Se devuelven las bajadas sueltas, no una clasificación: el frontend las
    pinta como nube de puntos. Si alguna vez se ordenan y se numeran, deja de
    ser esto y pasa a ser un ranking, con todo lo que eso trae.
    """
    vacio = {"disponible": False, "bajadas": [], "n": 0, "min_companeros": MIN_COMPANEROS}
    if curso is None:
        return dict(vacio, motivo="todavía no estás en ninguna clase")

    bajadas = []
    for otro in alumnos_del_curso(db, curso.id):
        if otro.id == alumno.id:
            continue
        v = _mi_bajada(db, otro, curso.id)
        if v is not None:
            bajadas.append(v)
    if len(bajadas) < MIN_COMPANEROS:
        return dict(vacio, n=len(bajadas),
                    motivo="todavía sois pocos en la clase para comparar")
    return {"disponible": True, "bajadas": sorted(bajadas), "n": len(bajadas),
            "min_companeros": MIN_COMPANEROS}


def mi_progreso(db: Session, alumno_id: int) -> tuple[dict | None, str | None]:
    """Lo que el alumno ve de sí mismo. -> (dict, error)"""
    alumno = db.query(User).filter(User.id == alumno_id).first()
    if not alumno:
        return None, "Usuario no encontrado"

    matricula = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == alumno_id).first()
    curso = (db.query(Course).filter(Course.id == matricula.course_id).first()
             if matricula else None)

    sesiones = _sesiones(db, alumno_id)
    b = _student_bundle(db, alumno, sesiones, curso.id if curso else None)
    mejora = _mejora(b["texts"], b["errors"])
    antes, ahora = _tasa_global(mejora)
    originales = _originales(b["texts"])

    return {
        "alumno": {"nombre": alumno.name, "id": alumno.id},
        "curso": {"id": curso.id, "nombre": curso.name} if curso else None,
        "n_redacciones": len(originales),
        # Cuántas de esas redacciones tienen los errores uno a uno. Las demás
        # no entran en la comparación por clase; al alumno no se le explica por
        # qué, pero el número tiene que cuadrar con lo que ve.
        "n_con_desglose": len(_con_desglose(originales)),
        "antes": antes,
        "ahora": ahora,
        "bajada_pct": _bajada(antes, ahora),
        "clases": [c for c in mejora.get("clases", [])
                   if c["primeras_n"] + c["ultimas_n"] > 0],
        "mejora_disponible": mejora.get("disponible", False),
        "mejora_motivo": mejora.get("motivo"),
        "racha": racha(sesiones),
        "clase": _companeros(db, alumno, curso),
    }, None
