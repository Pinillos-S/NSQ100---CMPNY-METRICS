import unittest

from herramientas import comparar_emergentes as ce


class Comparativa(unittest.TestCase):
    def setUp(self):
        self.d = ce.leer(ce.DATOS)
        self.e = self.d["empresas"]

    def test_operativo_y_caja_tss(self):
        bruto, operativo, caja = ce.margenes(self.e["TSSI"])
        self.assertAlmostEqual(bruto, 18.11, places=2)
        self.assertAlmostEqual(operativo, 3.58, places=2)
        self.assertAlmostEqual(caja, -7.32, places=2)

    def test_perdida_supera_ventas(self):
        self.assertAlmostEqual(ce.margenes(self.e["SUPX"])[1], -500.18, places=2)

    def test_periodo_distinto(self):
        self.e["SUPX"]["inicio"] = self.e["TSSI"]["inicio"]
        with self.assertRaises(ValueError):
            ce.informe(self.d)

    def test_caja_auditada(self):
        self.e["TGEN"]["flujo"] += 150000000
        with self.assertRaises(ValueError):
            ce.informe(self.d)

    def test_cuenta_resultados(self):
        for campo in ("ventas", "coste", "bruto", "gastos", "operativo"):
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                ce.margenes(dict(self.e["TGEN"], **{campo: 0}))

    def test_informe_reproducible(self):
        self.assertEqual(ce.informe(self.d), ce.SALIDA.read_text(encoding="utf-8"))
