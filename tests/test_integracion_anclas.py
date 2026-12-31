import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from herramientas.cerrar_hipotesis import cerrar
from herramientas.evaluar_hipotesis import informe, evaluar, instante
from herramientas.hipotesis_ancla import preparar, guardar
from herramientas.radar_anclas import RAIZ, detectar, fuentes_conocidas, leer, referencia


class IntegracionAnclas(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.datos = Path(tmp.name)
        self.carpeta = self.datos/"hipotesis_ancla"
        self.proyectos = leer(RAIZ/"datos/relaciones_ancla.json")
        self.eventos = leer(RAIZ/"datos/eventos_ancla.json")
        self.d = dict(proyecto="WULF-JUSTIFIED", ancla="Anthropic", sector="XYZ",
                      fuente="https://ejemplo.test/anuncio", publicado="2027-01-03T10:00:00Z",
                      hecho="Aviso", hipotesis="Efecto", confirmacion="A", refutacion="B",
                      vence="2027-02-01T10:00:00Z")
        self.alta = instante("2027-01-03T11:00:00Z")
        self.corte = instante("2027-02-03T10:00:00Z")
        self.dias = [instante(f"2027-01-0{x}T12:00:00Z").date() for x in (4, 5)]

    def ficha(self, **kw):
        return preparar({**self.d, **kw}, self.proyectos, self.alta, "sha", self.eventos)

    def test_fuente_con_varias_partes(self):
        conocidas = fuentes_conocidas(self.proyectos, self.eventos, [self.ficha()])
        pares = [("WULF", n, "proyecto documentado", {n}, {"WULF"}) for n in ("Anthropic", "Google")]
        texto = "- Noticia: [WULF, Google y Anthropic](https://ejemplo.test/anuncio)"
        filas = detectar(texto, pares, [], conocidas, self.alta.isoformat())
        self.assertEqual([x["ancla"] for x in filas], ["Google"])

    def test_rechazar_retroactiva(self):
        with self.assertRaises(ValueError):
            self.ficha(fuente=self.eventos[0]["fuente"] + "?utm_source=abc")

    def test_visor_y_anexo(self):
        ruta = "/Archives/edgar/data/1/000000000000000001/"
        self.assertEqual(referencia("https://www.sec.gov/ix?doc=" + ruta + "a.htm"),
                         referencia("https://www.sec.gov" + ruta + "b.htm"))

    def test_no_reutilizar_relacion(self):
        f = self.ficha()
        guardar(self.carpeta, f, "1")
        with self.assertRaises(ValueError):
            cerrar(dict(id="1", resultado="confirmada", justificacion="A",
                        fuente=f["relacion"]["fuente"], publicado=f["vence"]), self.datos,
                   self.corte, "autor", "sha")

    def test_comparador_invalido(self):
        def respuesta(url, **kw):
            simbolo = url.full_url.split("?")[0].split("/")[-1]
            meta = dict(symbol=simbolo, currency="USD", instrumentType="ETF" if simbolo == "SPY" else "EQUITY")
            datos = dict(meta=meta, timestamp=[1799064000, 1799150400],
                         indicators=dict(adjclose=[dict(adjclose=[10, 11])]))
            from io import StringIO
            return StringIO(json.dumps(dict(chart=dict(result=[datos]))))
        with patch("herramientas.evaluar_hipotesis.urlopen", side_effect=respuesta):
            r = evaluar(self.ficha(), self.corte, lambda a, b: self.dias)
        self.assertEqual(r["avisos"], ["XYZ (sin identificación como ETF)"])
        self.assertEqual(r["filas"][0]["estado"], "incompleta")
        self.assertNotIn("porcentajes", r["filas"][0])

    def test_ciclo_completo(self):
        guardar(self.carpeta, self.ficha(), "1")
        guardar(self.carpeta, self.ficha(ancla="Google", fuente=self.d["fuente"]+"?utm_source=x"), "2")
        cerrar(dict(id="1", resultado="confirmada", justificacion="A", publicado=self.d["vence"],
                    fuente="https://ejemplo.test/resultado"), self.datos, self.corte, "autor", "sha")
        md, datos = informe(self.carpeta, self.corte, calendario=lambda a, b: self.dias,
                            proveedor=lambda s, a, b: {a: 100, b: 80 if s == "WULF" else 100})
        self.assertEqual(datos["fuentes_distintas"], 1)
        self.assertEqual(datos["fuentes_compartidas"], [["1", "2"]])
        self.assertIn("Fuente compartida", md)
        self.assertEqual(datos["balance"]["confirmada"], 1)
        self.assertEqual(datos["balance"]["pendiente"], 1)
        self.assertAlmostEqual(datos["casos"]["1"]["filas"][0]["diferencias_pp"][0], -20)

    def test_sin_fichas_futuras(self):
        guardar(self.carpeta, self.ficha(), "1")
        self.assertFalse(informe(self.carpeta, instante(self.d["publicado"]))[1]["casos"])
