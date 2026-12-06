#!/usr/bin/env python3
"""G11 : parité publique, parité intégrale et non-régression."""
import json
from verifier_organismes_independant import manifest_territoires_equal, personnes_original_equal
from preparer_g11_publication import ROOT, PATHS, SHA, BUDGET, REG, MAN, projection, make_manifest, make_registry, require, serial, sha, original

def main():
    files={}
    for level,path in PATHS.items():
        raw=(ROOT/path).read_bytes();files[path]=raw
        require(len(raw)<BUDGET[level],"Budget "+level)
        fc=json.loads(raw);p=fc["provenance"]
        require(p.pop("status")=="contours_cartographiques_de_reference","Statut")
        p["status"]="CANDIDAT_NON_PUBLIABLE"
        p.pop("reconstruction_g11")
        if level=="ctra":
            require(p["schema"]=="adlfi.lieux.ressorts.geometries.v2","Schéma")
            p["schema"]="adlfi.recette.territoires.g11.v1"
        candidate=serial(fc)
        require(sha(candidate)==SHA[level] and projection(level,candidate)==raw,"Parité intégrale "+level)
        require(len(fc["features"])=={"departements":101,"regions":18,"ctra":5}[level],"Effectifs")
        if level!="ctra":
            def props(obj):return {f["properties"]["code"]:f["properties"] for f in obj["features"]}
            old=json.loads(original(path))
            require(props(fc)==props(old),"Propriétés "+level)
            require("exception_mayotte" not in p,"Pas d'exception Mayotte en 2020")
    r=json.loads((ROOT/REG).read_bytes())
    require(len(r["bindings"])==72 and len(r["products"])==14,"Effectifs G14")
    require(all(b["product_key"]=="g14-cira-2013" and b["reference_date"]=="2013-01-01" for b in r["bindings"][66:]),"Nouvelles associations G14")
    r["bindings"]=r["bindings"][:66];r["products"]=r["products"][:13]
    require(r==make_registry(files),"Registre : seules les cinq associations et leur produit sont ajoutés")
    m=json.loads((ROOT/MAN).read_bytes());e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e.pop("reconstruction_2013");e["associations_geometriques"]=66
    e["millesimes_geometriques"].remove(2013);e["geometries"].remove("data/territoires/cira-metropole-reference-2013.geojson")
    require(manifest_territoires_equal(m,make_manifest(files)),"Manifeste G11")
    require(len({(b["version_key"],b["reference_date"]) for b in r["bindings"]})==66,"Associations uniques")
    for p in r["products"][:-1]:
        path="docs/data/territoires/"+p["file"]
        require((ROOT/path).read_bytes()==original(path),"Ancien produit "+path)
    for path in ["docs/data/lieux-historique/index.json","docs/data/lieux-historique/index-ponts.json","docs/data/lieux-historique/rapport-2020.json","docs/data/personnes.json","docs/data/personnes-articles.json"]:
        equal = (personnes_original_equal(path, original(path)) if path in ("docs/data/personnes.json", "docs/data/personnes-articles.json")
                 else (ROOT/path).read_bytes()==original(path))
        require(equal,"Non-régression "+path)
    for year in range(2015,2027):
        if year!=2020:
            for level in ("regions","departements"):
                path=f"docs/data/lieux-historique/{level}-{year}.geojson"
                require((ROOT/path).read_bytes()==original(path),"Non-régression "+path)
    print("G11 publication OK : 124 géométries, 66 associations, 13 produits ; série métropolitaine complète, registre institutionnel et autres millésimes inchangés.")
if __name__=="__main__":main()
