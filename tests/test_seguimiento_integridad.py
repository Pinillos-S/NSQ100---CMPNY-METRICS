import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from herramientas import compromisos as c, clasificar
from monitores import monitor_crypto_onchain as m


class DescubrimientoTests(unittest.TestCase):
    def setUp(self):
        self.hoy = date(2026, 12, 31)
        self.d = {"vistos": [], "compromisos": []}
        self.acc = "0000000001-26-123456"

    def buscar(self, ids, textos, urls=("principal",)):
        registros = [("2026-12-30", "8-K", "1.01", acc, "p.htm") for acc in ids]
        with patch.object(c, "filings", return_value=registros), \
                patch.object(c, "documentos", return_value=urls), \
                patch.object(c, "texto", side_effect=textos), \
                patch.object(c, "clausulas", return_value=[("antigua", "2020-01-01"), ("nueva", "2027-03-31")]):
            return c.buscar_nuevas(self.d, {"TEST": 1}, self.hoy)

    def test_limite_con_reanudacion(self):
        ids = [f"0000000001-26-{i:06}" for i in range(5)]
        self.assertEqual(len(self.buscar(ids, ["ok"]*5)), 3)
        self.assertEqual(len(self.d["vistos"]), 3)
        self.assertEqual(len(self.buscar(ids, ["ok"]*5)), 2)
        self.assertEqual(set(self.d["vistos"]), set(ids))
        self.assertTrue(all(x["fragmento"] == "nueva" for x in self.d["compromisos"]))

    def test_fallo_en_ultimo_anexo(self):
        self.assertFalse(self.buscar([self.acc], ["ok", "ok", ""], ["p", "a", "b"]))
        self.assertFalse(self.d["vistos"])
        self.assertEqual(len(self.buscar([self.acc], ["ok"])), 1)

    def test_indice_inaccesible(self):
        with patch.object(c, "filings", return_value=[("2026-12-30", "6-K", "", self.acc, "p.htm")]), \
                patch.object(c, "sec", side_effect=RuntimeError("index")):
            c.buscar_nuevas(self.d, {"TEST": 1}, self.hoy)
        self.assertEqual(self.d["vistos"], [])

    def test_mismo_sufijo_distinto_ejercicio(self):
        filas = self.buscar([self.acc, self.acc.replace("-26-", "-25-")], ["ok", "ok"])
        self.assertEqual(len({x["id"] for x in filas}), 2)
        self.assertEqual(len({x["accession"] for x in filas}), 2)

    def test_origen_legacy(self):
        registro = {"id": "TEST-123456", "fuente": "https://www.sec.gov/a/000000000126123456/doc.htm"}
        self.assertTrue(c._es_origen(registro, self.acc))
        self.assertFalse(c._es_origen(registro, self.acc.replace("-26-", "-25-")))

    def test_prorroga_y_aviso_heredado(self):
        x = dict(id="TEST", estado="activo", fecha_limite="2027-01-05")
        d = dict(compromisos=[x], avisados=["TEST@7"])
        self.assertFalse(c.cuenta_atras(d, self.hoy))
        x.update(fecha_limite="2027-01-06", plazo_modificado=True)
        self.assertEqual(len(c.cuenta_atras(d, self.hoy)), 1)
        self.assertFalse(c.cuenta_atras(d, self.hoy))

    def test_cik_y_colisiones(self):
        activos = [dict(ticker=t, carril="C" if t == "SKY" else "A", nivel="PENDIENTE",
                        cik_o_slug="0000000001" if t == "ABC" else "") for t in ("ABC", "SKY", "AZAD", "DEF")]
        mapa = {str(i): dict(ticker=a["ticker"], cik_str=2) for i, a in enumerate(activos)}
        with patch.object(c, "sec", return_value=json.dumps(mapa)), patch.object(c, "REGISTRO") as reg:
            reg.read_text.return_value = json.dumps(dict(activos=activos))
            self.assertEqual(c.empresas("SKY"), ({"DEF": 2}, {"DEF": 2}))


class MonitoresTests(unittest.TestCase):
    def test_agregado_no_suma_hijos(self):
        padre = dict(slug="sky", total30d=30)
        hijo = dict(slug="sky-lending", parentProtocol="parent#sky", total30d=20)
        for filas in ([padre, hijo], [hijo, padre]):
            idx = m._indice_flujos(filas, {}, "fees")
            self.assertEqual(idx["sky"]["fees_30d"], 30)
            self.assertEqual(idx["sky-lending"]["fees_30d"], 20)

    def test_faltante_y_cero(self):
        a = dict(slug="a", parentProtocol="parent#p", total30d=0)
        b = dict(slug="b", parentProtocol="parent#p", total30d=None)
        idx = m._indice_flujos([a, b], {}, "rev")
        self.assertIsNone(idx["p"]["rev_30d"])
        self.assertEqual(idx["a"]["rev_30d"], 0)
        self.assertIsNone(idx["b"]["rev_30d"])

    def test_duplicados(self):
        a = dict(slug="a", total30d=50)
        self.assertEqual(m._indice_flujos([a, a], {}, "fees")["a"]["fees_30d"], 50)
        self.assertIsNone(m._indice_flujos([a, dict(a, total30d=20)], {}, "fees")["a"]["fees_30d"])

    def test_catalogo_incompleto(self):
        self.assertIn("parcial", m.estado_tier1("XYZ", set(), {"AAA"}, {"BBB"}))
        self.assertIsNone(m.evaluar_overhang(110, 100)[0])

    def test_archivar_actualiza_exportacion(self):
        with tempfile.TemporaryDirectory() as carpeta:
            raiz = Path(carpeta)
            with patch.multiple(clasificar, REGISTRO_PATH=raiz/"r.json", CSV_PATH=raiz/"r.csv",
                                TABLERO_PATH=raiz/"r.md", SYNC_PATH=raiz/"s.json"), \
                    patch.object(clasificar, "escribir_step_summary"), patch.dict("os.environ", {}, clear=True):
                reg = clasificar._cargar_registro()
                reg["activos"] = [dict(id="SP500:TEST", ticker="TEST", nombre="Prueba", vertical="SP500",
                                       carril="A", nivel="PENDIENTE", rol="COLA")]
                clasificar._guardar_registro(reg)
                with patch("sys.argv", ["clasificar.py", "--accion", "ARCHIVAR", "--ticker", "TEST", "--vertical", "SP500"]):
                    clasificar.main()
                grupos = json.loads(clasificar.SYNC_PATH.read_text())["verticales"]["SP500"]
                self.assertEqual(grupos["DESCARTADAS"][0]["ticker"], "TEST")

    def test_informe_sin_catalogo_y_sin_captura(self):
        with tempfile.TemporaryDirectory() as carpeta:
            raiz = Path(carpeta)
            datos = dict(nombre="Demo", llama_keys=["demo"], gecko_id="demo")
            flujos = m._indice_flujos([dict(slug="demo", total30d=800000)], {}, "fees")
            with patch.multiple(m, ESTADO=raiz/"estado", INFORME=raiz/"informe", SYNC_FILE=raiz/"sync",
                                ANCLAS={"DEMO": datos}, CANDIDATAS={}, VIGILANCIA_ALTA={}, VIGILANCIA_DEBIL={}), \
                    patch.object(m, "obtener_macro_stablecoins", return_value=None), \
                    patch.object(m, "cargar_defillama", return_value=({}, flujos, {}, {})), \
                    patch.object(m, "cargar_exchanges_tier1", return_value=(set(), {"AAA"}, {"BBB"})), \
                    patch.object(m, "cargar_coingecko_lote", return_value={}), \
                    patch.object(m, "cargar_snapshot_recientes", return_value={}), \
                    patch.object(m, "noticias_gnews_listados", return_value=[]), patch.object(m, "avisar"):
                m.ESTADO.write_text(json.dumps({"coinbase_spot": ["OLD"]}))
                m.main()
                salida = m.INFORME.read_text()
                self.assertIn("Filtro suspendido", salida)
                self.assertNotIn("Holders Revenue reportado de cero", salida)
                self.assertNotIn("Sin nuevas altas detectadas", salida)
                self.assertEqual(json.loads(m.ESTADO.read_text())["coinbase_spot"], ["OLD"])
