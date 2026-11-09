"""
Análisis de aprendizaje (learning analytics) de teacherai.

Construye, a partir de lo guardado en la BD, una vista por texto, por error, por
respuesta y por alumno, y aplica la regla de progreso. Lo usan los informes PDF
del profesor y la exportación de datos para investigación.

La regla y las definiciones están en METHODOLOGY y se copian tal cual en los
informes y en el libro de códigos, para que lo que se publica coincida con lo
que se calcula.
"""
import hashlib
import json
import os
from statistics import mean

from sqlalchemy.orm import Session

from services.matriculas import matriculas_de_alumnos
from models.database import Course, CourseEnrollment, ExerciseSession, SessionExercise, User
from teaching.metrics import ERROR_TYPES, cefr_to_number, text_metrics

# ---- Parámetros de la regla de progreso (documentados en METHODOLOGY) ----
MIN_TEXTS = 3            # textos originales necesarios para dar un veredicto
WINDOW = 2               # nº de textos que se promedian al principio y al final
THRESHOLD = 0.20         # cambio relativo mínimo (20 %) para hablar de progreso o retroceso
PERSISTENT_SHARE = 0.75  # un tipo de error es persistente si aparece en >= 75 % de los textos
SHORT_TEXT_WORDS = 50    # textos más cortos se marcan: su tasa de error es poco fiable
PASS_THRESHOLD = 75      # % de aciertos de una ronda de ejercicios para darla por superada

VERDICTS = {
    "progress": "Progresa",
    "stable": "Estable",
    "regress": "Retrocede",
    "insufficient": "Datos insuficientes",
}

METHODOLOGY = [
    ("Indicador principal",
     "Errores por cada 100 palabras (e100) en los textos que escribe el alumno: nº de errores "
     "detectados por la corrección automática / nº de palabras del texto × 100. No depende de la "
     "longitud del texto. Menos es mejor. La nota del texto (0-10) es 10 − e100/2, acotada a [0, 10]."),
    ("Qué textos cuentan",
     "Solo los textos originales (versión 1) de cada redacción, ordenados por fecha. Las reescrituras "
     "se excluyen del veredicto porque son una mejora guiada por la corrección; su efecto se informa "
     "aparte. Los ejercicios tampoco cuentan: se generan a partir de los errores de cada texto y su "
     "dificultad varía, así que su % de aciertos no es comparable entre sesiones."),
    ("Regla del veredicto",
     f"Con menos de {MIN_TEXTS} textos originales: «Datos insuficientes». Con {MIN_TEXTS} o más se compara "
     f"la media de e100 de los {WINDOW} primeros textos (línea base) con la de los {WINDOW} últimos (final). "
     f"Cambio relativo = (final − base) / base. Si baja un {int(THRESHOLD*100)} % o más: «Progresa». "
     f"Si sube un {int(THRESHOLD*100)} % o más: «Retrocede». En otro caso: «Estable». "
     "Si la línea base es 0 (sin errores): «Estable» si el final también es 0 y «Retrocede» si no. "
     f"Con {MIN_TEXTS} textos, el texto central forma parte de ambas medias."),
    ("Indicadores complementarios",
     "Pendiente: recta de mínimos cuadrados de e100 frente al nº de orden del texto (negativa = mejora). "
     "Nivel MCER estimado del primer y último texto. "
     f"Errores persistentes: tipos (gramática, ortografía, conectores) presentes en al menos el "
     f"{int(PERSISTENT_SHARE*100)} % de los textos originales (requiere {MIN_TEXTS} textos). "
     "Efecto de la reescritura: cambio de e100 entre la versión 1 de una redacción y su versión 2."),
    ("Limitaciones",
     "Los errores y el nivel los estima un modelo de lenguaje y pueden contener fallos: el veredicto es "
     "una ayuda y conviene confirmarlo leyendo los textos. Textos de distinta consigna no son "
     f"estrictamente comparables. Textos de menos de {SHORT_TEXT_WORDS} palabras dan tasas poco fiables "
     "(se marcan). Las sesiones se guardan al terminar la 1.ª ronda de ejercicios: los textos "
     "abandonados antes no constan. En sesiones anteriores a oct-2026 el recuento de errores procede "
     "del resumen por tipo del modelo (no de la lista de errores) y no se distinguen las reescrituras. "
     "Cuando de un texto no consta el recuento de errores, su fila lo dice: no se cuenta como cero ni "
     "entra en las medias, porque «no se sabe» y «no tuvo errores» son cosas distintas."),
]


# ---------------------------------------------------------------------------
# Utilidades

def pseudonym(student_id: int) -> str:
    """Código estable y no reversible del alumno (mismo en todas las exportaciones)."""
    salt = os.getenv("ANALYTICS_SALT") or os.getenv("JWT_SECRET_KEY") or "teacherai"
    return "S" + hashlib.sha256(f"{salt}:{student_id}".encode()).hexdigest()[:8].upper()


def _responses(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw) if raw else {}
        return data if isinstance(data, dict) else {}
    except (TypeError, ValueError):
        return {}


def _iso(dt):
    return dt.isoformat() if dt else None


def _slope(values):
    n = len(values)
    if n < 2:
        return None
    xs = range(n)
    mx, my = (n - 1) / 2, mean(values)
    den = sum((x - mx) ** 2 for x in xs)
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, values)) / den, 3) if den else None


def _group_index(order_index: int, stride: int) -> int:
    return (order_index or 0) // stride


# ---------------------------------------------------------------------------
# Construcción de filas

def _de_las_tablas(session: ExerciseSession):
    """
    Lee la redacción y sus errores de `essays` / `detected_errors`.

    Devuelve None cuando esa sesión todavía no está normalizada, para que quien
    llama caiga al blob. La lista de errores vuelve en el mismo formato de dict
    que usaba el blob, mas la clase lingüística, que el blob no tenía.

    Nótese la diferencia entre `errores = []` y `errores = None`: la primera dice
    que se leyó la lista y estaba vacía, la segunda que no hay lista que leer.
    Mantener esa distinción es el motivo de todo este paso.
    """
    e = session.essay
    if e is None or not (e.original_text or "").strip():
        return None
    errores = None
    if e.error_count is not None:
        errores = [{
            "type": x.system_type,
            "error": x.fragment,
            "correction": x.correction,
            "description": x.description,
            "error_class": x.error_class,
            "start": x.start,
            "end": x.end,
        } for x in sorted(e.errors, key=lambda x: x.position or 0)]
    return {
        "original": e.original_text,
        "corrected": e.corrected_text,
        "level": e.level,
        "writing_prompt": e.writing_prompt,
        "errors": errores,
    }


def _session_rows(session: ExerciseSession, code: str, course_id_requested):
    """Devuelve (text_row | None, error_rows, answer_rows) de una sesión."""
    r = _responses(session.responses)
    correction = r.get("correction") if isinstance(r.get("correction"), dict) else {}
    practice = r.get("practice") if isinstance(r.get("practice"), dict) else None

    # El estado del bucle (ejercicios, rondas, fase) sigue en el blob: es estado
    # de la sesion, no de la redaccion, y no se ha normalizado. Lo que SI se lee
    # de las tablas cuando estan es el texto y los errores, que es lo que se
    # recalculaba parseando JSON en cada consulta.
    tablas = _de_las_tablas(session)
    if tablas is not None:
        original = tablas["original"]
        errors = tablas["errors"]
        # Si las tablas no traen la lista todavia se intenta el recuento por tipo
        # que dio el modelo, antes de dar el dato por perdido. Tirarlo seria
        # cambiar un dato aproximado por ninguno.
        errors_count = None if errors is not None else (
            r.get("errors_count") or correction.get("errors_count"))
    else:
        original = r.get("original_text") or correction.get("original_text") or ""
        errors = correction.get("errors") if isinstance(correction.get("errors"), list) else None
        errors_count = r.get("errors_count") or correction.get("errors_count")
    data_version = 2 if (practice is not None or r.get("version") == 2 or correction) else 1
    version = session.attempt or r.get("attempt") or 1

    # --- respuestas a ejercicios
    exercises = sorted(session.exercises or [], key=lambda e: e.order_index or 0)
    stride = 100 if any((e.order_index or 0) >= 100 for e in exercises) else 3
    answers = []
    for e in exercises:
        answered = bool((e.student_answer or "").strip()) and e.student_answer != "NO ANSWER"
        answers.append({
            "text_id": session.id,
            "student_code": code,
            "question_order": e.order_index,
            "exercise_group": _group_index(e.order_index, stride),
            "exercise_type": e.exercise_type,
            # Que practica la pregunta: `skill` tal como lo declaro el generador
            # y `target_class` deducida de la forma del ejercicio (nula en los de
            # rellenar huecos, donde no hay dos versiones que comparar).
            "skill": e.skill,
            "target_class": e.target_class,
            "answered": int(answered),
            "is_correct": e.is_correct,
            "question": e.question,
            "student_answer": e.student_answer,
            "correct_answer": e.correct_answer,
            "feedback": e.feedback or e.correction,
        })

    # --- práctica
    corrected = [a for a in answers if a["is_correct"] is not None]
    n_correct = sum(1 for a in corrected if a["is_correct"] == 1)
    if practice:
        phase = practice.get("phase")
        rnd = practice.get("round") or 1
        rounds_done = rnd if phase in ("decision", "rewrite", "finished") else rnd - 1
        last_round = practice.get("roundScore")
    else:
        phase = "no_errors" if r.get("step") == "no_errors" else None
        rounds_done, last_round = None, None
    completed = phase in ("finished", "no_errors") or r.get("step") in ("finished", "no_errors")

    if not original.strip():
        return None, [], answers

    m = text_metrics(original, errors, errors_count)
    by_type = m["errors_by_type"] or {}
    if tablas is not None:
        level = tablas["level"]
        if m["metric_source"] == "errors_count":
            fuente = "errors_count"      # texto de las tablas, recuento del modelo
        elif m["metric_source"]:
            fuente = "tables"
        else:
            fuente = "tables_no_errors"  # ni lista ni recuento: no se sabe
    else:
        level = r.get("level") or correction.get("level")
        fuente = m["metric_source"]
    words = m["word_count"] or 0
    text_row = {
        "text_id": session.id,
        "student_code": code,
        "essay_id": session.essay_id or r.get("essay_id"),
        "version": version,
        "is_rewrite": int(version > 1),
        "course_id": session.course_id if session.course_id is not None else course_id_requested,
        "course_assignment": "explicit" if session.course_id is not None else "inferred",
        "submitted_at": r.get("started_at") or _iso(session.created_at),
        "saved_at": _iso(session.created_at),
        "last_activity_at": _iso(session.updated_at) or _iso(session.created_at),
        "word_count": words,
        "short_text": int(words < SHORT_TEXT_WORDS),
        "error_count": m["error_count"],
        "e100": m["errors_per_100_words"],
        "text_score_0_10": m["score"],
        "level": level,
        "level_num": cefr_to_number(level),
        **{f"n_{t}": by_type.get(t) for t in ERROR_TYPES},
        **{f"e100_{t}": (round(by_type.get(t, 0) / words * 100, 2) if (words and m["errors_by_type"]) else None)
           for t in ERROR_TYPES},
        "metric_source": fuente,
        "n_questions": len(answers),
        "n_answered": sum(a["answered"] for a in answers),
        "n_corrected": len(corrected),
        "n_correct": n_correct,
        "exercise_accuracy_pct": round(n_correct / len(corrected) * 100, 1) if corrected else None,
        "rounds_completed": rounds_done,
        "last_round_score_pct": last_round,
        "reached_pass_threshold": (int(last_round >= PASS_THRESHOLD) if isinstance(last_round, (int, float)) else None),
        "final_phase": phase,
        "completed": int(bool(completed)),
        "data_version": data_version,
        "writing_prompt": (tablas["writing_prompt"] if tablas else None) or r.get("writing_prompt"),
        "original_text": original,
        "corrected_text": (tablas["corrected"] if tablas else None)
                          or r.get("corrected_text") or correction.get("corrected_text"),
    }
    error_rows = []
    for i, e in enumerate(errors or []):
        if isinstance(e, dict):
            error_rows.append({
                "text_id": session.id,
                "student_code": code,
                "error_index": i,
                "type": str(e.get("type") or "").lower(),
                # Clase linguistica: falta, sobra, ortografia, flexion, orden,
                # equivocada. Es la columna con la que se puede mirar si el
                # alumno mejora en una clase concreta y no solo en el total.
                "error_class": e.get("error_class"),
                "error": e.get("error"),
                "correction": e.get("correction"),
                "explanation": e.get("description") or e.get("explanation"),
            })
    return text_row, error_rows, answers


def _progress(code: str, texts: list) -> dict:
    """Aplica la regla de progreso a los textos de un alumno."""
    originals = sorted(
        [t for t in texts if not t["is_rewrite"] and t["e100"] is not None],
        key=lambda t: (t["submitted_at"] or "", t["text_id"]),
    )
    for i, t in enumerate(originals, start=1):
        t["sequence_index"] = i
    values = [t["e100"] for t in originals]
    n = len(values)
    res = {
        "student_code": code,
        "n_texts_original": n,
        "n_rewrites": sum(1 for t in texts if t["is_rewrite"]),
        "baseline_e100": None, "final_e100": None, "rel_change_pct": None,
        "slope_e100_per_text": _slope(values),
        "verdict": "insufficient",
        "first_level": originals[0]["level"] if originals else None,
        "last_level": originals[-1]["level"] if originals else None,
        "level_change": None,
        "persistent_error_types": "",
        "first_text_at": originals[0]["submitted_at"] if originals else None,
        "last_text_at": originals[-1]["submitted_at"] if originals else None,
    }
    fl, ll = (cefr_to_number(res["first_level"]), cefr_to_number(res["last_level"]))
    if fl and ll:
        res["level_change"] = ll - fl

    if n >= MIN_TEXTS:
        base = mean(values[:WINDOW])
        final = mean(values[-WINDOW:])
        res["baseline_e100"], res["final_e100"] = round(base, 2), round(final, 2)
        if base > 0:
            rel = (final - base) / base
            res["rel_change_pct"] = round(rel * 100, 1)
            res["verdict"] = "progress" if rel <= -THRESHOLD else "regress" if rel >= THRESHOLD else "stable"
        else:
            res["verdict"] = "stable" if final == 0 else "regress"
        typed = [t for t in originals if t.get("metric_source")]
        if len(typed) >= MIN_TEXTS:
            res["persistent_error_types"] = ";".join(
                ty for ty in ERROR_TYPES
                if sum(1 for t in typed if (t.get(f"n_{ty}") or 0) > 0) / len(typed) >= PERSISTENT_SHARE
            )

    # Efecto de la reescritura: versión 1 frente a versión 2 de la misma redacción
    by_essay = {}
    for t in texts:
        if t["essay_id"] and t["e100"] is not None:
            by_essay.setdefault(t["essay_id"], {})[t["version"]] = t
    rewrites = []
    for essay_id, versions in by_essay.items():
        if 1 in versions and 2 in versions:
            v1, v2 = versions[1], versions[2]
            rewrites.append({
                "essay_id": essay_id, "student_code": code,
                "v1_text_id": v1["text_id"], "v2_text_id": v2["text_id"],
                "e100_v1": v1["e100"], "e100_v2": v2["e100"],
                "delta_e100": round(v2["e100"] - v1["e100"], 2),
                "rel_change_pct": round((v2["e100"] - v1["e100"]) / v1["e100"] * 100, 1) if v1["e100"] else None,
            })
    res["n_rewrite_pairs"] = len(rewrites)
    res["mean_rewrite_delta_e100"] = round(mean(r["delta_e100"] for r in rewrites), 2) if rewrites else None

    corrected = sum(t["n_corrected"] for t in texts)
    correct = sum(t["n_correct"] for t in texts)
    res["exercise_accuracy_pct"] = round(correct / corrected * 100, 1) if corrected else None
    rounds = [t["rounds_completed"] for t in texts if t["rounds_completed"]]
    res["mean_rounds_per_session"] = round(mean(rounds), 2) if rounds else None
    res["n_sessions"] = len(texts)
    res["n_sessions_completed"] = sum(t["completed"] for t in texts)
    res["verdict_label"] = VERDICTS[res["verdict"]]
    res["verdict_explanation"] = explain_verdict(res)
    return res, rewrites


def explain_verdict(p: dict) -> str:
    n = p["n_texts_original"]
    if p["verdict"] == "insufficient":
        return (f"Solo hay {n} texto(s) original(es); hacen falta al menos {MIN_TEXTS} "
                "para valorar el progreso.")
    base, final = p["baseline_e100"], p["final_e100"]
    if p["rel_change_pct"] is None:
        return (f"Sus {WINDOW} primeros textos no tenían errores; la media de los {WINDOW} últimos es "
                f"{final:.2f} errores/100 palabras.")
    direction = "bajó" if p["rel_change_pct"] < 0 else "subió"
    return (f"En sus {n} textos originales, la media de errores por 100 palabras {direction} de "
            f"{base:.2f} ({WINDOW} primeros) a {final:.2f} ({WINDOW} últimos): "
            f"{p['rel_change_pct']:+.1f} %. Umbral: ±{int(THRESHOLD*100)} %.")


def _dose(code: str, texts: list, answers: list) -> dict:
    """
    Cuánto ha usado el sistema un alumno.

    Es la variable que en el estudio de aula se cruza con la mejora: sin ella
    solo se puede comparar «antes» con «después», que es una comparación entre
    dos momentos y no dice nada de a qué se debe el cambio. Con ella se puede al
    menos mirar si los que más lo usaron mejoraron más, que sigue sin demostrar
    causa pero es mucho más que nada.

    Los días activos se cuentan por fecha y no por sesión: diez redacciones en
    una tarde no son diez días de práctica, y para un efecto de aprendizaje la
    diferencia importa.
    """
    dias = {t["submitted_at"][:10] for t in texts if t.get("submitted_at")}
    fechas = sorted(t["submitted_at"] for t in texts if t.get("submitted_at"))
    corregidas = [a for a in answers if a["is_correct"] is not None]
    return {
        "student_code": code,
        "n_texts": len(texts),
        "n_texts_original": sum(1 for t in texts if not t["is_rewrite"]),
        "n_rewrites": sum(1 for t in texts if t["is_rewrite"]),
        "n_words_written": sum(t["word_count"] or 0 for t in texts),
        "n_questions": len(answers),
        "n_answered": sum(a["answered"] for a in answers),
        "n_corrected": len(corregidas),
        "n_correct": sum(1 for a in corregidas if a["is_correct"] == 1),
        "exercise_accuracy_pct": (round(sum(1 for a in corregidas if a["is_correct"] == 1)
                                        / len(corregidas) * 100, 1) if corregidas else None),
        "n_active_days": len(dias),
        "first_use_at": fechas[0] if fechas else None,
        "last_use_at": fechas[-1] if fechas else None,
        "span_days": (len({fechas[0][:10], fechas[-1][:10]}) and
                      (_dias_entre(fechas[0], fechas[-1]))) if fechas else None,
        # Clases de error practicadas, de las que se deducen de la forma del
        # ejercicio. Es lo que permite ver si se practicó lo que se fallaba.
        "classes_practised": ";".join(sorted(
            {a["target_class"] for a in answers if a.get("target_class")})),
    }


def _dias_entre(iso_a: str, iso_b: str):
    from datetime import date

    try:
        a = date.fromisoformat(iso_a[:10])
        b = date.fromisoformat(iso_b[:10])
    except ValueError:
        return None
    return (b - a).days


def _student_bundle(db: Session, student: User, sessions: list, course_id_requested=None) -> dict:
    code = pseudonym(student.id)
    texts, errors, answers = [], [], []
    for s in sorted(sessions, key=lambda s: (s.created_at or 0, s.id)):
        t, e, a = _session_rows(s, code, course_id_requested)
        if t:
            texts.append(t)
            errors += e
        answers += a
    progress, rewrites = _progress(code, texts)
    return {"student": student, "code": code, "texts": texts, "errors": errors,
            "answers": answers, "rewrites": rewrites, "progress": progress,
            "dose": _dose(code, texts, answers)}


# ---------------------------------------------------------------------------
# API pública

def course_analytics(db: Session, course_id: int, teacher_id: int):
    """Datos de progreso de todos los alumnos de un curso del profesor. -> (dict, error)"""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return None, "Curso no encontrado"
    if course.teacher_id != teacher_id:
        return None, "No tienes permiso para ver este curso"

    students = []
    enrollments = matriculas_de_alumnos(db, course_id)
    for enr in enrollments:
        student = db.query(User).filter(User.id == enr.student_id).first()
        if not student:
            continue
        # Sesiones de este curso; las antiguas sin curso se atribuyen al curso (asignación «inferred»)
        sessions = db.query(ExerciseSession).filter(
            ExerciseSession.user_id == student.id,
            (ExerciseSession.course_id == course_id) | (ExerciseSession.course_id.is_(None)),
        ).all()
        bundle = _student_bundle(db, student, sessions, course_id)
        bundle["enrolled_at"] = _iso(enr.enrolled_at)
        students.append(bundle)
    return {"course": course, "students": students}, None


def student_analytics(db: Session, student_id: int, teacher_id: int):
    """Progreso de un alumno en los cursos del profesor. -> (bundle, error)"""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        return None, "Alumno no encontrado"
    course_ids = [c.id for c in db.query(Course).filter(Course.teacher_id == teacher_id).all()]
    enrolled = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == student_id, CourseEnrollment.course_id.in_(course_ids or [-1])
    ).all()
    if not enrolled:
        return None, "El alumno no está matriculado en ninguno de tus cursos"
    sessions = db.query(ExerciseSession).filter(
        ExerciseSession.user_id == student_id,
        ExerciseSession.course_id.in_(course_ids) | ExerciseSession.course_id.is_(None),
    ).all()
    bundle = _student_bundle(db, student, sessions)
    bundle["courses"] = [db.query(Course).get(e.course_id) for e in enrolled]
    return bundle, None


def progress_summary_for_course(db: Session, course_id: int, teacher_id: int) -> dict:
    """{student_id: progress} para mostrar el veredicto en el panel."""
    data, err = course_analytics(db, course_id, teacher_id)
    if err:
        return {}
    return {b["student"].id: b["progress"] for b in data["students"]}
