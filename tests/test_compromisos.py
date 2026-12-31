import unittest
from unittest.mock import patch

from herramientas import compromisos


class SeguirCompromisosTests(unittest.TestCase):
    def setUp(self):
        self.hoy = compromisos.date(2026, 12, 31)
        self.compromiso = {
            "id": "TEST-999999",
            "ticker": "TEST",
            "estado": "activo",
            "revisado": "2026-12-30",
            "condiciones": [],
            "diario": [],
            "seguimiento": [],
        }
        self.filing = (
            "2026-12-20",
            "8-K",
            "2.03",
            "0000000000-26-123456",
            "test.htm",
        )

    def test_descarga_parcial_no_marca_filing_ni_avanza_revision(self):
        datos = {"compromisos": [self.compromiso]}
        textos = ["The milestone was achieved and the closing occurred.", RuntimeError("SEC temporalmente inaccesible")]

        with (
            patch.object(compromisos, "filings", return_value=[self.filing]),
            patch.object(compromisos, "documentos", return_value=["principal.htm", "ex10.htm"]),
            patch.object(compromisos, "texto", side_effect=textos),
        ):
            compromisos.seguir(datos, {"TEST": "1"}, self.hoy)

        self.assertEqual(self.compromiso["revisado"], "2026-12-30")
        self.assertEqual(self.compromiso["seguimiento"], [])

    def test_filing_se_reintenta_y_se_registra_tras_lectura_completa(self):
        datos = {"compromisos": [self.compromiso]}
        textos = [
            "The milestone was achieved and the closing occurred.",
            "The company amended the agreement and extended the final milestone.",
        ]

        with (
            patch.object(compromisos, "filings", return_value=[self.filing]),
            patch.object(compromisos, "documentos", return_value=["principal.htm", "ex10.htm"]),
            patch.object(compromisos, "texto", side_effect=textos),
        ):
            novedades = compromisos.seguir(datos, {"TEST": "1"}, self.hoy)

        self.assertEqual(len(novedades), 1)
        self.assertEqual(self.compromiso["revisado"], "2026-12-31")
        self.assertEqual(len(self.compromiso["seguimiento"]), 1)
        registrado = self.compromiso["seguimiento"][0]
        self.assertTrue(registrado["revision_completa"])
        self.assertEqual(registrado["documentos_leidos"], ["principal.htm", "ex10.htm"])

    def test_fallo_indice_no_acepta_solo_documento_principal(self):
        datos = {"compromisos": [self.compromiso]}

        with (
            patch.object(compromisos, "filings", return_value=[self.filing]),
            patch.object(compromisos, "documentos", side_effect=RuntimeError("index.json inaccesible")),
            patch.object(compromisos, "texto") as mock_texto,
        ):
            compromisos.seguir(datos, {"TEST": "1"}, self.hoy)

        mock_texto.assert_not_called()
        self.assertEqual(self.compromiso["revisado"], "2026-12-30")
        self.assertEqual(self.compromiso["seguimiento"], [])

    def test_revision_completa_sin_hallazgos_queda_trazada(self):
        datos = {"compromisos": [self.compromiso]}

        with (
            patch.object(compromisos, "filings", return_value=[self.filing]),
            patch.object(compromisos, "documentos", return_value=["principal.htm"]),
            patch.object(compromisos, "texto", return_value="No material update was reported."),
        ):
            novedades = compromisos.seguir(datos, {"TEST": "1"}, self.hoy)

        # La revisión completa se devuelve para trazabilidad, aunque no genere avisos.
        self.assertEqual(len(novedades), 1)
        self.assertEqual(novedades[0][1]["citas"], [])
        self.assertEqual(novedades[0][1]["marcas"], [])
        self.assertEqual(self.compromiso["revisado"], "2026-12-31")
        self.assertEqual(len(self.compromiso["seguimiento"]), 1)
        self.assertTrue(self.compromiso["seguimiento"][0]["revision_completa"])

    def test_registro_legacy_sin_evidencia_se_vuelve_a_leer(self):
        self.compromiso["seguimiento"] = [{
            "acc": self.filing[3],
            "fecha": "2026-12-20",
            "tipo": "8-K 2.03",
            "marcas": [],
            "citas": ["Cita antigua de lectura parcial"],
            "url": "old.htm",
        }]
        datos = {"compromisos": [self.compromiso]}

        with (
            patch.object(compromisos, "filings", return_value=[self.filing]) as mock_filings,
            patch.object(compromisos, "documentos", return_value=["principal.htm"]),
            patch.object(compromisos, "texto", return_value="No material update was reported."),
        ):
            compromisos.seguir(datos, {"TEST": "1"}, self.hoy)

        mock_filings.assert_called_once_with("1", "2026-12-20")
        self.assertEqual(len(self.compromiso["seguimiento"]), 1)
        self.assertTrue(self.compromiso["seguimiento"][0]["revision_completa"])
        self.assertEqual(self.compromiso["seguimiento"][0]["documentos_leidos"], ["principal.htm"])


if __name__ == "__main__":
    unittest.main()
