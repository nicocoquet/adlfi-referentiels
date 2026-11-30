#!/usr/bin/env python3
"""G09.2 : tester les fonds 2016 et les associations CIRA sur une copie non publiable."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from shapely import coverage_is_valid, union_all
from shapely.geometry import shape

ROOT=Path(__file__).resolve().parents[2]
BASE="43feb73ce3cc0f3f9bcaa39ddfa372d95eeda04d"
KEY="g09-cira-2016"
SHA={"departements":"87dfbe786b7748918a7ff6605d00065245c233a508b439d480bed57cee8b8d52",
     "regions":"30253db99519ae3be4232016b9c60db2d9b73040e4e8f7e8bbde3b3d3a85a21f",
     "cira":"accc95ed3867f2e6e2937903fa91d9173c9cb646b5dcde2036ba8a58032b3db2"}
PATHS={"departements":"data/lieux-historique/departements-2016.geojson",
       "regions":"data/lieux-historique/regions-2016.geojson",
       "cira":"data/territoires/cira-metropole-reference-2016-CANDIDAT.geojson"}
COUNTS={"departements":96,"regions":13,"cira":6}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def replace_once(s,old,new):
    require(s.count(old)==1,"Ancre : "+old)
    return s.replace(old,new,1)

def assemble(folder,site):
    require(not site.exists() and not site.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    report=read(ROOT/"recette/territoires/rapport-g09-qualification-2016.json")["report"]
    require(report["status"]=="CANDIDATS_NON_PUBLIABLES_QUALIFIES","Qualification")
    registry=read(ROOT/"docs/data/territoires/registre.json")
    require(len(registry["bindings"])==49 and len(registry["products"])==10,"Registre de départ")
    olddep=read(ROOT/"docs/data/lieux-historique/departements-2015.geojson")
    parent15={f["properties"]["code"]:f["properties"]["code_region_parent"] for f in olddep["features"]}
    versions={v["key"]:v for v in registry["versions"]}
    files={}; geometries={}; props={}
    for level,path in PATHS.items():
        p=report["products"][level]
        raw=(folder/p["file"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==SHA[level]==p["sha256"],"Empreinte "+level)
        fc=json.loads(raw)
        require(fc["provenance"]["status"]=="CANDIDAT_NON_PUBLIABLE","Statut")
        key="version_key" if level=="cira" else "code"
        fs={f["properties"][key]:f for f in fc["features"]}
        require(len(fs)==len(fc["features"])==COUNTS[level],"Effectifs "+level)
        geometries[level]={k:shape(f["geometry"]) for k,f in fs.items()}
        props[level]={k:f["properties"] for k,f in fs.items()}
        gs=list(geometries[level].values())
        require(all(g.is_valid and not g.is_empty for g in gs) and coverage_is_valid(gs),"Couverture "+level)
        if level!="cira":
            old=read(ROOT/"docs"/path)
            require(props[level]=={f["properties"]["code"]:f["properties"] for f in old["features"]},"Propriétés "+level)
        files[path]=raw
    dep=geometries["departements"]
    for k,g in geometries["regions"].items():
        require(g.equals(union_all([dep[c] for c in props["regions"][k]["departements"]])),"Union région "+k)
    for k,g in geometries["cira"].items():
        codes={m["code"] for m in versions[k]["members"]}
        expected=sorted(c for c,r in parent15.items() if r in codes)
        require(props["cira"][k]["geometry_departments_cog"]==expected,"Composition "+k)
        require(g.equals(union_all([dep[c] for c in expected])),"Union CIRA "+k)
        require(props["cira"][k]["members_cog_reference_year"]==2015,"Référence composition")
    u=union_all(list(dep.values()))
    require(all(u.equals(union_all(list(geometries[k].values()))) for k in ("regions","cira")),"Couverture exacte")
    registry["products"].append({"key":KEY,"file":Path(PATHS["cira"]).name,"reference_date":"2016-01-01",
        "edition":"2016-06-28","versions":sorted(geometries["cira"]),"sha256":SHA["cira"],
        "bytes":len(files[PATHS["cira"]]),"status":"CANDIDAT_NON_PUBLIABLE"})
    for k in sorted(geometries["cira"]):
        registry["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2016-01-01",
            "geometry_edition":"2016-06-28","geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    require(len(registry["bindings"])==55,"Associations")
    shutil.copytree(ROOT/"docs",site)
    for path,raw in files.items():(site/path).write_bytes(raw)
    (site/"data/territoires/registre.json").write_bytes(serial(registry))
    path=site/"assets/territoires.js";s=path.read_text()
    s=replace_once(s,"if(year>=1995&&year<=2017)msg+=year===2015?", "if(year===2016)msg+=' CIRA métropolitaines : contours 2016 issus des départements rattachés aux anciennes régions COG 2015 ; la nouvelle région Occitanie chevauche deux ressorts. ';\n     else if(year>=1995&&year<=2017)msg+=year===2015?")
    s=replace_once(s,"source=await fetchJSON(options.root+'registre.json?v=20261129-g07');","source=await fetchJSON(options.root+'registre.json?v=g09-recette');")
    path.write_text(s)
    path=site/"lieux/index.html";s=path.read_text()
    s=replace_once(s,"territoires.js?v=20261129-g08","territoires.js?v=g09-recette")
    path.write_text(s)
    print("G09 assemblage OK : 115 géométries, 55 associations, 11 produits ; aucune modification des versions réglementaires.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--input",required=True,type=Path);p.add_argument("--site",required=True,type=Path)
    a=p.parse_args();assemble(a.input,a.site)
if __name__=="__main__":main()
