#!/usr/bin/env python3
"""Export direct, sans ressaisie, des 21 tables JSON CA v0.3 vers XLSX.
Dépendance : artifact_tool dans l'environnement Python d'exécution.
Usage : python exporter_xlsx.py --output /chemin/CA_v0-3_maitre_CANDIDAT.xlsx
Aucun import de retour éditorial ni changement de données.
"""
import argparse
import json
from pathlib import Path
from artifact_tool import Workbook, SpreadsheetFile

TABLES = [
 ("sources","Sources",46), ("actes","Actes",38),
 ("personnes_signataires","Signataires",58), ("signatures","Signatures",122),
 ("institutions_designations","Institutions",25), ("emetteurs","Émetteurs",52),
 ("qualites_signataires","Qualités",50), ("facsimiles","Fac-similés",40),
 ("liens_facsimiles","Liens fac-similés",52), ("ressorts","Ressorts",197),
 ("fonctions","Fonctions",345), ("rattachements_transitoires","Rattachements transitoires",3),
 ("comparaison_regions_1965","Comparaison 1960-1965",21),
 ("attributions_directeurs","Attributions directeurs",15),
 ("evenements","Événements",57), ("relations_actes","Relations actes",61),
 ("divergences","Divergences",14), ("lacunes","Lacunes",21),
 ("corrections_editoriales","Corrections éditoriales",12),
 ("recette_lacunes","Recette lacunes",13),
 ("observations_collation","Observations collation",7),
]
EDIT = {"personnes_signataires":["nom_valide","idref_valide","bnf_valide","wikidata_valide","per_propose"],
        "institutions_designations":["libelle_valide","nature_validee","org_ser_propose","debut_atteste","fin_attestee"],
        "qualites_signataires":["institution_proposee","qualite_validee"],
        "signatures":["forme_imprimee_proposee","localisation_proposee"],
        "sources":["titre_propose","numero_edition_propose"],
        "fonctions":["personne_proposee"],"ressorts":["ressort_propose"]}
STATUSES=["À qualifier","Validé","Correction proposée","Non retrouvé","À arbitrer"]

def load_tables(root):
    data={}
    for key, _, expected in TABLES:
        rows=json.loads((root/(key+".json")).read_text(encoding="utf-8"))
        if not isinstance(rows,list) or len(rows)!=expected or not all(isinstance(x,dict) for x in rows):
            raise ValueError(f"{key}: nombre ou structure inattendus ; adapter la version après audit")
        data[key]=rows
    return data

def cell(value):
    if isinstance(value,(dict,list)):
        value=json.dumps(value,ensure_ascii=False,separators=(",",":"))
    if isinstance(value,str):
        if len(value)>32767: raise ValueError("Texte supérieur à la limite Excel")
        if value.startswith("="): value="'"+value
    return value

def export(root, output):
    data=load_tables(root)
    wb=Workbook.create()
    sh=wb.worksheets.add("Mode emploi")
    sh.get_range("A1:D1").merge()
    sh.get_range("A1").values=[["CA — maître v0.3 CANDIDAT / NON PUBLIABLE"]]
    sh.get_range("A1:D1").format={"fill":"#173B53","font":{"bold":True,"color":"#FFFFFF","size":14},"row_height":32}
    overview=[["Table","Effectif","Fichier JSON"], *[[label,len(data[key]),key+".json"] for key,label,_ in TABLES]]
    sh.get_range_by_indexes(2,0,len(overview),3).values=overview
    sh.get_range("A3:C3").format={"fill":"#173B53","font":{"bold":True,"color":"#FFFFFF"}}
    sh.get_range("A:A").format.column_width=35
    sh.get_range("B:B").format.column_width=14
    sh.get_range("C:C").format.column_width=48
    sh.get_range("A27:D29").values=[["Saisie","Compléter uniquement les colonnes recette ocre.",None,None],["Provenance","Les tableaux JSON d'origine sont conservés dans le dépôt ; cellules vides ≠ suppressions.",None,None],["Limite","Export de transcription candidate, pas de validation scientifique ni de géométrie.",None,None]]
    sh.get_range("B27:D29").format.wrap_text=True
    for j,(key,label,_) in enumerate(TABLES):
        rows=data[key]
        fields=list(dict.fromkeys(k for row in rows for k in row))
        extras=EDIT.get(key,[])+["recette_statut","recette_preuve","recette_observation"]
        extra=[k for k in extras if k not in fields]
        headers=fields+extra
        matrix=[headers]+[[cell(row.get(k)) for k in fields]+["À qualifier" if k=="recette_statut" else None for k in extra] for row in rows]
        ws=wb.worksheets.add(label)
        rng=ws.get_range_by_indexes(0,0,len(matrix),len(headers))
        rng.values=matrix
        rng.format.wrap_text=True
        rng.format.row_height=32
        ws.get_range_by_indexes(0,0,1,len(headers)).format={"fill":"#173B53","font":{"bold":True,"color":"#FFFFFF"},"wrap_text":True,"row_height":34}
        for col,k in enumerate(headers):
            width=min(52,max(15,len(k)+4))
            if any(w in k for w in ("titre","description","composition","preuve","notes","assertions","texte","observation","libelle","label","qualite","nom")): width=48
            if any(w in k for w in ("sha256","url","uri")): width=58
            cr=ws.get_range_by_indexes(0,col,len(matrix),1)
            cr.format.column_width=width
            if any(w in k for w in ("id","ppn","ark","date","numero","nor")) and k!="montant": cr.set_number_format("@")
        if extra:
            ws.get_range_by_indexes(0,len(fields),1,len(extra)).format={"fill":"#8B641D","font":{"bold":True,"color":"#FFFFFF"},"wrap_text":True,"row_height":34}
            ws.get_range_by_indexes(1,len(fields),len(rows),len(extra)).format.fill="#FFF3D6"
            ws.get_range_by_indexes(1,headers.index("recette_statut"),len(rows),1).data_validation={"rule":{"type":"list","values":STATUSES}}
        ws.tables.add(rng,True,f"CA_Table_{j+1}")
        ws.freeze_panes.freeze_rows(1)
    output.parent.mkdir(parents=True,exist_ok=True)
    SpreadsheetFile.export_xlsx(wb).save(str(output))
    print(output)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    export(args.root,args.output)
