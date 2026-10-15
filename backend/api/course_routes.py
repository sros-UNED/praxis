import logging

from flask import Blueprint, jsonify, request

from api.common import (
    current_user_id,
    db_session,
    error,
    get_json,
    teacher_required,
    token_required,
)
from models.database import Course, CourseEnrollment
from services.course_service import (
    create_course,
    delete_course,
    enroll_student,
    get_available_students,
    get_course_by_id,
    get_course_stats,
    get_course_students,
    get_courses_by_teacher,
    get_student_courses,
    get_student_report,
    get_teacher_stats,
    unenroll_student,
    update_course,
)

logger = logging.getLogger(__name__)
bp = Blueprint("courses", __name__, url_prefix="/api")


# ---------- Cursos (lectura y matrícula del alumno) ----------

@bp.route("/courses/list", methods=["GET"])
def list_all_courses():
    """Todos los cursos (público, se usa en el registro)."""
    with db_session() as db:
        courses = db.query(Course).all()
        return jsonify({"status": "success", "courses": [c.to_dict() for c in courses]}), 200


@bp.route("/courses/available", methods=["GET"])
@token_required
def available_courses():
    """Cursos en los que el alumno aún no está matriculado."""
    with db_session() as db:
        enrolled_ids = {
            e.course_id
            for e in db.query(CourseEnrollment)
            .filter(CourseEnrollment.student_id == current_user_id())
            .all()
        }
        available = [c for c in db.query(Course).all() if c.id not in enrolled_ids]
        return jsonify({"status": "success", "courses": [c.to_dict() for c in available]}), 200


@bp.route("/courses/enroll", methods=["POST"])
@token_required
def self_enroll():
    """El alumno se matricula él mismo en un curso."""
    course_id = get_json().get("course_id")
    if not course_id:
        return error("Course ID required", 400)

    with db_session() as db:
        if not get_course_by_id(db, course_id):
            return error("Course not found", 404)

        already = (
            db.query(CourseEnrollment)
            .filter(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.student_id == current_user_id(),
            )
            .first()
        )
        if already:
            return error("Already enrolled", 400)

        enrollment = CourseEnrollment(course_id=course_id, student_id=current_user_id())
        db.add(enrollment)
        db.commit()
        db.refresh(enrollment)
        return jsonify({"status": "success", "enrollment": enrollment.to_dict()}), 201


@bp.route("/courses", methods=["GET"])
@token_required
def my_courses():
    """Profesor: sus cursos. Alumno: cursos en los que está matriculado."""
    with db_session() as db:
        if request.current_user["role"] == "teacher":
            courses = get_courses_by_teacher(db, current_user_id())
        else:
            courses = get_student_courses(db, current_user_id())
        return jsonify({"status": "success", "courses": courses}), 200


@bp.route("/courses/<int:course_id>", methods=["GET"])
@token_required
def course_detail(course_id):
    with db_session() as db:
        course = get_course_by_id(db, course_id)
        if not course:
            return error("Course not found", 404)
        return jsonify({"status": "success", "course": course.to_dict()}), 200


# ---------- Gestión de cursos (profesor) ----------

@bp.route("/courses", methods=["POST"])
@teacher_required("Only teachers can create courses")
def create():
    data = get_json()
    name = data.get("name")
    if not name:
        return error("Course name required", 400)

    with db_session() as db:
        course, err = create_course(db, name, data.get("description", ""), current_user_id())
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "course": course}), 201


@bp.route("/courses/<int:course_id>", methods=["PUT"])
@teacher_required("Only teachers can update courses")
def update(course_id):
    data = get_json()
    with db_session() as db:
        course, err = update_course(
            db, course_id, current_user_id(), data.get("name"), data.get("description")
        )
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "course": course}), 200


@bp.route("/courses/<int:course_id>", methods=["DELETE"])
@teacher_required("Only teachers can delete courses")
def delete(course_id):
    with db_session() as db:
        _, err = delete_course(db, course_id, current_user_id())
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "message": "Course deleted"}), 200


@bp.route("/courses/<int:course_id>/enroll", methods=["POST"])
@teacher_required("Only teachers can enroll students")
def enroll(course_id):
    data = get_json()
    student_email = data.get("student_email")
    student_id = data.get("student_id")
    if not student_email and not student_id:
        return error("Student email or ID required", 400)

    with db_session() as db:
        enrollment, err = enroll_student(db, course_id, current_user_id(), student_email, student_id)
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "enrollment": enrollment}), 201


@bp.route("/courses/<int:course_id>/enroll/<int:student_id>", methods=["DELETE"])
@teacher_required("Only teachers can unenroll students")
def unenroll(course_id, student_id):
    with db_session() as db:
        _, err = unenroll_student(db, course_id, student_id, current_user_id())
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "message": "Student unenrolled"}), 200


@bp.route("/courses/<int:course_id>/students", methods=["GET"])
@teacher_required("Only teachers can view students")
def course_students(course_id):
    with db_session() as db:
        students, err = get_course_students(db, course_id, current_user_id())
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "students": students}), 200


@bp.route("/courses/<int:course_id>/available-students", methods=["GET"])
@teacher_required("Only teachers can access this")
def available_students(course_id):
    with db_session() as db:
        students, err = get_available_students(db, course_id, current_user_id())
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "students": students}), 200


# ---------- Estadísticas (profesor) ----------

@bp.route("/teacher/stats", methods=["GET"])
@teacher_required("Only teachers can access stats")
def teacher_stats():
    with db_session() as db:
        return jsonify({"status": "success", "stats": get_teacher_stats(db, current_user_id())}), 200


@bp.route("/courses/<int:course_id>/stats", methods=["GET"])
@teacher_required("Only teachers can access stats")
def course_stats(course_id):
    with db_session() as db:
        try:
            stats, err = get_course_stats(db, course_id, current_user_id())
        except Exception:
            logger.exception("Error in get_course_stats")
            return error("An internal error occurred", 500)
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "stats": stats}), 200


@bp.route("/students/<int:student_id>/report", methods=["GET"])
@teacher_required("Only teachers can access reports")
def student_report(student_id):
    with db_session() as db:
        try:
            report, err = get_student_report(db, student_id, current_user_id())
        except Exception:
            logger.exception("Error in get_student_report")
            return error("An internal error occurred", 500)
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "report": report}), 200
