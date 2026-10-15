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
    
    # Relationships
    user = relationship("User", back_populates="exercise_sessions")
    course = relationship("Course", back_populates="sessions")
    exercises = relationship("SessionExercise", back_populates="session", cascade="all, delete-orphan")
    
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
            'exercises': [e.to_dict() for e in self.exercises] if self.exercises else []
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
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


def get_db():
    """Get a database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Columnas añadidas después de crear la BD: create_all no las añade a tablas existentes
_ADDED_COLUMNS = {
    'exercise_sessions': {
        'updated_at': 'TIMESTAMP',
        'essay_id': 'VARCHAR(64)',
        'attempt': 'INTEGER',
    },
}


def _migrate_columns():
    """Añade las columnas nuevas que falten (ALTER TABLE ADD COLUMN, no toca los datos)."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if not insp.has_table(table):
                continue
            existing = {c['name'] for c in insp.get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}'))
                    logger.info(f"Added column {table}.{name}")


def init_db():
    """Initialize the database and create all tables"""
    try:
        # Create instance directory if it doesn't exist
        instance_dir = os.path.dirname(DB_PATH)
        if not os.path.exists(instance_dir):
            os.makedirs(instance_dir)
        
        # Create all tables (checkfirst=True avoids errors if tables exist)
        Base.metadata.create_all(bind=engine, checkfirst=True)
        _migrate_columns()
        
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

        # Backfill: alumnos registrados con un curso en users.course pero sin
        # fila en course_enrollments (bug del registro anterior).
        try:
            backfilled = 0
            students = db.query(User).filter(User.role == 'student', User.course.isnot(None)).all()
            for student in students:
                course = db.query(Course).filter(Course.name == student.course).first()
                if not course:
                    continue
                exists = db.query(CourseEnrollment).filter(
                    CourseEnrollment.course_id == course.id,
                    CourseEnrollment.student_id == student.id
                ).first()
                if not exists:
                    db.add(CourseEnrollment(course_id=course.id, student_id=student.id))
                    backfilled += 1
            if backfilled:
                db.commit()
                logger.info(f"Backfilled {backfilled} missing course enrollments")
        except Exception as e:
            logger.error(f"Error backfilling enrollments: {e}")
            db.rollback()
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        # Don't crash, just log the error