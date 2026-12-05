#!/usr/bin/env python3
"""CA09.5F : recette des dossiers analytiques, sans validation historique."""
import argparse
import copy
import json
from datetime import date
from recette_ca09_5D_institutions import load, require, dates

BASE = "recette/territoires/ca/"
PILOT = BASE + "ca09-5F-pilotes-successions-CANDIDAT.json"
EXT = BASE + "ca09-5F-extension-quatre-regions-CANDIDAT.json"
MATRIX = BASE + "ca09-5D-matrice-nationale-CANDIDAT.json"
RECON = BASE + "ca09-5E-rapprochement-organismes-CANDIDAT.json"

def validate(documents, matrix, recon):
    a = {k:v["record"] for k,v in matrix["assertions"].items()}
    rows = {r["region"]:r for r in recon["rows"]}
    ids, regions, authorities = set(), set(), set()
    totals = dict(dossiers=0, regions=0, events=0, hypotheses=0,
        supplementary_observations=0, existing_ser_references=0,
        analytical_placeholders=0, authorized_master_changes=0)
    date_keys = {
        "reported_date": ("date",),
        "reported_year": ("year",),
        "reported_date_text": ("date_text",),
        "reported_start_year": ("start_year",),
        "reported_end_year": ("end_year",),
        "start_year": ("start_year",),
        "through_year": ("through_year",),
        "bibliographic_year": ("bibliographic_year",),
        "act_date": ("date_acte",),
    }
    fusion_types = {"REUNION_EFFECTIVE_P_H","REUNION_EFFECTIVE_P_H_RAPPORTEE","REUNION_EFFECTIVE_P_H_ATTESTEE"}
    def unique(key):
        require(key not in ids, f"Identifiant dupliqué : {key}")
        ids.add(key)
    for doc in documents:
        require(doc["publication_authorized"] is False and doc["status"]=="DOCUMENTATION_CANDIDATE_NON_PUBLIABLE","Publication interdite")
        count = {k:0 for k in totals}
        covered = set()
        for d in doc["dossiers"]:
            unique(d["id"])
            count["dossiers"] += 1
            rids = set(d["regions"])
            require(rids and len(rids)==len(d["regions"]) and rids<=set(rows) and not regions.intersection(rids), f"Régions : {d['id']}")
            regions.update(rids); covered.update(rids)
            nodes = {}
            for n in d["nodes"]:
                unique(n["id"]); nodes[n["id"]]=n
                require(n["region"] in rids and n["authority_creation_authorized"] is False, f"Participant : {n['id']}")
                if n["kind"]=="EXISTING_SER_REFERENCE":
                    require(n["authority_id"] == rows[n["region"]]["sra"]["id"] and n["authority_id"] not in authorities, f"Autorité : {n['id']}")
                    authorities.add(n["authority_id"]); count["existing_ser_references"]+=1
                else:
                    require(n["kind"]=="ANALYTICAL_PLACEHOLDER" and n["authority_id"] is None, f"Autorité inventée : {n['id']}")
                    count["analytical_placeholders"]+=1
            require({n["region"] for n in nodes.values() if n["authority_id"]}==rids, "SRA existants manquants")
            expected_rel = {x["relation"]["id"] for r in rids for field in ("administrative_attachments","existing_successions") for x in rows[r][field]}
            require(set(d["existing_relation_ids"])==expected_rel and len(d["existing_relation_ids"])==len(expected_rel),"Relations existantes")
            for field in ("events","hypotheses"):
                for x in d[field]:
                    unique(x["id"]); count[field]+=1
                    participants=x["participants"]
                    require(participants and len(participants)==len(set(participants)) and set(participants)<=set(nodes), f"Participants : {x['id']}")
                    refs=x["assertion_ids"]
                    require(refs and len(refs)==len(set(refs)) and set(refs)<=set(a), f"Preuves : {x['id']}")
                    evidence=[a[k] for k in refs]
                    for ev in evidence:
                        require(ev.get("region") in rids or (ev.get("region") is None and ev.get("scope")=="NATIONAL"), f"Preuve hors dossier : {x['id']}")
                    if field=="hypotheses":
                        require(x["status"]=="HYPOTHESIS_UNRESOLVED" and x["proposed_master_relation"] is None, f"Hypothèse promue : {x['id']}")
                    else:
                        require(x["legal_effective_date"] is None and x.get("person_id") is None, f"Date juridique ou personne non établie : {x['id']}")
                        for key, source_keys in date_keys.items():
                            if key in x:
                                require(any(ev.get(sk)==x[key] for ev in evidence for sk in source_keys), f"Date non justifiée : {x['id']}/{key}")
                        if "reported_date" in x:
                            value=x["reported_date"]
                            size={"DAY":10,"MONTH":7}.get(x.get("precision"))
                            require(size is not None and len(value)==size, f"Précision : {x['id']}")
                            date.fromisoformat(value + ("-01" if size==7 else ""))
                        if "act_date" in x:
                            date.fromisoformat(x["act_date"])
                            require(x["type"]=="DENOMINATION_NATIONALE" and refs==["CA09-5-A04"], "Réforme nationale transformée en fait local")
                        if x["type"].startswith("REUNION_SERVICES"):
                            require(any(ev.get("type") in fusion_types for ev in evidence), "Fusion non documentée")
                        if "reported_start_year" in x and "reported_end_year" in x:
                            require(x["reported_start_year"]<=x["reported_end_year"], "Intervalle inversé")
                        if "region_ids" in x:
                            require(set(x["region_ids"])==rids and len(x["region_ids"])==len(rids), "Ressorts de la direction commune")
            for o in d["supplementary_observations"]:
                unique(o["id"]); count["supplementary_observations"]+=1
                require(o["source_id"] in matrix["source_variants"], "Source supplémentaire inconnue")
        count["regions"]=len(covered)
        require(count==doc["counts"],f"Compteurs : {count}")
        for l in doc.get("acquisition_followup",[]):
            unique(l["id"])
            require(l["blocking"] is False and set(l["regions"])<=set(rows), "Lacune bloquante ou région inconnue")
        dates(doc)
        for k,v in count.items(): totals[k]+=v
    require(totals==dict(dossiers=7,regions=8,events=26,hypotheses=20,supplementary_observations=4,existing_ser_references=8,analytical_placeholders=19,authorized_master_changes=0), "Périmètre des pilotes")
    return totals

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    docs=[load(PILOT),load(EXT)]
    for doc in docs:
        for ref in doc["inputs"]: load(ref["path"],ref["blob"])
    m,r=load(MATRIX),load(RECON)
    counts=validate(docs,m,r)
    if args.self_test:
        mutations=[]
        bad=copy.deepcopy(docs); bad[0]["dossiers"][0]["nodes"][0]["authority_id"]="SER-0024"; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[0]["dossiers"][0]["events"][1]["legal_effective_date"]="1984-10-01"; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[0]["dossiers"][0]["events"][1]["reported_date"]="1984-11"; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[0]["dossiers"][0]["hypotheses"][0]["status"]="VALIDATED"; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[0]["dossiers"][0]["events"][1]["assertion_ids"]=["CA09-5-A64"]; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[0]["dossiers"][0]["events"][0]["type"]="REUNION_SERVICES"; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[0]["dossiers"][2]["events"][4]["region_ids"].pop(); mutations.append(bad)
        bad=copy.deepcopy(docs); bad[1]["dossiers"][0]["existing_relation_ids"]=[]; mutations.append(bad)
        bad=copy.deepcopy(docs); bad[1]["acquisition_followup"][0]["blocking"]=True; mutations.append(bad)
        for i,bad in enumerate(mutations):
            try: validate(bad,m,r)
            except ValueError: continue
            raise ValueError(f"Mutation non rejetée : {i+1}")
        print(f"Autotests négatifs CA09.5F : {len(mutations)}/{len(mutations)}")
    print(json.dumps(counts,ensure_ascii=False,sort_keys=True,indent=2))
    print("CA09.5F : recette structurelle OK ; aucune autorité ou succession validée.")

if __name__=="__main__":
    main()
