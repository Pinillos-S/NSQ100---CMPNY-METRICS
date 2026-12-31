import json
import unittest
from datetime import date
from pathlib import Path

from herramientas.eventos_ancla import cruzar, informe


class EventosTests(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(__file__).resolve().parents[1]
        def leer(nombre):
            return json.loads((self.raiz / "datos" / nombre).read_text(encoding="utf-8"))
        self.eventos = leer("eventos_ancla.json")
        self.proyectos = leer("relaciones_ancla.json")
        self.activos = leer("registro_clasificacion.json")["activos"]
        self.corte = date(2026, 12, 31)

    def filas(self, ancla=None):
        return cruzar(self.eventos, self.proyectos, self.activos, self.corte, ancla)

    def test_informe(self):
        filas = self.filas()
        self.assertEqual(informe(filas, self.corte) + "\n",
                         (self.raiz / "informes/EVENTOS_ANCLA.md").read_text(encoding="utf-8"))
        self.assertEqual(len({p["id"] for _, p, _, _ in filas}), 3)
        self.assertEqual([f[-1] for f in filas], ["Retrospectivo"] * 4)

    def test_no_anticipar_registro(self):
        self.corte = date(2026, 12, 30)
        self.assertEqual(self.filas(), [])

    def test_fecha_y_retraso(self):
        e = self.filas(" google ")[0][0]
        self.eventos = [e]
        e["registro"] = e["publicacion"] = "2026-12-31"
        self.assertEqual(self.filas()[0][-1], "Retrospectivo")
        self.corte = date(2027, 1, 2)
        e["registro"] = e["publicacion"] = "2027-01-01"
        self.assertIn("Relación previa", self.filas()[0][-1])
        e["registro"] = "2027-01-02"
        self.assertEqual(self.filas()[0][-1], "Registro tardío")

    def test_evitar_doble_renta(self):
        self.filas("Google")[0][2]["canal"] = "renta_condicionada"
        with self.assertRaises(ValueError):
            self.filas()

    def test_marco_no_es_pedido(self):
        self.filas("Amazon")[0][2]["canal"] = "pedido"
        with self.assertRaises(ValueError):
            self.filas()

    def test_duplicado(self):
        self.eventos.append(self.eventos[0])
        with self.assertRaises(ValueError):
            self.filas()

    def test_doble_imputacion(self):
        impactos = self.eventos[0]["impactos"]
        impactos.append(impactos[0])
        with self.assertRaises(ValueError):
            self.filas()

    def test_sin_refutacion(self):
        self.eventos[0]["impactos"][0]["refutacion"] = " "
        with self.assertRaises(ValueError):
            self.filas()
