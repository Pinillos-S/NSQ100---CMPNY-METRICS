import unittest

from herramientas.dossier_auditoria import validar_snapshot_mercado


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


if __name__ == "__main__":
    unittest.main()
