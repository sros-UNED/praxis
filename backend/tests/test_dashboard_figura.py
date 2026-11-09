#!/usr/bin/env python3
"""
Pruebas del dibujo del dashboard.

Un dibujo no se puede comprobar a ciegas: lo que se comprueba aquí es que sale
un PNG y que no revienta en los casos en que faltan datos, que son los que de
verdad rompen un gráfico. Si el resultado se ve bien o no hay que mirarlo, y
para eso están las muestras que se guardan como artefactos.

Se saltan enteras si matplotlib no está instalado, para que la suite siga
pasando en un entorno que no lo tenga.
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

try:
    import matplotlib  # noqa: F401
    HAY_MATPLOTLIB = True
except ImportError:
    HAY_MATPLOTLIB = False

PNG = b"\x89PNG\r\n\x1a\n"

_DATOS = {
    "alumno": {"id": 1, "nombre": "Alumno de prueba", "codigo": "S1",
               "nivel": {"primero": "B1", "ultimo": "B2"}},
    "curso": {"id": 1, "nombre": "2.º B"},
    "actividad": {"n_texts": 6, "n_words_written": 1220, "n_questions": 54,
                  "exercise_accuracy_pct": 72.0, "n_active_days": 9,
                  "span_days": 51, "first_use_at": "2026-01-12T10:00:00",
                  "last_use_at": "2026-03-03T10:00:00"},
    "mejora": {"disponible": True, "motivo": None, "n_primeras": 3, "n_ultimas": 3,
               "palabras_primeras": 535, "palabras_ultimas": 685,
               "clases": [
                   {"clase": "equivocada", "nombre": "palabra equivocada",
                    "primeras_n": 18, "primeras_tasa": 3.36,
                    "ultimas_n": 12, "ultimas_tasa": 1.75},
                   {"clase": "flexion", "nombre": "forma equivocada",
                    "primeras_n": 12, "primeras_tasa": 2.24,
                    "ultimas_n": 6, "ultimas_tasa": 0.88},
                   {"clase": "ortografia", "nombre": "ortografía",
                    "primeras_n": 0, "primeras_tasa": 0.0,
                    "ultimas_n": 2, "ultimas_tasa": 0.29},
               ]},
    "reparto": {"errores_total": 50, "ejercicios_con_clase": 30, "ejercicios_total": 54,
                "clases": [
                    {"clase": "equivocada", "nombre": "palabra equivocada",
                     "errores": 30, "errores_pct": 60.0, "ejercicios": 6,
                     "ejercicios_pct": 20.0},
                    {"clase": "sobra", "nombre": "palabra sobrante",
                     "errores": 20, "errores_pct": 40.0, "ejercicios": 0,
                     "ejercicios_pct": 0.0},
                ]},
    "evolucion": [{"orden": i, "fecha": None, "e100": v, "palabras": p, "errores": 5}
                  for i, (v, p) in enumerate(
                      [(10.9, 165), (8.9, 180), (8.9, 190), (6.2, 210),
                       (4.8, 230), (3.7, 245)], start=1)],
    "grupo": {"disponible": True, "motivo": None, "n_alumnos": 26, "min_alumnos": 10,
              "e100_alumno": 4.38, "e100_grupo": [2.6, 3.1, 4.38, 5.2, 5.7, 6.4, 8.8],
              "mediana": 5.2, "q1": 4.4, "q3": 6.4,
              "por_clase": [
                  {"clase": "sobra", "nombre": "palabra sobrante", "alumno": 0.58,
                   "mediana_grupo": 0.25, "diferencia": 0.33},
                  {"clase": "ortografia", "nombre": "ortografía", "alumno": 0.29,
                   "mediana_grupo": 0.31, "diferencia": -0.02},
              ]},
}


@unittest.skipUnless(HAY_MATPLOTLIB, "matplotlib no está instalado")
class DibujoDelDashboard(unittest.TestCase):

    def _dibujar(self, datos, **kw):
        from services.dashboard_figura import dibujar
        return dibujar(datos, **kw)

    def test_devuelve_un_png(self):
        png = self._dibujar(_DATOS, dpi=80)
        self.assertTrue(png.startswith(PNG))
        self.assertGreater(len(png), 10_000)

    def test_aguanta_un_alumno_sin_comparacion_con_el_grupo(self):
        """Es el caso normal de una clase pequeña, no una excepción rara."""
        datos = dict(_DATOS, grupo={"disponible": False, "n_alumnos": 4,
                                    "min_alumnos": 10, "por_clase": [],
                                    "motivo": "solo 4 alumnos tienen 3 redacciones o más"})
        self.assertTrue(self._dibujar(datos, dpi=80).startswith(PNG))

    def test_aguanta_un_alumno_con_una_sola_redaccion(self):
        datos = dict(_DATOS,
                     mejora={"disponible": False, "clases": [],
                             "motivo": "hacen falta al menos dos redacciones"},
                     evolucion=_DATOS["evolucion"][:1])
        self.assertTrue(self._dibujar(datos, dpi=80).startswith(PNG))

    def test_sin_el_panel_de_mejora_el_de_reparto_lleva_los_nombres(self):
        """
        Los nombres de clase viven en el panel de la izquierda. Si aquel no se
        dibuja, el de la derecha se queda mudo y no hay forma de saber qué fila
        es cuál.
        """
        from services import dashboard_figura as fg
        vistos = {}
        original = fg._panel_reparto

        def espia(ax, reparto, con_etiquetas=False):
            vistos["con_etiquetas"] = con_etiquetas
            return original(ax, reparto, con_etiquetas)

        fg._panel_reparto = espia
        try:
            fg.dibujar(dict(_DATOS, mejora={"disponible": False, "clases": [],
                                            "motivo": "x"}), dpi=70)
            self.assertTrue(vistos["con_etiquetas"])
            fg.dibujar(_DATOS, dpi=70)
            self.assertFalse(vistos["con_etiquetas"])
        finally:
            fg._panel_reparto = original

    def test_no_deja_figuras_abiertas(self):
        """Un servidor que dibuja sin cerrar acaba quedándose sin memoria."""
        import matplotlib.pyplot as plt
        plt.close("all")
        for _ in range(3):
            self._dibujar(_DATOS, dpi=70)
        self.assertEqual(plt.get_fignums(), [])


if __name__ == "__main__":
    unittest.main()
