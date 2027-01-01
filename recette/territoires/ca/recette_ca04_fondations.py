#!/usr/bin/env python3
"""CA04.1 : diagnostic des compositions fondatrices et projection de CA-S19.

CA-S19 (acte 14/12/1945, publication 01/02/1946) est une partition
documentaire candidate. Les séries P/H ne sont pas supposées emboîtées.
Aucune réaffectation ni reconstruction de la frontière nationale de 1946.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re

import shapely
from shapely import union_all
from shapely.geometry import shape, mapping
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, DROM, ALIASES, ARCHIVE_SHA, read_pinned, require, serial,
    check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from moteur_ca03_partitions import build_partition, audit, clean

PROFILE={"source":"CA-S19","acte":"1945-12-14","publication":"1946-02-01",
         "diagnostic_date":"1946-02-01","counts":{"P":7,"H":18},"expected_priority":32}
LIMITS=[
    "Audit de la transcription candidate du corpus, non nouvelle collation du fac-similé.",
    "Date diagnostique choisie à la publication, sans déduire une date d'effet.",
    "Fond IGN 2020 généralisé 100 m, y compris les territoires rattachés après 1946.",
    "Projection sur emprise contemporaine exclusivement, pas couverture historique de 1946.",
    "Séries indépendantes : ne pas imposer un raffinement H vers P.",
    "Aucune mutation ni correction parcellaire appliquée ; préfixes COG = indices.",
    "CA-S33/34 et CA-S22 : clauses non résolues, aucune géométrie générée pour ces états.",
]
ALIASES_FOUNDING={**ALIASES,"Seine-Inférieure":"Seine-Maritime"}

def inspect(rows, universe):
    whole=collections.defaultdict(list); partial=[]; complex_clauses=[]
    for row in rows:
        # Keep the entire source expression alongside the parsed tokens.
        # The Valence qualification belongs to the Drôme fragment.
        source=row["composition_source"]
        tokens=re.split(r";|,\s+",source.replace(", formant l'arrondissement de Valence",
                                                   " formant l'arrondissement de Valence"))
        for raw in tokens:
            token=raw.strip()
            if token=="Aisne et Ardennes":
                for n in ("Aisne","Ardennes"):whole[n].append(row["id"])
                continue
            # Explicit whole department within a compound directional clause.
            if token.startswith("Gard et départements") or token.startswith("Corse et départements"):
                n=token.split(" et ",1)[0];whole[n].append(row["id"])
                complex_clauses.append({"id":row["id"],"clause":token});continue
            n=ALIASES_FOUNDING.get(token,token)
            if n in universe:whole[n].append(row["id"])
            elif token.startswith(("partie de ","partie des ","Rhône (","Loire-Inférieure au ")):
                partial.append({"id":row["id"],"clause":token})
            else:complex_clauses.append({"id":row["id"],"clause":token})
    return {"observations":len(rows),"whole_count":len(whole),"whole":dict(whole),
            "duplicates":{n:v for n,v in whole.items() if len(v)>1},
            "not_explicit_whole":sorted(universe-set(whole)),
            "partial_clauses":partial,"complex_clauses":complex_clauses,
            "source_rows":[{"id":r["id"],"label":r["label"],"composition_source":r["composition_source"]} for r in rows]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mouvements",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.fondations.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"checks":{},"products":{}}
    try:
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            rd=csv.DictReader(f);require(set(COLS)<=set(rd.fieldnames or []),"Colonnes COG");moves=list(rd)
        require(len(moves)==13734,"Cardinalité COG")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        universe={ALIASES_FOUNDING.get(n,n) for r in corpus if r["source_id"]=="CA-S08" and r["serie"]=="P"
                  for n in r["composition_source"].split(", ")}
        require(len(universe)==90,"Univers comparatif 1957")
        report["documentary_audit"]={}
        for source in ("CA-S33","CA-S19","CA-S22"):
            report["documentary_audit"][source]={s:inspect([r for r in corpus if r["source_id"]==source and r["serie"]==s],universe)
                                                for s in ("P","H")}
        base=[r for r in corpus if r["source_id"]=="CA-S33" and r["serie"]=="H"]
        mods={r["label"]:r for r in corpus if r["source_id"]=="CA-S34"}
        require(set(mods)=={"1","4"},"Deux modifications historiques")
        report["documentary_audit"]["CA-S33+CA-S34"]={"H":inspect([mods.get(r["label"],r) for r in base],universe)}
        q=report["documentary_audit"]
        for s in ("P","H"):
            require(q["CA-S19"][s]["whole_count"]==90 and not q["CA-S19"][s]["duplicates"]
                    and not q["CA-S19"][s]["partial_clauses"] and not q["CA-S19"][s]["complex_clauses"],
                    "CA-S19 intégralité "+s)
        require(q["CA-S22"]["P"]["not_explicit_whole"]==["Corrèze","Drôme","Hautes-Alpes","Landes"],
                "Diagnostic CA-S22 P")
        require(set(q["CA-S22"]["H"]["duplicates"])=={"Nièvre"},"Diagnostic CA-S22 H")
        require(len(q["CA-S22"]["P"]["partial_clauses"])==6,"Six clauses partielles")
        prov=src["provenance"]
        require(prov["archive_sha256"]==ARCHIVE_SHA and prov["generalisation_m"]==100
                and prov["edition_IGN"]=="2020-11-20","Provenance IGN")
        features={f["properties"]["code"]:f for f in src["features"]}
        require(len(features)==len(src["features"])==101 and set(features)==METRO|DROM,"101 départements")
        names={features[c]["properties"]["nom"]:c for c in METRO}
        # Explicit historical spelling alias missing from the later profiles.
        names["Seine-Inférieure"]=names["Seine-Maritime"]
        groups=build_partition(corpus,names,PROFILE)
        report["groups"]=groups
        result=audit(moves,groups,PROFILE)
        require(result["inter_prefixes"]==912 and len(result["extremites_absentes"])==129,
                "Parité audit CA-S19")
        report["audit"]=result
        # Sensitivity to the diagnostic date only, not a legal chronology.
        alternative=audit(moves,groups,{**PROFILE,"diagnostic_date":"1945-12-31"})
        require(alternative["prioritaires"]==result["prioritaires"],"Sensibilité date diagnostique")
        report["diagnostic_date_sensitivity"]={"comparison":"1945-12-31","priority_rows_equal":True}
        border=[r for r in result["extremites_absentes"] if r["COM_AP"] in {"06162","06163"} and r["DATE_EFF"]=="1947-09-17"]
        require(len(border)==2,"Deux lignes frontière 1947")
        report["border_candidates_1947"]=border
        p_index={c:k for k,v in groups["P"].items() for c in v["codes"]}
        report["historical_groups_crossing_P"]={h:sorted({p_index[c] for c in v["codes"]}) for h,v in groups["H"].items()
                                              if len({p_index[c] for c in v["codes"]})>1}
        require(len(report["historical_groups_crossing_P"])==8,"Huit ressorts H non emboîtés")
        ds={c:shape(features[c]["geometry"]) for c in sorted(METRO)}
        ref,report["checks"]["source"]=check_partition(ds)
        provenance={"schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE",
                    "profile":PROFILE,"source_commit":SOURCE_COMMIT,"source_blob":SOURCE_BLOB,
                    "source_sha256":ssha,"corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,
                    "corpus_sha256":rsha,"mouvements_sha256":MVT_SHA,"source_provenance":prov,
                    "geometry_reference_date":"2020-01-01","historical_boundary_certified":False,"limits":LIMITS}
        for s,group in groups.items():
            gs={k:clean(union_all([ds[c] for c in v["codes"]])) for k,v in group.items()}
            _,report["checks"][s]=check_partition(gs,ref)
            fs=[]
            for k,g in gs.items():
                geom=mapping(g)
                require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation")
                fs.append({"type":"Feature","id":k,"properties":{"observation_id":k,"serie":s,
                            "label":group[k]["label"],"composition_source":group[k]["composition_source"],
                            "geometry_status":"PROJECTION_CANDIDATE_NON_VALIDEE",
                            "historical_boundary_certified":False,"corrections_appliquees":False},
                            "geometry":geom})
            name=f"CA04_1_CA-S19_{s}_projection_IGN2020_NON_VALIDE.geojson"
            raw=serial({"type":"FeatureCollection","provenance":provenance,"features":fs})
            (a.output/name).write_bytes(raw)
            report["products"][name]={"sha256":hashlib.sha256(raw).hexdigest(),"features":len(fs)}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"checks":report["checks"],
            "priority_count":len(result["prioritaires"]),"border_candidates":border,
            "historical_groups_crossing_P":report["historical_groups_crossing_P"],
            "products":report["products"]},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA04_1.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
