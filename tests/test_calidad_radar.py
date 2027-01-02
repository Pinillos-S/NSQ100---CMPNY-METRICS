"""Muestras sintéticas exclusivamente para comprobar el clasificador."""
import unittest
from datetime import date, timedelta
from herramientas import calidad_radar as c, cruce_proveedores as cruce, narrativas as radar


def muestra(a, b):
    dias = {}
    for i, n in enumerate(a+b):
        d = date(2027, 1, 1)+timedelta(days=i)
        dias[d] = dict(fecha=str(d), hora=f"{d}T12:00:00+00:00", version="base", total=100,
                       fuentes=["Negocios", "Tecnología"], temas={"IA": dict(n=n, medios=min(n, 2))})
    return dias


class Calidad(unittest.TestCase):
    def test_estados(self):
        for a, b, estado in [(0, 3, "emergente"), (3, 3, "persistente"),
                             (3, 0, "en descenso"), (1, 0, "sin continuidad")]:
            dias = muestra([a]*7, [b]*7)
            serie, _ = c.ventana(dias)
            self.assertEqual(c.semanal(serie, "IA")[-1], estado)
            self.assertIn(estado, " ".join(c.panel(dias)))
            self.assertEqual(cruce.cambio(dias, "IA"), b-a)

    def test_pico_aislado(self):
        dias = muestra([0]*7, [0]*6+[90])
        self.assertEqual(c.semanal(c.ventana(dias)[0], "IA")[-1], "sin continuidad")

    def test_divergencia(self):
        dias = muestra([90]+[0]*6, [2]*4+[0]*3)
        self.assertEqual(c.semanal(c.ventana(dias)[0], "IA")[-1], "señales mixtas")

    def test_intervalo_corto(self):
        dias = muestra([2]*7, [2]*7)
        hoy = dias[max(dias)]
        hoy["hora"] = hoy["fecha"]+"T01:00:00+00:00"
        self.assertEqual(len(c.ventana(dias)[0]), 1)
        self.assertIsNone(cruce.cambio(dias, "IA"))
        self.assertEqual(radar.trayectoria(hoy, list(dias.values()), "IA"), "base incompleta")

    def test_limites_horarios(self):
        dias = muestra([2]*7, [2]*7)
        hoy = dias[max(dias)]
        for hora, valido in [(5, False), (6, True), (18, True), (19, False)]:
            hoy["hora"] = f"{hoy['fecha']}T{hora:02}:00:00+00:00"
            self.assertEqual(len(c.ventana(dias)[0]) == 14, valido)

    def test_fecha_invalida(self):
        for valor in [None, "2027-01-14T12:00:00", "2027-01-13T23:00:00Z", "error"]:
            dias = muestra([2]*7, [2]*7)
            dias[max(dias)]["hora"] = valor
            self.assertFalse(c.ventana(dias)[0])

    def test_sin_medios(self):
        dias = muestra([2]*7, [2]*7)
        dias[max(dias)]["temas"]["IA"]["medios"] = 3
        self.assertIsNone(c.semanal(c.ventana(dias)[0], "IA"))
