"""Contrôle du pilote CA09 publié et de sa conservation historique."""
import json
from pathlib import Path
import sys
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from auditer_transition_personnes_ca09 import audit, read_base
from valider_catalogues_personnes import check

class TestPublicationCA09(unittest.TestCase):
    def test_strict_catalogues(self):
        self.assertEqual(check()["mode"], "PUBLIC_STRICT")

    def test_historical_conservation(self):
        p, b = [json.loads((ROOT / "docs/data" / filename).read_text(encoding="utf-8"))
                for filename in ("personnes.json", "personnes-articles.json")]
        # Le contrat d'audit 5I.4 reste inchangé : rejouer sur le témoin immuable
        # des 22 attestations ; le catalogue fonctionnel courant a son propre test.
        raw = subprocess.check_output(["git", "show",
            "de7e5937beacb6846e71a57bbf073542f9787374:docs/data/personnes-fonctions.json"], cwd=ROOT)
        import hashlib
        self.assertEqual(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                         "3b525044098f37e6100da9ae89df81be4a9ee88e")
        f = json.loads(raw)
        report = audit(read_base("personnes.json"), read_base("personnes-articles.json"), p, b, f)
        self.assertEqual(report["preservation_historique"], "OK")
        self.assertEqual(len(report["corrections_bnf"]), 3)
        self.assertEqual(len(report["corrections_doi"]), 41)
