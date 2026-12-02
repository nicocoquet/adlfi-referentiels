#!/usr/bin/env python3
"""Recette privée 1.66 : export hors docs/data et comparaison avec le maître 1.65.
Usage depuis le dépôt : python3 scripts/recette_hierarchie_centrale_166.py
    MAITRE_165.xlsx MAITRE_166.xlsx --output-dir ~/Downloads/AdlFI_166_recette
Aucun fichier source ou catalogue public modifié.
"""
from __future__ import annotations
import argparse
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from export_organismes import build, parse_workbook

BASE_SHA = "51fd60b9f0daaf4f93568007ac8c6a8da20b74e1b0e27820683c2238e02989bd"
NEW_SHA = "5b81eac41b625e58ad4b4f9cb168ff97bd85ed537bbf1c0b18e82a9c00514c0a"
EXPECTED_RELATIONS = {
    "RSE-0261": ("SER-0203", "ORG-0023"),
    "RSE-0262": ("SER-0204", "SER-0203"),
    "RSE-0263": ("SER-0037", "SER-0204"),
}
NEW_IDS = {"SER-0203", "SER-0204"}
CHANGED_ORIGINS = {"SER-0037", "SER-0118"}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def indexed(rows):
    by_id = {r["id"]: r for r in rows}
    assert len(by_id) == len(rows), "Identifiants dupliqués"
    return by_id

def comparable(a, strip_origins=False):
    a = copy.deepcopy(a)
    if strip_origins:
        for field in ("sector_origin", "level_origin"):
            a["classification"].pop(field, None)
    return a

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.output_dir.resolve()
    assert out != (root / "docs/data").resolve() and (root / "docs").resolve() not in out.parents, "Sortie privée uniquement"
    assert sha(args.base) == BASE_SHA, "Mauvaise version du maître 1.65"
    assert sha(args.candidate) == NEW_SHA, "Mauvaise version du maître 1.66"
    os.environ["SOURCE_DATE_EPOCH"] = str(int(dt.datetime(2026,12,2,tzinfo=dt.timezone.utc).timestamp()))
    before = build(args.base)
    after = build(args.candidate)
    b, a = indexed(before["authorities"]), indexed(after["authorities"])
    br, ar = indexed(before["relations"]), indexed(after["relations"])
    assert len(b) == 951 and len(a) == 953
    assert set(a) - set(b) == NEW_IDS and set(b) <= set(a)
    assert len(br) == 601 and len(ar) == 604
    assert set(ar) - set(br) == set(EXPECTED_RELATIONS) and set(br) <= set(ar)
    for ident in b:
        assert comparable(a[ident], ident in CHANGED_ORIGINS) == comparable(b[ident], ident in CHANGED_ORIGINS), f"Autorité modifiée hors périmètre : {ident}"
    for ident in br:
        expected = copy.deepcopy(br[ident])
        if ident == "RSE-0053":
            expected["type"] = "appartenance_ministerielle"
        assert ar[ident] == expected, f"Relation modifiée hors périmètre : {ident}"
    for ident, (src, dst) in EXPECTED_RELATIONS.items():
        assert ar[ident] == {"id":ident,"source":src,"target":dst,"type":"rattachement_service","start":"2010-01-13","end":None,"validation":"valide"}, ident
    for ident in NEW_IDS:
        x = a[ident]
        assert x["kind"] == "SER" and x["validation"]["established"] and x["presentation"]["visible"]
        assert x["classification"]["sector"] == "public" and x["classification"]["level"] == "national"
    assert {h["id"] for h in a["SER-0203"]["names"]["history"]} == {"HIS-SER-0097","HIS-SER-0098"}
    assert all(h["validation"] == "valide" and h["start"] == "2010-01-13" and h["end"] == "2021-01-01" for h in a["SER-0203"]["names"]["history"])
    for ident in CHANGED_ORIGINS:
        c = a[ident]["classification"]
        ids = set(c["level_origin"]["relation_ids"])
        assert set(EXPECTED_RELATIONS) <= ids and "RSE-0053" not in ids, ident
        assert c["level"] == "national" and c["sector"] == "public"
    for key in ("locations", "aliases"):
        assert before[key] == after[key], key
    assert after["totals"]["catalog_included"] == before["totals"]["catalog_included"] + 2
    assert after["totals"]["catalog_excluded"] == before["totals"]["catalog_excluded"]
    assert before["totals"]["service_level_unresolved_ids"] == after["totals"]["service_level_unresolved_ids"]
    assert before["totals"]["service_sector_unresolved_ids"] == after["totals"]["service_sector_unresolved_ids"]
    for field in ("service_sector_resolution", "service_level_resolution"):
        expected = dict(before["totals"][field])
        k = "public" if field == "service_sector_resolution" else "national"
        expected[k] += 2
        assert after["totals"][field] == expected, field
    old_sheets, new_sheets = parse_workbook(args.base), parse_workbook(args.candidate)
    for key in ("Affiliations_sources", "Correspondances_affiliations", "Organismes", "Relations", "Historique", "Localisations", "Statuts_historiques", "Fusions identifiants", "Qualification_echelons"):
        assert old_sheets.get(key) == new_sheets.get(key), f"Table maître modifiée : {key}"
    out.mkdir(parents=True, exist_ok=True)
    file = out / "organismes_166_CANDIDAT.json"
    file.write_text(json.dumps(after, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {"statut":"parite_reussie_non_publication","base_sha256":BASE_SHA,"candidate_sha256":NEW_SHA,
              "base_totals":before["totals"],"candidate_totals":after["totals"],
              "new_authorities":sorted(NEW_IDS),"new_relations":sorted(EXPECTED_RELATIONS),
              "relation_requalified":"RSE-0053","origins_changed":sorted(CHANGED_ORIGINS),
              "export_sha256":sha(file),"export_file":file.name,
              "limite":"Comparaison des deux maîtres avec le même exporteur et les mêmes assets ; pas de déploiement."}
    (out / "rapport_parite_166.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
