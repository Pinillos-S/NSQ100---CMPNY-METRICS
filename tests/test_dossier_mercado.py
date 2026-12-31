import unittest

from herramientas.dossier_auditoria import (
    _extraer_acciones_portada,
    _validar_acciones_xbrl,
    validar_snapshot_mercado,
)


class ValidarSnapshotMercadoTests(unittest.TestCase):
    def test_market_cap_y_ev_coherentes(self):
        datos = validar_snapshot_mercado({
            "precio": 10.0,
            "acciones": 100.0,
            "mcap": 1000.0,
            "ev": 1100.0,
            "deuda_total": 200.0,
            "caja_total": 100.0,
        })

        self.assertEqual(datos["estado_mcap"], "COHERENTE (APROX.)")
        self.assertEqual(datos["estado_ev"], "COHERENTE (APROX.)")
        self.assertAlmostEqual(datos["mcap_calculada"], 1000.0)
        self.assertAlmostEqual(datos["ev_calculado"], 1100.0)
        self.assertTrue(datos["multiples_ev_validos"])

    def test_market_cap_inconsistente_bloquea_ev(self):
        datos = validar_snapshot_mercado({
            "precio": 10.0,
            "acciones": 100.0,
            "mcap": 2000.0,
            "ev": 2100.0,
            "deuda_total": 200.0,
            "caja_total": 100.0,
        })

        self.assertEqual(datos["estado_mcap"], "DATO INCONSISTENTE")
        self.assertEqual(datos["estado_ev"], "NO USAR")
        self.assertFalse(datos["multiples_ev_validos"])

    def test_ev_inconsistente_bloquea_multiples(self):
        datos = validar_snapshot_mercado({
            "precio": 10.0,
            "acciones": 100.0,
            "mcap": 1000.0,
            "ev": 2000.0,
            "deuda_total": 200.0,
            "caja_total": 100.0,
        })

        self.assertEqual(datos["estado_mcap"], "COHERENTE (APROX.)")
        self.assertEqual(datos["estado_ev"], "DATO INCONSISTENTE")
        self.assertFalse(datos["multiples_ev_validos"])

    def test_datos_ausentes_no_se_tratan_como_cero(self):
        datos = validar_snapshot_mercado({
            "precio": 10.0,
            "acciones": 100.0,
            "mcap": 1000.0,
        })

        self.assertEqual(datos["estado_mcap"], "COHERENTE (APROX.)")
        self.assertEqual(datos["estado_ev"], "NO VERIFICABLE")
        self.assertIsNone(datos["ev_calculado"])
        self.assertFalse(datos["multiples_ev_validos"])

    def test_snapshot_sin_datos_de_market_cap_queda_explicito_no_verificable(self):
        datos = validar_snapshot_mercado({
            "fuente": "yahoo_chart_v8",
            "precio": 12.5,
            "moneda": "USD",
        })

        self.assertEqual(datos["estado_mcap"], "NO VERIFICABLE")
        self.assertEqual(datos["estado_ev"], "NO USAR")
        self.assertFalse(datos["multiples_ev_validos"])

    def test_market_cap_no_verificable_no_se_usa(self):
        datos = validar_snapshot_mercado({
            "precio": 10.0,
            "mcap": 1000.0,
            "ev": 1100.0,
            "deuda_total": 200.0,
            "caja_total": 100.0,
        })

        self.assertEqual(datos["estado_mcap"], "NO VERIFICABLE")
        self.assertEqual(datos["estado_ev"], "NO USAR")
        self.assertFalse(datos["multiples_ev_validos"])


class AccionesPortadaTests(unittest.TestCase):
    def test_limites_simetricos_sobre_xbrl(self):
        for cantidad in (74_999_999, 75_000_000, 78_000_000, 125_000_000, 125_000_001):
            with self.subTest(cantidad=cantidad):
                texto = (
                    f"As of November 10, 2026, there were {cantidad:,} shares "
                    "of common stock outstanding."
                )
                valor, _, aviso, _ = _validar_acciones_xbrl(
                    {"val": 100_000_000, "end": "2026-08-11"}, "2026-11-12", texto
                )
                if 75_000_000 <= cantidad <= 125_000_000:
                    self.assertEqual(valor, cantidad)
                else:
                    self.assertIsNone(valor)
                    self.assertIn("DATO INCONSISTENTE", aviso)

    def test_no_sustituye_xbrl_por_discrepancia_pequena_sin_fecha_posterior(self):
        texto = "As of November 10, 2026, there were 100,001,000 shares of common stock outstanding."
        for fecha in ("2026-11-10", ""):
            with self.subTest(fecha=fecha):
                valor, _, aviso, _ = _validar_acciones_xbrl(
                    {"val": 100_000_000, "end": fecha}, "2026-11-12", texto
                )
                self.assertIsNone(valor)
                self.assertIn("DATO INCONSISTENTE", aviso)

    def test_descarta_fecha_imposible_o_posterior_al_informe(self):
        for dia in (31, 13):
            texto = f"As of November {dia}, 2026, there were 100,000,000 shares of common stock outstanding."
            self.assertIsNone(_validar_acciones_xbrl(None, "2026-11-12", texto)[0])

    def test_extrae_acciones_emitidas_y_no_autorizadas_en_krmn(self):
        texto = """
        The number of shares of common stock outstanding as of November 2, 2026 was 132,533,708.
        Common stock, $0.001 par value; authorized — 1,000,000,000 shares;
        issued and outstanding — 132,533,708.
        """
        valor, fecha = _extraer_acciones_portada(texto)
        self.assertEqual(valor, 132_533_708)
        self.assertEqual(fecha, "2026-11-02")

    def test_no_confunde_preferentes_autorizadas_con_comunes_en_ondas(self):
        texto = """
        As of September 30, 2026, the company had 5,000,000 shares of preferred stock
        authorized and none issued or outstanding.
        The number of shares outstanding of the issuer's common stock as of
        November 10, 2026 was 591,442,459.
        """
        valor, fecha = _extraer_acciones_portada(texto)
        self.assertEqual(valor, 591_442_459)
        self.assertEqual(fecha, "2026-11-10")

    def test_no_infiere_acciones_desde_frase_de_autorizacion(self):
        texto = """
        As of September 30, 2026, the company had 1,000,000,000 shares of common stock
        authorized and 132,533,708 shares issued and outstanding.
        """
        valor, fecha = _extraer_acciones_portada(texto)
        self.assertIsNone(valor)
        self.assertEqual(fecha, "")

    def test_bloquea_discrepancia_de_portada_y_xbrl_en_misma_fecha(self):
        texto = (
            "The number of shares of common stock outstanding as of November 2, 2026 "
            "was 140,000,000."
        )
        acc_xbrl = {
            "val": 132_533_708,
            "end": "2026-11-02",
            "tag": "EntityCommonStockSharesOutstanding",
        }
        valor, fecha, aviso, detalle = _validar_acciones_xbrl(
            acc_xbrl, "2026-11-06", texto
        )
        self.assertIsNone(valor)
        self.assertEqual(fecha, "")
        self.assertIn("DATO INCONSISTENTE", aviso)
        self.assertEqual(detalle, "")

    def test_acepta_portada_explicita_mas_reciente_que_xbrl(self):
        texto = (
            "The number of shares outstanding of the issuer's common stock as of "
            "November 10, 2026 was 591,442,459."
        )
        acc_xbrl = {
            "val": 570_550_000,
            "end": "2026-08-11",
            "tag": "EntityCommonStockSharesOutstanding",
        }
        valor, fecha, aviso, detalle = _validar_acciones_xbrl(
            acc_xbrl, "2026-11-12", texto
        )
        self.assertEqual(valor, 591_442_459)
        self.assertEqual(fecha, "2026-11-10")
        self.assertIn("más reciente", aviso)
        self.assertIn("591.44M", detalle)

    def test_acepta_formato_literal_habitual_de_portada_sec(self):
        texto = (
            "As of November 2, 2026, there were 132,533,708 shares of common stock outstanding."
        )
        valor, fecha = _extraer_acciones_portada(texto)
        self.assertEqual(valor, 132_533_708)
        self.assertEqual(fecha, "2026-11-02")

    def test_portada_mas_reciente_con_salto_mayor_del_25_por_ciento_se_bloquea(self):
        texto = (
            "As of November 10, 2026, there were 150,000,000 shares of common stock outstanding."
        )
        acc_xbrl = {
            "val": 100_000_000,
            "end": "2026-08-11",
            "tag": "EntityCommonStockSharesOutstanding",
        }
        valor, fecha, aviso, detalle = _validar_acciones_xbrl(
            acc_xbrl, "2026-11-12", texto
        )
        self.assertIsNone(valor)
        self.assertEqual(fecha, "")
        self.assertIn("DATO INCONSISTENTE", aviso)
        self.assertEqual(detalle, "")

    def test_acepta_formato_iren_de_total_ordinary_shares(self):
        texto = (
            "As of October 30, 2026, the total number of Ordinary shares outstanding "
            "was 424,357,381."
        )
        valor, fecha = _extraer_acciones_portada(texto)
        self.assertEqual(valor, 424_357_381)
        self.assertEqual(fecha, "2026-10-30")


if __name__ == "__main__":
    unittest.main()
