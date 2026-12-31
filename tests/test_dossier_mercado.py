import unittest
from datetime import date
from unittest.mock import patch

import herramientas.dossier_auditoria as da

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


class ConciliacionTests(unittest.TestCase):
    portada = "As of November 10, 2026, there were 591,442,459 shares of common stock outstanding."
    mundo = ("Table based on 591,522,397 shares of our Common Stock outstanding as of "
             "November 17, 2026, including the 6,292 shares issued to sellers.")
    aran = ("On December 9, 2026 (the “Closing Date”), we closed. Table based on "
            "593,241,629 shares of our Common Stock outstanding as of December 8, 2026, "
            "plus 5,019,533 shares issued to the selling stockholder on the Closing Date.")
    emision = "On December 9, 2026, the Company issued 5,019,533 shares of its common stock."

    def conciliar(self, *docs, facts=None, portada=None):
        registros = [{"form": form, "date": fecha, "acc_nodash": str(i), "doc": "doc.htm"}
                     for i, (form, fecha, _) in enumerate(docs)]
        with patch.object(da, "sec_bytes", side_effect=[
                t if isinstance(t, Exception) else f"<p>{t}</p>".encode() for _, _, t in docs]):
            return da._conciliar_acciones_sec(
                1, registros, {"form": "10-Q", "date": "2026-11-12"},
                self.portada if portada is None else portada, facts or {}, {},
                {"acciones": 598_300_000, "precio": 5.17, "moneda": "USD"}, date(2026, 12, 26))

    def test_onds_orden_inverso_reventa_y_emision_duplicada(self):
        tabla = self.conciliar(("424B7", "2026-12-09", self.aran),
                               ("8-K", "2026-12-09", self.emision),
                               ("424B7", "2026-11-18", self.mundo))
        self.assertIn("591,522,397 | +79,938", tabla)
        self.assertIn("593,241,629 | +1,719,232", tabla)
        self.assertIn("598,261,162 | +5,019,533", tabla)
        self.assertIn("$3.09B", tabla)
        self.assertIn("-0.006 %", tabla)

    def test_8k_realizado_y_enmienda(self):
        tabla = self.conciliar(("8-K", "2026-12-09", self.emision),
                               ("8-K/A", "2026-12-10", self.emision))
        self.assertIn("596,461,992", tabla)
        self.assertEqual(tabla.count("+5,019,533"), 1)

    def test_saldo_posterior_sustituye_estimacion(self):
        tabla = self.conciliar(("8-K", "2026-11-15", self.emision.replace("December 9", "November 14")),
                               ("424B7", "2026-11-18", self.mundo))
        self.assertIn("591,522,397 | -4,939,595", tabla)

    def test_no_suma_futuros_reventas_ni_hechos_anteriores(self):
        for texto in (self.emision.replace("issued", "may issue"),
                      self.emision.replace("December 9", "December 30"),
                      self.emision.replace("December 9", "November 1"),
                      "Registration for resale of 5,019,533 shares issued in the acquisition."):
            tabla = self.conciliar(("8-K", "2026-12-09", texto))
            self.assertNotIn("+5,019,533", tabla)

    def test_cierre_sin_fecha_y_error_descarga(self):
        tabla = self.conciliar(("424B7", "2026-12-09", self.aran.split("Table")[1]),
                               ("8-K", "2026-11-18", OSError("timeout")))
        self.assertIn("Revisión manual", tabla)
        self.assertIn("timeout", tabla)
        self.assertNotIn("598,261,162", tabla)
        self.assertNotIn("Capitalización indicativa", tabla)

    def test_saldo_del_mismo_dia_ya_incluye_la_emision(self):
        saldo = "As of December 9, 2026, there were 598,261,162 shares of common stock outstanding."
        tabla = self.conciliar(("8-K", "2026-12-09", self.emision),
                               ("8-K/A", "2026-12-10", saldo))
        self.assertIn("598,261,162 | +6,818,703", tabla)
        self.assertNotIn("+5,019,533", tabla)

    def test_no_proyecta_saldo_hipotetico(self):
        tabla = self.conciliar(("424B7", "2026-11-18", "Pro forma " + self.mundo))
        self.assertNotIn("591,522,397", tabla)
        self.assertIn("Revisión manual", tabla)

    def test_importes_contradictorios(self):
        tabla = self.conciliar(("8-K", "2026-12-09", self.emision),
                               ("8-K/A", "2026-12-11", self.emision.replace("533", "534")))
        self.assertIn("ambiguos", tabla)
        self.assertNotIn("+5,019,533", tabla)

    def test_promedio_ponderado_no_es_saldo(self):
        hechos = {"facts": {"us-gaap": {"WeightedAverageNumberOfSharesOutstandingBasic":
                  {"units": {"shares": [{"val": 123, "end": "2026-09-30"}]}}}}}
        self.assertIn("Sin saldo inicial", self.conciliar(facts=hechos, portada=""))

    def test_dossier_completo_reutiliza_8k_y_descarga_424b7(self):
        recientes = {"form": ["424B7", "8-K", "424B7", "10-Q"],
                     "filingDate": ["2026-12-09", "2026-12-09", "2026-11-18", "2026-11-12"],
                     "accessionNumber": ["1", "2", "3", "4"],
                     "primaryDocument": ["aran.htm", "8k.htm", "world.htm", "q.htm"]}
        docs = {"aran.htm": self.aran, "8k.htm": self.emision, "world.htm": self.mundo,
                "q.htm": self.portada}
        def descargar(url, **kwargs):
            return ("<p>" + docs.get(url.split("/")[-1], "") + "</p>").encode()
        with patch.object(da, "date", wraps=date) as reloj, \
             patch.object(da, "sec_json", side_effect=[
                 {"0": {"cik_str": 1, "ticker": "ONDS", "title": "Ondas"}},
                 {"filings": {"recent": recientes}}, {}, {}]), \
             patch.object(da, "sec_bytes", side_effect=descargar) as llamadas, \
             patch.object(da, "obtener_mercado_sec", return_value={}):
            reloj.today.return_value = date(2026, 12, 26)
            dossier, _, _ = da.generar_dossier_sec("ONDS")
        self.assertIn("598,261,162 | +5,019,533", dossier)
        self.assertEqual(sum(c.args[0].endswith("/8k.htm") for c in llamadas.call_args_list), 1)


    def test_onds_reventa_vinculada_solo_con_fecha_e_importe(self):
        aviso = ("Prospectus supplement covering the resale from time to time by shareholders "
                 "of 6,292 shares of common stock.")
        for dia, cantidad, revisar in (("18", "6,292", False), ("19", "6,292", True),
                                       ("18", "6,293", True)):
            tabla = self.conciliar(("8-K", "2026-11-" + dia, aviso.replace("6,292", cantidad)),
                                   ("424B7", "2026-11-18", self.mundo))
            self.assertEqual("Revisión manual" in tabla, revisar)
            self.assertIn("591,522,397 | +79,938", tabla)

    def test_onds_reventa_y_emision_en_cierre(self):
        aviso = "Prospectus supplement covering the resale from time to time of 5,019,533 shares."
        tabla = self.conciliar(("424B7", "2026-12-09", self.aran), ("8-K", "2026-12-09", aviso))
        self.assertIn("Sin suma adicional", tabla)
        self.assertIn("598,261,162", tabla)
        self.assertNotIn("Revisión manual", tabla)


class RegresionDossiersTests(unittest.TestCase):
    elva = ("As of the close of the period covered by the annual report: "
            "50,235,896 outstanding as of September 30, 2026.")
    xml = b"""<xbrl xmlns="urn:xbrl" xmlns:dei="urn:dei">
        <context id="c"><period><instant>2026-09-30</instant></period></context>
        <unit id="u"><measure>xbrli:shares</measure></unit>
        <dei:EntityCommonStockSharesOutstanding contextRef="c" unitRef="u">50235896</dei:EntityCommonStockSharesOutstanding>
        </xbrl>"""

    def test_elva_contraste_40f_y_bloqueo_si_falla(self):
        for xml, correcto in ((self.xml, True), (self.xml.replace(b"896", b"897"), False),
                              (self.xml.replace(b"2026", b"2024"), False), (b"error", False)):
            with self.subTest(xml=xml), patch.object(da, "sec_bytes", return_value=xml) as get:
                facts = {"facts": {"dei": {"EntityCommonStockSharesOutstanding": {"units":
                         {"shares": [{"end": "2024-09-30", "val": 34137665}]}}}}}
                da._completar_40f(facts, self.elva, "https://sec.gov/a/form40f.htm", "2026-12-22", [])
                self.assertTrue(get.call_args.args[0].endswith("form40f_htm.xml"))
                tabla = da._conciliar_acciones_sec(1, [], {"form": "40-F", "date": "2026-12-22"},
                                                    self.elva, facts, {}, {"acciones": 49998897},
                                                    date(2026, 12, 31))
                self.assertEqual("50,235,896" in tabla, correcto)
                self.assertEqual("DATO INCONSISTENTE" in tabla, not correcto)

    def test_iren_ordinarias_sin_sumar_b(self):
        texto = ("As of October 30, 2026, the registrant had 424,357,381 of its Ordinary "
                 "shares and 2 B Class shares outstanding.")
        self.assertEqual(da._extraer_acciones_portada(texto), (424357381, "2026-10-30"))

    def test_hut_y_riot(self):
        for valor, extra in ((120037556, ""), (375183965, ", no par value per share,")):
            texto = (f"As of November 2, 2026, the registrant had {valor:,} shares of its "
                     f"common stock{extra} outstanding.")
            self.assertEqual(da._extraer_acciones_portada(texto), (valor, "2026-11-02"))

    def test_xe_solo_suma_con_paridad_y_canje(self):
        portada = ("As of November 9, 2026, the registrant had 297,495,177 shares of Class A "
                   "common stock, $0.0001 par value per share, and 108,710,889 shares of Class B "
                   "common stock, $0.0001 par value per share, outstanding. ")
        paridad = "Holders of Class B common stock hold an equal number of XERC Common Units. "
        canje = "They may redeem their XERC Common Units for shares of Class A common stock on a one-for-one basis."
        for texto in (portada, portada + paridad, portada + canje, portada + paridad + canje):
            nota = da._clases_acciones(texto, "2026-11-12", {"precio": 10.44, "moneda": "USD"})
            self.assertEqual("406,206,066" in nota, paridad in texto and canje in texto)
            self.assertEqual("$4.24B" in nota, paridad in texto and canje in texto)

    def test_axm_solo_debut_futuro_del_emisor(self):
        texto = ["Expected to begin trading “regular way” on Nasdaq under the ticker symbol “AXM” on January 4, 2027."]
        self.assertIn("2027-01-04", da._debut_previsto(texto, "AXM", date(2026, 12, 31)))
        self.assertFalse(da._debut_previsto(texto, "AXM", date(2027, 1, 4)))
        self.assertFalse(da._debut_previsto(texto, "FLEX", date(2026, 12, 31)))

    def test_aviso_carril_elva_respeta_seleccion(self):
        with patch.object(da.Path, "read_text", return_value='{"activos":[{"ticker":"ELVA","carril":"A"}]}'), \
             patch("builtins.print") as salida:
            self.assertEqual(da.resolver_carril("ONCHAIN", "ELVA"), ("ONCHAIN", "ELVA"))
            self.assertIn("warning", salida.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
