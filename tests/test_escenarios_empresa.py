import unittest

from herramientas.escenarios_empresa import CAPTURA, DATOS, RAIZ, escenarios, informe, leer
from herramientas.expectativas import base, calcular, conciliar


class EscenariosEmpresa(unittest.TestCase):
    def setUp(self):
        self.datos = leer(CAPTURA)
        self.perfiles = leer(DATOS)

    def casos(self, tk):
        return escenarios(tk, self.datos["empresas"][tk], self.datos["fecha"], self.perfiles[tk])[2]

    def test_informe_reproducible(self):
        ruta = RAIZ / "informes/ESCENARIOS_EMPRESA.md"
        self.assertEqual(informe(self.datos, self.perfiles) + "\n", ruta.read_text(encoding="utf-8"))

    def test_comun_y_sensibilidades(self):
        for tk, fila in self.datos["empresas"].items():
            capital, _ = conciliar(tk, fila, self.datos["fecha"])
            comun, bajo, medio, alto, mas, menor, mayor = self.casos(tk)
            self.assertEqual(comun[-1], calcular(capital, base(fila)))
            for caso in (bajo, alto):
                self.assertEqual(caso[-1]["beneficio"], medio[-1]["beneficio"])
            self.assertGreater(bajo[-1]["ventas"], medio[-1]["ventas"])
            self.assertGreater(medio[-1]["ventas"], alto[-1]["ventas"])
            for caso in (menor, mayor):
                self.assertAlmostEqual(caso[-1]["ventas"] / medio[-1]["ventas"], 20 / caso[2])
            self.assertAlmostEqual(mas[-1]["ventas"] / medio[-1]["ventas"], 1 + mas[3])

    def test_warrants_sin_repetir_emitidas(self):
        self.assertAlmostEqual(self.casos("WOLF")[4][3], 2883398 / 59303177)
        self.assertAlmostEqual(self.casos("ELVA")[4][3], 13880345 / 50235896)

    def test_iren_solo_fraccion_del_objetivo(self):
        self.assertAlmostEqual(self.casos("IREN")[4][3], 600e6 / 12.63 / 424357381)

    def test_perfiles_invalidos(self):
        for cambio in (dict(margenes_pct=[0, 5, 10]), dict(margenes_pct=[5, 4, 10]),
                       dict(referencia_m=float("inf")), dict(warrants=1), dict(fuente="")):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                self.perfiles = leer(DATOS)
                self.perfiles["IREN"].update(cambio)
                self.casos("IREN")

    def test_cobertura(self):
        del self.perfiles["ELVA"]
        with self.assertRaises(ValueError):
            informe(self.datos, self.perfiles)
