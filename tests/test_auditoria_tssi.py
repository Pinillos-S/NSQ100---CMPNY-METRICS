import unittest

from herramientas.auditoria_tssi import DATOS, SALIDA, conciliar, informe, leer


class AuditoriaTSSI(unittest.TestCase):
    def setUp(self):
        self.d = leer(DATOS)

    def test_sensibilidad_sobre_bruto_del_segmento(self):
        r = conciliar(self.d)
        self.assertAlmostEqual(r["peso"], 67.77, places=2)
        self.assertAlmostEqual(r["umbral"], 19.81, places=2)
        self.assertEqual(dict(r["escenarios"])[20], -11)

    def test_evitar_doble_renta_y_costes_omitidos(self):
        for campo in ("renta", "depreciacion_directa", "coste_renta", "gastos_operativos"):
            with self.subTest(campo=campo):
                d = leer(DATOS)
                d["trimestre_2026_09"][campo] = 0
                with self.assertRaises(ValueError):
                    conciliar(d)

    def test_pagos_sin_compensar_rentas_ni_sumar_todo_berry_creek(self):
        r = conciliar(self.d)
        self.assertEqual(r["pagos"], 8108)
        self.assertEqual(r["meses"], 7)

    def test_nueva_tarifa_exige_revisar_conclusiones(self):
        self.d["georgetown"]["cuota_mensual"] = 100
        with self.assertRaises(ValueError):
            conciliar(self.d)

    def test_informe_reproducible(self):
        self.assertEqual(informe(self.d), SALIDA.read_text(encoding="utf-8"))
