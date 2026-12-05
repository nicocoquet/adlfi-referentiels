#!/usr/bin/env python3
"""CA04.2A : inventaire ciblé des deux nouveaux masques CA-S19.
Aucune réaffectation, aucune correction de frontière nationale.
"""
import argparse
import csv
import json
from pathlib import Path
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, ARCHIVE_SHA, read_pinned, require, serial,
)
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from moteur_ca03_partitions import build_partition, audit, inventory
from recette_ca04_fondations import PROFILE

EXPECTED={
    "49144":{"after":"44225","parent":"44180","date":"2018-01-01","type":"COMD"},
    "44060":{"after":"49382","parent":"49160","date":"2015-12-31","type":"COMD"},
}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--mouvements",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.inventaire.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"mouvements_sha256":MVT_SHA,
            "archive_sha256":ARCHIVE_SHA,"source_commit":SOURCE_COMMIT,
            "corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,
            "limits":["Identité et inclusion des masques à contrôler avant réaffectation.",
                      "Freigné : arrêté 18/09/2017, portion de 25 ha 97 a 62 ca rattachée à Candé, déjà dans le Maine-et-Loire.",
                      "Aucune continuité historique déduite des codes propres.",
                      "Emprise nationale 1947, modifications parcellaires et cas non résolus hors traitement."]}
    try:
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            rd=csv.DictReader(f);require(set(COLS)<=set(rd.fieldnames or []),"Colonnes COG");moves=list(rd)
        require(len(moves)==13734,"Cardinalité COG")
        src,_=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,_=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        names["Seine-Inférieure"]=names["Seine-Maritime"]
        groups=build_partition(corpus,names,PROFILE)
        cases=[c for c in audit(moves,groups,PROFILE)["prioritaires"] if c["COM_AV"] in EXPECTED]
        require(len(cases)==2 and {c["COM_AV"] for c in cases}==set(EXPECTED),"Deux cas nouveaux")
        for c in cases:
            e=EXPECTED[c["COM_AV"]]
            require(c["MOD"]=="41" and c["COM_AP"]==e["after"] and c["DATE_EFF"]==e["date"],"Événement COG")
            require(c["transitions"]["P"][0]==c["transitions"]["P"][1] and
                    c["transitions"]["H"][0]!=c["transitions"]["H"][1],"Incidence H seulement")
        result=inventory(a.archive,moves,cases)
        report["inventory"]=result
        report["candidates"]=[]
        for item in result["review"]:
            c=item["case"];e=EXPECTED[c["COM_AV"]]
            matches=[m for m in item["candidates"] if m["layer"]=="ENTITE_RATTACHEE"
                     and str(m["attributes"].get("INSEE_COM"))==e["after"]]
            require(len(matches)<=1,"Code propre non unique")
            if matches:
                m=matches[0]
                status=("CANDIDAT_IDENTIFIE" if m["attributes"].get("INSEE_RATT")==e["parent"]
                        and m["attributes"].get("TYPE")==e["type"]
                        and m["geometry_diagnostic"].get("valid") is True
                        and m["geometry_diagnostic"].get("empty") is False
                        else "CANDIDAT_A_INSTRUIRE")
            else:status="CONTOUR_PROPRE_NON_RETROUVE"
            report["candidates"].append({"case":c,"expected":e,"matches":matches,"status":status})
        report["status"]="INVENTAIRE_ACHEVE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"candidates":report["candidates"]},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA04_2A.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
