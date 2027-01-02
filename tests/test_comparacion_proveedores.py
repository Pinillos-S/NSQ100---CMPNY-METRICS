import unittest
from herramientas import comparacion_proveedores as c


class Comparacion(unittest.TestCase):
    def setUp(self):
        self.d = c.leer(c.liq.DATOS)
        self.m = c.leer(c.ep.ocho.DATOS)
        self.e = c.leer(c.ep.DATOS)
        self.a = c.leer(c.RAIZ/"datos/aaoi_2027-01-01.json")
        self.t = c.leer(c.RAIZ/"datos/tssi_2027-01-01.json")
        self.matriz = c.comparar(self.d, self.m, self.e)

    def test_empates_y_precision(self):
        self.assertEqual(c.puestos(dict(a=2, b=2, c=1.99999)), dict(a=1, b=1, c=3))
        with self.assertRaises(ValueError):
            c.puestos(dict(a=float("nan")))

    def test_cobertura(self):
        self.assertEqual(len(self.matriz), 9)
        for grupo in self.matriz.values():
            self.assertEqual(set(grupo), set(c.ep.ocho.ORDEN))
            self.assertEqual(grupo["TSSI"]["puesto_central"], 1)
            self.assertIsNone(grupo["SUPX"]["adverso"])

    def test_cambio_de_orden(self):
        ref = self.matriz[c.REF]
        self.assertEqual(ref["AAOI"]["puesto_original"], 2)
        self.assertEqual(ref["AAOI"]["puesto_central"], 4)
        self.assertEqual(ref["SUPX"]["puesto_favorable"], 1)
        self.assertEqual(ref["SUPX"]["puesto_central"], 7)

    def test_conciliacion_independiente(self):
        casos = c.ep.calcular(self.e, self.m)
        for (_, desc), grupo in self.matriz.items():
            for t, fila in grupo.items():
                x = self.m["empresas"][t]
                base = casos[t][1]
                acciones = x["acciones"]/1e6 + fila["falta"]/x["precio"]/(1-desc/100)
                futuro = base["beneficio"]*self.e["empresas"][t]["casos"][1][4]/max(acciones, base["acciones"])
                self.assertAlmostEqual((1+fila["central"]/100)**5*x["precio"], futuro)

    def test_limite_capital(self):
        for grupo in self.matriz.values():
            self.assertGreater(grupo["AAOI"]["nuevas"]*1e6, self.a["capital"]["disponibles"])
        self.a["capital"]["circulacion"] += 1
        with self.assertRaises(ValueError):
            c.informe(self.d, self.m, self.e, self.a, self.t)

    def test_corte(self):
        self.e["corte"] = "2027-01-03"
        with self.assertRaises(ValueError):
            c.comparar(self.d, self.m, self.e)

    def test_informe(self):
        self.assertEqual(c.informe(self.d, self.m, self.e, self.a, self.t),
                         c.SALIDA.read_text(encoding="utf-8"))
