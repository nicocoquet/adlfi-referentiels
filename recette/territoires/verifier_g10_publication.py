#!/usr/bin/env python3
"""G10 : parité publique, conservation des témoins Mayotte et non-régression."""
import json
from verifier_organismes_independant import manifest_territoires_equal, personnes_original_equal
from preparer_g10_publication import ROOT, PATHS, SHA, BUDGET, REG, MAN, projection, make_manifest, make_registry, require, serial, sha, original

def main():
    files={}
    for level,path in PATHS.items():
        raw=(ROOT/path).read_bytes();files[path]=raw
        require(len(raw)<BUDGET[level],"Budget "+level)
        fc=json.loads(raw);p=fc["provenance"]
        require(p.pop("status")=="contours_cartographiques_de_reference","Statut")
        p["status"]="CANDIDAT_NON_PUBLIABLE"
        p.pop("reconstruction_g10")
        if level=="cira":
            require(p["schema"]=="adlfi.lieux.ressorts.geometries.v2","Schéma")
            p["schema"]="adlfi.recette.territoires.g10.v1"
        candidate=serial(fc)
        require(sha(candidate)==SHA[level] and projection(level,candidate)==raw,"Parité intégrale "+level)
        require(len(fc["features"])=={"departements":101,"regions":18,"cira":6}[level],"Effectifs")
        if level!="cira":
            def props(obj):return {f["properties"]["code"]:f["properties"] for f in obj["features"]}
            old=json.loads(original(path))
            require(props(fc)==props(old),"Propriétés "+level)
            code="976" if level=="departements" else "06"
            def witness(obj):return next(f for f in obj["features"] if f["properties"]["code"]==code)
            require(witness(fc)==witness(old),"Mayotte modifiée "+level)
            require(sha(serial(witness(fc)["geometry"]))=="b4bffbfe9d9d08f4ec96667f9af30828f76b62282ebd2e521eb726f96ec947a5","Empreinte Mayotte")
    r=json.loads((ROOT/REG).read_bytes())
    require(len(r["bindings"])==72 and len(r["products"])==14,"Effectifs G14")
    require(all(b["product_key"]=="g14-cira-2013" and b["reference_date"]=="2013-01-01" for b in r["bindings"][66:]),"Nouvelles associations G14")
    r["bindings"]=r["bindings"][:66];r["products"]=r["products"][:13]
    require(len(r["bindings"])==66 and len(r["products"])==13,"Effectifs G11")
    require(all(b["product_key"]=="g11-ctra-2020" and b["reference_date"]=="2020-01-01" for b in r["bindings"][61:]),"Nouvelles associations G11")
    r["bindings"]=r["bindings"][:61];r["products"]=r["products"][:12]
    require(r==make_registry(files),"Registre : seules les six associations et leur produit sont ajoutés")
    m=json.loads((ROOT/MAN).read_bytes());e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e.pop("reconstruction_2013")
    e["millesimes_geometriques"].remove(2013)
    e["geometries"].remove("data/territoires/cira-metropole-reference-2013.geojson")
    e.pop("reconstruction_2020");e["associations_geometriques"]=61
    e["millesimes_geometriques"].remove(2020);e["geometries"].remove("data/territoires/ctra-metropole-reference-2020.geojson")
    require(manifest_territoires_equal(m,make_manifest(files)),"Manifeste G10")
    require(len({(b["version_key"],b["reference_date"]) for b in r["bindings"]})==61,"Associations uniques")
    for p in r["products"][:-1]:
        path="docs/data/territoires/"+p["file"]
        require((ROOT/path).read_bytes()==original(path),"Ancien produit "+path)
    for path in ["docs/data/lieux-historique/index.json","docs/data/lieux-historique/index-ponts.json","docs/data/lieux-historique/rapport-2017.json","docs/data/personnes.json","docs/data/personnes-articles.json"]:
        equal = (personnes_original_equal(path, original(path)) if path in ("docs/data/personnes.json", "docs/data/personnes-articles.json")
                 else (ROOT/path).read_bytes()==original(path))
        require(equal,"Non-régression "+path)
    for year in range(2015,2027):
        if year not in (2017,2020):
            for level in ("regions","departements"):
                path=f"docs/data/lieux-historique/{level}-{year}.geojson"
                require((ROOT/path).read_bytes()==original(path),"Non-régression "+path)
    print("G10 publication OK : 125 géométries, 61 associations, 12 produits ; Mayotte conservée, registre institutionnel et autres millésimes inchangés.")
if __name__=="__main__":main()
