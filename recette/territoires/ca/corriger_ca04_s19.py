#!/usr/bin/env python3
"""CA04.2B : réaffectations internes CA-S19 sur IGN natif 2020.

Réemploi du moteur CA03.2, avec séries indépendantes. Les opérations ne
reconstruisent pas l'emprise nationale antérieure au traité de 1947.
"""
import argparse
import collections
import csv
import hashlib
import itertools
import json
from pathlib import Path
import tempfile
from pyproj import Transformer
import shapely
from shapely import union_all
from shapely.geometry import shape, mapping
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, ARCHIVE_SHA, read_pinned, require, serial, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, PKG, COLS, REF, digest, norm
from moteur_ca03_partitions import build_partition, audit, clean
from moteur_ca03_corrections import read_layers, ATTACHED as PRIOR_ATTACHED, AUTONOMOUS, project_area
from recette_ca04_fondations import PROFILE

ATTACHED={**PRIOR_ATTACHED,"44060":("49382","49160","COMD"),"49144":("44225","44180","COMD")}
UNRESOLVED={"28131":"Dommerville : EN_ATTENTE_ARCHIVES ; masque cadastral 950 non intégré."}
EXPECTED={"1945-1946":{"masks":31,"unresolved":{"28131"}}}
LIMITS=[
    "Projection CA-S19 (arrêté 14/12/1945, publication 01/02/1946), transcription candidate.",
    "Réaffectations expérimentales de contours contemporains, non limites historiques attestées.",
    "Date diagnostique à la publication, sans date d'effet déduite.",
    "Séries indépendantes, aucune hypothèse de raffinement.",
    "Emprise nationale IGN 2020 conservée ; traité 1947 non traité.",
    "Dommerville et modifications parcellaires non résolues.",
    "Freigné : portion cédée à Candé en 2017 déjà côté Maine-et-Loire, non réaffectée.",
    "Aucune réparation, simplification ou accrochage implicite.",
]

def selection(case, layers, ds, project):
    old,new=case["COM_AV"],case["COM_AP"]
    if old in ATTACHED:
        code,parent,kind=ATTACHED[old]
        g,attrs=layers["ENTITE_RATTACHEE"][code]
        require(attrs["TYPE"]==kind and attrs["INSEE_RATT"]==parent,"Statut/parent "+code)
        parent_g,parent_attrs=layers["COMMUNE"][parent]
        require(parent_g.covers(g),"Entité non incluse dans parent "+code)
        dept=str(parent_attrs["INSEE_DEP"])
        layer="ENTITE_RATTACHEE"
    else:
        code=new;parent=None
        require(case["MOD"]=="41" and code in AUTONOMOUS,"Mutation non prévue "+old)
        g,attrs=layers["COMMUNE"][code]
        require(attrs["TYPE"]=="COM","Statut communal "+code)
        dept=str(attrs["INSEE_DEP"]);layer="COMMUNE"
    require(norm(attrs["NOM_COM"])==norm(case["LIBELLE_AV"]),"Libellé "+code)
    require(dept==new[:2] and ds[dept].covers(g),"Masque hors département source "+code)
    details={"old":old,"new":new,"date_cog":case["DATE_EFF"],"label":case["LIBELLE_AV"],
             "layer":layer,"own_code":code,"parent_code":parent,"id_ign":attrs["ID"],
             "source_department":dept,"surface_reference_m2":project_area(g,project),
             "status":"MASQUE_CONTEMPORAIN_CANDIDAT_NON_CERTIFIE"}
    return g,details

def run_profile(year,groups,cases,ds,reference,masks,details,project,provenance,output):
    result={"checks":{},"products":{},"masks":[],"unresolved":[]}
    seen=set()
    for c in cases:
        key=(c["DATE_EFF"],c["COM_AV"],c["COM_AP"],c["MOD"])
        require(key not in seen,"Mutation dupliquée")
        seen.add(key)
        if c["COM_AV"] in UNRESOLVED:
            result["unresolved"].append({"case":c,"reason":UNRESOLVED[c["COM_AV"]]})
        else:
            require(key in masks,"Masque manquant")
            result["masks"].append({**details[key],"transitions":c["transitions"],"key":list(key)})
    require(len(result["masks"])==EXPECTED[year]["masks"],"Effectif masques "+year)
    require({x["case"]["COM_AV"] for x in result["unresolved"]}==EXPECTED[year]["unresolved"],
            "Ensemble non résolu "+year)
    for d,e in itertools.combinations(result["masks"],2):
        require(masks[tuple(d["key"])].intersection(masks[tuple(e["key"])]).area==0,
                "Recouvrement entre masques "+year)
    result["total_mask_area_m2"]=sum(d["surface_reference_m2"] for d in result["masks"])
    before_all={};after_all={}
    for serie,group in groups.items():
        baseline={k:clean(union_all([ds[c] for c in v["codes"]])) for k,v in group.items()}
        _,result["checks"][serie+"_before"]=check_partition(baseline,reference)
        before_all[serie]=baseline
        incoming=collections.defaultdict(list);outgoing=collections.defaultdict(list)
        applied=[]
        for d in result["masks"]:
            target,donor=d["transitions"][serie]
            if target==donor:continue
            g=masks[tuple(d["key"])]
            require(baseline[donor].covers(g),"Masque hors ressort donneur "+d["old"])
            incoming[target].append(g);outgoing[donor].append(g)
            applied.append(d["old"])
        after={}
        for k,g in baseline.items():
            remainder=g.difference(union_all(outgoing[k])) if outgoing[k] else g
            after[k]=clean(union_all([remainder,*incoming[k]])) if incoming[k] else clean(remainder)
        _,result["checks"][serie+"_after"]=check_partition(after,reference)
        after_all[serie]=after
        changes=[{"id":k,"label":group[k]["label"],
                  "gain_m2":project_area(g.difference(baseline[k]),project),
                  "loss_m2":project_area(baseline[k].difference(g),project),
                  "changed":not g.equals(baseline[k])} for k,g in after.items()]
        result["products"][serie]={"changes":changes,"applied":applied}
        for stage,geoms in (("avant",baseline),("apres",after)):
            fs=[]
            for k,g in geoms.items():
                geom=mapping(g)
                require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation "+k)
                fs.append({"type":"Feature","id":k,"properties":{
                    "observation_id":k,"serie":serie,"label":group[k]["label"],"stage":stage,
                    "composition_source":group[k]["composition_source"],"observation_source":"CA-S19","observation_year":year,
                    "geometry_edition":"2020-11-20","historical_boundary_certified":False,
                    "geometry_status":"EXPERIMENTAL_NON_VALIDE","corrections_communales_candidates":stage=="apres"},
                    "geometry":geom})
            name=f"CA04_2B_{year}_{serie}_{stage}_NON_VALIDE.geojson"
            raw=serial({"type":"FeatureCollection","provenance":{**provenance,"profile":PROFILE},"features":fs})
            (output/name).write_bytes(raw)
            result["products"][serie][stage]={"file":name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
    # Independent P/H partitions: only the national reference is shared.
    for serie in groups:
        for d in result["masks"]:
            target,donor=d["transitions"][serie]
            g=masks[tuple(d["key"])]
            require(after_all[serie][target].covers(g),"Masque absent du bénéficiaire "+d["old"])
            if target!=donor:
                require(after_all[serie][donor].intersection(g).area==0,"Masque conservé chez donneur "+d["old"])
        affected={k for d in result["masks"] if d["transitions"][serie][0]!=d["transitions"][serie][1] for k in d["transitions"][serie]}
        require({k for k,g in after_all[serie].items() if not g.equals(before_all[serie][k])}==affected,
                "Ressorts modifiés inattendus "+serie)
    result["checks"]["independent_partitions"]=True
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--mouvements",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.corrections.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"profiles":{}}
    try:
        require(a.archive.name==PKG and digest(a.archive)==ARCHIVE_SHA,"Archive IGN")
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);require(set(COLS)<=set(reader.fieldnames or []),"Colonnes COG");moves=list(reader)
        require(len(moves)==13734,"Cardinalité COG")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        require(len(names)==96,"Libellés source")
        names["Seine-Inférieure"]=names["Seine-Maritime"]
        partitions={"1945-1946":build_partition(corpus,names,PROFILE)}
        audits={"1945-1946":audit(moves,partitions["1945-1946"],PROFILE)}
        cases={}
        for audit_result in audits.values():
            for c in audit_result["prioritaires"]:
                key=(c["DATE_EFF"],c["COM_AV"],c["COM_AP"],c["MOD"])
                if c["COM_AV"] not in UNRESOLVED:cases[key]=c
        require(len(cases)==31,"31 masques uniques attendus")
        attached_cases=[c for c in cases.values() if c["COM_AV"] in ATTACHED]
        commune_codes={c["COM_AP"] for c in cases.values() if c["COM_AV"] not in ATTACHED}|{ATTACHED[c["COM_AV"]][1] for c in attached_cases}
        entity_codes={ATTACHED[c["COM_AV"]][0] for c in attached_cases}
        with tempfile.TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,commune_codes,entity_codes,Path(t))
        ds={c:g for c,(g,_) in layers["DEPARTEMENT"].items()}
        reference,report["source_check"]=check_partition(ds)
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        masks={};details={}
        for key,c in sorted(cases.items()):
            masks[key],details[key]=selection(c,layers,ds,project)
        provenance={"schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE",
                    "source_archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,
                    "source_commit":SOURCE_COMMIT,"source_git_blob":SOURCE_BLOB,"source_sha256":ssha,
                    "corpus_commit":CORPUS_COMMIT,"corpus_git_blob":CORPUS_BLOB,"corpus_sha256":rsha,
                    "geometry_edition":"2020-11-20","geometry_reference_date":REF,
                    "historical_boundary_certified":False,"limits":LIMITS,
                    "shapely":shapely.__version__,"geos":shapely.geos_version_string}
        report["provenance"]=provenance
        report["unique_mask_count"]=len(masks)
        for year in partitions:
            report["profiles"][year]=run_profile(year,partitions[year],audits[year]["prioritaires"],ds,
                                                reference,masks,details,project,provenance,a.output)
        report["status"]="EXPERIMENTATION_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"unique_mask_count":len(masks),
                          "profiles":report["profiles"]},
                         ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA04_2B.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
