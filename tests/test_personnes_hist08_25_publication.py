"""HIST08.25 : rejeu strict des ajouts documentés, sans toucher aux données antérieures."""
import csv
import json
import re
import unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_24_snapshot import snapshot_bytes, snapshot_json
from hist08_25_snapshot import snapshot_bytes as hist08_25_bytes, snapshot_json as hist08_25_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_25_json(path)
def orcid_ok(v):
    if not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]",v):return False
    s=v.replace("-","");total=0
    for c in s[:-1]:total=(total+int(c))*2
    check=(12-total%11)%11
    return s[-1]==("X" if check==10 else str(check))

class TestHist0825Publication(unittest.TestCase):
    def test_exact_delta(self):
        path="docs/data/personnes.json"
        expected=snapshot_json(path)
        byid={p["id"]:p for p in expected["authorities"]}
        used={(k,v.casefold()) for p in byid.values() for k,v in p["identifiers"].items()}
        with (ROOT/"recette/personnes/HIST08_25_ALIGNEMENTS.tsv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),13)
        self.assertEqual(len({r["per"] for r in rows}),11)
        self.assertEqual(Counter(r["referentiel"] for r in rows),{"orcid":8,"bnf":3,"idhal":2})
        for row in rows:
            person=byid[row["per"]]; k=row["referentiel"]; v=row["apres"]
            self.assertEqual(person["name"],row["nom"])
            self.assertEqual(person["identifiers"]["idref"],row["idref"])
            self.assertEqual(row["avant"],"")
            self.assertNotIn(k,person["identifiers"])
            self.assertNotIn((k,v.casefold()),used)
            self.assertTrue(row["source"].startswith("https://"))
            self.assertTrue(row["preuve"])
            if k=="orcid":self.assertTrue(orcid_ok(v),row)
            elif k=="bnf":self.assertRegex(v,r"^cb\d{8}[0-9bcdfghjkmnpqrstvwxz]$")
            elif k=="idhal":self.assertRegex(v,r"^[a-z0-9-]+$")
            person["identifiers"][k]=v
            used.add((k,v.casefold()))
        self.assertEqual(read(path),expected)
        self.assertEqual(len(used),8041)

    def test_manifest_and_conservation(self):
        path="docs/data/manifest.json"
        expected=snapshot_json(path)
        expected["modules"]["personnes"]["revision_alignements"]="HIST08.25"
        self.assertEqual(read(path),expected)
        for path in ("docs/data/personnes-articles.json","docs/data/personnes-chronologie-adlfi.json",
                     "docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json",
                     "docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json",
                     "docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css",
                     "recette/personnes/HIST08_24_SCISSION.tsv","recette/personnes/HIST08_24_notes.md"):
            self.assertEqual(hist08_25_bytes(path),snapshot_bytes(path),path)

    def test_historical_schema_and_ids(self):
        p=read("docs/data/personnes.json")
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(p)
        people=p["authorities"]
        values=[(k,v.casefold()) for a in people for k,v in a["identifiers"].items()]
        self.assertEqual(len(values),len(set(values)))
        self.assertEqual(len(values),8041)
        self.assertEqual(p["totals"],{"authorities":1649,"contributions":1980,"notices":1779})
        self.assertEqual(len({a["id"] for a in people}),1649)
        self.assertEqual([a["id"] for a in people if a["name"]=="Jean Lassus"],["PER-000488","PER-001649"])

if __name__=="__main__":unittest.main()
