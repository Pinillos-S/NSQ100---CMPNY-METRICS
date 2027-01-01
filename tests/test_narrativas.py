import unittest
from datetime import datetime, timezone
from email.utils import format_datetime
from unittest.mock import patch
from herramientas import narrativas as r

AHORA = datetime(2027, 1, 10, 12, tzinfo=timezone.utc)
CFG = r.leer(r.CONFIG)
REL = r.leer(r.RAIZ/"datos/relaciones_ancla.json")
MAPA = r.proyectos(CFG, REL)
IA = "Infraestructura de IA"


def rss(*entradas):
    return '<rss xmlns:ht="test"><channel>' + "".join(
        f"<item><title>{titulo}</title><source>{medio}</source>"
        f"<pubDate>{format_datetime(AHORA-r.DIA*dias)}</pubDate>"
        "<ht:approx_traffic>20K+</ht:approx_traffic><link>https://example.com</link></item>"
        for titulo, medio, dias in entradas) + "</channel></rss>"


def filas(*titulos, trends=False):
    return r.parsear(rss(*[(t, str(i), 0) for i,t in enumerate(titulos)]), trends, AHORA)


class Radar(unittest.TestCase):
    def test_piloto(self):
        self.assertEqual({x["id"] for x in REL}, {p for t in CFG["temas"].values() for p in t["proyectos"]})
        self.assertEqual(set(CFG["empresas"]), set().union(*MAPA.values()))

    def test_fechas_y_duplicados(self):
        datos = r.parsear(rss(("AI Cloud - ABC","ABC",0), ("AI cloud","X",0),
                              ("old","Z",1), ("future","Z",-1)),False,AHORA)
        self.assertEqual(list(datos), ["ai cloud"])
        self.assertEqual(datos["ai cloud"]["enlace"], "")
        self.assertEqual(filas("AI cloud",trends=True)["ai cloud"]["volumen"], "20K+")

    def test_descubrimiento(self):
        datos = {"Negocios": filas("Fusion energy breakthrough", "Fusion energy funding"),
                 "Tecnología": filas("Fusion energy funding"), "Trends": filas("quantum optics",trends=True)}
        x = r.muestra(AHORA, datos, CFG)
        self.assertEqual(x["total"], 2)
        self.assertEqual(x["frases"]["fusion energy"], 2)
        self.assertIn("quantum optics", r.informe(AHORA, datos, {}, CFG, MAPA, [], None, {}))

    def test_comparables(self):
        noticias = {"Negocios": filas("AI cloud", "Other")}
        hoy = r.muestra(AHORA, noticias, CFG)
        anteriores = [r.muestra(AHORA-i*r.DIA, {"Negocios": filas("Other")}, CFG) for i in (1,2,3)]
        self.assertEqual(r.comparar(hoy, anteriores, IA), (50,3))
        anteriores[0]["version"] = "otra"
        anteriores[1]["fuentes"] = ["Tecnología"]
        self.assertEqual(r.comparar(hoy, anteriores+[hoy], IA), (None,1))

    def test_dias(self):
        muestras = [r.muestra(AHORA-i*r.DIA, {"Trends": filas(t,trends=True)}, CFG)
                    for i,t in [(0,"gpu"),(1,"gpu"),(3,"other"),(7,"gpu")]]
        self.assertEqual(r.persistencia(muestras[0], muestras, IA), "2/3")

    def test_parcial(self):
        datos, fallos = r.observar(AHORA, lambda url: rss(("gpu","",0)) if "trends" in url else "<")
        self.assertEqual(len(fallos), 2)
        self.assertIn("Prensa sin cobertura", r.informe(AHORA, datos, fallos, CFG, MAPA, [], None, {}))

    def test_contratos(self):
        datos = {"Negocios": filas("Riot extends", "Hut 8 renegotiates data center lease", "GPU delays")}
        md = r.informe(AHORA, datos, {}, CFG, MAPA, [], None, {})
        self.assertIn("**HUT**",md)
        self.assertNotIn("**RIOT**",md)
        self.assertNotIn("**IREN**",md)
        self.assertNotIn("<", r.seguro("<script> [foo](bar)"))

    def test_mercado(self):
        def proveedor(tk, inicio, fin, tipo):
            if tk == "NA":
                raise ValueError()
            return {fin-r.DIA*i: 100 if i else (110 if tk == "SPY" else 115) for i in range(21)}
        corte, precios = r.mercados(AHORA, ["HUT","NA"], proveedor)
        self.assertAlmostEqual(precios["HUT"][20], 5)
        self.assertEqual(precios["NA"], {})
        self.assertEqual(r.mercados(AHORA, [], lambda *args: {}), (None,{}))

    def test_sin_fuentes(self):
        with patch.object(r,"observar",return_value=({},{})), patch.object(r,"INFORME") as md:
            with self.assertRaises(SystemExit):
                r.main()
            md.write_text.assert_not_called()
