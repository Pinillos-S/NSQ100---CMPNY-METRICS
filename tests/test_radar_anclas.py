from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from herramientas.hipotesis_ancla import preparar, guardar
from herramientas.radar_anclas import detectar, referencia, leer, RAIZ, pares


class RadarTests(unittest.TestCase):
    def setUp(self):
        self.pares = [("ELVA", "Amazon", "proyecto documentado", {"Amazon", "AMZN"}, {"ELVA", "Electrovaya"})]
        self.linea = "- Noticia [catalizador]: [Electrovaya y Amazon](https://ejemplo.test/a?utm_source=x)"

    def detectar(self, texto, previos=(), conocidas=()):
        return detectar(texto, self.pares, previos, conocidas, "2027-01-02T00:00:00Z")

    def test_sin_atribucion_por_seccion_o_url(self):
        texto = "### Amazon (AMZN — Ancla)\n- Noticia: [Electrovaya](https://ejemplo.test/Amazon)"
        self.assertFalse(self.detectar(texto))
        self.assertFalse(self.detectar("- Noticia: [Amazon y SELVA](https://ejemplo.test/a)"))

    def test_repeticion(self):
        filas = self.detectar(self.linea + "\n" + self.linea)
        self.assertEqual(len(filas), 1)
        self.assertFalse(self.detectar(self.linea.split("?")[0]+")", filas))

    def test_sec_anexos(self):
        base = "https://www.sec.gov/Archives/edgar/data/1844450/000149315226056741/"
        texto = f"- **Informe oficial:** 2026-12-14 [6-K]({base}doc.htm)\n  - Extracto oficial: Amazon y ELVA"
        self.assertEqual(len(self.detectar(texto)), 1)
        self.assertFalse(self.detectar(texto, conocidas={("ELVA", "Amazon", referencia(base+"ex99-1.htm"))}))

    def test_referencia_sin_proyecto(self):
        activos = [{"ticker": "MU", "nombre": "Micron", "nivel": "ANCLA", "carril": "A"},
                   {"ticker": "WOLF", "nombre": "Wolfspeed", "nivel": "PENDIENTE", "carril": "A", "ancla_ref": "MU"}]
        self.pares = list(pares(activos, []))
        filas = self.detectar("- Noticia: [Micron y Wolfspeed](https://ejemplo.test/b)")
        self.assertEqual(filas[0]["origen"], "referencia del registro")


class RegistroTests(unittest.TestCase):
    def setUp(self):
        self.ahora = datetime(2027, 1, 3, 10, tzinfo=timezone.utc)
        self.proyectos = leer(RAIZ/"datos/relaciones_ancla.json")
        self.d = dict(sector="abc", proyecto="ELVA-INFINITY", ancla="Amazon", fuente="https://ejemplo.test/nuevo",
                      publicado="2027-01-03T10:30:00+01:00", hecho="Hecho de prueba",
                      hipotesis="Hipótesis de prueba", confirmacion="A", refutacion="B",
                      vence="2027-02-01T10:30:00Z", registro_utc="2020-01-01")

    def ficha(self):
        return preparar(self.d, self.proyectos, self.ahora, "revision")

    def test_reloj_y_zona(self):
        ficha = self.ficha()
        self.assertEqual(ficha["sector"], "ABC")
        self.assertEqual(ficha["registro_utc"], self.ahora.isoformat())
        self.assertEqual(ficha["publicado"], "2027-01-03T09:30:00+00:00")
        self.assertEqual(ficha["rol"], "acuerdo_marco")

    def test_rechazos(self):
        for k, valor in [("publicado", "2026-12-31T12:00:00Z"), ("publicado", "2027-01-04T00:00:00Z"),
                         ("publicado", "2027-01-01T00:00:00"), ("vence", self.ahora.isoformat()),
                         ("fuente", "https://news.google.com/rss/ejemplo"), ("ancla", "Google"),
                         ("sector", "spy"), ("sector", "ELVA"), ("sector", "A/B"), ("sector", ""),
                         ("confirmacion", "B"), ("hipotesis", " ")]:
            with self.subTest(k=k, valor=valor), self.assertRaises(ValueError):
                preparar({**self.d, k: valor}, self.proyectos, self.ahora, "revision")

    def test_sin_sobrescritura(self):
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            guardar(carpeta, self.ficha(), "1")
            with self.assertRaises(ValueError):
                guardar(carpeta, self.ficha(), "2")
            self.d["fuente"] += "/otra"
            with self.assertRaises(FileExistsError):
                guardar(carpeta, self.ficha(), "1")
            self.assertEqual(leer(carpeta/"1.json")["fuente"], "https://ejemplo.test/nuevo")
