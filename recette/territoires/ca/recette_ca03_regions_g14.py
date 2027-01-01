#!/usr/bin/env python3
"""CA03.3 : réemploi du fond G14 2013 pour les hypothèses 1984 et 1991.

La correspondance concerne des ensembles départementaux, pas des identités
institutionnelles. Les associations produites sont des références de recette,
jamais des autorités ni des intervalles historiques validés.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path

import shapely
from shapely import union_all
from shapely.geometry import shape
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, METRO, require, serial, read_pinned, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest

MATRIX_COMMIT="569d1afab7491d86e9c542576de847cb38cf8efc"
MATRIX_PATH="recette/territoires/ca/ca03-regions-1984-1991-CANDIDAT.json"
MATRIX_BLOB="02134fb7e45e50f2283ba9f8927c70894dd14440"
REG_PATH="docs/data/lieux-historique/regions-2013.geojson"
REG_BLOB="3cb723695e1d0a683adb03beec15f4f52d0b91cb"
DEP_PATH="docs/data/lieux-historique/departements-2013.geojson"
DEP_BLOB="01027aae3643c9ac601edf9a169fe5657ddb383c"
REF="2013-01-01"
LIMITS=[
    "Annexe régionale applicable en 1984 et 1991 non directement collationnée.",
    "Compositions candidates, sans qualification des services, séries P/H ou couverture ultramarine.",
    "Contours GEOFLA 2013 généralisés à 100 m, arrondis à cinq décimales dans G14.",
    "Aucune limite historique certifiée ; date diagnostique de fin d'année, pas date d'effet.",
    "Filtre par préfixe COG, non preuve d'appartenance historique ; mouvements parcellaires non couverts.",
    "Les deux états candidats partagent le même produit de référence, non une identité géométrique historique démontrée.",
]

def inspect_movements(moves, index, lower, upper):
    inter=[];priority=[];missing=[];unresolved=[]
    for row in moves:
        if not lower<row["DATE_EFF"]<=upper:continue
        a,b=row["COM_AV"],row["COM_AP"]
        data={k:row[k] for k in COLS}
        if not a or not b:
            missing.append(data);continue
        if a[:2]==b[:2]:continue
        inter.append(data)
        if a[:2] not in index or b[:2] not in index:
            unresolved.append(data);continue
        if index[a[:2]]!=index[b[:2]]:
            priority.append({**data,"regions_reference":[index[a[:2]],index[b[:2]]]})
    require(not unresolved,"Préfixes non résolus "+str(unresolved))
    return {"lower_exclusive":lower,"upper_inclusive":upper,"inter_prefixes":inter,
            "prioritaires":priority,"extremites_absentes":missing,"non_resolus":unresolved}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mouvements",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca03.regions-g14.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"checks":{}}
    try:
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            rd=csv.DictReader(f);require(set(COLS)<=set(rd.fieldnames or []),"Colonnes COG");moves=list(rd)
        require(len(moves)==13734,"Cardinalité COG")
        matrix,msha=read_pinned(MATRIX_COMMIT,MATRIX_PATH,MATRIX_BLOB)
        regions,rsha=read_pinned(SOURCE_COMMIT,REG_PATH,REG_BLOB)
        deps,dsha=read_pinned(SOURCE_COMMIT,DEP_PATH,DEP_BLOB)
        for fc in (regions,deps):
            prov=fc["provenance"]
            require(prov["cog_au_premier_janvier"]=="2013" and
                    prov["edition_IGN"]=="2013-11-13" and
                    prov["generalisation_m"]==100 and
                    prov["historical_boundary_certified"] is False,"Provenance G14")
        require(matrix["status"]=="HYPOTHESE_DOCUMENTAIRE_NON_VALIDEE","Statut matrice")
        require(len(matrix["rows"])==22,"22 groupes candidats")
        rf={f["properties"]["code"]:f for f in regions["features"]}
        df={f["properties"]["code"]:f for f in deps["features"]}
        require(len(rf)==len(regions["features"])==22,"22 régions G14")
        require(len(df)==len(deps["features"])==96 and set(df)==METRO,"96 départements G14")
        require(collections.Counter(c for row in matrix["rows"] for c in row["codes_2020"])==
                collections.Counter(METRO),"Partition matricielle")
        ix={tuple(sorted(f["properties"]["departements"])):code for code,f in rf.items()}
        require(len(ix)==22,"Compositions G14 distinctes")
        matches={}
        for row in matrix["rows"]:
            key=tuple(sorted(row["codes_2020"]))
            require(key in ix,"Composition divergente "+row["label"])
            code=ix[key]
            require(code not in matches,"Correspondance dupliquée")
            require(set(key)=={c for c,f in df.items() if f["properties"]["code_region_parent"]==code},
                    "Rattachements G14 divergents "+code)
            matches[code]={"label_candidate":row["label"],"label_g14":rf[code]["properties"]["nom"],
                           "codes_departements":list(key),"derived_from":row["derived_from"]}
        require(set(matches)==set(rf),"Correspondance incomplète")
        dg={k:shape(f["geometry"]) for k,f in df.items()}
        rg={k:shape(f["geometry"]) for k,f in rf.items()}
        ref,report["checks"]["departements"]=check_partition(dg)
        _,report["checks"]["regions"]=check_partition(rg,ref)
        for code,m in matches.items():
            require(rg[code].equals(union_all([dg[c] for c in m["codes_departements"]])),
                    "Union G14 divergente "+code)
        report["checks"]["unions_region_departements"]=22
        report["matches"]=matches
        index={c:k for k,m in matches.items() for c in m["codes_departements"]}
        require(index["2A"]==index["2B"],"Corse");index["20"]=index["2A"]
        report["audits"]={}
        for year in ("1984","1991"):
            lower=year+"-12-31"
            x=inspect_movements(moves,index,lower,REF)
            y=inspect_movements(moves,index,lower,"2020-01-01")
            require(not x["prioritaires"],"Mutation prioritaire avant 2013 : "+year)
            require(len(y["prioritaires"])==1 and y["prioritaires"][0]["COM_AV"]=="02344"
                    and y["prioritaires"][0]["COM_AP"]=="51664","Parité Gernicourt "+year)
            report["audits"][year]={"to_2013":x,"to_2020":y}
        provenance={"status":"NON_VALIDE_NON_PUBLIABLE","schema":report["schema"],
                    "historical_boundary_certified":False,"source_geometry_date":REF,
                    "source_edition":"2013-11-13","source_commit":SOURCE_COMMIT,
                    "region_blob":REG_BLOB,"region_sha256":rsha,"department_blob":DEP_BLOB,
                    "department_sha256":dsha,"matrix_commit":MATRIX_COMMIT,"matrix_blob":MATRIX_BLOB,
                    "matrix_sha256":msha,"movements_sha256":MVT_SHA,
                    "source_provenance":regions["provenance"],"limits":LIMITS}
        fs=[]
        for code in sorted(rf):
            # Preserve the exact source coordinate arrays; no new simplification.
            fs.append({"type":"Feature","id":code,"properties":{
                "reference_region_code":code,"reference_region_label":matches[code]["label_g14"],
                "candidate_label":matches[code]["label_candidate"],
                "departements":matches[code]["codes_departements"],
                "geometry_status":"REFERENCE_G14_CANDIDATE_NON_VALIDEE",
                "historical_boundary_certified":False},"geometry":rf[code]["geometry"]})
        product="CA03_3_regions_G14_2013_NON_VALIDE.geojson"
        raw=serial({"type":"FeatureCollection","provenance":provenance,"features":fs})
        require(all(f["geometry"]==rf[f["id"]]["geometry"] for f in json.loads(raw)["features"]),
                "Coordonnées source modifiées")
        (a.output/product).write_bytes(raw)
        sha=hashlib.sha256(raw).hexdigest()
        bindings={"schema":"adlfi.recette.ca03.region-bindings.v1","status":"NON_VALIDE_NON_PUBLIABLE",
                  "product":product,"product_sha256":sha,"historical_boundary_certified":False,
                  "bindings":[{"observation_year":year,"source_acte":act,
                               "geometry_reference_date":REF,"reference_region_code":code,
                               "geometry_status":"REFERENCE_CANDIDATE",
                               "historical_boundary_certified":False}
                              for year,act in (("1984","CA-S38"),("1991","CA-S41")) for code in sorted(rf)]}
        require(len(bindings["bindings"])==44,"44 associations candidates")
        binding_raw=serial(bindings)
        (a.output/"CA03_3_associations_candidates.json").write_bytes(binding_raw)
        report["provenance"]=provenance
        report["products"]={product:{"sha256":sha,"features":22},
                            "CA03_3_associations_candidates.json":{
                                "sha256":hashlib.sha256(binding_raw).hexdigest(),"bindings":44}}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"checks":report["checks"],
            "matches":len(matches),"audits":{year:{k:{"inter_prefixes":len(v["inter_prefixes"]),
                    "prioritaires":v["prioritaires"],"extremites_absentes":len(v["extremites_absentes"])}
                for k,v in values.items()} for year,values in report["audits"].items()},
            "products":report["products"]},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA03_3.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
