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
        with patch.object(r, "indice_historico", return_value=lista), \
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
        with patch.object(r, "indice_historico", side_effect=RuntimeError):
            filas, errores = r.revisar(set(self.ids), self.diario, {"WOLF": 895419})
        self.assertEqual(filas, [])
        self.assertTrue(errores)

    def test_futuros_ausentes_no_invalidan_spot(self):
        self.assertEqual(m.estado_tier1("XYZ", {"XYZ"}, {"XYZ"}, set()), "BN Spot + CB Spot")
        self.assertIn("parcial", m.estado_tier1("XYZ", set(), {"XYZ"}, set()))

    def test_sin_coincidencias_por_emisor_es_valido_si_hay_cobertura(self):
        fila = ("2026-03-01", "8-K", "", self.ids[0], "p.htm")
        with patch.object(r, "indice_historico", side_effect=[[], [fila]]), \
                patch.object(r.c, "documentos", return_value=["p"]), \
                patch.object(r.c, "texto", return_value="texto"):
            _, errores = r.revisar({self.ids[0]}, self.diario, {"HUT": 1, "WOLF": 2})
        self.assertFalse(errores)

    def test_falta_un_acceso(self):
        with patch.object(r, "indice_historico", return_value=[]):
            _, errores = r.revisar({self.ids[1]}, self.diario, {"HUT": 1})
        self.assertIn(self.ids[1], errores[0])

    def test_archivos_sec(self):
        vacio = dict(filingDate=[], form=[], accessionNumber=[], primaryDocument=[])
        archivos = [dict(name="previo", filingTo="2024-12-31"), dict(name="archivo", filingTo="2026-01-01")]
        datos = dict(filings=dict(recent=vacio, files=archivos))
        antiguo = dict(filingDate=["2025-12-31"], form=["8-K"],
                       accessionNumber=["a"], primaryDocument=["p.htm"])
        with patch.object(r.c, "sec", side_effect=[r.json.dumps(datos), r.json.dumps(antiguo)]) as sec:
            self.assertEqual(r.indice_historico(1)[0][3], "a")
            self.assertTrue(sec.call_args.args[0].endswith("/archivo"))

    def test_riot_fecha_sin_contexto(self):
        with patch.object(r.c, "texto", return_value="February 28, 2027"):
            with self.assertRaises(ValueError):
                r.evidencia_riot()

    def test_riot_conserva_ajuste(self):
        with patch.object(r.c, "texto", return_value="Maturity February 28, 2027 or next business day"):
            self.assertIn("next business day", r.evidencia_riot())
