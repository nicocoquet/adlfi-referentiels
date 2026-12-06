"""G06 : parité scientifique entre les sources de recette et les fichiers publics."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path
from recette.territoires.g06.assembler_navigation import validate_catalogue, build_links

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/"docs"
R=ROOT/"recette/territoires"
PUB=DOCS/"data/territoires"
BASE="38cd0c2967943eab31d3401e3777df2237f79aca"

def read(p): return json.loads(p.read_bytes())
def git_original(rel): return subprocess.check_output(["git","show",BASE+":"+rel],cwd=ROOT)

class TerritoiresPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg=read(R/"lot01-ressorts-candidates-v01.json")
        cls.qual=read(R/"qualification-geometrique-g04-v01.json")
        cls.public=read(PUB/"registre.json")
        cls.report=read(R/"rapport-g04-audit-compatibilite.json")

    def test_catalogue_projection_exacte(self):
        actual=DOCS/"data/organismes.json"
        snapshot=R/"organismes_165_CANDIDAT.json"
        # La parité G06 est historique : ne pas figer le catalogue vivant.
        validate_catalogue(snapshot)
        archived={a["id"]:a for a in read(snapshot)["authorities"]}
        current={a["id"]:a for a in read(actual)["authorities"]}
        for ident in self.public["catalogue_links"]:
            self.assertIn(ident,current)
            before,after=archived[ident],current[ident]
            for field in ("kind","names","classification","activity","validation"):
                self.assertEqual(after[field],before[field],(ident,field))
            self.assertTrue(after["presentation"]["visible"])

    def test_registre_et_liens(self):
        p=self.public
        self.assertEqual(p["schema"],"adlfi.lieux.ressorts.v2")
        self.assertEqual(len(p["territories"]),13)
        self.assertEqual(len(p["versions"]),14)
        old={t["key"]:t for t in self.reg["territories"]}
        for t in p["territories"]:
            self.assertEqual(t["authority_id"],old[t["key"]]["authority_id_candidate"])
            self.assertNotIn("authority_id_candidate",t)
        self.assertEqual(p["annual_states"],self.qual["annual_states"])
        self.assertEqual(p["bindings"][:14],self.qual["bindings"])
        self.assertEqual(len(p["bindings"]),72)
        self.assertEqual(p["sources"],self.reg["sources"])
        self.assertEqual(p["non_regulatory_evidence"],self.reg["non_regulatory_evidence"])
        self.assertEqual(p["documentary_reservations"],self.reg["open_questions"])
        versions={v["key"]:v for v in self.reg["versions"]}
        bindings={b["version_key"]:b for b in self.qual["bindings"]}
        for v in p["versions"]:
            o=versions[v["key"]]
            self.assertEqual(v["members"],o["members"])
            self.assertEqual(v["sources"],o["sources"])
            self.assertEqual(v["status"],"composition_reglementaire_attestee")
            self.assertEqual(v["geometry"],bindings[v["key"]])
            for k in ("from","to_exclusive"):
                self.assertEqual(v["interval"][k],o["interval"][k])
        links=build_links(self.reg,self.qual)
        self.assertEqual(set(p["catalogue_links"]),set(links))
        self.assertEqual(sum(map(len,links.values())),14)
        self.assertEqual(len(links["ORG-0763"]),2)

    def test_geometries_strictement_identiques(self):
        hashes=dict(self.report["backup"]["geometry_files"])
        seen=set()
        for product in self.qual["products"]:
            rel=product["key"]+"/"+product["file"]
            raw=(R/"produits-g04"/rel).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),hashes[rel])
            old=json.loads(raw)
            # Le témoin G06 demeure inchangé ; G08 vérifie séparément sa nouvelle projection.
            new=json.loads(subprocess.check_output(["git","show","6b96c81e040f744732f697c96cb3408ea98d5ef6:docs/data/territoires/"+product["file"]],cwd=ROOT)) if product["key"]=="g02b" else read(PUB/product["file"])
            self.assertEqual(new["type"],"FeatureCollection")
            self.assertEqual(new["provenance"]["schema"],"adlfi.lieux.ressorts.geometries.v1")
            self.assertEqual(new["provenance"]["status"],"contours_cartographiques_de_reference")
            self.assertEqual(new["provenance"]["source_recette"]["sha256"],hashes[rel])
            old_features={f["properties"]["version_key"]:f for f in old["features"]}
            new_features={f["properties"]["version_key"]:f for f in new["features"]}
            self.assertEqual(set(old_features),set(new_features))
            self.assertEqual(set(new_features),set(product["versions"]))
            self.assertFalse(seen.intersection(new_features))
            seen.update(new_features)
            for k,f in new_features.items():
                self.assertEqual(f["geometry"],old_features[k]["geometry"])
                expected=dict(old_features[k]["properties"])
                expected["authority_id"]=expected.pop("authority_id_candidate")
                expected["geometry_edition"]=product["edition"]
                self.assertEqual(f["properties"],expected)
        self.assertEqual(len(seen),14)

    def test_manifest_et_non_regression_autres_modules(self):
        before=json.loads(git_original("docs/data/manifest.json"))
        after=read(DOCS/"data/manifest.json")
        self.assertEqual(set(after["modules"]),set(before["modules"]))
        self.assertEqual(
            after["modules"]["natures-operations"],
            before["modules"]["natures-operations"]
        )
        # Non-régression historique sur le témoin G07 immuable.
        witness = "6b96c81e040f744732f697c96cb3408ea98d5ef6"
        historical = json.loads(subprocess.check_output(
            ["git", "show", witness + ":docs/data/manifest.json"],
            cwd=ROOT
        ))
        self.assertEqual(
            historical["modules"]["personnes"],
            before["modules"]["personnes"]
        )
        lieux=dict(after["modules"]["lieux"]);entry=lieux.pop("ressorts_archeologiques")
        self.assertEqual(lieux,before["modules"]["lieux"])
        self.assertEqual((entry["autorites_liees"],entry["versions"]),(13,14))
        self.assertTrue(all((DOCS/x).is_file() for x in [entry["data"],*entry["geometries"]]))
        org=after["modules"]["organismes"]
        catalogue=read(DOCS/"data/organismes.json")
        totals=catalogue["totals"]
        for key,source in (("autorites","authorities"),("autorites_visibles","catalog_included"),("autorites_exclues","catalog_excluded"),("organismes","organismes"),("services","services")):
            self.assertEqual(org[key],totals[source],key)
        self.assertEqual(org["relations"],len(catalogue["relations"]))
        self.assertEqual(org["source_sha256"],catalogue["provenance"]["source_sha256"])
        self.assertEqual(org["ressorts_lies"],len(self.public["catalogue_links"]))
        for year in range(2015,2027):
            for level in ("regions","departements"):
                rel=f"docs/data/lieux-historique/{level}-{year}.geojson"
                if year in (2015,2016,2017,2020):
                    self.assertEqual(subprocess.check_output(["git","show","6b96c81e040f744732f697c96cb3408ea98d5ef6:"+rel],cwd=ROOT),git_original(rel))
                else:
                    self.assertEqual((ROOT/rel).read_bytes(),git_original(rel))
        for rel in ("docs/data/personnes.json",
                    "docs/data/personnes-articles.json"):
            self.assertEqual(
                subprocess.check_output(
                    ["git", "show", witness + ":" + rel], cwd=ROOT
                ),
                git_original(rel)
            )

if __name__=="__main__":unittest.main()
