"""HIST08.27 : delta exact des identifiants qualifiés et homonymies visées."""
import csv,json,re,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_26_snapshot import snapshot_bytes,snapshot_json
from hist08_27_snapshot import snapshot_bytes as hist08_27_bytes, snapshot_json as hist08_27_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_27_json(path)
def orcid_ok(v):
    if not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]",v):return False
    s=v.replace("-","");total=0
    for c in s[:-1]:total=(total+int(c))*2
    z=(12-total%11)%11
    return s[-1]==("X" if z==10 else str(z))
EXACT = {('PER-000270', 'idhal'): ('vincent-guichard', 'vincentguichard'),
 ('PER-000520', 'orcid'): ('', '0000-0002-1246-0608'),
 ('PER-000560', 'orcid'): ('', '0009-0009-2769-2725'),
 ('PER-000567', 'orcid'): ('', '0000-0002-0266-6442'),
 ('PER-000586', 'orcid'): ('0000-0002-6052-2770', ''),
 ('PER-000622', 'orcid'): ('', '0000-0003-3184-0793'),
 ('PER-000644', 'orcid'): ('', '0009-0005-4129-9664'),
 ('PER-000681', 'orcid'): ('', '0009-0000-5859-1446'),
 ('PER-000815', 'idref'): ('113185723', '282145974'),
 ('PER-000815', 'openedition'): ('461434', ''),
 ('PER-000815', 'orcid'): ('0000-0002-1271-9392', ''),
 ('PER-000815', 'persee'): ('37455', ''),
 ('PER-000847', 'orcid'): ('', '0009-0002-7096-0835'),
 ('PER-000946', 'orcid'): ('', '0000-0002-5462-4754'),
 ('PER-001115', 'orcid'): ('', '0009-0005-0840-2877'),
 ('PER-001253', 'orcid'): ('', '0009-0008-1350-6066'),
 ('PER-001327', 'orcid'): ('', '0000-0002-5213-329X'),
 ('PER-001577', 'orcid'): ('', '0009-0004-6222-2781')}
class TestHist0827Publication(unittest.TestCase):
    def test_exact_delta(self):
        path="docs/data/personnes.json"
        expected=snapshot_json(path)
        byid={p["id"]:p for p in expected["authorities"]}
        used={(k,v.casefold()) for p in byid.values() for k,v in p["identifiers"].items()}
        self.assertEqual(len(used),8049)
        with (ROOT/"recette/personnes/HIST08_27_ALIGNEMENTS.tsv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),len(EXACT))
        self.assertEqual({(r["per"],r["referentiel"]):(r["avant"],r["apres"]) for r in rows},EXACT)
        for r in rows:
            person=byid[r["per"]]; k=r["referentiel"]; before=r["avant"];after=r["apres"]
            self.assertEqual(person["name"],r["nom"])
            self.assertEqual(person["identifiers"].get(k,""),before)
            self.assertTrue(r["source"].startswith("https://"))
            self.assertTrue(r["source_instruction"] and r["preuve"])
            if before:
                self.assertIn(r["decision"],("RETIRER_VISE","REMPLACER_VISE"))
                self.assertTrue(r["visa"].startswith("NC "))
                used.remove((k,before.casefold()))
            else:
                self.assertEqual(r["decision"],"AJOUT_QUALIFIE")
                self.assertEqual(k,"orcid")
                self.assertTrue(orcid_ok(after))
            if after:
                self.assertNotIn((k,after.casefold()),used)
                person["identifiers"][k]=after
                used.add((k,after.casefold()))
            else:del person["identifiers"][k]
        self.assertEqual(read(path),expected)
        self.assertEqual(len(used),8057)
        self.assertEqual(byid["PER-000815"]["identifiers"],{"idhal":"martin-chloe","idref":"282145974"})
        self.assertNotIn("orcid",byid["PER-000586"]["identifiers"])
    def test_manifest_and_conservation(self):
        path="docs/data/manifest.json"
        expected=snapshot_json(path)
        expected["modules"]["personnes"]["revision_alignements"]="HIST08.27"
        self.assertEqual(read(path),expected)
        for path in ("docs/data/personnes-articles.json","docs/data/personnes-chronologie-adlfi.json",
                     "docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json",
                     "docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json",
                     "docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css",
                     "recette/personnes/HIST08_26_ALIGNEMENTS.tsv","recette/personnes/HIST08_26_notes.md",
                     "recette/personnes/HIST08_25_ALIGNEMENTS.tsv","recette/personnes/HIST08_25_notes.md"):
            self.assertEqual(hist08_27_bytes(path),snapshot_bytes(path),path)
    def test_historical_schema_and_ids(self):
        p=read("docs/data/personnes.json")
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(p)
        people=p["authorities"]
        values=[(k,v.casefold()) for a in people for k,v in a["identifiers"].items()]
        self.assertEqual(len(values),len(set(values)))
        self.assertEqual(len(values),8057)
        self.assertEqual(Counter(k for k,v in values),{'idref': 1649, 'bnf': 1094, 'persee': 1544, 'openedition': 1265, 'wikidata': 1443, 'orcid': 501, 'idhal': 561})
        self.assertEqual(p["totals"],{"authorities":1649,"contributions":1980,"notices":1779})
        self.assertEqual(len({a["id"] for a in people}),1649)
        self.assertEqual([a["id"] for a in people if a["name"]=="Jean Lassus"],["PER-000488","PER-001649"])
    def test_instruction_journal(self):
        with (ROOT/"recette/personnes/HIST08_27_instruction.tsv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),27)
        self.assertEqual(len({(r["per"],r["referentiel"]) for r in rows}),27)
        self.assertEqual({(r["per"],r["referentiel"]):(r["avant"],r["apres"]) for r in rows if r["avant"]!=r["apres"]},EXACT)
if __name__=="__main__":unittest.main()
