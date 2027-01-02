import unittest
from herramientas import liquidez_proveedores as l


class Liquidez(unittest.TestCase):
    def setUp(self):
        self.d = l.leer(l.DATOS)
        self.m = l.leer(l.ep.ocho.DATOS)
        self.r = l.calcular(self.d, self.m)

    def test_pico_previo(self):
        self.assertEqual(l.brecha([3, -6, 1]), 6)
        self.assertEqual(l.brecha([2, 1]), 0)

    def test_conciliacion(self):
        for t, series in self.r.items():
            a, b = self.m["empresas"][t], self.d["empresas"][t]
            meses = 18 if t == "SUPX" else 15
            self.assertEqual(len(series[1]), meses)
            esperado = b["caja"] + a["libre"]*meses/12 - b["principal"] + sum(e[1] for e in b["eventos"])
            self.assertAlmostEqual(series[1][-1], esperado)
            self.assertEqual(sorted(map(l.brecha, series)), list(map(l.brecha, series)))

    def test_aaoi_no_duplica_atm(self):
        self.assertAlmostEqual(self.r["AAOI"][1][-1], 605.413 + 588 - 513.61 - 102.25 - 59.99 - 1300*1.25)

    def test_sin_duplicar_restringida_ni_credito(self):
        self.assertAlmostEqual(self.r["EOSE"][1][-1], 271.162 + 27 - 442.55*1.25)
        self.assertAlmostEqual(self.r["AAON"][1][-1], .013 - 34.38*1.25)

    def test_vencimiento_supx(self):
        serie = self.r["SUPX"][1]
        self.assertAlmostEqual(serie[11]-serie[12], 26.895*1.0622163 + 80.76/12)

    def test_dilucion(self):
        x = dict(precio=10, acciones=1000000)
        self.assertEqual(l.emision(x, 8, 20), (1, 50))
        self.assertEqual(l.emision(x, 0, 40), (0, 0))
        for n, d in [(-1, 1), (10, 100), (1, -3)]:
            with self.assertRaises(ValueError):
                l.emision(x, n, d)

    def test_evento_ya_incluido(self):
        self.d["empresas"]["EOSE"]["eventos"][0][0] = "2026-09"
        with self.assertRaises(ValueError):
            l.calcular(self.d, self.m)

    def test_reproduccion(self):
        self.assertEqual(l.informe(self.d, self.m), l.SALIDA.read_text(encoding="utf-8"))
