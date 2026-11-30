#!/usr/bin/env python3
"""G09 : parité publique avec les trois candidats, et conservation du registre initial."""
import json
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
    require(r==make_registry(files),"Registre : seules les six associations et leur produit sont ajoutés")
    require(json.loads((ROOT/MAN).read_bytes())==make_manifest(files),"Manifeste")
    require(len({(b["version_key"],b["reference_date"]) for b in r["bindings"]})==55,"Associations uniques")
    for path in ["docs/data/lieux-historique/index.json","docs/data/organismes.json","docs/data/personnes.json","docs/data/personnes-articles.json"]:
        require((ROOT/path).read_bytes()==original(path),"Non-régression "+path)
    for year in range(2015,2027):
        if year!=2016:
            for level in ("regions","departements"):
                path=f"docs/data/lieux-historique/{level}-{year}.geojson"
                require((ROOT/path).read_bytes()==original(path),"Non-régression "+path)
    print("G09 publication OK : 115 géométries, 55 associations, 11 produits ; registre institutionnel et autres millésimes conservés.")
if __name__=="__main__":main()
