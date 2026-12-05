#!/usr/bin/env python3
"""CA06.8B : registre des dossiers de masques et règles de réaffectation.
Ne sélectionne ni ne déplace aucune géométrie.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from projeter_ca02_f05a import ROOT, serial, require
from inventorier_ca02_f05b1 import COLS, MVT_SHA

SOURCES={"1945":"CA-S19","1946":"CA-S22","1957":"CA-S08","1965":"CA-S15"}
PONT={"14507","14513"}

def build(audit):
    require(audit["schema"]=="adlfi.recette.ca06.audit_mutations.v1","Schéma audit")
    require(audit["sources"]["mouvements_sha256"]==MVT_SHA,"Source COG")
    require(audit["lignes_distinctes"]==36 and audit["incidences"]==102,"Périmètre")
    observations={}; dossiers={}; rules={}; count=0
    for row in audit["cases"]:
        evidence={k:row[k] for k in COLS}
        oid="MVT-"+hashlib.sha256(serial(evidence)).hexdigest()[:20]
        require(oid not in observations,"Observation dupliquée")
        observations[oid]=evidence
        old=row["COM_AV"]
        mid="MASK-PONT-FARCY-2018" if old in PONT else "MASK-"+row["DATE_EFF"]+"-"+old+"-"+row["COM_AP"]
        if old in PONT:
            candidate={"layer":"ENTITE_RATTACHEE","code":"50649","parent":"50592","type":"COMD"}
            status="INVENTAIRE_A_CONFIRMER"
            reason="Territoire de Pont-Farcy immédiatement avant transfert 2018, comprenant Pleines-Œuvres."
        elif row["status"]=="NON_RESOLU_ANTERIEUR":
            candidate=None; status="NON_RESOLU"; reason=row["reason"]
        else:
            require(row["status"]=="SELECTION_GEOMETRIQUE_ANTERIEURE_CANDIDATE","Statut")
            candidate=row["selection"]; status="SELECTION_ANTERIEURE_CANDIDATE"; reason=None
        d=dossiers.setdefault(mid,{"id":mid,"selection_candidate":candidate,"status":status,
                                   "reason":reason,"observation_ids":[],"historical_boundary_certified":False})
        require((d["selection_candidate"],d["status"])==(candidate,status),"Dossier divergent")
        d["observation_ids"].append(oid)
        for year,transitions in row["profiles"].items():
            for serie,(target,donor) in transitions.items():
                if target==donor:continue
                count+=1
                require(all(x.startswith(SOURCES[year]+"-"+serie+"-") for x in (target,donor)),"Identifiants ressorts")
                rid="|".join((mid,year,serie))
                rule=rules.setdefault(rid,{"id":rid,"mask_id":mid,"year":year,"serie":serie,
                    "target":target,"donor":donor,"observation_ids":[],"status":"NON_APPLIQUEE"})
                require((rule["target"],rule["donor"])==(target,donor),"Règles incompatibles pour un masque")
                rule["observation_ids"].append(oid)
    require(len(observations)==36 and len(dossiers)==35 and len(rules)==141 and count==142,"Cardinalités")
    require(Counter(d["status"] for d in dossiers.values())=={
        "SELECTION_ANTERIEURE_CANDIDATE":32,"NON_RESOLU":2,"INVENTAIRE_A_CONFIRMER":1},"Statuts")
    require(Counter(r["year"] for r in rules.values())=={"1945":33,"1946":36,"1957":58,"1965":14},"Règles par état")
    pont=dossiers["MASK-PONT-FARCY-2018"]
    require(len(pont["observation_ids"])==2 and {observations[i]["COM_AV"] for i in pont["observation_ids"]}==PONT,"Filiation Pont-Farcy")
    pr=[r for r in rules.values() if r["mask_id"]==pont["id"]]
    require(len(pr)==1 and (pr[0]["year"],pr[0]["serie"],pr[0]["target"],pr[0]["donor"])==
            ("1946","P","CA-S22-P-02","CA-S22-P-04") and len(pr[0]["observation_ids"])==2,"Règle Pont-Farcy")
    require(Counter(i for d in dossiers.values() for i in d["observation_ids"])==Counter(observations.keys()),"Parité observations")
    for d in dossiers.values():d["observation_ids"].sort()
    for r in rules.values():r["observation_ids"].sort()
    return {"schema":"adlfi.recette.ca06.registre_corrections.v1","status":"CANDIDAT_NON_PUBLIABLE",
            "source":audit["sources"],"historical_boundary_certified":False,
            "observations":observations,"dossiers":dossiers,"regles":rules,
            "counts":{"observations":36,"dossiers":35,"incidences_series":142,"regles":141,
                      "regles_par_etat":dict(Counter(r["year"] for r in rules.values())),
                      "regles_par_statut_dossier":dict(Counter(dossiers[r["mask_id"]]["status"] for r in rules.values()))},
            "limits":["Un dossier n'est pas un polygone validé; aucune surface certifiée.",
                      "Aucune règle appliquée; géométrie et disjonction à contrôler avant réaffectation.",
                      "Dommerville et Beauvoir-Rivière non résolus.",
                      "Pont-Farcy : sélection candidate en attente de CA06.8A.",
                      "Transferts parcellaires et frontière 1947 hors périmètre."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    raw=a.audit.read_bytes()
    report=build(json.loads(raw))
    report["audit_sha256"]=hashlib.sha256(raw).hexdigest()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_bytes(serial(report))
    print(json.dumps(report["counts"],ensure_ascii=False,sort_keys=True))

if __name__=="__main__":
    main()
