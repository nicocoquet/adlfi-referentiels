#!/usr/bin/env python3
"""Contrôle de la projection publique G07, sans dépendance Python externe."""
import hashlib
import json
from verifier_organismes_independant import manifest_territoires_equal
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE="f79d1c17410d1215c7e19d73e73dea3ab741be94"
SHA={
    2018:"152933b333987e05540e0cb98e14d0d55c712e53747b96b15cd9a004fa23a12f",
    2019:"f4f64107ae9c072eb31c6f3704309986f98bf1a2021058c1da173cb8afd98e84",
    2021:"f93a8c2b9df4ea6e12e1c8535c4d4b32de9604a66d171dba6193501b19281cfc",
    2022:"262ffb3ecb698c7c9c8904c567695846b867f8a4c371ae9ff3b328766c366c54",
    2023:"927f504d2ff391bf8e009503ba405fd7ef7c3a1e96e0e2e6843e57728732f2dd",
    2024:"48a8661f77b1491a54ba54c701f1bb386575986baf8c54f3e24f76b73fb740b1",
    2025:"e3348c102c0c90abaef1a82018c36308860b6e410965e0edc983ec25113accca",
}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def original(rel):
    return subprocess.check_output(["git","show",BASE+":"+rel],cwd=ROOT)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def serial(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def main():
    prefix="docs/data/territoires/"
    rel=prefix+"registre.json"
    old=json.loads(original(rel))
    r=json.loads((ROOT/rel).read_bytes())
    for k in old:
        if k not in {"schema","products","bindings","display_policy"}:
            require(r[k]==old[k],f"Registre modifié : {k}")
    require(set(r)==set(old),"Clés registre")
    require(r["schema"]=="adlfi.lieux.ressorts.v2","Schéma")
    require(r["display_policy"]=={**old["display_policy"],"annual_geometry_policy":"exact_reference_date_else_original_default"},"Politique")
    require(len(r["bindings"])==72 and r["bindings"][:14]==old["bindings"],"Bindings initiaux")
    require(len(r["products"])==14 and r["products"][:3]==old["products"],"Produits initiaux")
    for p in old["products"]:
        rel=prefix+p["file"]
        current=subprocess.check_output(["git","show","6b96c81e040f744732f697c96cb3408ea98d5ef6:"+rel],cwd=ROOT) if p["key"]=="g02b" else (ROOT/rel).read_bytes()
        require(current==original(rel),rel)
    metro={v["key"]:v for v in r["versions"] if v["territory_key"].startswith("ctra-") and not v["territory_key"].endswith("-outre-mer")}
    require(len(metro)==5,"Versions métropolitaines")
    seen=set()
    for p in r["products"][3:10]:
        y=int(p["reference_date"][:4]); date=f"{y}-01-01"
        require(y in SHA and y not in seen and p["key"]==f"g07-ctra-{y}" and p["reference_date"]==date,"Produit")
        seen.add(y)
        require(p["file"]==f"ctra-metropole-reference-{y}.geojson" and p["edition"]==str(y) and p["edition_precision"]=="year","Millésime")
        require(set(p["versions"])==set(metro) and len(p["versions"])==5,"Composition du produit")
        raw=(ROOT/(prefix+p["file"])).read_bytes()
        require(sha(raw)==p["sha256"] and len(raw)==p["bytes"],"Empreinte publique")
        fc=json.loads(raw)
        prov=fc["provenance"]
        require(prov["status"]=="contours_cartographiques_de_reference" and prov["schema"]=="adlfi.lieux.ressorts.geometries.v2","Statut")
        require(prov.pop("source_recette")=={"sha256":SHA[y],"commit":BASE},"Source recette")
        prov["status"]="NON_PUBLIABLE";prov["schema"]="adlfi.recette.territoires.g07.v1"
        candidate=serial(fc)
        require(sha(candidate)==p["candidate_sha256"]==SHA[y] and len(candidate)==p["candidate_bytes"],"Parité intégrale avec le candidat validé")
        require(len(fc["features"])==5 and {f["id"] for f in fc["features"]}==set(metro),"Entités")
        bs=[b for b in r["bindings"][14:] if b["product_key"]==p["key"]]
        require(len(bs)==5 and {b["version_key"] for b in bs}==set(metro),"Associations")
        for b in bs:
            require(b["reference_date"]==date and b["geometry_edition"]==str(y) and b["geometry_edition_precision"]=="year" and b["geometry_status"]=="contour_cartographique_de_reference" and b["historical_boundary_certified"] is False,"Statut binding")
    require(seen==set(SHA),"Sept années")
    pairs={(b["version_key"],b["reference_date"]) for b in r["bindings"]}
    require(len(pairs)==72,"Couples uniques")
    m=json.loads((ROOT/"docs/data/manifest.json").read_bytes())
    before=json.loads(original("docs/data/manifest.json"))
    e=m["modules"]["lieux"].pop("ressorts_archeologiques")
    before["modules"]["lieux"].pop("ressorts_archeologiques")
    require(manifest_territoires_equal(m,before),"Manifeste hors ressorts")
    require(e["data_schema"]==r["schema"] and e["associations_geometriques"]==72 and e["millesimes_geometriques"]==sorted({int(b["reference_date"][:4]) for b in r["bindings"]}),"Manifeste ressorts")
    require(e["geometries"]==["data/territoires/"+p["file"] for p in r["products"]],"Fichiers manifeste")
    print("G07 publication OK : 7 fichiers, 35 géométries identiques aux candidats, 35 géométries G07 conservées, 72 associations au total.")

if __name__=="__main__":main()
