"""Non-régression du lot 1.67A : instantanés immuables, indépendants du catalogue vivant."""
import copy
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "edd000ff73b5c28c71dcba8043b2445283e7b0c9"
CANDIDATE = "2e883971c37ab0e74cd627a76db3bba6081fe7d5"
REPORT = ROOT / "recette/organismes/hierarchie-historique/rapport_parite_167A.json"
NEW = {
    "SER-0205": ("Direction du patrimoine", "1978", "1998"),
    "SER-0206": ("Direction de l’architecture", "1996", "1998"),
    "SER-0207": ("Direction de l’architecture et du patrimoine", "1998", "2010-01-12"),
    "SER-0208": ("Service de la connaissance, de la conservation et de la création", "1998", "2001"),
}
REL = {
    "RSE-0264": ("SER-0205", "ORG-0023", "rattachement_service", "1978", "1998"),
    "RSE-0265": ("SER-0206", "ORG-0023", "rattachement_service", "1996", "1998"),
    "RSE-0266": ("SER-0207", "ORG-0023", "rattachement_service", "1998", "2010-01-12"),
    "RSE-0267": ("SER-0208", "SER-0207", "rattachement_service", "1998", "2001"),
    "RSE-0268": ("SER-0205", "SER-0207", "fusion_constitutive", "1998", None),
    "RSE-0269": ("SER-0206", "SER-0207", "fusion_constitutive", "1998", None),
    "RSE-0270": ("SER-0037", "SER-0205", "rattachement_service", "1981", "1998"),
    "RSE-0271": ("SER-0037", "SER-0208", "rattachement_service", "1998", "2001"),
    "RSE-0272": ("SER-0037", "SER-0207", "rattachement_service", "2001", "2004-11-30"),
}
ORIGINS = {"SER-0037", "SER-0118"}

class HierarchieHistorique167A(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.check_output(["git", "show", CANDIDATE], cwd=ROOT)
        cls.after = json.loads(cls.raw)
        cls.before = json.loads(subprocess.check_output(["git", "show", BASE], cwd=ROOT))
        cls.report = json.loads(REPORT.read_bytes())
        cls.a = {x["id"]: x for x in cls.after["authorities"]}
        cls.b = {x["id"]: x for x in cls.before["authorities"]}
        cls.ar = {x["id"]: x for x in cls.after["relations"]}
        cls.br = {x["id"]: x for x in cls.before["relations"]}

    def test_exact_export(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), self.report["export_sha256"])
        self.assertEqual(self.after["provenance"]["source_sha256"], self.report["candidate_sha256"])
        self.assertEqual(self.before["provenance"]["source_sha256"], self.report["base_sha256"])
        self.assertEqual(self.after["totals"], self.report["candidate_totals"])
        self.assertEqual(self.before["totals"], self.report["base_totals"])

    def test_authorities(self):
        self.assertEqual(len(self.a), 957)
        self.assertEqual(len(self.b), 953)
        self.assertEqual(set(self.a)-set(self.b), set(NEW))
        self.assertTrue(set(self.b) <= set(self.a))
        for ident, old in self.b.items():
            a, b = copy.deepcopy(self.a[ident]), copy.deepcopy(old)
            if ident in ORIGINS:
                new = a["classification"].pop("sector_origin")
                prev = b["classification"].pop("sector_origin")
                self.assertEqual(new["method"], prev["method"])
                self.assertEqual(new["corroborated_by"]["org_ids"], ["ORG-0023"])
                self.assertEqual(set(new["corroborated_by"]["relation_ids"]),
                                 set(prev["corroborated_by"]["relation_ids"]) |
                                 {"RSE-0264","RSE-0266","RSE-0267","RSE-0270","RSE-0271","RSE-0272"})
            self.assertEqual(a,b,ident)
        for ident,(label,start,end) in NEW.items():
            a = self.a[ident]
            self.assertEqual(a["names"]["preferred"],label)
            self.assertEqual((a["activity"]["active"],a["activity"]["start"],a["activity"]["end"]),(False,start,end))
            self.assertTrue(a["validation"]["established"] and a["presentation"]["visible"])
            self.assertEqual((a["kind"],a["classification"]["sector"],a["classification"]["level"]),("SER","public","national"))
            self.assertEqual(a["classification"]["level_origin"]["method"],"inherited_historical")

    def test_relations(self):
        self.assertEqual(len(self.ar),613)
        self.assertEqual(len(self.br),604)
        self.assertEqual(set(self.ar)-set(self.br),set(REL))
        for ident, old in self.br.items():
            self.assertEqual(self.ar[ident],old)
        for ident,(src,dst,typ,start,end) in REL.items():
            self.assertEqual(self.ar[ident],dict(id=ident,source=src,target=dst,type=typ,start=start,end=end,validation="valide"))
        for key in ("locations","aliases"):
            self.assertEqual(self.before[key],self.after[key])
