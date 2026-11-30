#!/usr/bin/env python3
"""G13.2 : acquisition et diagnostic des 17 archives officielles GEOFLA.
Pas de reconstruction, ni d'attribution automatique de codes, ni de publication.
"""
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import time
import geopandas as gpd
import pyogrio
import shapely
from py7zr import SevenZipFile
from shapely import coverage_is_valid, STRtree
from shapely.validation import explain_validity

ROOT=Path(__file__).resolve().parents[2]
SOURCES=ROOT/"recette/territoires/sources-g13-geofla.json"
MAX_BYTES=30_000_000

def require(ok,msg):
    if not ok:raise ValueError(msg)
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n")
def acquire(row,dest):
    name=row["name"];url=row["url"];expected=row["catalogue_bytes"]
    require(Path(name).name==name and 0<expected<=MAX_BYTES,"Budget ou nom")
    u=urlsplit(url)
    require(u.scheme=="https" and u.hostname=="data.geopf.fr" and u.path=="/telechargement/download/GEOFLA/"+name[:-3]+"/"+name,"URL catalogue")
    error=None
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers={"User-Agent":"AdlFI-inventaire-GEOFLA/1.0"}),timeout=120) as response:
                raw=response.read(MAX_BYTES+1)
            require(len(raw)==expected,"Taille catalogue différente")
            require(raw.startswith(b"7z\xbc\xaf\x27\x1c"),"Signature 7z")
            sha=hashlib.sha256(raw).hexdigest()
            require(not row.get("sha256") or sha==row["sha256"],"Empreinte G13.1 différente")
            path=dest/name;path.write_bytes(raw)
            return path,sha
        except Exception as e:
            error=e;time.sleep(2**attempt)
    raise error
def candidate(path):
    name=PurePosixPath(path).stem.upper()
    return bool(re.search(r"DEPART|(^|[_-])DEP(T)?($|[_-])",name))
def diagnostic(path):
    info=pyogrio.read_info(path)
    frame=gpd.read_file(path)
    fields=[str(c) for c in frame.columns if c!=frame.geometry.name]
    samples={}
    for col in fields:
        if re.search(r"CODE|INSEE|DEPT|DEPART|REG",col,re.I):
            samples[col]=sorted({str(v) for v in frame[col].dropna()})[:105]
    geoms=list(frame.geometry)
    invalid=[{"row":i,"reason":explain_validity(g) if g is not None else "NULL"} for i,g in enumerate(geoms) if g is None or g.is_empty or not g.is_valid or g.geom_type not in ("Polygon","MultiPolygon") or g.area<=0]
    overlaps=[];edges=None
    if not invalid and geoms:
        tree=STRtree(geoms)
        for i,g in enumerate(geoms):
            for j in sorted(map(int,tree.query(g,predicate="intersects"))):
                if j<=i:continue
                area=g.intersection(geoms[j]).area
                if area>0:overlaps.append({"rows":[i,j],"area_native2":area})
        edges=bool(coverage_is_valid(geoms))
    return {"feature_count":len(frame),"crs":str(frame.crs),"geometry_type":str(info.get("geometry_type")),
        "encoding":str(info.get("encoding")),"fields":fields,"code_samples":samples,
        "bounds":[float(x) for x in frame.total_bounds],"invalid":invalid,"coverage_edges_valid":edges,"overlaps":overlaps}
def examine(path):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        with SevenZipFile(path,"r") as arc:
            names=arc.getnames()
            require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names),"Chemin archive interdit")
            shps=sorted(n for n in names if n.lower().endswith(".shp"))
            candidates=[n for n in shps if candidate(n)]
            targets=[]
            for n in candidates:
                stem=n[:-4].casefold()
                targets.extend(x for x in names if x.rsplit(".",1)[0].casefold()==stem and x.lower().endswith((".shp",".shx",".dbf",".prj",".cpg")))
            if targets:arc.extract(path=root,targets=sorted(set(targets)))
        layers=[]
        for n in candidates:
            row={"path":n}
            try:row.update(diagnostic(root/n))
            except Exception as e:row["error"]=str(e)
            layers.append(row)
        return {"shapefiles":shps,"department_candidates":layers,"status":"COUCHES_INVENTORIEES_NON_QUALIFIEES"}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    archives=a.output/"archives";archives.mkdir()
    src=json.loads(SOURCES.read_bytes())
    require([x["year"] for x in src["archives"]]==list(range(1997,2014)),"Périmètre")
    report={"schema":"adlfi.recette.territoires.g13.diagnostic.v1","source_manifest_sha256":hashlib.sha256(SOURCES.read_bytes()).hexdigest(),"status":"DIAGNOSTIC_NON_PUBLIABLE","archives":[],"limits":"Aucune comparaison COG annuelle à ce stade ; mesures en unités de la projection source ; aucune réparation."}
    for s in src["archives"]:
        r={**s,"status":"NON_ACQUIS"}
        try:
            path,sha=acquire(s,archives)
            r.update({"sha256":sha,"bytes":path.stat().st_size,"status":"OCTETS_ACQUIS_NON_QUALIFIES"})
            r.update(examine(path))
        except Exception as e:r["error"]=str(e)
        report["archives"].append(r)
        dump(a.output/"rapport-g13-diagnostic.json",report)
        print("G13 archive",json.dumps({"year":s["year"],"status":r["status"],"error":r.get("error"),"shapefiles":r.get("shapefiles",[]),"layers":[{k:l.get(k) for k in ("path","feature_count","crs","fields","coverage_edges_valid","error")} | {"invalid_count":len(l.get("invalid",[])),"overlap_count":len(l.get("overlaps",[]))} for l in r.get("department_candidates",[])]},ensure_ascii=False),flush=True)
    report["summary"]={"archives_catalogue":len(src["archives"]),"archives_acquired":sum("bytes" in r for r in report["archives"]),"years_with_department_candidates":[r["year"] for r in report["archives"] if r.get("department_candidates")],"years_with_valid_coverage":[r["year"] for r in report["archives"] if any(l.get("feature_count")==96 and l.get("coverage_edges_valid") is True and not l.get("invalid") and not l.get("overlaps") for l in r.get("department_candidates",[]))]}
    report["status"]="DIAGNOSTIC_ACHEVE_NON_QUALIFIE"
    dump(a.output/"rapport-g13-diagnostic.json",report)
    print("G13.2 synthese",json.dumps(report["summary"],ensure_ascii=False),flush=True)
if __name__=="__main__":main()
