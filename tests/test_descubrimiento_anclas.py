import unittest
from datetime import date, datetime, timezone

from herramientas.hipotesis_ancla import preparar
from herramientas.radar_anclas import RAIZ, descubrir_terceros, detectar, leer, pares
from herramientas.relaciones_ancla import seleccionar


class DescubrimientoTests(unittest.TestCase):
    def setUp(self):
        self.activos = leer(RAIZ/"datos/registro_clasificacion.json")["activos"]
        self.proyectos = leer(RAIZ/"datos/relaciones_ancla.json")
        self.relaciones = list(pares(self.activos, self.proyectos))
        self.linea = ("- **Empresa prueba** (`TST`) cita a **Amazon** — 2027-01-02 "
                      "[8-K](https://www.sec.gov/Archives/edgar/data/9999999/000999999927000001/doc.htm)")

    def buscar(self, texto, historial=()):
        return descubrir_terceros(texto, self.activos, self.relaciones, historial, "2027-01-03T00:00:00Z")

    def test_sin_simbolo(self):
        [r] = self.buscar(self.linea.replace(" (`TST`)", "").replace("8-K", "6-K"))
        self.assertIsNone(r["ticker"])
        self.assertEqual(r["cik"], "0009999999")
        self.assertEqual(r["estado"], "por_verificar")

    def test_agrupar_acceso_y_conservar_contraparte(self):
        anexo = self.linea.replace("doc.htm", "ex99.htm")
        r = self.buscar(self.linea+"\n"+anexo)
        self.assertEqual(len(r), 1)
        self.assertFalse(self.buscar(anexo, r))
        self.assertEqual(len(self.buscar(anexo.replace("Amazon", "Microsoft"), r)), 1)

    def test_fuentes_y_formularios(self):
        for a,b in [("www.sec.gov", "www.sec.gov.ejemplo.test"), ("8-K", "10-Q"),
                    ("Amazon", "Otra empresa"), ("000999999927000001", "123")]:
            with self.subTest(a=a):
                self.assertFalse(self.buscar(self.linea.replace(a,b)))

    def test_excluir_pareja_previa_por_cik(self):
        self.assertFalse(self.buscar(self.linea.replace("/9999999/", "/1844450/").replace("TST", "ELVA")))

    def test_nombre_sin_etiqueta_interna(self):
        for tk, titulo in [("AZAD", "Azad Engineering y GE Vernova"), ("PEPTIDREAM", "PeptiDream y Eli Lilly")]:
            r = detectar(f"- Noticia: [{titulo}](https://ejemplo.test/a)", self.relaciones, [], set(), "hoy")
            self.assertEqual([x["ticker"] for x in r], [tk])

    def test_documento_de_otro_emisor(self):
        p = next(p for p in self.proyectos if p["ticker"] == "AZAD")
        for cambio in (dict(fuente=p["fuente"]+"?otro"), dict(solo_documental=False)):
            with self.assertRaises(ValueError):
                seleccionar([{**p, **cambio}], self.activos, date(2026,12,31))

    def test_impedir_comparacion_local_con_spy(self):
        for p in self.proyectos:
            if p["ticker"] in ("AZAD", "PEPTIDREAM"):
                d = dict(proyecto=p["id"], ancla=p["partes"][0]["nombre"], sector="XYZ",
                         fuente="https://ejemplo.test/nuevo", publicado="2027-01-01T10:00:00Z",
                         hecho="A", hipotesis="B", confirmacion="C", refutacion="D",
                         vence="2027-02-01T00:00:00Z")
                with self.assertRaisesRegex(ValueError, "solo documental"):
                    preparar(d, self.proyectos, datetime(2027,1,2,tzinfo=timezone.utc), "sha")
