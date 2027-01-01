import unittest

from herramientas.riot_sotp import (
    RAIZ, alquiler, continuidad, entradas, informe, infra, precio, valorar,
)


class SumaPartes(unittest.TestCase):
    def setUp(self):
        self.p = entradas()
        self.s = self.p["escenarios"]["Central"]
        self.c = valorar(self.p, self.s)

    def test_informe(self):
        ruta = RAIZ / "informes/RIOT_SOTP.md"
        self.assertEqual(informe(self.p) + "\n", ruta.read_text(encoding="utf-8"))

    def test_deuda_y_conversion_mutuamente_excluyentes(self):
        p, c = self.p, self.c
        self.assertAlmostEqual(c["accion"]*p["acciones"], sum(c["partes"].values()))
        self.assertAlmostEqual(c["convertido"]*(p["acciones"]+39.988127), c["patrimonio"]+594.383)
        self.assertAlmostEqual(c["partes"]["Principal de deuda"], -674.512)

    def test_no_se_suma_caja_restringida_ni_limite_puente(self):
        p = self.p | {"restringida": 0, "puente_dispuesto_m": 0}
        self.assertEqual(valorar(p,self.s), self.c)
        self.assertEqual(self.c["partes"]["Caja no restringida"], 669.052)

    def test_corsicana_sin_deuda_y_capex_una_vez(self):
        r = valorar(self.p, self.s | {"recorte": 0})
        base = infra.simular(self.p["proyectos"], ltc=0)
        self.assertAlmostEqual(r["partes"]["Corsicana"], base["van"])
        self.assertAlmostEqual(self.c["coste"], r["coste"])

    def test_preserva_contrato_sin_descuento(self):
        self.assertAlmostEqual(alquiler(383.5,20,18,0), 383.5*20)
        self.assertLess(alquiler(50,10,5,.1), alquiler(50,10,0,.1))

    def test_precio_inverso(self):
        c = self.c
        self.assertAlmostEqual(c["patrimonio"]-c["partes"]["Corsicana"]+c["requerido"], c["mercado"])
        cero = valorar(self.p, self.s | {"recorte": 0})["patrimonio"]
        uno = valorar(self.p, self.s | {"recorte": 1})["patrimonio"]
        self.assertAlmostEqual(cero + (uno-cero)*c["recorte_limite"], c["mercado"])

    def test_continuidad_y_costes(self):
        p, s = self.p, self.s
        self.assertAlmostEqual(continuidad(p,s,0,0), self.c["accion"])
        self.assertGreater(continuidad(p,s,.5,.5), continuidad(p,s,.5,0))
        self.assertEqual(precio(-1), "sin cobertura")

    def test_dominio(self):
        for cambios in [dict(descuento=float("nan")), dict(recorte=1.1),
                        dict(pendiente_amd=-1), dict(retencion_ing=True)]:
            with self.assertRaises(ValueError):
                valorar(self.p, self.s | cambios)
        with self.assertRaises(ValueError):
            valorar(self.p | dict(acciones=0),self.s)
        with self.assertRaises(ValueError):
            continuidad(self.p, self.s, .5, 2)
