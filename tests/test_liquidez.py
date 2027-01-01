import unittest

from herramientas.liquidez import CAPTURA, DATOS, RAIZ, calcular, emision, informe, leer


class Liquidez(unittest.TestCase):
    def setUp(self):
        self.datos = leer(DATOS)
        self.captura = leer(CAPTURA)

    def test_informe_reproducible(self):
        ruta = RAIZ / "informes/LIQUIDEZ.md"
        self.assertEqual(informe(self.datos, self.captura) + "\n", ruta.read_text(encoding="utf-8"))

    def test_elva_incluye_depositos_una_vez(self):
        r = calcular(self.datos["ELVA"])
        self.assertAlmostEqual(r["inversion"], 24.525)
        self.assertAlmostEqual(r["brecha"], 36.783)
        self.assertAlmostEqual(r["operacion"], 8.736*12/20.994)

    def test_sin_uso_de_restringida_ni_doble_conteo_deuda(self):
        f = self.datos["HUT"]
        self.assertEqual(calcular(f), calcular(dict(f, restringida=0, deuda_cp=0)))
        self.assertAlmostEqual(calcular(f)["total"], 156.865*9/(1092.208+5.031))

    def test_periodos(self):
        for tk in self.datos:
            f = self.datos[tk]
            r = calcular(f)
            self.assertLessEqual(r["mitad"], r["brecha"])
            if r["total"] is not None:
                self.assertEqual(r["total"] < 12, r["brecha"] > 0)
        self.assertEqual(calcular(self.datos["IREN"])["brecha"], 13658)
        self.assertIsNone(calcular(self.datos["IREN"])["operacion"])

    def test_sin_consumo(self):
        r = calcular(dict(self.datos["RIOT"], flujo=1, equipo=1, depositos=0))
        self.assertIsNone(r["total"])
        self.assertEqual(r["brecha"], 0)

    def test_dilucion_sobre_total_posterior(self):
        self.assertEqual(emision(400, 10, 30000000), (10, 0.25))
        self.assertEqual(emision(0, 10, 30000000), (0, 0))
        for x in (0, -1, True, float("nan")):
            with self.assertRaises(ValueError):
                emision(400, x, 30000000)

    def test_importes_invalidos(self):
        for cambios in (dict(meses=0), dict(caja=-1), dict(flujo=float("inf")),
                        dict(equipo=None), dict(depositos=True), dict(restringida=-5)):
            with self.assertRaises(ValueError):
                calcular(dict(self.datos["WOLF"], **cambios))

    def test_fuente_de_otro_emisor_y_cobertura(self):
        self.datos["KRMN"]["fuentes"] = self.datos["ELVA"]["fuentes"]
        with self.assertRaises(ValueError):
            informe(self.datos, self.captura)
        del self.datos["KRMN"]
        with self.assertRaises(ValueError):
            informe(self.datos, self.captura)
