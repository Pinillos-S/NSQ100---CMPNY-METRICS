import json
import unittest
from copy import deepcopy
from datetime import date

from herramientas.materializacion_ancla import RAIZ, informe, vigentes


class MaterializacionTests(unittest.TestCase):
    def setUp(self):
        self.corte = date(2027, 1, 1)
        self.proyectos = json.loads((RAIZ/"datos/relaciones_ancla.json").read_text(encoding="utf-8"))
        self.fichas = json.loads((RAIZ/"datos/materializacion_ancla.json").read_text(encoding="utf-8"))

    def test_informe_reproducible(self):
        actual = informe(self.corte)
        self.assertEqual(actual+"\n", (RAIZ/"informes/MATERIALIZACION_ANCLA.md").read_text(encoding="utf-8"))
        self.assertIn("14 de 14 proyectos", actual)
        self.assertIn("RIOT-ROCKDALE-AMD · Revisar", actual)
        self.assertIn("RIOT-CORSICANA · Programado", actual)

    def test_ancla(self):
        out = informe(self.corte, " google ")
        self.assertEqual(out.count("## WULF-JUSTIFIED"), 1)
        self.assertIn("## HUT-RIVER-BEND", out)
        self.assertNotIn("RIOT", out)

    def test_no_anticipar(self):
        out = informe(date(2026,12,31))
        self.assertIn("0 de 13 proyectos", out)
        self.assertNotIn("2026-12-01", out)
        self.assertNotIn("Entrega parcial", out)

    def test_historico_y_orden(self):
        nueva = dict(self.fichas[0], registro="2027-01-02", plazo="Actualización")
        entradas = [nueva, *self.fichas]
        self.assertEqual(vigentes(entradas,self.proyectos,self.corte)[nueva["proyecto"]], self.fichas[0])
        self.assertEqual(vigentes(entradas,self.proyectos,date(2027,1,2))[nueva["proyecto"]], nueva)

    def test_duplicado(self):
        with self.assertRaises(ValueError):
            vigentes(self.fichas + [self.fichas[0]], self.proyectos, self.corte)

    def test_invalido(self):
        for cambio in (dict(contrato=["garantizado","A"]), dict(plazo=" "),
                       dict(fuentes=[["2027-01-02","Posterior","https://www.sec.gov/Archives/edgar/data/1/a"]]),
                       dict(proyecto="inexistente"), dict(registro="2026-01-01")):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                vigentes([{**self.fichas[0], **cambio}], self.proyectos, self.corte)

    def test_ausencia_explicita(self):
        f = deepcopy(self.fichas[0])
        f["dilucion"] = None
        self.assertTrue(vigentes([f], self.proyectos, self.corte))
        del f["dilucion"]
        with self.assertRaises(ValueError):
            vigentes([f], self.proyectos, self.corte)
