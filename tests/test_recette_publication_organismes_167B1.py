"""Contrat immuable du lot 1.67B1, comparé au catalogue 1.67A."""
import copy
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "2e883971c37ab0e74cd627a76db3bba6081fe7d5"
CANDIDATE = "32320ccca92c0cf84167a8a0d698db1ec01a2ff3"
REPORT = ROOT / "recette/organismes/hierarchie-historique/rapport_parite_167B1.json"
CHAIN = ["RSE-0261","RSE-0262","RSE-0263","RSE-0264","RSE-0266","RSE-0267","RSE-0270","RSE-0271","RSE-0272"]
NEW = [
    ("RSE-0273","SER-0151","1981","1996-01-10"),
    ("RSE-0274","SER-0152","1981","1996-01-10"),
    ("RSE-0275","SER-0118","1981","2004-11-30"),
    ("RSE-0276","SER-0083","1996-01-11","2004-11-30"),
    ("RSE-0277","SER-0209","1984","1996"),
    ("RSE-0278","SER-0209","1998","2004-11-30"),
]

class ServicesSpecialises167B1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.check_output(["git","show",CANDIDATE],cwd=ROOT)
        cls.after = json.loads(cls.raw)
        cls.before = json.loads(subprocess.check_output(["git","show",BASE],cwd=ROOT))
        cls.report = json.loads(REPORT.read_bytes())
        cls.a = {x["id"]: x for x in cls.after["authorities"]}
        cls.b = {x["id"]: x for x in cls.before["authorities"]}
        cls.ar = {x["id"]: x for x in cls.after["relations"]}
        cls.br = {x["id"]: x for x in cls.before["relations"]}

    def test_exact_export(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(),self.report["export_sha256"])
        self.assertEqual(self.after["provenance"]["source_sha256"],self.report["candidate_sha256"])
        self.assertEqual(self.before["provenance"]["source_sha256"],self.report["base_sha256"])
        self.assertEqual(self.after["totals"],self.report["candidate_totals"])
        self.assertEqual(self.before["totals"],self.report["base_totals"])
        self.assertEqual(len(self.a),958)
        self.assertEqual(len(self.ar),619)

    def test_exact_authority_delta(self):
        expected = copy.deepcopy(self.b)
        def origins(ids):
            return {"method":"explicit","field":"Services.secteur_institutionnel","corroborated_by":{"org_ids":["ORG-0023"],"relation_ids":ids}}
        expected["SER-0118"]["classification"]["sector_origin"]["corroborated_by"]["relation_ids"].append("RSE-0275")
        expected["SER-0083"]["activity"]["start"]="1996-01-11"
        expected["SER-0083"]["classification"]["sector_origin"]=origins(["RSE-0105"]+CHAIN+["RSE-0276"])
        for ident,rel in (("SER-0151","RSE-0273"),("SER-0152","RSE-0274")):
            x=expected[ident]
            x["activity"]["end"]="1996-01-10"
            x["classification"]["level_origin"]={"method":"explicit","field":"Services.echelon_institutionnel"}
            x["classification"]["sector_origin"]=origins(CHAIN+[rel])
        h=expected["SER-0151"]["names"]["history"][0]
        self.assertEqual(h["id"],"HIS-SER-0008")
        h["end"]="1996-01-10"
        h["source"]+=" ; https://www.legifrance.gouv.fr/loda/id/LEGITEXT000005620135"
        x=expected["SER-0152"]
        x["names"]["history"].append(dict(id="HIS-SER-0099",label=x["names"]["preferred"],type="variante",start=None,end=None,validation="valide",source="Catalogue AdlFI 1.67A, commit c378b16e8ab4c608d2f5ea63ba6ad24cd4654f07 ; Arrêté 23/01/1980, JORF 22/02/1980 N.C. p.1989, art.1–3 (fac-similé collationné)",acronym=None))
        x["names"]["preferred"]="Centre national de recherches archéologiques subaquatiques"
        cn=copy.deepcopy(x)
        cn["id"]="SER-0209"
        cn["names"].update(preferred="Centre national d’archéologie urbaine",acronym="CNAU",history=[])
        cn["activity"].update(start="1984",end="2016")
        cn["geography"]["cities_label"]="Tours"
        cn["classification"]["sector_origin"]=origins(CHAIN+["RSE-0277","RSE-0278"])
        expected["SER-0209"]=cn
        self.assertEqual(set(expected),set(self.a))
        for ident,entry in expected.items():
            self.assertEqual(entry,self.a[ident],ident)
        for key in ("locations","aliases"):
            self.assertEqual(self.before[key],self.after[key])

    def test_exact_relation_delta(self):
        expected=copy.deepcopy(self.br)
        for ident in ("RSE-0130","RSE-0131"):
            expected[ident]["start"]="1996-01-11"
        expected["RSE-0133"]["start"]="2010-01-13"
        for ident in ("RSE-0259","RSE-0260"):
            expected[ident].update(type="appartenance_ministerielle",end="1996-01-10")
        for ident,source,start,end in NEW:
            expected[ident]=dict(id=ident,source=source,target="SER-0037",type="rattachement_service",start=start,end=end,validation="valide")
        self.assertEqual(set(expected),set(self.ar))
        for ident,entry in expected.items():
            self.assertEqual(entry,self.ar[ident],ident)
