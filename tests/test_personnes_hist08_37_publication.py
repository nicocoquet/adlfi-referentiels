"""HIST08.37 : append-only, quatre arbitrages et quatre rangs résolus."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_36_snapshot import snapshot_bytes,snapshot_json
from hist08_37_snapshot import snapshot_bytes as hist08_37_bytes,snapshot_json as hist08_37_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_37_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    return list(csv.DictReader(hist08_37_bytes(path).decode("utf-8").splitlines(),delimiter="\t"))
RANKS={('heurist:1519:73:422', 'PER-000679'): ('auteur', 3, 'auteur', 2), ('heurist:1519:73:1007', 'PER-001093'): ('auteur', 5, 'auteur', 2), ('heurist:1519:73:1007', 'PER-000220'): ('auteur', 6, 'auteur', 3), ('heurist:1519:73:1007', 'PER-000202'): ('auteur', 7, 'auteur', 4), ('heurist:1519:73:1007', 'PER-000360'): ('auteur', 1, 'auteur', 5), ('heurist:1519:73:1007', 'PER-001494'): ('auteur', 2, 'auteur', 6), ('heurist:1519:73:532', 'PER-000675'): ('auteur', 2, 'collaborateur', 1), ('heurist:1519:73:532', 'PER-000176'): ('auteur', 3, 'collaborateur', 2), ('heurist:1519:73:532', 'PER-001396'): ('auteur', 4, 'collaborateur', 3), ('heurist:1519:73:532', 'PER-000331'): ('auteur', 5, 'collaborateur', 4), ('heurist:1519:73:532', 'PER-001878'): ('auteur', 6, 'collaborateur', 5), ('heurist:1519:73:532', 'PER-000214'): ('auteur', 7, 'collaborateur', 6), ('heurist:1519:73:532', 'PER-000222'): ('auteur', 9, 'collaborateur', 8)}
ORDERS={'heurist:1519:73:422': [['PER-001475', 'auteur', 1], ['PER-000679', 'auteur', 2], ['PER-002005', 'auteur', 3]], 'heurist:1519:73:779': [['PER-001054', 'auteur', 1], ['PER-002022', 'collaborateur', 1]], 'heurist:1519:73:1007': [['PER-002037', 'auteur', 1], ['PER-001093', 'auteur', 2], ['PER-000220', 'auteur', 3], ['PER-000202', 'auteur', 4], ['PER-000360', 'auteur', 5], ['PER-001494', 'auteur', 6]], 'heurist:1519:73:532': [['PER-000547', 'auteur', 1], ['PER-000675', 'collaborateur', 1], ['PER-000176', 'collaborateur', 2], ['PER-001396', 'collaborateur', 3], ['PER-000331', 'collaborateur', 4], ['PER-001878', 'collaborateur', 5], ['PER-000214', 'collaborateur', 6], ['PER-000222', 'collaborateur', 8], ['PER-002023', 'collaborateur', 10]]}
class TestHist0837Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][2002:]
        self.assertEqual(act["authorities"][:2002],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(2003,2042)])
        self.assertEqual(fingerprint(new),"91e38bf3b2b3082d47d00dd9731ff84e4ba89b048f6182415af9b9ffa14a7bae")
        old["authorities"]+=new;old["totals"]["authorities"]=2041
        self.assertEqual(act,old)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),120)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),1)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),9310)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4395:]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"235c4388dc063b9d9253381c5ee27cef2523b6668d1cbfe8be647444392a6a11")
        self.assertEqual(len(newr),39)
        self.assertEqual(len({x["article_id"] for x in newr}),37)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":32,"collaborateur":7})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(2003,2042)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),13)
        self.assertEqual(sum(x[0]=="auteur" and x[2]=="collaborateur" for x in RANKS.values()),7)
        self.assertEqual(act["contributions"][:4395],old["contributions"])
        old["contributions"]+=newr;old["totals"]={"articles":2434,"contributions":4434,"authorities":1910}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3906,"collaborateur":528})
        for cols in (("article_id","role","position_in_role"),("article_id","person_id","role")):
            keys=[tuple(x[k] for k in cols) for x in act["contributions"]]
            self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"]}
        for name in ('Robert Soulignac', 'Pierre Larderet', 'Henri Verdier', 'Robert Fabre', 'Marie Millet', 'Louis Clanché', 'Stéphane Gaillot', 'Guy Arnaud', 'Jacques Cogné'):self.assertNotIn(name,people)
        for name,k,v in [('Benjamin Jagou', 'persee', '168459'), ('Joachim Le Bomin', 'orcid', '0000-0001-5445-8963'), ('Frédéric Broes', 'idhal', 'frederic-broes'), ('Frédéric Broes', 'orcid', '0000-0002-1588-6030')]:
            self.assertEqual(people[name]["identifiers"][k],v)
        self.assertEqual(people["Hitomi Fujii"]["identifiers"],{"idref":"232097178","wikidata":"Q138572287"})
        self.assertEqual(people["Joachim Le Bomin"]["identifiers"],{"idref":"242646395","wikidata":"Q138572425","idhal":"joachim-le-bomin","orcid":"0000-0001-5445-8963"})
        self.assertEqual(people["Daniel Frugier"]["identifiers"]["persee"],"172877")
        self.assertTrue(all(a["identifiers"].get("idref")!="243428588" for a in people.values()))
        self.assertEqual(people["David Asensio"]["name_variants"][0]["value"],"David Asensio i Vilaró")
        rel=read("docs/data/personnes-articles.json")["contributions"]
        for aid,expected in ORDERS.items():
            self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]==aid},{tuple(v) for v in expected},aid)
        for r in [{'article_id': 'heurist:1519:73:37565', 'nom': 'Joachim Le Bomin', 'per': 'PER-002018', 'role_retenu': 'collaborateur', 'rang_retenu': '11', 'source': 'HIST08_34_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.37.'}, {'article_id': 'heurist:1519:73:494', 'nom': 'René Liabeuf', 'per': 'PER-002032', 'role_retenu': 'collaborateur', 'rang_retenu': '7', 'source': 'HIST08_35_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.37.'}, {'article_id': 'heurist:1519:73:37577', 'nom': 'Hitomi Fujii', 'per': 'PER-002011', 'role_retenu': 'collaborateur', 'rang_retenu': '6', 'source': 'HIST08_36_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.37.'}, {'article_id': 'heurist:1519:73:334', 'nom': 'Benjamin Jagou', 'per': 'PER-002015', 'role_retenu': 'collaborateur', 'rang_retenu': '4', 'source': 'HIST08_36_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.37.'}]:
            self.assertIn({"person_id":r["per"],"article_id":r["article_id"],"role":r["role_retenu"],"position_in_role":int(r["rang_retenu"])},rel)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=2041,revision_alignements="HIST08.37")
        m["articles_lies"].update(articles=2434,contributions=4434,autorites_reliees=1910,auteurs=3906,collaborateurs=528,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_36_LOT39.tsv","recette/personnes/HIST08_36_arbitrages.tsv","recette/personnes/HIST08_36_hors_heurist.tsv","recette/personnes/HIST08_36_rangs_resolus.tsv","recette/personnes/HIST08_36_notes.md"):
            self.assertEqual(hist08_37_bytes(path),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_37_LOT39.tsv");self.assertEqual(len(rows),39)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4395:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({r["nom"] for r in modified},{'François Lambach', 'René Liabeuf', 'Pierre-Michel Decombeix', 'Noël Oulès', 'Benjamin Jagou', 'Joachim Le Bomin', 'Hitomi Fujii', 'Béatrice Rogéré'})
        arb=tsv("recette/personnes/HIST08_37_arbitrages.tsv")
        self.assertEqual(len(arb),23)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual(Counter(x["traitement"] for x in arb),{'MAINTIEN_RELATION_PUBLIEE': 3, 'CORRECTION_RELATION_PUBLIEE': 13, 'NOUVELLE_RELATION_QUALIFIEE': 4, 'RANG_ATTESTE_HORS_LOT': 3})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in arb if not r["per"]},{("Benjamin Tournier",7),("Christine Marchand",7),("Bernard Petit",9)})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_37_rangs_resolus.tsv")},{("Joachim Le Bomin",11),("René Liabeuf",7),("Hitomi Fujii",6),("Benjamin Jagou",4)})
if __name__=="__main__":unittest.main()
