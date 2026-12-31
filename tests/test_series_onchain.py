import unittest
from datetime import date, datetime, timedelta, timezone

from herramientas import dossier_auditoria as da
from herramientas.dilucion_sec import _opciones_anexo


class SeriesTests(unittest.TestCase):
    corte = date(2026, 12, 30)

    def serie(self, dias, valor=1):
        ultimo = datetime(2026, 12, 30, tzinfo=timezone.utc)
        return [[(ultimo - timedelta(days=i)).timestamp(), valor] for i in range(dias)]

    def test_ventanas_y_corte(self):
        serie = self.serie(365)
        serie.append([serie[0][0]+86400, 555])
        r = da._agregar_serie_diaria([serie], self.corte)
        self.assertEqual([r[k] for k in ("d30", "d30_prev", "d90", "d365", "anual_30d")],
                         [30, 30, 90, 365, 360])
        self.assertEqual(r["mensual"][0], ("2026-12", 30))

    def test_29_dias_no_son_30(self):
        r = da._agregar_serie_diaria([self.serie(29)], self.corte)
        for k in ("d30", "mom_pct", "anual_30d", "d90", "d365"):
            self.assertIsNone(r[k])
        self.assertIsNone(r["mensual"][0][1])

    def test_cero_observado(self):
        r = da._agregar_serie_diaria([self.serie(30, 0)], self.corte)
        self.assertEqual(r["d30"], 0)
        self.assertIsNone(r["d30_prev"])

    def test_repeticion_y_conflicto(self):
        serie = self.serie(30)
        serie.append(serie[0])
        self.assertEqual(da._agregar_serie_diaria([serie], self.corte)["d30"], 30)
        serie.append([serie[0][0]*1000, 3])
        self.assertIsNone(da._agregar_serie_diaria([serie], self.corte)["d30"])

    def test_familias_con_cobertura_diferente(self):
        r = da._agregar_serie_diaria([self.serie(90), self.serie(60)], self.corte)
        self.assertEqual(r["d30"], 60)
        self.assertIsNone(r["d90"])

    def test_sky_sin_sumar_alias(self):
        grupos = da._grupos_fees(da.ONCHAIN_ALIASES["SKY"], [], [], "sky")
        def pedir(url):
            return {} if "/sky?" in url else {"totalDataChart": self.serie(30)}
        series, usados, avisos = da._consultar_fees(grupos, "dailyFees", pedir)
        self.assertEqual(usados, ["sky-lending"])
        self.assertEqual(len(series), 1)
        self.assertTrue(avisos)

    def test_no_mezclar_fuentes(self):
        a = dict(slugs=["sky"], corte=self.corte, d30=0)
        b = dict(slugs=["sky-lending"], corte=self.corte, d30=10)
        self.assertIsNone(da._ratio_series(a, b))
        self.assertEqual(da._ratio_series(a, dict(b, slugs=["sky"])), 0)
        self.assertIsNone(da._ratio_series(None, b))

    def test_tvl_sin_historial(self):
        valores = [(v, t) for t, v in self.serie(9)]
        self.assertEqual(da._historico_tvl(valores, self.corte, 7), 1)
        self.assertIsNone(da._historico_tvl(valores, self.corte, 365))

    def test_elva_sin_titulo_xbrl(self):
        tabla = """The following table summarizes information about stock options outstanding and exercisable as of:
September 30, 2026
| Weighted average | Weighted average exercise |
| Number | remaining life | Number | price |
| Exercise price | outstanding | (years) | exercisable | (US $) |
| $7.41 | (Cdn 10.53) | 142,667 | 9.52 | — | 7.41 |
| 142,667 | — | 7.41 |"""
        self.assertEqual(_opciones_anexo(tabla, "september 30, 2026", [])[0].cantidad, 142667)

    def test_ingresos_distintos(self):
        lineas = da._resumen_intl({"2026-03-31": {"Operating Revenue": 1000000}}, "INR")
        self.assertIn("| Ingresos totales | s/d |", lineas)
        self.assertIn("| Ingresos de explotación (Operating Revenue) | 1.000 |", lineas)

    def test_informe_sky(self):
        from unittest.mock import patch
        ayer = datetime.now(timezone.utc).date() - timedelta(days=1)
        dias = [[datetime.combine(ayer - timedelta(days=i), datetime.min.time(), timezone.utc).timestamp(), 10]
                for i in range(30)]

        def pedir(url, **kwargs):
            if url.endswith("/protocols") or url.endswith("/hacks"):
                return []
            if "/summary/fees/sky?" in url and url.endswith(("dailyFees", "dailyRevenue")):
                return {"totalDataChart": dias}
            if "/coins/sky?" in url:
                return dict(symbol="sky", market_data={"total_volume": {"usd": 20}},
                            tickers=[{"market": {"name": "Ejemplo"}, "converted_volume": {"usd": 25}}])
            return {}

        with patch.object(da, "get_json", side_effect=pedir), \
                patch.object(da, "_cargar_noticias_gnews", return_value=[]) as news, \
                patch.object(da, "_cargar_snapshot", return_value=([], [], None)), \
                patch.object(da, "_cargar_exchanges_tier1", return_value=(None, None)):
            salida, _, stats = da.generar_dossier_onchain("SKY", 90)
        self.assertIn("Volumen sin conciliar", salida)
        self.assertIn("**HoldersRev/Rev 30d** s/d", salida)
        self.assertIn("**Rev/Fees 30d** 100.0%", salida)
        self.assertNotIn("0.0% / no indexada", salida)
        self.assertIn("BN:s/d", stats["tier1"])
        self.assertEqual(news.call_args.kwargs["dias"], 90)
