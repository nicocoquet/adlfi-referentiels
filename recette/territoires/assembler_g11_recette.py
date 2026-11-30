#!/usr/bin/env python3
"""G11.3 : contrôler les fonds 2020 et les associations CTRA sur une copie non publiable."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from shapely import coverage_is_valid, union_all
from shapely.geometry import shape

ROOT=Path(__file__).resolve().parents[2]
BASE="b0040f9fc1b1da4e9999070cc595dd0dfe3c4063"
KEY="g11-ctra-2020"
SHA={"departements":"50e78e8d5fa05ff80d5b300df238b6c20cb4be0a6ffd84942cda4f598e34928a",
     "regions":"b88a5832d3fcecacaacdb77add3e10feef399f52b4d6fe3ebe3c55631f760514",
     "ctra":"1d9e72357de8965629d057d92efadf48157f716843cf5d1a52a1324cf2e57696"}
PATHS={"departements":"data/lieux-historique/departements-2020.geojson",
       "regions":"data/lieux-historique/regions-2020.geojson",
       "ctra":"data/territoires/ctra-metropole-reference-2020-CANDIDAT.geojson"}
COUNTS={"departements":101,"regions":18,"ctra":5}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def replace_once(s,old,new):
    require(s.count(old)==1,"Ancre : "+old)
    return s.replace(old,new,1)

def assemble(folder,site):
    require(not site.exists() and not site.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    report=read(ROOT/"recette/territoires/rapport-g11-reconstruction-2020.json")["report"]
    require(report["status"]=="CANDIDATS_NON_PUBLIABLES_QUALIFIES","Qualification")
    registry=read(ROOT/"docs/data/territoires/registre.json")
    require(len(registry["bindings"])==61 and len(registry["products"])==12,"Registre de départ")
    olddep=read(ROOT/"docs/data/lieux-historique/departements-2020.geojson")
    parent={f["properties"]["code"]:f["properties"]["code_region_parent"] for f in olddep["features"]}
    metro=set(parent)-{"971","972","973","974","976"}
    versions={v["key"]:v for v in registry["versions"]}
    files={}; geometries={}; props={}
    for level,path in PATHS.items():
        p=report["products"][level]
        raw=(folder/p["file"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==SHA[level]==p["sha256"],"Empreinte "+level)
        fc=json.loads(raw)
        require(fc["provenance"]["status"]=="CANDIDAT_NON_PUBLIABLE","Statut")
        key="version_key" if level=="ctra" else "code"
        fs={f["properties"][key]:f for f in fc["features"]}
        require(len(fs)==len(fc["features"])==COUNTS[level],"Effectifs "+level)
        geometries[level]={k:shape(f["geometry"]) for k,f in fs.items()}
        props[level]={k:f["properties"] for k,f in fs.items()}
        gs=list(geometries[level].values())
        require(all(g.is_valid and not g.is_empty for g in gs) and coverage_is_valid(gs),"Couverture "+level)
        if level!="ctra":
            old=read(ROOT/"docs"/path)
            require(props[level]=={f["properties"]["code"]:f["properties"] for f in old["features"]},"Propriétés "+level)
            require("exception_mayotte" not in fc["provenance"],"Pas d’exception Mayotte")
        files[path]=raw
    dep=geometries["departements"]
    for k,g in geometries["regions"].items():
        require(g.equals(union_all([dep[c] for c in props["regions"][k]["departements"]])),"Union région "+k)
    for k,g in geometries["ctra"].items():
        codes={m["code"] for m in versions[k]["members"]}
        expected=sorted(c for c,r in parent.items() if r in codes)
        require(props["ctra"][k]["geometry_departments_cog"]==expected,"Composition "+k)
        require(g.equals(union_all([dep[c] for c in expected])),"Union CTRA "+k)
        require(props["ctra"][k]["members_cog"]==sorted(codes),"Composition régionale")
        require(g.equals(union_all([geometries["regions"][r] for r in sorted(codes)])),"Union régionale CTRA "+k)
        require(props["ctra"][k]["geometry_edition"]=="2020-11-20","Édition")
    u=union_all(list(dep.values()))
    require(u.equals(union_all(list(geometries["regions"].values()))),"Couverture nationale")
    require(union_all([dep[k] for k in sorted(metro)]).equals(union_all(list(geometries["ctra"].values()))),"Couverture CTRA métropolitaine")
    registry["products"].append({"key":KEY,"file":Path(PATHS["ctra"]).name,"reference_date":"2020-01-01",
        "edition":"2020-11-20","edition_precision":"day","versions":sorted(geometries["ctra"]),"sha256":SHA["ctra"],
        "bytes":len(files[PATHS["ctra"]]),"status":"CANDIDAT_NON_PUBLIABLE"})
    for k in sorted(geometries["ctra"]):
        registry["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2020-01-01",
            "geometry_edition":"2020-11-20","geometry_edition_precision":"day","geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    require(len(registry["bindings"])==66,"Associations")
    shutil.copytree(ROOT/"docs",site)
    for path,raw in files.items():(site/path).write_bytes(raw)
    (site/"data/territoires/registre.json").write_bytes(serial(registry))
    path=site/"assets/territoires.js";s=path.read_text()
    s=replace_once(s,"source=await fetchJSON(options.root+'registre.json?v=20261130-g10');","source=await fetchJSON(options.root+'registre.json?v=g11-recette');")
    path.write_text(s)
    path=site/"lieux/index.html";s=path.read_text()
    s=replace_once(s,"territoires.js?v=20261130-g10","territoires.js?v=g11-recette")
    path.write_text(s)
    print("G11 assemblage OK : 124 géométries, 66 associations, 13 produits ; aucune modification des versions réglementaires.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--input",required=True,type=Path);p.add_argument("--site",required=True,type=Path)
    a=p.parse_args();assemble(a.input,a.site)
if __name__=="__main__":main()
