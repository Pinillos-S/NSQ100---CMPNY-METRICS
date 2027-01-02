import unittest
from datetime import date, timedelta

from herramientas import cruce_proveedores as c


class Cruce(unittest.TestCase):
    def setUp(self):
        self.cfg = c.leer(c.DATOS)
        self.dias = {}
        for i in range(14):
            d = date(2027, 1, 1) + timedelta(days=i)
            self.dias[d] = dict(fecha=str(d), hora=f"{d}T12:00:00+00:00", version="a", fuentes=["Negocios", "Tecnología"],
                                total=100 if i < 7 else 50, temas={"tema": {"n": 2}},
                                proveedores=dict(corte="a", menciones={"TSSI": {"general": 1}}))
        self.hoy = self.dias[max(self.dias)]

    def test_normaliza_volumen(self):
        self.assertEqual(c.cambio(self.dias, "TSSI", True), 1)
        self.assertEqual(c.cambio(self.dias, "tema"), 2)

    def test_hueco(self):
        self.dias.pop(min(self.dias))
        self.assertIsNone(c.cambio(self.dias, "tema"))

    def test_cambio_catalogo(self):
        self.hoy["proveedores"]["corte"] = "b"
        self.assertIsNone(c.cambio(self.dias, "TSSI", True))
        self.assertEqual(c.cambio(self.dias, "tema"), 2)

    def test_cobertura(self):
        for k, v in [("total", 0), ("version", "b"), ("fuentes", ["Negocios"])]:
            with self.subTest(k=k):
                self.assertIsNone(c.cambio({**self.dias, max(self.dias): {**self.hoy, k: v}}, "tema"))

    def test_cierre_inicial(self):
        self.hoy["cierre"] = "2026-12-31"
        self.assertAlmostEqual(c.relativo(self.hoy, self.cfg, "TSSI", 20), 5.74, places=2)
        self.assertAlmostEqual(c.relativo(self.hoy, self.cfg, "TSSI", 5), -1.64, places=2)
        self.hoy["diferencias_pp"] = {"TSSI": {"5": 0}}
        self.assertEqual(c.relativo(self.hoy, self.cfg, "TSSI", 5), 0)

    def test_sin_arrastre(self):
        for fecha in [None, "2027-01-04", "2026-12-30"]:
            self.hoy["cierre"] = fecha
            self.assertIsNone(c.relativo(self.hoy, self.cfg, "TSSI", 5))

    def test_informe_sin_trends_y_sin_duplicar_fecha(self):
        hist = list(self.dias.values())[1:] + [self.hoy]
        salida = c.informe(hist, self.cfg)
        self.assertIn("s/d consultas", salida)
        self.assertIn("| 1 | s/d | s/d |", salida)
        for t in c.ep.ocho.ORDEN:
            self.assertIn(f"| {t} |", salida)
