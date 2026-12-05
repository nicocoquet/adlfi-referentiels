#!/usr/bin/env python3
"""CA09.5D : recette structurelle, sans certification des sources externes."""
import argparse
import copy
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = "recette/territoires/ca/"
MATRIX = BASE + "ca09-5D-matrice-nationale-CANDIDAT.json"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def load(path, blob=None):
    raw = (ROOT / path).read_bytes()
    if blob is not None:
        actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        require(actual == blob, f"Empreinte Git modifiée : {path}")
    return json.loads(raw)

def dates(obj, location="$"):
    iso_fields = {"date", "date_acte", "date_publication", "date_effet",
                  "date_observation", "date_source", "date_update",
                  "observation_date", "event_start", "event_end",
                  "exact_date", "exact_day", "exact_start", "exact_end",
                  "fusion_effective_exact", "fusion_effective_date",
                  "legal_effective_fusion_date", "legal_sra_creation_date",
                  "reference_date"}
    year_fields = {"year", "start_year", "end_year", "reference_year",
                   "reported_year", "period_start_year", "period_end_year",
                   "bibliographic_year", "through_year", "publication_year",
                   "terminus_ante_quem_year"}
    if isinstance(obj, list):
        for i, item in enumerate(obj):
            dates(item, f"{location}[{i}]")
    elif isinstance(obj, dict):
        for key, value in obj.items():
            here = f"{location}.{key}"
            if value is not None and key in iso_fields:
                require(isinstance(value, str) and re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value), f"Date non ISO : {here}")
                date.fromisoformat(value + {4: "-01-01", 7: "-01", 10: ""}[len(value)])
            if value is not None and key in year_fields:
                require(type(value) is int and 1 <= value <= 9999, f"Année invalide : {here}")
            dates(value, here)
        for start, end in [("start_year","end_year"), ("period_start_year","period_end_year"), ("event_start","event_end")]:
            if obj.get(start) is not None and obj.get(end) is not None:
                require(obj[start] <= obj[end], f"Intervalle inversé : {location}")
        if obj.get("date_acte") and obj.get("date_publication"):
            require(obj["date_acte"] <= obj["date_publication"], f"Publication antérieure à l'acte : {location}")
        if obj.get("date_precision") == "MONTH":
            require(isinstance(obj.get("date"), str) and len(obj["date"]) == 7, f"Précision mensuelle : {location}")

def validate(m, originals, region_doc):
    require(m["publication_authorized"] is False, "Publication non autorisée")
    require(m["status"] == "DOCUMENTATION_CANDIDATE_NON_PUBLIABLE", "Statut")
    sources, assertions, lacunes = {}, {}, []
    for path, v in originals:
        for record in v.get("sources", [v.get("source")]):
            sid = record["id"]
            sources.setdefault(sid, []).append({"path": path, "record": record})
        for field in ("assertions", "observations", "director_observations"):
            for record in v.get(field, []):
                aid = record["id"]
                require(aid not in assertions, f"Assertion dupliquée : {aid}")
                refs = record.get("sources") or ([record["source"]] if "source" in record else [v["source"]["id"]])
                assertions[aid] = dict(path=path, field=field, source_ids=refs, record=record)
        for i, record in enumerate(v.get("lacunes", [])):
            lacunes.append(dict(path=path, index=i, record=record))
    require(m["source_variants"] == sources, "Perte ou altération de source")
    require(m["assertions"] == assertions, "Perte ou altération d'assertion")
    require(m["lacunes"] == lacunes, "Perte ou altération de lacune")
    require(set(sources) == {f"CA09-5-D{i:02}" for i in range(1,61)}, "Identifiants sources")
    require({k for k,v in sources.items() if len(v)>1} == {"CA09-5-D06"}, "Variantes documentaires inattendues")
    require(len(sources["CA09-5-D06"]) == 2, "États D06")
    require(set(assertions) == ({f"CA09-5-A{i:02}" for i in range(1,68)} | {f"DEL23-{i:02}" for i in range(1,9)}), "Identifiants assertions")
    regions = {x["id"]: x for x in region_doc["regions"]}
    require(len(regions)==26 and set(regions)=={f"CA09-REG-{i:02}" for i in range(1,27)}, "Périmètre des régions")
    for aid, entry in assertions.items():
        a = entry["record"]
        for sid in entry["source_ids"] + a.get("corroborating_sources", []):
            require(sid in sources, f"Source absente : {aid}/{sid}")
        for linked in a.get("corroborations", []):
            require(linked in assertions, f"Corroboration absente : {aid}/{linked}")
        for field in ("region", "related_region"):
            if a.get(field):
                require(a[field] in regions, f"Région inconnue : {aid}/{field}")
        if a.get("region_label"):
            require(a["region_label"] == regions[a["region"]]["label_source"], f"Libellé régional : {aid}")
    for link in m["bibliographic_links"]:
        require(len(set(link["ids"])) == len(link["ids"]) and all(s in sources for s in link["ids"]), "Rapprochement bibliographique invalide")
    require(len(m["regions"]) == 26 and {r["region"] for r in m["regions"]} == set(regions), "Couverture matrice")
    # Les profils sont des sélections éditoriales et non des états juridiques.
    allowed_fusion_types = {"REUNION_EFFECTIVE_P_H", "REUNION_EFFECTIVE_P_H_RAPPORTEE", "REUNION_EFFECTIVE_P_H_ATTESTEE"}
    for row in m["regions"]:
        rid = row["region"]
        require(row["label"] == regions[rid]["label_source"] and row["perimetre"] == regions[rid]["perimetre"], f"Région : {rid}")
        direct = sorted(k for k,v in assertions.items() if v["record"].get("region")==rid)
        related = sorted(k for k,v in assertions.items() if v["record"].get("related_region")==rid)
        require(direct and row["direct_assertions"] == direct and row["related_assertions"] == related, f"Rattachements : {rid}")
        keys = row["key_assertions"]
        require(keys and len(keys)==len(set(keys)) and set(keys)<=set(direct+related), f"Jalons : {rid}")
        types = {assertions[k]["record"].get("type") for k in keys}
        if row["profile"] == "REUNION_SERVICES_DATEE":
            require(types <= allowed_fusion_types, f"Fusion déduite abusivement : {rid}")
        if row["profile"] == "FUSION_POSTES_DATEE":
            require(types == {"FUSION_POSTES_RAPPORTEE"}, f"Confusion poste/service : {rid}")
        if row["profile"] == "DIRECTION_COMMUNE_DATEE":
            require(types == {"DIRECTION_COMMUNE_RAPPORTEE"}, f"Confusion mandat/service : {rid}")
        if row["profile"] == "SERVICE_UNIFIE_TERMINUS_ANTE_QUEM":
            require(types == {"SERVICE_UNIFIE_ATTESTE_AU_PLUS_TARD"}, f"Confusion terminus/date : {rid}")
        require(all(row[k] is None for k in ("legal_effective_fusion_date","legal_sra_creation_date","authority_id")), f"Effet juridique/autorité non établi : {rid}")
    for l in m["lacunes"]:
        require(l["record"].get("blocking") is False, "Lacune devenue bloquante")
    for l in m["additional_acquisitions"]:
        require(l["source"] in sources and l["blocking"] is False, "Acquisition non conforme")
    counts = dict(regions=len(m["regions"]), source_ids=len(sources),
        source_records=sum(map(len,sources.values())), assertion_ids=len(assertions),
        numbered_assertions=sum(k.startswith("CA09-5-A") for k in assertions),
        delestre_observations=sum(k.startswith("DEL23-") for k in assertions),
        regional_assertions=sum(bool(v["record"].get("region")) for v in assertions.values()),
        other_assertions=sum(not v["record"].get("region") for v in assertions.values()),
        lacune_records=len(lacunes), profiles=dict(Counter(r["profile"] for r in m["regions"])))
    require(m["counts"] == counts, "Compteurs incohérents")
    dates(m)
    return counts

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    m = load(MATRIX)
    paths = [x["path"] for x in m["inputs"]]
    require(len(paths)==10 and len(set(paths))==10, "Dix registres uniques")
    actual_paths = sorted(str(p.relative_to(ROOT)) for p in (ROOT/BASE).glob("ca09-5[ABC]*-CANDIDAT.json"))
    require(sorted(paths)==actual_paths, "Inventaire des registres incomplet")
    originals = [(x["path"],load(x["path"],x["blob"])) for x in m["inputs"]]
    ref = m["region_reference"]
    region_doc = load(ref["path"],ref["blob"])
    result = validate(m, originals, region_doc)
    if args.self_test:
        # Mutations indépendantes : vérifier que les garde-fous rejettent
        # une perte de preuve, un mauvais ressort, et une date juridique inventée.
        mutations = []
        bad = copy.deepcopy(m); del bad["assertions"]["CA09-5-A01"]; mutations.append(bad)
        bad = copy.deepcopy(m); bad["regions"][0]["direct_assertions"].append("CA09-5-A01"); mutations.append(bad)
        bad = copy.deepcopy(m); bad["regions"][0]["legal_effective_fusion_date"]="1991-10-07"; mutations.append(bad)
        bad = copy.deepcopy(m); bad["regions"][14]["profile"]="REUNION_SERVICES_DATEE"; mutations.append(bad)
        bad = copy.deepcopy(m); bad["source_variants"]["CA09-5-D06"].pop(); mutations.append(bad)
        bad = copy.deepcopy(m); bad["lacunes"].pop(); mutations.append(bad)
        for i,bad in enumerate(mutations):
            try:
                validate(bad, originals, region_doc)
            except ValueError:
                continue
            raise ValueError(f"Mutation non rejetée : {i+1}")
        for bad_date in ("1991-02-30", "1987-13", "1987-2-1"):
            try:
                dates({"date":bad_date})
            except ValueError:
                continue
            raise ValueError(f"Date non rejetée : {bad_date}")
        print("Autotests négatifs : 9/9")
    print(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True))
    print("CA09.5D : recette structurelle OK ; sources externes non recollationnées.")

if __name__ == "__main__":
    main()
