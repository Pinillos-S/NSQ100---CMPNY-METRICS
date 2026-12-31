import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from herramientas.evaluar_hipotesis import evaluar, extraer, informe


class EvaluacionTests(unittest.TestCase):
    def setUp(self):
        self.f = dict(ticker="ABC", sector="DEF", mercado="SPY", horizontes=[1, 5, 20],
                      registro_utc="2027-01-02T02:00:00Z", vence="2027-01-20T00:00:00Z",
                      metodo="XNYS_siguiente_v1")
        self.ahora = datetime(2027, 2, 10, tzinfo=timezone.utc)
        self.dias = [date(2027, 1, 4) + timedelta(days=i) for i in range(31)
                     if i % 7 < 5 and i != 14]
        self.series = {s: {d: 100 + i * k for i, d in enumerate(self.dias)}
                       for k, s in enumerate(["DEF", "SPY", "ABC"])}

    def calendario(self, inicio, fin):
        self.assertEqual(inicio, date(2027, 1, 2))
        return [d for d in self.dias if inicio <= d <= fin]

    def precios(self, s, inicio, fin):
        self.assertEqual(inicio, self.dias[0])
        return self.series[s]

    def test_comparadores(self):
        filas = evaluar(self.f, self.ahora, self.calendario, self.precios)["filas"]
        for fila, h in zip(filas, [1, 5, 20], strict=True):
            self.assertEqual(fila["fin"], self.dias[h].isoformat())
            self.assertAlmostEqual(fila["diferencias_pp"][0], h)
            self.assertAlmostEqual(fila["diferencias_pp"][1], 2*h)

    def test_sin_desplazar(self):
        del self.series["SPY"][self.dias[5]]
        filas = evaluar(self.f, self.ahora, self.calendario, self.precios)["filas"]
        self.assertEqual([x["estado"] for x in filas], ["calculada", "incompleta", "calculada"])
        self.assertNotIn("porcentajes", filas[1])

    def test_excluir_dia_actual_ny(self):
        corte = datetime(2027, 1, 6, 2, tzinfo=timezone.utc)
        filas = evaluar(self.f, corte, self.calendario, lambda *args: self.fail())["filas"]
        self.assertTrue(all(x["estado"] == "pendiente" for x in filas))

    def test_proveedor_caido(self):
        def caido(*args):
            raise TimeoutError()
        r = evaluar(self.f, self.ahora, self.calendario, caido)
        self.assertEqual(len(r["avisos"]), 3)
        self.assertTrue(all(x["estado"] == "incompleta" for x in r["filas"]))

    def test_ajustado_y_moneda(self):
        entrada = dict(meta=dict(currency="USD", symbol="ABC"), timestamp=[86400, 172800],
                       indicators=dict(adjclose=[dict(adjclose=[12, None])], quote=[dict(close=[13, 14])]))
        datos = {"chart": {"result": [entrada]}}
        self.assertEqual(extraer(datos, "ABC"), {date(1970, 1, 1): 12})
        entrada["meta"]["currency"] = "EUR"
        with self.assertRaises(ValueError):
            extraer(datos, "ABC")

    def test_informe(self):
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            self.assertFalse(informe(carpeta, self.ahora)[1]["casos"])
            ruta = carpeta/"1.json"
            ruta.write_text(json.dumps(self.f))
            md, datos = informe(carpeta, self.ahora, calendario=self.calendario, proveedor=self.precios)
            self.assertIn("revisión económica pendiente", md)
            self.assertEqual(datos["casos"]["1"]["ficha"], self.f)
            self.assertEqual(json.loads(ruta.read_text()), self.f)
