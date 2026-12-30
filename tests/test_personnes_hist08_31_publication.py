"""HIST08.31 : 38 nouveaux PER, 38 relations, delta strictement additif."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_30_snapshot import snapshot_bytes,snapshot_json
from hist08_31_snapshot import snapshot_bytes as hist08_31_bytes,snapshot_json as hist08_31_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_31_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    with (ROOT/path).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
class TestHist0831Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1767:]
        self.assertEqual(act["authorities"][:1767],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1768,1806)])
        self.assertEqual(fingerprint(new),"7a66acb85aa2ddb85b508d74a66f1bbf84fd5bf4ee74fd4a5de8c7413c1831a5")
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1805
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),101)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8504)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newa=act["articles"][2398:];newr=act["contributions"][4159:]
        self.assertEqual(act["articles"][:2398],old["articles"])
        self.assertEqual(act["contributions"][:4159],old["contributions"])
        self.assertEqual(fingerprint(newa),"c56e0eaa82e20df4f8f4ab3744d34a3335c60c4b743b8907811123425aa9286d")
        self.assertEqual(fingerprint(newr),"cb44ee3bd21ae81a06416af0e68aa570ac50f505ac9824962394c5c77e4e4661")
        self.assertEqual(len(newa),20);self.assertEqual(len(newr),38)
        self.assertEqual(len({x["article_id"] for x in newr}),35)
        self.assertEqual(len({x["article_id"] for x in newr}&{x["id"] for x in old["articles"]}),15)
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":35,"collaborateur":3})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1768,1806)})
        expected=old;expected["articles"]+=newa;expected["contributions"]+=newr
        expected["totals"]={"articles":2418,"contributions":4197,"authorities":1674}
        self.assertEqual(act,expected)
        for key in ("id","url","doi"):
            vals=[x[key].casefold() for x in act["articles"] if x[key]]
            self.assertEqual(len(vals),len(set(vals)),key)
        slots=[(x["article_id"],x["role"],x["position_in_role"]) for x in act["contributions"]]
        self.assertEqual(len(slots),len(set(slots)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"][1767:]}
        self.assertNotIn("Pierre Larderet",people);self.assertNotIn("Robert Soulignac",people)
        self.assertEqual(people["Franck Ducreux"]["identifiers"]["persee"],"172098")
        self.assertEqual(people["Jimmy Linton"]["identifiers"]["persee"],"386862")
        self.assertEqual(people["Jacques Planchon"]["identifiers"]["bnf"],"cb16559395d")
        self.assertEqual(people["Jennifer Morscheiser-Niebergall"]["identifiers"]["bnf"],"cb165147615")
        self.assertEqual(people["Adriana Soto Sebastián"]["name_variants"][0]["value"],"Adriana Soto")
        r=[x for x in read("docs/data/personnes-articles.json")["contributions"] if x["article_id"]=="heurist:1519:73:851"]
        self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in r},{(people["Catherine Viers"]["id"],"auteur",1),(people["Frédéric Veyssière"]["id"],"auteur",2)})
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1805,revision_alignements="HIST08.31")
        m["articles_lies"].update(articles=2418,contributions=4197,autorites_reliees=1674,auteurs=3745,collaborateurs=452,par_revue={'gallia': 1677, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_30_LOT39.tsv","recette/personnes/HIST08_30_Pech_IV_rangs.tsv","recette/personnes/HIST08_30_notes.md"):
            self.assertEqual(hist08_31_bytes(path),snapshot_bytes(path),path)
    def test_journal(self):
        rows=tsv("recette/personnes/HIST08_31_LOT38.tsv");self.assertEqual(len(rows),38)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4159:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual(len(modified),1)
        self.assertEqual((modified[0]["nom"],modified[0]["role_heurist"],modified[0]["position_heurist"],modified[0]["role_retenu"],modified[0]["position_retenue"]),("Frédéric Veyssière","collaborateur","1","auteur","2"))
if __name__=="__main__":unittest.main()
