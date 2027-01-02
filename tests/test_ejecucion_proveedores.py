import unittest

from herramientas import ejecucion_proveedores as e


class Ejecucion(unittest.TestCase):
    def setUp(self):
        self.d = e.leer(e.DATOS)

    def test_inclusivo(self):
        for v in [10, 15, 20]:
            self.assertEqual(e.contraste(10, 20, v), ("dentro", 0))
        self.assertEqual(e.contraste(10, None, 12), ("alcanza el mínimo", 2))

    def test_miles_sin_redondear(self):
        estado, delta = e.contraste(9.5, 10.5, 10.529)
        self.assertEqual(estado, "superior")
        self.assertAlmostEqual(delta, 0.029)

    def test_suelo_revisado(self):
        eos = self.d["anuales"]["EOSE"]
        for a, b, _ in eos["guias"]:
            self.assertAlmostEqual(e.contraste(a, b, eos["real"])[1], -35.8)

    def test_rangos_invalidos(self):
        for fila in [(2, 1, 1), (0, 1, float("nan")), (0, float("inf"), 1)]:
            with self.assertRaises(ValueError):
                e.contraste(*fila)

    def test_sin_duplicados(self):
        self.d["trimestres"]["AAOI"][1]["periodo"] = 1
        with self.assertRaises(ValueError):
            e.trimestres(self.d)

    def test_prevision_tardia(self):
        self.d["trimestres"]["NVTS"][0]["fecha_guia"] = "2026-04-01"
        with self.assertRaises(ValueError):
            e.trimestres(self.d)

    def test_fuentes_y_reproduccion(self):
        salida = e.informe(self.d, e.leer(e.ep.ocho.DATOS), e.leer(e.ep.DATOS))
        self.assertEqual(salida, e.SALIDA.read_text(encoding="utf-8"))
        for url in self.d["fuentes"].values():
            self.assertTrue(url.startswith("https://"))
            self.assertIn(url, salida)
        for t in e.ep.ocho.ORDEN:
            self.assertIn(f"[{t}](AUDITORIA_", salida)
