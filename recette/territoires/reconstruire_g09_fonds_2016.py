#!/usr/bin/env python3
"""G09.1 : reconstruction commune 2016, sans publication ni réparation implicite."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import geopandas as gpd
import shapely
from pyproj import Transformer
from shapely import coverage_is_valid, coverage_invalid_edges, coverage_simplify, normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from preparer_compatibilite_g04 import round_geometry

ROOT=Path(__file__).resolve().parents[2]
BASE="43feb73ce3cc0f3f9bcaa39ddfa372d95eeda04d"
ARCHIVE="8e1538791c12b7679ef0ffb638a0fc53f8e9dede359c170af6e15576826ea91a"
SHP="3c2f5b03ffbce381e2ddb1f2b1658ca705ccb6c82816d676f384e71b0cc91d6f"
BLOBS={"departements-2016.geojson":"940484f7e4a063a13530f0b0d4429c18b784a802",
       "regions-2016.geojson":"ac9971a7671a8fbdef9b0fb350439dc4b8f14bb9"}
REGISTRY="09bb3929475e0f343655c097dcfab04ad646d093"
COUNTS={"departements":96,"regions":13,"cira":6}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def read(path,blob=None,sha256=None):
    raw=path.read_bytes()
    if blob:require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==blob,"Blob différent "+str(path))
    if sha256:require(sha(raw)==sha256,"SHA différent "+str(path))
    return json.loads(raw)
def props(fc):
    d={f["properties"]["code"]:f["properties"] for f in fc["features"]}
    require(len(d)==len(fc["features"]),"Codes dupliqués")
    return d
def union(gs,codes):return orient_polygons(normalize(union_all([gs[c] for c in sorted(codes)])))
def quality(gs):
    invalid=[k for k,g in gs.items() if not g.is_valid or g.is_empty or g.area<=0 or g.geom_type not in ("Polygon","MultiPolygon")]
    if invalid:return {"invalid":invalid,"coverage_edges_valid":False,"overlaps":None}
    edges=bool(coverage_is_valid(list(gs.values())))
    overlaps=[]
    for (a,g),(b,h) in itertools.combinations(sorted(gs.items()),2):
        if g.intersects(h):
            ar=g.intersection(h).area
            if ar>0:overlaps.append({"a":a,"b":b,"area":ar})
    return {"invalid":[],"coverage_edges_valid":edges,"overlaps":overlaps}
def check(gs,label,report):
    q=quality(gs);report["checks"][label]=q
    require(not q["invalid"] and q["coverage_edges_valid"] and not q["overlaps"],f"Couverture refusée : {label} {str(q)[:500]}")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--shp",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,"archive_sha256":ARCHIVE,"shapefile_sha256":SHP,
            "checks":{},"products":{},"precision_decimales":5,"historical_boundary_certified":False}
    try:
        require(shapely.__version__=="2.1.2","Version Shapely")
        require(sha(a.archive.read_bytes())==ARCHIVE and sha(a.shp.read_bytes())==SHP,"Empreintes IGN")
        root=ROOT/"docs/data/lieux-historique"
        depfc=read(root/"departements-2016.geojson",BLOBS["departements-2016.geojson"])
        regfc=read(root/"regions-2016.geojson",BLOBS["regions-2016.geojson"])
        pp=props(depfc);rp=props(regfc)
        olddep=props(read(root/"departements-2015.geojson",sha256="4603872ef31db1dbaa3212cb04fe71143fbddaa458d62b19dd05f8123923271f"))
        registry=read(ROOT/"docs/data/territoires/registre.json",REGISTRY)
        cira2015=read(ROOT/"docs/data/territoires/cira-metropole-reference-2015.geojson",sha256="46f0eb91b88f56a235864258d62d5e23db32045f52d56054c06101128f2e84fe")
        require(len(pp)==len(olddep)==96 and len(rp)==13 and set(pp)==set(olddep),"Effectifs COG")
        regions={k:sorted(v["departements"]) for k,v in rp.items()}
        require(sorted(c for codes in regions.values() for c in codes)==sorted(pp),"Partition régionale")
        require(all(pp[c]["code_region_parent"]==k for k,codes in regions.items() for c in codes),"Rattachements 2016")
        parent15={k:v["code_region_parent"] for k,v in olddep.items()}
        parent16={k:v["code_region_parent"] for k,v in pp.items()}
        require(len(set(parent15.values()))==22 and sum(parent15[k]!=parent16[k] for k in pp)==65,"Rattachements 2015/2016")
        versions={v["key"]:v for v in registry["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("-outre-mer")}
        require(len(versions)==6,"Six CIRA métropolitaines")
        oldregions={k:sorted(m["code"] for m in v["members"]) for k,v in versions.items()}
        require(sorted(c for codes in oldregions.values() for c in codes)==sorted(set(parent15.values())),"Partition des anciennes régions")
        ciragroups={k:sorted(d for d,r in parent15.items() if r in codes) for k,codes in oldregions.items()}
        require(sorted(c for codes in ciragroups.values() for c in codes)==sorted(pp),"Partition CIRA")
        mapping_cira={d:k for k,codes in ciragroups.items() for d in codes}
        split={k:sorted({mapping_cira[d] for d in codes}) for k,codes in regions.items() if len({mapping_cira[d] for d in codes})>1}
        require(split=={"76":["cira-sud-est-v1","cira-sud-ouest-v1"]},"Régions à cheval sur CIRA")
        report["crosswalk"]={"departments":[{"code":k,"region_2015":parent15[k],"region_2016":parent16[k],"cira_version":mapping_cira[k]} for k in sorted(pp)],
                             "region_2016_split_between_cira":split,"cira_departments":ciragroups}
        layer=gpd.read_file(a.shp)
        require(layer.crs.to_epsg()==2154 and len(layer)==96,"Source Lambert-93")
        require(layer.CODE_DEPT.notna().all() and layer.CODE_REG.notna().all(),"Codes IGN absents")
        src={str(row.CODE_DEPT):row.geometry for row in layer.itertuples()}
        require(len(src)==96 and {str(row.CODE_DEPT):str(row.CODE_REG) for row in layer.itertuples()}==parent16,"Rattachements IGN/COG")
        check(src,"source_lambert93",report)
        keys=sorted(src)
        simp=dict(zip(keys,coverage_simplify([src[k] for k in keys],100.0,simplify_boundary=True)))
        check(simp,"simplification_lambert93",report)
        project=Transformer.from_crs(2154,4326,always_xy=True).transform
        inverse=Transformer.from_crs(4326,2154,always_xy=True).transform
        full={k:orient_polygons(normalize(transform(project,g))) for k,g in simp.items()}
        check(full,"pleine_precision_wgs84",report)
        rounded={k:orient_polygons(normalize(round_geometry(g,5))) for k,g in full.items()}
        groups={"departements":{k:[k] for k in keys},"regions":regions,"cira":ciragroups}
        cprops={f["properties"]["version_key"]:dict(f["properties"]) for f in cira2015["features"]}
        require(set(cprops)==set(versions),"Propriétés CIRA")
        for k,v in cprops.items():
            require(v["members_cog"]==oldregions[k],"Composition CIRA")
            v.update({"geometry_edition":"2016-06-28","geometry_reference_date":"2016-01-01","geometry_status":"reference_2016",
                      "members_cog_reference_year":2015,"geometry_departments_cog":ciragroups[k]})
        expected_props={"departements":pp,"regions":rp,"cira":cprops}
        coverages={}
        for level,group in groups.items():
            gs={k:union(rounded,codes) for k,codes in group.items()}
            base={k:union(full,codes) for k,codes in group.items()}
            check(gs,level+"_5_decimales",report)
            require(len(gs)==COUNTS[level],"Effectifs "+level)
            coverages[level]=union_all(list(gs.values()))
            rows=[]
            for k,g in sorted(gs.items()):
                old=transform(inverse,base[k]);new=transform(inverse,g)
                require(old.is_valid and new.is_valid,"Projection "+k)
                hd=old.boundary.hausdorff_distance(new.boundary)
                delta=old.symmetric_difference(new).area
                require(hd<=1.0,f"Arrondi supérieur à 1 m : {level}/{k}: {hd}")
                rows.append({"key":k,"hausdorff_bords_m":hd,"difference_symetrique_m2":delta,"difference_relative":delta/old.area})
            prov=dict((depfc if level=="departements" else regfc)["provenance"]) if level!="cira" else {"schema":"adlfi.recette.territoires.g09.v1","cog_reference":"2016-01-01","composition_cog_reference":2015}
            prov.update({"status":"CANDIDAT_NON_PUBLIABLE","archive_sha256":ARCHIVE,"shapefile_sha256":SHP,"edition_IGN":"2016-06-28",
                         "method":"coverage_simplify Visvalingam-Whyatt 100 m EPSG:2154, reprojection WGS84, arrondi 5 décimales puis unions",
                         "precision_coordonnees_degres":0.00001,"generalisation_m":100,"historical_boundary_certified":False,
                         "shapely":shapely.__version__,"geos":shapely.geos_version_string})
            fc={"type":"FeatureCollection","provenance":prov,"features":[{"type":"Feature","properties":expected_props[level][k],"geometry":mapping(g)} for k,g in sorted(gs.items())]}
            raw=serial(fc)
            reread=json.loads(raw)
            require(all(shape(f["geometry"]).equals(gs[k]) for k,f in zip(sorted(gs),reread["features"])),"Sérialisation")
            name=("cira-metropole-reference" if level=="cira" else level)+"-2016-CANDIDAT.geojson"
            (a.output/name).write_bytes(raw)
            report["products"][level]={"file":name,"sha256":sha(raw),"bytes":len(raw),"count":len(gs),
                "max_hausdorff_bords_m":max(r["hausdorff_bords_m"] for r in rows),"max_difference_relative":max(r["difference_relative"] for r in rows),"details":rows}
        for k in ("regions","cira"):
            require(coverages["departements"].equals(coverages[k]),"Couverture commune "+k)
        report["status"]="CANDIDATS_NON_PUBLIABLES_QUALIFIES"
    except Exception as e:
        report["error"]=str(e)
        raise
    finally:
        (a.output/"rapport-g09-2016.json").write_bytes(serial(report))
        print("G09 rapport",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
