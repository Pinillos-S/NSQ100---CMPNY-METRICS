import unittest
from datetime import date, timedelta
from unittest.mock import patch

from herramientas import dossier_auditoria as da
from herramientas.dilucion_sec import informe_dilucion


class InternacionalTests(unittest.TestCase):
    def foto(self, **cambios):
        info = dict(symbol="4587.T", currency="JPY", financialCurrency="JPY",
                    sharesOutstanding=100, marketCap=2000, trailingPE=10)
        info.update(cambios)
        return dict(meta=dict(currency="JPY", regularMarketPrice=20, regularMarketTime=1704067200),
                    info=info, anuales={"2025-12-31": {"Total Revenue": 1e6}, "2024-12-31": {"Total Debt": 5e6}})

    def dossier(self, **cambios):
        with patch.object(da, "_foto_yahoo", return_value=self.foto(**cambios)), \
                patch.object(da, "_cargar_noticias_gnews", return_value=[]):
            return da.generar_dossier_intl("4587.T")[0]

    def test_fecha_divisa_y_periodo(self):
        salida = self.dossier()
        self.assertIn("2024-01-01 00:00 UTC", salida)
        self.assertIn("Millones de JPY", salida)
        self.assertIn("| Ingresos | 1.000 |", salida)
        self.assertIn("| Deuda total | s/d |", salida)
        self.assertIn("| PER (últimos 12 meses) | 10.00 |", salida)

    def test_monedas_o_capitalizacion_incompatibles(self):
        for cambios in (dict(financialCurrency="USD"), dict(currency="CAD"), dict(marketCap=100)):
            self.assertIn("| PER (últimos 12 meses) | s/d |", self.dossier(**cambios))

    def test_falta_divisa_y_no_finitos(self):
        salida = self.dossier(financialCurrency=None, marketCap=float("inf"))
        self.assertIn("| Capitalización | s/d |", salida)
        self.assertNotIn("| Ingresos |", salida)

    def test_ventana_configurada(self):
        noticias = [dict(fecha=(date.today()-timedelta(days=n)).isoformat(), titulo=f"nota-{n}",
                         link="https://example.org", source="Fuente") for n in (65, 91, -1)]
        with patch.object(da, "_foto_yahoo", return_value=self.foto()), \
                patch.object(da, "_cargar_noticias_gnews", return_value=noticias) as cargar:
            salida = da.generar_dossier_intl("4587.T", dias=90)[0]
        self.assertEqual(cargar.call_args.kwargs["dias"], 90)
        self.assertIn("nota-65", salida)
        self.assertNotIn("nota-91", salida)
        self.assertNotIn("nota--1", salida)

    def test_ticker_incorrecto(self):
        with patch.object(da, "get_json", return_value={"chart": {"result": [
                {"meta": {"symbol": "OTRO", "regularMarketPrice": 20}}]}}):
            self.assertIsNone(da._foto_yahoo("AZAD.NS"))


class AnexoTests(unittest.TestCase):
    tabla = """SCHEDULE OF STOCK OPTIONS OUTSTANDING AND EXERCISABLE
September 30, 2026
| Exercise price | outstanding | (years) | exercisable | (US $) |
| $2.39 | (Cdn 3.40) | 484,000 | 8.53 | 250,221 | 2.39 |
| $7.41 | (Cdn 10.53) | 142,667 | 9.52 | — | 7.41 |
| 626,667 | 250,221 | 3.53 |
"""

    def informe(self, texto):
        return informe_dilucion(texto, "2026-09-30", dict(precio=3.7, moneda="USD"),
                                dict(anexo=True), dict(fecha="2026-09-30", cantidad=50235896))

    def test_tramos(self):
        salida = self.informe(self.tabla)
        self.assertIn("| Al precio actual | 50,486,117 |", salida)
        self.assertIn("| Máximo identificado | 50,862,563 |", salida)

    def test_falta_cuadre(self):
        for dato in ("626,667", "US $", "September 30, 2026", "250,221 | 3.53"):
            self.assertNotIn("| Máximo identificado |", self.informe(self.tabla.replace(dato, "otro")))

    def test_concesion_condicionada_separada(self):
        texto = self.tabla + """Transaction and Warrant Agreement with Amazon to acquire up to 13,880,345
        common stocks of the Company at an exercise price of $8.565 per stock. The warrants expire on July 14, 2036.
        Of the total warrants issued, 5,545,880 warrants vested immediately upon execution of the agreement,
        while the remaining 8,334,465 warrants are subject to performance-based vesting conditions linked to cumulative qualifying purchases."""
        salida = self.informe(texto)
        self.assertIn("8,334,465 sujetos a compras", salida)
        self.assertIn("| Máximo identificado | 50,862,563 |", salida)

    def test_etiqueta_historica(self):
        hechos = {"LongTermDebtNoncurrent": {"units": {"USD": [
            dict(end="2019-06-30", val=0, form="10-K")]}}}
        salida = da.generar_resumen_xbrl({"facts": {"us-gaap": hechos}}, corte="2026-09-27")
        self.assertIn("histórico, no usar como saldo actual", salida)

    def test_tabla_anterior_no_sustituye_la_actual(self):
        anterior = self.tabla.split("EXERCISABLE")[1].replace("2026", "2025")
        self.assertNotIn("| Máximo identificado |", self.informe(self.tabla.split("| $2.39")[0] + anterior))
