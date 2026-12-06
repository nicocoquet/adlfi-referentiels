"""Contrôle du pilote CA09 publié et de sa conservation historique."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from auditer_transition_personnes_ca09 import audit, read_base
from valider_catalogues_personnes import check

class TestPublicationCA09(unittest.TestCase):
    def test_strict_catalogues(self):
        self.assertEqual(check()["mode"], "PUBLIC_STRICT")

    def test_historical_conservation(self):
        p, b, f = [json.loads((ROOT / "docs/data" / filename).read_text(encoding="utf-8"))
                   for filename in ("personnes.json", "personnes-articles.json", "personnes-fonctions.json")]
        report = audit(read_base("personnes.json"), read_base("personnes-articles.json"), p, b, f)
        self.assertEqual(report["preservation_historique"], "OK")
        self.assertEqual(len(report["corrections_bnf"]), 3)
        self.assertEqual(len(report["corrections_doi"]), 41)
