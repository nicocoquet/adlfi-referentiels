#!/usr/bin/env python3
"""CA09.5H : recette de l'audit d'intégrabilité, sans autorisation d'export."""
import argparse
import copy
import json
from collections import Counter
from recette_ca09_5D_institutions import load, require

BASE="recette/territoires/ca/"
AUDIT=BASE+"ca09-5H-audit-integrabilite-CANDIDAT.json"

def validate(doc,matrix,recon,model):
    require(doc["status"]=="DOCUMENTATION_CANDIDATE_NON_PUBLIABLE" and doc["publication_authorized"] is False,"Statut")
    assertions=matrix["assertions"]
    regions={x["region"]:x for x in recon["rows"]}
    rows=doc["rows"]
    ids=[r["assertion_id"] for r in rows]
    require(len(ids)==len(set(ids))==75 and set(ids)==set(assertions),"Couverture exacte des assertions")
    by_id={r["assertion_id"]:r for r in rows}
    destinations={"Organismes","Personnes","Territoires","Documentation"}
    for r in rows:
        a=assertions[r["assertion_id"]]
        record=a["record"]
        t=record.get("type") or record.get("qualification")
        require(r["type"]==t and r["category"]==model["types"][t]["category"],"Requalification")
        require(r["region"]==record.get("region") and r["source_ids"]==a["source_ids"],"Provenance")
        require(r["primary"] in destinations and set(r["secondary"])<=destinations-{r["primary"]} and len(r["secondary"])==len(set(r["secondary"])),"Destinations")
        require(r["scope"] in model["proof_axes"]["scope"]["values"],"Portée")
        if record.get("region"):
            require(r["scope"]==("INTERREGIONAL" if record.get("related_region") else "REGIONAL"),"Portée régionale")
        require(r["existing_sra_context"]==(regions[r["region"]]["sra"]["id"] if r["region"] else None),"Autorité de contexte")
        require(r["support"] in model["proof_axes"]["support"]["values"],"Soutien")
        require(r["review_status"] in {"RECORDED","TO_COLLATE","TO_ARBITRATE"},"Validation prématurée")
        require(r["export_authorized"] is False and r["master_change_authorized"] is False,"Export interdit")
        require([x["source_id"] for x in r["source_assessments"]]==a["source_ids"],"Sources évaluées")
        for s in r["source_assessments"]:
            require(s["nature"] in model["proof_axes"]["source_nature"]["values"],"Nature de source")
            require(s["access_qualifications"]==[x["record"]["qualification"] for x in matrix["source_variants"][s["source_id"]]],"Qualification documentaire perdue")
        if r["category"]=="RESEARCH_LEAD":
            require(r["primary"]=="Documentation","Piste promue")
    expected={
        "CA09-5H-P01":("Organismes",["CA09-5-A05","CA09-5-A06","CA09-5-A07"]),
        "CA09-5H-P02":("Organismes",["CA09-5-A58","CA09-5-A60","CA09-5-A62"]),
        "CA09-5H-P03":("Personnes",["CA09-5-A37","CA09-5-A57"]),
        "CA09-5H-P04":("Territoires",["CA09-5-A54","CA09-5-A55","CA09-5-A56","CA09-5-A59"]),
    }
    require(len(doc["priority_dossiers"])==4,"Dossiers prioritaires")
    require({x["id"]:(x["destination"],x["assertion_ids"]) for x in doc["priority_dossiers"]}==expected,"Composition des dossiers")
    for x in doc["priority_dossiers"]:
        require(x["authorized"] is False and x["gate"],"Dossier prématurément autorisé")
    for aid in ("CA09-5-A58","CA09-5-A60","CA09-5-A62"):
        require(by_id[aid]["action"]=="CORROBORER_VALEUR_EXISTANTE","Corroboration transformée en modification")
        a=assertions[aid]["record"]
        require(regions[a["region"]]["sra"]["activity"]["start"]==str(a["year"]),"Concordance des dates")
    counts=dict(assertions=len(rows),primary=dict(Counter(r["primary"] for r in rows)),actions=dict(Counter(r["action"] for r in rows)),review_status=dict(Counter(r["review_status"] for r in rows)),support=dict(Counter(r["support"] for r in rows)),authorized_exports=0)
    require(counts==doc["counts"],"Compteurs")
    return counts

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    doc=load(AUDIT)
    inputs=[load(x["path"],x["blob"]) for x in doc["inputs"]]
    require(len(inputs)==5,"Entrées épinglées")
    m,r,g=inputs[:3]
    counts=validate(doc,m,r,g)
    if args.self_test:
        mutations=[]
        bad=copy.deepcopy(doc); bad["rows"].pop(); mutations.append(bad)
        bad=copy.deepcopy(doc); bad["rows"][0]["export_authorized"]=True; mutations.append(bad)
        bad=copy.deepcopy(doc); bad["rows"][0]["review_status"]="EDITORIALLY_VALIDATED"; mutations.append(bad)
        bad=copy.deepcopy(doc); bad["rows"][0]["source_assessments"][0]["access_qualifications"]=[]; mutations.append(bad)
        bad=copy.deepcopy(doc); next(x for x in bad["rows"] if x["assertion_id"]=="CA09-5-A49")["primary"]="Organismes"; mutations.append(bad)
        bad=copy.deepcopy(doc); next(x for x in bad["rows"] if x["assertion_id"]=="CA09-5-A60")["action"]="MODIFIER_DATE"; mutations.append(bad)
        bad=copy.deepcopy(doc); bad["priority_dossiers"][0]["authorized"]=True; mutations.append(bad)
        for i,bad in enumerate(mutations):
            try: validate(bad,m,r,g)
            except ValueError: continue
            raise ValueError(f"Mutation non rejetée : {i+1}")
        print(f"Autotests négatifs CA09.5H : {len(mutations)}/{len(mutations)}")
    print(json.dumps(counts,ensure_ascii=False,sort_keys=True,indent=2))
    print("CA09.5H : audit structurel OK ; aucune intégration autorisée.")

if __name__=="__main__":
    main()
