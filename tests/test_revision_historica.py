import copy
import unittest
from unittest.mock import patch

from herramientas import revision_historica as r
from monitores import monitor_crypto_onchain as m


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.ids = [f"0001193125-26-{i:06}" for i in range(6)]
        self.diario = {"compromisos": [{"ticker": "WOLF", "id": "anterior",
                                         "accession": self.ids[0], "estado": "descartado"}]}

    def simular(self, docs):
        lista = [("2026-03-01", "8-K", "1.01", a, "p.htm") for a in self.ids]
        with patch.object(r.c, "filings", return_value=lista), \
                patch.object(r.c, "documentos", return_value=["p", "anexo"]) as fuentes, \
                patch.object(r.c, "texto", side_effect=docs), \
                patch.object(r.c, "clausulas", return_value=[("Prueba", "2026-04-01")]):
            filas, errores = r.revisar(set(self.ids[:5]), self.diario, {"WOLF": 895419})
        self.assertEqual(fuentes.call_count, 5)
        return filas, errores

    def test_sin_cupo_ni_mutacion(self):
        previo = copy.deepcopy(self.diario)
        filas, errores = self.simular(["contenido"]*10)
        self.assertEqual(self.diario, previo)
        self.assertFalse(errores)
        self.assertEqual(len(filas), 5)
        self.assertEqual(filas[0]["vinculados"], ["anterior"])
        salida = r.informe(set(self.ids[:5]), filas, errores)
        self.assertIn("sin vínculo directo · 4", salida)
        self.assertNotIn(self.ids[5], salida)
        self.assertIn("2026-04-01", salida)

    def test_fallo_parcial(self):
        filas, errores = self.simular(["contenido"]*9 + [""])
        self.assertFalse(filas[-1]["completo"])
        self.assertEqual(len(errores), 1)
        self.assertIn("sin vínculo directo · 3", r.informe(set(self.ids[:5]), filas, errores))

    def test_indice_no_disponible(self):
        with patch.object(r.c, "filings", side_effect=RuntimeError):
            filas, errores = r.revisar(set(self.ids), self.diario, {"WOLF": 895419})
        self.assertEqual(filas, [])
        self.assertTrue(errores)

    def test_futuros_ausentes_no_invalidan_spot(self):
        self.assertEqual(m.estado_tier1("XYZ", {"XYZ"}, {"XYZ"}, set()), "BN Spot + CB Spot")
        self.assertIn("parcial", m.estado_tier1("XYZ", set(), {"XYZ"}, set()))
