import unittest
from herramientas import proveedores_energia as m


class ProveedoresEnergia(unittest.TestCase):
    def setUp(self):
        self.datos = m.leer(m.DATOS)
        self.cadenas = m.leer(m.RAIZ/"datos/cadenas_ia.json")
        self.proyectos = m.leer(m.RAIZ/"datos/exposicion_economica.json")

    def test_unidades_y_periodos(self):
        fase, ventas, beneficio, _ = m.escala_azad(self.datos["AZAD"], self.proyectos)
        self.assertEqual(fase, 9600)
        self.assertAlmostEqual(ventas, 6837.92)
        self.assertAlmostEqual(beneficio, 1376.09)

    def test_sin_duplicar_fase(self):
        with self.assertRaises(ValueError):
            m.escala_azad(self.datos["AZAD"], self.proyectos * 2)

    def test_proveedor_ajeno(self):
        self.datos["eeuu"]["VRT"]["proyecto"] = "KILBY"
        with self.assertRaises(ValueError):
            m.informe(self.datos, self.cadenas, self.proyectos)

    def test_sensibilidad_y_cartera(self):
        texto = m.generar()
        self.assertIn("140,39 %", texto)
        self.assertIn("960,00 | 14,04 % | 96,00 | 6,98 %", texto)
        self.assertIn("Sin cifra de cartera comparable", texto)
        self.assertNotIn("AZAD", self.cadenas["KILBY"]["proveedores"])
        for importe in ("102,37", "110,76", "330,84", "586,40"):
            self.assertIn(importe, texto)

    def test_reproducible(self):
        self.assertEqual(m.generar(), m.SALIDA.read_text(encoding="utf-8"))
