#!/usr/bin/env python3
"""Vérifier la publication G08, parité avec les 3 candidats qualifiés sans Shapely."""
import json
from verifier_organismes_independant import manifest_territoires_equal, personnes_original_equal
from pathlib import Path
from preparer_g08_publication import ROOT, BASE, QUAL, PATHS, SHA, BUDGET, original, require, serial, sha, projection

def main():
    m=json.loads((ROOT/"docs/data/manifest.json").read_bytes())
    before=json.loads(original("docs/data/manifest.json"))
    reconstruction=m["modules"]["lieux"]["ressorts_archeologiques"].pop("reconstruction_2015")
    e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e.pop("reconstruction_2016")
    e.pop("reconstruction_2013")
    e["millesimes_geometriques"].remove(2013)
    e["geometries"].remove("data/territoires/cira-metropole-reference-2013.geojson")
    e.pop("reconstruction_2020")
    e["millesimes_geometriques"].remove(2020)
    e["geometries"].remove("data/territoires/ctra-metropole-reference-2020.geojson")
    e.pop("reconstruction_2017")
    e["associations_geometriques"]=49
    e["millesimes_geometriques"].remove(2016)
    e["millesimes_geometriques"].remove(2017)
    e["geometries"].remove("data/territoires/cira-metropole-reference-2016.geojson")
    e["geometries"].remove("data/territoires/cira-metropole-reference-2017.geojson")
    require(manifest_territoires_equal(m,before),"Manifeste hors reconstructions 2015/2016")
    require(reconstruction["qualification_commit"]==QUAL and reconstruction["precision_coordonnees_degres"]==0.00001
            and reconstruction["historical_boundary_certified"] is False,"Métadonnées")
    require(set(reconstruction["products"])==set(PATHS),"Trois produits")
    for level,path in PATHS.items():
        raw=(ROOT/path).read_bytes()
        p=reconstruction["products"][level]
        require(p=={"file":path.removeprefix("docs/"),"sha256":sha(raw),"bytes":len(raw),"candidate_sha256":SHA[level]},"Manifeste "+level)
        require(len(raw)<BUDGET[level],"Budget "+level)
        fc=json.loads(raw); provenance=fc["provenance"]
        meta=provenance.pop("reconstruction_g08")
        require(meta["candidate_sha256"]==SHA[level] and meta["qualification_commit"]==QUAL
                and meta["historical_boundary_certified"] is False,"Provenance "+level)
        if level=="cira":
            require(provenance["status"]=="contours_cartographiques_de_reference","Statut")
            provenance["status"]="RECETTE_G08_NON_PUBLIABLE";provenance["precision_candidate"]="5"
        else:
            provenance["statut_recette"]="CANDIDAT_NON_PUBLIABLE"
        candidate=serial(fc)
        require(sha(candidate)==SHA[level] and projection(level,candidate)==raw,"Parité intégrale "+level)
        old=json.loads(original(path))
        key="version_key" if level=="cira" else "code"
        def props(collection):return {f["properties"][key]:f["properties"] for f in collection["features"]}
        require(props(fc)==props(old),"Propriétés "+level)
        require(len(fc["features"])=={"departements":96,"regions":22,"cira":6}[level],"Effectifs "+level)
    for path in ["docs/data/lieux-historique/index.json","docs/data/personnes.json","docs/data/personnes-articles.json"]:
        equal = (personnes_original_equal(path, original(path)) if path in ("docs/data/personnes.json", "docs/data/personnes-articles.json")
                 else (ROOT/path).read_bytes()==original(path))
        require(equal,"Non-régression "+path)
    print("G08 publication OK : 124 géométries, 3 empreintes candidates retrouvées, propriétés et registre inchangés.")
if __name__=="__main__":main()
