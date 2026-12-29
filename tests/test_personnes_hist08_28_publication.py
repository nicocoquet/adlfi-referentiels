"""HIST08.28 : 40 nouveaux PER et relations ; conservation intégrale du socle."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_27_snapshot import snapshot_bytes,snapshot_json
from hist08_28_snapshot import snapshot_bytes as hist08_28_bytes,snapshot_json as hist08_28_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_28_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
class TestHist0828Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path)
        new=act["authorities"][1649:]
        self.assertEqual(act["authorities"][:1649],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1650,1690)])
        self.assertEqual(fingerprint(new),"0b552b90e4d5adbe11174b89768eb0f1fcea1ba0775f5ec326965a076a9f111f")
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1689
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),125)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8182)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_append_only_biblio(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newa=act["articles"][2334:];newr=act["contributions"][4041:]
        self.assertEqual(act["articles"][:2334],old["articles"])
        self.assertEqual(act["contributions"][:4041],old["contributions"])
        self.assertEqual(fingerprint(newa),"8736fe702e855ec1d96ada71c0c187835f5e7404b377b28ce824b904509355ae")
        self.assertEqual(fingerprint(newr),"f21ec067bd0937590afd30fc4fff4997955c915965b507458bb4305c77b1fb7f")
        self.assertEqual(len(newa),27);self.assertEqual(len(newr),40)
        self.assertEqual(len({x["article_id"] for x in newr}),38)
        self.assertEqual(len({x["article_id"] for x in newr}&{x["id"] for x in old["articles"]}),11)
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":39,"collaborateur":1})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1650,1690)})
        expected=old;expected["articles"]+=newa;expected["contributions"]+=newr
        expected["totals"]={"articles":2361,"contributions":4081,"authorities":1558}
        self.assertEqual(act,expected)
        for key in ("id","url","doi"):
            vals=[x[key].casefold() for x in act["articles"] if x[key]]
            self.assertEqual(len(vals),len(set(vals)),key)
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["id"]:x for x in read("docs/data/personnes.json")["authorities"]}
        new=read("docs/data/personnes-articles.json")["contributions"][4041:]
        self.assertEqual(people["PER-001659"]["identifiers"]["persee"],"170229")
        self.assertEqual(people["PER-001684"]["identifiers"]["persee"],"363918")
        self.assertEqual([r for r in new if r["person_id"]=="PER-001684"],[{"article_id":"heurist:1519:73:387","person_id":"PER-001684","role":"collaborateur","position_in_role":1}])
        self.assertEqual([r for r in new if r["person_id"]=="PER-001666"],[{"article_id":"heurist:1519:73:41923","person_id":"PER-001666","role":"auteur","position_in_role":3}])
        self.assertEqual(people["PER-001682"]["identifiers"]["orcid"],"0000-0002-7674-2540")
        self.assertEqual(people["PER-001680"]["identifiers"]["orcid"],"0000-0003-0644-4019")
        self.assertEqual(people["PER-001679"]["identifiers"]["persee"],"1712548")
        self.assertEqual(people["PER-001653"]["name_variants"][0]["value"],"Gérard Benéteau")
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1689,revision_alignements="HIST08.28")
        m["articles_lies"].update(articles=2361,contributions=4081,autorites_reliees=1558,auteurs=3641,collaborateurs=440,par_revue={'gallia': 1620, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_27_ALIGNEMENTS.tsv","recette/personnes/HIST08_27_notes.md"):
            self.assertEqual(hist08_28_bytes(path),snapshot_bytes(path),path)
    def test_journal(self):
        with (ROOT/"recette/personnes/HIST08_28_LOT40.tsv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),40)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4041:]})
        self.assertEqual({r["nom"] for r in rows if r["role_retenu"]!=r["role_heurist"]},{"Guy Fily","René Gandilhon"})
if __name__=="__main__":unittest.main()
