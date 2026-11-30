#!/usr/bin/env python3
"""G10.1 : diagnostic natif d'ADMIN EXPRESS 2017, et partition documentaire au 1er janvier.
Ne modifie aucune géométrie, ne produit aucun contour public.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS
import shapely
from shapely import union_all
from shapely.geometry import shape
from shapely.validation import explain_validity
from reconstruire_g09_fonds_2016 import read, props, require, quality, serial

ROOT=Path(__file__).resolve().parents[2]
BASE="a4771f116a56c43c8aedf331660c89fc52b0db02"
ARCHIVE="222c420c4edbbf6fac76a7426ff74f075feed337103794b5048ede92abcb0133"
PKG="ADMIN-EXPRESS-COG_1-0__SHP__FRA_2017-06-19"
REGISTRY="dcd11f9fa80d3a72b17a385d632402609833dd1a"
BLOBS={"departements":"9ad96a22d548f5695c85ddf9a41dffd4e33b272b","regions":"6db59507ee3ada6d51eaf263f43f07def003eddb"}
DROM={"971":"01","972":"02","973":"03","974":"04","976":"06"}

def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def get_layer(path):
    crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
    cpg=path.with_suffix(".cpg")
    enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
    enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8"}.get(enc.upper(),enc)
    reader=shapefile.Reader(str(path),encoding=enc)
    is_dep=path.stem.upper()=="DEPARTEMENT"
    key="INSEE_DEP" if is_dep else "INSEE_REG"
    data={};parents={}
    for rec in reader.iterShapeRecords():
        p=rec.record.as_dict()
        code=str(p[key]).strip()
        require(code and code not in data,"Code dupliqué "+code)
        data[code]=shape(rec.shape.__geo_interface__)
        if is_dep:parents[code]=str(p["INSEE_REG"]).strip()
    return crs,data,parents
def assess(gs):
    q=quality(gs)
    return {"count":len(gs),"invalid":{k:explain_validity(gs[k]) for k in q["invalid"]},
            "coverage_edges_valid":q["coverage_edges_valid"],"overlaps":q["overlaps"],
            "vertices":sum(int(shapely.get_num_coordinates(g)) for g in gs.values())}
def valid(q):return not q["invalid"] and q["coverage_edges_valid"] and q["overlaps"]==[]
def compare(a,b):
    if not(a.is_valid and b.is_valid) or a.is_empty or b.is_empty:return {"status":"NON_COMPARABLE_INVALIDITE"}
    return {"status":"MESURE","equals":bool(a.equals(b)),
            "difference_symetrique_m2":a.symmetric_difference(b).area,
            "difference_relative":a.symmetric_difference(b).area/a.area,
            "hausdorff_bords_m":a.boundary.hausdorff_distance(b.boundary)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--archive",required=True,type=Path);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.territoires.g10.diagnostic.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,
        "archive_sha256":ARCHIVE,"edition_IGN":"2017-06-19","cog_reference":"2017-01-01",
        "composition_cira_cog":2015,"transition_annexe":"2017-02-11","historical_boundary_certified":False,
        "checks":{},"territories":{}}
    try:
        require(shapely.__version__=="2.1.2","Shapely")
        require(a.archive.name==PKG+".7z" and digest(a.archive)==ARCHIVE,"Archive IGN")
        root=ROOT/"docs/data/lieux-historique"
        dep=props(read(root/"departements-2017.geojson",BLOBS["departements"]))
        reg=props(read(root/"regions-2017.geojson",BLOBS["regions"]))
        require(len(dep)==101 and len(reg)==18,"Effectifs publics")
        parent={k:p["code_region_parent"] for k,p in dep.items()}
        require(all(parent[k]==v for k,v in DROM.items()),"Rattachements DROM")
        metro=set(dep)-set(DROM);metro_reg=set(reg)-set(DROM.values())
        require(len(metro)==96 and len(metro_reg)==13,"Effectifs métropolitains")
        require(sorted(c for p in reg.values() for c in p["departements"])==sorted(dep),"Partition régionale")
        require(all(parent[c]==k for k,p in reg.items() for c in p["departements"]),"Rattachements publics")
        old=props(read(root/"departements-2015.geojson",sha256="4603872ef31db1dbaa3212cb04fe71143fbddaa458d62b19dd05f8123923271f"))
        prev=props(read(root/"departements-2016.geojson",sha256="c43c00c41ee3a067a3f478a021f90e106f1c9e61bbd42b13648cf1bc470c2b4b"))
        require(set(old)==set(prev)==metro and all(prev[k]["code_region_parent"]==parent[k] for k in metro),"Stabilité des codes et rattachements 2016/2017")
        r=read(ROOT/"docs/data/territoires/registre.json",REGISTRY)
        active=[v for v in r["versions"] if v["interval"]["from"]<="2017-01-01" and (v["interval"]["to_exclusive"] is None or "2017-01-01"<v["interval"]["to_exclusive"])]
        require(len(active)==7 and all(v["territory_key"].startswith("cira-") for v in active),"État documentaire")
        ciras={v["key"]:sorted(k for k in metro if old[k]["code_region_parent"] in {m["code"] for m in v["members"]}) for v in active if not v["territory_key"].endswith("-outre-mer")}
        require(len(ciras)==6 and sorted(k for codes in ciras.values() for k in codes)==sorted(metro),"Partition des CIRA")
        cira_by_dep={d:k for k,codes in ciras.items() for d in codes}
        split={k:sorted({cira_by_dep[d] for d in reg[k]["departements"]}) for k in metro_reg if len({cira_by_dep[d] for d in reg[k]["departements"]})>1}
        require(split=={"76":["cira-sud-est-v1","cira-sud-ouest-v1"]},"Occitanie")
        report["crosswalk"]={"active_versions":[v["key"] for v in active],"cira_departments":ciras,"split_regions":split,
            "departments":[{"code":k,"region_2015":old[k]["code_region_parent"],"region_2017":parent[k],"cira_version":cira_by_dep[k]} for k in sorted(metro)],
            "outre_mer":"Les cinq DROM ne constituent pas à eux seuls le ressort ultramarin complet ; aucune association millésimée créée."}
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            with SevenZipFile(a.archive,"r") as arc:
                names=arc.getnames()
                shps=sorted(n for n in names if Path(n).name.upper() in ("DEPARTEMENT.SHP","REGION.SHP"))
                require(len(shps)==12,"Douze couches originales")
                targets=[]
                for shp in shps:
                    for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                        target=shp[:-4]+ext
                        if target in names:targets.append(target)
                        else:require(ext==".cpg","Composant manquant "+target)
                arc.extract(path=out,targets=targets)
            zones={}
            for s in shps:
                path=out/s;crs,gs,parents=get_layer(path)
                zone=zones.setdefault(str(Path(s).parent),{})
                level="departements" if path.stem.upper()=="DEPARTEMENT" else "regions"
                require(level not in zone,"Couche dupliquée")
                require(crs.is_projected and all(abs(axis.unit_conversion_factor-1)<1e-12 for axis in crs.axis_info),"CRS métrique")
                zone[level]=(crs,gs,parents)
                report["checks"][s]={"crs":crs.to_string(),"shapefile_sha256":digest(path),**assess(gs)}
            require(len(zones)==6,"Six zones")
            all_deps={};all_regs=set()
            for zone,layers in sorted(zones.items()):
                dc,ds,ps=layers["departements"];rc,rs,_=layers["regions"]
                require(dc.equals(rc),"CRS distincts "+zone)
                require(not(set(all_deps)&set(ds)) and not(all_regs&set(rs)),"Codes interzones")
                all_deps.update(ps);all_regs.update(rs)
                scope="metropole" if len(ds)==96 else next(iter(ds))
                require(scope=="metropole" or (len(ds)==len(rs)==1 and scope in DROM),"Périmètre "+scope)
                require(set(rs)==set(ps.values()),"Codes régionaux IGN "+scope)
                if scope=="metropole":require(dc.to_epsg()==2154 and set(ds)==metro and set(rs)==metro_reg,"Périmètre Lambert-93")
                unions={}
                for k,g in sorted(rs.items()):
                    members=[ds[d] for d,p in ps.items() if p==k]
                    if any(not x.is_valid or x.is_empty for x in members):
                        unions[k]={"status":"NON_COMPARABLE_INVALIDITE_DEPARTEMENTALE"}
                    else:unions[k]=compare(g,union_all(members))
                report["territories"][scope]={"native_crs":dc.to_string(),"departements":assess(ds),"regions":assess(rs),"native_region_vs_department_union":unions}
            require(all_deps==parent and all_regs==set(reg),"Concordance des 119 codes et rattachements IGN/COG")
        report["checks"]["rattachements_IGN_COG"]={"departements":101,"regions":18,"divergences":0}
        metro_q=report["territories"]["metropole"]["departements"]
        report["decision"]={"reconstruction_metropole_possible_sans_reparation":valid(metro_q),
             "drom_a_instruire":[k for k in sorted(DROM) if not all(valid(report["territories"][k][l]) for l in ("departements","regions")) or not all(v.get("equals",False) for v in report["territories"][k]["native_region_vs_department_union"].values())],
             "publication_autorisee":False}
        report["status"]="DIAGNOSTIC_ACHEVE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport-g10-diagnostic-2017.json").write_bytes(serial(report))
        print("G10 diagnostic",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
