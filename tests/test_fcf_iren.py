import unittest
from unittest.mock import patch
from monitores import monitor_crypto_sec as m


class FlujoTests(unittest.TestCase):
    def setUp(self):
        self.cfo = dict(val=529000000, dias=92, accn="a")
        self.capex = dict(val=2131000000, end="2026-09-30", moneda="USD", accn="a")

    def calcular(self, tabla=("3m", 2131000000, 2693000000)):
        indice = {"filings": {"recent": {"accessionNumber": ["a"], "primaryDocument": ["doc.htm"]}}}
        with patch.object(m, "sec", return_value=indice), patch.object(m, "sec_bytes", return_value=b""), \
                patch.object(m, "_compras_inversion", return_value=tabla):
            return m._fcf_conciliado(1878848, self.cfo, self.capex, [])

    def test_compras_separadas(self):
        self.assertEqual(self.calcular(), -4295000000)

    def test_sin_duplicar_hardware(self):
        self.capex["val"] = 4824000000
        self.assertEqual(self.calcular(), -4295000000)

    def test_incompleto_o_distinto_periodo(self):
        self.assertIsNone(self.calcular(None))
        self.assertIsNone(self.calcular(("6m", 2131000000, 2693000000)))
        self.cfo["accn"] = "b"
        self.assertIsNone(self.calcular())

    def test_otro_emisor(self):
        self.assertEqual(m._fcf_conciliado(123, self.cfo, self.capex, []), -1602000000)
