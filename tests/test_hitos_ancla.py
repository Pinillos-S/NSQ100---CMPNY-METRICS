import json
import shutil
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from herramientas.hitos_ancla import INFORMES, PROYECTOS, RAIZ, ejecutar, leer, resumen


class HitosTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.datos = self.raiz/"datos"
        self.datos.mkdir()
        (self.raiz/"informes").mkdir()
        for nombre in ["registro_clasificacion", "materializacion_ancla", "relaciones_ancla",
                       "exposicion_economica", "eventos_ancla"]:
            shutil.copy(RAIZ/"datos"/(nombre+".json"), self.datos)
        self.ahora = datetime(2027,1,1,tzinfo=timezone.utc)

    def analizar(self, texto="", monitor="crypto_sec"):
        (self.raiz/"informes"/INFORMES[monitor]).write_text(texto, encoding="utf-8")
        return ejecutar(self.raiz, monitor, self.ahora)

    def docs(self, texto):
        return [r for r in self.analizar(texto)[0] if r["tipo"] == "documento"]

    def noticia(self, frase, url="https://ejemplo.test/n"):
        return f"- Noticia: [{frase}]({url})"

    def test_cobertura(self):
        self.assertEqual(set(PROYECTOS), {p["id"] for p in leer(self.datos/"relaciones_ancla.json")})

    def test_calendario_sin_duplicar(self):
        for m in ("sp500","nasdaq"):
            self.assertEqual(self.analizar(monitor=m), ([], []))
        nuevas, pendientes = self.analizar()
        self.assertEqual([x["tipo"] for x in nuevas], ["calendario"])
        self.assertEqual(pendientes, ["RIOT-ROCKDALE-AMD"])
        self.assertEqual(self.analizar(), ([], pendientes))
        self.assertIn("RIOT-ROCKDALE-AMD", resumen("crypto_sec", [], pendientes))

    def test_reprogramacion(self):
        self.analizar()
        ruta = self.datos/"materializacion_ancla.json"
        historial = leer(ruta)
        f = next(f for f in historial if f["proyecto"] == "RIOT-ROCKDALE-AMD")
        historial.append(dict(f, registro="2027-01-02", revisar_desde="2027-03-01"))
        ruta.write_text(json.dumps(historial))
        self.assertTrue(self.analizar()[1])
        self.ahora = datetime(2027,1,2,tzinfo=timezone.utc)
        self.assertEqual(self.analizar(), ([], []))
        self.assertEqual(len(leer(self.datos/"hitos_crypto_sec.json")), 1)

    def test_rockdale_otra_contraparte(self):
        self.assertFalse(self.docs(self.noticia("Riot extends its $573 million Rockdale loan for 191 MW")))
        self.assertFalse(self.docs(self.noticia("RIOT extends Rockdale loan. AMD reports earnings.")))

    def test_entrega_no_es_veredicto(self):
        [r] = self.docs(self.noticia("RIOT reports delivery to AMD at Rockdale"))
        self.assertEqual((r["tema"], r["proyecto"], r["estado"]), ("entrega","RIOT-ROCKDALE-AMD","por_verificar"))
        self.assertIn("AMD", r["extracto"])
        self.assertEqual(r["url"], "https://ejemplo.test/n")

    def test_anexos_y_temas(self):
        base = "https://www.sec.gov/Archives/edgar/data/1167419/000116741927000999/"
        t = f"- **Informe oficial:** 2027-01-01 [8-K]({base}a.htm)\n  - Extracto oficial: Corsicana financing delayed"
        filas = self.docs(t+"\n"+t.replace("a.htm", "b.htm"))
        self.assertEqual({r["tema"] for r in filas}, {"financiacion","retraso"})
        self.assertEqual(len(filas), 2)
        self.assertFalse(self.docs(t))

    def test_sin_inferencia_por_encabezado(self):
        self.assertFalse(self.docs("### Hut 8 (HUT)\n"+self.noticia("River Bend financing closed")))
        self.assertFalse(self.docs(self.noticia("HUT issues debt", "https://ejemplo.test/River-Bend")))

    def test_fuente_conocida(self):
        p = next(p for p in leer(self.datos/"relaciones_ancla.json") if p["id"]=="WULF-JUSTIFIED")
        self.assertFalse(self.docs(self.noticia("WULF Justified extension", p["fuente"])))

    def test_cambio_y_riesgo(self):
        texto = self.noticia("HUT · River Bend amendment and possible breach")
        filas = self.docs(texto)
        self.assertEqual({r["tema"] for r in filas}, {"modificacion","posible_incumplimiento"})
        self.assertTrue(all(r["estado"]=="por_verificar" for r in filas))

    def test_corte_anterior(self):
        self.ahora = datetime(2026,12,31,tzinfo=timezone.utc)
        self.assertEqual(self.analizar(self.noticia("RIOT Corsicana delivery")), ([], []))
