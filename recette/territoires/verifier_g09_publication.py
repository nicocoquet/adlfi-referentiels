#!/usr/bin/env python3
"""G09 : parité publique avec les trois candidats, et conservation du registre initial."""
import json
from verifier_organismes_independant import manifest_territoires_equal, personnes_original_equal
from preparer_g09_publication import ROOT, PATHS, SHA, BUDGET, REG, MAN, projection, make_manifest, make_registry, require, serial, sha, original

def main():
    files={}
    for level,path in PATHS.items():
        raw=(ROOT/path).read_bytes();files[path]=raw
        require(len(raw)<BUDGET[level],"Budget "+level)
        fc=json.loads(raw);p=fc["provenance"]
        require(p.pop("status")=="contours_cartographiques_de_reference","Statut")
        p["status"]="CANDIDAT_NON_PUBLIABLE"
        p.pop("reconstruction_g09")
        if level=="cira":
            require(p["schema"]=="adlfi.lieux.ressorts.geometries.v2","Schéma")
            p["schema"]="adlfi.recette.territoires.g09.v1"
        candidate=serial(fc)
        require(sha(candidate)==SHA[level] and projection(level,candidate)==raw,"Parité intégrale "+level)
        require(len(fc["features"])=={"departements":96,"regions":13,"cira":6}[level],"Effectifs")
        if level!="cira":
            def props(obj):return {f["properties"]["code"]:f["properties"] for f in obj["features"]}
            require(props(fc)==props(json.loads(original(path))),"Propriétés "+level)
    r=json.loads((ROOT/REG).read_bytes())
    require(len(r["bindings"])==72 and len(r["products"])==14,"Effectifs G14")
    require(all(b["product_key"]=="g14-cira-2013" and b["reference_date"]=="2013-01-01" for b in r["bindings"][66:]),"Nouvelles associations G14")
    r["bindings"]=r["bindings"][:66];r["products"]=r["products"][:13]
    require(len(r["bindings"])==66 and len(r["products"])==13,"Effectifs G11")
    require(all(b["product_key"]=="g11-ctra-2020" and b["reference_date"]=="2020-01-01" for b in r["bindings"][61:]),"Nouvelles associations G11")
    r["bindings"]=r["bindings"][:61];r["products"]=r["products"][:12]
    require(len(r["bindings"])==61 and len(r["products"])==12,"Effectifs G10")
    require(all(b["product_key"]=="g10-cira-2017" and b["reference_date"]=="2017-01-01" for b in r["bindings"][55:]),"Nouvelles associations G10")
    r["bindings"]=r["bindings"][:55];r["products"]=r["products"][:11]
    require(r==make_registry(files),"Registre : seules les six associations et leur produit sont ajoutés")
    m=json.loads((ROOT/MAN).read_bytes());e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e.pop("reconstruction_2013")
    e["millesimes_geometriques"].remove(2013)
    e["geometries"].remove("data/territoires/cira-metropole-reference-2013.geojson")
    e.pop("reconstruction_2020")
    e["millesimes_geometriques"].remove(2020)
    e["geometries"].remove("data/territoires/ctra-metropole-reference-2020.geojson")
    e.pop("reconstruction_2017");e["associations_geometriques"]=55
    e["millesimes_geometriques"].remove(2017);e["geometries"].remove("data/territoires/cira-metropole-reference-2017.geojson")
    require(manifest_territoires_equal(m,make_manifest(files)),"Manifeste G09")
    require(len({(b["version_key"],b["reference_date"]) for b in r["bindings"]})==55,"Associations uniques")
    for path in ["docs/data/lieux-historique/index.json","docs/data/personnes.json","docs/data/personnes-articles.json"]:
        equal = (personnes_original_equal(path, original(path)) if path in ("docs/data/personnes.json", "docs/data/personnes-articles.json")
                 else (ROOT/path).read_bytes()==original(path))
        require(equal,"Non-régression "+path)
    for year in range(2015,2027):
        if year not in (2016,2017,2020):
            for level in ("regions","departements"):
                path=f"docs/data/lieux-historique/{level}-{year}.geojson"
                require((ROOT/path).read_bytes()==original(path),"Non-régression "+path)
    print("G09 publication OK : 115 géométries, 55 associations, 11 produits ; registre institutionnel et autres millésimes conservés.")
if __name__=="__main__":main()
