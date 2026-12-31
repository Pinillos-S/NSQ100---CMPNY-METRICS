import copy
import unittest

from herramientas import clasificar


def registro_vacio():
    return {
        "schema_version": "1.2",
        "umbrales": {
            "CANDIDATA": 7.0,
            "VIGILANCIA_ALTA": 6.0,
            "VIGILANCIA_DEBIL": 4.0,
            "DESCARTADA": 0.0,
        },
        "rubricas": copy.deepcopy(clasificar.RUBRICAS_BASE),
        "activos": [],
    }


class RubricaCarrilesTests(unittest.TestCase):
    def test_carriles_a_y_c_tienen_descriptores_distintos(self):
        a = registro_vacio()["rubricas"]["A"]["criterios"]
        c = registro_vacio()["rubricas"]["C"]["criterios"]

        self.assertEqual([x["max"] for x in a], [3.0, 3.0, 2.0, 2.0])
        self.assertEqual([x["max"] for x in c], [3.0, 3.0, 2.0, 2.0])
        self.assertIn("minoritario", a[2]["nombre"].lower())
        self.assertIn("oferta", c[2]["nombre"].lower())
        self.assertIn("token", c[1]["nombre"].lower())
        self.assertIn("caja", a[0]["nombre"].lower())
        for carril in ("A", "C"):
            for criterio in registro_vacio()["rubricas"][carril]["criterios"]:
                escala = criterio["escala"]
                self.assertIn("0", escala)
                self.assertIn(str(int(criterio["max"])), escala)

    def test_validacion_de_subnotas_y_totales_por_carril(self):
        reg = registro_vacio()
        a, total_a = clasificar.validar_subnotas("A", {"c1": 3, "c2": 2, "c3": 1, "c4": 2}, reg)
        c, total_c = clasificar.validar_subnotas("C", {"c1": 2, "c2": 3, "c3": 1, "c4": 1}, reg)

        self.assertEqual(total_a, 8.0)
        self.assertEqual(total_c, 7.0)
        self.assertEqual(a["c3"], 1.0)
        self.assertEqual(c["c2"], 3.0)

    def test_subnota_por_encima_del_maximo_se_rechaza(self):
        with self.assertRaises(ValueError):
            clasificar.validar_subnotas(
                "C", {"c1": 3, "c2": 3, "c3": 3, "c4": 2}, registro_vacio()
            )


class UmbralesTests(unittest.TestCase):
    def test_limites_de_nivel_sin_huecos_ni_solapamientos(self):
        umbrales = registro_vacio()["umbrales"]
        casos = [
            (7.0, "CANDIDATA"),
            (6.999, "VIGILANCIA_ALTA"),
            (6.0, "VIGILANCIA_ALTA"),
            (5.999, "VIGILANCIA_DEBIL"),
            (4.0, "VIGILANCIA_DEBIL"),
            (3.999, "DESCARTADA"),
        ]
        for nota, esperado in casos:
            with self.subTest(nota=nota):
                self.assertEqual(clasificar.calcular_nivel(nota, "", umbrales), esperado)


class JustificacionTests(unittest.TestCase):
    def test_nota_manual_exige_justificacion(self):
        datos = {
            "vertical": "NASDAQ100",
            "ticker": "TEST",
            "estado_override": "AUTO",
            "nota_manual": 7.5,
        }
        with self.assertRaisesRegex(ValueError, "justificacion_nota"):
            clasificar.registrar_activo(registro_vacio(), datos)

    def test_nota_manual_justificada_queda_identificada(self):
        datos = {
            "vertical": "NASDAQ100",
            "ticker": "TEST",
            "estado_override": "AUTO",
            "nota_manual": 7.5,
            "justificacion_nota": "Nota heredada de análisis manual con evidencia archivada.",
        }
        nuevo, _ = clasificar.registrar_activo(registro_vacio(), datos)

        self.assertEqual(nuevo["metodo_nota"], "manual")
        self.assertEqual(nuevo["justificacion_nota"], datos["justificacion_nota"])
        self.assertEqual(nuevo["nota_total"], 7.5)
        self.assertEqual(nuevo["version_rubrica"], "1.2")

    def test_subnotas_decimales_exigen_justificacion(self):
        datos = {
            "vertical": "CRYPTO_ONCHAIN",
            "ticker": "TEST",
            "estado_override": "AUTO",
            "subnotas": {"c1": 2.5, "c2": 2, "c3": 1, "c4": 1},
        }
        with self.assertRaisesRegex(ValueError, "subnotas intermedias"):
            clasificar.registrar_activo(registro_vacio(), datos)

    def test_anclas_enteras_no_exigen_justificacion(self):
        datos = {
            "vertical": "NASDAQ100",
            "ticker": "TEST",
            "estado_override": "AUTO",
            "subnotas": {"c1": 3, "c2": 2, "c3": 1, "c4": 1},
        }
        nuevo, _ = clasificar.registrar_activo(registro_vacio(), datos)

        self.assertEqual(nuevo["metodo_nota"], "rubrica")
        self.assertEqual(nuevo["nota_total"], 7.0)
        self.assertEqual(nuevo["nivel"], "CANDIDATA")

    def test_subnotas_decimales_justificadas_se_aceptan(self):
        datos = {
            "vertical": "CRYPTO_ONCHAIN",
            "ticker": "TEST",
            "estado_override": "AUTO",
            "subnotas": {"c1": 2.5, "c2": 2, "c3": 1, "c4": 1},
            "justificacion_nota": "Valor intermedio por dependencia parcial de incentivos.",
        }
        nuevo, _ = clasificar.registrar_activo(registro_vacio(), datos)

        self.assertEqual(nuevo["metodo_nota"], "rubrica")
        self.assertEqual(nuevo["nota_total"], 6.5)
        self.assertEqual(nuevo["nivel"], "VIGILANCIA_ALTA")


class TrazabilidadMetricasTests(unittest.TestCase):
    def evidencia_verificada(self):
        return {
            "fuente": "10-Q, balance consolidado",
            "url": "https://www.sec.gov/Archives/edgar/data/example",
            "fecha_dato": "2026-09-30",
            "fecha_consulta": "2026-12-31",
            "tipo": "reportado",
            "estado": "verificado",
        }

    def test_evidencia_verificada_y_resumen(self):
        evidencia = self.evidencia_verificada()
        resultado = clasificar.validar_fuentes_metricas({"caja_m": 180.0}, {"caja_m": evidencia})

        self.assertEqual(resultado["caja_m"]["estado"], "verificado")
        activo = {"metricas": {"caja_m": 180.0}, "fuentes_metricas": resultado}
        self.assertEqual(clasificar.resumen_trazabilidad_metricas(activo), "1/1 verificadas · 0 pendientes · 0 inconsistentes")

    def test_metricas_sin_fuente_quedan_pendientes(self):
        reg = registro_vacio()
        nuevo, _ = clasificar.registrar_activo(reg, {
            "vertical": "SP500",
            "ticker": "TEST",
            "metricas": {"caja_m": 100.0},
        })

        self.assertEqual(nuevo["fuentes_metricas"]["caja_m"]["estado"], "pendiente")
        self.assertEqual(clasificar.resumen_trazabilidad_metricas(nuevo), "0/1 verificadas · 1 pendientes · 0 inconsistentes")

    def test_cambio_de_valor_sin_evidencia_invalida_la_anterior(self):
        reg = registro_vacio()
        nuevo, _ = clasificar.registrar_activo(reg, {
            "vertical": "SP500",
            "ticker": "TEST",
            "metricas": {"caja_m": 100.0},
            "fuentes_metricas": {"caja_m": self.evidencia_verificada()},
        })
        actualizado, _ = clasificar.registrar_activo(reg, {
            "vertical": "SP500",
            "ticker": "TEST",
            "metricas": {"caja_m": 85.0},
        })

        self.assertEqual(nuevo["fuentes_metricas"]["caja_m"]["estado"], "verificado")
        self.assertEqual(actualizado["fuentes_metricas"]["caja_m"]["estado"], "pendiente")
        self.assertIn("sin evidencia nueva", actualizado["fuentes_metricas"]["caja_m"]["observacion"])

    def test_fecha_invalida_se_rechaza(self):
        evidencia = self.evidencia_verificada()
        evidencia["fecha_dato"] = "30-09-2026"
        with self.assertRaisesRegex(ValueError, "AAAA-MM-DD"):
            clasificar.validar_fuentes_metricas({"caja_m": 100}, {"caja_m": evidencia})

    def test_url_no_http_se_rechaza_para_dato_verificado(self):
        evidencia = self.evidencia_verificada()
        evidencia["url"] = "file:///tmp/evidencia"
        with self.assertRaisesRegex(ValueError, "HTTP/HTTPS"):
            clasificar.validar_fuentes_metricas({"caja_m": 100}, {"caja_m": evidencia})

    def test_evidencia_para_metrica_desconocida_se_rechaza(self):
        with self.assertRaisesRegex(ValueError, "no corresponde"):
            clasificar.validar_fuentes_metricas(
                {"caja_m": 100},
                {"deuda_m": self.evidencia_verificada()},
            )

    def test_inconsistente_exige_observacion(self):
        evidencia = self.evidencia_verificada()
        evidencia["estado"] = "inconsistente"
        evidencia["observacion"] = ""
        with self.assertRaisesRegex(ValueError, "observación"):
            clasificar.validar_fuentes_metricas({"caja_m": 100}, {"caja_m": evidencia})

    def test_editar_sin_repuntuar_conserva_version_rubrica_anterior(self):
        reg = registro_vacio()
        reg["activos"] = [{
            "id": "NASDAQ100:TEST",
            "vertical": "NASDAQ100",
            "carril": "A",
            "ticker": "TEST",
            "nombre": "Test",
            "estado_override": "",
            "subnotas": {"c1": 2.0, "c2": 2.0, "c3": 1.0, "c4": 1.0},
            "nota_total": 6.0,
            "nivel": "VIGILANCIA_ALTA",
            "version_rubrica": "1.1",
            "metricas": {},
            "historial": [],
        }]
        nuevo, _ = clasificar.registrar_activo(reg, {
            "vertical": "NASDAQ100",
            "ticker": "TEST",
            "resumen": "Actualización de descripción, sin nueva puntuación.",
        })

        self.assertEqual(nuevo["nota_total"], 6.0)
        self.assertEqual(nuevo["version_rubrica"], "1.1")
        self.assertEqual(nuevo["metodo_nota"], "rubrica")


if __name__ == "__main__":
    unittest.main()
