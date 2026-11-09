#!/usr/bin/env python3
"""
Pruebas del informe en PDF.

La parte delicada no es componer el documento sino marcar los errores sobre el
texto del alumno: hay que decidir qué se subraya y qué no, y hay que escapar lo
que el alumno escribió antes de meterlo en el marcado de reportlab. Un alumno
que escriba «5 < 10 & más» no puede romper el informe de su clase.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters!")

from services.dashboard_pdf import informe_alumno_pdf, texto_marcado  # noqa: E402

_DATOS = {
    "alumno": {"nombre": "Alumno de prueba", "codigo": "S1",
               "nivel": {"primero": "B1", "ultimo": "B2"}},
    "curso": {"nombre": "2.º B"},
    "actividad": {"n_texts": 2, "n_words_written": 120, "n_questions": 6,
                  "exercise_accuracy_pct": 50.0, "n_active_days": 2, "span_days": 7,
                  "first_use_at": "2026-02-10T10:00:00",
                  "last_use_at": "2026-02-17T10:00:00"},
}
_TEXTO = "I have twenty years and I am waiting your answer."


def _err(error, correction, start, end, tipo="grammatical", clase="equivocada"):
    return {"error": error, "correction": correction, "type": tipo,
            "error_class": clase, "description": "x", "start": start, "end": end}


class TextoMarcado(unittest.TestCase):

    def test_subraya_el_fragmento_en_su_sitio(self):
        marcado = texto_marcado(_TEXTO, [_err("have", "am", 2, 6)])
        self.assertIn("<u>have</u>", marcado)
        self.assertTrue(marcado.startswith("I "))

    def test_un_error_sin_posicion_no_se_subraya(self):
        """
        Mismo criterio que la pantalla: marcar el trozo equivocado le enseña
        algo falso a quien no tiene cómo rebatirlo. Sigue en la tabla de abajo.
        """
        marcado = texto_marcado(_TEXTO, [_err("have", "am", None, None)])
        self.assertNotIn("<u>", marcado)

    def test_cuando_dos_errores_se_solapan_gana_el_mas_corto(self):
        marcado = texto_marcado(_TEXTO, [_err("have twenty", "am", 2, 13),
                                         _err("have", "am", 2, 6)])
        self.assertIn("<u>have</u>", marcado)
        self.assertNotIn("<u>have twenty</u>", marcado)

    def test_una_omision_se_marca_en_el_hueco(self):
        marcado = texto_marcado(_TEXTO, [_err("", "for", 28, 28, clase="falta")])
        self.assertIn("^", marcado)
        self.assertNotIn("<u>", marcado)

    def test_el_texto_del_alumno_se_escapa(self):
        """Un alumno que escriba «5 < 10 & más» no puede romper el informe."""
        texto = "I think 5 < 10 & that is <b>obvious</b>"
        marcado = texto_marcado(texto, [])
        self.assertIn("&lt;", marcado)
        self.assertIn("&amp;", marcado)
        self.assertNotIn("<b>obvious</b>", marcado)

    def test_una_posicion_fuera_del_texto_se_descarta(self):
        """Una posición inválida rompería el recorte; se ignora sin más."""
        marcado = texto_marcado(_TEXTO, [_err("x", "y", 900, 950)])
        self.assertNotIn("<u>", marcado)

    def test_los_saltos_de_linea_se_conservan(self):
        self.assertIn("<br/>", texto_marcado("Primera línea\nsegunda línea", []))


class InformeCompleto(unittest.TestCase):

    def _pdf(self, png=None, redacciones=None):
        return informe_alumno_pdf(_DATOS, png, redacciones).read()

    def test_genera_un_pdf(self):
        self.assertTrue(self._pdf().startswith(b"%PDF"))

    def test_sin_grafico_el_informe_sigue_saliendo(self):
        """
        Si matplotlib falla, el profesor se queda sin el dibujo pero no sin el
        informe: las redacciones y las cifras siguen valiendo.
        """
        datos = self._pdf(redacciones=[{
            "id": 1, "attempt": 1, "created_at": "2026-02-10T10:00:00",
            "writing_prompt": "Escribe una carta.", "level": "B1",
            "word_count": 10, "error_count": 1, "original_text": _TEXTO,
            "corrected_text": "", "errors": [_err("have", "am", 2, 6)]}])
        self.assertTrue(datos.startswith(b"%PDF"))
        self.assertGreater(len(datos), 2000)

    def test_las_redacciones_alargan_el_informe(self):
        una = {"id": 1, "attempt": 1, "created_at": None, "writing_prompt": None,
               "level": "B1", "word_count": 10, "error_count": 1,
               "original_text": _TEXTO, "corrected_text": "",
               "errors": [_err("have", "am", 2, 6)]}
        corto = len(self._pdf(redacciones=[una]))
        largo = len(self._pdf(redacciones=[una] * 4))
        self.assertGreater(largo, corto)

    def test_una_redaccion_sin_errores_registrados_no_dice_cero(self):
        """Nulo es «no se guardaron», y el informe tiene que distinguirlo."""
        from services import dashboard_pdf
        vistos = []
        original = dashboard_pdf.Paragraph

        def espia(texto, estilo, *a, **k):
            vistos.append(texto)
            return original(texto, estilo, *a, **k)

        dashboard_pdf.Paragraph = espia
        try:
            self._pdf(redacciones=[{
                "id": 1, "attempt": 1, "created_at": None, "writing_prompt": None,
                "level": None, "word_count": 10, "error_count": None,
                "original_text": _TEXTO, "corrected_text": "", "errors": []}])
        finally:
            dashboard_pdf.Paragraph = original
        self.assertTrue(any("errores no registrados" in t for t in vistos))


if __name__ == "__main__":
    unittest.main()
