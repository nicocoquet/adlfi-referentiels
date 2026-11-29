#!/usr/bin/env python3
"""G08.2 : qualifier la variante 5 décimales en Lambert-93 et préparer trois candidats."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import shapely
from pyproj import Transformer
from shapely import coverage_is_valid, union_all
from shapely.geometry import shape
from shapely.ops import transform
from mesurer_g08_fonds_2015 import prepare, ROOT, RECIPE, require, serial, size

DIAGNOSTIC_BLOB="a30f050215ee8d50aea6940692617a155cb7f81b"
BASE="6b96c81e040f744732f697c96cb3408ea98d5ef6"
SOURCE_NAMES={
    "departements":"departements-2015-candidat.geojson",
    "regions":"regions-2015-candidat.geojson",
    "cira":"cira-metropole-reference-2015.geojson",
}
PATHS={
    "departements":"data/lieux-historique/departements-2015.geojson",
    "regions":"data/lieux-historique/regions-2015.geojson",
    "cira":"data/territoires/cira-metropole-reference-2015.geojson",
}
COUNTS={"departements":96,"regions":22,"cira":6}
BUDGETS={"departements":2000000,"regions":1050000,"cira":1050000}
# Seuil de contrôle de l'arrondi uniquement, pas de l'exactitude des limites.
MAX_VERTEX_SHIFT_M=1.0

def digest(data):
    return hashlib.sha256(data).hexdigest()

def features(fc,level):
    key="version_key" if level=="cira" else "code"
    items={f["properties"][key]:f for f in fc["features"]}
    require(len(items)==len(fc["features"])==COUNTS[level],f"Effectifs {level}")
    return items

def geometry_map(fs):
    return {k:shape(f["geometry"]) for k,f in fs.items()}

def check_coverage(gs,label):
    require(all(g.is_valid and not g.is_empty and g.area>0 and g.geom_type in ("Polygon","MultiPolygon") for g in gs.values()),f"Validité {label}")
    require(bool(coverage_is_valid(list(gs.values()))),f"Arêtes {label}")
    require(all(g.intersection(h).area==0 for g,h in itertools.combinations(gs.values(),2)),f"Recouvrements {label}")
    return union_all(list(gs.values()))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    diag=(RECIPE/"rapport-g08-diagnostic-2015.json").read_bytes()
    require(hashlib.sha1(f"blob {len(diag)}\0".encode()+diag).hexdigest()==DIAGNOSTIC_BLOB,"Diagnostic G08 différent")
    diagnostic=json.loads(diag)["report"]["sizes"]["5"]["files"]
    audit=json.loads((RECIPE/"rapport-g04-audit-compatibilite.json").read_text())
    hashes=dict(audit["backup"]["geometry_files"])
    files,_=prepare(a.variants)
    transform_l93=Transformer.from_crs(4326,2154,always_xy=True).transform
    candidates={}
    report={"status":"RECETTE_NON_PUBLIABLE","base_commit":BASE,"precision_decimales":5,
            "crs_metrique":"EPSG:2154","diagnostic_blob":DIAGNOSTIC_BLOB,
            "seuil_ecart_sommets_m":MAX_VERTEX_SHIFT_M,"levels":{}}
    geo={}
    for level,path in PATHS.items():
        raw=files["5"]["/"+path]
        require(digest(raw)==diagnostic["/"+path]["sha256"],f"Empreinte variante {level}")
        original=(RECIPE/"produits-g04/g02b"/SOURCE_NAMES[level]).read_bytes()
        require(digest(original)==hashes["g02b/"+SOURCE_NAMES[level]],f"Source G02b {level}")
        fc=json.loads(raw); ref=json.loads(original)
        before=features(ref,level); after=features(fc,level)
        public=features(json.loads((ROOT/"docs"/path).read_bytes()),level)
        require(set(before)==set(after)==set(public),f"Identifiants {level}")
        require(all(after[k]["properties"]==public[k]["properties"] for k in after),f"Propriétés publiques {level}")
        gs=geometry_map(after); geo[level]=gs
        check_coverage(gs,level)
        oldgs=geometry_map(before)
        rows=[]
        for k,g in sorted(gs.items()):
            # Comparer les lignes de bord, pas seulement la distance entre surfaces.
            old=transform(transform_l93,oldgs[k])
            new=transform(transform_l93,g)
            require(old.is_valid and new.is_valid,f"Projection métrique {level}/{k}")
            delta=old.symmetric_difference(new).area
            hd=old.boundary.hausdorff_distance(new.boundary)
            require(hd<=MAX_VERTEX_SHIFT_M,f"Écart de bord supérieur à 1 m : {level}/{k}: {hd}")
            rows.append({"key":k,"hausdorff_bords_m":hd,"difference_symetrique_m2":delta,
                         "difference_relative":delta/old.area,"variation_aire_m2":new.area-old.area})
        # Garder le produit candidat G08.1 octet pour octet ; statut non publiable.
        candidates[path]=raw
        report["levels"][level]={"counts":len(rows),"candidate_sha256":digest(raw),
            "source_sha256":digest(original),"budget_propose_octets":BUDGETS[level],
            **size(raw),"max_hausdorff_bords_m":max(r["hausdorff_bords_m"] for r in rows),
            "max_difference_relative":max(r["difference_relative"] for r in rows),
            "max_difference_symetrique_m2":max(r["difference_symetrique_m2"] for r in rows),
            "sum_difference_symetrique_m2":sum(r["difference_symetrique_m2"] for r in rows),
            "details":rows}
        require(len(raw)<BUDGETS[level],f"Budget {level}")
    dep=geo["departements"]; reg=geo["regions"]; cira=geo["cira"]
    rf=features(json.loads(candidates[PATHS["regions"]]),"regions")
    cf=features(json.loads(candidates[PATHS["cira"]]),"cira")
    used=[]
    for k,f in rf.items():
        codes=f["properties"]["departements"]; used.extend(codes)
        require(reg[k].equals(union_all([dep[c] for c in sorted(codes)])),f"Union régionale {k}")
    require(len(used)==96 and set(used)==set(dep),"Partition départementale")
    registry=json.loads((ROOT/"docs/data/territoires/registre.json").read_bytes())
    versions={v["key"]:v for v in registry["versions"]}
    used=[]
    for k in cf:
        codes=[m["code"] for m in versions[k]["members"]];used.extend(codes)
        require(cira[k].equals(union_all([reg[c] for c in sorted(codes)])),f"Union CIRA {k}")
    require(len(used)==22 and set(used)==set(reg),"Partition régionale")
    u=[union_all(list(gs.values())) for gs in (dep,reg,cira)]
    require(u[0].equals(u[1]) and u[0].equals(u[2]),"Couverture commune")
    report["coverage_difference_deg2"]=[u[0].symmetric_difference(x).area for x in u[1:]]
    report["limits"]="Hausdorff discret des bords après reprojection Lambert-93 ; mesure comparative de l'arrondi de G02b, non erreur par rapport aux limites réelles. Les différences symétriques par entité comptent deux fois certains transferts de surface."
    a.output.mkdir(parents=True)
    for path,raw in candidates.items():
        (a.output/Path(path).name).write_bytes(raw)
    (a.output/"rapport-g08-qualification-2015.json").write_bytes(serial(report))
    print("G08.2 rapport",json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
