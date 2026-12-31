"""HIST08.33 : 40 autorités, 40 contributions, quatre corrections de rang."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_32_snapshot import snapshot_bytes,snapshot_json
from hist08_33_snapshot import snapshot_bytes as hist08_33_bytes,snapshot_json as hist08_33_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_33_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    with (ROOT/path).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
RANKS={('heurist:1519:73:437', 'PER-000543'): (3, 2), ('heurist:1519:73:919', 'PER-000566'): (5, 1), ('heurist:1519:73:919', 'PER-000848'): (1, 2), ('heurist:1519:73:919', 'PER-001389'): (2, 3)}
class TestHist0833Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1844:]
        self.assertEqual(act["authorities"][:1844],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1845,1885)])
        self.assertEqual(fingerprint(new),"284c30bb4f536a33225d6d18b53a54821b1ee6aa106451a6ac1144f43cc2f65c")
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1884
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),156)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8788)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4235:]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"0785cd5137af89ff36a14b21c2cc6f1128a4a45c4653239b301164978cd1a300")
        self.assertEqual(len(newr),40)
        self.assertEqual(len({x["article_id"] for x in newr}),38)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":40})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1845,1885)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                self.assertEqual(row["role"],"auteur")
                self.assertEqual(row["position_in_role"],RANKS[key][0])
                row["position_in_role"]=RANKS[key][1];seen.add(key)
        self.assertEqual(seen,set(RANKS))
        self.assertEqual(act["contributions"][:4235],old["contributions"])
        old["contributions"]+=newr
        old["totals"]={"articles":2434,"contributions":4275,"authorities":1753}
        self.assertEqual(act,old)
        slots=[(x["article_id"],x["role"],x["position_in_role"]) for x in act["contributions"]]
        self.assertEqual(len(slots),len(set(slots)))
        keys=[(x["article_id"],x["person_id"],x["role"]) for x in act["contributions"]]
        self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"][1844:]}
        self.assertEqual(people["Géraldine Bérard"]["identifiers"],{"idref":"035428252","bnf":"cb131889166","persee":"321476"})
        self.assertEqual(people["Yves Jeannin"]["identifiers"],{"idref":"074656899","bnf":"cb12614865f"})
        self.assertEqual(people["Stefanie Jacomet"]["identifiers"]["orcid"],"0000-0002-3270-8973")
        self.assertNotIn("wikidata",people["Michel Pernot"]["identifiers"])
        self.assertNotIn("wikidata",people["Gaétan Congès"]["identifiers"])
        self.assertEqual(people["Louis Chauris"]["identifiers"]["bnf"],"cb12359716g")
        self.assertEqual(people["Abel Liéger"]["identifiers"]["bnf"],"cb12561853k")
        self.assertEqual([x["value"] for x in people["Isabel Figueiral"]["name_variants"]],["Isabelle Figueiral"])
        self.assertEqual([x["value"] for x in people["Joël-Claude Meffre"]["name_variants"]],["Joèu Meffre"])
        self.assertEqual([x["value"] for x in people["Alexandra Chavarría Arnau"]["name_variants"]],["Alexandra Chavarría","Alejandra Chavarría Arnau"])
        rel=read("docs/data/personnes-articles.json")["contributions"]
        expected={"heurist:1519:73:437":{("PER-000543",2),(people["Gaétan Congès"]["id"],3)},
                  "heurist:1519:73:919":{("PER-000566",1),("PER-000848",2),("PER-001389",3),(people["Frédéric Rossi"]["id"],4),(people["Lucie Steiner"]["id"],5)}}
        for aid,vals in expected.items():self.assertEqual({(x["person_id"],x["position_in_role"]) for x in rel if x["article_id"]==aid},vals)
        self.assertTrue(any(x["person_id"]==people["Jacques Boussard"]["id"] and x["article_id"]=="heurist:1519:73:1236" and x["position_in_role"]==2 for x in rel))
        self.assertTrue(any(x["person_id"]=="PER-001084" and x["article_id"]=="heurist:1519:73:1236" and x["position_in_role"]==1 for x in rel))
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1884,revision_alignements="HIST08.33")
        m["articles_lies"].update(articles=2434,contributions=4275,autorites_reliees=1753,auteurs=3823,collaborateurs=452,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_32_LOT39.tsv","recette/personnes/HIST08_32_arbitrages.tsv","recette/personnes/HIST08_32_notes.md"):
            self.assertEqual(hist08_33_bytes(path),snapshot_bytes(path),path)
    def test_journal(self):
        rows=tsv("recette/personnes/HIST08_33_LOT40.tsv");self.assertEqual(len(rows),40)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4235:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({(r["nom"],r["position_heurist"],r["position_retenue"]) for r in modified},{("Gaétan Congès","2","3"),("Frédéric Rossi","3","4"),("Lucie Steiner","4","5")})
        arb=tsv("recette/personnes/HIST08_33_arbitrages.tsv")
        self.assertEqual(len(arb),8)
        self.assertEqual({(r["article_id"],r["per"]):(int(r["rang_heurist"]),int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual([(r["nom"],r["per"],r["rang_retenu"]) for r in arb if r["traitement"]=="RANG_ATTESTE_HORS_LOT"],[("Otello Badan","","1")])
if __name__=="__main__":unittest.main()
