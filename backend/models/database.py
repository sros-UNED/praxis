"""
Database models for the Teacher AI application.
Uses SQLAlchemy with SQLite.
"""
import logging
import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text, inspect, text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

logger = logging.getLogger(__name__)

# Create the base class for models
Base = declarative_base()

# Database configuration
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance', 'teacher_ai.db')
DATABASE_URL = os.getenv("DATABASE_URL", f'sqlite:///{DB_PATH}')

# Create engine
engine = create_engine(DATABASE_URL, echo=False)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class User(Base):
    """User model for both teachers and students"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)  # 'teacher' or 'student'
    course = Column(String(255), nullable=True)  # Course the student is enrolled in
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    courses_teaching = relationship("Course", back_populates="teacher")
    enrollments = relationship("CourseEnrollment", back_populates="student")
    exercise_sessions = relationship("ExerciseSession", back_populates="user")
    
    def to_dict(self):
        """Convert user to dictionary"""
        return {
            'id': self.id,
            'username': self.name,
            'email': self.email,
            'role': self.role,
            'course': self.course,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Course(Base):
    """Course model created by teachers"""
    __tablename__ = 'courses'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    teacher_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    teacher = relationship("User", back_populates="courses_teaching")
    enrollments = relationship("CourseEnrollment", back_populates="course")
    sessions = relationship("ExerciseSession", back_populates="course")
    
    def to_dict(self):
        """Convert course to dictionary"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'teacher_id': self.teacher_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'student_count': len(self.enrollments) if self.enrollments else 0
        }


class CourseEnrollment(Base):
    """Enrollment model linking students to courses"""
    __tablename__ = 'course_enrollments'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(Integer, ForeignKey('courses.id'), nullable=False)
    student_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    enrolled_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    course = relationship("Course", back_populates="enrollments")
    student = relationship("User", back_populates="enrollments")
    
    def to_dict(self):
        """Convert enrollment to dictionary"""
        return {
            'id': self.id,
            'course_id': self.course_id,
            'student_id': self.student_id,
            'enrolled_at': self.enrolled_at.isoformat() if self.enrolled_at else None
        }


class ExerciseSession(Base):
    """Exercise session model storing student exercise results"""
    __tablename__ = 'exercise_sessions'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    course_id = Column(Integer, ForeignKey('courses.id'), nullable=True)
    topic = Column(String(255), nullable=True)
    score = Column(Float, nullable=True)
    exercise_type = Column(String(100), nullable=True)
    # Keep responses for backwards compatibility, but new exercises go to session_exercises
    responses = Column(Text, nullable=True)  # JSON string (deprecated, use exercises relationship)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Datos para análisis de aprendizaje (añadidos en oct-2026; nulos en sesiones antiguas)
    updated_at = Column(DateTime, nullable=True)            # última vez que se guardó la sesión
    essay_id = Column(String(64), nullable=True)            # misma redacción: original y sus reescrituras
    attempt = Column(Integer, nullable=True)                # 1 = texto original, 2+ = reescrituras
    # Procedencia: con qué se corrigió. Lo rellena el servidor, no el frontend.
    # Sin esto no se puede saber meses después si una sesión la corrigió el
    # modelo comercial o el propio, ni con qué versión del contrato.
    provider = Column(String(32), nullable=True)            # openai, vllm, ollama...
    model = Column(String(128), nullable=True)              # gpt-4o-2024-08-06, Llama-3.3-70B...
    prompt_version = Column(String(16), nullable=True)      # hash del contrato de corrección
    app_commit = Column(String(16), nullable=True)          # commit desplegado
    
    # Relationships
    user = relationship("User", back_populates="exercise_sessions")
    course = relationship("Course", back_populates="sessions")
    exercises = relationship("SessionExercise", back_populates="session", cascade="all, delete-orphan")
    # uselist=False: una sesion corrige una redaccion. Es la via por la que el
    # informe del profesor lee el texto y los errores sin parsear `responses`.
    essay = relationship("Essay", back_populates="session", uselist=False,
                         cascade="all, delete-orphan")
    
    def to_dict(self):
        """Convert session to dictionary"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'course_id': self.course_id,
            'topic': self.topic,
            'score': self.score,
            'exercise_type': self.exercise_type,
            'responses': self.responses,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'essay_id': self.essay_id,
            'attempt': self.attempt,
            'provider': self.provider,
            'model': self.model,
            'prompt_version': self.prompt_version,
            'app_commit': self.app_commit,
            'exercises': [e.to_dict() for e in self.exercises] if self.exercises else []
        }


class Essay(Base):
    """
    Una redaccion entregada por un alumno, con lo que el sistema dijo de ella.

    Existe porque hasta ahora el texto y el nivel estimado vivian dentro del
    campo de texto `exercise_sessions.responses`, un JSON que rellenaba el
    frontend y que el backend no validaba: para contar algo habia que leer todos
    los blobs y parsearlos, y si el frontend cambiaba una clave los datos
    antiguos dejaban de ser legibles.
    """
    __tablename__ = 'essays'

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey('exercise_sessions.id'), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    essay_id = Column(String(64), nullable=True, index=True)  # agrupa original y reescrituras
    attempt = Column(Integer, nullable=True)                  # 1 = original, 2+ = reescrituras
    original_text = Column(Text, nullable=True)
    corrected_text = Column(Text, nullable=True)
    writing_prompt = Column(Text, nullable=True)              # consigna que se le dio
    level = Column(String(8), nullable=True)                  # nivel CEFR estimado
    word_count = Column(Integer, nullable=True)
    error_count = Column(Integer, nullable=True)              # errores declarados por el sistema
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    session = relationship("ExerciseSession", back_populates="essay")
    errors = relationship("DetectedError", back_populates="essay",
                          cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'id': self.id, 'session_id': self.session_id, 'user_id': self.user_id,
            'essay_id': self.essay_id, 'attempt': self.attempt,
            'level': self.level, 'word_count': self.word_count,
            'error_count': self.error_count,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class DetectedError(Base):
    """
    Un error concreto que el sistema señalo en una redaccion.

    `error_class` es la clase linguistica deducida por el servidor de la forma de
    los campos, no pedida al modelo: es lo que permite comparar la mejora por
    clase de error, que es el contraste que separa el efecto de la herramienta
    del simple paso del tiempo.
    """
    __tablename__ = 'detected_errors'

    id = Column(Integer, primary_key=True, autoincrement=True)
    essay_id_fk = Column(Integer, ForeignKey('essays.id'), nullable=False, index=True)
    position = Column(Integer, nullable=True)        # orden dentro de la correccion
    start = Column(Integer, nullable=True)           # offset de inicio en el texto
    end = Column(Integer, nullable=True)             # offset de fin
    fragment = Column(Text, nullable=True)           # lo que escribio el alumno (null si falta)
    correction = Column(Text, nullable=True)         # lo que deberia poner ('' si sobra)
    system_type = Column(String(32), nullable=True)  # etiqueta del sistema: grammatical...
    error_class = Column(String(24), nullable=True, index=True)  # clase deducida
    description = Column(Text, nullable=True)        # la regla, tal como la explico
    exercised = Column(Integer, nullable=True)       # 1 si genero ejercicio, 0 si no, null sin saber
    created_at = Column(DateTime, default=datetime.utcnow)

    essay = relationship("Essay", back_populates="errors")

    def to_dict(self):
        return {
            'id': self.id, 'position': self.position,
            'start': self.start, 'end': self.end,
            'fragment': self.fragment, 'correction': self.correction,
            'system_type': self.system_type, 'error_class': self.error_class,
            'exercised': self.exercised,
        }


class LlmUsage(Base):
    """
    Una fila por llamada al modelo: quien la hizo, a que ruta, con que modelo y
    cuanto costo.

    Sirve para dos cosas distintas. La primera es saber lo que cuesta de verdad
    un aula -- sin esto, "cuanto gasta un grupo de 60 alumnos en un trimestre"
    es una estimacion de servilleta. La segunda es aplicar el limite diario de
    uso: el limite por hora de flask-limiter vive en la memoria de cada worker y
    por tanto se multiplica por el numero de workers, mientras que contar filas
    aqui da el mismo numero se mire desde donde se mire.

    No se guarda ningun texto del alumno, solo el recuento.
    """
    __tablename__ = 'llm_usage'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=True, index=True)
    route = Column(String(64), nullable=False, index=True)
    provider = Column(String(32), nullable=True)
    model = Column(String(128), nullable=True)
    temperature = Column(Float, nullable=True)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)
    total_tokens = Column(Integer, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'route': self.route,
            'provider': self.provider,
            'model': self.model,
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'duration_ms': self.duration_ms,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class SessionExercise(Base):
    """Individual exercise within a session - stores question, answer, and score"""
    __tablename__ = 'session_exercises'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey('exercise_sessions.id'), nullable=False)
    question = Column(Text, nullable=False)
    student_answer = Column(Text, nullable=True)
    correct_answer = Column(Text, nullable=True)
    is_correct = Column(Integer, nullable=True)  # 1 = correct, 0 = incorrect, null = not evaluated
    score = Column(Float, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)  # To maintain exercise order
    exercise_type = Column(String(50), nullable=True)  # 'multiple', 'fillBlank', 'textFree', etc.
    correction = Column(Text, nullable=True)  # AI correction/feedback
    feedback = Column(Text, nullable=True)  # Additional feedback
    # Que practica esta pregunta. `skill` es lo que declara el generador, texto
    # libre; `target_class` es una de las seis clases de error, deducida de la
    # forma del ejercicio y nula cuando de su forma no se deduce (ver
    # services/normalizacion.clase_del_ejercicio).
    skill = Column(String(255), nullable=True)
    target_class = Column(String(20), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    session = relationship("ExerciseSession", back_populates="exercises")
    
    def to_dict(self):
        """Convert session exercise to dictionary"""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'question': self.question,
            'student_answer': self.student_answer,
            'correct_answer': self.correct_answer,
            'is_correct': bool(self.is_correct) if self.is_correct is not None else None,
            'score': self.score,
            'order_index': self.order_index,
            'exercise_type': self.exercise_type,
            'correction': self.correction,
            'feedback': self.feedback,
            'skill': self.skill,
            'target_class': self.target_class,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


def get_db():
    """Get a database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# El esquema lo gestiona Alembic desde octubre de 2026 (ver backend/migrations/).
#
# Antes de eso, las columnas añadidas después de crear la base se parcheaban aquí
# a mano, porque `create_all` no toca las tablas que ya existen: era la lista
# _ADDED_COLUMNS con updated_at, essay_id y attempt de exercise_sessions. Ese
# mecanismo funcionaba pero no dejaba constancia de en qué versión estaba cada
# base, no se podía revertir y dependía de que alguien se acordara de añadir
# cada columna nueva a la lista. Esas tres columnas están ahora en la revisión
# inicial de Alembic (630749b23dbb).
#
# A partir de aquí:
#   - una base NUEVA (tests, primer arranque) la crea create_all y se sella con
#     la revisión actual, para que las migraciones futuras arranquen del punto
#     correcto;
#   - una base EXISTENTE solo se modifica con `alembic upgrade head`, y si está
#     por detrás la aplicación se niega a arrancar en vez de servir con un
#     esquema viejo.


def _revision_de_cabeza() -> str | None:
    """La última revisión de migrations/versions, o None si Alembic no está."""
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory
    except ImportError:
        return None
    ini = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alembic.ini")
    if not os.path.exists(ini):
        return None
    try:
        return ScriptDirectory.from_config(Config(ini)).get_current_head()
    except Exception as e:  # configuración rota: se avisa, no se bloquea el arranque
        logger.warning("No se pudo leer el historial de migraciones: %s", e)
        return None


def _sellar(revision: str) -> None:
    """Marca una base recién creada como si ya tuviera aplicadas las migraciones."""
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS alembic_version "
            "(version_num VARCHAR(32) NOT NULL, "
            "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"))
        ya = conn.execute(text("SELECT version_num FROM alembic_version")).fetchone()
        if not ya:
            conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"),
                         {"v": revision})
            logger.info("Base nueva sellada en la revisión %s", revision)


class EsquemaDesfasado(RuntimeError):
    """La base está por detrás de las migraciones que el código espera."""


def _verificar_esquema(base_recien_creada: bool) -> None:
    """
    Comprueba que la base está a la altura del código, y aborta si no lo está.

    Arrancar con un esquema viejo es peor que no arrancar: la aplicación parece
    funcionar y falla al tocar la columna que falta, normalmente con un alumno
    delante.
    """
    cabeza = _revision_de_cabeza()
    if cabeza is None:
        return  # sin Alembic disponible no hay nada que comprobar
    if base_recien_creada:
        _sellar(cabeza)
        return
    with engine.begin() as conn:
        insp = inspect(engine)
        if not insp.has_table("alembic_version"):
            # Base anterior a las migraciones: se sella en la revisión inicial y
            # `alembic upgrade head` aplicará lo que falte.
            _sellar("630749b23dbb")
            actual = "630749b23dbb"
        else:
            fila = conn.execute(text("SELECT version_num FROM alembic_version")).fetchone()
            actual = fila[0] if fila else None
    if actual != cabeza:
        raise EsquemaDesfasado(
            f"La base de datos está en la revisión {actual} y el código espera "
            f"{cabeza}. Ejecuta `alembic upgrade head` desde backend/ antes de "
            f"arrancar.")


def init_db():
    """Initialize the database and create all tables"""
    try:
        # Create instance directory if it doesn't exist
        instance_dir = os.path.dirname(DB_PATH)
        if not os.path.exists(instance_dir):
            os.makedirs(instance_dir)
        
        # ¿Es una base nueva? Hay que saberlo ANTES de crear las tablas.
        base_nueva = not inspect(engine).has_table("users")

        # Las tablas se crean de golpe SOLO cuando la base es nueva, y entonces
        # se sella la revisión de cabeza. En una base que ya existe manda
        # Alembic y create_all no debe tocarla: si se ejecuta en cada arranque
        # vuelve a crear lo que una migración acaba de quitar, de modo que el
        # esquema deja de ser el que dicen las migraciones y el `downgrade` de
        # cualquiera de ellas se queda a medias sin que nadie se entere.
        if base_nueva:
            Base.metadata.create_all(bind=engine, checkfirst=True)
        _verificar_esquema(base_nueva)

        # Curso de demostración: cómodo en desarrollo, indeseable en el aula,
        # donde aparecería un curso que nadie ha creado en el panel del profesor.
        if os.getenv("SEED_DEMO_COURSE", "true").lower() not in ("true", "1", "yes"):
            return

        # Create demo course if it doesn't exist
        db = SessionLocal()
        try:
            existing_course = db.query(Course).filter(Course.name == 'Curso Demo').first()
            if not existing_course:
                # Check if there's at least one user to assign as teacher
                first_teacher = db.query(User).filter(User.role == 'teacher').first()
                teacher_id = first_teacher.id if first_teacher else None
                
                if teacher_id:
                    demo_course = Course(
                        name='Curso Demo',
                        description='Curso de demostración para probar la aplicación',
                        teacher_id=teacher_id
                    )
                    db.add(demo_course)
                    db.commit()
                    logger.info("Curso Demo created successfully")
        except Exception as e:
            logger.error(f"Error creating demo course: {e}")
            db.rollback()

        # El backfill de matrículas que faltaban por el bug del registro se
        # ejecutaba aquí en CADA arranque, recorriendo todos los alumnos cada
        # vez para reparar algo que ya no se rompe: auth_service crea la fila al
        # registrar. Es una corrección de datos de una sola vez y vive ahora en
        # la migración 71de9754c3ae.
        finally:
            db.close()
    except EsquemaDesfasado:
        # Esta SI tumba el arranque, a proposito. Arrancar con un esquema viejo
        # es peor que no arrancar: la aplicacion parece funcionar y falla al
        # tocar la columna que falta, normalmente con un alumno delante.
        raise
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        # Lo demas (el curso de demostracion, el directorio) no impide servir