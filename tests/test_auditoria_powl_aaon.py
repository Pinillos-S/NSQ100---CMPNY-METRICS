import unittest
from herramientas import auditoria_powl_aaon as audit


class PowellAaon(unittest.TestCase):
    def setUp(self):
        self.d = audit.leer(audit.DATOS)

    def test_periodos(self):
        r = audit.conciliar(self.d)
        self.assertEqual(r["meses"]["ventas"], 1005062)
        self.assertEqual(r["meses"]["contratos"], 264686)
        self.assertEqual(r["sin_contratos"], 125366)

    def test_pedido_sin_atribucion(self):
        self.d["powell"]["pedido_individual"]["anticipo"] = 85000
        with self.assertRaises(ValueError):
            audit.conciliar(self.d)

    def test_no_duplicar_reformulacion(self):
        self.d["aaon"]["semestre_original"] += 10740
        with self.assertRaises(ValueError):
            audit.conciliar(self.d)

    def test_marca_y_segmento(self):
        r = audit.conciliar(self.d)
        self.assertEqual(r["incremento_coil"], 221080)
        self.assertAlmostEqual(r["sensibilidad"], 19.76, places=2)
        self.d["aaon"]["marca_basx"]["coil"] = 446566
        with self.assertRaises(ValueError):
            audit.conciliar(self.d)

    def test_cartas_reducen_credito(self):
        self.d["aaon"]["credito"]["cartas"] = 0
        with self.assertRaises(ValueError):
            audit.conciliar(self.d)

    def test_reproduccion(self):
        self.assertEqual(audit.informe(self.d), audit.SALIDA.read_text(encoding="utf-8"))
