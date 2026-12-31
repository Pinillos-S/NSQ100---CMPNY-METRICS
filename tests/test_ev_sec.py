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


class Contraste19Tests(unittest.TestCase):
    corte = "2026-09-30"
    hoy = date(2026, 12, 31)
    hut = """Condensed Consolidated Balance Sheets
(in USD thousands, except share data)
| September 30, | December 31, |
| 2026 | 2025 |
Current assets
| Derivative assets | 150 | 170 |
| Derivative assets | 2 | 4 |
| Total assets | 10,334,102 | 1 |
| Loans, notes payable, and other financial liabilities, current portion | 226,130 | 1 |
| Loans, notes payable, and other financial liabilities, less current portion | 7,405,370 | 0 |
| Total liabilities and equity | 10,334,102 | 1 |
| Total carrying amount | $7,631,500 | 1 |"""

    def balance(self, texto, **datos):
        facts = {"facts": {"us-gaap": {k: {"units": {"USD": [
            dict(end=self.corte, accn="1", val=v)]}} for k, v in datos.items()}}}
        return da._balance_ev(facts, dict(form="10-Q", acc="1", reportDate=self.corte),
                              "url", [], texto)

    def test_hut_contraste_de_nota(self):
        datos = dict(Assets=10334102000, CashAndCashEquivalentsAtCarryingValue=156865000,
                     MinorityInterest=369843000)
        b = self.balance(self.hut, **datos)
        self.assertEqual(b["deuda"], 7631500000)
        m, _ = da._auditar_ev(dict(precio=53.35, moneda="USD", mcap=6.4e9, ev=14.28e9,
                                   multiples_ev_validos=True),
                              dict(cantidad=120037556, fecha="2026-11-02"), b, self.hoy)
        self.assertAlmostEqual(m["ev_sec"], 14248481612.6, places=4)
        self.assertTrue(m["multiples_ev_validos"])
        for t in (self.hut.replace("7,631,500", "7,631,501"), self.hut.replace("2026", "2024"),
                  self.hut.replace("10,334,102", "10,334,103"), self.hut.replace("thousands", "millions")):
            self.assertIsNone(self.balance(t, **datos)["deuda"])
        self.assertTrue(self.balance(self.hut, **datos, DebtCurrent=1)["faltan"])

    def test_onds_deuda_y_cartera(self):
        texto = """Consolidated Balance Sheets
(dollars in thousands)
| September 30, 2026 | December 31, 2025 |
Current assets
| Short-term investments | 526,062 | 21,750 |
| Total assets | 4,027,840 | 2 |
| Notes payable | 909 | 1 |
| Convertible notes payable | 893 | 1 |
| Notes payable, net of current portion | 153 | 0 |
| Convertible notes payable, net of current portion | 4,153 | 0 |
| Total liabilities, temporary equity, and stockholders’ equity | 4,027,840 | 2 |
| September 30, 2026 |
| Certificates of deposit | 0 | 274,895 |
| Fixed income (corporate fixed income and bonds, agency securities) | 0 | 170,936 |
| Publicly traded stock | 19,008 | 19,008 |
| U.S. Treasury securities | 59,992 | 59,992 |
| Warrants in publicly traded companies | 0 | 1,231 |
| Total short-term investments | 79,000 | 526,062 |"""
        b = self.balance(texto, Assets=4027840000, CashAndCashEquivalentsAtCarryingValue=262811000,
                         MinorityInterest=3438000, ConvertibleDebtCurrent=893000,
                         ConvertibleDebtNoncurrent=4153000)
        self.assertEqual((b["deuda"], b["convertibles"]), (6108000, 5046000))
        self.assertEqual(len(b["cartera"]), 5)
        mercado = dict(precio=4.89, moneda="USD", mcap=2.93e9, ev=2.17e9, multiples_ev_validos=True)
        m, nota = da._auditar_ev(mercado, dict(cantidad=598261162, fecha="2026-12-09"), b, self.hoy)
        self.assertAlmostEqual(m["ev_sec"], 2672232082.18, places=4)
        self.assertAlmostEqual(m["ev_ajustado_cp"], 2146170082.18, places=4)
        self.assertFalse(m["multiples_ev_validos"])
        self.assertIn("Tesoro y depósitos", nota)
        self.assertFalse(da._cartera_cp(texto.replace("274,895", "274,894"), self.corte, 1000, 526062000))

    def test_xe_canje_sin_sumar_minoritarios(self):
        t = self.hut.split("| Loans")[0] + """| Total liabilities and equity | 10,334,102 | 1 |
The Company has no debt outstanding as of September 30, 2026."""
        b = self.balance(t, Assets=10334102000, CashAndCashEquivalentsAtCarryingValue=1044054000,
                         MinorityInterest=552559000)
        self.assertEqual(b["deuda"], 0)
        m, _ = da._auditar_ev(dict(moneda="USD", precio=10.44, mcap=4.24e9, ev=2.13e9),
                              dict(fecha=self.corte, cantidad=406206066, clases=True, canje=True),
                              b, self.hoy)
        self.assertAlmostEqual(m["ev_canje"], 3196737329.04, places=4)
        self.assertNotIn("ev_sec", m)
        self.assertFalse(m["multiples_ev_validos"])
        self.assertIsNone(self.balance(t.split("The Company")[0], Assets=10334102000)["deuda"])

    def test_nominal_convertibles(self):
        riot = """| September 30, | December 31, |
| 2026 | 2025 |
| 2030 Notes | $594,383 | 0 |
| Total outstanding principal | 674,512 | 0 |
Convertible Senior Notes due 2030 (the “2030 Notes”)"""
        iren = """| Maturities | September 30, 2026 | June 30, 2026 |
| 2030 Convertible Notes | June 15, 2030 | 3.87% | $212 | $212 |
| 2029 Convertible Notes | December 15, 2029 | 4.22% | 233 | 233 |
| Total debt, net of unamortized issuance costs | 9,897 | 7,593 |"""
        self.assertEqual(da._principal_convertible(riot, self.corte, 1000), 594383000)
        self.assertEqual(da._principal_convertible(iren, self.corte, 1000000), 445000000)
        self.assertIsNone(da._principal_convertible(iren, "2025-09-30", 1000000))

    def test_financiacion_y_resultados(self):
        r = dict(form="8-K", items="1.01,2.03", date="2026-12-30", acc_nodash="1", doc="a")
        url = "https://www.sec.gov/Archives/edgar/data/1/1/a"
        def eventos(registro, texto):
            return da._eventos_financieros(1, [registro], {url: texto}, self.corte, self.hoy)
        self.assertIn("Modificación", eventos(r, "First Amendment to Credit Agreement")[0][0])
        self.assertIn("disposición", eventos(r, "We drew $50 million under the credit facility")[0][0])
        self.assertFalse(eventos(dict(r, reportDate=self.corte), "We drew $50 million under the facility"))
        self.assertFalse(eventos(dict(r, items="2.02,9.01"), "Completed the acquisition of Walker"))

    def test_razon_por_multiplo(self):
        b = self.balance("", Assets=100, CashAndCashEquivalentsAtCarryingValue=10,
                         DebtCurrent=10, LongTermDebtNoncurrent=10)
        _, detalle = da._auditar_ev(dict(precio=1, moneda="USD", mcap=100, ev=110,
                                         multiples_ev_validos=True, ev_ebitda=-2),
                                    dict(cantidad=100, fecha=self.corte), b, self.hoy)
        self.assertIn("EV/Ventas bloqueado · proveedor sin dato", detalle)
        self.assertIn("EV/EBITDA bloqueado · ratio del proveedor no positivo", detalle)
