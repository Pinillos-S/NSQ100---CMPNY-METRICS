import unittest
from unittest.mock import patch

from herramientas.expectativas import RAIZ
from herramientas.viabilidad_crecimiento import comparacion, informe, trayectoria


class Viabilidad(unittest.TestCase):
    def test_trayectoria_compuesta(self):
        camino = trayectoria(100, 3200)
        for i in range(1, 6):
            self.assertAlmostEqual(camino[i], 100 * 2**i)

    def test_dominio(self):
        for valor in (0, -1, True, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                trayectoria(100, valor)

    def test_sin_ventas_atribuibles(self):
        for pid in ("WOLF-MICRON", "ELVA-INFINITY", "KRMN-THAAD", "RIOT-ROCKDALE-AMD"):
            self.assertIsNone(comparacion(pid, {}, {"anual": 500}, {5: 600}, 700))

    def test_medias_y_plena_entrega_no_reducen_meta(self):
        for pid in ("HUT-RIVER-BEND", "IREN-HORIZON", "RIOT-CORSICANA"):
            resultado = comparacion(pid, {}, {"anual": 50, "media_contrato": 50}, {5: 100}, 125)
            self.assertEqual(resultado[2:], (0.5, 0.4, None))

    def test_resto_solo_con_proyeccion_fechada(self):
        resultado = comparacion("WULF-JUSTIFIED", {"renta_2031_m": 776}, {}, {5: 6400}, 7000)
        self.assertEqual(resultado[-1], 5624)

    def test_no_desplazar_proyecciones(self):
        with patch("herramientas.viabilidad_crecimiento.leer", return_value={"fecha": "2028-01-01"}):
            with self.assertRaises(ValueError):
                informe()

    def test_reproducible_y_retraso(self):
        publicado = (RAIZ / "informes/VIABILIDAD_CRECIMIENTO.md").read_text(encoding="utf-8")
        self.assertEqual(informe() + "\n", publicado)
        self.assertIn("| 84,1 % | 114,4 % |", publicado)
        self.assertIn("| 2031 | 6.421,9 | 776,0 | 5.645,9 |", publicado)
