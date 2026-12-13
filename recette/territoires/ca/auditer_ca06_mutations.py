#!/usr/bin/env python3
"""CA06.7 : audit transversal des mutations sur quatre états candidats.
Diagnostic statique par préfixes, non filiation territoriale ni correction.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, read_pinned, require, serial,
)
from inventorier_ca02_f05b1 import MVT_SHA, COLS, REF
from moteur_ca03_partitions import PROFILES, build_partition
from recette_ca04_fondations import PROFILE
from projeter_ca06_national1946 import build, MODULES
from corriger_ca04_s19 import ATTACHED, AUTONOMOUS
from moteur_ca03_corrections import UNRESOLVED

DATES = {
    "1945": ("1945-12-14","1946-02-01","1945-12-31","1946-02-01"),
    "1946": ("1946-11-19","1946-12-07","1946-12-31","1946-12-07"),
    "1957": ("1957-02-08","1957-03-05","1957-12-31","1957-12-31"),
    "1965": ("1965-01-11","1965-01-21","1965-12-31","1965-12-31"),
}
EXPECTED = {"1945":(32,129),"1946":(34,22),"1957":(29,19),"1965":(7,19)}
NEW = {"14507","14513"}
LIMITS = [
    "Diagnostic par préfixe COG, pas preuve de l'appartenance passée.",
    "Dates de coupure diagnostiques, non dates d'effet.",
    "Deux extrémités renseignées nécessaires au filtre inter-préfixes.",
    "Aucun mouvement inter-préfixes dans les trois départements subdivisés du profil 1946; leurs mutations internes sont traitées dans CA06.4C.",
    "Les cas avec masque antérieur identifié ne sont pas certifiés historiquement; leur application au profil 1946 reste à recetter.",
    "Les transferts parcellaires, notamment Freigné/Candé, et la frontière de 1947 restent à instruire indépendamment.",
    "Les lignes COG sont des observations de mouvement, non des événements indépendants ou des polygones disjoints.",
]
def key(row):
    return tuple(row[c] for c in COLS)

def audit(moves, groups, year, date):
    maps = {}
    for serie, group in groups.items():
        m = {c:k for k,v in group.items() for c in v["codes"]}
        expected = METRO-set(MODULES) if year=="1946" and serie=="P" else METRO
        require(set(m)==expected,"Univers "+year+"/"+serie)
        require(m["2A"]==m["2B"],"Corse divisée")
        m["20"]=m["2A"]
        maps[serie]=m
    inter=0; priority=[]; missing=[]; unresolved=[]
    for row in moves:
        if not date<row["DATE_EFF"]<=REF:continue
        r={c:row[c] for c in COLS}
        a,b=r["COM_AV"],r["COM_AP"]
        if not a or not b:
            missing.append(r);continue
        if a[:2]==b[:2]:continue
        inter+=1
        if any(a[:2] not in m or b[:2] not in m for m in maps.values()):
            unresolved.append(r);continue
        t={s:[m[a[:2]],m[b[:2]]] for s,m in maps.items()}
        if any(v[0]!=v[1] for v in t.values()):
            priority.append({**r,"transitions":t})
    require(not unresolved,"Préfixe ou fraction non résolu "+year)
    require(len({key(r) for r in priority})==len(priority),"Ligne prioritaire dupliquée")
    return {"inter_prefixes":inter,"prioritaires":sorted(priority,key=key),
            "extremites_absentes":sorted(missing,key=key),"non_resolus":unresolved}

def calculate(moves, rows, names):
    # La normalisation supplémentaire est utilisée par le moteur CA-S19.
    n={**names,"Seine-Inférieure":names["Seine-Maritime"]}
    groups={"1945":build_partition(rows,n,PROFILE),
            "1946":build(rows,names)[0],
            "1957":build_partition(rows,n,PROFILES["1957"]),
            "1965":build_partition(rows,n,PROFILES["1965"])}
    result={}; merged={}
    for year,g in groups.items():
        signature,pub,end,cut=DATES[year]
        a=audit(moves,g,year,cut)
        require(a["inter_prefixes"]==912 and
                (len(a["prioritaires"]),len(a["extremites_absentes"]))==EXPECTED[year],"Parité "+year)
        sensitivity={}
        for label,date in (("signature",signature),("publication",pub),("fin_annee",end)):
            alt=audit(moves,g,year,date)
            require(alt["prioritaires"]==a["prioritaires"],"Sensibilité "+year+"/"+label)
            sensitivity[label]={"date":date,"prioritaires_identiques":True,
                                "extremites_absentes":len(alt["extremites_absentes"])}
        result[year]={**a,"date_diagnostic":cut,"sensibilite":sensitivity}
        for r in a["prioritaires"]:
            k=key(r)
            if k not in merged:merged[k]={**{c:r[c] for c in COLS},"profiles":{}}
            merged[k]["profiles"][year]=r["transitions"]
    cases=[merged[k] for k in sorted(merged)]
    require(len(cases)==36 and sum(len(r["profiles"]) for r in cases)==102,"Union des lignes")
    require({r["COM_AV"] for r in cases if set(r["profiles"])=={"1946"}}==NEW,"Nouveaux cas 1946")
    for r in cases:
        old,new=r["COM_AV"],r["COM_AP"]
        if old in UNRESOLVED:
            r["status"]="NON_RESOLU_ANTERIEUR"
            r["reason"]=UNRESOLVED[old]
        elif old in NEW:
            r["status"]="NOUVEAU_A_INVENTORIER"
            r["operation_candidate"]="PONT_FARCY_2018"
        elif old in ATTACHED or (r["MOD"]=="41" and new in AUTONOMOUS):
            r["status"]="SELECTION_GEOMETRIQUE_ANTERIEURE_CANDIDATE"
            if old in ATTACHED:
                code,parent,kind=ATTACHED[old]
                r["selection"]={"layer":"ENTITE_RATTACHEE","code":code,"parent":parent,"type":kind}
            else:r["selection"]={"layer":"COMMUNE","code":new}
        else:raise ValueError("Cas sans qualification "+old)
    statuses=Counter(r["status"] for r in cases)
    require(statuses=={"SELECTION_GEOMETRIQUE_ANTERIEURE_CANDIDATE":32,
                       "NON_RESOLU_ANTERIEUR":2,"NOUVEAU_A_INVENTORIER":2},"Statuts")
    border={y:[r for r in a["extremites_absentes"] if r["DATE_EFF"]=="1947-09-17"
              and r["COM_AP"] in {"06162","06163"}] for y,a in result.items()}
    require({y:len(v) for y,v in border.items()}=={"1945":2,"1946":2,"1957":0,"1965":0},"Frontière")
    return {"schema":"adlfi.recette.ca06.audit_mutations.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "limits":LIMITS,"profiles":result,"cases":cases,"counts":dict(statuses),
            "frontiere_1947":border,"incidences":102,"lignes_distinctes":36}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mouvements",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    raw=a.mouvements.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==MVT_SHA,"Empreinte COG")
    with a.mouvements.open(encoding="utf-8-sig",newline="") as f:moves=list(csv.DictReader(f))
    require(len(moves)==13734,"Effectif COG")
    src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
    rows,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
    names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
    report=calculate(moves,rows,names)
    report["sources"]={"corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,"corpus_sha256":rsha,
                       "departements_sha256":ssha,"mouvements_sha256":MVT_SHA}
    a.output.mkdir(parents=True)
    (a.output/"rapport_CA06_7.json").write_bytes(serial(report))
    with (a.output/"mouvements_prioritaires.csv").open("w",encoding="utf-8",newline="") as f:
        wr=csv.writer(f)
        wr.writerow([*COLS,"status","profiles","transitions"])
        for r in report["cases"]:
            wr.writerow([*[r[c] for c in COLS],r["status"],";".join(r["profiles"]),
                         json.dumps(r["profiles"],ensure_ascii=False,sort_keys=True)])
    print(json.dumps({"counts":report["counts"],"lignes_distinctes":36,"incidences":102,
                      "prioritaires":{y:len(a["prioritaires"]) for y,a in report["profiles"].items()}},ensure_ascii=False))

if __name__=="__main__":
    main()
