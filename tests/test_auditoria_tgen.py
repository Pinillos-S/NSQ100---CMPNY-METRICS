import unittest

from herramientas.auditoria_tgen import DATOS, SALIDA, conciliar, informe, leer


class AuditoriaTecogen(unittest.TestCase):
    def setUp(self):
        self.d = leer(DATOS)

    def test_consumo_trimestral_y_sentido_interanual(self):
        r = conciliar(self.d)
        self.assertEqual((r["trimestre"], r["mejora"]), (1384977, 762036))
        self.assertAlmostEqual(r["meses_9m"], 7.01, places=2)
        self.assertAlmostEqual(r["meses_3m"], 11.55, places=2)

    def test_limite_del_vehiculo_no_financia_caja(self):
        r = conciliar(self.d)
        self.assertEqual(r["revision"], "2027-09-15")
        self.d["programa"]["limite"] *= 2
        self.assertEqual(r, conciliar(self.d))

    def test_caja_incoherente(self):
        self.d["caja"]["final"] += 1
        with self.assertRaises(ValueError):
            conciliar(self.d)

    def test_evidencia_nueva_requiere_revision(self):
        self.d["centros_datos"]["pedido_comercial"] = 1
        with self.assertRaises(ValueError):
            conciliar(self.d)

    def test_reproduccion(self):
        self.assertEqual(informe(self.d), SALIDA.read_text(encoding="utf-8"))
