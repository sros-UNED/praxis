"""
Exercise session service for the Teacher AI application.
Handles saving and retrieving student exercise sessions.
"""
import json
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from models.database import ExerciseSession, SessionExercise, Course, CourseEnrollment
from services import normalizacion
from utils import procedencia

logger = logging.getLogger(__name__)


def _is_correct_value(value):
    """Convierte True/False/None al entero que guarda la BD (1/0/None)."""
    if value is None:
        return None
    return 1 if value else 0


def _upsert_exercises(db: Session, session_id: int, exercises: list) -> None:
    """Crea o actualiza (por order_index) los ejercicios de una sesión."""
    for ex in exercises or []:
        order_idx = ex.get('order_index', 0)
        existing = db.query(SessionExercise).filter(
            SessionExercise.session_id == session_id,
            SessionExercise.order_index == order_idx
        ).first()

        fields = dict(
            student_answer=ex.get('student_answer'),
            correct_answer=ex.get('correct_answer'),
            is_correct=_is_correct_value(ex.get('is_correct')),
            score=ex.get('score'),
            exercise_type=ex.get('exercise_type'),
            correction=ex.get('correction'),
            feedback=ex.get('feedback'),
        )
        if existing:
            for key, value in fields.items():
                setattr(existing, key, value)
        else:
            db.add(SessionExercise(
                session_id=session_id,
                question=ex.get('question', ''),
                order_index=order_idx,
                **fields
            ))


def _to_int(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def default_course_for_student(db: Session, user_id: int):
    """Curso de la matrícula más reciente del alumno (o None si no tiene)."""
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == user_id
    ).order_by(CourseEnrollment.enrolled_at.desc(), CourseEnrollment.id.desc()).first()
    return enrollment.course_id if enrollment else None


def save_exercise_session(
    db: Session,
    user_id: int,
    course_id: int = None,
    topic: str = None,
    score: float = None,
    exercise_type: str = None,
    responses: dict = None,
    exercises: list = None,
    essay_id: str = None,
    attempt: int = None
) -> tuple:
    """
    Guarda una nueva sesión de ejercicios.
    exercises: lista de dicts con question, student_answer, correct_answer,
               is_correct, score, order_index, exercise_type.
    Devuelve (session_dict, error_message).
    """
    if course_id:
        course = db.query(Course).filter(Course.id == course_id).first()
        if not course:
            return None, "Curso no encontrado"
    else:
        # El alumno no elige curso al practicar: se asigna el de su matrícula más reciente
        course_id = default_course_for_student(db, user_id)

    session = ExerciseSession(
        user_id=user_id,
        course_id=course_id,
        topic=topic,
        score=score,
        exercise_type=exercise_type,
        # Procedencia: la pone el servidor a partir de su propia configuracion.
        # Si viniera del frontend seria un dato declarado por el cliente, que es
        # justo lo que no sirve para saber con que se corrigio de verdad.
        **procedencia.de_la_correccion(),
        responses=json.dumps(responses) if responses else None,
        updated_at=datetime.utcnow(),
        essay_id=str(essay_id)[:64] if essay_id else None,
        attempt=_to_int(attempt)
    )
    db.add(session)
    db.flush()  # para obtener session.id

    _upsert_exercises(db, session.id, exercises)

    # La redaccion y sus errores pasan tambien a tablas consultables. El blob
    # `responses` se sigue guardando: aqui no se borra nada, las dos cosas
    # conviven para poder comparar mientras dure la transicion.
    try:
        normalizacion.normalizar(db, user_id=user_id, session_id=session.id,
                                 responses=responses, essay_id=session.essay_id,
                                 attempt=session.attempt)
        normalizacion.anotar_ejercicios(db, session_id=session.id, responses=responses)
    except Exception as e:
        # Un fallo normalizando no puede costarle al alumno su sesion
        logger.exception("No se pudo normalizar la sesion %s: %s", session.id, e)

    db.commit()
    db.refresh(session)
    return session.to_dict(), None


def update_session_score(db: Session, session_id: int, user_id: int, score: float,
                         exercises: list = None, responses: dict = None) -> tuple:
    """
    Actualiza la nota de una sesión del usuario, añade/actualiza sus ejercicios y,
    si se envía, el estado de la práctica (responses) para poder retomarla.
    """
    session = db.query(ExerciseSession).filter(
        ExerciseSession.id == session_id,
        ExerciseSession.user_id == user_id
    ).first()
    if not session:
        return None, "Sesión no encontrada"

    session.score = score
    session.updated_at = datetime.utcnow()
    if responses is not None:
        session.responses = json.dumps(responses)
    _upsert_exercises(db, session.id, exercises)

    # La redaccion y sus errores pasan tambien a tablas consultables. El blob
    # `responses` se sigue guardando: aqui no se borra nada, las dos cosas
    # conviven para poder comparar mientras dure la transicion.
    try:
        normalizacion.normalizar(db, user_id=user_id, session_id=session.id,
                                 responses=responses, essay_id=session.essay_id,
                                 attempt=session.attempt)
        normalizacion.anotar_ejercicios(db, session_id=session.id, responses=responses)
    except Exception as e:
        # Un fallo normalizando no puede costarle al alumno su sesion
        logger.exception("No se pudo normalizar la sesion %s: %s", session.id, e)

    db.commit()
    db.refresh(session)
    return session.to_dict(), None


def _load_responses(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw) if raw else {}
        return data if isinstance(data, dict) else {}
    except (TypeError, ValueError):
        return {}


def list_sessions_with_progress(db: Session, user_id: int) -> list:
    """
    Sesiones del usuario con nombre de curso y progreso.
    Los ejercicios se agrupan de 3 en 3 (order_index 0-2, 3-5, ...): cada grupo
    cuenta como un ejercicio, y está completado si sus 3 preguntas tienen respuesta.
    """
    result = []
    for session in get_user_sessions(db, user_id):
        course_name = None
        if session.get('course_id'):
            course = db.query(Course).filter(Course.id == session['course_id']).first()
            course_name = course.name if course else None

        snapshot = _load_responses(session.get('responses'))
        practice = snapshot.get('practice') if isinstance(snapshot.get('practice'), dict) else None
        if practice is not None or snapshot.get('step') == 'no_errors':
            # Sesiones nuevas: el progreso sale del estado guardado de la práctica
            items = snapshot.get('exercises') or []
            done = sum(
                1 for it in items
                if isinstance(it, dict) and it.get('exercises')
                and all(str(q.get('answer') or '').strip() for q in it['exercises'])
            )
            finished = snapshot.get('step') in ('finished', 'no_errors') or (practice or {}).get('phase') == 'finished'
            result.append({
                'id': session.get('id'),
                'course_id': session.get('course_id'),
                'course_name': course_name,
                'topic': session.get('topic'),
                'score': session.get('score'),
                'total_exercises': len(items),
                'completed_exercises': done,
                'last_activity': session.get('updated_at') or session.get('created_at'),
                'status': 'completed' if finished else 'in_progress'
            })
            continue

        # Sesiones antiguas (sin estado guardado)
        exercises = db.query(SessionExercise).filter(
            SessionExercise.session_id == session.get('id')
        ).all()
        groups = {}
        for ex in exercises:
            groups.setdefault(ex.order_index // 3, []).append(ex)
        total_groups = (len(exercises) + 2) // 3 if exercises else 0
        completed_groups = sum(
            1 for group in groups.values()
            if all(ex.student_answer and ex.student_answer.strip() for ex in group)
        )

        result.append({
            'id': session.get('id'),
            'course_id': session.get('course_id'),
            'course_name': course_name,
            'topic': session.get('topic'),
            'score': session.get('score'),
            'total_exercises': total_groups,
            'completed_exercises': completed_groups,
            'last_activity': session.get('created_at'),
            'status': 'completed' if session.get('score') else 'in_progress'
        })
    return result


def get_user_sessions(db: Session, user_id: int, limit: int = 50) -> list:
    """Get all exercise sessions for a user"""
    sessions = db.query(ExerciseSession).filter(
        ExerciseSession.user_id == user_id
    ).order_by(ExerciseSession.created_at.desc()).limit(limit).all()
    
    return [session.to_dict() for session in sessions]


def get_user_sessions_by_course(db: Session, user_id: int, course_id: int) -> list:
    """Get all exercise sessions for a user in a specific course"""
    sessions = db.query(ExerciseSession).filter(
        ExerciseSession.user_id == user_id,
        ExerciseSession.course_id == course_id
    ).order_by(ExerciseSession.created_at.desc()).all()
    
    return [session.to_dict() for session in sessions]


def get_user_stats(db: Session, user_id: int) -> dict:
    """Get user's overall exercise statistics"""
    sessions = db.query(ExerciseSession).filter(
        ExerciseSession.user_id == user_id
    ).all()
    
    # Count total exercises from session_exercises table
    total_exercises = 0
    for session in sessions:
        if session.exercises:
            total_exercises += len(session.exercises)
    
    avg_score = 0
    last_session = None
    
    # Calculate average from sessions that have scores
    scores_with_values = [s.score for s in sessions if s.score is not None]
    if scores_with_values:
        avg_score = sum(scores_with_values) / len(scores_with_values)
    
    if sessions:
        last_session = sessions[0].to_dict()
    
    return {
        'total_exercises': total_exercises,
        'avg_score': round(avg_score, 2) if avg_score else 0,
        'last_session': last_session
    }


def get_session_by_id(db: Session, session_id: int, user_id: int) -> tuple:
    """Get a specific exercise session"""
    session = db.query(ExerciseSession).filter(
        ExerciseSession.id == session_id,
        ExerciseSession.user_id == user_id
    ).first()
    
    if not session:
        return None, "Sesión no encontrada"
    
    return session.to_dict(), None