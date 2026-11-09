import io
import logging

from flask import Blueprint, jsonify, request, send_file

from api.common import (current_user_id, db_session, error, teacher_required,
                        token_required)
from models.database import Essay
from services import dashboard_service
from services.alumno_service import mi_progreso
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


# ---------------------------------------------------------------------------
# Dashboard del alumno
#
# Tres rutas que sirven lo mismo de tres formas: los numeros en JSON, el dibujo
# en PNG y las redacciones con sus errores. El dibujo se hace en el servidor
# para que la pantalla y el PDF no puedan divergir (ver dashboard_figura).

def _min_alumnos():
    """El minimo para comparar con el grupo lo elige el profesor."""
    try:
        valor = int(request.args.get("min_alumnos", dashboard_service.MIN_ALUMNOS_GRUPO))
    except (TypeError, ValueError):
        return dashboard_service.MIN_ALUMNOS_GRUPO
    return max(2, min(valor, 200))


@bp.route("/students/<int:student_id>/dashboard", methods=["GET"])
@teacher_required("Only teachers can access reports")
def student_dashboard(student_id):
    """Los cinco paneles en JSON, para pintar las cifras al lado del dibujo."""
    with db_session() as db:
        datos, err = dashboard_service.dashboard_alumno(
            db, student_id, current_user_id(), min_alumnos=_min_alumnos())
        if err:
            return error(err, 403 if "permiso" in err else 404)
        return jsonify({"status": "success", "dashboard": datos}), 200


@bp.route("/students/<int:student_id>/dashboard.png", methods=["GET"])
@teacher_required("Only teachers can access reports")
def student_dashboard_png(student_id):
    with db_session() as db:
        datos, err = dashboard_service.dashboard_alumno(
            db, student_id, current_user_id(), min_alumnos=_min_alumnos())
        if err:
            return error(err, 403 if "permiso" in err else 404)
    try:
        from services.dashboard_figura import dibujar
        png = dibujar(datos)
    except ImportError:
        logger.error("matplotlib no esta instalado: no se puede dibujar el dashboard")
        return error("Chart rendering is not available on this server", 503)
    except Exception:
        logger.exception("Error dibujando el dashboard de %s", student_id)
        return error("An internal error occurred", 500)
    return send_file(io.BytesIO(png), mimetype="image/png",
                     download_name=f"dashboard_{student_id}.png")


@bp.route("/students/<int:student_id>/report.pdf", methods=["GET"])
@teacher_required("Only teachers can access reports")
def student_dashboard_pdf(student_id):
    """El informe imprimible: el dashboard y detras las redacciones."""
    with db_session() as db:
        datos, err = dashboard_service.dashboard_alumno(
            db, student_id, current_user_id(), min_alumnos=_min_alumnos())
        if err:
            return error(err, 403 if "permiso" in err else 404)
        redacciones = _redacciones(db, student_id)
    png = None
    try:
        from services.dashboard_figura import dibujar
        png = dibujar(datos)
    except ImportError:
        # Sin matplotlib el informe sale sin grafico, pero sale: las redacciones
        # y las cifras siguen siendo utiles.
        logger.error("matplotlib no esta instalado: el informe ira sin grafico")
    except Exception:
        logger.exception("Error dibujando el dashboard de %s", student_id)
    try:
        from services.dashboard_pdf import informe_alumno_pdf
        pdf = informe_alumno_pdf(datos, png, redacciones)
    except Exception:
        logger.exception("Error componiendo el informe de %s", student_id)
        return error("An internal error occurred", 500)
    return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                     download_name=f"informe_alumno_{student_id}.pdf")


@bp.route("/students/<int:student_id>/essays", methods=["GET"])
@teacher_required("Only teachers can access reports")
def student_essays(student_id):
    """
    Las redacciones del alumno con sus errores situados.

    Van con `start` y `end` para que el profesor las vea subrayadas con el mismo
    componente que usa el alumno. El texto corregido se incluye aparte: el
    profesor necesita poder contradecir al sistema, y para eso tiene que ver las
    dos versiones.
    """
    with db_session() as db:
        datos, err = dashboard_service.dashboard_alumno(
            db, student_id, current_user_id())
        if err:
            return error(err, 403 if "permiso" in err else 404)
        return jsonify({"status": "success",
                        "essays": _redacciones(db, student_id)}), 200


def _redacciones(db, student_id: int) -> list:
    """Las redacciones del alumno con sus errores situados, en orden."""
    salida = []
    for e in (db.query(Essay).filter(Essay.user_id == student_id)
              .order_by(Essay.created_at, Essay.id).all()):
        salida.append({
            "id": e.id, "essay_id": e.essay_id, "attempt": e.attempt,
            "created_at": e.created_at.isoformat() if e.created_at else None,
            "writing_prompt": e.writing_prompt, "level": e.level,
            "word_count": e.word_count,
            # Nulo significa «no se guardaron los errores», que no es cero.
            "error_count": e.error_count,
            "original_text": e.original_text,
            "corrected_text": e.corrected_text,
            "errors": [{
                "error": x.fragment, "correction": x.correction,
                "type": x.system_type, "error_class": x.error_class,
                "description": x.description,
                "start": x.start, "end": x.end,
            } for x in sorted(e.errors, key=lambda x: x.position or 0)],
        })
    return salida


@bp.route("/me/progress", methods=["GET"])
@token_required
def mi_propio_progreso():
    """
    Lo que el alumno ve de si mismo.

    No lleva id en la ruta a proposito: cada uno ve el suyo y nada mas. Una
    ruta /students/<id>/... habria que proteger contra que un alumno pusiera
    el numero de otro, y la forma de no equivocarse en esa comprobacion es no
    tener que hacerla.
    """
    with db_session() as db:
        datos, err = mi_progreso(db, current_user_id())
        if err:
            return error(err, 404)
        return jsonify({"status": "success", "progress": datos})
