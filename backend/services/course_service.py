"""
Course service for the Teacher AI application.
Handles course CRUD operations and student enrollment.
"""
import logging
from sqlalchemy.orm import Session
from models.database import Course, CourseEnrollment, User, ExerciseSession
from services.auth_service import get_user_by_email

logger = logging.getLogger(__name__)


def create_course(db: Session, name: str, description: str, teacher_id: int) -> tuple:
    """
    Create a new course.
    Returns: (course_dict, error_message)
    """
    course = Course(
        name=name,
        description=description,
        teacher_id=teacher_id
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    
    return course.to_dict(), None


def get_courses_by_teacher(db: Session, teacher_id: int) -> list:
    """Get all courses for a teacher"""
    courses = db.query(Course).filter(Course.teacher_id == teacher_id).all()
    return [course.to_dict() for course in courses]


def get_course_by_id(db: Session, course_id: int) -> Course:
    """Get a course by ID"""
    return db.query(Course).filter(Course.id == course_id).first()


def update_course(db: Session, course_id: int, teacher_id: int, name: str = None, description: str = None) -> tuple:
    """
    Update a course.
    Returns: (course_dict, error_message)
    """
    course = get_course_by_id(db, course_id)
    if not course:
        return None, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return None, "No tienes permiso para editar este curso"
    
    if name:
        course.name = name
    if description is not None:
        course.description = description
    
    db.commit()
    db.refresh(course)
    
    return course.to_dict(), None


def delete_course(db: Session, course_id: int, teacher_id: int) -> tuple:
    """
    Delete a course.
    Returns: (success, error_message)
    """
    course = get_course_by_id(db, course_id)
    if not course:
        return False, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return False, "No tienes permiso para eliminar este curso"
    
    # Delete enrollments first
    db.query(CourseEnrollment).filter(CourseEnrollment.course_id == course_id).delete()
    
    db.delete(course)
    db.commit()
    
    return True, None


def enroll_student(db: Session, course_id: int, teacher_id: int, student_email: str = None, student_id: int = None) -> tuple:
    """
    Enroll a student in a course.
    Returns: (enrollment_dict, error_message)
    """
    # Verify course exists and belongs to teacher
    course = get_course_by_id(db, course_id)
    if not course:
        return None, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return None, "No tienes permiso para añadir alumnos a este curso"
    
    # Find student by email or ID
    if student_id:
        student = db.query(User).filter(User.id == student_id).first()
    elif student_email:
        student = get_user_by_email(db, student_email)
    else:
        return None, "Se requiere email o ID del estudiante"
    
    if not student:
        return None, "Alumno no encontrado"
    
    if student.role != 'student':
        return None, "El usuario no es un alumno"
    
    # Check if already enrolled
    existing = db.query(CourseEnrollment).filter(
        CourseEnrollment.course_id == course_id,
        CourseEnrollment.student_id == student.id
    ).first()
    
    if existing:
        return None, "El alumno ya está matriculado en este curso"
    
    # Create enrollment
    enrollment = CourseEnrollment(
        course_id=course_id,
        student_id=student.id
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    
    return enrollment.to_dict(), None


def unenroll_student(db: Session, course_id: int, teacher_id: int, student_id: int) -> tuple:
    """
    Remove a student from a course.
    Returns: (success, error_message)
    """
    # Verify course belongs to teacher
    course = get_course_by_id(db, course_id)
    if not course:
        return False, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return False, "No tienes permiso para eliminar alumnos de este curso"
    
    # Find and delete enrollment
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.course_id == course_id,
        CourseEnrollment.student_id == student_id
    ).first()
    
    if not enrollment:
        return False, "Alumno no encontrado en este curso"
    
    db.delete(enrollment)
    db.commit()
    
    return True, None


def get_course_students(db: Session, course_id: int, teacher_id: int) -> tuple:
    """
    Get all students in a course with their exercise stats.
    Returns: (students_list, error_message)
    """
    # Verify course belongs to teacher
    course = get_course_by_id(db, course_id)
    if not course:
        return None, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return None, "No tienes permiso para ver los alumnos de este curso"
    
    # Get all enrollments
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.course_id == course_id
    ).all()
    
    students_data = []
    for enrollment in enrollments:
        student = db.query(User).filter(User.id == enrollment.student_id).first()
        if student:
            # Get student's exercise stats
            sessions = db.query(ExerciseSession).filter(
                ExerciseSession.user_id == student.id,
                ExerciseSession.course_id == course_id
            ).all()
            
            # El promedio se calcula sobre las sesiones QUE TIENEN NOTA, no
            # sobre todas. Antes el numerador descartaba las que no la tienen y
            # el denominador las contaba igual, asi que una sesion sin corregir
            # no bajaba la media: la hundia. Y el `if s.score` descartaba
            # ademas a quien saco un 0 legitimo mientras lo seguia contando
            # abajo. Un alumno con un 80 y una sesion sin nota salia con 40.
            total_exercises = len(sessions)
            con_nota = [s.score for s in sessions if s.score is not None]
            avg_score = sum(con_nota) / len(con_nota) if con_nota else None
            
            students_data.append({
                'id': student.id,
                'name': student.name,
                'email': student.email,
                'enrolled_at': enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
                'total_exercises': total_exercises,
                # Nulo cuando no hay ninguna nota, que no es lo mismo que un
                # cero. `scored_sessions` dice sobre cuantas se ha calculado,
                # para que la pantalla pueda avisar si son pocas.
                'avg_score': round(avg_score, 2) if avg_score is not None else None,
                'scored_sessions': len(con_nota),
            })
    
    return students_data, None


def get_student_courses(db: Session, student_id: int) -> list:
    """Get all courses a student is enrolled in"""
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == student_id
    ).all()
    
    courses = []
    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        if course:
            courses.append(course.to_dict())
    
    return courses


def get_teacher_stats(db: Session, teacher_id: int) -> dict:
    """Get global statistics for a teacher"""
    courses = db.query(Course).filter(Course.teacher_id == teacher_id).all()
    
    total_courses = len(courses)
    total_students = 0
    total_sessions = 0
    total_score = 0
    sessions_count = 0
    
    for course in courses:
        enrollments = db.query(CourseEnrollment).filter(
            CourseEnrollment.course_id == course.id
        ).all()
        total_students += len(enrollments)
        
        for enrollment in enrollments:
            # Get all sessions for this student
            all_sessions = db.query(ExerciseSession).filter(
                ExerciseSession.user_id == enrollment.student_id
            ).all()
            # Filter: sessions for this course OR practice sessions (no course_id)
            relevant_sessions = [s for s in all_sessions if s.course_id == course.id or s.course_id is None]
            total_sessions += len(relevant_sessions)
            for session in relevant_sessions:
                if session.score:
                    total_score += session.score
                    sessions_count += 1
    
    avg_score = round(total_score / sessions_count, 2) if sessions_count > 0 else 0
    
    return {
        'total_courses': total_courses,
        'total_students': total_students,
        'total_sessions': total_sessions,
        'avg_score': avg_score
    }


def get_course_stats(db: Session, course_id: int, teacher_id: int) -> tuple:
    """Get detailed statistics for a course"""
    course = get_course_by_id(db, course_id)
    if not course:
        return None, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return None, "No tienes permiso para ver las estadísticas de este curso"
    
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.course_id == course_id
    ).all()
    
    students_data = []
    for enrollment in enrollments:
        student = db.query(User).filter(User.id == enrollment.student_id).first()
        if student:
            # Get all sessions for this student (including practice mode without course_id)
            all_sessions = db.query(ExerciseSession).filter(
                ExerciseSession.user_id == student.id
            ).all()
            
            # Filter: count sessions for this course OR sessions without course (practice)
            relevant_sessions = [s for s in all_sessions if s.course_id == course_id or s.course_id is None]
            
            total_sessions = len(relevant_sessions)
            total_score = sum(s.score or 0 for s in relevant_sessions)
            avg_score = round(total_score / total_sessions, 2) if total_sessions > 0 else 0
            
            total_exercises = sum(len(s.exercises) if s.exercises else 0 for s in relevant_sessions)
            
            logger.debug(f"Student {student.id} ({student.name}): {total_sessions} sessions, total_score={total_score}, avg={avg_score}")
            
            last_activity = None
            if relevant_sessions:
                last_activity = max(s.created_at for s in relevant_sessions if s.created_at)
            
            students_data.append({
                'id': student.id,
                'name': student.name,
                'email': student.email,
                'enrolled_at': enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
                'total_sessions': total_sessions,
                'total_exercises': total_exercises,
                'avg_score': avg_score,
                'last_activity': last_activity.isoformat() if last_activity else None
            })
    
    students_data.sort(key=lambda x: x['avg_score'], reverse=True)
    
    course_avg = 0
    if students_data:
        course_avg = round(sum(s['avg_score'] for s in students_data) / len(students_data), 2)
    
    logger.debug(f"Course {course_id} stats: {len(students_data)} students, avg_score={course_avg}")
    
    return {
        'course': course.to_dict(),
        'total_students': len(students_data),
        'avg_score': course_avg,
        'students': students_data
    }, None


def get_student_report(db: Session, student_id: int, teacher_id: int) -> tuple:
    """Get detailed report for a specific student"""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        return None, "Alumno no encontrado"
    
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == student_id
    ).all()
    
    courses_data = []
    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        if course and course.teacher_id == teacher_id:
            # Get all sessions for this student and filter
            all_sessions = db.query(ExerciseSession).filter(
                ExerciseSession.user_id == student_id
            ).all()
            
            relevant_sessions = [s for s in all_sessions if s.course_id == course.id or s.course_id is None]
            
            total_sessions = len(relevant_sessions)
            total_score = sum(s.score or 0 for s in relevant_sessions)
            avg_score = round(total_score / total_sessions, 2) if total_sessions > 0 else 0
            total_exercises = sum(len(s.exercises) if s.exercises else 0 for s in relevant_sessions)
            
            sessions_list = [{
                'id': s.id,
                'topic': s.topic or 'N/A',
                'score': s.score,
                'total_exercises': len(s.exercises) if s.exercises else 0,
                'completed_exercises': sum(1 for e in s.exercises if e.is_correct is not None) if s.exercises else 0,
                'created_at': s.created_at.isoformat() if s.created_at else None
            } for s in relevant_sessions]
            
            courses_data.append({
                'course_id': course.id,
                'course_name': course.name,
                'total_sessions': total_sessions,
                'total_exercises': total_exercises,
                'avg_score': avg_score,
                'sessions': sessions_list
            })
    
    if not courses_data:
        return None, "El alumno no está matriculado en ninguno de tus cursos"
    
    total_sessions = sum(c['total_sessions'] for c in courses_data)
    total_exercises = sum(c['total_exercises'] for c in courses_data)
    if total_sessions == 0:
        overall_avg = 0
    else:
        total_avg = sum(c['avg_score'] * c['total_sessions'] for c in courses_data)
        overall_avg = round(total_avg / total_sessions, 2)
    
    return {
        'student': {
            'id': student.id,
            'name': student.name,
            'email': student.email
        },
        'total_courses': len(courses_data),
        'total_sessions': total_sessions,
        'total_exercises': total_exercises,
        'avg_score': overall_avg,
        'courses': courses_data
    }, None


def get_available_students(db: Session, course_id: int, teacher_id: int) -> tuple:
    """Get students not enrolled in a specific course"""
    course = get_course_by_id(db, course_id)
    if not course:
        return None, "Curso no encontrado"
    
    if course.teacher_id != teacher_id:
        return None, "No tienes permiso para ver este curso"
    
    enrolled_student_ids = db.query(CourseEnrollment.student_id).filter(
        CourseEnrollment.course_id == course_id
    ).all()
    enrolled_ids = [e[0] for e in enrolled_student_ids]
    
    available_students = db.query(User).filter(
        User.role == 'student',
        ~User.id.in_(enrolled_ids) if enrolled_ids else True
    ).all()
    
    return [{
        'id': s.id,
        'name': s.name,
        'email': s.email
    } for s in available_students], None