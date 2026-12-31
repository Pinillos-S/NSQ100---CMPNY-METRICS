import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from herramientas.auditar_fase1 import foto, objetivo, ultimo_dossier


class AuditoriaTests(unittest.TestCase):
    def test_tabla_separa_radar_y_conserva_duplicados(self):
        texto = ("| Nivel / Rol | Token |\n|---|---|\n| A | SKY |\n| B | SKY |\n"
                 "\n| Protocolo | Token |\n| Otro | ABC |")
        self.assertEqual(foto(texto), {"SKY": 2})

    def test_alias_internacional(self):
        self.assertEqual(objetivo({"ticker": "PEPTIDREAM", "carril": "A"}), ("INTL", "4587.T"))

    def test_carril_incorrecto(self):
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            (carpeta/"dossier_ONCHAIN_ELVA_2026-12-31.md").write_text("otro activo")
            self.assertIsNone(ultimo_dossier(carpeta, "SEC", "ELVA"))

    def test_ultima_fecha_valida_no_vacia(self):
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            for dia in ("30", "29", "32"):
                (carpeta/f"dossier_SEC_XE_2026-12-{dia}.md").write_text("datos")
            (carpeta/"dossier_SEC_XE_2026-12-31.md").touch()
            self.assertEqual(ultimo_dossier(carpeta, "SEC", "XE").stem, "dossier_SEC_XE_2026-12-30")

    def test_fcf_solo_compara_mismo_corte(self):
        from herramientas.auditar_fase1 import revisar_iren
        ficha = {"metricas": {"fcf_q_m": -4295}, "fuentes_metricas": {
            "fcf_q_m": {"estado": "verificado", "fecha_dato": "2026-09-30"}}}
        fila = "| nivel | IREN | p | cap | ventas | ebit | cfo | -1,602 M$ (~3m) |"
        self.assertIn("hardware", revisar_iren(fila, ficha))
        doc = fila + "\nFCF al 2026-09-30 incluye PP&E y hardware"
        self.assertIn("difiere", revisar_iren(doc, ficha))
        self.assertIsNone(revisar_iren(doc.replace("1,602", "4,295"), ficha))
        self.assertIsNone(revisar_iren(doc.replace("09-30", "12-31"), ficha))
        self.assertIn("no disponible", revisar_iren(fila.replace("-1,602 M$ (~3m)", "s/d"), ficha))

    def test_mismo_modulo_de_rune(self):
        from herramientas.auditar_fase1 import revisar_rune
        monitor = "RUNE usa el módulo `thorchain-dex`"
        titulo = "TVL: `thorchain-dex` · Comisiones/ingresos: `thorchain-dex`"
        self.assertIsNone(revisar_rune(monitor, titulo))
        self.assertTrue(revisar_rune("", titulo))
        self.assertTrue(revisar_rune(monitor, titulo + "\n| Fees | x | `thorchain` |"))

    def test_fuente_de_noticias_no_disponible(self):
        from herramientas.auditar_fase1 import incidencias_rss
        fallo = "- ERROR en Google News RSS: HTTP Error 503: Service Unavailable"
        doc = f"### Coinbase (COIN — Ancla)\n{fallo}\n### Riot (RIOT — Alta)\n{fallo}"
        self.assertEqual(len(incidencias_rss(doc)), 1)
        self.assertIn("HTTP 503", incidencias_rss(doc)[0])
        self.assertIn("COIN, RIOT", incidencias_rss(doc)[0])
        self.assertFalse(incidencias_rss("- Noticia: un proveedor informa de HTTP 503"))

    def test_separa_fuentes_y_reinicia_ticker(self):
        from herramientas.auditar_fase1 import incidencias_rss
        doc = ("### A (AAA — Alta)\n- ERROR en RSS directo: timeout\n"
               "## Otras fuentes\n- ERROR en Google News RSS: HTTP 429")
        a, b = incidencias_rss(doc)
        self.assertIn("AAA", a)
        self.assertNotIn("AAA", b)
        self.assertIn("HTTP 429", b)
