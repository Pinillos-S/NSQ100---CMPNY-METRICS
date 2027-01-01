import unittest

from herramientas.financiacion_proyectos import (
    CAPTURA, DATOS, RAIZ, calcular, evidencia, informe, leer,
)


class FinanciacionProyectos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.captura = leer(CAPTURA)
        grupos, _ = evidencia(cls.captura)
        cls.fichas = {p["id"]: (d, r) for g in grupos.values() for p, _, d, r in g}

    def setUp(self):
        self.datos = leer(DATOS)

    def resultado(self, pid, **cambios):
        return calcular(pid, self.datos[pid] | cambios, *self.fichas[pid])

    def test_informe(self):
        ruta = RAIZ / "informes/FINANCIACION_PROYECTOS.md"
        self.assertEqual(informe(self.datos, self.captura) + "\n", ruta.read_text(encoding="utf-8"))

    def test_iren_no_suma_dos_veces_fondos_liberados(self):
        r = self.resultado("IREN-HORIZON")
        self.assertEqual(r["emitido"], 1988 + 388)
        self.assertEqual(r["liberado"], 1851)
        self.assertEqual(r["retenido"] + r["liberado"] + r["pendiente"], 3645)
        self.assertEqual(self.resultado("IREN-HORIZON", liberado_octubre=0)["emitido"], r["emitido"])

    def test_tramos_incompatibles(self):
        for cambios in (dict(retenido=1600), dict(liberado_octubre=1051),
                        dict(dispuesto_octubre=1133), dict(bonos=1500)):
            with self.assertRaises(ValueError):
                self.resultado("IREN-HORIZON", **cambios)

    def test_hut_reintegro_no_es_financiacion_nueva(self):
        r = self.resultado("HUT-RIVER-BEND")
        self.assertEqual(r["neto"], 3196)
        self.assertAlmostEqual(r["base"] * 0.95, 3250)
        self.assertEqual(self.resultado("HUT-RIVER-BEND", reintegro_previsto=0), r)

    def test_wulf_descuento(self):
        r = self.resultado("WULF-JUSTIFIED")
        self.assertEqual(r["bruto"], 5118.75)
        self.assertEqual(r["descuento"], 131.25)

    def test_riot_vias_separadas(self):
        r = self.resultado("RIOT-CORSICANA")
        self.assertEqual(r["obra"], 1820)
        self.assertEqual(r["base"], 5460)
        self.assertEqual([a for _, _, a in r["alternativas"]], [1092, 819, 546])
        for _, deuda, aporte in r["alternativas"]:
            self.assertEqual(deuda + aporte, r["base"])
        self.assertEqual(self.resultado("RIOT-ROCKDALE-AMD"), {"base": 169})

    def test_importes_y_tasas(self):
        for tasa in (0, 101, True, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                self.resultado("WULF-JUSTIFIED", precio_pct=tasa)
        with self.assertRaises(ValueError):
            self.resultado("RIOT-CORSICANA", ltc_pct=[80, 80])

    def test_fuentes_y_cobertura(self):
        self.datos["IREN-HORIZON"]["fuentes"] = self.datos["WULF-JUSTIFIED"]["fuentes"]
        with self.assertRaises(ValueError):
            informe(self.datos, self.captura)
        del self.datos["IREN-HORIZON"]
        with self.assertRaises(ValueError):
            informe(self.datos, self.captura)
