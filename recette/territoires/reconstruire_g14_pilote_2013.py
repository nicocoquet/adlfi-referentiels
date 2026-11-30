#!/usr/bin/env python3
"""G14.1 : reconstruction candidate 2013 sur les sources G13 épinglées.
Aucune modification de docs/, aucun changement de composition réglementaire.
"""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path, PurePosixPath
import geopandas as gpd
import shapely
from py7zr import SevenZipFile
from pyproj import Transformer
from shapely import coverage_simplify, normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from diagnostiquer_g13_geofla import acquire
from comparer_g13_cog import cog_table, norm, METRO_EXCLUDE
from reconstruire_g09_fonds_2016 import check, union, require, serial, round_geometry

ROOT=Path(__file__).resolve().parents[2]
BASE="6e5707feecafa8ac33492576e77af3d7617a6061"
YEAR=2013
DATE="2013-01-01"
EDITION="2013-11-13"
COUNTS={"departements":96,"regions":22,"cira":6}

def sha(raw):return hashlib.sha256(raw).hexdigest()
def pinned(path,blob):
    raw=(ROOT/path).read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==blob,"Blob différent "+path)
    return json.loads(raw)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.territoires.g14.pilote.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,"year":YEAR,"cog_reference":DATE,"edition_IGN":EDITION,"historical_boundary_certified":False,"checks":{},"products":{}}
    try:
        require(shapely.__version__=="2.1.2","Shapely")
        q=pinned("recette/territoires/qualification-sources-g13.json","79c9d9a3721d9ce30378caccef3521d08d9a4140")
        s=pinned("recette/territoires/sources-g13-geofla.json","b7fc52c376ae196e48a56bbbd8ef05edb47c601d")
        r=pinned("docs/data/territoires/registre.json","d6c7c06004d6404b6cd3a71c401249b3e86ca194")
        require(YEAR in q["eligible_years"],"Édition non éligible")
        source=next(x for x in s["archives"] if x["year"]==YEAR)
        cog=next(x for x in q["cog_sources"] if x["year"]==YEAR)
        require(source["edition"]==EDITION,"Édition IGN")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);archive,archive_sha=acquire(source,root)
            deps,dm=cog_table("https://www.insee.fr/fr/information/2560615",YEAR,"departements",root)
            regs,rm=cog_table("https://www.insee.fr/fr/information/2560615",YEAR,"regions",root)
            for k,meta in (("departements",dm),("regions",rm)):
                require(meta["sha256"]==cog[k]["sha256"],"Empreinte COG "+k)
            with SevenZipFile(archive,"r") as arc:
                names=arc.getnames()
                require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names),"Chemins archive")
                shp=[n for n in names if PurePosixPath(n).name.upper()=="DEPARTEMENT.SHP"]
                require(len(shp)==1,"SHP départemental")
                stem=shp[0][:-4].casefold()
                targets=[n for n in names if n.rsplit(".",1)[0].casefold()==stem and n.lower().endswith((".shp",".shx",".dbf",".prj",".cpg"))]
                arc.extract(path=root,targets=targets)
            layer=gpd.read_file(root/shp[0])
            source_files={n:sha((root/n).read_bytes()) for n in sorted(targets)}
        require(layer.crs is not None and layer.crs.to_epsg()==2154 and len(layer)==96,"Lambert-93 déclaré")
        report["sources"]={"ign":source,"shapefile":shp[0],"members_sha256":source_files,"cog":{"departements":dm,"regions":rm}}
        dep={k:v for k,v in deps.items() if k not in METRO_EXCLUDE}
        reg={k:regs[k] for k in sorted({v["region"] for v in dep.values()})}
        require(len(dep)==96 and len(reg)==22,"Effectifs métropolitains")
        src={str(row.CODE_DEPT).strip():row.geometry for row in layer.itertuples()}
        require(len(src)==96 and set(src)==set(dep),"Codes départementaux")
        require(all(str(row.CODE_REG).strip()==dep[str(row.CODE_DEPT).strip()]["region"] for row in layer.itertuples()),"Rattachements annuels")
        require(all(norm(row.NOM_DEPT)==norm(dep[str(row.CODE_DEPT).strip()]["nom"]) for row in layer.itertuples()),"Libellés départementaux")
        versions={v["key"]:v for v in r["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("outre-mer") and v["interval"]["from"]<=DATE and (v["interval"]["to_exclusive"] is None or DATE<v["interval"]["to_exclusive"])}
        ts={t["key"]:t for t in r["territories"]}
        require(len(versions)==6,"Six CIRA actives")
        regions={k:sorted(d for d,v in dep.items() if v["region"]==k) for k in reg}
        members={k:sorted(m["code"] for m in v["members"]) for k,v in versions.items()}
        require(sorted(c for cs in members.values() for c in cs)==sorted(reg),"Partition des 22 régions")
        ciragroups={k:sorted(d for d,v in dep.items() if v["region"] in cs) for k,cs in members.items()}
        require(sorted(d for ds in ciragroups.values() for d in ds)==sorted(dep),"Partition des 96 départements")
        report["partition"]={"regions":regions,"cira":ciragroups}
        check(src,"source_lambert93",report)
        keys=sorted(src)
        simplified=dict(zip(keys,coverage_simplify([src[k] for k in keys],100.0,simplify_boundary=True)))
        check(simplified,"simplification_lambert93",report)
        project=Transformer.from_crs(2154,4326,always_xy=True).transform
        inverse=Transformer.from_crs(4326,2154,always_xy=True).transform
        full={k:orient_polygons(normalize(transform(project,g))) for k,g in simplified.items()}
        check(full,"pleine_precision_wgs84",report)
        rounded={k:orient_polygons(normalize(round_geometry(g,5))) for k,g in full.items()}
        groups={"departements":{k:[k] for k in keys},"regions":regions,"cira":ciragroups}
        def admin_props(k,level,v):
            p={"annee":YEAR,"code":k,"nom":v["nom"],"niveau":level,"date_reference_COG":DATE,"annee_geometrie":YEAR,"pactols_valide":False,"source_geometrie":"IGN GEOFLA","edition_geometrie":EDITION}
            if level=="departement":p.update({"code_region_parent":v["region"],"nom_region_parent":reg[v["region"]]["nom"]})
            else:p["departements"]=regions[k]
            return p
        cprops={}
        for k,v in versions.items():
            t=ts[v["territory_key"]]
            cprops[k]={"version_key":k,"territory_key":t["key"],"authority_id":t["authority_id"],"label":t["label"],"family":"CIRA","members_cog":members[k],"members_cog_reference_year":YEAR,"geometry_departments_cog":ciragroups[k],"valid_from":v["interval"]["from"],"valid_to_exclusive":v["interval"]["to_exclusive"],"geometry_reference_date":DATE,"geometry_edition":EDITION,"geometry_edition_precision":"day","geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False,"generalisation_m":100}
        properties={"departements":{k:admin_props(k,"departement",v) for k,v in dep.items()},"regions":{k:admin_props(k,"region",v) for k,v in reg.items()},"cira":cprops}
        coverages={};outputs={}
        for level,group in groups.items():
            gs={k:union(rounded,codes) for k,codes in group.items()}
            base={k:union(full,codes) for k,codes in group.items()}
            check(gs,level+"_5_decimales",report);require(len(gs)==COUNTS[level],"Effectif "+level)
            coverages[level]=union_all(list(gs.values()))
            rows=[]
            for k,g in sorted(gs.items()):
                old=transform(inverse,base[k]);new=transform(inverse,g)
                require(old.is_valid and new.is_valid,"Projection "+k)
                hd=old.boundary.hausdorff_distance(new.boundary)
                delta=old.symmetric_difference(new).area
                require(hd<=1.0,"Arrondi supérieur à 1 m "+level+"/"+k)
                rows.append({"key":k,"hausdorff_bords_m":hd,"difference_symetrique_m2":delta,"difference_relative":delta/old.area})
            prov={"schema":"adlfi.lieux.contours.annuels.v1" if level!="cira" else "adlfi.recette.territoires.g14.cira.v1","status":"CANDIDAT_NON_PUBLIABLE","cog_au_premier_janvier":str(YEAR),"annee_geometrie":YEAR,"edition_IGN":EDITION,"edition_precision":"day","source_geometrie":"IGN GEOFLA","source_geometrie_url":source["url"],"source_archives_sha256":{"IGN":archive_sha,"COG_departements":dm["sha256"],"COG_regions":rm["sha256"]},"composition_cog_reference":YEAR,"perimetre":"France métropolitaine exclusivement","method":"coverage_simplify Visvalingam-Whyatt 100 m EPSG:2154, reprojection WGS84, arrondi 5 décimales puis unions","generalisation_m":100,"precision_coordonnees_degres":0.00001,"pactols_valide":False,"historical_boundary_certified":False,"shapely":shapely.__version__,"geos":shapely.geos_version_string}
            fc={"type":"FeatureCollection","provenance":prov,"features":[{"type":"Feature","properties":properties[level][k],"geometry":mapping(g)} for k,g in sorted(gs.items())]}
            raw=serial(fc)
            require(all(shape(f["geometry"]).equals(gs[k]) for k,f in zip(sorted(gs),json.loads(raw)["features"])),"Sérialisation")
            name=("cira-metropole-reference" if level=="cira" else level)+"-2013-CANDIDAT.geojson"
            outputs[name]=raw
            report["products"][level]={"file":name,"sha256":sha(raw),"bytes":len(raw),"count":len(gs),"max_hausdorff_bords_m":max(x["hausdorff_bords_m"] for x in rows),"max_difference_relative":max(x["difference_relative"] for x in rows),"details":rows}
        for level in ("regions","cira"):require(coverages["departements"].equals(coverages[level]),"Union commune "+level)
        for name,raw in outputs.items():(a.output/name).write_bytes(raw)
        report["status"]="CANDIDATS_NON_PUBLIABLES_QUALIFIES"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport-g14-2013.json").write_bytes(serial(report))
        print("G14 synthese",json.dumps({"status":report["status"],"error":report.get("error"),"products":{k:{kk:vv for kk,vv in v.items() if kk!="details"} for k,v in report["products"].items()}},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
