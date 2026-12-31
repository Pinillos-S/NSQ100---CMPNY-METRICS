import unittest
from datetime import date
from unittest.mock import patch

from herramientas import dossier_auditoria as da


class EVTests(unittest.TestCase):
    hoy = date(2026, 12, 31)
    cierre = "2026-09-30"
    informe = dict(form="10-Q", acc="actual", reportDate=cierre)
    acciones = dict(cantidad=100, fecha="2026-11-02")
    mercado = dict(precio=10, moneda="USD", mcap=1000, ev=1200, multiples_ev_validos=True)

    def balance(self, **datos):
        valores = dict(Assets=2000, CashAndCashEquivalentsAtCarryingValue=100,
                       DebtCurrent=50, LongTermDebtNoncurrent=250)
        valores.update(datos)
        facts = {"facts": {"us-gaap": {
            k: {"units": {"USD": [{"end": self.cierre, "accn": "actual", "val": v},
                                  {"end": self.cierre, "accn": "otro", "val": 999},
                                  {"end": "2025-09-30", "accn": "actual", "val": 777}]}}
            for k, v in valores.items() if v is not None}}}
        return da._balance_ev(facts, self.informe, "informe", [])

    def test_sin_duplicar_convertibles_vencimientos_caja_o_leases(self):
        b = self.balance(LongTermDebt=280, LongTermDebtCurrent=30, ShortTermBorrowings=20,
                         ConvertibleDebtNoncurrent=125, ConvertibleDebtCurrent=5,
                         RestrictedCash=30, FinanceLeaseLiability=15, OperatingLeaseLiability=40,
                         MinorityInterest=25, PreferredStockRedemptionValue=10)
        m, _ = da._auditar_ev(self.mercado, self.acciones, b, self.hoy)
        self.assertEqual(b["deuda"], 315)
        self.assertEqual(b["convertibles"], 130)
        self.assertEqual(m["ev_sec"], 1250)
        self.assertTrue(m["multiples_ev_validos"])

    def test_total_incluye_vencimientos(self):
        b = self.balance(LongTermDebt=280, LongTermDebtCurrent=30, LongTermDebtNoncurrent=None)
        self.assertEqual(b["deuda"], 300)
        self.assertFalse(b["faltan"])

    def test_bloqueos(self):
        for b in (None, self.balance(DebtCurrent=None), self.balance(LongTermDebtNoncurrent=None),
                  self.balance(PreferredStockValue=1), self.balance(ConvertibleDebtNoncurrent=450),
                  self.balance(CashAndCashEquivalentsAtCarryingValue=None),
                  self.balance(FinanceLeaseLiabilityCurrent=1), self.balance(LongTermDebtNoncurrent=900),
                  dict(self.balance(), corte="2024-12-31")):
            with self.subTest(balance=b):
                m, _ = da._auditar_ev(self.mercado, self.acciones, b, self.hoy)
                self.assertFalse(m["multiples_ev_validos"])
        for cambio in ({"pendientes": True}, {"fecha": "2024-12-31"}, {"cantidad": 50}):
            m, _ = da._auditar_ev(self.mercado, dict(self.acciones, **cambio), self.balance(), self.hoy)
            self.assertFalse(m["multiples_ev_validos"])

    def test_xe_no_duplica_minoritarios(self):
        acciones = dict(canje=True, clases=True, cantidad=406206066, fecha="2026-11-09")
        mkt = da.validar_snapshot_mercado(dict(moneda="USD", precio=10.44, acciones=287500000,
                                               mcap=4240000000, ev=2130000000))
        m, _ = da._auditar_ev(mkt, acciones, self.balance(MinorityInterest=120), self.hoy)
        self.assertEqual(m["estado_mcap"], "RECONCILIADO POR ESTRUCTURA ACCIONARIAL")
        self.assertNotIn("ev_sec", m)
        self.assertFalse(m["multiples_ev_validos"])
        self.assertNotIn("no ha superado", m["detalle_ev"])

    anexo = """Consolidated Balance Sheets
    (in thousands of U.S. dollars)
    September 30, 2026 and September 30, 2025
    | Cash | 5 | $8,736 | $6,358 |
    | Restricted cash | 5 | 3,440 | 656 |
    | Right of use assets related to operating leases, net | 14 | 2,418 | 1,584 |
    | Total assets | $170,142 | $59,793 |
    | Accounts payable and accrued liabilities | 10 | $10,550 | $9,542 |
    | Current portion of lease liabilities | 14 | 804 | 358 |
    | Current portion of government assistance payable | 18 | 31 | 44 |
    | Total current liabilities | 11,385 | 10,088 |
    | Lease liabilities | 14 | 1,802 | 1,457 |
    | Long-term debt | 11 | 40,832 | 20,744 |
    | Government assistance payable | 18 | 845 | 525 |
    | Deferred tax liability | 22 | 7,599 | — |
    | Total non-current liabilities | 51,078 | 22,726 |
    | Total stockholders’ equity | 107,679 | 26,979 |
    | Total liabilities and stockholders’ equity | $170,142 | $59,793 |"""

    def test_elva_desde_indice(self):
        indice = b'<tr><td>3</td><td>EX-99.2</td><td><a href="/ex99-2.htm">x</a></td><td>EX-99.2</td></tr>'
        html = "<html>" + "".join(
            "<table><tr><td>" + l.strip(" |").replace("|", "</td><td>") + "</td></tr></table>"
            if "|" in l else f"<p>{l}</p>" for l in self.anexo.splitlines()) + "</html>"
        with patch.object(da, "sec_bytes", side_effect=[indice, html.encode()]):
            b = da._balance_ev({}, dict(self.informe, form="40-F"), "https://sec.gov/a/form40f.htm", [])
        self.assertTrue(b["fuente"].endswith("ex99-2.htm"))
        self.assertEqual(b["caja"], 8736000)
        self.assertEqual(b["restringida"], 3440000)
        self.assertEqual(b["leases"], 2606000)
        m, _ = da._auditar_ev(dict(self.mercado, precio=3.7, mcap=185e6, ev=220.6e6),
                              dict(cantidad=50235896, fecha=self.cierre), b, self.hoy)
        self.assertAlmostEqual(m["ev_sec"], 217968815.2)
        self.assertTrue(m["multiples_ev_validos"])

    def test_rechaza_anexo_incorrecto(self):
        for texto in (self.anexo.replace("2026", "2024"), self.anexo.replace("U.S.", "Canadian"),
                      self.anexo.replace("107,679", "107,678").replace("170,142", "170,140", 1)):
            self.assertIsNone(da._balance_anexo(texto, self.cierre))
        self.assertTrue(da._balance_anexo(self.anexo.replace("40,832", "20,832"), self.cierre)["faltan"])
