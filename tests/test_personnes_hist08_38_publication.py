"""HIST08.38 : nouvel état, précédents immuables, arbitrages et provenances."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_37_snapshot import snapshot_bytes,snapshot_json
from hist08_38_snapshot import snapshot_bytes as hist08_38_bytes,snapshot_json as hist08_38_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_38_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    return list(csv.DictReader(hist08_38_bytes(path).decode("utf-8").splitlines(),delimiter="\t"))
RANKS={('heurist:1519:73:42722', 'PER-000642'): ('collaborateur', 2, 'collaborateur', 5), ('heurist:1519:73:42722', 'PER-001041'): ('collaborateur', 3, 'collaborateur', 6), ('heurist:1519:73:42722', 'PER-000099'): ('collaborateur', 4, 'collaborateur', 7)}
ORDERS={'heurist:1519:73:42722': [['PER-000091', 'auteur', 3], ['PER-000099', 'collaborateur', 7], ['PER-000642', 'collaborateur', 5], ['PER-001041', 'collaborateur', 6], ['PER-001268', 'auteur', 2], ['PER-002054', 'auteur', 1], ['PER-000326', 'collaborateur', 2], ['PER-000847', 'collaborateur', 3], ['PER-000267', 'collaborateur', 4]], 'heurist:1519:73:43364': [['PER-000132', 'auteur', 9], ['PER-000710', 'auteur', 1], ['PER-001432', 'collaborateur', 4], ['PER-001961', 'auteur', 3], ['PER-001992', 'auteur', 7], ['PER-002075', 'auteur', 4]]}
HORS=[{'article_id': 'heurist:1519:73:42722', 'person_id': 'PER-000326', 'role': 'collaborateur', 'position_in_role': 2}, {'article_id': 'heurist:1519:73:42722', 'person_id': 'PER-000847', 'role': 'collaborateur', 'position_in_role': 3}, {'article_id': 'heurist:1519:73:42722', 'person_id': 'PER-000267', 'role': 'collaborateur', 'position_in_role': 4}]
class TestHist0838Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][2041:]
        self.assertEqual(act["authorities"][:2041],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(2042,2082)])
        self.assertEqual(fingerprint(new),"2f7c6a419e91fb275a556e5ab09e68ed1b2e20ac20243c5e2be2b9c10d7aea19")
        old["authorities"]+=new;old["totals"]["authorities"]=2081
        self.assertEqual(act,old)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),118)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),1)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),9428)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4434:4474]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"64f47f427b102dcce2420b17935152a4d25a4630cf5ed7e35a17e0cdd2e6db67")
        self.assertEqual(len(newr),40)
        self.assertEqual(len({x["article_id"] for x in newr}),33)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":31,"collaborateur":9})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(2042,2082)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),3)
        self.assertEqual(act["contributions"][:4434],old["contributions"])
        self.assertEqual(act["contributions"][4474:],HORS)
        old["contributions"]+=newr+HORS;old["totals"]={"articles":2434,"contributions":4477,"authorities":1950}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3937,"collaborateur":540})
        for cols in (("article_id","role","position_in_role"),("article_id","person_id","role")):
            keys=[tuple(x[k] for k in cols) for x in act["contributions"]]
            self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"]}
        for name in ('Robert Soulignac', 'Pierre Larderet', 'Henri Verdier', 'Robert Fabre', 'Marie Millet', 'Louis Clanché', 'Stéphane Gaillot', 'Guy Arnaud', 'Jacques Cogné'):self.assertNotIn(name,people)
        for name in ("Franck Mallet","Claude Bassier","Jérôme Hénique","David Carbon","Elven Le Goff","Monika Oberhänsli"):
            self.assertEqual(people[name]["identifiers"],{'David Carbon': {'idref': '260434345', 'wikidata': 'Q138572146', 'persee': '173932'}, 'Elven Le Goff': {'idref': '263876373', 'wikidata': 'Q101552525', 'persee': '1711272'}, 'Franck Mallet': {'idref': '270773711', 'wikidata': 'Q138572475'}, 'Jérôme Hénique': {'idref': '272464023', 'wikidata': 'Q138572351', 'persee': '865602'}, 'Monika Oberhänsli': {'idref': '274569795', 'orcid': '0000-0003-1958-0765', 'bnf': 'cb17802318w'}, 'Claude Bassier': {'idref': '276240472', 'persee': '171338'}}[name])
        self.assertEqual(people["Thomas Le Saint Quinio"]["name_variants"][0]["value"],"Thomas Le Saint-Quinio")
        rel=read("docs/data/personnes-articles.json")["contributions"]
        for aid,expected in ORDERS.items():
            self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]==aid},{tuple(v) for v in expected},aid)
        for r in [{'article_id': 'heurist:1519:73:505', 'nom': 'Stéphane Bien', 'per': 'PER-002068', 'role_retenu': 'collaborateur', 'rang_retenu': '2', 'source': 'HIST08_34_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.38.'}, {'article_id': 'heurist:1519:73:37565', 'nom': 'Lucie Carpentier', 'per': 'PER-002070', 'role_retenu': 'auteur', 'rang_retenu': '1', 'source': 'HIST08_34_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.38.'}, {'article_id': 'heurist:1519:73:37565', 'nom': 'Sophie Bujard', 'per': 'PER-002051', 'role_retenu': 'collaborateur', 'rang_retenu': '3', 'source': 'HIST08_34_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.38.'}, {'article_id': 'heurist:1519:73:37565', 'nom': 'Morgan Grall', 'per': 'PER-002078', 'role_retenu': 'collaborateur', 'rang_retenu': '7', 'source': 'HIST08_34_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.38.'}, {'article_id': 'heurist:1519:73:532', 'nom': 'Christine Marchand', 'per': 'PER-002045', 'role_retenu': 'collaborateur', 'rang_retenu': '7', 'source': 'HIST08_37_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.38.'}]:
            self.assertIn({"person_id":r["per"],"article_id":r["article_id"],"role":r["role_retenu"],"position_in_role":int(r["rang_retenu"])},rel)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=2081,revision_alignements="HIST08.38")
        m["articles_lies"].update(articles=2434,contributions=4477,autorites_reliees=1950,auteurs=3937,collaborateurs=540,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_37_LOT39.tsv","recette/personnes/HIST08_37_arbitrages.tsv","recette/personnes/HIST08_37_rangs_resolus.tsv","recette/personnes/HIST08_37_notes.md"):
            self.assertEqual(hist08_38_bytes(path),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_38_LOT40.tsv");self.assertEqual(len(rows),40)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4434:4474]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({r["nom"] for r in modified},{'Lucie Carpentier', 'Morgan Grall', 'Sophie Bujard', 'Christine Marchand', 'Stéphane Bien'})
        arb=tsv("recette/personnes/HIST08_38_arbitrages.tsv")
        self.assertEqual(len(arb),12)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual(Counter(x["traitement"] for x in arb),{'RANG_ATTESTE_HORS_LOT': 5, 'RELATION_AJOUTEE_HORS_HEURIST': 3, 'CORRECTION_RELATION_PUBLIEE': 3, 'MAINTIEN_RELATION_PUBLIEE': 1})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in arb if not r["per"]},{("Christine Ronco",1),("Audrey Renaud",8),("Romano Agola",1),("Sophie Broccard",2),("Murielle Montandon",3)})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_38_rangs_resolus.tsv")},{("Stéphane Bien",2),("Lucie Carpentier",1),("Sophie Bujard",3),("Morgan Grall",7),("Christine Marchand",7)})
        self.assertEqual({(r["article_id"],r["per"],r["role_retenu"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_38_hors_heurist.tsv")},{(r["article_id"],r["person_id"],r["role"],r["position_in_role"]) for r in HORS})
if __name__=="__main__":unittest.main()
