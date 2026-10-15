"""
Generación de informes PDF (alumno y curso) con ReportLab.
"""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("CustomTitle", parent=base["Title"], fontSize=18, spaceAfter=20),
        "heading": ParagraphStyle(
            "CustomHeading",
            parent=base["Heading2"],
            fontSize=14,
            spaceAfter=10,
            textColor=colors.HexColor("#2c3e50"),
        ),
        "normal": ParagraphStyle("CustomNormal", parent=base["Normal"], fontSize=11, spaceAfter=6),
    }


def _build(story) -> io.BytesIO:
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=letter).build(story)
    buffer.seek(0)
    return buffer


def student_report_pdf(report: dict) -> io.BytesIO:
    s = _styles()
    story = [
        Paragraph("Student Report", s["title"]),
        Spacer(1, 20),
        Paragraph(f"<b>Student:</b> {report['student']['name']}", s["normal"]),
        Paragraph(f"<b>Email:</b> {report['student']['email']}", s["normal"]),
        Spacer(1, 10),
        Paragraph("<b>Overall Statistics</b>", s["heading"]),
        Paragraph(f"<b>Total Sessions:</b> {report['total_sessions']}", s["normal"]),
        Paragraph(f"<b>Total Exercises:</b> {report['total_exercises']}", s["normal"]),
        Paragraph(f"<b>Average Score:</b> {report['avg_score']:.2f}%", s["normal"]),
    ]
    for course in report["courses"]:
        story += [
            Spacer(1, 15),
            Paragraph(f"<font color='#3498db'>Course: {course['course_name']}</font>", s["heading"]),
            Paragraph(
                f"Sessions: {course['total_sessions']} | Exercises: {course['total_exercises']}"
                f" | Avg: {course['avg_score']:.2f}%",
                s["normal"],
            ),
        ]
        for session in course.get("sessions") or []:
            story.append(
                Paragraph(
                    f"  • {session.get('topic', 'N/A')}: {session.get('total_exercises', 0)} exercises"
                    f" | Score: {session.get('score', '-')}%",
                    s["normal"],
                )
            )
    return _build(story)


def course_report_pdf(stats: dict) -> io.BytesIO:
    s = _styles()
    story = [
        Paragraph("Course Report", s["title"]),
        Spacer(1, 20),
        Paragraph(f"<b>Course:</b> {stats['course']['name']}", s["normal"]),
        Paragraph(f"<b>Description:</b> {stats['course'].get('description', 'N/A')}", s["normal"]),
        Spacer(1, 10),
        Paragraph("<b>Course Statistics</b>", s["heading"]),
        Paragraph(f"<b>Total Students:</b> {stats['total_students']}", s["normal"]),
        Paragraph(f"<b>Course Average Score:</b> {stats['avg_score']:.2f}%", s["normal"]),
        Spacer(1, 15),
        Paragraph("<font color='#3498db'>Student Rankings</font>", s["heading"]),
    ]
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    for idx, student in enumerate(stats["students"], 1):
        story.append(
            Paragraph(
                f"{medals.get(idx, f'{idx}.')} <b>{student['name']}</b>"
                f" | Sessions: {student['total_sessions']}"
                f" | Exercises: {student.get('total_exercises', 0)}"
                f" | Avg: {student['avg_score']:.2f}%",
                s["normal"],
            )
        )
    return _build(story)
