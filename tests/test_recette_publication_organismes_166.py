"""Contrôle du lot publié 1.66 par comparaison avec l'instantané 1.65."""
import copy
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "a3d732cb5605555e94ac95b7cd682623b0e0d041"
# Instantané immuable du lot 1.66, conservé dans le dossier de recette via
# son empreinte ; après les lots suivants, utiliser le commit de publication
# propre au lot plutôt que de figer les effectifs du catalogue vivant.
class HierarchieCentrale166(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = json.loads(subprocess.check_output(
            ["git", "show", BASE + ":docs/data/organismes.json"], cwd=ROOT))
        cls.after = json.loads(subprocess.check_output(
            ["git", "show", "edd000ff73b5c28c71dcba8043b2445283e7b0c9"], cwd=ROOT))
        cls.b = {x["id"]: x for x in cls.before["authorities"]}
        cls.a = {x["id"]: x for x in cls.after["authorities"]}
        cls.br = {x["id"]: x for x in cls.before["relations"]}
        cls.ar = {x["id"]: x for x in cls.after["relations"]}

    def test_exact_export(self):
        blob = subprocess.check_output(
            ["git", "show", "edd000ff73b5c28c71dcba8043b2445283e7b0c9"], cwd=ROOT)
        self.assertEqual(hashlib.sha256(blob).hexdigest(),
                         "cd59d9a6cf2cf882ff944b5bdb697ea294f76e06aac1804239e29419f8cc86f5")

    def test_preservation_authorities(self):
        self.assertEqual(set(self.a) - set(self.b), {"SER-0203", "SER-0204"})
        self.assertTrue(set(self.b) <= set(self.a))
        for ident, old in self.b.items():
            a, b = copy.deepcopy(self.a[ident]), copy.deepcopy(old)
            if ident in ("SER-0037", "SER-0118"):
                for key in ("level_origin", "sector_origin"):
                    a["classification"].pop(key)
                    b["classification"].pop(key)
            self.assertEqual(a, b, ident)
        for key in ("locations", "aliases"):
            self.assertEqual(self.before[key], self.after[key])

    def test_relations(self):
        self.assertEqual(set(self.ar) - set(self.br), {"RSE-0261","RSE-0262","RSE-0263"})
        self.assertTrue(set(self.br) <= set(self.ar))
        for ident, old in self.br.items():
            self.assertEqual(self.ar[ident], dict(old, type="appartenance_ministerielle")
                             if ident == "RSE-0053" else old, ident)
        for ident, src, dst in (("RSE-0261","SER-0203","ORG-0023"),
                                ("RSE-0262","SER-0204","SER-0203"),
                                ("RSE-0263","SER-0037","SER-0204")):
            self.assertEqual(self.ar[ident], {"id":ident,"source":src,"target":dst,
                "type":"rattachement_service","start":"2010-01-13","end":None,"validation":"valide"})
