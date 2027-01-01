import unittest
from herramientas import ocho_proveedores as op


class OchoProveedores(unittest.TestCase):
    def setUp(self):
        self.d = op.leer(op.DATOS)
        self.c = op.leer(op.CATALOGO)
        self.f = op.comparar(self.d, self.c)

    def test_inversion_por_accion(self):
        for tk, r in self.f.items():
            ventas = r["dilucion"]["ventas"]
            self.assertAlmostEqual(ventas*.10*20/(1.05**5), r["cap"]*1.10**5)
            self.assertAlmostEqual(r["central"]["ventas"],
                                   self.d["empresas"][tk]["ventas"]*(1+r["central"]["crecimiento"])**5)

    def test_orden_de_sensibilidades(self):
        for r in self.f.values():
            tasas = [r[k]["crecimiento"] for k in ("favorable", "central", "dilucion", "exigente")]
            self.assertTrue(all(a < b for a, b in zip(tasas, tasas[1:])))

    def test_contraste_de_acciones(self):
        self.assertAlmostEqual(self.f["AAOI"]["cap"], 95.570279*29.13)
        self.assertGreater(self.f["SUPX"]["cap"], self.f["SUPX"]["original"])
        self.assertLess(self.f["TSSI"]["central"]["crecimiento"], 0)

    def test_fechas(self):
        for campo in ("fecha_acciones", "fin"):
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                d = op.leer(op.DATOS)
                d["empresas"]["SUPX"][campo] = "2027-01-03"
                op.comparar(d, self.c)

    def test_cobertura(self):
        del self.d["empresas"]["TGEN"]
        with self.assertRaises(ValueError):
            op.comparar(self.d, self.c)

    def test_informe(self):
        self.assertEqual(op.informe(self.d, self.c), op.SALIDA.read_text(encoding="utf-8"))
