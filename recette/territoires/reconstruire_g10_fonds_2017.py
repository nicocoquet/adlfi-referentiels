#!/usr/bin/env python3
"""G10.2 : reconstruire 2017, conserver Mayotte qualifiée, six CIRA au 1er janvier."""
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
from diagnostiquer_g10_fonds_2017 import ROOT, BASE, ARCHIVE, PKG, REGISTRY, BLOBS, DROM, digest, get_layer, assess, valid
from reconstruire_g09_fonds_2016 import require, read, props, serial, sha, union, round_geometry

DIAG="c87325e0ae93f4745f73abb7823e18c2440538f4"
COUNTS={"departements":101,"regions":18,"cira":6}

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
    report={"schema":"adlfi.recette.territoires.g10.reconstruction.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,
        "diagnostic_commit":DIAG,"archive_sha256":ARCHIVE,"checks":{},"products":{},"metrics":{},
        "historical_boundary_certified":False,"precision_decimales_nouvelles_geometries":5}
    try:
        require(shapely.__version__=="2.1.2","Shapely")
        require(a.archive.name==PKG+".7z" and digest(a.archive)==ARCHIVE,"Archive")
        diag=json.loads((ROOT/"recette/territoires/rapport-g10-diagnostic-2017.json").read_bytes())
        require(diag["commit"]==DIAG and diag["report"]["decision"]["reconstruction_metropole_possible_sans_reparation"] and diag["report"]["decision"]["drom_a_instruire"]==["976"],"Diagnostic")
        d=diag["report"]
        old={k:read(ROOT/f"docs/data/lieux-historique/{k}-2017.geojson",b) for k,b in BLOBS.items()}
        oldfeatures={k:{f["properties"]["code"]:f for f in fc["features"]} for k,fc in old.items()}
        p={k:props(fc) for k,fc in old.items()}
        require(len(p["departements"])==101 and len(p["regions"])==18,"Effectifs")
        parents={k:v["code_region_parent"] for k,v in p["departements"].items()}
        groups={k:v["departements"] for k,v in p["regions"].items()}
        metro=set(parents)-set(DROM)
        require(len(metro)==96,"Métropole")
        cgroups=d["crosswalk"]["cira_departments"]
        require(sorted(c for cs in cgroups.values() for c in cs)==sorted(metro),"Partition CIRA")
        registry=read(ROOT/"docs/data/territoires/registre.json",REGISTRY)
        versions={v["key"]:v for v in registry["versions"]}
        cira2016=read(ROOT/"docs/data/territoires/cira-metropole-reference-2016.geojson",sha256="aae718d6a315d46cfad6829f9319492feb8d37cea8990d9d050761759d543c80")
        cp={f["properties"]["version_key"]:dict(f["properties"]) for f in cira2016["features"]}
        require(set(cp)==set(cgroups),"Six versions")
        for k,pr in cp.items():
            require(pr["geometry_departments_cog"]==cgroups[k] and pr["members_cog"]==sorted(m["code"] for m in versions[k]["members"]),"Composition "+k)
            pr.update({"geometry_edition":"2017-06-19","geometry_reference_date":"2017-01-01","geometry_status":"reference_2017"})
        output={"departements":{},"regions":{},"cira":{}}
        details={"departements":{},"regions":{},"cira":{}}
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            with SevenZipFile(a.archive,"r") as arc:
                names=arc.getnames();shps=sorted(n for n in names if Path(n).name.upper()=="DEPARTEMENT.SHP")
                require(len(shps)==6,"Six sources départementales")
                targets=[]
                for shp in shps:
                    for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                        target=shp[:-4]+ext
                        if target in names:targets.append(target)
                        else:require(ext==".cpg","Composant "+target)
                arc.extract(path=out,targets=targets)
            seen=set()
            for s in shps:
                path=out/s;crs,src,sp=get_layer(path)
                require(digest(path)==d["checks"][s]["shapefile_sha256"],"SHP "+s)
                scope="metropole" if len(src)==96 else next(iter(src))
                require(not seen.intersection(src) and all(parents[k]==v for k,v in sp.items()),"Rattachements "+scope)
                seen.update(src)
                if scope=="976":
                    # Aucun nouveau make_valid : conserver exactement les témoins publics.
                    fd=oldfeatures["departements"]["976"];fr=oldfeatures["regions"]["06"]
                    gd=shape(fd["geometry"]);gr=shape(fr["geometry"])
                    require(gd.is_valid and gr.is_valid and not gd.is_empty and not gr.is_empty,"Mayotte publiée invalide")
                    require(gd.equals(gr),"Mayotte : géométries publiques non identiques topologiquement ; arbitrage requis")
                    output["departements"]["976"]=gd;output["regions"]["06"]=gr
                    report["mayotte"]={"status":"CONSERVATION_GEOMETRIES_PUBLIQUES","equals":True,"precision":"originale non modifiée",
                        "departement_geometry_sha256":sha(serial(fd["geometry"])),"region_geometry_sha256":sha(serial(fr["geometry"]))}
                    continue
                require(scope=="metropole" or scope in DROM,"Zone")
                check(src,scope+"_native",report)
                keys=sorted(src)
                simp=dict(zip(keys,coverage_simplify([src[k] for k in keys],100.0,simplify_boundary=True)))
                check(simp,scope+"_simplification",report)
                project=Transformer.from_crs(crs,4326,always_xy=True).transform
                inverse=Transformer.from_crs(4326,crs,always_xy=True).transform
                full={k:orient_polygons(normalize(transform(project,g))) for k,g in simp.items()}
                check(full,scope+"_wgs84",report)
                rounded={k:orient_polygons(normalize(round_geometry(g,5))) for k,g in full.items()}
                levels={"departements":{k:[k] for k in keys},
                        "regions":{k:cs for k,cs in groups.items() if set(cs).issubset(src)}}
                if scope=="metropole":levels["cira"]=cgroups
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
        require(union_all([output["departements"][k] for k in sorted(metro)]).equals(union_all(list(output["cira"].values()))),"Couverture CIRA")
        for level,gs in output.items():
            if level=="cira":
                prov={"schema":"adlfi.recette.territoires.g10.v1","composition_cog_reference":2015,"cog_reference":"2017-01-01","transition_annexe":"2017-02-11"}
            else:prov=dict(old[level]["provenance"])
            prov.update({"status":"CANDIDAT_NON_PUBLIABLE","archive_sha256":ARCHIVE,"edition_IGN":"2017-06-19",
                "method":"coverage_simplify 100 m en projections natives, WGS84 cinq décimales puis unions ; Mayotte conservée à l'identique pour les fonds administratifs",
                "precision_coordonnees_degres_nouvelles_geometries":0.00001,"generalisation_m":100,"historical_boundary_certified":False,
                "shapely":shapely.__version__,"geos":shapely.geos_version_string})
            if level!="cira":prov["exception_mayotte"]=report["mayotte"]
            features=[]
            for k,g in sorted(gs.items()):
                if level!="cira" and k==("976" if level=="departements" else "06"):
                    features.append(oldfeatures[level][k])
                else:features.append({"type":"Feature","properties":cp[k] if level=="cira" else p[level][k],"geometry":mapping(g)})
            raw=serial({"type":"FeatureCollection","provenance":prov,"features":features})
            name=("cira-metropole-reference" if level=="cira" else level)+"-2017-CANDIDAT.geojson"
            (a.output/name).write_bytes(raw)
            rows=details[level]
            report["products"][level]={"file":name,"sha256":sha(raw),"bytes":len(raw),"count":len(gs),
                "max_hausdorff_bords_m":max(v["hausdorff_bords_m"] for v in rows.values()),
                "max_difference_relative":max(v["difference_relative"] for v in rows.values()),"details":rows}
        report["status"]="CANDIDATS_NON_PUBLIABLES_QUALIFIES"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport-g10-reconstruction-2017.json").write_bytes(serial(report))
        print("G10 reconstruction",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
