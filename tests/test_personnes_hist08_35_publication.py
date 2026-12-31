"""HIST08.35 : lot retenu, Gergovie, conservation et rangs résolus."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_34_snapshot import snapshot_bytes,snapshot_json
from hist08_35_snapshot import snapshot_bytes as hist08_35_bytes,snapshot_json as hist08_35_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_35_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    return list(csv.DictReader(hist08_35_bytes(path).decode("utf-8").splitlines(),delimiter="\t"))
RANKS={('heurist:1519:73:494', 'PER-000173'): ('auteur', 2, 'collaborateur', 1), ('heurist:1519:73:494', 'PER-001889'): ('auteur', 3, 'collaborateur', 2), ('heurist:1519:73:494', 'PER-000358'): ('auteur', 4, 'collaborateur', 3), ('heurist:1519:73:494', 'PER-001323'): ('auteur', 5, 'collaborateur', 4), ('heurist:1519:73:494', 'PER-001831'): ('auteur', 7, 'collaborateur', 6), ('heurist:1519:73:494', 'PER-000610'): ('auteur', 9, 'collaborateur', 8), ('heurist:1519:73:494', 'PER-000630'): ('auteur', 10, 'collaborateur', 9), ('heurist:1519:73:494', 'PER-000472'): ('auteur', 11, 'collaborateur', 10), ('heurist:1519:73:494', 'PER-000245'): ('auteur', 12, 'collaborateur', 11), ('heurist:1519:73:494', 'PER-000659'): ('auteur', 13, 'collaborateur', 12), ('heurist:1519:73:494', 'PER-000180'): ('auteur', 14, 'collaborateur', 13), ('heurist:1519:73:494', 'PER-001252'): ('auteur', 17, 'collaborateur', 16)}
class TestHist0835Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1925:]
        self.assertEqual(act["authorities"][:1925],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1926,1964)])
        self.assertEqual(fingerprint(new),"f0891a5163ffcd6786fa3c676ca3d710b1452088246e19d4ef36a3ddbd12610b")
        old["authorities"]+=new;old["totals"]["authorities"]=1963
        self.assertEqual(act,old)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),119)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),5)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),9067)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4316:]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),"b14a027ed049a847e4e0ca1b3a226f168d10bb916c438bcaf624f6dac4047076")
        self.assertEqual(len(newr),38)
        self.assertEqual(len({x["article_id"] for x in newr}),36)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":31,"collaborateur":7})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1926,1964)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),12)
        self.assertEqual(act["contributions"][:4316],old["contributions"])
        old["contributions"]+=newr;old["totals"]={"articles":2434,"contributions":4354,"authorities":1832}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3860,"collaborateur":494})
        for cols in (("article_id","role","position_in_role"),("article_id","person_id","role")):
            keys=[tuple(x[k] for k in cols) for x in act["contributions"]]
            self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"]}
        for name in ("Louis Clanché","Stéphane Gaillot"):
            self.assertNotIn(name,people)
        for name,k,v in [('Benjamin Saint-Jean-Vitus', 'idhal', 'benjamin-saint-jean-vitus'), ('Laurent Chrzanovski', 'orcid', '0000-0002-1554-6538'), ('Sabine Panzram', 'orcid', '0000-0002-5722-7869'), ('Sophie Martin', 'persee', '224705'), ('Tomoo Mukai', 'orcid', '0000-0002-5918-6992'), ('François Boyer', 'persee', '175815'), ('Monique Le Nézet-Célestin', 'persee', '236051'), ('Pierre-Christian Blin', 'persee', '170854')]:
            self.assertEqual(people[name]["identifiers"][k],v)
        rel=read("docs/data/personnes-articles.json")["contributions"]
        expected=[['PER-000153', 'auteur', 1], ['PER-000173', 'collaborateur', 1], ['PER-001889', 'collaborateur', 2], ['PER-000358', 'collaborateur', 3], ['PER-001323', 'collaborateur', 4], ['PER-001960', 'collaborateur', 5], ['PER-001831', 'collaborateur', 6], ['PER-000610', 'collaborateur', 8], ['PER-000630', 'collaborateur', 9], ['PER-000472', 'collaborateur', 10], ['PER-000245', 'collaborateur', 11], ['PER-000659', 'collaborateur', 12], ['PER-000180', 'collaborateur', 13], ['PER-001962', 'collaborateur', 14], ['PER-001252', 'collaborateur', 16]]
        self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]=="heurist:1519:73:494"},{tuple(v) for v in expected})
        for name,aid,rank in (("Carole Vissac","heurist:1519:73:37565",17),("Tomoo Mukai","heurist:1519:73:505",5),("Agathe Fourmont","heurist:1519:73:494",5),("Béatrice Prat","heurist:1519:73:494",14)):
            self.assertIn({"person_id":people[name]["id"],"article_id":aid,"role":"collaborateur","position_in_role":rank},rel)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1963,revision_alignements="HIST08.35")
        m["articles_lies"].update(articles=2434,contributions=4354,autorites_reliees=1832,auteurs=3860,collaborateurs=494,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_34_LOT40.tsv","recette/personnes/HIST08_34_arbitrages.tsv","recette/personnes/HIST08_34_hors_heurist.tsv","recette/personnes/HIST08_34_notes.md"):
            self.assertEqual(hist08_35_bytes(path),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_35_LOT38.tsv");self.assertEqual(len(rows),38)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4316:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({r["nom"] for r in modified},{"Carole Vissac","Tomoo Mukai","Agathe Fourmont","Béatrice Prat"})
        arb=tsv("recette/personnes/HIST08_35_arbitrages.tsv")
        self.assertEqual(len(arb),17)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual(Counter(x["traitement"] for x in arb),{"CORRECTION_RELATION_PUBLIEE":12,"MAINTIEN_RELATION_PUBLIEE":1,"NOUVELLE_RELATION_QUALIFIEE":2,"RANG_ATTESTE_HORS_LOT":2})
        self.assertEqual([r["nom"] for r in arb],["Frédéric Trément","Jacqueline Argant","Jean-Gabriel Bréhéret","Manon Cabanis","Bertrand Dousteyssier","Agathe Fourmont","Gabriel Fournier","René Liabeuf","Gilles Loison","José Antonio López Sáez","Jean-Jacques Macaire","Philippe Marinval","Christine Mennessier-Jouannet","Pierre-Yves Milcent","Béatrice Prat","Yannick Rialland","Gérard Vernet"])
        self.assertEqual([(r["role_retenu"],int(r["rang_retenu"])) for r in arb],[("auteur",1)]+[("collaborateur",i) for i in range(1,17)])
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in arb if not r["per"]},{("René Liabeuf",7),("Yannick Rialland",15)})
        self.assertEqual({(r["nom"],int(r["rang_retenu"])) for r in tsv("recette/personnes/HIST08_35_rangs_resolus.tsv")},{("Carole Vissac",17),("Tomoo Mukai",5)})
if __name__=="__main__":unittest.main()
