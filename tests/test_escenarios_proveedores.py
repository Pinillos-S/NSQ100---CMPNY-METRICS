import unittest
from herramientas import escenarios_proveedores as ep


class EscenariosProveedores(unittest.TestCase):
    def setUp(self):
        self.d = ep.leer(ep.DATOS)
        self.m = ep.leer(ep.ocho.DATOS)
        self.r = ep.calcular(self.d, self.m)

    def test_ocho_por_tres(self):
        self.assertEqual(len(self.r), 8)
        for casos in self.r.values():
            self.assertEqual(len(casos), 3)
            self.assertLess(casos[0]["ventas"], casos[1]["ventas"])
            self.assertLess(casos[1]["ventas"], casos[2]["ventas"])

    def test_dos_relojes_y_emision_acumulada(self):
        r = self.r["TSSI"][1]
        self.assertAlmostEqual(r["ventas"], r["inicio"]*1.08**4)
        self.assertAlmostEqual(r["acciones"], 28.22022*1.06)
        self.assertAlmostEqual(r["valor"]*1.1**5, r["futuro"])
        self.assertAlmostEqual(5.24*(1+r["anual"]/100)**5, r["futuro"])

    def test_perdida_sin_per(self):
        r = self.r["EOSE"][0]
        self.assertLess(r["beneficio"], 0)
        self.assertIsNone(r["valor"])
        self.d["empresas"]["EOSE"]["casos"][0][4] = 15
        with self.assertRaises(ValueError):
            ep.calcular(self.d, self.m)

    def test_aaoi_no_duplica_ventas_de_centros(self):
        self.assertAlmostEqual(self.r["AAOI"][1]["inicio"], 1500*.8+4*(269.875-155.609))

    def test_escala_supx_y_tgen(self):
        self.assertEqual(self.r["SUPX"][1]["inicio"], 150)
        self.assertAlmostEqual(self.r["TGEN"][1]["inicio"], 31.48)

    def test_fecha_y_valores(self):
        self.d["empresas"]["NVTS"]["casos"][0][0] = float("nan")
        with self.assertRaises(ValueError):
            ep.calcular(self.d, self.m)
        with self.assertRaises(ValueError):
            ep.calcular(ep.leer(ep.DATOS), dict(self.m, precio_fecha="2027-01-03"))

    def test_informe(self):
        self.assertEqual(ep.informe(self.d, self.m), ep.SALIDA.read_text(encoding="utf-8"))
