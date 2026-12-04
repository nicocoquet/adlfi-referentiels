#!/usr/bin/env python3
"""CA06.9A — inventaire des échanges parcellaires du COG historique 2018.

Extraction conservatoire des modalités 600/610/620/630. Aucune
orientation donneur/receveur ni réaffectation géographique n'est inférée.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile
import shapefile
from projeter_ca02_f05a import ROOT, require, serial

SOURCE="https://www.insee.fr/fr/statistiques/fichier/3363419/historiq2018-dbf.zip"
DOCUMENTATION="https://www.insee.fr/fr/information/3363419"
MODALITES="https://www.insee.fr/fr/information/2668350"
MODS={"600","610","620","630"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    raw=a.archive.read_bytes()
    report={"schema":"adlfi.recette.ca06.parcelles.cog2018.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "source":SOURCE,"documentation":DOCUMENTATION,"modalites":MODALITES,
            "archive_sha256":hashlib.sha256(raw).hexdigest(),
            "archive_bytes":len(raw),"historical_boundary_certified":False,
            "limits":["Acquisition initiale: empreinte observée, non encore épinglée.",
                      "Le COG 2018 annonce le recensement des échanges à partir de 1994, non exhaustif pour certains échanges.",
                      "Les descriptions de MOD et COMECH/SUECH doivent être confrontées aux observations et aux actes avant d'orienter les transferts.",
                      "Un code de département ou une commune ne constitue pas un contour.",
                      "Les mouvements avant 1994 et après le millésime 2018 nécessitent d'autres sources.",
                      "Aucune correction appliquée."]}
    try:
        with ZipFile(io.BytesIO(raw)) as z:
            report["archive_members"]=z.namelist()
            members=[i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(".dbf")]
            require(len(members)==1,"DBF non unique")
            require(members[0].file_size<100_000_000,"DBF trop volumineux")
            dbf=z.read(members[0])
        report["dbf_sha256"]=hashlib.sha256(dbf).hexdigest()
        # DBase: conserver les champs tels que lus, y compris les blancs.
        # L'encodage historique est à confirmer avant l'exploitation des libellés.
        with shapefile.Reader(dbf=io.BytesIO(dbf),encoding="cp1252") as rd:
            report["dbf_fields"]=[list(f) for f in rd.fields[1:]]
            fields=[f[0] for f in rd.fields[1:]]
            require({"DEP","COM","MOD","COMECH","SUECH","POPECH"}<=set(fields),"Schéma historique inattendu")
            counts=Counter(); selected=[]
            for rec in rd.iterRecords():
                r=rec.as_dict()
                mod=str(r["MOD"]).strip()
                counts[mod]+=1
                if mod not in MODS:continue
                dep=str(r["DEP"]).strip()
                com=str(r["COM"]).strip()
                other=str(r["COMECH"]).strip()
                own=dep+com.zfill(3)
                # DEP est stocké sur trois caractères, mais les codes
                # métropolitains historiques sont sur deux.
                if len(dep)==3 and dep.startswith("0"):own=dep[1:]+com.zfill(3)
                own_dep=own[:-3] if len(own)==5 else None
                other_dep=other[:-3] if len(other)==5 else None
                selected.append({**r,"code_derive_candidat":own,
                                 "departement_autre_candidat":other_dep,
                                 "relation_prefixes":("DIFFERENTS" if own_dep!=other_dep else "IDENTIQUES")
                                    if own_dep and other_dep else "NON_RESOLU"})
        report["all_mod_counts"]=dict(counts)
        report["selected_mod_counts"]=dict(Counter(str(r["MOD"]).strip() for r in selected))
        report["selected_count"]=len(selected)
        require(selected,"Aucune observation parcellaire")
        report["prefix_counts"]=dict(Counter(r["relation_prefixes"] for r in selected))
        report["encoding_candidate"]="cp1252"
        report["code_comparison"]="Diagnostic lexical uniquement; aucune normalisation historique validée."
        for name,rows in (("observations_parcellaires.csv",selected),
                          ("prefixes_differents_CANDIDATS.csv",[r for r in selected if r["relation_prefixes"]=="DIFFERENTS"])):
            with (a.output/name).open("w",encoding="utf-8",newline="") as f:
                w=csv.DictWriter(f,fieldnames=[*fields,"code_derive_candidat","departement_autre_candidat","relation_prefixes"])
                w.writeheader();w.writerows(rows)
        report["status"]="INVENTAIRE_ACHEVE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA06_9A.json").write_bytes(serial(report))
        print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
