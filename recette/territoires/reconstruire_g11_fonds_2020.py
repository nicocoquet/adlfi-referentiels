#!/usr/bin/env python3
"""G11.2 : reconstruire 2020, cinq CTRA métropolitaines, sans réparation."""
import argparse
import json
import tempfile
from pathlib import Path
from py7zr import SevenZipFile
from pyproj import Transformer
import shapely
from shapely import coverage_simplify, coverage_is_valid, normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from diagnostiquer_g11_fonds_2020 import ROOT, BASE, ARCHIVE, PKG, REGISTRY, BLOBS, DROM, PROJECTIONS, digest, get_layer, assess, valid
from reconstruire_g09_fonds_2016 import require, read, props, serial, sha, union, round_geometry

DIAG="bab9b236eacf201e51a40f77ed4bf1bd24321ace"
COUNTS={"departements":101,"regions":18,"ctra":5}

def check(gs,label,report):
    q=assess(gs);report["checks"][label]=q
    require(valid(q),"Couverture non conforme "+label)
def metrics(before,after,to_native):
    a=transform(to_native,before);b=transform(to_native,after)
    require(a.is_valid and b.is_valid and a.area>0,"Projection métrique")
    hd=a.boundary.hausdorff_distance(b.boundary)
    delta=a.symmetric_difference(b).area
    require(hd<=1.0,"Arrondi supérieur à 1 m : "+str(hd))
    return {"hausdorff_bords_m":hd,"difference_symetrique_m2":delta,"difference_relative":delta/a.area}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",required=True,type=Path);parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.territoires.g11.reconstruction.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,
        "diagnostic_commit":DIAG,"archive_sha256":ARCHIVE,"checks":{},"products":{},"metrics":{},
        "historical_boundary_certified":False,"precision_decimales_nouvelles_geometries":5}
    try:
        require(shapely.__version__=="2.1.2","Shapely")
        require(a.archive.name==PKG+".7z" and digest(a.archive)==ARCHIVE,"Archive")
        diag=json.loads((ROOT/"recette/territoires/rapport-g11-diagnostic-2020.json").read_bytes())
        require(diag["commit"]==DIAG and set(diag["report"]["decision"]["zones_reconstructibles_sans_reparation"])==set(PROJECTIONS) and not diag["report"]["decision"]["zones_a_instruire"],"Diagnostic")
        d=diag["report"]
        old={k:read(ROOT/f"docs/data/lieux-historique/{k}-2020.geojson",b) for k,b in BLOBS.items()}
        oldfeatures={k:{f["properties"]["code"]:f for f in fc["features"]} for k,fc in old.items()}
        p={k:props(fc) for k,fc in old.items()}
        require(len(p["departements"])==101 and len(p["regions"])==18,"Effectifs")
        parents={k:v["code_region_parent"] for k,v in p["departements"].items()}
        groups={k:v["departements"] for k,v in p["regions"].items()}
        metro=set(parents)-set(DROM)
        require(len(metro)==96,"Métropole")
        cgroups=d["crosswalk"]["ctra_departments"]
        require(sorted(c for cs in cgroups.values() for c in cs)==sorted(metro),"Partition CTRA")
        registry=read(ROOT/"docs/data/territoires/registre.json",REGISTRY)
        versions={v["key"]:v for v in registry["versions"]}
        ts={t["key"]:t for t in registry["territories"]}
        rgroups=d["crosswalk"]["ctra_regions"]
        require(len(rgroups)==5 and set(rgroups)==set(cgroups),"Cinq CTRA")
        cp={}
        for k,codes in sorted(rgroups.items()):
            v=versions[k];t=ts[v["territory_key"]]
            require(codes==sorted(m["code"] for m in v["members"]),"Composition "+k)
            require(sorted(c for r in codes for c in groups[r])==cgroups[k],"Rattachements "+k)
            cp[k]={"territory_key":v["territory_key"],"version_key":k,"authority_id":t["authority_id"],
                   "label":t["label"],"family":"CTRA","members_cog":codes,"valid_from":v["interval"]["from"],
                   "valid_to_exclusive":v["interval"]["to_exclusive"],"geometry_reference_date":"2020-01-01",
                   "geometry_edition":"2020-11-20","geometry_edition_precision":"day",
                   "geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False,
                   "generalisation_m":100,"geometry_departments_cog":cgroups[k]}
        output={"departements":{},"regions":{},"ctra":{}}
        details={"departements":{},"regions":{},"ctra":{}}
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            with SevenZipFile(a.archive,"r") as arc:
                names=arc.getnames();shps=sorted(n for n in names if Path(n).name.upper()=="DEPARTEMENT.SHP")
                require(len(shps)==1,"Une source départementale nationale")
                targets=[]
                for shp in shps:
                    for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                        target=shp[:-4]+ext
                        if target in names:targets.append(target)
                        else:require(ext==".cpg","Composant "+target)
                arc.extract(path=out,targets=targets)
            path=out/shps[0];crs,national,sp=get_layer(path)
            require(crs.to_epsg()==4326 and digest(path)==d["checks"][shps[0]]["shapefile_sha256"],"SHP WGS84")
            require(set(national)==set(parents) and sp==parents,"Rattachements")
            check(national,"source_nationale_wgs84",report)
            seen=set()
            for scope,epsg in PROJECTIONS.items():
                codes=metro if scope=="metropole" else {scope}
                src_wgs={k:national[k] for k in sorted(codes)}
                require(not seen.intersection(codes),"Partition")
                seen.update(codes)
                check(src_wgs,scope+"_source_wgs84",report)
                project_native=Transformer.from_crs(4326,epsg,always_xy=True).transform
                src={k:transform(project_native,g) for k,g in src_wgs.items()}
                check(src,scope+"_projected",report)
                keys=sorted(src)
                simp=dict(zip(keys,coverage_simplify([src[k] for k in keys],100.0,simplify_boundary=True)))
                check(simp,scope+"_simplification",report)
                project=Transformer.from_crs(epsg,4326,always_xy=True).transform
                inverse=Transformer.from_crs(4326,epsg,always_xy=True).transform
                full={k:orient_polygons(normalize(transform(project,g))) for k,g in simp.items()}
                check(full,scope+"_wgs84",report)
                rounded={k:orient_polygons(normalize(round_geometry(g,5))) for k,g in full.items()}
                levels={"departements":{k:[k] for k in keys},
                        "regions":{k:cs for k,cs in groups.items() if set(cs).issubset(src)}}
                if scope=="metropole":levels["ctra"]=cgroups
                for level,part in levels.items():
                    gs={k:union(rounded,cs) for k,cs in part.items()}
                    check(gs,scope+"_"+level+"_5",report)
                    require(union_all(list(gs.values())).equals(union_all(list(rounded.values()))),"Couverture commune "+scope+"/"+level)
                    for k,g in gs.items():
                        details[level][k]=metrics(union(full,part[k]),g,inverse)
                        output[level][k]=g
            require(seen==set(parents),"101 codes")
        for level,gs in output.items():
            require(len(gs)==COUNTS[level],"Effectifs "+level)
            check(gs,"national_"+level,report)
        require(union_all(list(output["departements"].values())).equals(union_all(list(output["regions"].values()))),"Couverture nationale")
        require(union_all([output["departements"][k] for k in sorted(metro)]).equals(union_all(list(output["ctra"].values()))),"Couverture CTRA")
        for level,gs in output.items():
            if level=="ctra":
                prov={"schema":"adlfi.recette.territoires.g11.v1","cog_reference":"2020-01-01"}
            else:prov=dict(old[level]["provenance"])
            prov.update({"status":"CANDIDAT_NON_PUBLIABLE","archive_sha256":ARCHIVE,"edition_IGN":"2020-11-20",
                "method":"coverage_simplify 100 m en projections métriques adaptées, WGS84 cinq décimales puis unions, sans réparation","projections_epsg":PROJECTIONS,
                "precision_coordonnees_degres_nouvelles_geometries":0.00001,"generalisation_m":100,"historical_boundary_certified":False,
                "shapely":shapely.__version__,"geos":shapely.geos_version_string})
            features=[]
            for k,g in sorted(gs.items()):
                f={"type":"Feature","properties":cp[k] if level=="ctra" else p[level][k],"geometry":mapping(g)}
                if level=="ctra":f["id"]=k
                features.append(f)
            raw=serial({"type":"FeatureCollection","provenance":prov,"features":features})
            name=("ctra-metropole-reference" if level=="ctra" else level)+"-2020-CANDIDAT.geojson"
            (a.output/name).write_bytes(raw)
            rows=details[level]
            report["products"][level]={"file":name,"sha256":sha(raw),"bytes":len(raw),"count":len(gs),
                "max_hausdorff_bords_m":max(v["hausdorff_bords_m"] for v in rows.values()),
                "max_difference_relative":max(v["difference_relative"] for v in rows.values()),"details":rows}
        report["status"]="CANDIDATS_NON_PUBLIABLES_QUALIFIES"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport-g11-reconstruction-2020.json").write_bytes(serial(report))
        print("G11 reconstruction",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
