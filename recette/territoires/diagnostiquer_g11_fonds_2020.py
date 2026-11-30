#!/usr/bin/env python3
"""G11.1 : diagnostic de la source WGS84 2020 et de sa reprojection métrique.
Aucune correction, aucune géométrie produite, aucun changement de docs/.
"""
import argparse
import json
import tempfile
from pathlib import Path
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
import shapely
from shapely import union_all
from shapely.ops import transform
from diagnostiquer_g10_fonds_2017 import ROOT, DROM, digest, get_layer, assess, valid, compare
from reconstruire_g09_fonds_2016 import read, props, require, serial
from generer_g01_ctra_metropole import EXPECTED

BASE="b0040f9fc1b1da4e9999070cc595dd0dfe3c4063"
ARCHIVE="ff7a732872a069cbc31f426b613a751cf990e80f4a98e984ecd81d9adbf0fd08"
PKG="ADMIN-EXPRESS-COG_2-1__SHP__FRA_2020-11-20"
REGISTRY="9593ccedf67e8774d9ac68f67ae69471a8727fbe"
BLOBS={"departements":"ab17a35c8abccea62e25dd2753c53553ddabfcf0","regions":"c155f303dd7280b60f125a827c178162c8d09e11"}
# Lambert-93 pour la métropole ; UTM WGS84 adaptées aux DROM.
PROJECTIONS={"metropole":2154,"971":32620,"972":32620,"973":32622,"974":32740,"976":32738}

def unions(reg,dep,parents,metric):
    result={}
    for k,g in sorted(reg.items()):
        members=[dep[d] for d,p in parents.items() if p==k]
        require(bool(members),"Région sans département "+k)
        if any(not x.is_valid or x.is_empty for x in members):
            result[k]={"status":"NON_COMPARABLE_INVALIDITE_DEPARTEMENTALE"}
        elif metric:
            result[k]=compare(g,union_all(members))
        elif not g.is_valid or g.is_empty:
            result[k]={"status":"NON_COMPARABLE_INVALIDITE_REGIONALE"}
        else:
            u=union_all(members)
            result[k]={"status":"MESURE","equals":bool(g.equals(u)),
                       "difference_symetrique_deg2":g.symmetric_difference(u).area}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.territoires.g11.diagnostic.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,
        "archive_sha256":ARCHIVE,"edition_IGN":"2020-11-20","cog_reference":"2020-01-01",
        "historical_boundary_certified":False,"checks":{},"territories":{},
        "units":{"source":"degrés carrés pour les surfaces de recouvrement","projected":"mètres carrés"}}
    try:
        require(shapely.__version__=="2.1.2","Shapely")
        require(a.archive.name==PKG+".7z" and digest(a.archive)==ARCHIVE,"Archive IGN")
        root=ROOT/"docs/data/lieux-historique"
        dep=props(read(root/"departements-2020.geojson",BLOBS["departements"]))
        reg=props(read(root/"regions-2020.geojson",BLOBS["regions"]))
        require(len(dep)==101 and len(reg)==18,"Effectifs publics")
        parent={k:p["code_region_parent"] for k,p in dep.items()}
        require(all(parent[k]==v for k,v in DROM.items()),"Rattachements DROM")
        metro=set(dep)-set(DROM);metro_reg=set(reg)-set(DROM.values())
        require(len(metro)==96 and len(metro_reg)==13,"Effectifs métropolitains")
        require(sorted(c for p in reg.values() for c in p["departements"])==sorted(dep),"Partition régionale")
        require(all(parent[c]==k for k,p in reg.items() for c in p["departements"]),"Rattachements publics")
        r=read(ROOT/"docs/data/territoires/registre.json",REGISTRY)
        ts={t["key"]:t for t in r["territories"]}
        active=[v for v in r["versions"] if v["interval"]["from"]<="2020-01-01" and (v["interval"]["to_exclusive"] is None or "2020-01-01"<v["interval"]["to_exclusive"])]
        require(len(active)==6 and all(v["territory_key"].startswith("ctra-") for v in active),"État documentaire")
        cgroups={};rgroups={}
        for v in active:
            k=v["territory_key"]
            if k not in EXPECTED:continue
            ident,codes=EXPECTED[k]
            require(ts[k]["authority_id"]==ident and ts[k]["family"]=="CTRA" and v["status"]=="composition_reglementaire_attestee","Autorité "+k)
            members=[m["code"] for m in v["members"]]
            require(len(members)==len(codes) and set(members)==codes and all(m["scheme"]=="COG" and m["level"]=="region" for m in v["members"]),"Composition "+k)
            rgroups[v["key"]]=sorted(codes)
            cgroups[v["key"]]=sorted(d for d in metro if parent[d] in codes)
        require(len(cgroups)==5 and sorted(d for cs in cgroups.values() for d in cs)==sorted(metro),"Partition des départements CTRA")
        require(sorted(c for cs in rgroups.values() for c in cs)==sorted(metro_reg),"Partition des régions CTRA")
        report["crosswalk"]={"active_versions":[v["key"] for v in active],"ctra_departments":cgroups,"ctra_regions":rgroups,
            "departments":[{"code":k,"region_2020":parent[k],"ctra_version":v} for v,cs in sorted(cgroups.items()) for k in cs],
            "outre_mer":"La source contient cinq DROM, pas les trois COM nécessaires au ressort complet. Aucun contour de commission ultramarine créé."}
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            with SevenZipFile(a.archive,"r") as arc:
                names=arc.getnames();shps=sorted(n for n in names if Path(n).name.upper() in ("DEPARTEMENT.SHP","REGION.SHP"))
                require(len(shps)==2,"Deux couches nationales")
                targets=[]
                for shp in shps:
                    for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                        target=shp[:-4]+ext
                        if target in names:targets.append(target)
                        else:require(ext==".cpg","Composant manquant "+target)
                arc.extract(path=out,targets=targets)
            layers={}
            for s in shps:
                path=out/s;crs,gs,parents=get_layer(path)
                level="departements" if path.stem.upper()=="DEPARTEMENT" else "regions"
                require(level not in layers and crs.to_epsg()==4326,"Source WGS84 "+s)
                require(all(not g.is_empty and -180<=g.bounds[0]<=g.bounds[2]<=180 and -90<=g.bounds[1]<=g.bounds[3]<=90 for g in gs.values()),"Bornes WGS84")
                layers[level]=(gs,parents)
                report["checks"][s]={"crs":crs.to_string(),"shapefile_sha256":digest(path),**assess(gs)}
            ds,ps=layers["departements"];rs,_=layers["regions"]
            require(set(ds)==set(dep) and set(rs)==set(reg) and ps==parent,"Concordance des 119 codes et rattachements IGN/COG")
            for scope,epsg in PROJECTIONS.items():
                dk=metro if scope=="metropole" else {scope}
                rk=metro_reg if scope=="metropole" else {DROM[scope]}
                d0={k:ds[k] for k in sorted(dk)};r0={k:rs[k] for k in sorted(rk)};sp={k:ps[k] for k in sorted(dk)}
                crs=CRS.from_epsg(epsg)
                require(crs.is_projected and all(abs(axis.unit_conversion_factor-1)<1e-12 for axis in crs.axis_info),"CRS métrique")
                project=Transformer.from_crs(4326,crs,always_xy=True).transform
                d1={k:transform(project,g) for k,g in d0.items()};r1={k:transform(project,g) for k,g in r0.items()}
                report["territories"][scope]={"target_crs":crs.to_string(),
                    "source":{"departements":assess(d0),"regions":assess(r0),"unions":unions(r0,d0,sp,False)},
                    "projected":{"departements":assess(d1),"regions":assess(r1),"unions":unions(r1,d1,sp,True)}}
        report["checks"]["rattachements_IGN_COG"]={"departements":101,"regions":18,"divergences":0}
        report["decision"]={"zones_reconstructibles_sans_reparation":[k for k,v in report["territories"].items() if valid(v["source"]["departements"]) and valid(v["projected"]["departements"])],
            "zones_a_instruire":[k for k,v in report["territories"].items() if not (all(valid(v[stage][level]) for stage in ("source","projected") for level in ("departements","regions")) and all(u.get("equals",False) for stage in ("source","projected") for u in v[stage]["unions"].values()))],
            "publication_autorisee":False}
        report["status"]="DIAGNOSTIC_ACHEVE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport-g11-diagnostic-2020.json").write_bytes(serial(report))
        print("G11 diagnostic",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
