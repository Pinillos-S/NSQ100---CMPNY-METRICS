import unittest
from datetime import date
from unittest.mock import patch

from herramientas.contraste_ejecucion import informe, referencia
from herramientas.expectativas import CAPTURA, RAIZ, conciliar, leer
from monitores import monitor, monitor_crypto_sec, monitor_sp500, portada


class ContrasteTests(unittest.TestCase):
    def setUp(self):
        self.wolf = dict(val=53581878, end="2026-10-30", tag="EntityCommonStockSharesOutstanding",
                         dilucion_1a=106.9, es_respaldo=False)
        self.corte = date(2027,1,1)

    def test_sin_anticipar(self):
        self.assertIsNone(portada.referencia_sec("WOLF",895419,date(2026,12,22)))
        self.assertIsNone(portada.referencia_sec("WOLF",1844450,self.corte))

    def test_emision_unica(self):
        nueva, nota = portada.conciliar(self.wolf,"WOLF",895419,self.corte)
        self.assertEqual(nueva["val"],59303177)
        self.assertIsNone(nueva["dilucion_1a"])
        self.assertIn("estimación",nota)
        self.assertEqual(portada.conciliar(nueva,"WOLF",895419,self.corte),(nueva,None))
        self.assertEqual(self.wolf["val"],53581878)

    def test_conflicto(self):
        intermedia = dict(self.wolf,end="2026-11-30",val=56_000_000)
        self.assertIsNone(portada.conciliar(intermedia,"WOLF",895419,self.corte)[0])

    def test_no_pisar_saldo_mas_nuevo_ni_dual(self):
        for f in [dict(self.wolf,end="2026-12-29",val=61_000_000),dict(self.wolf,es_dual_class=True)]:
            self.assertEqual(portada.conciliar(f,"WOLF",895419,self.corte),(f,None))

    def test_elva_saldo_y_media(self):
        for f in (None,dict(self.wolf,es_respaldo=True),dict(self.wolf,end="2026-06-30")):
            self.assertEqual(portada.conciliar(f,"ELVA",1844450,self.corte)[0]["val"],50235896)

    def test_referencias_duplicadas(self):
        r = leer(RAIZ/"datos/acciones_contrastadas.json")[0]
        with self.assertRaises(ValueError):
            portada.referencia_sec("WOLF",895419,self.corte,[r,r])

    def test_calculo_rapido_y_detallado(self):
        for m in (monitor,monitor_sp500,monitor_crypto_sec):
            with self.subTest(m=m.__name__), patch.object(m,"sec",return_value={"facts":{}}), \
                    patch.object(m,"_obtener_acciones",return_value=self.wolf), \
                    patch.object(m,"precio_orientativo",return_value=(25.80,"USD")), \
                    patch.object(m.portada,"actualizar",return_value=(self.wolf,None)):
                rapida = m.estimar_mcap_rapida("WOLF",895419)[0]
                detalle = m.snapshot_oficial("WOLF","Wolfspeed","Vigilancia",895419)
                self.assertAlmostEqual(rapida,59303177*25.80/1e6)
                self.assertEqual(detalle["mcap_m"],rapida)
                self.assertEqual(detalle["dil_txt"],"s/d")

    def test_captura_conserva_redondeos(self):
        d = leer(CAPTURA)
        cambios = {tk for tk,f in d["empresas"].items()
                   if conciliar(tk,f,d["fecha"])[0] != f["capital_m"]}
        self.assertEqual(cambios, {"WOLF","ELVA"})

    def test_no_usar_anticipos_o_umbrales(self):
        for p in ["WOLF-MICRON","ELVA-INFINITY","KRMN-THAAD","RIOT-ROCKDALE-AMD"]:
            self.assertIsNone(referencia(p,{},{}))

    def test_informe(self):
        md = informe()
        self.assertEqual(md+"\n",(RAIZ/"informes/CONTRASTE_EJECUCION.md").read_text(encoding="utf-8"))
        self.assertIn("776,0 | 20,1 %",md)
        self.assertEqual(md.count("| RIOT |"),1)
