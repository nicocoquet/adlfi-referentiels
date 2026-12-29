"""HIST08.29 : 39 nouveaux PER et relations ; conservation intégrale du socle."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_28_snapshot import snapshot_bytes,snapshot_json
from hist08_29_snapshot import snapshot_bytes as hist08_29_bytes,snapshot_json as hist08_29_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_29_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
class TestHist0829Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path)
        new=act["authorities"][1689:]
        self.assertEqual(act["authorities"][:1689],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1690,1729)])
        self.assertEqual(fingerprint(new),"16ab9b14131454539aaab383ca090e1229be494dbc22778f3a38058bee66be9b")
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1728
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),116)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8298)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_append_only_biblio(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newa=act["articles"][2361:];newr=act["contributions"][4081:]
        self.assertEqual(act["articles"][:2361],old["articles"])
        self.assertEqual(act["contributions"][:4081],old["contributions"])
        self.assertEqual(fingerprint(newa),"62ef04c863d766c9a6e317b44704b48af8880c1e04ccfb57a7c9619017970daa")
        self.assertEqual(fingerprint(newr),"41df00a4268b4dc9e836b9568d04dd3315bca7eaf9f0d4efb3bc3dc2edadd3d9")
        self.assertEqual(len(newa),19);self.assertEqual(len(newr),39)
        self.assertEqual(len({x["article_id"] for x in newr}),38)
        self.assertEqual(len({x["article_id"] for x in newr}&{x["id"] for x in old["articles"]}),19)
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":36,"collaborateur":3})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1690,1729)})
        expected=old;expected["articles"]+=newa;expected["contributions"]+=newr
        expected["totals"]={"articles":2380,"contributions":4120,"authorities":1597}
        self.assertEqual(act,expected)
        for key in ("id","url","doi"):
            vals=[x[key].casefold() for x in act["articles"] if x[key]]
            self.assertEqual(len(vals),len(set(vals)),key)
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["id"]:x for x in read("docs/data/personnes.json")["authorities"]}
        new=read("docs/data/personnes-articles.json")["contributions"][4081:]
        self.assertEqual(people["PER-001716"]["identifiers"],{"idref":"055850081","persee":"171691"})
        self.assertEqual(people["PER-001707"]["identifiers"]["persee"],"76790")
        self.assertEqual([r["role"] for r in new if r["person_id"]=="PER-001699"],["collaborateur"])
        self.assertEqual(people["PER-001703"]["identifiers"]["persee"],"256549")
        self.assertEqual(people["PER-001720"]["identifiers"]["orcid"],"0009-0001-7308-4722")
        self.assertFalse(any(x["identifiers"].get("idref")=="087875225" for x in people.values()))
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1728,revision_alignements="HIST08.29")
        m["articles_lies"].update(articles=2380,contributions=4120,autorites_reliees=1597,auteurs=3677,collaborateurs=443,par_revue={'gallia': 1639, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_28_LOT40.tsv","recette/personnes/HIST08_28_notes.md"):
            self.assertEqual(hist08_29_bytes(path),snapshot_bytes(path),path)
    def test_journal(self):
        with (ROOT/"recette/personnes/HIST08_29_LOT39.tsv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),39)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4081:]})
        self.assertEqual({r["nom"] for r in rows if r["role_retenu"]!=r["role_heurist"]},set())
if __name__=="__main__":unittest.main()
