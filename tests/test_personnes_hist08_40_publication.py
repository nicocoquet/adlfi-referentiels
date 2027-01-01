"""HIST08.40 : delta exact, précédents immuables, arbitrages et provenances."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_39_snapshot import snapshot_bytes,snapshot_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_bytes())
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    with (ROOT/path).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
RANKS={('heurist:1519:73:530', 'PER-000343'): ('collaborateur', 7, 'auteur', 8), ('heurist:1519:73:530', 'PER-000519'): ('collaborateur', 8, 'auteur', 9), ('heurist:1519:73:530', 'PER-000640'): ('collaborateur', 9, 'auteur', 10), ('heurist:1519:73:530', 'PER-000810'): ('collaborateur', 4, 'auteur', 5), ('heurist:1519:73:530', 'PER-000819'): ('collaborateur', 5, 'auteur', 6), ('heurist:1519:73:530', 'PER-000827'): ('collaborateur', 10, 'auteur', 11)}
ORDERS={'heurist:1519:73:530': [['PER-000343', 'auteur', 8], ['PER-000519', 'auteur', 9], ['PER-000640', 'auteur', 10], ['PER-000829', 'auteur', 1], ['PER-000810', 'auteur', 5], ['PER-000819', 'auteur', 6], ['PER-000827', 'auteur', 11], ['PER-002145', 'auteur', 2]], 'heurist:1519:73:42722': [['PER-000091', 'auteur', 3], ['PER-000099', 'collaborateur', 7], ['PER-000642', 'collaborateur', 5], ['PER-001041', 'collaborateur', 6], ['PER-001268', 'auteur', 2], ['PER-002054', 'auteur', 1], ['PER-000326', 'collaborateur', 2], ['PER-000847', 'collaborateur', 3], ['PER-000267', 'collaborateur', 4], ['PER-002125', 'auteur', 4]], 'heurist:1519:73:43364': [['PER-000132', 'auteur', 9], ['PER-000710', 'auteur', 1], ['PER-001432', 'collaborateur', 4], ['PER-001961', 'auteur', 3], ['PER-001992', 'auteur', 7], ['PER-002075', 'auteur', 4], ['PER-002143', 'auteur', 2]]}
TITLE={'article_id': 'heurist:1519:73:42903', 'champ': 'title', 'valeur_source': 'L’enclos quadrangulaire du Bois des Olivettes à Roncourt (Moselle) : une catégorie de ferme romaine largement diffusée dans la vallée de la Moselle', 'valeur_proposee': 'La ferme à enclos quadrangulaire du Bois des Olivettes à Roncourt (Moselle) : une catégorie d’établissement romain largement diffusée dans la vallée mosellane', 'source': 'https://www.cnrseditions.fr/catalogue/revues/gallia-80-2-2023/', 'source_2': 'https://www.mshmondes.cnrs.fr/publication/gallia-80-2/', 'source_3': 'https://www.jstor.org/stable/e48516044', 'statut': 'A_VISER_NC_NON_APPLIQUE'}
class TestHist0840Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][2121:]
        self.assertEqual(act["authorities"][:2121],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(2122,2150)])
        self.assertEqual(fingerprint(new),"60a94086fd57a5a31cd9e5e677854193d8c3aa5fbfd76c3b6dae0b6a32331b7c")
        old["authorities"]+=new;old["totals"]["authorities"]=2149
        self.assertEqual(act,old)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),56)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),0)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),9577)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4517:]
        target=next(a for a in old["articles"] if a["id"]==TITLE["article_id"])
        self.assertEqual(target["title"],TITLE["valeur_source"]);target["title"]=TITLE["valeur_proposee"]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"c7b6f5fb182fa79dd0102c9368603d950b7f4c1bc8389a3519ebf6727b493125")
        self.assertEqual(len(newr),28)
        self.assertEqual(len({x["article_id"] for x in newr}),25)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":19,"collaborateur":9})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(2122,2150)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),6)
        self.assertEqual(act["contributions"][:4517],old["contributions"])
        old["contributions"]+=newr;old["totals"]={"articles":2434,"contributions":4545,"authorities":2018}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3988,"collaborateur":557})
        for cols in (("article_id","role","position_in_role"),("article_id","person_id","role")):
            keys=[tuple(x[k] for k in cols) for x in act["contributions"]]
            self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"]}
        for name in ('Robert Soulignac', 'Pierre Larderet', 'Henri Verdier', 'Robert Fabre', 'Marie Millet', 'Louis Clanché', 'Stéphane Gaillot', 'Guy Arnaud', 'Jacques Cogné', 'Jean-Luc Schütz'):self.assertNotIn(name,people)
        for name,ids in {'André Desmarais': {'idref': '272702714', 'wikidata': 'Q138572225'}, 'Tristan Allegro': {'idref': '281160058', 'orcid': '0009-0005-9580-8831'}, 'Emmanuel Bouilly': {'idref': '292723547', 'persee': '1719407'}}.items():self.assertEqual(people[name]["identifiers"],ids)
        for name,variants in {}.items():self.assertEqual(people[name]["name_variants"],variants)
        rel=read("docs/data/personnes-articles.json")["contributions"]
        for aid,expected in ORDERS.items():
            self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]==aid},{tuple(v) for v in expected},aid)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=2149,revision_alignements="HIST08.40")
        m["articles_lies"].update(articles=2434,contributions=4545,autorites_reliees=2018,auteurs=3988,collaborateurs=557,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_39_LOT40.tsv","recette/personnes/HIST08_39_arbitrages.tsv","recette/personnes/HIST08_39_rangs_resolus.tsv","recette/personnes/HIST08_39_titres_corriges.tsv","recette/personnes/HIST08_39_notes.md"):
            self.assertEqual((ROOT/path).read_bytes(),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_40_LOT28.tsv");self.assertEqual(len(rows),28)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4517:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({r["nom"] for r in modified},{"Emmanuel Bouilly"})
        arb=tsv("recette/personnes/HIST08_40_arbitrages.tsv")
        self.assertEqual(len(arb),11)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual([(r["nom"],int(r["rang_retenu"])) for r in arb],list(zip(['Bruno Bazin', 'Emmanuel Bouilly', 'Vincent Drost', 'Isabelle Godin', 'Stéphane Hérouin', 'Christophe Loiseau', 'Apolline Louis', 'Stéphanie Raux', 'Julie Rivière', 'Jonathan Simon', 'Stéphane Willerval'],range(1,12))))
        self.assertTrue(all(r["role_retenu"]=="auteur" for r in arb))
        self.assertEqual({int(r["rang_retenu"]) for r in arb if r["traitement"]=="RANG_ATTESTE_HORS_LOT" and not r["per"]},{3,4,7})
        title=tsv("recette/personnes/HIST08_40_titres_corriges.tsv")
        self.assertEqual(len(title),1)
        self.assertEqual((title[0]["article_id"],title[0]["valeur_heurist"],title[0]["valeur_retenue"]),(TITLE["article_id"],TITLE["valeur_source"],TITLE["valeur_proposee"]))
if __name__=="__main__":unittest.main()
