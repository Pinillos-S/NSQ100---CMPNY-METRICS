import unittest

from herramientas.analisis_integrado import (
    CAPTURA, DATOS, ORDEN, RAIZ, caja_proyectos, escenarios_empresa,
    informe, leer, liquidez, sensibilidad,
)


class AnalisisIntegrado(unittest.TestCase):
    def setUp(self):
        self.captura = leer(CAPTURA)
        self.perfiles = leer(escenarios_empresa.DATOS)
        self.fichas = leer(DATOS)
        self.balances = leer(liquidez.DATOS)
        self.modelos = leer(caja_proyectos.DATOS)

    def generar(self):
        return informe(self.fichas, self.captura, self.perfiles, self.balances, self.modelos)

    def test_informe_reproducible(self):
        ruta = RAIZ / "informes/ANALISIS_INTEGRADO.md"
        self.assertEqual(self.generar() + "\n", ruta.read_text(encoding="utf-8"))

    def test_tension_aplica_una_sola_ampliacion(self):
        for tk in ORDEN:
            s = sensibilidad(tk, self.captura["empresas"][tk], self.captura["fecha"], self.perfiles[tk])
            with self.subTest(tk=tk):
                self.assertAlmostEqual(s["tension"]["ventas"]/s["medio"]["ventas"],
                                       (1+s["aumento"])*20/15)
                self.assertAlmostEqual(s["margen_25"]*s["base"]*1.25**5, s["medio"]["beneficio"])
                self.assertAlmostEqual(s["favorable"]["ventas"]*s["alto"]*25, s["cap"]*1.1**5)

    def test_iren_y_caja(self):
        texto = self.generar()
        self.assertIn("| 4.000 | 10,8 % | 12,0 % | 16,0 % |", texto)
        self.assertIn("quedarían -116 M", texto)
        self.assertIn("4.726 M de principal", texto)

    def test_incompatibilidades(self):
        for grupo in (self.fichas, self.perfiles, self.balances, self.captura["empresas"]):
            dato = grupo.pop("HUT")
            with self.assertRaises(ValueError):
                self.generar()
            grupo["HUT"] = dato
        self.captura["fecha"] = "2027-01-02"
        with self.assertRaises(ValueError):
            self.generar()

    def test_fuentes_y_tesis(self):
        self.fichas["ELVA"]["riesgo"] = " "
        with self.assertRaises(ValueError):
            self.generar()
        self.fichas = leer(DATOS)
        self.fichas["RIOT"]["fuentes"] = self.fichas["WULF"]["fuentes"]
        with self.assertRaises(ValueError):
            self.generar()
