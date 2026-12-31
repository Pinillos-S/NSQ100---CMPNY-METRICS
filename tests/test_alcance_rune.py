import unittest

from herramientas import dossier_auditoria as d
from monitores import monitor_crypto_onchain as m


class AlcanceTests(unittest.TestCase):
    def test_solo_dex(self):
        cfg = d.ONCHAIN_ALIASES["RUNE"]
        padre = {"slug": "thorchain", "tvl": 100}
        dex = {"slug": "thorchain-dex", "tvl": 10}
        self.assertEqual(d._resolver_slugs_llama("RUNE", [padre, dex], cfg), [dex])
        self.assertEqual(d._grupos_fees(cfg, [padre, dex], [dex], "rune"), [("thorchain-dex", [])])
        self.assertEqual(m.claves_seguimiento("RUNE", cfg), [dex["slug"]])

    def test_sin_sustitucion(self):
        cfg = d.ONCHAIN_ALIASES["RUNE"]
        self.assertEqual(d._resolver_slugs_llama("RUNE", [{"slug":"thorchain"}], cfg), [])
        idx = {"thorchain": {"fees_30d": 123}}
        self.assertIsNone(m.resolver_llama(m.claves_seguimiento("RUNE", cfg), {}, idx, {}, {})["fees_30d"])
