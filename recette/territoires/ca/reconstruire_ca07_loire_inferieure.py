#!/usr/bin/env python3
"""CA07.4B : emprise candidate de la Loire-Inférieure avant les transferts 2015–2018.
Réemploi des sélections CA04.2B et du même fond IGN natif. Aucun découpage fluvial.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shapely
from shapely import union_all
from shapely.geometry import mapping, shape
from shapely.ops import transform
from pyproj import Transformer
from projeter_ca02_f05a import ROOT, ARCHIVE_SHA, require, serial, check_partition
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from moteur_ca03_partitions import clean
from moteur_ca03_corrections import read_layers
from corriger_ca04_s19 import ATTACHED, selection

EXPECTED={
    "44060":("2015-12-31","49382","44","49"),
    "49144":("2018-01-01","44225","49","44"),
}
LIMITS=[
    "Projection IGN 2020 sur emprise candidate historique; aucune limite de 1942 certifiée.",
    "COG à partir de 1943; les mutations éventuelles en 1942 restent non documentées.",
    "Les deux sélections géométriques antérieures sont rejouées sur l'archive native épinglée.",
    "Freigné/Candé: cession parcellaire en 2017 alors que les deux communes étaient en Maine-et-Loire; aucune seconde correction.",
    "La date COG du Fresne est 2015-12-31; la notice de modification INSEE indique 2016-01-01. Ne pas inférer de date d'effet archéologique.",
    "Transferts parcellaires anciens non exhaustivement recensés. Six paires COG 2018 internes au 44 diagnostiquées séparément.",
    "Aucune séparation nord/sud, correction nationale, généralisation, réparation ou accrochage.",
]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","mouvements","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    require(digest(a.archive)==ARCHIVE_SHA and digest(a.mouvements)==MVT_SHA,"Empreintes")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca07.loire.emprise.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,
            "archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,"checks":{},"products":{}}
    try:
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:moves=list(csv.DictReader(f))
        require(len(moves)==13734,"Effectif COG")
        rows=[{k:r[k] for k in COLS} for r in moves if "1943-01-01"<=r["DATE_EFF"]<="2020-01-01"
             and r["COM_AV"] and r["COM_AP"] and
             (r["COM_AV"][:2]=="44")!=(r["COM_AP"][:2]=="44")]
        require(len(rows)==2 and {r["COM_AV"] for r in rows}==set(EXPECTED),"Deux changements interdépartementaux")
        for r in rows:
            c=r["COM_AV"];d,n,old,new=EXPECTED[c]
            require((r["DATE_EFF"],r["COM_AP"],c[:2],r["COM_AP"][:2])==(d,n,old,new)
                    and r["MOD"]=="41" and r["TYPECOM_AV"]==r["TYPECOM_AP"]=="COM","Mutation "+c)
        require(ATTACHED["44060"]==("49382","49160","COMD") and
                ATTACHED["49144"]==("44225","44180","COMD"),"Sélections antérieures")
        with TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,{"49160","44180"},{"49382","44225"},Path(t))
        ds={k:g for k,(g,_) in layers["DEPARTEMENT"].items()}
        ref,report["checks"]["native"]=check_partition(ds)
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        masks={};details={}
        for r in rows:masks[r["COM_AV"]],details[r["COM_AV"]]=selection(r,layers,ds,project)
        f=masks["44060"];g=masks["49144"]
        require(f.intersection(g).area==0 and ds["49"].covers(f) and ds["44"].covers(g),"Masques")
        old44=clean(union_all([ds["44"].difference(g),f]))
        old49=clean(union_all([ds["49"].difference(f),g]))
        _,report["checks"]["two_departments"]=check_partition({"44":old44,"49":old49},union_all([ds["44"],ds["49"]]))
        check_partition({**ds,"44":old44,"49":old49},ref)
        require(old44.covers(f) and old49.covers(g) and old44.intersection(g).area==0 and
                old49.intersection(f).area==0,"Affectations inverses")
        report["mouvements"]=rows
        report["masks"]=details
        report["surfaces_reference_m2"]={k:{"avant":transform(project,ds[k]).area,"apres":transform(project,h).area}
                                         for k,h in (("44",old44),("49",old49))}
        prov={"schema":report["schema"],"status":"CANDIDAT_NON_PUBLIABLE","historical_boundary_certified":False,
              "archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,"geometry_reference_date":"2020-01-01",
              "limits":LIMITS}
        for name,gs in (("CA07-4B-Loire-Inferieure-Maine-et-Loire-CANDIDAT.geojson",{"44":old44,"49":old49}),
                        ("CA07-4B-masques-communes-CANDIDATS.geojson",masks)):
            features=[]
            for k,h in sorted(gs.items()):
                geom=mapping(h)
                require(shape(json.loads(json.dumps(geom))).equals(h),"Sérialisation "+k)
                features.append({"type":"Feature","id":k,"geometry":geom,"properties":{
                    "code":k,"historical_boundary_certified":False,"status":"CANDIDAT_NON_PUBLIABLE"}})
            raw=serial({"type":"FeatureCollection","provenance":prov,"features":features})
            (a.output/name).write_bytes(raw)
            report["products"][name]={"features":len(features),"sha256":hashlib.sha256(raw).hexdigest()}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA07_4B.json").write_bytes(serial(report))
        print(json.dumps({k:v for k,v in report.items() if k!="inventory"},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
