import unittest
from herramientas import auditoria_apex as a


class Apex(unittest.TestCase):
    def setUp(self):
        self.d = a.leer(a.DATOS)

    def test_control_y_participacion(self):
        s, dias = a.conciliar(self.d)
        self.assertAlmostEqual(s["indirecta"], .2703)
        self.assertAlmostEqual(s["votos"], .88)
        self.assertEqual(dias, 9)
        for resultado in (-10, 0, 10):
            r = a.reparto(resultado, s)
            self.assertAlmostEqual(sum(r.values()), resultado)
            self.assertAlmostEqual(r["indirecta"], resultado*.2703)

    def test_no_asigna_pedidos(self):
        for campo in ("parte_apex_usd", "total_grupo_usd", "cobros_clientes_apex_usd"):
            d = a.leer(a.DATOS)
            d["pedidos"][campo] = 0
            with self.assertRaises(ValueError):
                a.informe(d)

    def test_conciliacion_de_capital(self):
        self.d["junio"]["aportado_usd"] = self.d["junio"]["inversion_contable_usd"]
        with self.assertRaises(ValueError):
            a.conciliar(self.d)

    def test_anticipos_y_votos(self):
        self.d["junio"]["anticipo_apex_usd"] = 23000000
        with self.assertRaises(ValueError):
            a.conciliar(self.d)
        with self.assertRaises(ValueError):
            a.estructura(dict(self.d["estructura"], socio_pacto_pct=52))

    def test_orden_temporal(self):
        self.d["estructura"]["control"] = "2026-10-25"
        with self.assertRaises(ValueError):
            a.conciliar(self.d)

    def test_informe(self):
        texto = a.informe(self.d)
        self.assertIn("98,54 %", texto)
        self.assertIn("11,09 veces", texto)
        self.assertEqual(texto, a.SALIDA.read_text(encoding="utf-8"))
