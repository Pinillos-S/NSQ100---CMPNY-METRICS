import unittest

from herramientas import compromisos as c


class PlazosSEC(unittest.TestCase):
    def test_promedio_de_precios_no_es_vencimiento(self):
        texto = ("Subject to approval, an award of $6 million based on the average "
                 "closing price over twenty trading days ending on March 3, 2026.")
        self.assertEqual(c.clausulas(texto), [(texto, "")])

    def test_plazo_real_tras_valoracion(self):
        texto = ("Average closing prices over days ending on March 3, 2026. "
                 "Closing will occur on April 20, 2026.")
        self.assertEqual(c.FECHA.search(texto)[1], "April 20, 2026")

    def test_prorroga_en_anexo_tiene_prioridad(self):
        previo = "The parties entered into an amendment to their existing facility. " * 3
        fecha = "The amendment extends the maturity date from December 31, 2026 to February 28, 2027."
        citas = c.citas_avance([previo, previo, fecha])
        self.assertEqual(citas[0], fecha)
        self.assertLessEqual(len(citas), 3)

    def test_fecha_no_se_trunca(self):
        texto = "The parties " + "under the loan agreement " * 18 + "extended the maturity date to May 1, 2027."
        self.assertIn("May 1, 2027", c.citas_avance([texto])[0])
