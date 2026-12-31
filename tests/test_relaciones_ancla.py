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
        salida = informe(seleccionar(self.proyectos, self.activos, self.corte), self.corte)
        self.assertEqual(self.proyectos, previo)
        self.assertEqual(salida + "\n", (self.raiz/"informes/RELACIONES_ANCLA.md").read_text(encoding="utf-8"))
