import json
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

from herramientas.relaciones_ancla import seleccionar, informe


class PilotoTests(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(__file__).resolve().parents[1]
        self.proyectos = json.loads((self.raiz/"datos/relaciones_ancla.json").read_text(encoding="utf-8"))
        self.activos = json.loads((self.raiz/"datos/registro_clasificacion.json").read_text(encoding="utf-8"))["activos"]
        self.corte = date(2026, 12, 31)

    def test_google_no_duplica_el_arrendamiento(self):
        resultado = seleccionar(self.proyectos, self.activos, self.corte, " google ")
        ficha = next(p for p in resultado if p["id"] == "WULF-JUSTIFIED")
        self.assertEqual({e["nombre"]: e["rol"] for e in ficha["partes"]},
                         {"Google": "respaldo_crediticio", "Anthropic": "arrendatario"})

    def test_no_anticipar_el_alta(self):
        p = self.proyectos[0]
        self.assertFalse(seleccionar([p], self.activos, date(2026, 12, 30)))

    def test_rechazar_duplicado_con_otro_id(self):
        p = deepcopy(self.proyectos[0])
        p["id"] = "otro"
        with self.assertRaises(ValueError):
            seleccionar(self.proyectos + [p], self.activos, self.corte)

    def test_fecha_invalida(self):
        self.proyectos[0]["publicacion"] = "2027-01-01"
        with self.assertRaises(ValueError):
            seleccionar(self.proyectos, self.activos, self.corte)

    def test_reproducir_informe_sin_mutar(self):
        previo = deepcopy(self.proyectos)
        corte = date(2027, 1, 1)
        salida = informe(seleccionar(self.proyectos, self.activos, corte), corte)
        self.assertEqual(self.proyectos, previo)
        self.assertEqual(salida + "\n", (self.raiz/"informes/RELACIONES_ANCLA.md").read_text(encoding="utf-8"))

    def test_amazon_dos_proyectos_un_par(self):
        from herramientas.radar_anclas import pares
        proyectos = seleccionar(self.proyectos, self.activos, self.corte, "Amazon")
        xe = [p for p in proyectos if p["ticker"] == "XE"]
        self.assertEqual({p["id"] for p in xe}, {"XE-WASHINGTON", "XE-INDIANA"})
        self.assertTrue(all(p["partes"][0]["rol"] == "financiacion_desarrollo" for p in xe))
        relaciones = list(pares(self.activos, xe))
        self.assertEqual(sum(t == "XE" and n == "Amazon" for t, n, *_ in relaciones), 1)
        self.assertIn("Pares empresa y contraparte: 1.", informe(xe, self.corte))

    def test_hut_separa_arrendamiento_y_respaldo(self):
        p = next(p for p in self.proyectos if p["id"] == "HUT-RIVER-BEND")
        self.assertEqual({x["nombre"]: x["rol"] for x in p["partes"]},
                         {"Google": "respaldo_crediticio", "Fluidstack": "arrendatario"})

    def test_radar_cubre_las_partes_documentadas(self):
        from herramientas.radar_anclas import pares
        radar = {(t, n) for t, n, origen, *_ in pares(self.activos, self.proyectos)
                 if origen == "proyecto documentado"}
        self.assertEqual(radar, {(p["ticker"], x["nombre"]) for p in self.proyectos for x in p["partes"]})
        self.assertTrue({("RIOT", "Anthropic"), ("RIOT", "AMD"), ("KRMN", "Lockheed Martin"),
                         ("WOLF", "Micron")}.issubset(radar))
