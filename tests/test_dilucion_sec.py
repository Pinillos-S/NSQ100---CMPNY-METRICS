import unittest
from datetime import date

from herramientas.dilucion_sec import Instrumento, escenario, informe_dilucion


CORTE = "2026-09-30"
BASE = "| Common stock, 1,000,000 and 900,000 shares issued and outstanding as of September 30, 2026 |"
OPCIONES = """
A summary of stock options
| Number of shares | Weighted average exercise price |
| Outstanding as of September 30, 2026 | 200,000 | $12 |
| Vested and exercisable as of September 30, 2026 | 100,000 | $3 |
"""
BONO = """
Convertible senior notes due 2030 (the “2030 Notes”)
As of September 30, 2026, the amount recognized was $0.9 million, consisting of $1 million principal.
The 2030 Notes are convertible at the option of the holders during the fourth quarter of 2026.
The Company has the ability and intent to settle potential conversions in the Company’s common stock.
Potentially dilutive securities that were not included
| September 30, | September 30, |
| 2026 | 2025 | 2026 | 2025 |
| 2030 Notes | 200,000 | — | 200,000 | — |
"""


def informe(texto, base=BASE, acciones=None, hoy=date(2026, 12, 31), anual="", moneda="USD", deuda=2e6):
    return informe_dilucion(base + "\n" + texto, CORTE,
                            dict(precio=10, moneda=moneda, multiples_ev_validos=True),
                            dict(corte=CORTE, deuda=deuda, caja=1e6),
                            acciones or {}, anual, fuente_anual="anual.htm", hoy=hoy)


class DilucionTests(unittest.TestCase):
    def test_participacion_y_caja(self):
        r = escenario(100, 10, [Instrumento("Opciones", 25, 10, 4, 3)], "máximo", 200)
        self.assertEqual((r["aumento"], r["dilucion"]), (.25, .20))
        self.assertEqual((r["cap"], r["caja"], r["ev"]), (1250, 100, 1350))

    def test_precio_del_subconjunto(self):
        salida = informe(OPCIONES)
        self.assertIn("| Al precio actual | 1,100,000 | 10.00% | 9.09% | 0.300 | 0.000 | 11.000 | 11.700 |", salida)
        self.assertIn("| Máximo identificado | 1,200,000 |", salida)

    def test_portada_posterior(self):
        salida = informe(OPCIONES, base="", acciones=dict(fecha="2026-11-02", cantidad=1200000))
        self.assertNotIn("| Básico |", salida)

    def test_sin_conversion_de_divisas(self):
        self.assertNotIn("| Básico |", informe(OPCIONES, moneda="CAD"))

    def test_atm_fuera_del_maximo(self):
        salida = informe(OPCIONES + "As of September 30, 2026, all $500 million remained available under the ATM program.")
        self.assertIn("500.000 M USD", salida)
        self.assertIn("| Máximo identificado | 1,200,000 |", salida)

    def test_prefinanciado_ya_ejercido_y_rsa(self):
        salida = informe(OPCIONES + """As of September 30, 2026, the 2026 pre-funded warrants were fully exercised.
        Unvested restricted stock awards are included in common stock outstanding.""")
        self.assertIn("íntegramente ejercida", salida)
        self.assertIn("RSA ya emitidas", salida)
        self.assertIn("| Máximo identificado | 1,200,000 |", salida)

    def test_precio_residual_y_compromiso(self):
        salida = informe("""As of September 30, 2026, there were 100,000 pre-funded warrants outstanding
        with an exercise price of $0.001 per share, immediately exercisable.
        As of September 30, 2026, the company was obligated to issue 50,000 additional shares of common stock to the sellers.""")
        self.assertIn("| Al precio actual | 1,100,000 |", salida)
        self.assertIn("| Máximo identificado | 1,150,000 |", salida)
        self.assertIn("| 11.500 | s/d |", salida)

    def test_bono_cancela_valor_contable(self):
        self.assertIn("| Al precio actual | 1,200,000 | 20.00% | 16.67% | 0.000 | 0.900 | 12.000 | 12.100 |",
                      informe(BONO))

    def test_ventana_y_forma_de_liquidacion(self):
        for salida in (informe(BONO, hoy=date(2027, 1, 1)), informe(BONO.replace("common stock", "cash"))):
            self.assertIn("| Al precio actual | s/d |", salida)
            self.assertIn("| Máximo identificado | 1,200,000 |", salida)

    def test_no_restar_mas_deuda_que_el_balance(self):
        self.assertEqual(informe(BONO, deuda=100).count("| 12.000 | s/d |"), 2)

    def test_serie_y_vencimiento(self):
        anual = """| 2030 Notes |
        | Maturity date | April 2030 |
        | Initial conversion price | $5 |"""
        periodo = """| USD millions | Maturities | Rate | September 30, 2026 | June 30, 2026 |
        | 2030 Convertible Notes | April 2030 | 1% | 1 | 2 |"""
        self.assertIn("| 12.000 | s/d |", informe(periodo, anual=anual))
        self.assertIn("Condiciones complementarias", informe(periodo, anual=anual))
        self.assertNotIn("Condiciones complementarias", informe(anual + "\n" + periodo, anual=anual))
        self.assertNotIn("| Máximo identificado |", informe(periodo, anual=anual.replace("April", "May")))

    def test_saldos_separados_y_tabla_repetida(self):
        rsu = """The following table presents service-based restricted stock units
        | Unvested balance at September 30, 2026 | 10,000 | $15 |
        """
        psu = """The following table presents performance stock units
        | Unvested balance at September 30, 2026 | 20,000 | $25 |"""
        self.assertIn("| Máximo identificado | 1,030,000 |", informe(rsu + rsu + psu))

    def test_saldos_incompatibles(self):
        self.assertIn("saldos incompatibles", informe(OPCIONES + OPCIONES.replace("200,000", "250,000")))

    def test_sin_instrumentos(self):
        self.assertIn("No equivale a dilución cero", informe(""))

    def test_canje_sin_duplicar_minoritarios(self):
        base = """| Class A common stock 2.0 million shares issued and outstanding as of September 30, 2026 |
        | Class B common stock 1.0 million shares issued and outstanding as of September 30, 2026 |
        | Class A common stock | Class B common stock |
        | Balance, September 30, 2026 | 2,000,000 | 1 | 1,000,000 | 1 |"""
        salida = informe(OPCIONES, base=base, acciones=dict(canje=True, clases=True))
        self.assertIn("| Básico | 3,000,000 |", salida)
        self.assertIn("| 32.000 | s/d |", salida)

    def test_hut_warrants_filial_y_opciones_matriz(self):
        filial = """
        Transactions involving the Company's equity-classified ABTC-Akerna Warrants are summarized as follows:
        | Number of shares | Weighted average exercise price | Remaining contractual life |
        | Outstanding as of September 30, 2026 | 1,521 | $555.00 | 0.8 |
        """
        matriz = """
        A summary of stock options for the nine months ended September 30, 2026
        | Number of shares | Weighted average exercise price | Remaining contractual life |
        | Outstanding as of September 30, 2026 | 1,876,286 | $2.99 | 5.8 |
        | Vested and exercisable as of September 30, 2026 | 1,402,188 | $0.39 | 6.1 |
        """
        salida = informe(filial + matriz)
        self.assertIn("| Opciones | 1,876,286 | 1,402,188 |", salida)
        self.assertNotIn("1,521", salida)
        self.assertNotIn("incompatibles", salida)

    def test_precio_de_ejercicio_sin_identificar_no_demuestra_opciones(self):
        self.assertNotIn("| Opciones |", informe(OPCIONES.replace("stock options", "securities")))

    def test_riot_sin_atribuir_condiciones_al_anual(self):
        salida = informe(BONO, anual="Historical data")
        self.assertNotIn("Condiciones complementarias", salida)
