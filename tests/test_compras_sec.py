import unittest

from herramientas.dossier_auditoria import _compras_inversion, _nota_compras, generar_resumen_xbrl

CORTE = "2026-09-30"
HUT = """Condensed Consolidated Statements of Cash Flows
(Unaudited, in USD thousands)
Nine Months Ended
September 30,
| 2026 | 2025 |
Operating activities
Investing activities
| Purchases of restricted short-term investments | (2,832,591) | — |
| Deposits for future sites | (25,951) | — |
| Purchases of property and equipment | (1,092,208) | (147,898) |
| Net cash used in investing activities | (3,871,260) | (451,840) |
"""
IREN = """Condensed Consolidated Statements of Cash Flows
(Unaudited, in USD millions)
Three Months Ended September 30,
| 2026 | 2025 |
Operating activities
Investing activities
| Payments for property, plant and equipment, net of computer hardware | (2,131) | (180) |
| Payments for computer hardware | (2,693) | (100) |
| Net cash from (used in) investing activities | (5,146) | (280) |
"""


class ComprasTests(unittest.TestCase):
    def test_ppe_excluye_depositos_e_inversiones(self):
        self.assertEqual(_compras_inversion(HUT, CORTE), ("9m", 1092208000, None))
        self.assertIn("1,092.208 M USD", generar_resumen_xbrl({}, HUT, corte=CORTE))

    def test_hardware_separado(self):
        pagos = _compras_inversion(IREN, CORTE)
        self.assertEqual(pagos, ("3m", 2131000000, 2693000000))
        nota = _nota_compras(pagos, CORTE, [dict(end=CORTE, dur="3m", val=2131000000)])
        self.assertIn("4,824.000 M USD", nota)
        self.assertIn("solo recoge la primera", nota)

    def test_no_asumir_exclusion_hardware(self):
        self.assertIsNone(_compras_inversion(IREN.replace(", net of computer hardware", ""), CORTE))

    def test_rechazar_tablas_ambiguas(self):
        for texto in (HUT + HUT, HUT.replace("USD", "CAD"), HUT.replace("2026 | 2025", "2025 | 2026"),
                      HUT.replace("(1,092,208)", "—"), HUT.replace("Investing activities", "Financing activities")):
            self.assertIsNone(_compras_inversion(texto, CORTE))
        self.assertIsNone(_compras_inversion(HUT, "2026-06-30"))

    def test_informe_con_balance_y_capex_de_fechas_distintas(self):
        for fecha in (CORTE, "2026-06-30"):
            gaap = {
                "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [
                    dict(end=fecha, val=10, form="10-Q")]}},
                "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [
                    dict(start="2026-07-01", end=CORTE, val=2131000000, form="10-Q")]}},
            }
            salida = generar_resumen_xbrl({"facts": {"us-gaap": gaap}}, IREN, corte=CORTE)
            self.assertIn("3m al 2026-09-30", salida)
            self.assertIn("solo recoge la primera partida", salida)
            self.assertNotIn("Sin CapEx XBRL comparable", salida)
