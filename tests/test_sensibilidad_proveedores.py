import unittest

from herramientas import sensibilidad_proveedores as s


class Sensibilidad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = s.leer(s.ep.DATOS)
        cls.m = s.leer(s.ep.ocho.DATOS)
        cls.base = s.ep.bases(cls.d, cls.m)
        cls.tasa = cls.d["descuento_pct"]
        cls.original = s.ep.calcular(cls.d, cls.m)

    def resultados(self):
        for t in s.ep.ocho.ORDEN:
            x = self.m["empresas"][t]
            casos = self.d["empresas"][t]["casos"]
            u, tablas = s.analizar(x, self.base[t], casos, self.tasa)
            yield t, x, casos[1], u, tablas

    def test_inversion_recupera_cierre(self):
        for t, x, central, u, _ in self.resultados():
            for i, clave in [(2, "crecimiento"), (3, "margen"), (4, "per"), (0, "ventas")]:
                with self.subTest(t=t, clave=clave):
                    caso = list(central)
                    if i == 0:
                        factor = u[clave] / self.original[t][1]["inicio"]
                        caso[:2] = [a*factor for a in caso[:2]]
                    else:
                        caso[i] = u[clave]
                    r = s.ep.valorar(x, self.base[t], caso, self.tasa)
                    self.assertAlmostEqual(r["valor"], x["precio"])

    def test_extremos_y_cobertura(self):
        for t, _, _, _, tablas in self.resultados():
            self.assertEqual(sum(map(len, tablas.values())), 48)
            self.assertEqual(tablas[20][""], self.original[t][1]["valor"])
            self.assertEqual(tablas[25]["VGMD"], self.original[t][2]["valor"])

    def test_no_descarta_rutas_independientes(self):
        self.assertEqual(s.minimos({"": 0, "G": 1, "VM": 2, "VG": 2}, 1), ["G", "VM"])

    def test_central_y_ninguna(self):
        self.assertEqual(s.minimos({"": 1, "G": 2}, 1), [""])
        self.assertEqual(s.minimos({"": 1, "G": 2}, 3), [])

    def test_tssi_y_powl(self):
        datos = {t: (x["precio"], tablas) for t, x, _, _, tablas in self.resultados()}
        precio, tablas = datos["TSSI"]
        self.assertEqual(s.minimos(tablas[15], precio), ["G", "M"])
        precio, tablas = datos["POWL"]
        self.assertEqual(s.minimos(tablas[20], precio), ["VG", "GM"])

    def test_reproduccion(self):
        fichas = s.leer(s.cruce.DATOS)["empresas"]
        self.assertEqual(s.informe(self.d, self.m, fichas), s.SALIDA.read_text(encoding="utf-8"))
