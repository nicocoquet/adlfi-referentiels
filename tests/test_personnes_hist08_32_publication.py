"""HIST08.32 : 39 autorités, delta exact et deux arbitrages bibliographiques."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_31_snapshot import snapshot_bytes,snapshot_json
from hist08_32_snapshot import snapshot_bytes as hist08_32_bytes,snapshot_json as hist08_32_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_32_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    with (ROOT/path).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
class TestHist0832Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1805:]
        self.assertEqual(act["authorities"][:1805],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1806,1845)])
        self.assertEqual(fingerprint(new),"17fd7e84d7c8b42ca2c993e0856166fe2cc34a5871014463c4ef96589718964b")
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1844
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),128)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8632)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newa=act["articles"][2418:];newr=act["contributions"][4196:]
        self.assertEqual(act["articles"][:2418],old["articles"])
        self.assertEqual(fingerprint(newa),"79fff0e382c5280e6456479d9dd6a995ffc8702fea869732b1bb1fcde1f1cc2c")
        self.assertEqual(fingerprint(newr),"32345b2b651266c29cfb9b1584b11ed802a89551b29db72727e5e4cc67bd3b8b")
        self.assertEqual(len(newa),16);self.assertEqual(len(newr),39)
        self.assertEqual(len({x["article_id"] for x in newr}),36)
        self.assertEqual(len({x["article_id"] for x in newr}&{x["id"] for x in old["articles"]}),20)
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":39})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1806,1845)})
        expected=old;expected["articles"]+=newa
        poux={'article_id': 'heurist:1519:73:423', 'person_id': 'PER-000143', 'role': 'auteur', 'position_in_role': 2};verron={'article_id': 'heurist:1519:73:3159', 'person_id': 'PER-000333', 'role': 'auteur', 'position_in_role': 1}
        self.assertEqual(expected["contributions"].count(poux),1)
        self.assertEqual(expected["contributions"].count(verron),1)
        expected["contributions"][expected["contributions"].index(poux)]={**poux,"position_in_role":1}
        expected["contributions"].remove(verron)
        expected["contributions"]+=newr
        expected["totals"]={"articles":2434,"contributions":4235,"authorities":1713}
        self.assertEqual(act,expected)
        for key in ("id","url","doi"):
            vals=[x[key].casefold() for x in act["articles"] if x[key]]
            self.assertEqual(len(vals),len(set(vals)),key)
        slots=[(x["article_id"],x["role"],x["position_in_role"]) for x in act["contributions"]]
        self.assertEqual(len(slots),len(set(slots)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"][1805:]}
        self.assertNotIn("Robert Fabre",people)
        self.assertEqual(people["Philippe Dessaint"]["identifiers"],{"idref":"279531206","wikidata":"Q138572227"})
        self.assertEqual(people["Anna Flückiger"]["identifiers"]["orcid"],"0000-0002-6543-100X")
        self.assertEqual(people["Johan van Heesch"]["identifiers"]["orcid"],"0000-0002-3008-1468")
        self.assertEqual(people["Johan van Heesch"]["identifiers"]["wikidata"],"Q60676961")
        self.assertEqual(people["Sylvie Robin"]["name_variants"][0]["value"],"Sylvie Osorio-Robin")
        for nom,identifiant in {'Armelle Alduc-Le Bagousse': 'cb11888360z', 'Paulette Aragon-Launet': 'cb11889004w', 'Jean Cabotse': 'cb11894721d', 'Jean-Claude Carmelez': 'cb11895210m', 'Christiane Éluère': 'cb119017032', 'Sylvie Robin': 'cb12013561z', 'Francis Dieulafait': 'cb12114465g'}.items():
            self.assertEqual(people[nom]["identifiers"]["bnf"],identifiant)
        rel=read("docs/data/personnes-articles.json")["contributions"]
        self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]=="heurist:1519:73:423"},{("PER-000143","auteur",1),(people["Sylvie Robin"]["id"],"auteur",2)})
        self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]=="heurist:1519:73:3159"},{(people["Christian Pilet"]["id"],"auteur",1)})
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1844,revision_alignements="HIST08.32")
        m["articles_lies"].update(articles=2434,contributions=4235,autorites_reliees=1713,auteurs=3783,collaborateurs=452,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_31_LOT38.tsv","recette/personnes/HIST08_31_notes.md"):
            self.assertEqual(hist08_32_bytes(path),snapshot_bytes(path),path)
    def test_journal(self):
        rows=tsv("recette/personnes/HIST08_32_LOT39.tsv");self.assertEqual(len(rows),39)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4196:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({(r["nom"],r["position_heurist"],r["position_retenue"]) for r in modified},{("Sylvie Robin","1","2"),("Christian Pilet","2","1")})
        arb=tsv("recette/personnes/HIST08_32_arbitrages.tsv")
        self.assertEqual(len(arb),4);self.assertTrue(all(r["per"] for r in arb))
        guy=next(r for r in arb if r["nom"]=="Guy Verron")
        self.assertEqual((guy["role_heurist"],guy["rang_heurist"],guy["role_retenu"],guy["rang_retenu"]),("auteur","1","",""))
        self.assertIn("directeur de la circonscription",guy["observation"])
        self.assertEqual(guy["per"],"PER-000333")
if __name__=="__main__":unittest.main()
