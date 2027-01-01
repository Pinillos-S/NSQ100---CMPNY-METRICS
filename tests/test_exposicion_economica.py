import json
import unittest
from datetime import date
from decimal import Decimal
from herramientas.exposicion_economica import RAIZ, informe, fichas


class ExposicionTests(unittest.TestCase):
    def setUp(self):
        self.corte = date(2027, 1, 1)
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

    def test_inventario_sin_crear_eventos(self):
        previo = informe(date(2026,12,31))
        self.assertIn("3 proyectos con ficha", previo)
        self.assertNotIn("## HUT", previo)
        actual = informe(self.corte)
        self.assertIn("13 proyectos con ficha", actual)
        self.assertNotIn("Proyectos sin ficha", actual)
        self.assertEqual(informe(self.corte, "Amazon").count("## XE"), 2)
        google = informe(self.corte, "Google")
        self.assertEqual(google.count("## HUT"), 1)
        self.assertNotIn("RIOT", google)

    def test_corsicana_escala_y_coste(self):
        r = self.resultados()["RIOT-CORSICANA"]
        self.assertEqual(r["anual"], Decimal("1419.6"))
        self.assertEqual(r["fase1_m"], 624)
        self.assertEqual(r["tope_m"], 3640)
        self.assertEqual(round(r["escala_capital_pct"],1), Decimal("22.3"))
        self.assertEqual(round(r["escala_ventas_pct"],1), Decimal("196.1"))

    def test_no_sumar_opciones_ni_asignar_totales(self):
        r = self.resultados()
        self.assertEqual(r["RIOT-ROCKDALE-AMD"]["firme"], 50)
        self.assertEqual(r["RIOT-ROCKDALE-AMD"]["potencial"], 200)
        self.assertEqual(r["ONDS-PALANTIR"], {})
        self.assertEqual(set(r["KRMN-THAAD"]), {"contratacion_ventas"})
        self.assertEqual(r["XE-INDIANA"]["mwe_unidad"], 80)
        self.assertEqual(r["XE-WASHINGTON"]["mwe_unidad"], 80)

    def test_monedas_locales(self):
        r = self.resultados()
        self.assertEqual(round(r["AZAD-GEV"]["escala_fy"],2), Decimal("1.59"))
        self.assertEqual(round(r["PEPTIDREAM-LLY"]["escala_fy_pct"],1), Decimal("56.8"))
        self.assertNotIn("Capitalización", informe(self.corte, "Eli Lilly"))

    def test_inconsistencias(self):
        for proyecto, campo in [("WOLF-MICRON","anual_m"), ("RIOT-CORSICANA","fase3"),
                                ("HUT-RIVER-BEND","capital_m")]:
            dato = next(f["datos"][campo] for f in self.datos if f["proyecto"] == proyecto)
            original = dato[0]
            dato[0] = 0
            with self.subTest(proyecto=proyecto), self.assertRaises(ValueError):
                self.resultados()
            dato[0] = original
