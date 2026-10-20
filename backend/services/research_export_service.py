"""
Exportación de datos de un curso para análisis e investigación (ZIP de CSV + libro de códigos).

- Alumnos seudonimizados: código estable S + 8 caracteres (hash con sal), sin nombre ni email.
- Formato: CSV UTF-8, separador coma, primera fila con nombres de variable, vacío = dato ausente.
- Con include_texts=False se omiten todos los campos de texto libre (redacciones, errores,
  preguntas y respuestas), que pueden contener datos personales.
"""
import csv
import io
import zipfile
from datetime import datetime

from services.analytics_service import (METHODOLOGY, MIN_TEXTS, PASS_THRESHOLD, PERSISTENT_SHARE,
                                        SHORT_TEXT_WORDS, THRESHOLD, VERDICTS, WINDOW)

FREE_TEXT = {"original_text", "corrected_text", "writing_prompt", "error", "correction",
             "explanation", "question", "student_answer", "correct_answer", "feedback"}

# Diccionario de variables: (fichero, variable, descripción)
CODEBOOK = {
    "students.csv": [
        ("student_code", "Código seudónimo del alumno (estable entre exportaciones)."),
        ("course_id", "Identificador del curso exportado."),
        ("enrolled_at", "Fecha de matrícula (ISO 8601, UTC)."),
        ("n_texts_original", "Nº de textos originales (versión 1) con métricas."),
        ("n_rewrites", "Nº de reescrituras (versión ≥ 2)."),
        ("baseline_e100", f"Media de e100 de los {WINDOW} primeros textos originales (solo si hay ≥ {MIN_TEXTS})."),
        ("final_e100", f"Media de e100 de los {WINDOW} últimos textos originales (solo si hay ≥ {MIN_TEXTS})."),
        ("rel_change_pct", "(final − base) / base × 100. Negativo = menos errores."),
        ("slope_e100_per_text", "Pendiente MCO de e100 frente al nº de orden del texto original."),
        ("verdict", "progress | stable | regress | insufficient (regla en la sección Metodología)."),
        ("verdict_label", "Veredicto en español."),
        ("verdict_explanation", "Frase que justifica el veredicto con los números."),
        ("first_level / last_level", "Nivel MCER estimado del primer / último texto original."),
        ("level_change", "Diferencia de nivel (A1=1 … C2=6), último − primero."),
        ("persistent_error_types", f"Tipos presentes en ≥ {int(PERSISTENT_SHARE*100)} % de los textos originales, separados por ';'."),
        ("first_text_at / last_text_at", "Fecha del primer / último texto original."),
        ("n_rewrite_pairs", "Nº de redacciones con versión 1 y 2."),
        ("mean_rewrite_delta_e100", "Media de (e100 v2 − e100 v1). Negativo = la reescritura reduce errores."),
        ("exercise_accuracy_pct", "% de respuestas correctas sobre las corregidas, en todas las sesiones."),
        ("mean_rounds_per_session", "Media de rondas de 3 ejercicios completadas por sesión (sesiones nuevas)."),
        ("n_sessions / n_sessions_completed", "Sesiones guardadas / sesiones terminadas por el alumno."),
    ],
    "texts.csv": [
        ("text_id", "Identificador del texto (= id de la sesión)."),
        ("student_code", "Código seudónimo del alumno."),
        ("essay_id", "Identificador de la redacción: comparten valor el original y sus reescrituras (vacío en sesiones antiguas)."),
        ("version / is_rewrite", "1 = texto original; ≥ 2 = reescritura de la misma redacción."),
        ("sequence_index", "Orden cronológico del texto original para el alumno (1, 2, …); vacío en reescrituras."),
        ("course_id / course_assignment", "Curso; 'explicit' si la sesión se guardó con curso, 'inferred' si es antigua y se atribuye al curso exportado."),
        ("submitted_at", "Momento en que el alumno envió el texto (reloj del navegador; en sesiones antiguas, el de guardado)."),
        ("saved_at / last_activity_at", "Primera vez que se guardó la sesión / último guardado (servidor, UTC)."),
        ("word_count", "Nº de palabras del texto original."),
        ("short_text", f"1 si tiene menos de {SHORT_TEXT_WORDS} palabras (tasa de error poco fiable)."),
        ("error_count", "Nº de errores detectados por la corrección automática."),
        ("e100", "Errores por 100 palabras = error_count / word_count × 100."),
        ("text_score_0_10", "Nota del texto = 10 − e100/2, acotada a [0, 10] (la que ve el alumno)."),
        ("level / level_num", "Nivel MCER estimado por el modelo y su codificación numérica (A1=1 … C2=6)."),
        ("n_grammatical / n_orthographic / n_connectors", "Errores por tipo."),
        ("e100_grammatical / e100_orthographic / e100_connectors", "Errores por tipo por 100 palabras."),
        ("metric_source", "De dónde sale el recuento: 'tables' = de las tablas de errores (desde oct-2026); "
                          "'errors_list' = contado sobre la lista guardada en la sesión; 'errors_count' = solo el "
                          "resumen por tipo del modelo (sesiones antiguas); 'tables_no_errors' = hay texto pero no se "
                          "guardó la lista; vacío = no se pudo leer. Los dos últimos NO son cero errores: son ausencia "
                          "de dato, y conviene excluirlos de cualquier media en vez de tratarlos como ceros."),
        ("n_questions / n_answered", "Preguntas de ejercicios generadas / respondidas en la sesión."),
        ("n_corrected / n_correct / exercise_accuracy_pct", "Preguntas corregidas / acertadas / % de aciertos."),
        ("rounds_completed", "Rondas de ejercicios completadas (sesiones nuevas)."),
        ("last_round_score_pct / reached_pass_threshold", f"% de aciertos de la última ronda / 1 si ≥ {PASS_THRESHOLD} %."),
        ("final_phase / completed", "Último estado de la práctica (answering, decision, rewrite, finished, no_errors) / 1 si terminó."),
        ("data_version", "1 = sesión antigua (datos parciales); 2 = sesión con estado completo (desde oct-2026)."),
        ("writing_prompt", "Consigna de la redacción (texto libre)."),
        ("original_text / corrected_text", "Texto del alumno / texto corregido por el modelo (texto libre)."),
    ],
    "errors.csv": [
        ("text_id / student_code", "Texto y alumno."),
        ("error_index", "Posición del error en la lista de la corrección."),
        ("type", "La etiqueta que puso el sistema: grammatical | orthographic | connectors."),
        ("error_class", "Clase lingüística deducida de la forma de la corrección, no declarada por el modelo: "
                        "falta (hay que añadir una palabra), sobra (hay que quitarla), ortografia (cómo se escribe), "
                        "flexion (la misma palabra en otra forma: go/goes), orden (las mismas palabras en otro orden), "
                        "equivocada (otra palabra distinta). Vacío en las sesiones anteriores a oct-2026. Es la columna "
                        "con la que se puede mirar si el alumno mejora en una clase concreta y no solo en el total."),
        ("error / correction / explanation", "Fragmento erróneo, corrección y explicación (texto libre)."),
        ("(nota)", "Solo existe para sesiones nuevas (data_version = 2)."),
    ],
    "answers.csv": [
        ("text_id / student_code", "Sesión y alumno."),
        ("question_order", "Posición interna de la pregunta (grupo × 100 + pregunta; × 3 en sesiones antiguas)."),
        ("exercise_group", "Nº de ejercicio dentro de la sesión (cada ejercicio tiene ≥ 3 preguntas)."),
        ("exercise_type", "multiple | fillBlank | textFree | …"),
        ("skill", "Lo que el generador declara que practica la tarea, en inglés y sin normalizar "
                  "(p. ej. 'Orthographic: Correct spelling'). Útil como dato crudo: la misma cosa "
                  "aparece escrita de muchas formas distintas."),
        ("target_class", "Clase de error que practica la pregunta, con los mismos valores que "
                         "errors.error_class, deducida de la forma del ejercicio: de la frase mala "
                         "frente a la corregida (textFree) o de la solución frente a los distractores "
                         "(multiple). Vacía en los de rellenar huecos, donde no hay dos versiones que "
                         "comparar, y cuando los distractores no coinciden en una sola clase. Vacía "
                         "NO significa que la tarea no practique nada: significa que de su forma no se "
                         "deduce qué practica. Cruzándola con errors.error_class se puede ver si lo que "
                         "se practica se corresponde con lo que el alumno falla."),
        ("answered", "1 si el alumno respondió."),
        ("is_correct", "1 correcta, 0 incorrecta, vacío = no corregida."),
        ("question / student_answer / correct_answer / feedback", "Texto libre de la pregunta, respuesta, solución y retroalimentación."),
    ],
    "rewrites.csv": [
        ("essay_id / student_code", "Redacción y alumno."),
        ("v1_text_id / v2_text_id", "Texto original y su primera reescritura."),
        ("e100_v1 / e100_v2 / delta_e100 / rel_change_pct", "Errores por 100 palabras antes y después, diferencia y cambio relativo."),
    ],
    "dose.csv": [
        ("(para qué)", "Cuánto ha usado el sistema cada alumno. Es la variable que se cruza con la "
                       "mejora medida fuera del sistema: comparar solo «antes» y «después» no dice a qué "
                       "se debe el cambio; mirar si los que más lo usaron mejoraron más tampoco demuestra "
                       "causa, pero es bastante más que nada."),
        ("student_code / course_id", "Alumno (seudónimo) y curso."),
        ("n_texts / n_texts_original / n_rewrites", "Textos trabajados, de ellos originales y reescrituras."),
        ("n_words_written", "Palabras escritas en total (suma de los textos)."),
        ("n_questions / n_answered / n_corrected / n_correct", "Preguntas de ejercicios generadas, "
                                                              "respondidas, corregidas y acertadas."),
        ("exercise_accuracy_pct", "% de aciertos sobre las corregidas."),
        ("n_active_days", "Días DISTINTOS con actividad. Diez redacciones en una tarde no son diez días "
                          "de práctica, y para un efecto de aprendizaje la diferencia importa."),
        ("span_days", "Días entre el primer y el último uso."),
        ("first_use_at / last_use_at", "Primera y última redacción."),
        ("classes_practised", "Clases de error practicadas, separadas por ';'. Solo las que se deducen "
                              "de la forma del ejercicio (ver answers.target_class)."),
    ],
}


def _csv(rows, columns):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in columns})
    return buf.getvalue()


def _columns(rows, preferred, include_texts):
    cols = list(preferred)
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    return [c for c in cols if include_texts or c not in FREE_TEXT]


def _codebook(course, include_texts, counts) -> str:
    lines = [
        f"# Libro de códigos · teacher.ai · curso «{course.name}» (id {course.id})",
        "",
        f"Exportado el {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC. "
        f"Textos libres incluidos: {'sí' if include_texts else 'no'}.",
        "",
        "Contenido: " + ", ".join(f"{k} ({v} filas)" for k, v in counts.items()) + ".",
        "",
        "## Formato",
        "CSV UTF-8, separador coma, cabecera en la primera fila; celda vacía = dato ausente. "
        "Fechas en ISO 8601. Claves: `student_code` enlaza todos los ficheros; `text_id` enlaza "
        "texts, errors y answers; `essay_id` enlaza original y reescrituras.",
        "",
        "## Privacidad",
        "No se exportan nombres ni emails. `student_code` es un hash con sal del identificador interno: "
        "es estable entre exportaciones del mismo servidor, pero no permite recuperar la identidad. "
        "Los textos libres pueden contener datos personales escritos por el alumno; revísalos o "
        "exporta sin textos antes de compartir los datos. Compruebe el consentimiento informado y la "
        "aprobación ética antes de publicar.",
        "",
        "## Metodología",
    ]
    for title, body in METHODOLOGY:
        lines += [f"**{title}.** {body}", ""]
    lines += ["Etiquetas del veredicto: " + ", ".join(f"`{k}` = {v}" for k, v in VERDICTS.items()) + ".",
              "", f"Parámetros: MIN_TEXTS={MIN_TEXTS}, WINDOW={WINDOW}, THRESHOLD={THRESHOLD}, "
              f"PERSISTENT_SHARE={PERSISTENT_SHARE}, SHORT_TEXT_WORDS={SHORT_TEXT_WORDS}, PASS_THRESHOLD={PASS_THRESHOLD}.",
              "", "## Variables", ""]
    for fname, variables in CODEBOOK.items():
        lines += [f"### {fname}", "", "| Variable | Descripción |", "|---|---|"]
        lines += [f"| `{v}` | {d} |" for v, d in variables]
        lines.append("")
    lines += ["## Cómo citar los datos",
              "Indique la versión de teacher.ai, la fecha de exportación y los parámetros anteriores. "
              "El veredicto depende de la corrección automática con un modelo de lenguaje; para resultados "
              "publicables se recomienda validar una muestra de correcciones con evaluación humana.", ""]
    return "\n".join(lines)


def course_dataset_zip(data: dict, include_texts: bool = True) -> io.BytesIO:
    course = data["course"]
    texts, errors, answers, students, rewrites, dose = [], [], [], [], [], []
    for b in data["students"]:
        texts += b["texts"]
        errors += b["errors"]
        answers += b["answers"]
        rewrites += b["rewrites"]
        students.append({"student_code": b["code"], "course_id": course.id,
                         "enrolled_at": b.get("enrolled_at"), **b["progress"]})
        if b.get("dose"):
            dose.append({"course_id": course.id, **b["dose"]})

    files = {
        "students.csv": (students, ["student_code", "course_id", "enrolled_at", "n_texts_original", "n_rewrites",
                                    "baseline_e100", "final_e100", "rel_change_pct", "slope_e100_per_text",
                                    "verdict", "verdict_label"]),
        "texts.csv": (texts, ["text_id", "student_code", "essay_id", "version", "is_rewrite", "sequence_index",
                              "course_id", "course_assignment", "submitted_at", "saved_at", "last_activity_at",
                              "word_count", "short_text", "error_count", "e100", "text_score_0_10"]),
        "errors.csv": (errors, ["text_id", "student_code", "error_index", "type", "error_class"]),
        "answers.csv": (answers, ["text_id", "student_code", "question_order", "exercise_group",
                                  "exercise_type", "target_class", "answered", "is_correct"]),
        "rewrites.csv": (rewrites, ["essay_id", "student_code", "v1_text_id", "v2_text_id"]),
        "dose.csv": (dose, ["student_code", "course_id", "n_texts", "n_texts_original",
                            "n_rewrites", "n_words_written", "n_questions", "n_answered",
                            "n_corrected", "n_correct", "exercise_accuracy_pct",
                            "n_active_days", "span_days", "first_use_at", "last_use_at",
                            "classes_practised"]),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, (rows, preferred) in files.items():
            z.writestr(name, _csv(rows, _columns(rows, preferred, include_texts)))
        z.writestr("codebook.md", _codebook(course, include_texts, {k: len(v[0]) for k, v in files.items()}))
    buf.seek(0)
    return buf
