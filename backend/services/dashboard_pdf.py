"""
El informe del alumno en PDF: el dashboard y sus redacciones.

Por qué este fichero y no el de antes
-------------------------------------
`progress_report_service` construye el informe viejo, el que gira alrededor de
los errores por 100 palabras. Este monta el nuevo: la misma imagen que ve el
profesor en pantalla —generada una sola vez, en `dashboard_figura`— y detrás las
redacciones del alumno con los errores subrayados.

Las redacciones son la mitad del informe, no un apéndice. Un profesor tiene que
poder contradecir al sistema, y para eso necesita ver el texto con lo que el
sistema marcó encima, no solo el recuento.
"""

from __future__ import annotations

import io
import logging
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

logger = logging.getLogger(__name__)

COLOR_TIPO = {
    "grammatical": "#C41D7F",
    "orthographic": "#096DD9",
    "connectors": "#AD6800",
}
COLOR_POR_DEFECTO = "#A8071A"
ETIQUETA_TIPO = {"grammatical": "Gramática", "orthographic": "Ortografía",
                 "connectors": "Conectores"}
ETIQUETA_CLASE = {
    "equivocada": "palabra equivocada", "flexion": "forma equivocada",
    "falta": "falta una palabra", "ortografia": "ortografía",
    "sobra": "palabra sobrante", "orden": "orden",
}


def _estilos():
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle("t", parent=base["Title"], fontSize=17, spaceAfter=4),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=9,
                              textColor=colors.HexColor("#595959"), spaceAfter=10),
        "h": ParagraphStyle("h", parent=base["Heading2"], fontSize=12.5,
                            spaceBefore=12, spaceAfter=6,
                            textColor=colors.HexColor("#1f1f1f")),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontSize=10.5,
                             spaceBefore=10, spaceAfter=4),
        "p": ParagraphStyle("p", parent=base["Normal"], fontSize=9.5, leading=13,
                            spaceAfter=4),
        # Sin backColor ni borderPadding: el relleno de un ParagraphStyle se
        # extiende hacia arriba y se come la linea anterior. El fondo lo pone
        # una tabla de una celda, que respeta el flujo.
        "redaccion": ParagraphStyle("r", parent=base["Normal"], fontSize=10,
                                    leading=16, spaceAfter=2),
        "pequeno": ParagraphStyle("sm", parent=base["Normal"], fontSize=8, leading=10),
        "celda": ParagraphStyle("c", parent=base["Normal"], fontSize=7.6, leading=9.5),
    }


def texto_marcado(texto: str, errores: list) -> str:
    """
    El texto del alumno con los errores subrayados, en marcado de reportlab.

    Mismo criterio que la pantalla: los errores que no se han podido situar no
    se subrayan —aparecen en la tabla de debajo— porque marcar el trozo
    equivocado le enseña algo falso a quien no puede rebatirlo. Dos errores que
    se solapen: gana el más corto, que es el más preciso.

    Una omisión no tiene texto que subrayar y se marca con una cuña en el hueco.
    """
    if not texto:
        return ""
    situados = []
    for e in errores or []:
        ini, fin = e.get("start"), e.get("end")
        if not isinstance(ini, int) or not isinstance(fin, int):
            continue
        if ini < 0 or fin > len(texto) or fin < ini:
            continue
        situados.append((ini, fin, e))

    elegidos: list = []
    for ini, fin, e in sorted(situados, key=lambda t: t[1] - t[0]):
        if ini == fin or not any(a < fin and ini < b and b > a for a, b, _ in elegidos):
            elegidos.append((ini, fin, e))
    elegidos.sort(key=lambda t: t[0])

    partes, pos = [], 0
    for ini, fin, e in elegidos:
        if ini < pos:
            continue
        partes.append(escape(texto[pos:ini]))
        color = COLOR_TIPO.get(e.get("type"), COLOR_POR_DEFECTO)
        if ini == fin:
            partes.append(f'<font color="{color}"><b> ^ </b></font>')
        else:
            partes.append(f'<font color="{color}"><u>{escape(texto[ini:fin])}</u></font>')
        pos = fin
    partes.append(escape(texto[pos:]))
    return "".join(partes).replace("\n", "<br/>")


def _tabla_errores(errores: list, s, ancho: float):
    filas = [[Paragraph(f"<b>{c}</b>", s["celda"]) for c in
              ("Tipo", "Clase", "Dice", "Debería decir", "Explicación")]]
    for e in errores or []:
        filas.append([
            Paragraph(ETIQUETA_TIPO.get(e.get("type"), e.get("type") or "–"), s["celda"]),
            Paragraph(ETIQUETA_CLASE.get(e.get("error_class"), "–"), s["celda"]),
            Paragraph(escape(e.get("error") or "(falta)"), s["celda"]),
            Paragraph(escape(e.get("correction") or "(sobra)"), s["celda"]),
            Paragraph(escape((e.get("description") or "")[:160]), s["celda"]),
        ])
    t = Table(filas, colWidths=[ancho * x for x in (0.11, 0.15, 0.15, 0.17, 0.42)],
              repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F0F0F0")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D9D9D9")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def informe_alumno_pdf(datos: dict, png: bytes | None,
                       redacciones: list | None = None) -> io.BytesIO:
    """El informe completo. `png` es el dashboard ya dibujado; puede faltar."""
    s = _estilos()
    buf = io.BytesIO()
    ancho = A4[0] - 3.2 * cm
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                            topMargin=1.4 * cm, bottomMargin=1.4 * cm,
                            title=f"Informe de {datos['alumno']['nombre']}")

    alumno, curso = datos["alumno"], datos["curso"]
    story = [
        Paragraph("Informe del alumno", s["titulo"]),
        Paragraph(f"{escape(alumno['nombre'])} · {escape(curso['nombre'])} · "
                  f"código de investigación {alumno['codigo']} · generado el "
                  f"{datetime.now().strftime('%d/%m/%Y %H:%M')}", s["sub"]),
    ]

    if png:
        imagen = Image(io.BytesIO(png))
        escala = ancho / imagen.imageWidth
        imagen.drawWidth = ancho
        imagen.drawHeight = imagen.imageHeight * escala
        # El dashboard es alto: si no cabe en la pagina se reduce, que partirlo
        # en dos dejaria paneles a medias.
        alto_util = A4[1] - 2.8 * cm - 3.2 * cm
        if imagen.drawHeight > alto_util:
            factor = alto_util / imagen.drawHeight
            imagen.drawHeight *= factor
            imagen.drawWidth *= factor
        story += [imagen]
    else:
        story += [Paragraph("No se ha podido generar el gráfico del informe. "
                            "Las cifras están en las tablas.", s["p"])]

    redacciones = redacciones or []
    if redacciones:
        story += [PageBreak(), Paragraph("Sus redacciones", s["h"]),
                  Paragraph("El texto es el que escribió el alumno; lo subrayado es lo "
                            "que marcó la corrección automática. Conviene leerlo: el "
                            "sistema detecta nueve de cada diez faltas de ortografía "
                            "pero menos de la mitad de los errores de gramática, y "
                            "alguna de sus correcciones será discutible.", s["p"])]
    for i, r in enumerate(redacciones, start=1):
        cabecera = f"Redacción {i}"
        if r.get("created_at"):
            cabecera += f" · {r['created_at'][:10]}"
        if r.get("attempt") and r["attempt"] > 1:
            cabecera += f" · versión {r['attempt']}"
        detalle = []
        if r.get("word_count"):
            detalle.append(f"{r['word_count']} palabras")
        # Nulo es «no se guardaron los errores», que no es cero.
        detalle.append("errores no registrados" if r.get("error_count") is None
                       else f"{r['error_count']} errores")
        if r.get("level"):
            detalle.append(f"nivel estimado {r['level']}")

        bloque = [Paragraph(cabecera, s["h3"]),
                  Paragraph(" · ".join(detalle), s["pequeno"]), Spacer(1, 4)]
        if r.get("writing_prompt"):
            bloque.append(Paragraph(f"<i>Consigna: {escape(r['writing_prompt'][:300])}</i>",
                                    s["pequeno"]))
            bloque.append(Spacer(1, 4))
        recuadro = Table(
            [[Paragraph(texto_marcado(r.get("original_text"), r.get("errors")),
                        s["redaccion"])]], colWidths=[ancho])
        recuadro.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F6FFED")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#B7EB8F")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        bloque.append(recuadro)
        story += [KeepTogether(bloque)] if len(bloque) < 5 else bloque
        if r.get("errors"):
            story += [Spacer(1, 4), _tabla_errores(r["errors"], s, ancho)]
        story += [Spacer(1, 10)]

    doc.build(story)
    buf.seek(0)
    return buf
