import json
import unittest
from datetime import date
from decimal import Decimal
from herramientas.exposicion_economica import RAIZ, informe, fichas


class ExposicionTests(unittest.TestCase):
    def setUp(self):
        self.corte = date(2026, 12, 31)
        self.datos = json.loads((RAIZ/"datos/exposicion_economica.json").read_text(encoding="utf-8"))
        self.cruces = [({"ancla": "prueba"}, {"id": d["proyecto"]}, {"canal": "contexto"}, "")
                       for d in self.datos]

    def resultados(self):
        return {f["proyecto"]: r for f, _, _, r in fichas(self.datos, self.cruces, self.corte)}

    def test_informe(self):
        self.assertEqual(informe(self.corte)+"\n", (RAIZ/"informes/EXPOSICION_ECONOMICA.md").read_text(encoding="utf-8"))

    def test_un_proyecto_para_dos_anclas(self):
        self.assertEqual(informe(self.corte).count("## WULF"), 1)
        self.assertEqual(informe(self.corte, "Google").count("## WULF"), 1)
        self.assertNotIn("## IREN", informe(self.corte, "Google"))

    def test_cupon_y_escenario_sin_cambio(self):
        r = self.resultados()["WULF-JUSTIFIED"]
        self.assertEqual(r["cupon_anual"], Decimal("538.125"))
        self.assertEqual(r["delta_anual"], Decimal("88.59375"))
        self.assertEqual(r["noi_total"], 16429)
        d = next(p["datos"] for p in self.datos if p["proyecto"] == "WULF-JUSTIFIED")
        d["cupon_pct"][0] = d["tasa_modelo_pct"][0]
        self.assertEqual(self.resultados()["WULF-JUSTIFIED"]["delta_anual"], 0)

    def test_anticipo_incluido(self):
        r = self.resultados()["IREN-HORIZON"]
        self.assertEqual(r["media_contrato"], 1940)
        self.assertEqual(r["anticipo_incluido"], 1940)
        self.assertEqual(round(r["peso_linea_pct"], 1), Decimal("28.5"))

    def test_umbral_no_se_convierte_en_ventas(self):
        r = self.resultados()["ELVA-INFINITY"]
        self.assertEqual(set(r), {"escala_umbral", "caja_libre"})
        self.assertEqual(r["caja_libre"], Decimal("8.8"))

    def test_no_anticipar(self):
        self.corte = date(2026, 12, 30)
        self.assertFalse(self.resultados())
        self.assertNotIn("## WULF", informe(self.corte))

    def test_fuente_futura(self):
        self.datos[0]["fuentes"]["contrato"][0] = "2027-01-01"
        with self.assertRaises(ValueError):
            self.resultados()

    def test_dato_desconocido(self):
        self.datos[0]["datos"]["ventas_q_m"][0] = None
        with self.assertRaises(ValueError):
            self.resultados()

    def test_no_duplicar(self):
        self.datos.append(self.datos[0])
        with self.assertRaises(ValueError):
            self.resultados()
