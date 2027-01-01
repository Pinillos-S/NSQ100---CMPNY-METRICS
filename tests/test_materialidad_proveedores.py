import unittest
from herramientas import materialidad_proveedores as m


class Materialidad(unittest.TestCase):
    def setUp(self):
        self.datos = m.leer(m.DATOS)

    def test_doce_meses_sin_duplicar(self):
        d = self.datos["DELL"]
        self.assertEqual(m.anual(d["ventas"]), 179129)
        self.assertEqual(m.anual(d["beneficio"]), 15503)

    def test_escalas(self):
        salida = m.informe(self.datos)
        for cifra in ("3,24 %", "4,38 %", "2,60 %", "2,67 %", "95,92", "77,04"):
            self.assertIn(cifra, salida)
        with self.assertRaises(ValueError):
            m.porcentaje(10, 0)

    def test_importe_ausente(self):
        self.assertIsNone(self.datos["J"]["honorarios"])
        self.assertIn("sin cuantificar", m.informe(self.datos))
        self.datos["J"]["honorarios"] = 7000
        with self.assertRaises(ValueError):
            m.informe(self.datos)

    def test_informe_reproducible(self):
        self.assertEqual(m.SALIDA.read_text(encoding="utf-8"), m.informe(self.datos))
