"""HIST08.26 : delta exact de neuf ajouts ORCID et un retrait HAL visé."""
import csv
import json
import re
import unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_25_snapshot import snapshot_bytes, snapshot_json
from hist08_26_snapshot import snapshot_bytes as hist08_26_bytes, snapshot_json as hist08_26_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_26_json(path)
def orcid_ok(v):
    if not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]",v):return False
    s=v.replace("-","");total=0
    for c in s[:-1]:total=(total+int(c))*2
    check=(12-total%11)%11
    return s[-1]==("X" if check==10 else str(check))

class TestHist0826Publication(unittest.TestCase):
    def test_exact_delta(self):
        path="docs/data/personnes.json"
        expected=snapshot_json(path)
        byid={p["id"]:p for p in expected["authorities"]}
        used={(k,v.casefold()) for p in byid.values() for k,v in p["identifiers"].items()}
        self.assertEqual(len(used),8041)
        with (ROOT/"recette/personnes/HIST08_26_ALIGNEMENTS.tsv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),10)
        self.assertEqual(len({r["per"] for r in rows}),10)
        self.assertEqual(Counter(r["referentiel"] for r in rows),{"orcid":9,"idhal":1})
        self.assertEqual(Counter(r["decision"] for r in rows),{"AJOUT":9,"RETRAIT_HOMONYME_VISE":1})
        for row in rows:
            person=byid[row["per"]]; k=row["referentiel"]; v=row["apres"]
            self.assertEqual(person["name"],row["nom"])
            self.assertEqual(person["identifiers"]["idref"],row["idref"])
            self.assertTrue(row["source"].startswith("https://"))
            self.assertTrue(row["preuve"])
            if row["decision"]=="AJOUT":
                self.assertEqual(row["avant"],"")
                self.assertNotIn(k,person["identifiers"])
                self.assertNotIn((k,v.casefold()),used)
                self.assertEqual(k,"orcid")
                self.assertTrue(orcid_ok(v),row)
                person["identifiers"][k]=v
                used.add((k,v.casefold()))
            else:
                self.assertEqual((row["per"],k,row["avant"],v),("PER-001565","idhal","patrice-brun",""))
                self.assertEqual(person["identifiers"][k],row["avant"])
                self.assertIn("Nicolas Coquet",row["preuve"])
                del person["identifiers"][k]
                used.remove((k,row["avant"].casefold()))
        self.assertEqual(read(path),expected)
        self.assertEqual(len(used),8049)
        self.assertNotIn("idhal",byid["PER-001565"]["identifiers"])
        self.assertNotIn("orcid",byid["PER-001565"]["identifiers"])

    def test_manifest_and_conservation(self):
        path="docs/data/manifest.json"
        expected=snapshot_json(path)
        expected["modules"]["personnes"]["revision_alignements"]="HIST08.26"
        self.assertEqual(read(path),expected)
        for path in ("docs/data/personnes-articles.json","docs/data/personnes-chronologie-adlfi.json",
                     "docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json",
                     "docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json",
                     "docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css",
                     "recette/personnes/HIST08_25_ALIGNEMENTS.tsv","recette/personnes/HIST08_25_notes.md",
                     "recette/personnes/HIST08_24_SCISSION.tsv","recette/personnes/HIST08_24_notes.md"):
            self.assertEqual(hist08_26_bytes(path),snapshot_bytes(path),path)

    def test_historical_schema_and_ids(self):
        p=read("docs/data/personnes.json")
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(p)
        people=p["authorities"]
        values=[(k,v.casefold()) for a in people for k,v in a["identifiers"].items()]
        self.assertEqual(len(values),len(set(values)))
        self.assertEqual(len(values),8049)
        self.assertEqual(p["totals"],{"authorities":1649,"contributions":1980,"notices":1779})
        self.assertEqual(len({a["id"] for a in people}),1649)
        self.assertEqual([a["id"] for a in people if a["name"]=="Jean Lassus"],["PER-000488","PER-001649"])

if __name__=="__main__":unittest.main()
