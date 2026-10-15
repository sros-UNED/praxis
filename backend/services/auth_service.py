"""
Authentication service for the Teacher AI application.
Handles user registration, login, and JWT token generation.
"""
import os
from dotenv import load_dotenv
load_dotenv()

import jwt
import bcrypt
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from models.database import User, Course, CourseEnrollment

# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("JWT_SECRET_KEY environment variable is required")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def create_access_token(user_id: int, role: str) -> str:
    """Create a JWT access token"""
    expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode = {
        "user_id": user_id,
        "role": role,
        "exp": expire
    }
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> dict:
    """Decode a JWT token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def _resolve_course(db: Session, course) -> "Course | None":
    """Acepta el id del curso (int o str numérica) o, por compatibilidad, su nombre."""
    if course is None or course == "":
        return None
    try:
        return db.query(Course).filter(Course.id == int(course)).first()
    except (TypeError, ValueError):
        return db.query(Course).filter(Course.name == str(course)).first()


def register_user(db: Session, email: str, password: str, name: str, role: str, course=None) -> tuple:
    """
    Register a new user.
    Returns: (user_dict, error_message)
    """
    # Validate role
    if role not in ['teacher', 'student']:
        return None, "El rol debe ser 'teacher' o 'student'"
    
    # Check if email already exists
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        return None, "El correo electrónico ya está registrado"
    
    # Resolve the selected course (students only)
    selected_course = None
    if role == 'student' and course not in (None, ""):
        selected_course = _resolve_course(db, course)
        if not selected_course:
            return None, "El curso seleccionado no existe"

    # Hash password
    password_hash = hash_password(password)
    
    # Create user
    user = User(
        email=email,
        password_hash=password_hash,
        name=name,
        role=role,
        course=selected_course.name if selected_course else None
    )
    db.add(user)
    db.flush()  # obtener user.id antes de crear la matrícula

    # Antes solo se guardaba el nombre en users.course y no se creaba la
    # matrícula, por eso el profesor no veía al alumno en su curso.
    if selected_course:
        db.add(CourseEnrollment(course_id=selected_course.id, student_id=user.id))

    db.commit()
    db.refresh(user)
    
    # Create token
    token = create_access_token(user.id, user.role)
    
    return {
        'user': user.to_dict(),
        'token': token
    }, None


def login_user(db: Session, email: str, password: str) -> tuple:
    """
    Login a user.
    Returns: (user_dict, error_message)
    """
    # Find user by email
    user = db.query(User).filter(User.email == email).first()
    if not user:
        return None, "Este correo electrónico no está registrado. ¿Quieres crear una cuenta?"
    
    # Verify password
    if not verify_password(password, user.password_hash):
        return None, "Contraseña incorrecta. Inténtalo de nuevo."
    
    # Create token
    token = create_access_token(user.id, user.role)
    
    return {
        'user': user.to_dict(),
        'token': token
    }, None


def get_user_by_id(db: Session, user_id: int) -> User:
    """Get a user by ID"""
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_email(db: Session, email: str) -> User:
    """Get a user by email"""
    return db.query(User).filter(User.email == email).first()