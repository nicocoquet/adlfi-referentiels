"""HIST08.36 : lot qualifié, six arbitrages, deux ajouts hors Heurist, rangs résolus."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_35_snapshot import snapshot_bytes,snapshot_json
from hist08_36_snapshot import snapshot_bytes as hist08_36_bytes,snapshot_json as hist08_36_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_36_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    return list(csv.DictReader(hist08_36_bytes(path).decode("utf-8").splitlines(),delimiter="\t"))
RANKS={('heurist:1519:73:395', 'PER-000355'): ('auteur', 4, 'collaborateur', 2), ('heurist:1519:73:395', 'PER-000529'): ('auteur', 5, 'collaborateur', 3), ('heurist:1519:73:395', 'PER-000635'): ('auteur', 6, 'collaborateur', 4), ('heurist:1519:73:395', 'PER-000683'): ('auteur', 7, 'collaborateur', 5), ('heurist:1519:73:395', 'PER-000375'): ('auteur', 8, 'collaborateur', 6), ('heurist:1519:73:37577', 'PER-001910'): ('auteur', 5, 'collaborateur', 1), ('heurist:1519:73:37577', 'PER-000171'): ('auteur', 6, 'collaborateur', 2), ('heurist:1519:73:37577', 'PER-001355'): ('auteur', 7, 'collaborateur', 3), ('heurist:1519:73:37577', 'PER-000435'): ('auteur', 8, 'collaborateur', 4), ('heurist:1519:73:37577', 'PER-000209'): ('auteur', 11, 'collaborateur', 7), ('heurist:1519:73:474', 'PER-001509'): ('auteur', 1, 'auteur', 2), ('heurist:1519:73:474', 'PER-001864'): ('auteur', 2, 'auteur', 3), ('heurist:1519:73:474', 'PER-001229'): ('auteur', 3, 'auteur', 4), ('heurist:1519:73:474', 'PER-000638'): ('auteur', 4, 'auteur', 5), ('heurist:1519:73:474', 'PER-000046'): ('auteur', 5, 'auteur', 6), ('heurist:1519:73:474', 'PER-000851'): ('auteur', 7, 'auteur', 8), ('heurist:1519:73:334', 'PER-001042'): ('collaborateur', 5, 'collaborateur', 1), ('heurist:1519:73:334', 'PER-000263'): ('collaborateur', 7, 'collaborateur', 3), ('heurist:1519:73:334', 'PER-001039'): ('collaborateur', 3, 'collaborateur', 6), ('heurist:1519:73:499', 'PER-000352'): ('collaborateur', 2, 'collaborateur', 1), ('heurist:1519:73:499', 'PER-000204'): ('collaborateur', 1, 'collaborateur', 2), ('heurist:1519:73:288', 'PER-001020'): ('collaborateur', 3, 'collaborateur', 4), ('heurist:1519:73:288', 'PER-000883'): ('collaborateur', 4, 'collaborateur', 5), ('heurist:1519:73:288', 'PER-000255'): ('collaborateur', 5, 'collaborateur', 6)}
ORDERS={'heurist:1519:73:395': [['PER-000691', 'auteur', 1], ['PER-001865', 'auteur', 2], ['PER-001969', 'collaborateur', 1], ['PER-000355', 'collaborateur', 2], ['PER-000529', 'collaborateur', 3], ['PER-000635', 'collaborateur', 4], ['PER-000683', 'collaborateur', 5], ['PER-000375', 'collaborateur', 6]], 'heurist:1519:73:37577': [['PER-000139', 'auteur', 1], ['PER-001370', 'auteur', 2], ['PER-001991', 'auteur', 3], ['PER-000557', 'auteur', 4], ['PER-001910', 'collaborateur', 1], ['PER-000171', 'collaborateur', 2], ['PER-001355', 'collaborateur', 3], ['PER-000435', 'collaborateur', 4], ['PER-000209', 'collaborateur', 7]], 'heurist:1519:73:474': [['PER-001065', 'auteur', 1], ['PER-001509', 'auteur', 2], ['PER-001864', 'auteur', 3], ['PER-001229', 'auteur', 4], ['PER-000638', 'auteur', 5], ['PER-000046', 'auteur', 6], ['PER-002001', 'auteur', 7], ['PER-000851', 'auteur', 8]], 'heurist:1519:73:334': [['PER-001235', 'auteur', 1], ['PER-001042', 'collaborateur', 1], ['PER-000263', 'collaborateur', 3], ['PER-001039', 'collaborateur', 6], ['PER-001973', 'collaborateur', 7]], 'heurist:1519:73:499': [['PER-000547', 'auteur', 1], ['PER-001999', 'auteur', 2], ['PER-000352', 'collaborateur', 1], ['PER-000204', 'collaborateur', 2]], 'heurist:1519:73:288': [['PER-000712', 'auteur', 1], ['PER-000211', 'auteur', 2], ['PER-000725', 'auteur', 3], ['PER-000350', 'collaborateur', 1], ['PER-001975', 'collaborateur', 2], ['PER-001020', 'collaborateur', 4], ['PER-000883', 'collaborateur', 5], ['PER-000255', 'collaborateur', 6]]}
HORSEXT=[{'article_id': 'heurist:1519:73:474', 'person_id': 'PER-001065', 'role': 'auteur', 'position_in_role': 1}, {'article_id': 'heurist:1519:73:288', 'person_id': 'PER-000350', 'role': 'collaborateur', 'position_in_role': 1}]
class TestHist0836Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1963:]
        self.assertEqual(act["authorities"][:1963],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1964,2003)])
        self.assertEqual(fingerprint(new),"63afb004695ac664fabb7c5bf7366c7024b18f78689972f1bd59bb854c037e9e")
        old["authorities"]+=new;old["totals"]["authorities"]=2002
        self.assertEqual(act,old)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),123)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),3)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),9190)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4354:4393]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"5f138607724ccb7126ab8588a50ca8aa597259722ee16295d1d5ed459e4571cb")
        self.assertEqual(len(newr),39)
        self.assertEqual(len({x["article_id"] for x in newr}),38)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":30,"collaborateur":9})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1964,2003)})
        self.assertEqual(act["contributions"][4393:],HORSEXT)
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),24)
        self.assertEqual(sum(x[0]=="auteur" and x[2]=="collaborateur" for x in RANKS.values()),10)
        self.assertEqual(act["contributions"][:4354],old["contributions"])
        old["contributions"]+=newr+HORSEXT;old["totals"]={"articles":2434,"contributions":4395,"authorities":1871}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3881,"collaborateur":514})
        for cols in (("article_id","role","position_in_role"),("article_id","person_id","role")):
            keys=[tuple(x[k] for k in cols) for x in act["contributions"]]
            self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"]}
        for name in ('Robert Soulignac', 'Pierre Larderet', 'Henri Verdier', 'Robert Fabre', 'Marie Millet', 'Louis Clanché', 'Stéphane Gaillot', 'Guy Arnaud'):self.assertNotIn(name,people)
        for name,k,v in [('Linda Herveux', 'orcid', '0009-0000-8553-8026'), ('Laurent Deschodt', 'persee', '246996'), ('Mathieu Linlaud', 'bnf', 'cb16769464z'), ('Mathieu Linlaud', 'persee', '458816'), ('Werner Schoch', 'persee', '34255'), ('Claude Malagoli', 'orcid', '0009-0005-0440-4058')]:
            self.assertEqual(people[name]["identifiers"][k],v)
        rel=read("docs/data/personnes-articles.json")["contributions"]
        for aid,expected in ORDERS.items():
            self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]==aid},{tuple(v) for v in expected},aid)
        for r in [{'article_id': 'heurist:1519:73:437', 'nom': 'Otello Badan', 'per': 'PER-001989', 'role_retenu': 'auteur', 'rang_retenu': '1', 'source': 'HIST08_33_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.36.'}, {'article_id': 'heurist:1519:73:494', 'nom': 'Yannick Rialland', 'per': 'PER-001970', 'role_retenu': 'collaborateur', 'rang_retenu': '15', 'source': 'HIST08_35_arbitrages.tsv', 'observation': 'Rang précédemment réservé, pourvu dans HIST08.36.'}]:
            self.assertIn({"person_id":r["per"],"article_id":r["article_id"],"role":r["role_retenu"],"position_in_role":int(r["rang_retenu"])},rel)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=2002,revision_alignements="HIST08.36")
        m["articles_lies"].update(articles=2434,contributions=4395,autorites_reliees=1871,auteurs=3881,collaborateurs=514,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_35_LOT38.tsv","recette/personnes/HIST08_35_arbitrages.tsv","recette/personnes/HIST08_35_rangs_resolus.tsv","recette/personnes/HIST08_35_notes.md"):
            self.assertEqual(hist08_36_bytes(path),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_36_LOT39.tsv");self.assertEqual(len(rows),39)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4354:4393]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({r["nom"] for r in modified},{"Frédéric Adamski","Yannick Rialland","Laurent Deschodt","Magali Fabre","Jean Latour"})
        arb=tsv("recette/personnes/HIST08_36_arbitrages.tsv")
        self.assertEqual(len(arb),48)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual(Counter(x["traitement"] for x in arb),{'MAINTIEN_RELATION_PUBLIEE': 10, 'NOUVELLE_RELATION_QUALIFIEE': 6, 'CORRECTION_RELATION_PUBLIEE': 24, 'RANG_ATTESTE_HORS_LOT': 6, 'AJOUT_HORS_HEURIST': 2})
        self.assertEqual([(r["nom"],r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["article_id"]=="heurist:1519:73:288"],[('Marie-Pierre Rothé', 'auteur', 1), ('Julien Boislève', 'auteur', 2), ('Sébastien Barberan', 'auteur', 3), ('Benjamin Clément', 'collaborateur', 1), ('Magali Fabre', 'collaborateur', 2), ('Joël Françoise', 'collaborateur', 3), ('Raffaella Gafà', 'collaborateur', 4), ('Alain Genot', 'collaborateur', 5), ('Marc Heijmans', 'collaborateur', 6)])
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in arb if not r["per"]}, {('Sonja Willems', 2), ('Cécilia Cammas', 5), ('Benjamin Jagou', 4), ('Joël Françoise', 3), ('Hitomi Fujii', 6), ('Guillaume Gouzon', 5)})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_36_rangs_resolus.tsv")},{("Otello Badan",1),("Yannick Rialland",15)})
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_36_hors_heurist.tsv")},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in HORSEXT})
if __name__=="__main__":unittest.main()
