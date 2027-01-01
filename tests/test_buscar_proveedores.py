import unittest
from herramientas import buscar_proveedores as b
from herramientas import narrativas as r


class Proveedores(unittest.TestCase):
    def setUp(self):
        self.datos = b.leer(b.DATOS)

    def test_tamano_y_registro(self):
        self.assertEqual(set(b.filtrar(self.datos, set(), 150)), {"TGEN", "TSSI"})
        self.assertEqual(set(b.filtrar(self.datos, {"TGEN"}, 147.73)), {"TSSI"})
        for limite in [0, -1, float("nan")]:
            with self.assertRaises(ValueError):
                b.filtrar(self.datos, set(), limite)

    def test_capitalizacion_ausente_o_fuera_del_corte(self):
        for cap, fecha in [(None,"2026-12-31"), (25,"2026-11-01"), (35,"2027-01-02")]:
            self.datos["empresas"]["SUPX"].update(capital_m=cap, fecha_cap=fecha)
            self.assertNotIn("SUPX", b.filtrar(self.datos, set()))

    def test_sin_atribuir_pedidos_agregados(self):
        filas = b.filtrar(self.datos, set())
        self.assertIsNone(filas["TGEN"]["sobre_cap"])
        self.assertIsNone(filas["TSSI"]["sobre_ventas"])
        self.assertAlmostEqual(filas["SUPX"]["sobre_ventas"], 190.75, places=2)

    def test_terceros(self):
        url = "https://www.sec.gov/Archives/edgar/data/123/000000012326000001/"
        dato = dict(estado="por_verificar", formulario="8-K", cik="0000123", emisor="Demo",
                    ancla="Acme", url=url+"a.htm", fecha_documento="2026-12-29")
        datos = [dato, dict(dato,url=url+"b.htm"),dict(dato,cik="99", ancla="Otra")]
        self.assertEqual(len(b.terceros(datos, [], {})), 1)
        self.assertFalse(b.terceros(datos, [{"cik_o_slug":"123","ticker":"ABC"}], {}))

    def test_prensa_y_ausencias(self):
        grupo = {r.normal(t):dict(titulo=t,enlace="https://news.google.com/articles/test")
                 for t in ["Delta wins transformer contract", "TSS Inc wins order", "Market update"]}
        x = r.descubrir_proveedores(grupo, {"A":grupo, "B":grupo}, {}, [], self.datos, [])
        self.assertEqual(len(x["pistas"]), 1)
        self.assertEqual(x["pistas"][0]["posible_emisor"], "Delta")
        self.assertEqual(x["menciones"]["TSSI"], {"general":1,"trends":None})
        self.assertIn("Trends s/d", " ".join(r.panel_proveedores(x)))

    def test_cambio_de_simbolo(self):
        activos = b.registrados([{"ticker":"OTRO","cik_o_slug":"0001320760"}], self.datos)
        self.assertNotIn("TSSI", b.filtrar(self.datos, activos))

    def test_pedido_centro_datos_separado_del_gas(self):
        filas = b.filtrar(self.datos, set())
        self.assertAlmostEqual(filas["POWL"]["sobre_ventas"], 6.77, places=2)
        self.assertAlmostEqual(filas["POWL"]["sobre_cap"], 1.52, places=2)
        for simbolo in ("AAOI", "AAON", "EOSE", "NVTS"):
            self.assertIsNone(filas[simbolo]["pedido_m"])
            self.assertIsNone(filas[simbolo]["sobre_ventas"])

    def test_proveedores_en_radar_por_nombre_y_simbolo(self):
        titulares = ["Powell Industries wins contract", "Applied Optoelectronics",
                     "AAON results", "Eos Energy Enterprises wins order", "NVTS",
                     "Powell speaks", "NVIDIA and Microchip", "Google data center"]
        grupo = {r.normal(t): {} for t in titulares}
        radar = r.descubrir_proveedores(grupo, {}, {}, [], self.datos, [])
        for tk in ("POWL", "AAOI", "AAON", "EOSE", "NVTS"):
            self.assertEqual(radar["menciones"][tk], {"general": 1, "trends": None})

    def test_identidad_y_fuentes(self):
        empresas = self.datos["empresas"]
        self.assertEqual(len({x["cik"].lstrip("0") for x in empresas.values()}), len(empresas))
        for tk in ("POWL", "AAOI", "AAON", "EOSE", "NVTS"):
            x = empresas[tk]
            for campo in ("documento", "resultados"):
                self.assertIn("/edgar/data/" + x["cik"] + "/", x[campo])

    def test_precision_caja_y_fuente_unica(self):
        salida = b.informe(self.datos, set())
        self.assertIn("| 0,013 |", salida)
        self.assertEqual(salida.count(self.datos["empresas"]["AAON"]["documento"]), 1)
