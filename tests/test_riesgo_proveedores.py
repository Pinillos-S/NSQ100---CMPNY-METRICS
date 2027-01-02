import unittest
from herramientas import riesgo_proveedores as r


class Riesgo(unittest.TestCase):
    def test_sin_emision_doble(self):
        casos = [dict(futuro=12, acciones=120)]
        self.assertEqual(r.terminales(casos, 100, 20), (12,))
        self.assertEqual(r.terminales(casos, 100, 44), (10,))

    def test_recuperacion_nula(self):
        self.assertEqual(r.terminales([dict(futuro=None, acciones=2)], 1, 0), (0,))

    def test_fronteras(self):
        self.assertEqual(r.umbral((0, 5, 10), 4, 0), 0)
        self.assertEqual(r.umbral((0, 5, 10), 5, .5), .5)
        self.assertIsNone(r.umbral((0, 5, 10), 5.01, .5))

    def test_pesos(self):
        with self.assertRaises(ValueError):
            r.mezcla((1, 2, 3), 1, .6, .5)
        with self.assertRaises(ValueError):
            r.umbral((1, 2, 2), 1, .2)

    def test_inversion_todos(self):
        d, m, e = r.leer(r.l.DATOS), r.leer(r.ep.ocho.DATOS), r.leer(r.ep.DATOS)
        flujos = r.l.calcular(d, m)
        for t, casos in r.ep.calcular(e, m).items():
            x = m["empresas"][t]
            precio = x["precio"]
            for serie in flujos[t]:
                nuevas, _ = r.l.emision(x, r.l.brecha(serie), 20)
                v = r.terminales(casos, x["acciones"]/1e6, nuevas)
                for a in (0, .25, .5):
                    p = r.umbral(v, precio*1.1**5, a)
                    if p is None:
                        self.assertLess(r.mezcla(v, precio, a, 1-a)[1], 10)
                    elif p == 0:
                        self.assertGreaterEqual(r.mezcla(v, precio, a, 0)[1], 10)
                    else:
                        self.assertAlmostEqual(r.mezcla(v, precio, a, p)[1], 10)

    def test_reproduccion(self):
        self.assertEqual(r.informe(r.leer(r.l.DATOS), r.leer(r.ep.ocho.DATOS), r.leer(r.ep.DATOS)),
                         r.SALIDA.read_text(encoding="utf-8"))
