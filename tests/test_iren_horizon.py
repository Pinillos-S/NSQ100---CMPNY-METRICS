import unittest

from herramientas.iren_horizon import RAIZ, entradas, informe, modelo, renovacion


class Horizon(unittest.TestCase):
    def setUp(self):
        self.p = entradas()
        self.r = modelo(self.p)

    def test_reproducible(self):
        publicado = (RAIZ / "informes/IREN_HORIZON.md").read_text(encoding="utf-8")
        self.assertEqual(informe(self.p) + "\n", publicado)

    def test_anticipo_una_vez(self):
        filas = self.r["filas"]
        self.assertAlmostEqual(sum(f["cobro"] for f in filas) + self.p["anticipo"], 9700)
        self.assertAlmostEqual(filas[1]["cobro"], 1940)
        self.assertAlmostEqual(filas[2]["cobro"], 1940 - 1940/3)

    def test_inversion_y_amortizacion(self):
        r = self.r
        self.assertEqual(r["inversion"], 8800)
        self.assertEqual(r["deuda"], 3645)
        self.assertAlmostEqual(sum(f["principal"] for f in r["filas"]), r["deuda"])
        self.assertAlmostEqual(sum(f["caja"] + f["interes"] for f in r["filas"]) - r["aporte"], -555)

    def test_depreciacion_no_es_un_segundo_pago(self):
        corto = modelo(self.p | {"vida_gpu": 3})
        self.assertGreater(corto["depreciacion"], self.r["depreciacion"])
        self.assertEqual(corto["van"], self.r["van"])

    def test_carga_y_facturacion_independientes(self):
        r = modelo(self.p, carga=0.65)
        self.assertEqual(r["ingreso"], self.r["ingreso"])
        self.assertAlmostEqual(r["ebitda"]-self.r["ebitda"], self.r["energia"]-r["energia"])
        self.assertAlmostEqual(self.r["ebitda"], 1649)
        self.assertAlmostEqual(modelo(self.p, realizacion=.9)["ebitda"], 1455)

    def test_valor_final_y_renovacion(self):
        for tasa in (0, .1, .15):
            r = modelo(self.p, descuento=tasa)
            self.assertAlmostEqual(r["van"] + r["residual"]/(1+tasa)**5, 0)
            for parte in (0, .5, 1):
                venta = renovacion(self.p, r, parte)
                flujo = (venta-r["otros"]-r["energia"])/12
                van = r["van"] - parte*5800/(1+tasa)**5
                van += sum(flujo/(1+tasa)**(m/12) for m in range(61,121))
                self.assertAlmostEqual(van, 0)
        self.assertAlmostEqual(modelo(self.p, descuento=0)["van"], -555)

    def test_sin_efecto_de_deuda_en_van_del_proyecto(self):
        sin = modelo(self.p | {"bonos": 0, "prestamo": 0})
        self.assertEqual(sin["van"], self.r["van"])
        self.assertEqual(sum(f["interes"] for f in sin["filas"]), 0)

    def test_fuera_de_dominio(self):
        for caso in [dict(pue=.9), dict(carga=1.1), dict(tarifa=-1), dict(descuento=True),
                     dict(realizacion=0), dict(centro_mw=float("nan"))]:
            with self.assertRaises(ValueError):
                modelo(self.p, **caso)
        with self.assertRaises(ValueError):
            renovacion(self.p, self.r, 1.5)
