#!/usr/bin/env python3
"""CA02-F05A : projection des compositions candidates 1957 sur IGN 2020.
Recette seulement. Aucun contour historique certifié, aucune correction de mutation.
Les deux entrées sont lues par blob Git immuable, même si main évolue.
"""
import argparse
import collections
import hashlib
import itertools
import json
import subprocess
from pathlib import Path

import shapely
from shapely import coverage_is_valid, normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[3]
SOURCE_COMMIT = "c378b16e8ab4c608d2f5ea63ba6ad24cd4654f07"
SOURCE_PATH = "docs/data/lieux-historique/departements-2020.geojson"
SOURCE_BLOB = "c899dc37580fec8eec277f881e9e5697100ba71c"
CORPUS_COMMIT = "9a5768a4e997ce3db495c4c23072a273c37d3945"
CORPUS_PATH = "recette/territoires/ca/corpus-v0.3/ressorts.json"
CORPUS_BLOB = "da15072a3e5d08f12c78d984d10ca5efae4b409d"
ARCHIVE_SHA = "ff7a732872a069cbc31f426b613a751cf990e80f4a98e984ecd81d9adbf0fd08"
METRO = {f"{i:02}" for i in range(1,96)} - {"20"} | {"2A","2B"}
DROM = {"971","972","973","974","976"}
ALIASES = {"Basses-Alpes":"Alpes-de-Haute-Provence", "Basses-Pyrénées":"Pyrénées-Atlantiques",
           "Côtes-du-Nord":"Côtes-d'Armor","Loire-Inférieure":"Loire-Atlantique"}
PARIS = {"75","78","91","92","93","94","95"}
# Les codes de Paris sont un groupe de projection, jamais une concordance
# individuelle entre un ancien département et les départements actuels.
WARNINGS = [
    "Projection des compositions CA-S08 sur les contours IGN 2020, non restitution historique.",
    "Date d'effet de l'arrêté CA-A08 non établie; aucune validité temporelle inférée.",
    "Seine/Seine-et-Oise et Corse traitées par groupes, sans reconstitution de leurs anciennes limites internes.",
    "Corrections inter-ressorts F03/F04 non appliquées; échanges parcellaires et autres mutations à instruire.",
    "Couverture contrôlée contre l'emprise 2020, non contre une emprise historique 1957.",
    "Fond déjà généralisé à 100 m; ne pas en déduire une précision historique de 100 m.",
]
def require(ok, message):
    if not ok:
        raise ValueError(message)

def serial(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def read_pinned(commit, path, blob):
    raw = subprocess.check_output(["git","show",f"{commit}:{path}"], cwd=ROOT)
    actual = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
    require(actual == blob, f"Blob différent : {path}")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()

def compositions(rows, names):
    selected = [r for r in rows if r["source_id"] == "CA-S08"]
    require(len(selected)==35 and len({r["id"] for r in selected})==35, "35 observations uniques")
    out = {}
    for serie, expected in (("P",17),("H",18)):
        rs = [r for r in selected if r["serie"]==serie]
        require(len(rs)==expected,"Effectif des ressorts "+serie)
        all_historical_names = []
        groups = {}
        for r in sorted(rs,key=lambda r:r["id"]):
            labels = r["composition_source"].split(", ")
            require(len(labels)==len(set(labels)), "Doublon dans la transcription")
            all_historical_names.extend(labels)
            codes = []
            paired = {"Seine","Seine-et-Oise"}.intersection(labels)
            if paired:
                require(paired=={"Seine","Seine-et-Oise"} and r["label"]=="Paris-Nord",
                        "Seine et Seine-et-Oise doivent être regroupées, non réparties")
                codes.extend(sorted(PARIS))
            for n in labels:
                if n in paired:
                    continue
                if n=="Corse":
                    codes.extend(["2A","2B"])
                else:
                    name = ALIASES.get(n,n)
                    require(name in names,"Libellé sans correspondance candidate : "+n)
                    codes.append(names[name])
            require(len(codes)==len(set(codes)), "Affectation contemporaine dupliquée")
            groups[r["id"]] = {"label":r["label"],"composition_source":r["composition_source"],
                                 "codes":sorted(codes)}
        require(len(all_historical_names)==len(set(all_historical_names))==90,"90 libellés historiques")
        require(collections.Counter(c for x in groups.values() for c in x["codes"])==
                collections.Counter(METRO),"Partition des 96 codes "+serie)
        out[serie] = groups
    p,h=out["P"],out["H"]
    for i in range(1,17):
        require(p[f"CA-S08-P-{i:02}"]["codes"]==h[f"CA-S08-H-{i:02}"]["codes"],"Différence hors Aix")
    require(set(p["CA-S08-P-17"]["codes"])==
            set(h["CA-S08-H-17"]["codes"])|set(h["CA-S08-H-18"]["codes"]),"Subdivision Aix")
    return out

def valid(g):
    return g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty and g.area>0

def check_partition(gs, ref=None):
    require(all(valid(g) for g in gs.values()), "Polygone vide ou invalide")
    # Comme dans G09 : contrôle de couverture et d'intersections surfaciques.
    require(bool(coverage_is_valid(list(gs.values()))), "Couverture non valide")
    overlap = []
    for (a,g),(b,h) in itertools.combinations(sorted(gs.items()),2):
        if g.intersects(h):
            area = g.intersection(h).area
            if area>0:
                overlap.append([a,b,area])
    require(not overlap,"Recouvrement surfacique : "+str(overlap[:5]))
    total = union_all(list(gs.values()))
    require(valid(total),"Union invalide")
    difference = None
    if ref is not None:
        difference = total.symmetric_difference(ref).area
        require(total.equals(ref),"Couverture différente de la référence contemporaine")
    return total, {"count":len(gs),"valid":True,"coverage_is_valid":True,
                  "overlaps":overlap,"difference_to_reference_deg2":difference}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    output.mkdir(parents=True)
    report = {"status":"NON_VALIDE_NON_PUBLIABLE","historical_boundary_certified":False,
              "warnings":WARNINGS,"checks":{},"products":{}}
    try:
        src,ssha = read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        rows,rsha = read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        prov = src["provenance"]
        require(prov["archive_sha256"]==ARCHIVE_SHA and prov["edition_IGN"]=="2020-11-20"
                and prov["generalisation_m"]==100 and prov["cog_au_premier_janvier"]=="2020",
                "Provenance IGN 2020")
        features = {f["properties"]["code"]:f for f in src["features"]}
        require(len(features)==len(src["features"])==101 and set(features)==METRO|DROM,"101 départements")
        require(all(f["properties"]["niveau"]=="departement" and f["properties"]["annee_geometrie"]==2020
                    for f in features.values()),"Millésime source")
        names = {features[c]["properties"]["nom"]:c for c in METRO}
        require(len(names)==96,"Libellés contemporains uniques")
        groups = compositions(rows,names)
        gs = {c:shape(features[c]["geometry"]) for c in sorted(METRO)}
        ref, report["checks"]["source"] = check_partition(gs)
        provenance = {"schema":"adlfi.recette.ca02.f05a.v1","status":"NON_VALIDE_NON_PUBLIABLE",
            "source_commit":SOURCE_COMMIT,"source_path":SOURCE_PATH,"source_git_blob":SOURCE_BLOB,
            "source_sha256":ssha,"source_provenance":prov,"corpus_commit":CORPUS_COMMIT,
            "corpus_git_blob":CORPUS_BLOB,"corpus_sha256":rsha,"corpus_source":"CA-S08",
            "composition_observation_year":1957,"geometry_reference_date":"2020-01-01",
            "geometry_edition":"2020-11-20","historical_boundary_certified":False,
            "method":"Union de couverture départementale WGS84 existante; aucun snap, buffer, réparation ou nouvelle simplification",
            "shapely":shapely.__version__,"geos":shapely.geos_version_string,"warnings":WARNINGS}
        report["provenance"] = provenance
        report["compositions"] = groups
        report["scope"] = "Métropole uniquement, outre-mer non évalué"
        project = Transformer.from_crs(4326,2154,always_xy=True).transform
        layers = {}
        products = {}
        for serie, group in groups.items():
            polys = {k:orient_polygons(normalize(union_all([gs[c] for c in v["codes"]])))
                     for k,v in group.items()}
            _, report["checks"][serie] = check_partition(polys,ref)
            layers[serie]=polys
            out_features=[]
            metrics=[]
            for k,g in polys.items():
                geom=mapping(g)
                rt=shape(json.loads(json.dumps(geom)))
                require(rt.equals(g) and valid(rt),"Sérialisation "+k)
                pg=transform(project,g)
                require(valid(pg),"Projection métrique "+k)
                v=group[k]
                out_features.append({"type":"Feature","id":k,"properties":{
                    "observation_id":k,"serie":serie,"label":v["label"],
                    "composition_source":v["composition_source"],"departements_source_2020":v["codes"],
                    "composition_observation_year":1957,"geometry_reference_date":"2020-01-01",
                    "geometry_edition":"2020-11-20","geometry_status":"projection_candidate_sur_fond_2020",
                    "historical_boundary_certified":False,"corrections_historiques_appliquees":False},
                    "geometry":geom})
                metrics.append({"observation_id":k,"surface_reference_m2":pg.area})
            name=f"projection_CA-S08_{serie}_sur_IGN2020_NON_VALIDE.geojson"
            products[name]=serial({"type":"FeatureCollection","provenance":provenance,"features":out_features})
            report["products"][serie]={"file":name,"sha256":hashlib.sha256(products[name]).hexdigest(),
                                        "metrics":metrics}
        for i in range(1,17):
            require(layers["P"][f"CA-S08-P-{i:02}"].equals(layers["H"][f"CA-S08-H-{i:02}"]),
                    "Géométries P/H hors Aix")
        require(layers["P"]["CA-S08-P-17"].equals(union_all([layers["H"]["CA-S08-H-17"],
                                                           layers["H"]["CA-S08-H-18"]])),"Union Aix")
        report["checks"]["P_H"]={"identiques_hors_Aix":16,"union_Aix":True}
        for name,raw in products.items():
            (output/name).write_bytes(raw)
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as exc:
        report["error"]=str(exc)
        raise
    finally:
        (output/"rapport_CA02_F05A.json").write_bytes(serial(report))
        print(json.dumps({"status":report["status"],"checks":report["checks"],
                          "error":report.get("error")},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
