"""HIST08.34 : ajouts qualifiés, reclassements des deux articles, rangs réservés."""
import csv,hashlib,json,unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_33_snapshot import snapshot_bytes,snapshot_json
from hist08_34_snapshot import snapshot_bytes as hist08_34_bytes,snapshot_json as hist08_34_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_34_json(path)
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def tsv(path):
    return list(csv.DictReader(hist08_34_bytes(path).decode("utf-8").splitlines(),delimiter="\t"))
RANKS={('heurist:1519:73:505', 'PER-000359'): ('auteur', 6, 'auteur', 1), ('heurist:1519:73:505', 'PER-001187'): ('auteur', 7, 'auteur', 2), ('heurist:1519:73:505', 'PER-001351'): ('auteur', 8, 'collaborateur', 1), ('heurist:1519:73:505', 'PER-000663'): ('auteur', 10, 'collaborateur', 3), ('heurist:1519:73:505', 'PER-001184'): ('auteur', 11, 'collaborateur', 4), ('heurist:1519:73:505', 'PER-000835'): ('auteur', 13, 'collaborateur', 6), ('heurist:1519:73:505', 'PER-000713'): ('auteur', 14, 'collaborateur', 7), ('heurist:1519:73:505', 'PER-000724'): ('auteur', 1, 'collaborateur', 8), ('heurist:1519:73:505', 'PER-001198'): ('auteur', 3, 'collaborateur', 10), ('heurist:1519:73:505', 'PER-001073'): ('auteur', 4, 'collaborateur', 11), ('heurist:1519:73:505', 'PER-000542'): ('auteur', 5, 'collaborateur', 12), ('heurist:1519:73:37565', 'PER-000471'): ('auteur', 3, 'auteur', 2), ('heurist:1519:73:37565', 'PER-000832'): ('auteur', 4, 'collaborateur', 1), ('heurist:1519:73:37565', 'PER-000418'): ('auteur', 5, 'collaborateur', 2), ('heurist:1519:73:37565', 'PER-000106'): ('auteur', 7, 'collaborateur', 4), ('heurist:1519:73:37565', 'PER-000107'): ('auteur', 8, 'collaborateur', 5), ('heurist:1519:73:37565', 'PER-001518'): ('auteur', 9, 'collaborateur', 6), ('heurist:1519:73:37565', 'PER-001380'): ('auteur', 12, 'collaborateur', 10), ('heurist:1519:73:37565', 'PER-000819'): ('auteur', 14, 'collaborateur', 12), ('heurist:1519:73:37565', 'PER-000075'): ('auteur', 16, 'collaborateur', 14), ('heurist:1519:73:37565', 'PER-001012'): ('auteur', 17, 'collaborateur', 15), ('heurist:1519:73:37565', 'PER-000671'): ('auteur', 18, 'collaborateur', 16)}
class TestHist0834Publication(unittest.TestCase):
    def test_append_only_people(self):
        path="docs/data/personnes.json"
        old=snapshot_json(path);act=read(path);new=act["authorities"][1884:]
        self.assertEqual(act["authorities"][:1884],old["authorities"])
        self.assertEqual([x["id"] for x in new],[f"PER-{i:06d}" for i in range(1885,1926)])
        self.assertEqual(fingerprint(new),'79d0051f701548abc15f56a7ec652d79ad5dfd49d4511c5db558af712af32ebe')
        expected=old;expected["authorities"]+=new;expected["totals"]["authorities"]=1925
        self.assertEqual(act,expected)
        self.assertEqual(sum(len(x["identifiers"]) for x in new),160)
        self.assertEqual(sum(len(x.get("name_variants",[])) for x in new),10)
        self.assertTrue(all(x["contributions_count"]==0 for x in new))
        ids=[(k,v.casefold()) for x in act["authorities"] for k,v in x["identifiers"].items()]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),8948)
        Draft202012Validator(read("docs/schemas/personnes.schema.json")).validate(act)
    def test_biblio_and_exact_delta(self):
        path="docs/data/personnes-articles.json"
        old=snapshot_json(path);act=read(path);newr=act["contributions"][4275:]
        self.assertEqual(act["articles"],old["articles"])
        self.assertEqual(fingerprint(newr),'bb1ee132a9d73423ad8ddb1312e4da9780e7428dc293aadf55edf7a9626ff9c8')
        self.assertEqual(len(newr),41)
        self.assertEqual(len({x["article_id"] for x in newr}),37)
        self.assertTrue({x["article_id"] for x in newr}<={x["id"] for x in old["articles"]})
        self.assertEqual(Counter(x["role"] for x in newr),{"auteur":37,"collaborateur":4})
        self.assertEqual({x["person_id"] for x in newr},{f"PER-{i:06d}" for i in range(1885,1926)})
        seen=set()
        for row in old["contributions"]:
            key=(row["article_id"],row["person_id"])
            if key in RANKS:
                r0,p0,r1,p1=RANKS[key]
                self.assertEqual((row["role"],row["position_in_role"]),(r0,p0))
                row.update(role=r1,position_in_role=p1);seen.add(key)
        self.assertEqual(seen,set(RANKS));self.assertEqual(len(seen),22)
        self.assertEqual(sum(r0!=r1 for r0,p0,r1,p1 in RANKS.values()),19)
        self.assertEqual(act["contributions"][:4275],old["contributions"])
        old["contributions"]+=newr
        old["scope_note"]='Corpus bibliographique pilote non exhaustif de Gallia et Gallia Préhistoire, export Heurist du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34).'
        old["totals"]={"articles":2434,"contributions":4316,"authorities":1794}
        self.assertEqual(act,old)
        self.assertEqual(Counter(x["role"] for x in act["contributions"]),{"auteur":3841,"collaborateur":475})
        slots=[(x["article_id"],x["role"],x["position_in_role"]) for x in act["contributions"]]
        self.assertEqual(len(slots),len(set(slots)))
        keys=[(x["article_id"],x["person_id"],x["role"]) for x in act["contributions"]]
        self.assertEqual(len(keys),len(set(keys)))
        Draft202012Validator(read("docs/schemas/personnes-articles.schema.json")).validate(act)
    def test_visas(self):
        people={x["name"]:x for x in read("docs/data/personnes.json")["authorities"][1884:]}
        self.assertEqual(people["Alison Kohn"]["identifiers"],{"idref":"243538898","persee":"223673"})
        self.assertEqual(people["Frédéric Mercier"]["identifiers"],{"idref":"088742962","bnf":"cb13021785c","persee":"1564381","wikidata":"Q138572509"})
        self.assertEqual(people["Sandrine Linger-Riquier"]["identifiers"]["idref"],"091303702")
        self.assertEqual(people["Franz Schubert"]["identifiers"]["wikidata"],"Q137001439")
        for nom,orcid in (("Sandrine Linger-Riquier","0009-0002-6795-2084"),("Christophe Durlet","0000-0003-2834-1715"),("Stéphanie Guédon","0000-0002-6481-9272"),("Loïc Gaëtan","0009-0004-2850-8743"),("Almudena Domínguez Arranz","0000-0001-6122-3433")):
            self.assertEqual(people[nom]["identifiers"]["orcid"],orcid)
        rel=read("docs/data/personnes-articles.json")["contributions"]
        expected={'heurist:1519:73:505': [['PER-000359', 'auteur', 1], ['PER-001187', 'auteur', 2], ['PER-001351', 'collaborateur', 1], ['PER-000663', 'collaborateur', 3], ['PER-001184', 'collaborateur', 4], ['PER-000835', 'collaborateur', 6], ['PER-000713', 'collaborateur', 7], ['PER-000724', 'collaborateur', 8], ['PER-001901', 'collaborateur', 9], ['PER-001198', 'collaborateur', 10], ['PER-001073', 'collaborateur', 11], ['PER-000542', 'collaborateur', 12]], 'heurist:1519:73:37565': [['PER-000471', 'auteur', 2], ['PER-000832', 'collaborateur', 1], ['PER-000418', 'collaborateur', 2], ['PER-000106', 'collaborateur', 4], ['PER-000107', 'collaborateur', 5], ['PER-001518', 'collaborateur', 6], ['PER-001895', 'collaborateur', 8], ['PER-001925', 'collaborateur', 9], ['PER-001380', 'collaborateur', 10], ['PER-000819', 'collaborateur', 12], ['PER-001908', 'collaborateur', 13], ['PER-000075', 'collaborateur', 14], ['PER-001012', 'collaborateur', 15], ['PER-000671', 'collaborateur', 16]]}
        for aid,vals in expected.items():self.assertEqual({(x["person_id"],x["role"],x["position_in_role"]) for x in rel if x["article_id"]==aid},{tuple(v) for v in vals})
        for name,aid,rank in (("Jean Piton","heurist:1519:73:505",9),("Stéphanie Guédon","heurist:1519:73:37565",8),("Gabriel Rocque","heurist:1519:73:37565",13)):
            self.assertIn({"person_id":people[name]["id"],"article_id":aid,"role":"collaborateur","position_in_role":rank},rel)
        self.assertIn({"person_id":people["Germaine Henri-Martin"]["id"],"article_id":"heurist:1519:73:37847","role":"auteur","position_in_role":2},rel)
        self.assertIn({"person_id":"PER-000341","article_id":"heurist:1519:73:37847","role":"auteur","position_in_role":1},rel)
        self.assertEqual(people['Jean-François Guéguen'],{'id': 'PER-001925', 'name': 'Jean-François Guéguen', 'family_name': 'Guéguen', 'name_idref': '', 'identifiers': {'idref': '302241930'}, 'contributions_count': 0, 'name_variants': []})
        self.assertIn({'article_id': 'heurist:1519:73:37565', 'person_id': 'PER-001925', 'role': 'collaborateur', 'position_in_role': 9},rel)
    def test_manifest_and_conservation(self):
        expected=snapshot_json("docs/data/manifest.json");m=expected["modules"]["personnes"]
        m.update(autorites_validees=1925,revision_alignements="HIST08.34")
        m["articles_lies"].update(source='Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)',articles=2434,contributions=4316,autorites_reliees=1794,auteurs=3841,collaborateurs=475,par_revue={'gallia': 1693, 'gallia_prehistoire': 741})
        self.assertEqual(read("docs/data/manifest.json"),expected)
        for path in ("docs/data/personnes-chronologie-adlfi.json","docs/data/personnes-fonctions.json","docs/data/personnes-fonctions-editoriales.json","docs/data/personnes-fonctions-complementaires.json","docs/data/personnes-relations-institutionnelles.json","docs/data/organismes.json","docs/personnes/index.html","docs/assets/personnes.js","docs/assets/personnes.css","recette/personnes/HIST08_33_LOT40.tsv","recette/personnes/HIST08_33_arbitrages.tsv","recette/personnes/HIST08_33_notes.md"):
            self.assertEqual(hist08_34_bytes(path),snapshot_bytes(path),path)
    def test_journal_and_complete_order(self):
        rows=tsv("recette/personnes/HIST08_34_LOT40.tsv");self.assertEqual(len(rows),40)
        self.assertEqual({(r["per"],r["article_id"],r["role_retenu"],int(r["position_retenue"])) for r in rows+tsv("recette/personnes/HIST08_34_hors_heurist.tsv")},{(r["person_id"],r["article_id"],r["role"],r["position_in_role"]) for r in read("docs/data/personnes-articles.json")["contributions"][4275:]})
        modified=[r for r in rows if (r["role_retenu"],r["position_retenue"])!=(r["role_heurist"],r["position_heurist"])]
        self.assertEqual({(r["nom"],r["role_heurist"],r["position_heurist"],r["role_retenu"],r["position_retenue"]) for r in modified},{("Jean Piton","auteur","2","collaborateur","9"),("Stéphanie Guédon","auteur","11","collaborateur","8"),("Gabriel Rocque","auteur","15","collaborateur","13")})
        arb=tsv("recette/personnes/HIST08_34_arbitrages.tsv")
        self.assertEqual(len(arb),33)
        self.assertEqual({(r["article_id"],r["per"]):(r["role_heurist"],int(r["rang_heurist"]),r["role_retenu"],int(r["rang_retenu"])) for r in arb if r["traitement"]=="CORRECTION_RELATION_PUBLIEE"},RANKS)
        self.assertEqual(Counter(x["traitement"] for x in arb),{"CORRECTION_RELATION_PUBLIEE":22,"NOUVELLE_RELATION_QUALIFIEE":3,"RANG_ATTESTE_HORS_LOT":7,"NOUVELLE_RELATION_HORS_HEURIST":1})
        order={
            "heurist:1519:73:505": ["Michel Bonifay","Claude Raynaud","Frédéric Berthault","Stéphane Bien","Élise Boucharlat","Danièle Foy","Tomoo Mukai","Emmanuel Pellegrino","Jean-Pierre Pelletier","Dominique Pieri","Jean Piton","Yves Rigoir","Tony Silvino","Jean-Christophe Tréglia"],
            "heurist:1519:73:37565": ["Lucie Carpentier","Sandra Sicard","Christelle Belingard","Isabelle Bertrand","Sophie Bujard","Arnaud Coutelas","Cécile Doulan","Chloé Genies","Morgan Grall","Stéphanie Guédon","Jean-François Guéguen","David Hourcade","Joachim Le Bomin","Christophe Loiseau","Gabriel Rocque","Florian Sarreste","Sylvie Soulas","Graziella Tendron","Carole Vissac"]
        }
        for aid,names in order.items():
            seq=sorted((r for r in arb if r["article_id"]==aid),key=lambda x:int(x["rang_global_publication"]))
            self.assertEqual([r["nom"] for r in seq],names)
            self.assertEqual([(r["role_retenu"],int(r["rang_retenu"])) for r in seq],[("auteur",1),("auteur",2)]+[("collaborateur",i) for i in range(1,len(names)-1)])
        g=next(r for r in arb if r["nom"]=="Jean-François Guéguen")
        self.assertEqual((g["per"],g["role_heurist"],g["rang_heurist"],g["role_retenu"],g["rang_retenu"]),("PER-001925","","","collaborateur","9"))
        comp=tsv("recette/personnes/HIST08_34_hors_heurist.tsv")
        self.assertEqual(len(comp),1)
        self.assertEqual((comp[0]["per"],comp[0]["idref"],comp[0]["role_heurist"],comp[0]["position_heurist"]),("PER-001925","302241930","",""))
if __name__=="__main__":unittest.main()
