import unittest

from herramientas.riot_infraestructura import (
    RAIZ, anual, cuota, entradas, informe, simular, tasa_indiferencia,
)


class InfraestructuraRiot(unittest.TestCase):
    def setUp(self):
        self.p = entradas()
        self.a = simular(self.p)
        self.b = simular(self.p, via="creditos")

    def test_informe_reproducible(self):
        ruta = RAIZ / "informes/RIOT_INFRAESTRUCTURA.md"
        self.assertEqual(informe(self.p) + "\n", ruta.read_text(encoding="utf-8"))

    def test_alternativas_excluyentes(self):
        a, b = self.a["total"], self.b["total"]
        self.assertEqual(a["credito"], 0)
        self.assertAlmostEqual(a["modulos"], 3640)
        self.assertAlmostEqual(a["disposicion"], 4641)
        self.assertEqual(b["modulos"] + b["pago"] + b["disposicion"], 0)
        self.assertAlmostEqual(a["renta"], b["renta"])
        self.assertAlmostEqual(self.a["aporte"], 819)
        self.assertAlmostEqual(self.b["aporte"], 1820)

    def test_calendario(self):
        filas = self.a["filas"]
        self.assertEqual(len(filas), 200)
        self.assertEqual(filas[9]["renta"], 0)
        self.assertEqual(filas[10]["renta"], 52)
        self.assertAlmostEqual(filas[20]["renta"], 118.3)
        self.assertAlmostEqual(filas[22]["renta"], 118.3 + 52*.03)
        self.assertEqual(anual(self.a, 2027, "renta"), 156)
        self.assertEqual(anual(self.a, 2044, "renta"), 0)

    def test_demora(self):
        r = simular(self.p, demora=2)
        self.assertEqual(anual(r, 2027, "renta"), 52)
        self.assertLess(r["van"], self.a["van"])
        self.assertEqual(len(r["filas"]), len(self.a["filas"]))

    def test_amortizacion_completa(self):
        for via, tasa, campo in [("deuda", .08, "pago"), ("creditos", .12, "credito")]:
            saldo = 0
            for mes, f in enumerate(simular(self.p, via=via)["filas"]):
                saldo = saldo*(1+tasa/12) - f[campo]
                saldo += f["disposicion"] if via == "deuda" else {9: 1600, 13: 800, 19: 1240}.get(mes, 0)
            self.assertAlmostEqual(saldo, 0)
        self.assertAlmostEqual(simular(self.p, tasa=0)["total"]["pago"], 4641)

    def test_cruce(self):
        tasa = tasa_indiferencia(self.p)
        self.assertTrue(.10 < tasa < .12)
        self.assertAlmostEqual(simular(self.p, tasa=tasa)["van"], self.b["van"], places=6)

    def test_conservacion(self):
        for via in ("deuda", "creditos"):
            r = simular(self.p, via=via, descuento=0)
            self.assertAlmostEqual(r["van"], r["total"]["neto"]-r["aporte"])
        self.assertAlmostEqual(simular(self.p, sobrecoste=.20)["aporte"], 1183)

    def test_dominio(self):
        for cambios in [dict(tasa=-1), dict(ltc=1.1), dict(demora=3), dict(margen=float("nan")),
                        dict(via="ambas"), dict(descuento=True)]:
            with self.assertRaises(ValueError):
                simular(self.p, **cambios)
        with self.assertRaises(ValueError):
            cuota(100, 0.1, 0)
