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
