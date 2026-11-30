#!/usr/bin/env python3
"""G10.2 : tester les fonds 2016 et les associations CIRA sur une copie non publiable."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from shapely import coverage_is_valid, union_all
from shapely.geometry import shape

ROOT=Path(__file__).resolve().parents[2]
BASE="a4771f116a56c43c8aedf331660c89fc52b0db02"
KEY="g10-cira-2017"
SHA={"departements":"c78fb684376de1423754d31953f522b26ccf0dc30394ae544a553bd1b6ad8350",
     "regions":"385b3cd6c91eee9364da2f033cdd46a146884376c3a6243e7412dab00dcb6124",
     "cira":"043985c3f8954e7c06bc8da677a40ad392941519401ac28f72dfed00e2a765a1"}
PATHS={"departements":"data/lieux-historique/departements-2017.geojson",
       "regions":"data/lieux-historique/regions-2017.geojson",
       "cira":"data/territoires/cira-metropole-reference-2017-CANDIDAT.geojson"}
COUNTS={"departements":101,"regions":18,"cira":6}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def replace_once(s,old,new):
    require(s.count(old)==1,"Ancre : "+old)
    return s.replace(old,new,1)

def assemble(folder,site):
    require(not site.exists() and not site.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    report=read(ROOT/"recette/territoires/rapport-g10-reconstruction-2017.json")["report"]
    require(report["status"]=="CANDIDATS_NON_PUBLIABLES_QUALIFIES","Qualification")
    registry=read(ROOT/"docs/data/territoires/registre.json")
    require(len(registry["bindings"])==55 and len(registry["products"])==11,"Registre de départ")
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
            mayotte="976" if level=="departements" else "06"
            require(fs[mayotte]==next(f for f in old["features"] if f["properties"]["code"]==mayotte),"Mayotte modifiée "+level)
            require(fc["provenance"]["exception_mayotte"]==report["mayotte"],"Provenance Mayotte")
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
    require(u.equals(union_all(list(geometries["regions"].values()))),"Couverture nationale")
    require(union_all([dep[k] for k in sorted(parent15)]).equals(union_all(list(geometries["cira"].values()))),"Couverture CIRA métropolitaine")
    registry["products"].append({"key":KEY,"file":Path(PATHS["cira"]).name,"reference_date":"2017-01-01",
        "edition":"2017-06-19","versions":sorted(geometries["cira"]),"sha256":SHA["cira"],
        "bytes":len(files[PATHS["cira"]]),"status":"CANDIDAT_NON_PUBLIABLE"})
    for k in sorted(geometries["cira"]):
        registry["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2017-01-01",
            "geometry_edition":"2017-06-19","geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    require(len(registry["bindings"])==61,"Associations")
    shutil.copytree(ROOT/"docs",site)
    for path,raw in files.items():(site/path).write_bytes(raw)
    (site/"data/territoires/registre.json").write_bytes(serial(registry))
    path=site/"assets/territoires.js";s=path.read_text()
    s=replace_once(s,"else if(year>=1995&&year<=2017)msg+=year===2015?", "else if(year===2017)msg+=' CIRA métropolitaines : composition au 1er janvier, contours de référence IGN de juin 2017, rattachés aux anciennes régions COG 2015. ';\n     else if(year>=1995&&year<=2017)msg+=year===2015?")
    s=replace_once(s,"source=await fetchJSON(options.root+'registre.json?v=20261130-g09');","source=await fetchJSON(options.root+'registre.json?v=g10-recette');")
    path.write_text(s)
    path=site/"lieux/index.html";s=path.read_text()
    s=replace_once(s,"territoires.js?v=20261130-g09","territoires.js?v=g10-recette")
    path.write_text(s)
    print("G10 assemblage OK : 125 géométries, 61 associations, 12 produits ; aucune modification des versions réglementaires.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--input",required=True,type=Path);p.add_argument("--site",required=True,type=Path)
    a=p.parse_args();assemble(a.input,a.site)
if __name__=="__main__":main()
