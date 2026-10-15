import logging

from flask import Blueprint, send_file

from api.common import current_user_id, db_session, error, teacher_required
from services.course_service import get_course_stats, get_student_report
from services.report_service import course_report_pdf, student_report_pdf

logger = logging.getLogger(__name__)
bp = Blueprint("reports", __name__, url_prefix="/api")


@bp.route("/students/<int:student_id>/report/export", methods=["GET"])
@teacher_required("Only teachers can access reports")
def export_student_report(student_id):
    with db_session() as db:
        try:
            report, err = get_student_report(db, student_id, current_user_id())
            if err:
                return error(err, 400)
            pdf = student_report_pdf(report)
        except Exception:
            logger.exception("PDF error in export_student_report")
            return error("An internal error occurred", 500)
    return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                     download_name="student_report.pdf")


@bp.route("/courses/<int:course_id>/report/export", methods=["GET"])
@teacher_required("Only teachers can access reports")
def export_course_report(course_id):
    with db_session() as db:
        try:
            stats, err = get_course_stats(db, course_id, current_user_id())
            if err:
                return error(err, 400)
            pdf = course_report_pdf(stats)
        except Exception:
            logger.exception("PDF error in export_course_report")
            return error("An internal error occurred", 500)
    return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                     download_name="course_report.pdf")


# ---------- Progreso y datos para investigación (learning analytics) ----------

from datetime import datetime  # noqa: E402

from flask import jsonify, request  # noqa: E402

from services.analytics_service import course_analytics, student_analytics  # noqa: E402
from services.progress_report_service import course_progress_pdf, student_progress_pdf  # noqa: E402
from services.research_export_service import course_dataset_zip  # noqa: E402

_PUBLIC_TEXT_FIELDS = ("original_text", "corrected_text", "writing_prompt")


@bp.route("/courses/<int:course_id>/progress", methods=["GET"])
@teacher_required("Only teachers can access progress")
def course_progress(course_id):
    """Veredicto de progreso de cada alumno del curso (para el panel)."""
    with db_session() as db:
        data, err = course_analytics(db, course_id, current_user_id())
        if err:
            return error(err, 400)
        return jsonify({"status": "success", "progress": {
            str(b["student"].id): b["progress"] for b in data["students"]
        }}), 200


@bp.route("/students/<int:student_id>/progress", methods=["GET"])
@teacher_required("Only teachers can access progress")
def student_progress(student_id):
    with db_session() as db:
        bundle, err = student_analytics(db, student_id, current_user_id())
        if err:
            return error(err, 400)
        texts = [{k: v for k, v in t.items() if k not in _PUBLIC_TEXT_FIELDS} for t in bundle["texts"]]
        return jsonify({"status": "success", "progress": bundle["progress"], "texts": texts,
                        "rewrites": bundle["rewrites"]}), 200


@bp.route("/students/<int:student_id>/progress/export", methods=["GET"])
@teacher_required("Only teachers can access reports")
def export_student_progress(student_id):
    with db_session() as db:
        try:
            bundle, err = student_analytics(db, student_id, current_user_id())
            if err:
                return error(err, 400)
            pdf = student_progress_pdf(bundle)
        except Exception:
            logger.exception("PDF error in export_student_progress")
            return error("An internal error occurred", 500)
    return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                     download_name=f"progreso_alumno_{student_id}.pdf")


@bp.route("/courses/<int:course_id>/progress/export", methods=["GET"])
@teacher_required("Only teachers can access reports")
def export_course_progress(course_id):
    with db_session() as db:
        try:
            data, err = course_analytics(db, course_id, current_user_id())
            if err:
                return error(err, 400)
            pdf = course_progress_pdf(data)
        except Exception:
            logger.exception("PDF error in export_course_progress")
            return error("An internal error occurred", 500)
    return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                     download_name=f"progreso_curso_{course_id}.pdf")


@bp.route("/courses/<int:course_id>/dataset/export", methods=["GET"])
@teacher_required("Only teachers can export data")
def export_course_dataset(course_id):
    """ZIP con CSV seudonimizados + libro de códigos. ?texts=0 omite los textos libres."""
    include_texts = request.args.get("texts", "1") not in ("0", "false", "no")
    with db_session() as db:
        try:
            data, err = course_analytics(db, course_id, current_user_id())
            if err:
                return error(err, 400)
            zipped = course_dataset_zip(data, include_texts=include_texts)
        except Exception:
            logger.exception("Error in export_course_dataset")
            return error("An internal error occurred", 500)
    stamp = datetime.utcnow().strftime("%Y%m%d")
    return send_file(zipped, mimetype="application/zip", as_attachment=True,
                     download_name=f"teacherai_curso{course_id}_{stamp}{'' if include_texts else '_sin_textos'}.zip")
