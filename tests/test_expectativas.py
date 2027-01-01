import unittest
from datetime import date

from herramientas.expectativas import CAPTURA, RAIZ, base, calcular, informe, leer, validar
from herramientas.relaciones_ancla import seleccionar
from herramientas.hitos_ancla import PROYECTOS, coincide


class ExpectativasTests(unittest.TestCase):
    def setUp(self):
        self.datos = leer(CAPTURA)
        self.proyectos = leer(RAIZ/"datos/relaciones_ancla.json")

    def test_inversa(self):
        r = calcular(200, 100, retorno=0)
        self.assertAlmostEqual(r["beneficio"], 10)
        self.assertAlmostEqual(r["ventas"], 100)
        self.assertAlmostEqual(r["crecimiento"], 0)

    def test_dilucion_y_precio_por_accion(self):
        r = calcular(1000, 60, dilucion=.05)
        precio_relativo = r["ventas"]*.1*20/(1000*1.05**5)
        self.assertAlmostEqual(precio_relativo, 1.1**5)
        self.assertAlmostEqual(60*(1+r["crecimiento"])**5, r["ventas"])

    def test_sensibilidad(self):
        a = calcular(200, 100)
        self.assertLess(calcular(200, 100, per=25)["crecimiento"], a["crecimiento"])
        self.assertAlmostEqual(calcular(200, 100, margen=.2)["ventas"], a["ventas"]/2)
        self.assertLess(calcular(200, 100, margen=.2)["crecimiento"], 0)

    def test_dominio(self):
        for arg in [dict(anos=0),dict(margen=0),dict(margen=1.1),dict(retorno=-1),
                    dict(dilucion=-.1),dict(per=float("nan")),dict(per=0)]:
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                calcular(100, 50, **arg)

    def test_periodos(self):
        self.assertEqual(base(self.datos["empresas"]["ELVA"]), 70.5)
        self.assertEqual(base(self.datos["empresas"]["RIOT"]), 724)
        with self.assertRaises(ValueError):
            base(dict(self.datos["empresas"]["ELVA"], ventas_trimestre_m=10))

    def test_informe(self):
        texto = informe(self.datos, self.proyectos)
        self.assertEqual(texto+"\n", (RAIZ/"informes/EXPECTATIVAS.md").read_text(encoding="utf-8"))
        self.assertEqual(texto.split("## Sensibilidad")[0].count("| [RIOT]"), 1)
        self.assertEqual(texto.count("| [WOLF]"), 2)

    def test_sin_duplicar_ni_omitir(self):
        self.datos["excluidas"]["RIOT"] = "Prueba"
        with self.assertRaises(ValueError):
            validar(self.datos,self.proyectos)
        del self.datos["excluidas"]["RIOT"]
        del self.datos["empresas"]["RIOT"]
        with self.assertRaises(ValueError):
            validar(self.datos,self.proyectos)

    def test_beaver_valley(self):
        activos = leer(RAIZ/"datos/registro_clasificacion.json")["activos"]
        self.assertFalse(seleccionar(self.proyectos,activos,date(2026,12,31),"Vistra"))
        [p] = seleccionar(self.proyectos,activos,date(2027,1,1),"Vistra")
        self.assertEqual(p["id"], "XE-BEAVER-VALLEY")
        self.assertTrue(coincide(PROYECTOS[p["id"]][0], "Beaver Valley"))
        self.assertFalse(coincide(PROYECTOS[p["id"]][0], "Indiana"))
