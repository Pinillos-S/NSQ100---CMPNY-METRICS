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

    def test_busqueda_por_proyecto(self):
        def proveedor(url):
            if "terawulf" in url:
                return rss(("TeraWulf renegotiates GPU deal", "Daily", 0))
            raise OSError()
        datos, errores = r.buscar_proyectos(AHORA, CFG, MAPA, proveedor)
        self.assertEqual(list(datos), [IA])
        self.assertEqual(len(errores), 7)
        resumen, alertas = r.seguimiento_dirigido(datos, CFG, MAPA, {})
        self.assertEqual(resumen[IA]["juntos"], 1)
        self.assertEqual(len(alertas), 1)
        self.assertIn("sin muestra reciente", " ".join(r.panel_dirigido(MAPA, resumen, errores)).lower())

    def test_coincidencias_y_duplicados(self):
        general = filas("GPU delays", "Hut 8 renegotiates lease")
        datos = {IA: dict(general, **filas("Riot extends", "TeraWulf opens data center", "Other"))}
        resumen, alertas = r.seguimiento_dirigido(datos, CFG, MAPA, general)
        x = resumen[IA]
        self.assertEqual([x[k] for k in ("tematicos","directos","juntos","adicionales")], [2,2,1,1])
        self.assertFalse(alertas)
        self.assertEqual(x["ejemplos"][0]["empresas"], ["WULF"])

    def test_separacion(self):
        datos = {"Negocios": filas("Other")}
        resumen, alertas = r.seguimiento_dirigido({IA: filas("Hut 8 extends GPU lease")}, CFG, MAPA, {})
        salida = r.informe(AHORA, datos, {}, CFG, MAPA, [], None, {}, (resumen, alertas, {}))
        self.assertIn("**HUT** · búsqueda dirigida", salida)
        self.assertIn("Infraestructura de IA | s/d | s/d | 0/1", salida)
        self.assertEqual(r.muestra(AHORA, datos, CFG)["total"], 1)

    def test_trayectorias(self):
        def serie(patron):
            return [r.muestra(AHORA-i*r.DIA, {"Negocios": filas("GPU","AI cloud") if n else filas("GPU")}, CFG)
                    for i,n in enumerate(reversed(patron))]
        for patron, estado in [("000011","emergente"), ("110011","persistente"),
                               ("110001","menor presencia"), ("100010","sin continuidad")]:
            dias = serie([int(x) for x in patron])
            self.assertTrue(r.trayectoria(dias[0], dias, IA).startswith(estado))
        for campo, valor in [("version","otra"), ("fuentes",["Tecnología"]), ("total",0)]:
            dias = serie([1]*6)
            dias[2][campo] = valor
            self.assertEqual(r.trayectoria(dias[0], dias, IA), "base incompleta")
        self.assertEqual(r.trayectoria(dias[0], dias[:2]*4, IA), "base incompleta")

    def test_cliente_indirecto(self):
        datos = filas("GE Vernova wins gas turbine order for data center")
        hallazgos = r.exposiciones(datos, {"Generación con gas": datos}, CFG, REL)
        self.assertEqual(len(hallazgos), 1)
        ruta = hallazgos[0]["rutas"][0]
        self.assertEqual((ruta["proyecto"], ruta["rol"]), ("AZAD-GEV", "cliente"))
        self.assertIn(ruta["fuente"], " ".join(r.panel_exposiciones(hallazgos, CFG)))

    def test_sin_atribucion(self):
        datos = filas("GE Vernova results", "Gas turbines for data center",
                      "Azad Engineering and GE Vernova discuss gas turbines")
        hallazgos = r.exposiciones({}, {"Generación con gas": datos}, CFG, REL)
        self.assertEqual([x["rutas"] for x in hallazgos], [[]])
        self.assertEqual(hallazgos[0]["origen"], "dirigida")

    def test_respaldo_no_cliente(self):
        hallazgos = r.exposiciones(filas("Google data centers"), {}, CFG, REL)
        rutas = hallazgos[0]["rutas"]
        self.assertEqual({x["empresa"] for x in rutas}, {"HUT","WULF"})
        self.assertEqual({x["rol"] for x in rutas}, {"respaldo_crediticio"})

    def test_fichas_y_archivo_completo(self):
        datos = filas("Hut 8 options chain", "Hut 8 seasonal returns chart",
                      "Hut 8 opens campus", "Hut 8 expands", "Hut 8 updates plan")
        x = r.seguimiento_dirigido({IA: datos}, CFG, MAPA, {})[0][IA]
        self.assertEqual((x["directos"], x["fichas"], len(x["directas"])), (5,2,5))
        self.assertFalse(any(d["ficha"] for d in x["ejemplos"]))
        self.assertFalse(r.exposiciones(filas("Microsoft GPU options chain"), {}, CFG, REL))

    def test_previa_parcial_no_publica(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        with TemporaryDirectory() as carpeta:
            hist = Path(carpeta)/"hist.json"
            informe = Path(carpeta)/"informe.md"
            previo = r.muestra(r.datetime.now(timezone.utc), {"Negocios": filas("GPU"), "Trends": filas("GPU")}, CFG)
            hist.write_text(json.dumps([previo]))
            with patch.object(r,"HISTORIAL",hist), patch.object(r,"INFORME",informe), \
                 patch.object(r,"mercados",return_value=(None,{})), \
                 patch.object(r,"buscar_proyectos",return_value=({IA: filas("Microsoft GPU")},{})), \
                 patch.object(r,"observar",return_value=({"Negocios": filas("GPU")},{"Trends":"HTTPError"})):
                self.assertIn("IREN-HORIZON", r.main(vista_previa=True))
                with self.assertRaises(SystemExit):
                    r.main()
                self.assertEqual(json.loads(hist.read_text()),[previo])
                self.assertFalse(informe.exists())

    def test_kilby_sin_horizon(self):
        datos = filas("Microsoft and Chevron sign 20-year power deal for Texas data center")
        self.assertEqual(r.exposiciones(datos, {}, CFG, REL), [])
        x = r.cadenas_ia(datos, {IA: datos}, {"GEV"})
        self.assertEqual(len(x), 1)
        self.assertEqual(x[0]["proyecto"], "KILBY")
        self.assertEqual(x[0]["pendientes"], ["CAT","CVX"])
        self.assertNotIn("AZAD", x[0]["proveedores"])

    def test_proyectos_especificos(self):
        datos = filas("Microsoft data center at Childress", "Hut 8 announces River Bend progress")
        x = r.cadenas_ia({}, {IA: datos}, {"NVDA"})
        self.assertEqual({y["proyecto"] for y in x}, {"IREN-HORIZON","HUT-RIVER-BEND"})
        self.assertTrue(r.exposiciones(datos, {}, CFG, REL)[0]["rutas"][0]["especifica"])
        self.assertIn("Vertiv", " ".join(r.panel_cadenas(x)))

    def test_sin_proyecto_identificable(self):
        datos = filas("Microsoft plans Texas data center", "Chevron power", "River Bend fishing")
        self.assertFalse(r.cadenas_ia(datos, {}, set()))
        self.assertFalse(r.exposiciones(datos, {}, CFG, REL)[0]["rutas"][0]["especifica"])

    def test_catalogo_cadenas(self):
        for ficha in r.CADENAS.values():
            self.assertTrue(ficha["fuente"].startswith("https://"))
            self.assertTrue(ficha["proveedores"] and ficha["comprobar"] and ficha["reglas"])
            self.assertTrue(all(len(regla)>0 and all(r.normal(x) for x in regla) for regla in ficha["reglas"]))


class PublicacionRadar(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        raiz = Path(carpeta.name)
        self.hist = raiz / "historial.json"
        self.radar = raiz / "NARRATIVAS.md"
        self.cruce = raiz / "CRUCE_PROVEEDORES.md"
        self.enterContext(patch.multiple(r, HISTORIAL=self.hist, INFORME=self.radar))
        self.serie = [r.muestra(AHORA, {"Negocios": filas("GPU")}, CFG)]
        r.publicar(self.serie, "Radar previo")
        self.previo = self.archivos()
        self.serie.append(r.muestra(AHORA + r.DIA, {"Negocios": filas("Red")}, CFG))

    def archivos(self):
        return {p.name: p.read_bytes() for p in self.hist.parent.iterdir()}

    def test_error_de_calculo_conserva_corte(self):
        with patch.object(r.cruce_proveedores, "informe", side_effect=ValueError("corte inválido")):
            with self.assertRaisesRegex(ValueError, "corte inválido"):
                r.publicar(self.serie, "Nuevo")
        self.assertEqual(self.archivos(), self.previo)

    def test_fallo_del_ultimo_reemplazo_y_reintento(self):
        from pathlib import Path
        reemplazar = Path.replace

        def fallo(origen, destino):
            if destino == self.cruce:
                raise OSError("fallo simulado al guardar el cruce")
            return reemplazar(origen, destino)

        with patch.object(Path, "replace", fallo):
            with self.assertRaisesRegex(OSError, "fallo simulado"):
                r.publicar(self.serie, "Nuevo")
        self.assertEqual(self.archivos(), self.previo)
        r.publicar(self.serie, "Nuevo")
        self.assertEqual(r.leer(self.hist), self.serie)
        self.assertEqual(self.radar.read_text(encoding="utf-8"), "Nuevo")
        esperado = r.cruce_proveedores.informe(r.leer(self.hist), r.leer(r.cruce_proveedores.DATOS))
        self.assertEqual(self.cruce.read_text(encoding="utf-8"), esperado + "\n")
        self.assertIn("2027-01-11", esperado)
