import unittest
from herramientas import auditoria_supx as a


class SuperX(unittest.TestCase):
    def setUp(self):
        self.x = a.leer(a.DATOS)
        self.m = self.x["mercuria"]

    def test_pedido_unico(self):
        w = self.x["woodman"]
        anticipo, resto = a.pagos(w)
        self.assertAlmostEqual(anticipo, 7.76)
        self.assertAlmostEqual(resto, 31.04)
        self.assertIsNone(w["saldo_cobrado_m"])
        ficha = a.leer(a.RAIZ/"datos/proveedores_emergentes.json")["empresas"]["SUPX"]
        self.assertEqual(ficha["pedido_m"], w["pedido_m"])
        with self.assertRaises(ValueError):
            a.pagos(dict(w, anticipo_pct=120))

    def test_actualizacion_exige_nuevo_corte(self):
        self.x["woodman"]["ventas_reconocidas_m"] = 0
        with self.assertRaises(ValueError):
            a.informe(self.x)

    def test_reembolso_no_genera_warrants(self):
        x = a.financiacion(self.m)
        self.assertEqual(x["nuevas"], 0)
        self.assertAlmostEqual(x["pago"], 26.895*1.0622163)
        with self.assertRaises(ValueError):
            a.financiacion(self.m, ejercer=True)

    def test_conversion_y_ejercicio(self):
        c = a.financiacion(self.m, convertir=True, dias=180)
        self.assertEqual(c["nuevas"], 3300000)
        self.assertAlmostEqual(c["pago"], 26.895*.0622163*180/365)
        self.assertEqual(c["entrada"], 0)
        x = a.financiacion(self.m, convertir=True, ejercer=True)
        self.assertAlmostEqual(x["entrada"], 8.965)
        self.assertAlmostEqual(x["dilucion"], 100*4400000/50638011)
        with self.assertRaises(ValueError):
            a.financiacion(dict(self.m, acciones_conversion=4400000))

    def test_corte(self):
        texto = a.informe(self.x)
        self.assertIn("-2,48", texto)
        self.assertEqual(texto, a.SALIDA.read_text(encoding="utf-8"))
