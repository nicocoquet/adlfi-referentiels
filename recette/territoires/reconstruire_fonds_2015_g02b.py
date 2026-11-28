#!/usr/bin/env python3
"""Candidat Lieux 2015 : simplification de couverture commune, puis unions.
Aucune modification de docs/. La tolérance de couverture n'est pas une précision juridique.
"""
import argparse, hashlib, itertools, json
from pathlib import Path
import geopandas as gpd
import shapely
from shapely import coverage_is_valid, coverage_invalid_edges, coverage_simplify, union_all, normalize, orient_polygons
from shapely.geometry import mapping, shape
from shapely.ops import transform
from pyproj import Transformer

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE_SHA="7831ad942f3c0646d7b9ebf9ba480dcf746d6f69d46834b38e36fa6681c1060e"
BLOB="8ced8804e11a64f56bdbb6e6306cef5dbd87fb2e"
REGISTRY_BLOB="76fd4ec932d711c526729d74a4c55a99c87b379a"

def require(ok,msg):
    if not ok: raise ValueError(msg)

def pinned(path,sha):
    raw=path.read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==sha,"blob modifié : "+str(path))
    return json.loads(raw)

def valid(g):
    return not g.is_empty and g.is_valid and g.geom_type in ("Polygon","MultiPolygon") and g.area>0

def check(gs,label,tol):
    require(all(valid(g) for g in gs.values()),"géométrie invalide "+label)
    pairs=[]
    for (a,g),(b,h) in itertools.combinations(sorted(gs.items()),2):
        if g.intersects(h):
            ar=g.intersection(h).area
            if ar>0: pairs.append({"a":a,"b":b,"area":ar})
    require(all(p["area"]<=tol for p in pairs),f"{label}: recouvrements {pairs[:10]}")
    return pairs

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--shp",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    dest=a.output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()) and not dest.exists(),"sortie interdite/existante")
    require(hashlib.sha256(a.archive.read_bytes()).hexdigest()==ARCHIVE_SHA,"archive différente")
    require(shapely.__version__=="2.1.2","Shapely")
    src=pinned(ROOT/"docs/data/lieux-historique/departements-2015.geojson",BLOB)
    registry=pinned(ROOT/"recette/territoires/lot01-ressorts-candidates-v01.json",REGISTRY_BLOB)
    props={f["properties"]["code"]:f["properties"] for f in src["features"]}
    layer=gpd.read_file(a.shp)
    require(layer.crs.to_epsg()==2154 and len(layer)==96,"source")
    d={str(row.CODE_DEPT):(str(row.CODE_REG),row.geometry) for row in layer.itertuples()}
    require(len(d)==96 and {k:r for k,(r,g) in d.items()}=={k:p["code_region_parent"] for k,p in props.items()},"rattachements")
    keys=sorted(d)
    original={k:d[k][1] for k in keys}
    check(original,"original",0)
    require(bool(coverage_is_valid(list(original.values()))),"couverture originale non conforme; examiner les arêtes invalides avant simplification")
    # Tolérance Visvalingam-Whyatt en unités du CRS, pas une distance maximale.
    simp=dict(zip(keys,coverage_simplify(list(original.values()),100.0,simplify_boundary=True)))
    require(bool(coverage_is_valid(list(simp.values()))),"couverture simplifiée non conforme")
    check(simp,"départements simplifiés Lambert-93",1e-6)
    project=Transformer.from_crs(2154,4326,always_xy=True).transform
    # Une seule transformation par département ; les unions ultérieures utilisent
    # les mêmes géométries WGS84, pas des simplifications régionales séparées.
    dep={k:orient_polygons(normalize(transform(project,g))) for k,g in simp.items()}
    dp=check(dep,"départements WGS84",1e-10)
    require(bool(coverage_is_valid(list(dep.values()))),"couverture WGS84 non conforme")
    groups={}
    for k in keys: groups.setdefault(d[k][0],[]).append(k)
    reg={r:orient_polygons(normalize(union_all([dep[k] for k in sorted(ks)]))) for r,ks in sorted(groups.items())}
    rp=check(reg,"régions WGS84",1e-10)
    territories={t["key"]:t for t in registry["territories"]}
    versions=[v for v in registry["versions"] if v["territory_key"].startswith("cira-") and v["territory_key"]!="cira-outre-mer"]
    require(len(reg)==22 and len(versions)==6,"effectifs")
    codes=[m["code"] for v in versions for m in v["members"]]
    require(len(codes)==22 and set(codes)==set(reg),"partition CIRA")
    cira={v["key"]:orient_polygons(normalize(union_all([reg[m["code"]] for m in sorted(v["members"],key=lambda m:m["code"])]))) for v in versions}
    cp=check(cira,"CIRA WGS84",1e-10)
    ref=union_all(list(dep.values()))
    for label,gs in [("régions",reg),("CIRA",cira)]:
        require(ref.symmetric_difference(union_all(list(gs.values()))).area<=1e-10,"couverture "+label)
    prov={"status":"CANDIDAT_NON_PUBLIABLE","archive_sha256":ARCHIVE_SHA,"edition_IGN":"2015-03-04","cog_reference":"2015-01-01","method":"coverage_simplify Visvalingam-Whyatt 100 m EPSG:2154, transformation WGS84 puis unions, sans arrondi","historical_note":"fond de référence 2015, non restitution historique des années antérieures","shapely":shapely.__version__,"geos":shapely.geos_version_string}
    def fc(gs,properties):
        return {"type":"FeatureCollection","provenance":prov,"features":[{"type":"Feature","id":k,"properties":properties[k],"geometry":mapping(g)} for k,g in sorted(gs.items())]}
    regprops={k:{"code":k,"annee":2015,"niveau":"region","departements":sorted(groups[k]),"nom":props[groups[k][0]]["nom_region_parent"]} for k in reg}
    ciraprops={v["key"]:{"version_key":v["key"],"territory_key":v["territory_key"],"authority_id_candidate":territories[v["territory_key"]]["authority_id_candidate"],"label":territories[v["territory_key"]]["label"],"members_cog":sorted(m["code"] for m in v["members"]),"geometry_reference_date":"2015-01-01","geometry_status":"reference_2015","valid_from":v["interval"]["from"],"valid_to_exclusive":v["interval"]["to_exclusive"]} for v in versions}
    report={"status":"CANDIDAT_NON_PUBLIABLE","counts":[len(dep),len(reg),len(cira)],"overlaps":{"departements":dp,"regions":rp,"cira":cp},"simplification_diff_m2":[{"code":k,"difference_symetrique_m2":original[k].symmetric_difference(simp[k]).area,"relative":original[k].symmetric_difference(simp[k]).area/original[k].area} for k in keys],"coordinates_note":"aucun arrondi supplémentaire"}
    dest.mkdir(parents=True)
    for name,obj in [("departements-2015-candidat.geojson",fc(dep,props)),("regions-2015-candidat.geojson",fc(reg,regprops)),("cira-metropole-reference-2015.geojson",fc(cira,ciraprops)),("rapport-g02b.json",report)]:
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
