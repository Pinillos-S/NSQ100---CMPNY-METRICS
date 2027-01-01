import unittest
from herramientas import auditoria_eose as e


class Eos(unittest.TestCase):
    def setUp(self):
        self.d = e.leer(e.DATOS)

    def test_potencia_sin_precio(self):
        self.assertEqual(e.conciliar(self.d)["horas"], 10)
        self.d["mammoth"]["precio"] = 100
        with self.assertRaises(ValueError):
            e.conciliar(self.d)

    def test_periodos(self):
        r = e.conciliar(self.d)
        self.assertAlmostEqual(r["peso_sem"], 43.77, places=2)
        self.assertAlmostEqual(r["peso_tri"], 82.73, places=2)
        self.assertAlmostEqual(r["margen"], -65.92, places=2)

    def test_pago_fiscal_incluido(self):
        self.assertEqual(e.conciliar(self.d)["pendiente"], [108000, 121500])
        self.d["creditos_45x"]["recibido_aprox"] = 150000
        with self.assertRaises(ValueError):
            e.conciliar(self.d)

    def test_caja_restringida(self):
        self.d["caja"]["libre"] = self.d["caja"]["final_total"]
        with self.assertRaises(ValueError):
            e.conciliar(self.d)

    def test_dilucion_parcial(self):
        self.assertAlmostEqual(e.conciliar(self.d)["adicional"], 9.65, places=2)
        self.d["capital"]["por_emision"]["HBC"] = 0
        with self.assertRaises(ValueError):
            e.conciliar(self.d)

    def test_informe(self):
        self.assertEqual(e.informe(self.d), e.SALIDA.read_text(encoding="utf-8"))
