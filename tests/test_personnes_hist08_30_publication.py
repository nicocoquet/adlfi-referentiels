"""HIST08.30 : 39 nouveaux PER, 39 relations et cinq rangs existants corrigés."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_29_snapshot import snapshot_bytes,snapshot_json
from hist08_30_snapshot import snapshot_bytes as hist08_30_bytes,snapshot_json as hist08_30_json
ROOT=Path(__file__).resolve().parents[1]
PECH="heurist:1519:73:42062"
OLD_RANKS={"PER-000150":(7,1),"PER-000771":(8,2),"PER-000974":(9,3),"PER-000594":(10,4),"PER-000590":(3,8)}
NEW_RANKS={'PER-001747': 7, 'PER-001734': 10}
def read(path):return hist08_30_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    with (ROOT/path).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
class TestHist0830Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1728:]
        self.assertEqual(act["authorities"][:1728],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1729,1768)])
        self.assertEqual(fingerprint(new),"185b29c57206bb7251d7feb163aeaff59f90529f3b1c9b5ab405c5d975a95dae")
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1767
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),105)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8403)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newa=act["articles"][2380:];newr=act["contributions"][4120:]
        self.assertEqual(act["articles"][:2380],old["articles"])
        self.assertEqual(fingerprint(newa),"b342879c3f5a98ff437da4c748bc87748100d8967011faa9606f0dc0698d4962")
        self.assertEqual(fingerprint(newr),"5cddd596632f29a2fd0d4098d540f5c52a1818a315e936f3cc7b7b135f33e372")
        self.assertEqual(len(newa),18);self.assertEqual(len(newr),39)
        self.assertEqual(len({x["article_id"] for x in newr}),34)
        self.assertEqual(len({x["article_id"] for x in newr}&{x["id"] for x in old["articles"]}),16)
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":33,"collaborateur":6})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1729,1768)})
        seen=set()
        for relation in old["contributions"]:
            if relation["article_id"]==PECH:
                per=relation["person_id"];self.assertIn(per,OLD_RANKS)
                self.assertEqual(relation["role"],"auteur")
                self.assertEqual(relation["position_in_role"],OLD_RANKS[per][0])
                relation["position_in_role"]=OLD_RANKS[per][1];seen.add(per)
        self.assertEqual(seen,set(OLD_RANKS))
        expected=old;expected["articles"]+=newa;expected["contributions"]+=newr
        expected["totals"]={"articles":2398,"contributions":4159,"authorities":1636}
        self.assertEqual(act,expected)
        for key in ("id","url","doi"):
            vals=[x[key].casefold() for x in act["articles"] if x[key]]
            self.assertEqual(len(vals),len(set(vals)),key)
        slots=[(x["article_id"],x["role"],x["position_in_role"]) for x in act["contributions"]]
        self.assertEqual(len(slots),len(set(slots)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"][1728:]}
        self.assertNotIn("Marie Millet",people)
        self.assertEqual(people["Stéphane Renault"]["identifiers"]["persee"],"148431")
        self.assertEqual(people["Alexander Heising"]["identifiers"]["orcid"],"0000-0002-2388-799X")
        self.assertEqual(people["Hansjörg Brem"]["identifiers"]["orcid"],"0000-0001-7099-6497")
        self.assertNotIn("wikidata",people["Julien Vial"]["identifiers"])
        for name in ['Stéphane Renault', 'Harry Van Enckevort', 'Jan Hendrik Jongkees', 'Jean-Claude Roux', 'Daniel Burger-Völlmecke', 'Alfred Schäfer']:
            self.assertNotIn("bnf",people[name]["identifiers"],name)
        for name in ['Raphaël de Filippo', 'Wim Dijkman', 'Hansjörg Brem', 'Camille Gabet', 'Corinne Charamond']:self.assertIn("bnf",people[name]["identifiers"],name)
    def test_pech_provenance(self):
        rows=tsv("recette/personnes/HIST08_30_Pech_IV_rangs.tsv")
        self.assertEqual(len(rows),11)
        self.assertEqual({int(r["rang_heurist"]) for r in rows},set(range(1,12)))
        self.assertEqual({int(r["rang_imprime"]) for r in rows},set(range(1,12)))
        self.assertEqual({r["article_id"] for r in rows},{PECH})
        self.assertEqual({r["per"]:(int(r["rang_heurist"]),int(r["rang_imprime"])) for r in rows if r["statut"]=="CORRECTION_RANG_EXISTANT_VISEE"},OLD_RANKS)
        self.assertEqual({r["per"]:int(r["rang_imprime"]) for r in rows if r["statut"]=="CORRECTION_RANG_NOUVEAU_VISEE"},NEW_RANKS)
        self.assertEqual(len([r for r in rows if r["statut"]=="HORS_LOT_RANG_DOCUMENTE" and not r["per"]]),4)
        rel=[x for x in read("docs/data/personnes-articles.json")["contributions"] if x["article_id"]==PECH]
        self.assertEqual({x["person_id"]:x["position_in_role"] for x in rel},{**{k:v[1] for k,v in OLD_RANKS.items()},**NEW_RANKS})
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1767,revision_alignements="HIST08.30")
        m["articles_lies"].update(articles=2398,contributions=4159,autorites_reliees=1636,auteurs=3710,collaborateurs=449,par_revue={'gallia': 1657, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_29_LOT39.tsv","recette/personnes/HIST08_29_notes.md"):
            self.assertEqual(hist08_30_bytes(path),snapshot_bytes(path),path)
    def test_journal(self):
        rows=tsv("recette/personnes/HIST08_30_LOT39.tsv");self.assertEqual(len(rows),39)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4120:]})
        self.assertTrue(all(r["role_retenu"]==r["role_heurist"] for r in rows))
        self.assertEqual({r["per"] for r in rows if r["position_heurist"]!=r["position_retenue"]},set(NEW_RANKS))
if __name__=="__main__":unittest.main()
