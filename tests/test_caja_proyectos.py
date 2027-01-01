import unittest

from herramientas.caja_proyectos import (
    CAPTURA, DATOS, FINANCIACION, RAIZ, informe, leer, puente, tabla,
)


class CajaProyectos(unittest.TestCase):
    def setUp(self):
        self.datos = leer(DATOS)
        self.raylan = self.datos["WULF-JUSTIFIED"]
        self.hut = self.datos["HUT-RIVER-BEND"]

    def generar(self):
        return informe(self.datos, leer(CAPTURA), leer(FINANCIACION))

    def test_informe_reproducible(self):
        ruta = RAIZ / "informes/CAJA_PROYECTOS.md"
        self.assertEqual(self.generar() + "\n", ruta.read_text(encoding="utf-8"))

    def test_obra_y_cobertura_hut(self):
        self.assertEqual(puente(self.hut["anual"][0], False), (88, 88/51))
        self.assertEqual(sum(f["saldo"] for f in self.hut["anual"]), 424)
        self.hut["totales"]["saldo"] += 5
        with self.assertRaises(ValueError):
            self.generar()

    def test_cobertura_sin_recompra_y_sin_division_por_cero(self):
        self.assertEqual(puente(self.raylan["anual"][0], True), (33, None))
        self.assertEqual(puente(self.raylan["anual"][-1], True), (647, 647/479))

    def test_redondeos_por_etapa(self):
        f = self.raylan["anual"][2]
        self.assertEqual(puente(f, True)[0], 613)
        for campo in ("gastos", "mantenimiento", "antes_oferta", "oferta", "saldo", "final"):
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                puente(f | {campo: f[campo]+4}, True)

    def test_continuidad_y_periodos(self):
        self.raylan["anual"][2]["inicial"] += 1
        with self.assertRaises(ValueError):
            tabla(self.raylan, True)
        self.hut["anual"].pop()
        with self.assertRaises(ValueError):
            tabla(self.hut, False)

    def test_cupon_y_vencimiento(self):
        texto = self.generar()
        self.assertIn("85,5 M antes de recompras", texto)
        self.assertIn("4.726 M de principal", texto)
        self.assertIn("15 de diciembre de 2031", texto)

    def test_datos_invalidos(self):
        for x in (-1, float("nan"), True, float("inf")):
            with self.assertRaises(ValueError):
                puente(self.hut["anual"][0] | {"obra": x}, False)

    def test_fuentes_y_cobertura(self):
        self.hut["fuentes"] = self.raylan["fuentes"]
        with self.assertRaises(ValueError):
            self.generar()
        del self.datos["HUT-RIVER-BEND"]
        with self.assertRaises(ValueError):
            self.generar()
