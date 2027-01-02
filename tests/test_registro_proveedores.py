"""Series sintéticas aisladas del historial observado."""
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from herramientas import registro_proveedores as r

FIN = datetime(2027, 2, 3, 12, tzinfo=timezone.utc)


def serie(s, inicio, fin, tipo):
    puestos = {t: i for i, (t, _) in enumerate(r.COHORTE)}
    return {inicio: 100, fin: 100 - puestos.get(s, 0)}


class Registro(unittest.TestCase):
    def test_informe(self):
        self.assertEqual(r.informe(), r.SALIDA.read_text(encoding="utf-8"))
        self.assertEqual([t for t, _ in r.COHORTE], "TSSI AAON POWL AAOI TGEN EOSE SUPX NVTS".split())

    def test_antes_de_registro(self):
        with self.assertRaises(ValueError):
            r.contraste(datetime(2027, 1, 2, 23, tzinfo=timezone.utc), serie)

    def test_sin_anticipar_cierre(self):
        proveedor = Mock(side_effect=serie)
        x = r.contraste(datetime(2027, 1, 5, 23, tzinfo=timezone.utc), proveedor)
        proveedor.assert_not_called()
        self.assertTrue(all(f["estado"] == "pendiente" for f in x["resumen"]))

    def test_fechas_y_serie_comun(self):
        proveedor = Mock(side_effect=serie)
        x = r.contraste(FIN, proveedor)
        self.assertEqual(proveedor.call_count, 11)
        filas = x["detalle"]["TSSI"]["filas"]
        self.assertEqual(filas[0]["base"], "2027-01-04")
        self.assertEqual([f["fin"] for f in filas], ["2027-01-05", "2027-01-11", "2027-02-02"])
        self.assertEqual(x["resumen"][2]["saldo"], 28)
        self.assertNotIn("saldo", x["resumen"][0])

    def test_orden_inverso(self):
        def inversa(*args):
            return {d: 200-v for d, v in serie(*args).items()}
        self.assertEqual(r.contraste(FIN, inversa)["resumen"][2]["saldo"], -28)

    def test_empates_tras_restar_sector(self):
        def sector(s, inicio, fin, tipo):
            return {inicio: 100, fin: 110 if s in {"XLK", "TSSI", "AAOI", "NVTS", "SUPX"} else 90}
        f = r.contraste(FIN, sector)["resumen"][2]
        self.assertEqual((f["empates"], f["saldo"]), (28, 0))

    def test_sin_supervivencia_selectiva(self):
        def falta(s, *args):
            if s == "SUPX":
                raise OSError()
            return serie(s, *args)
        x = r.contraste(FIN, falta)
        self.assertEqual(x["errores"], {"SUPX": "OSError"})
        self.assertEqual(x["resumen"][2], dict(sesiones=20, cobertura=7, estado="incompleta"))

    def test_referencia_invalida(self):
        def falta(s, inicio, fin, tipo):
            return {inicio: 100, fin: float("nan")} if s == "SPY" else serie(s, inicio, fin, tipo)
        self.assertEqual(r.contraste(FIN, falta)["resumen"][2]["cobertura"], 0)
