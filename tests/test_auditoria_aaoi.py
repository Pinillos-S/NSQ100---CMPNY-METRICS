import unittest
from herramientas import auditoria_aaoi as aa


class AppliedOptoelectronics(unittest.TestCase):
    def setUp(self):
        self.d = aa.leer(aa.DATOS)

    def test_crecimiento_y_peso(self):
        r = aa.conciliar(self.d)
        self.assertAlmostEqual(r["aporte"], 76.81, places=2)
        self.assertAlmostEqual(r["peso"], 56.23, places=2)

    def test_sin_demanda_indicativa_ni_laser_en_2027(self):
        self.d["acuerdo_noviembre"]["demanda_indicativa_superior_a"] *= 2
        r = aa.conciliar(self.d)
        self.assertEqual(r["trimestre"], 375000)
        self.assertAlmostEqual(r["escala"], 2.41, places=2)
        self.d["acuerdo_noviembre"]["minimo_laser_2028_29"] *= 2
        with self.assertRaises(ValueError):
            aa.conciliar(self.d)

    def test_comprador_desconocido(self):
        self.d["acuerdo_noviembre"]["cliente"] = "Amazon"
        with self.assertRaises(ValueError):
            aa.conciliar(self.d)

    def test_caja_sin_doble_emision(self):
        self.assertEqual(aa.conciliar(self.d)["deficit"], -1186186)
        self.d["caja"]["financiacion"] += self.d["caja"]["emisiones_netas"]
        with self.assertRaises(ValueError):
            aa.conciliar(self.d)

    def test_autorizacion_no_es_emision(self):
        self.assertEqual(aa.conciliar(self.d)["usadas"], 111432410)
        self.d["capital"]["autorizadas"] = self.d["capital"]["propuesta"]
        with self.assertRaises(ValueError):
            aa.conciliar(self.d)

    def test_reproduccion(self):
        self.assertEqual(aa.informe(self.d), aa.SALIDA.read_text(encoding="utf-8"))
