"""
Informes PDF de progreso para el profesor (alumno y curso).
Incluyen siempre la metodología con la que se calcula el veredicto.
"""
import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from services.analytics_service import (METHODOLOGY, MIN_TEXTS, PERSISTENT_SHARE, SHORT_TEXT_WORDS,
                                        THRESHOLD, VERDICTS, WINDOW)
from teaching.metrics import ERROR_TYPES

TYPE_LABEL = {"grammatical": "Gramática", "orthographic": "Ortografía", "connectors": "Conectores"}
VERDICT_COLOR = {
    "progress": colors.HexColor("#237804"),
    "stable": colors.HexColor("#ad6800"),
    "regress": colors.HexColor("#a8071a"),
    "insufficient": colors.HexColor("#595959"),
}
GRID = colors.HexColor("#d9d9d9")
HEAD = colors.HexColor("#f0f0f0")


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontSize=17, spaceAfter=6),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=9, textColor=colors.HexColor("#595959"), spaceAfter=10),
        "h": ParagraphStyle("h", parent=base["Heading2"], fontSize=12.5, spaceBefore=12, spaceAfter=6,
                            textColor=colors.HexColor("#1f1f1f")),
        "p": ParagraphStyle("p", parent=base["Normal"], fontSize=9.5, leading=13, spaceAfter=4),
        "small": ParagraphStyle("sm", parent=base["Normal"], fontSize=8, leading=10),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontSize=8, leading=10),
        "verdict": ParagraphStyle("v", parent=base["Normal"], fontSize=15, leading=19, textColor=colors.white),
    }


def _pct(v):
    return "–" if v is None else f"{v:+.1f} %"


# De donde sale el recuento de errores de cada texto. Importa que el profesor lo
# vea en la propia fila: un guion en la columna de errores puede significar que
# el alumno no tuvo ninguno o que el dato no se pudo leer, y son cosas muy
# distintas. Antes las dos se pintaban igual, en silencio.
_NOTA_FUENTE = {
    "tables": "",                                  # el caso normal: no se anota
    "errors_list": "",                             # idem, leido del JSON de la sesion
    "errors_count": "sesión antigua",              # solo el resumen por tipo del modelo
    "tables_no_errors": "sin lista de errores",    # hay texto pero no se guardaron
    None: "SIN DATOS de errores",                  # no se pudo leer: el guion no es un cero
}


def _fmt(v, nd=2, suffix=""):
    if v is None or v == "":
        return "–"
    if isinstance(v, float):
        return f"{v:.{nd}f}{suffix}"
    return f"{v}{suffix}"


def _date(iso):
    if not iso:
        return "–"
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).strftime("%d/%m/%Y")
    except ValueError:
        return str(iso)[:10]


def _types(s):
    return ", ".join(TYPE_LABEL.get(t, t) for t in (s or "").split(";") if t) or "–"


def _table(rows, widths, s, header=True, align_right_from=None):
    data = [[Paragraph(escape(str(c)), s["cell"]) if isinstance(c, str) else c for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    t.setStyle(TableStyle(style))
    return t


def _verdict_box(progress, s, width):
    p = Paragraph(f"<b>{escape(progress['verdict_label'])}</b>", s["verdict"])
    expl = Paragraph(escape(progress["verdict_explanation"]), s["p"])
    t = Table([[p], [expl]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), VERDICT_COLOR[progress["verdict"]]),
        ("BOX", (0, 0), (-1, -1), 0.8, VERDICT_COLOR[progress["verdict"]]),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _chart(originals, width):
    pts = [(t["sequence_index"], t["e100"]) for t in originals if t.get("e100") is not None]
    d = Drawing(width, 170)
    if len(pts) < 2:
        d.add(String(10, 80, "Se necesitan al menos 2 textos para dibujar la evolución.", fontSize=9))
        return d
    lp = LinePlot()
    lp.x, lp.y, lp.width, lp.height = 40, 30, width - 60, 120
    lp.data = [pts]
    lp.lines[0].strokeColor = colors.HexColor("#1d39c4")
    lp.lines[0].strokeWidth = 1.6
    lp.lines[0].symbol = makeMarker("FilledCircle", size=4)
    lp.xValueAxis.valueMin, lp.xValueAxis.valueMax = 1, max(p[0] for p in pts)
    lp.xValueAxis.valueStep = 1
    lp.xValueAxis.labels.fontSize = 8
    lp.yValueAxis.valueMin = 0
    lp.yValueAxis.valueMax = max(1.0, max(p[1] for p in pts) * 1.15)
    lp.yValueAxis.labels.fontSize = 8
    lp.yValueAxis.gridStrokeColor = GRID
    lp.yValueAxis.visibleGrid = 1
    d.add(lp)
    d.add(String(40, 158, "Errores por 100 palabras en cada texto original (menos es mejor)", fontSize=8.5))
    d.add(String(width / 2 - 30, 8, "Nº de texto (orden cronológico)", fontSize=8))
    return d


def _methodology(s):
    out = [Paragraph("Cómo se calcula (metodología)", s["h"])]
    for title, body in METHODOLOGY:
        out.append(Paragraph(f"<b>{escape(title)}.</b> {escape(body)}", s["p"]))
    return out


def _build(story, landscape_mode=False):
    buf = io.BytesIO()
    size = landscape(A4) if landscape_mode else A4
    doc = SimpleDocTemplate(buf, pagesize=size, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                            topMargin=1.4 * cm, bottomMargin=1.4 * cm,
                            title="Informe de progreso - teacher.ai")
    doc.build(story)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------

def student_progress_pdf(bundle: dict) -> io.BytesIO:
    s = _styles()
    width = A4[0] - 3.2 * cm
    st, p = bundle["student"], bundle["progress"]
    texts = bundle["texts"]
    originals = sorted([t for t in texts if not t["is_rewrite"] and t.get("sequence_index")],
                       key=lambda t: t["sequence_index"])
    courses = ", ".join(c.name for c in bundle.get("courses") or [] if c)

    story = [
        Paragraph("Informe de progreso del alumno", s["title"]),
        Paragraph(f"{escape(st.name)} · {escape(st.email)} · Código de investigación: {bundle['code']}"
                  f"{' · Curso(s): ' + escape(courses) if courses else ''} · Generado el "
                  f"{datetime.now().strftime('%d/%m/%Y %H:%M')}", s["sub"]),
        _verdict_box(p, s, width),
        Spacer(1, 8),
        Paragraph("Indicadores", s["h"]),
        _table([
            ["Textos originales", _fmt(p["n_texts_original"]), "Reescrituras", _fmt(p["n_rewrites"])],
            [f"e100 base ({WINDOW} primeros)", _fmt(p["baseline_e100"]), f"e100 final ({WINDOW} últimos)", _fmt(p["final_e100"])],
            ["Cambio relativo", _pct(p["rel_change_pct"]), "Pendiente (e100 por texto)", _fmt(p["slope_e100_per_text"], 3)],
            ["Nivel primer texto", _fmt(p["first_level"]), "Nivel último texto", _fmt(p["last_level"])],
            ["Errores persistentes", _types(p["persistent_error_types"]), "Efecto medio de la reescritura (dif. e100)", _fmt(p["mean_rewrite_delta_e100"])],
            ["Aciertos en ejercicios", _fmt(p["exercise_accuracy_pct"], 1, " %"), "Rondas por sesión (media)", _fmt(p["mean_rounds_per_session"])],
            ["Sesiones", _fmt(p["n_sessions"]), "Sesiones completadas", _fmt(p["n_sessions_completed"])],
        ], [width * 0.27, width * 0.18, width * 0.35, width * 0.20], s, header=False),
        Spacer(1, 6),
        Paragraph("Evolución", s["h"]),
        _chart(originals, width),
    ]

    # Tabla de textos
    rows = [["#", "Fecha", "Versión", "Palabras", "Errores", "e100", "Nota", "Nivel", "Gram.", "Ort.", "Con.", "Notas"]]
    for t in sorted(texts, key=lambda t: (t["submitted_at"] or "", t["text_id"])):
        notes = []
        if t["short_text"]:
            notes.append(f"<{SHORT_TEXT_WORDS} palabras")
        notes.append(_NOTA_FUENTE.get(t["metric_source"], ""))
        notes = [n for n in notes if n]
        rows.append([
            _fmt(t.get("sequence_index")) if not t["is_rewrite"] else "–",
            _date(t["submitted_at"]), "reescritura" if t["is_rewrite"] else "original",
            _fmt(t["word_count"]), _fmt(t["error_count"]), _fmt(t["e100"]), _fmt(t["text_score_0_10"], 1),
            _fmt(t["level"]), _fmt(t["n_grammatical"]), _fmt(t["n_orthographic"]), _fmt(t["n_connectors"]),
            "; ".join(notes),
        ])
    w = width
    story += [Paragraph("Textos", s["h"]),
              _table(rows, [w*.05, w*.11, w*.11, w*.08, w*.08, w*.07, w*.07, w*.07, w*.07, w*.06, w*.06, w*.17], s)]

    # Perfil de errores primero vs último
    if len(originals) >= 2:
        first, last = originals[0], originals[-1]
        prof = [["Tipo de error (por 100 palabras)", "Primer texto", "Último texto", "Persistente"]]
        for ty in ERROR_TYPES:
            prof.append([TYPE_LABEL[ty], _fmt(first.get(f"e100_{ty}")), _fmt(last.get(f"e100_{ty}")),
                         "Sí" if ty in (p["persistent_error_types"] or "").split(";") else "No"])
        story += [Paragraph("Perfil de errores: primer texto frente al último", s["h"]),
                  _table(prof, [w*.4, w*.2, w*.2, w*.2], s)]

    if bundle["rewrites"]:
        rw = [["Redacción", "e100 original", "e100 reescritura", "Diferencia e100", "Cambio"]]
        for r in bundle["rewrites"]:
            rw.append([str(r["essay_id"])[:8], _fmt(r["e100_v1"]), _fmt(r["e100_v2"]), _fmt(r["delta_e100"]),
                       _pct(r["rel_change_pct"])])
        story += [Paragraph("Efecto de la reescritura (mejora guiada, no cuenta en el veredicto)", s["h"]),
                  _table(rw, [w*.2, w*.2, w*.2, w*.2, w*.2], s)]

    # Primer y último texto para que el profesor confirme el veredicto
    if originals:
        def excerpt(t):
            txt = (t.get("original_text") or "").strip()
            return escape(txt[:1500] + ("…" if len(txt) > 1500 else ""))
        story.append(Paragraph("Primer y último texto original (para confirmar el veredicto)", s["h"]))
        pair = [[Paragraph(f"<b>Primer texto · {_date(originals[0]['submitted_at'])}</b><br/>{excerpt(originals[0])}", s["small"]),
                 Paragraph(f"<b>Último texto · {_date(originals[-1]['submitted_at'])}</b><br/>{excerpt(originals[-1])}", s["small"])
                 if len(originals) > 1 else Paragraph("–", s["small"])]]
        t = Table(pair, colWidths=[w / 2, w / 2])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(t)

    story += _methodology(s)
    return _build(story)


_ORDER = {"regress": 0, "stable": 1, "insufficient": 2, "progress": 3}


def course_progress_pdf(data: dict) -> io.BytesIO:
    s = _styles()
    width = landscape(A4)[0] - 3.2 * cm
    course = data["course"]
    bundles = sorted(data["students"], key=lambda b: (
        _ORDER[b["progress"]["verdict"]], -(b["progress"]["final_e100"] or 0)))
    counts = {k: sum(1 for b in bundles if b["progress"]["verdict"] == k) for k in VERDICTS}

    story = [
        Paragraph(f"Informe de progreso del curso: {escape(course.name)}", s["title"]),
        Paragraph(f"{len(bundles)} alumnos · Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')} · "
                  "Ordenado por necesidad de atención: primero quienes retroceden y los estables con más errores.",
                  s["sub"]),
        _table([[f"{VERDICTS[k]}: {counts[k]}" for k in ("progress", "stable", "regress", "insufficient")]],
               [width / 4] * 4, s, header=False),
        Spacer(1, 8),
    ]
    rows = [["Alumno", "Código", "Veredicto", "Textos", "e100 base", "e100 final", "Cambio",
             "Pendiente", "Nivel 1.º→últ.", "Errores persistentes", "Aciertos ej.", "Última actividad"]]
    for b in bundles:
        p = b["progress"]
        last_act = max((t["last_activity_at"] or "" for t in b["texts"]), default="")
        verdict = Paragraph(f"<font color='{VERDICT_COLOR[p['verdict']].hexval().replace('0x', '#')}'><b>"
                            f"{escape(p['verdict_label'])}</b></font>", s["cell"])
        rows.append([
            b["student"].name, b["code"], verdict, _fmt(p["n_texts_original"]),
            _fmt(p["baseline_e100"]), _fmt(p["final_e100"]), _pct(p["rel_change_pct"]),
            _fmt(p["slope_e100_per_text"], 3), f"{_fmt(p['first_level'])} → {_fmt(p['last_level'])}",
            _types(p["persistent_error_types"]), _fmt(p["exercise_accuracy_pct"], 1, " %"), _date(last_act),
        ])
    w = width
    story.append(_table(rows, [w*.13, w*.08, w*.10, w*.05, w*.07, w*.07, w*.07, w*.07, w*.09, w*.12, w*.07, w*.08], s))
    story += _methodology(s)
    return _build(story, landscape_mode=True)
