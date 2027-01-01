#!/usr/bin/env python3
"""CA09.5G : recette du dictionnaire institutionnel ; pas de certification historique."""
import argparse
import copy
import json
from collections import Counter
from recette_ca09_5D_institutions import load, require

BASE = "recette/territoires/ca/"
MODEL = BASE + "ca09-5G-modele-institutionnel-CANDIDAT.json"

def validate(model, matrix, dossiers):
    require(model["publication_authorized"] is False, "Publication non autorisée")
    require(model["status"]=="PROPOSITION_METHODOLOGIQUE_NON_PUBLIABLE", "Statut du modèle")
    event_counts=Counter(x["type"] for d in dossiers for x in d["events"])
    assertion_counts=Counter(x["record"].get("type") or x["record"].get("qualification") for x in matrix["assertions"].values())
    hypothesis_counts=Counter(x["type"] for d in dossiers for x in d["hypotheses"])
    access_counts=Counter(x["record"]["qualification"] for variants in matrix["source_variants"].values() for x in variants)
    types=model["types"]
    require(set(types)==set(event_counts)|set(assertion_counts), "Vocabulaire incomplet ou surnuméraire")
    require({x["category"] for x in types.values()}==set(model["categories"]), "Catégories inconnues ou inutilisées")
    for t,x in types.items():
        require(x["event_count"]==event_counts[t] and x["assertion_count"]==assertion_counts[t], f"Effectif du type : {t}")
    hypotheses=model["hypothesis_types"]
    require(set(hypotheses)==set(hypothesis_counts), "Vocabulaire des hypothèses")
    for t,x in hypotheses.items():
        require(x["count"]==hypothesis_counts[t] and x["status"]=="HYPOTHESIS_UNRESOLVED" and x["export_authorized"] is False, f"Hypothèse promue : {t}")
    access=model["access_qualification_mapping"]
    require(set(access)==set(access_counts), "Qualification de consultation perdue")
    for q,x in access.items():
        require(x["access_class"] in model["access_classes"] and x["source_record_count"]==access_counts[q], f"Accès : {q}")
        require(not ({"confidence","score","rank"} & set(x)), "Classe d'accès transformée en score")
    expected_categories={
        "PISTE_FUSION_NON_VALIDEE":"RESEARCH_LEAD",
        "REFERENCE_REGLEMENTAIRE_A_ACQUERIR":"RESEARCH_LEAD",
        "FUSION_POSTES_RAPPORTEE":"POST_OR_MANDATE",
        "INTERIM_P_EXPLICITE":"POST_OR_MANDATE",
        "MEME_NOM_MENTIONNE":"NOMINAL_OBSERVATION",
        "DENOMINATION_COMMUNE_CATALOGUE":"DENOMINATION",
        "DENOMINATION_NATIONALE":"NATIONAL_FRAMEWORK",
        "REFORME_NATIONALE_RAPPELEE_DANS_BSR_REGIONAL":"NATIONAL_FRAMEWORK",
        "DIRECTION_UNIQUE_INTERREGIONALE_ATTESTEE":"SHARED_COMPETENCE",
        "REUNION_SERVICES":"ORGANIC_REORGANIZATION",
        "SERVICE_UNIFIE_ATTESTE_AU_PLUS_TARD":"ORGANIC_REORGANIZATION",
        "CREATION_SRA_RAPPORTEE":"SERVICE_ESTABLISHMENT",
        "PROPOSITION_FUSION_NATIONALE":"PROPOSAL",
        "EFFECTIF_AGREGE_REORGANISATIONS_RAPPORTE":"HISTORICAL_CONTEXT",
    }
    for t,category in expected_categories.items():
        require(types[t]["category"]==category, f"Confusion sémantique : {t}")
    require(set(model["proof_axes"])=={"access","source_nature","scope","support","review_status"}, "Axes de preuve incomplets")
    require(set(model["identity_decision_rules"])=={"CONTINUITY","SUCCESSION","ABSORPTION_OR_NEW_ENTITY","SHARED_MANDATE","UNRESOLVED"}, "Règles d'identité")
    require(set(model["projection_policy"])=={"Organismes","Personnes","Territoires"}, "Périmètre de projection")
    for policy in model["projection_policy"].values():
        require(policy["blocked"] and policy["requirements"] and policy["allowed_now"], "Conditions de projection manquantes")
    counts=dict(categories=len(model["categories"]),controlled_types=len(types),event_types=len(event_counts),
        assertion_types=len(assertion_counts),hypothesis_types=len(hypotheses),access_qualifications=len(access),
        source_records=sum(access_counts.values()),events=sum(event_counts.values()),assertions=sum(assertion_counts.values()),hypotheses=sum(hypothesis_counts.values()))
    require(counts==model["counts"], "Compteurs du dictionnaire")
    return counts

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args=parser.parse_args()
    m=load(MODEL)
    docs=[load(x["path"],x["blob"]) for x in m["inputs"]]
    require(len(docs)==6,"Six entrées épinglées")
    matrix=docs[0]
    dossiers=[d for doc in docs[2:] for d in doc["dossiers"]]
    counts=validate(m,matrix,dossiers)
    if args.self_test:
        mutations=[]
        bad=copy.deepcopy(m); del bad["types"]["INTERIM_P_EXPLICITE"]; mutations.append(bad)
        bad=copy.deepcopy(m); bad["types"]["PISTE_FUSION_NON_VALIDEE"]["category"]="ORGANIC_REORGANIZATION"; mutations.append(bad)
        bad=copy.deepcopy(m); bad["types"]["FUSION_POSTES_RAPPORTEE"]["category"]="ORGANIC_REORGANIZATION"; mutations.append(bad)
        bad=copy.deepcopy(m); bad["types"]["DIRECTION_UNIQUE_INTERREGIONALE_ATTESTEE"]["category"]="ORGANIC_REORGANIZATION"; mutations.append(bad)
        bad=copy.deepcopy(m); bad["hypothesis_types"]["CONTINUITE_AVEC_CHANGEMENT_DENOMINATION"]["export_authorized"]=True; mutations.append(bad)
        bad=copy.deepcopy(m); bad["access_qualification_mapping"]["FACSIMILE_COLLATIONNE"]["score"]=100; mutations.append(bad)
        bad=copy.deepcopy(m); del bad["access_qualification_mapping"]["FACSIMILE_COLLATIONNE"]; mutations.append(bad)
        bad=copy.deepcopy(m); bad["publication_authorized"]=True; mutations.append(bad)
        for i,bad in enumerate(mutations):
            try: validate(bad,matrix,dossiers)
            except ValueError: continue
            raise ValueError(f"Mutation non rejetée : {i+1}")
        print(f"Autotests négatifs CA09.5G : {len(mutations)}/{len(mutations)}")
    print(json.dumps(counts,ensure_ascii=False,sort_keys=True,indent=2))
    print("CA09.5G : couverture du vocabulaire et garde-fous contrôlés ; modèle candidat.")

if __name__=="__main__":
    main()
