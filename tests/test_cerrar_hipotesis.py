import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from herramientas.cerrar_hipotesis import cerrar, consultar, instante, leer
from herramientas.evaluar_hipotesis import informe


class CierresTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.datos = Path(tmp.name)
        self.ruta = self.datos/"hipotesis_ancla/12.json"
        self.ruta.parent.mkdir()
        self.f = dict(ticker="ABC", fuente="https://ejemplo.test/anuncio",
                      registro_utc="2027-01-03T10:00:00Z", vence="2027-02-01T10:00:00Z",
                      metodo="XNYS_siguiente_v1", mercado="SPY", sector="XYZ", horizontes=[1, 5, 20])
        self.ruta.write_text(json.dumps(self.f))
        self.ahora = instante("2027-02-02T00:00:00Z")
        self.d = dict(id="12", resultado="confirmada", justificacion="Criterio verificado",
                      fuente="https://ejemplo.test/informe", publicado="2027-02-01T11:00:00+01:00")

    def guardar(self, **valores):
        cerrar({**self.d, **valores}, self.datos, self.ahora, "revisor", "sha")

    def test_unico_y_auditable(self):
        self.guardar()
        with self.assertRaises(FileExistsError):
            self.guardar(resultado="refutada")
        self.assertEqual(leer(self.ruta), self.f)
        r = consultar(self.ruta, self.f, self.ahora)
        self.assertEqual(r["ficha_original"], self.f)
        self.assertEqual(r["autor"], "revisor")
        self.assertEqual(r["publicado"], instante(self.f["vence"]).isoformat())
        self.assertEqual(r["resultado"], "confirmada")

    def test_sin_anticipar(self):
        self.guardar()
        for fecha, estado in [(self.f["registro_utc"], "abierta"), (self.f["vence"], "pendiente")]:
            self.assertEqual(consultar(self.ruta, self.f, instante(fecha)), {"resultado": estado})

    def test_sin_evidencia(self):
        self.guardar(resultado="no_concluyente", fuente="", publicado="")
        md, datos = informe(self.ruta.parent, self.ahora, calendario=lambda a, b: [])
        self.assertIn("no concluyente", md)
        self.assertEqual(datos["balance"]["no_concluyente"], 1)
        self.assertEqual(datos["balance"]["refutada"], 0)

    def test_rechazar(self):
        for k, v in [("id", "../12"), ("justificacion", " "), ("resultado", "otra"),
                     ("fuente", ""), ("fuente", self.f["fuente"]), ("fuente", "http://ejemplo.test"),
                     ("publicado", self.f["registro_utc"]), ("publicado", "2027-02-01T10:00:01Z"),
                     ("publicado", "2027-01-30"), ("publicado", "")]:
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                self.guardar(**{k: v})

    def test_plazo_abierto(self):
        self.ahora = instante("2027-01-31T23:59:59Z")
        with self.assertRaises(ValueError):
            self.guardar(resultado="no_concluyente", fuente="", publicado="")

    def test_ficha_modificada(self):
        self.guardar(resultado="refutada")
        with self.assertRaises(ValueError):
            consultar(self.ruta, {**self.f, "sector": "OTR"}, self.ahora)

    def test_precios_independientes(self):
        self.guardar(resultado="refutada")
        dias = [instante("2027-01-04T00:00:00Z").date(), instante("2027-01-05T00:00:00Z").date()]
        _, datos = informe(self.ruta.parent, self.ahora, calendario=lambda a, b: dias,
                           proveedor=lambda s, a, b: {a: 100, b: 125 if s == "ABC" else 100})
        caso = datos["casos"]["12"]
        self.assertEqual(caso["economia"]["resultado"], "refutada")
        self.assertEqual(caso["filas"][0]["diferencias_pp"], [25, 25])
