"""
Pruebas de la racha de semanas trabajadas.

Los casos son los de la tabla que se acordó antes de escribirla, uno por fila.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entorno  # noqa: F401,E402  fija la base de pruebas antes que nada

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.racha import racha, HUSO_AULA  # noqa: E402


class _Sesion:
    """Lo único que la racha mira de una sesión: sus dos fechas."""

    def __init__(self, created_at, updated_at=None):
        self.created_at = created_at
        self.updated_at = updated_at


# Lunes 5 de octubre de 2026, para que las cuentas se puedan seguir a mano.
L1 = datetime(2026, 10, 5, 10, 0)
L2 = L1 + timedelta(days=7)
L3 = L1 + timedelta(days=14)
L4 = L1 + timedelta(days=21)
# Jueves de la cuarta semana, como «hoy».
HOY = datetime(2026, 10, 29, 12, 0, tzinfo=HUSO_AULA)


class Racha(unittest.TestCase):

    def test_sin_sesiones_no_hay_racha(self):
        r = racha([], hoy=HOY)
        self.assertEqual((r["actual"], r["mejor"], r["total"]), (0, 0, 0))
        self.assertEqual(r["semanas"], [])

    def test_tres_semanas_seguidas(self):
        r = racha([_Sesion(L1), _Sesion(L2), _Sesion(L3)], hoy=HOY)
        self.assertEqual(r["mejor"], 3)
        self.assertEqual(r["activas"], 3)

    def test_dos_entregas_la_misma_semana_cuentan_una_vez(self):
        r = racha([_Sesion(L1), _Sesion(L1 + timedelta(days=2))], hoy=HOY)
        self.assertEqual(r["activas"], 1)

    def test_una_semana_en_blanco_rompe_la_racha(self):
        # L1, L2, (nada), L4: la mejor es de dos.
        r = racha([_Sesion(L1), _Sesion(L2), _Sesion(L4)], hoy=HOY)
        self.assertEqual(r["mejor"], 2)
        self.assertEqual([s["trabajo"] for s in r["semanas"]], [True, True, False, True])

    def test_la_semana_en_curso_vacia_no_rompe_la_racha(self):
        # Trabajó las tres primeras y esta semana todavía no: sigue viva.
        r = racha([_Sesion(L1), _Sesion(L2), _Sesion(L3)], hoy=HOY)
        self.assertEqual(r["actual"], 3)
        self.assertFalse(r["semanas"][-1]["trabajo"])

    def test_los_ejercicios_de_otra_semana_cuentan_como_semana_trabajada(self):
        # Entregó en la primera y respondió los ejercicios en la segunda.
        r = racha([_Sesion(L1, updated_at=L2)], hoy=HOY)
        self.assertEqual(r["activas"], 2)
        self.assertEqual(r["mejor"], 2)

    def test_una_sesion_antigua_sin_updated_at_usa_la_fecha_de_entrega(self):
        r = racha([_Sesion(L1, updated_at=None)], hoy=HOY)
        self.assertEqual(r["activas"], 1)

    def test_el_domingo_por_la_noche_cuenta_en_su_semana(self):
        # Domingo 23:30 hora del aula: en UTC ya es lunes, y sin convertir
        # caeria en la semana siguiente y partiria la racha en dos.
        domingo = datetime(2026, 10, 11, 22, 30, tzinfo=timezone.utc)  # 23:30 en el aula
        r = racha([_Sesion(L1), _Sesion(domingo)], hoy=HOY)
        self.assertEqual(r["activas"], 1, "la entrega del domingo es de la misma semana")

    def test_el_total_empieza_en_su_primera_semana(self):
        # Se incorpora en la tercera semana: no arrastra las dos anteriores.
        r = racha([_Sesion(L3)], hoy=HOY)
        self.assertEqual(r["total"], 2)       # la suya y la actual
        self.assertEqual(r["semanas"][0]["inicio"], "2026-10-19")

    def test_las_vacaciones_rompen_la_racha_como_cualquier_otra_semana(self):
        # Decision del profesor: no hay semanas exentas, se puede practicar en
        # vacaciones. Dos semanas sin nada y la racha vuelve a empezar.
        tras_navidad = L1 + timedelta(days=21)
        r = racha([_Sesion(L1), _Sesion(tras_navidad)], hoy=HOY)
        self.assertEqual(r["mejor"], 1)
        self.assertEqual(r["actual"], 1)


if __name__ == "__main__":
    unittest.main()
