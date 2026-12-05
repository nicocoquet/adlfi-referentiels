#!/usr/bin/env python3
"""CA09.5I : contrôles des mentions et rapprochements candidats, non validation d'identité."""
import argparse
import copy
import hashlib
import json
import re
import subprocess
import unicodedata
from collections import Counter
from recette_ca09_5D_institutions import ROOT, load, require

BASE = "recette/territoires/ca/"
INVENTORY = BASE + "ca09-5I2-inventaire-nominatif-CANDIDAT.json"
STRUCTURED_FIELDS = ("name_P","name_H","adjoint_name_candidate","person_name","previous_name","new_name")
TEMPORAL_FIELDS = ("bibliographic_year","reference_date","reference_year","publication_year","observation_date","date","year","start_year","end_year")
STATUS = "DOCUMENTATION_CANDIDATE_NON_PUBLIABLE"

def norm(s):
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in unicodedata.normalize("NFD",s) if not unicodedata.category(c).startswith("M")).lower())

def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()

def snapshot(ref):
    raw=(ROOT/ref["path"]).read_bytes()
    if blob(raw)!=ref["blob"]:
        # Le workflow récupère le commit historique uniquement si nécessaire.
        raw=subprocess.check_output(["git","show",ref["commit"]+":"+ref["path"]],cwd=ROOT)
    require(blob(raw)==ref["blob"],f"Catalogue de référence modifié : {ref['path']}")
    d=json.loads(raw)
    require(d["totals"]==ref["totals"],"Compteurs catalogue")
    return d

def validate(doc,matrix,pilot,people,articles):
    require(doc["status"]==STATUS and doc["publication_authorized"] is False,"Statut")
    require(pilot["status"]==STATUS and pilot["publication_authorized"] is False,"Statut pilote")
    assertions=matrix["assertions"]
    regions={r["region"]:r["label"] for r in matrix["regions"]}
    persons={x["id"]:x for x in people["authorities"]}
    article_by_id={x["id"]:x for x in articles["articles"]}
    ac=Counter(x["person_id"] for x in people["contributions"])
    bc=Counter(x["person_id"] for x in articles["contributions"])
    require(len(persons)==len(people["authorities"]), "Identifiants Personnes dupliqués")
    name_index={}
    for x in persons.values():
        for key in {norm(n) for n in [x["name"]]+[v["value"] for v in x.get("name_variants",[]) if v.get("value")] if n}:
            name_index.setdefault(key,[]).append(x["id"])
    mentions=doc["mentions"]
    by_id={x["id"]:x for x in mentions}
    require(len(by_id)==len(mentions),"Identifiants de mentions dupliqués")
    expected_structured=Counter((k,f,v["record"][f]) for k,v in assertions.items() if v["record"].get("region") for f in STRUCTURED_FIELDS if v["record"].get(f))
    actual_structured=Counter()
    for r in mentions:
        a=assertions[r["assertion_id"]]
        record=a["record"]
        require(r["region"]==record["region"] and r["source_ids"]==a["source_ids"],"Provenance régionale")
        require(r["authority_link_status"]=="CANDIDATE_ONLY" and r["authority_id"] is None and r["legal_effective_date"] is None,"Mention promue")
        if r["source_field"]=="note":
            require(r["source_excerpt"] and r["source_excerpt"] in record["note"] and r["literal_name"] in r["source_excerpt"],"Extrait de note non attesté")
            require(r["source_temporal_fields"]=={},"Date interprétée assimilée à un champ source")
        else:
            field=r["source_field"]
            require(field in STRUCTURED_FIELDS and r["literal_name"]==record.get(field) and r["source_excerpt"] is None,"Forme source altérée")
            actual_structured[(r["assertion_id"],field,r["literal_name"])]+=1
            require(r["source_temporal_fields"]=={k:record[k] for k in TEMPORAL_FIELDS if record.get(k) is not None} and not r["interpretation_temporal_fields"],"Champ temporel altéré")
            if field=="name_P" and record.get("qualification")=="INTERIM_P_EXPLICITE":
                require(r["role"]=="MENTION_INTERIM_P_EXPLICITE","Intérim perdu")
            if field=="adjoint_name_candidate":
                require(r["role"]=="MENTION_ADJOINT_A_COLLATIONNER","Adjoint promu")
    require(actual_structured==expected_structured,"Perte ou duplication de mention structurée")
    covered=[]
    groups=doc["nominal_groups"]
    require(len({g["id"] for g in groups})==len(groups) and len({g["normalization_key"] for g in groups})==len(groups),"Groupe dupliqué")
    for g in groups:
        rs=[by_id[k] for k in g["mention_ids"]]
        require(rs and all(r["nominal_group_id"]==g["id"] and norm(r["literal_name"])==g["normalization_key"] for r in rs),"Groupe nominal incohérent")
        require(set(g["literal_forms"])=={r["literal_name"] for r in rs} and set(g["region_contexts"])=={r["region"] for r in rs},"Formes ou contextes perdus")
        require(g["validated_person_id"] is None and g["identity_decision_authorized"] is False,"Identité validée prématurément")
        ids=name_index.get(g["normalization_key"],[])
        expected_status="UNIQUE_NORMALIZED_NAME_CANDIDATE" if len(ids)==1 else "MULTIPLE_NORMALIZED_NAME_CANDIDATES" if ids else "NO_NORMALIZED_NAME_MATCH"
        require(g["match_status"]==expected_status,"Statut de rapprochement")
        require(sorted(x["authority_id"] for x in g["person_candidates"])==sorted(ids),"Rapprochement nominatif non reproductible")
        for c in g["person_candidates"]:
            x=persons[c["authority_id"]]
            require(c["name"]==x["name"] and c["identifiers"]==x["identifiers"] and c["adlfi_contributions"]==ac[x["id"]] and c["article_contributions"]==bc[x["id"]],"Autorité candidate altérée")
        covered.extend(g["mention_ids"])
    require(Counter(covered)==Counter(by_id.keys()),"Couverture des groupes")
    require({r["region"]:r["label"] for r in doc["regions"]}==regions and len(doc["regions"])==len(regions),"Couverture territoriale")
    for r in doc["regions"]:
        expected=[x["id"] for x in mentions if x["region"]==r["region"]]
        require(r["mention_ids"]==expected and r["nominal_group_ids"]==[g["id"] for g in groups if r["region"] in g["region_contexts"]],"Index régional")
        require(r["status"]==("NAMED_OBSERVATIONS_IN_MATRIX" if expected else "NO_NAMED_OBSERVATION_IN_MATRIX"),"Couverture confondue avec absence historique")
    # Les observations pilotes restent des mandats candidats, distincts des contributions.
    for i in pilot["identities"]:
        ident=i["authority"]["id"]
        require(i["authority"]==persons[ident] and i["new_identifiers_to_apply"]==[],"Autorité pilote ou identifiant modifié")
        require(len(i["adlfi_contributions"])==ac[ident] and len(i["article_contributions"])==bc[ident],"Contributions pilote")
        for a in i["article_contributions"]:
            require(a["relation"] in articles["contributions"] and a["article"]==article_by_id[a["relation"]["article_id"]] and a["relation"]["person_id"]==ident,"Relation bibliographique altérée")
    for o in pilot["observations"]:
        a=assertions[o["assertion_id"]]["record"]
        require(o["person_id"] in persons and o["region"]==a["region"] and o["reported_start"]==str(a.get("date",a.get("year"))),"Observation pilote")
        require(o["status"]=="CANDIDAT_MANDAT" and o["legal_effective_date"] is None and o["end"] is None,"Mandat promu ou borné artificiellement")
    counts=dict(regions_examined=len(regions),regions_with_mentions=sum(bool(x["mention_ids"]) for x in doc["regions"]),
        regional_assertions_with_mentions=len({r["assertion_id"] for r in mentions}),mentions=len(mentions),
        structured_mentions=sum(r["source_field"]!="note" for r in mentions),note_mentions=sum(r["source_field"]=="note" for r in mentions),
        nominal_groups=len(groups),match_status=dict(Counter(g["match_status"] for g in groups)),validated_links=0,authorized_exports=0)
    require(counts==doc["counts"],"Compteurs")
    require(counts==dict(regions_examined=26,regions_with_mentions=18,regional_assertions_with_mentions=29,mentions=54,structured_mentions=41,note_mentions=13,nominal_groups=29,match_status={"UNIQUE_NORMALIZED_NAME_CANDIDATE":26,"NO_NORMALIZED_NAME_MATCH":3},validated_links=0,authorized_exports=0),"Périmètre du lot")
    return counts

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    d=load(INVENTORY)
    m,p=[load(x["path"],x["blob"]) for x in d["inputs"]]
    pe,ar=[snapshot(x) for x in d["personnes_snapshots"]]
    counts=validate(d,m,p,pe,ar)
    if args.self_test:
        mutations=[]
        bad=copy.deepcopy(d); bad["mentions"].pop(); mutations.append(bad)
        bad=copy.deepcopy(d); next(x for x in bad["mentions"] if x["source_field"]=="note")["source_excerpt"]="inventé"; mutations.append(bad)
        bad=copy.deepcopy(d); next(x for x in bad["mentions"] if x["role"]=="MENTION_INTERIM_P_EXPLICITE")["role"]="MENTION_P"; mutations.append(bad)
        bad=copy.deepcopy(d); next(x for x in bad["mentions"] if x["source_field"]=="name_P")["source_temporal_fields"]["bibliographic_year"]=1900; mutations.append(bad)
        bad=copy.deepcopy(d); next(x for x in bad["nominal_groups"] if x["person_candidates"])["identity_decision_authorized"]=True; mutations.append(bad)
        bad=copy.deepcopy(d); next(x for x in bad["nominal_groups"] if not x["person_candidates"])["match_status"]="UNIQUE_NORMALIZED_NAME_CANDIDATE"; mutations.append(bad)
        bad=copy.deepcopy(d); bad["mentions"][0]["authority_id"]="PER-000182"; mutations.append(bad)
        bad=copy.deepcopy(d); next(x for x in bad["regions"] if not x["mention_ids"])["status"]="NO_HISTORICAL_DIRECTOR"; mutations.append(bad)
        for i,bad in enumerate(mutations):
            try: validate(bad,m,p,pe,ar)
            except ValueError: continue
            raise ValueError(f"Mutation non rejetée : {i+1}")
        print(f"Autotests négatifs CA09.5I : {len(mutations)}/{len(mutations)}")
    print(json.dumps(counts,ensure_ascii=False,sort_keys=True,indent=2))
    print("CA09.5I : inventaire et rapprochements candidats contrôlés ; aucun mandat ou alignement validé.")

if __name__=="__main__":
    main()
