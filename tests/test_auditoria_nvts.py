import unittest
from herramientas import auditoria_nvts as nv


class Navitas(unittest.TestCase):
    def setUp(self):
        self.d = nv.leer(nv.DATOS)

    def test_sin_doble_anticipo(self):
        r = nv.conciliar(self.d)
        self.assertEqual((r["inicial_nuevo"], r["pendiente"]), (20000, 75000))
        self.d["xfab"]["primer_tramo"] += 5000
        with self.assertRaises(ValueError):
            nv.conciliar(self.d)

    def test_capacidad_ociosa_no_compensa(self):
        self.d["xfab"]["tope_ocioso_anual"] = 0
        self.assertAlmostEqual(nv.conciliar(self.d)["base"], 100000 / 0.30)

    def test_caja_y_emisiones(self):
        self.assertEqual(nv.conciliar(self.d)["atm"], 373103)
        self.d["caja"]["financiacion"] += 373103
        with self.assertRaises(ValueError):
            nv.conciliar(self.d)

    def test_claros_sin_duplicar_acciones(self):
        r = nv.conciliar(self.d)
        self.assertEqual(r["otras"], 431889)
        self.assertAlmostEqual(r["dilucion"], 0.48, places=2)

    def test_sin_pedido_nvidia(self):
        ficha = nv.leer(nv.RAIZ / "datos/proveedores_emergentes.json")["empresas"]["NVTS"]
        self.assertIsNone(ficha["pedido_m"])
        self.assertEqual(ficha["cliente_pct"], self.d["nueve_meses"]["distribuidor_a_pct"])
        self.d["serie_nvidia"]["importe"] = 100000
        with self.assertRaises(ValueError):
            nv.conciliar(self.d)

    def test_informe(self):
        self.assertEqual(nv.informe(self.d), nv.SALIDA.read_text(encoding="utf-8"))
