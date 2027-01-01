"""HIST08.39 : delta exact, précédents immuables, arbitrages et provenances."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_38_snapshot import snapshot_bytes,snapshot_json
from hist08_39_snapshot import snapshot_bytes as hist08_39_bytes,snapshot_json as hist08_39_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_39_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    return list(csv.DictReader(hist08_39_bytes(path).decode("utf-8").splitlines(),delimiter="\t"))
RANKS={('heurist:1519:73:1064', 'PER-001317'): ('auteur', 1, 'auteur', 2)}
ORDERS={'heurist:1519:73:1064': [['PER-001317', 'auteur', 2], ['PER-002102', 'auteur', 1]]}
TITLE={'article_id': 'heurist:1519:73:419', 'champ': 'title', 'valeur_source': "Une cachette d'objets de valeur des années 60 apr. J.-C. dans une villa de la cité des Nerviens (Merbes-le-Château, Belgique)", 'valeur_proposee': "Une cachette d'objets de valeur des années 260 apr. J.-C. dans une villa de la cité des Nerviens (Merbes-le-Château, Belgique)", 'source': 'https://orfeo.belnet.be/bitstream/handle/internal/4677/TAP6-MERBES.pdf?isAllowed=y&sequence=1#page=1', 'statut': 'VALIDE_NC_NON_APPLIQUE'}
class TestHist0839Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][2081:]
        self.assertEqual(act["authorities"][:2081],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(2082,2122)])
        self.assertEqual(fingerprint(new),"c139caa8333e7d3a752b05577d5a8acb3427d492a94cf7dbccff4b18889dc60a")
        old["authorities"]+=new;old["totals"]["authorities"]=2121
        self.assertEqual(act,old)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),93)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),4)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),9521)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4477:]
        target=next(a for a in old["articles"] if a["id"]==TITLE["article_id"])
        self.assertEqual(target["title"],TITLE["valeur_source"]);target["title"]=TITLE["valeur_proposee"]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"cfb16d5de5b4f2f2c838a7d5b7a480ffef01e5c47f5291622708800344f8af45")
        self.assertEqual(len(newr),40)
        self.assertEqual(len({x["article_id"] for x in newr}),35)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":26,"collaborateur":14})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(2082,2122)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),1)
        self.assertEqual(act["contributions"][:4477],old["contributions"])
        old["contributions"]+=newr;old["totals"]={"articles":2434,"contributions":4517,"authorities":1990}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3963,"collaborateur":554})
        for cols in (("article_id","role","position_in_role"),("article_id","person_id","role")):
            keys=[tuple(x[k] for k in cols) for x in act["contributions"]]
            self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"]}
        for name in ('Robert Soulignac', 'Pierre Larderet', 'Henri Verdier', 'Robert Fabre', 'Marie Millet', 'Louis Clanché', 'Stéphane Gaillot', 'Guy Arnaud', 'Jacques Cogné'):self.assertNotIn(name,people)
        for name,ids in {'François Berthelot': {'idref': '079606725', 'wikidata': 'Q138572081'}, 'Nathalie Bloch': {'idref': '110438183', 'persee': '252805'}, 'Bernard-Noël Chagny': {'idref': '155607561', 'persee': '269317'}, 'Mathias Higelin': {'idref': '203999339', 'wikidata': 'Q133689578'}}.items():self.assertEqual(people[name]["identifiers"],ids)
        for name,variants in {'Aline Mathonnière-Plicque': [{'value': 'Aline Plicque', 'kind': 'autre_forme_attestee', 'source': 'IdRef', 'source_id': 'https://www.idref.fr/281433232'}], 'Brendan Keely': [{'value': 'Brendan John Keely', 'kind': 'autre_forme_attestee', 'source': 'ORCID', 'source_id': 'https://orcid.org/0000-0002-8560-1862'}], 'Elly N.A. Heirbaut': [{'value': 'Elly Heirbaut', 'kind': 'autre_forme_attestee', 'source': 'IdRef', 'source_id': 'https://www.idref.fr/087766450'}], 'Ariadna Nieto Espinet': [{'value': 'Ariadna Nieto-Espinet', 'kind': 'variante_graphique', 'source': 'IdRef', 'source_id': 'https://www.idref.fr/26367990X'}]}.items():self.assertEqual(people[name]["name_variants"],variants)
        rel=read("docs/data/personnes-articles.json")["contributions"]
        for aid,expected in ORDERS.items():
            self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]==aid},{tuple(v) for v in expected},aid)
        for r in [{'article_id': 'heurist:1519:73:334', 'nom': 'Sonja Willems', 'per': 'PER-002098', 'role_retenu': 'collaborateur', 'rang_retenu': '2', 'source': 'HIST08_36_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.39.'}]:
            self.assertIn({"person_id":r["per"],"article_id":r["article_id"],"role":r["role_retenu"],"position_in_role":int(r["rang_retenu"])},rel)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=2121,revision_alignements="HIST08.39")
        m["articles_lies"].update(articles=2434,contributions=4517,autorites_reliees=1990,auteurs=3963,collaborateurs=554,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_38_LOT40.tsv","recette/personnes/HIST08_38_arbitrages.tsv","recette/personnes/HIST08_38_rangs_resolus.tsv","recette/personnes/HIST08_38_hors_heurist.tsv","recette/personnes/HIST08_38_notes.md"):
            self.assertEqual(hist08_39_bytes(path),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_39_LOT40.tsv");self.assertEqual(len(rows),40)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4477:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({r["nom"] for r in modified},{"Sonia Antonelli","Sonja Willems"})
        arb=tsv("recette/personnes/HIST08_39_arbitrages.tsv")
        self.assertEqual(len(arb),2)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in arb},{("Sonia Antonelli",1),("Jean-Paul Petit",2)})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_39_rangs_resolus.tsv")},{("Sonja Willems",2)})
        title=tsv("recette/personnes/HIST08_39_titres_corriges.tsv")
        self.assertEqual(len(title),1)
        self.assertEqual((title[0]["article_id"],title[0]["valeur_heurist"],title[0]["valeur_retenue"]),(TITLE["article_id"],TITLE["valeur_source"],TITLE["valeur_proposee"]))
if __name__=="__main__":unittest.main()
