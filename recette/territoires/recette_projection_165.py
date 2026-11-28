#!/usr/bin/env python3
"""Recette en lecture seule du maître 1.65 contre la publication 1.63.
À lancer depuis la racine du dépôt. Aucun fichier dans docs/ n'est écrit.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

BASE = "38cd0c2967943eab31d3401e3777df2237f79aca"
BASE_SHA = "2e268a62f160df289ce3b85e078ea01deb888e005408beaebc37811cc9c50ad6"
CANDIDATE_SHA = "51fd60b9f0daaf4f93568007ac8c6a8da20b74e1b0e27820683c2238e02989bd"
NEW = {f"ORG-{n:04d}" for n in range(757, 773)}

def require(ok, message):
    if not ok:
        raise SystemExit("ECHEC : " + message)

def git_file(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"])

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def index(rows):
    by_id = {r["id"]: r for r in rows}
    require(len(by_id) == len(rows), "identifiants dupliqués")
    return by_id

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("reference_164c", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    root = Path.cwd()
    dest = a.output.resolve()
    require(not dest.is_relative_to((root / "docs").resolve()), "sortie interdite dans docs/")
    require(not dest.exists(), "sortie déjà existante")
    require(sha(a.original) == BASE_SHA, "empreinte du maître 1.63")
    require(sha(a.reference_164c) == "92cfb94983e90411d361b1357d93d216219f370ce7a2b1cc60e69221d6d4a3b6", "empreinte du maître 1.64c")
    require(sha(a.candidate) == CANDIDATE_SHA, "empreinte du maître 1.65")
    for path in ["scripts/export_organismes.py", "scripts/sector_inheritance.py", "scripts/level_inheritance.py"]:
        require((root / path).read_bytes() == git_file(path), "code différent de la base : " + path)
    public = json.loads(git_file("docs/data/organismes.json"))
    os.environ["SOURCE_DATE_EPOCH"] = str(int(dt.datetime.fromisoformat(public["provenance"]["exported_at_utc"]).timestamp()))
    sys.path.insert(0, str(root))
    from scripts.export_organismes import build
    before = build(a.original)
    # Le nom local du fichier n'est pas un attribut scientifique du contenu.
    before["provenance"]["source_filename"] = public["provenance"]["source_filename"]
    require(before == public, "parité intégrale avec la publication 1.63")
    prior = build(a.reference_164c)
    after = build(a.candidate)
    old, new = index(public["authorities"]), index(after["authorities"])
    require(set(new) - set(old) == NEW and set(old) <= set(new), "ensemble des nouvelles autorités")
    require(all(new[k] == old[k] for k in old), "non-régression des 935 autorités")
    require(all(new[k]["kind"] == "ORG" and new[k]["classification"]["type"] == "instance_consultative" for k in NEW), "type des 16 candidats")
    require(all(new[k]["presentation"]["visible"] and new[k]["validation"]["established"] for k in NEW - {"ORG-0772"}), "15 autorités proposées à la publication")
    require(not new["ORG-0772"]["presentation"]["visible"] and not new["ORG-0772"]["validation"]["established"], "commission spécialisée maintenue hors catalogue")
    # Conservation des identités, noms, dates et classifications du maître 1.64c.
    previous = index(prior["authorities"])
    require(set(previous) == set(new), "identifiants 1.64c conservés")
    for k in NEW:
        for field in ("id", "kind", "names", "classification", "identifiers", "geography", "usage"):
            require(new[k][field] == previous[k][field], f"{k} : {field} modifié")
        for field in ("active", "start", "end"):
            require(new[k]["activity"][field] == previous[k]["activity"][field], f"{k} : activité {field} modifiée")
    require(after["relations"] == prior["relations"], "relations 1.64c conservées")
    require(all(new[k]["usage"] == {"affiliations_linked": 0, "affiliations_validated": 0, "source_occurrences_linked": 0} for k in NEW), "aucune affiliation inventée")
    require(after["totals"]["authorities"] == 951 and after["totals"]["organismes"] == 751 and after["totals"]["services"] == 200 and after["totals"]["catalog_included"] == 698 and after["totals"]["catalog_excluded"] == 253, "effectifs")
    oldrel, newrel = index(public["relations"]), index(after["relations"])
    require(set(newrel) - set(oldrel) == {"REL-0345"} and all(newrel.get(k) == v for k,v in oldrel.items()), "relations existantes inchangées")
    r = newrel["REL-0345"]
    require((r["source"],r["target"],r["type"],r["start"],r["validation"]) == ("ORG-0770","ORG-0771","succession_institutionnelle","1995-03-14","valide"), "relation CSRA-CNRA")
    require(new["ORG-0770"]["activity"]["end"] == "1995-03-14", "cessation CSRA")
    history = new["ORG-0763"]["names"]["history"]
    require(len(history) == 1, "une seule variante historique CIRA Outre-mer")
    h = history[0]
    require((h["id"], h["label"], h["type"], h["start"], h["end"], h["validation"]) ==
            ("HIS-0144", "CIRA des départements d’outre-mer", "variante_denomination", None, None, "valide"),
            "forme d’usage ultramarine non datée")
    require(after["locations"] == public["locations"] and after["aliases"] == public["aliases"], "localisations et alias")
    for key in ("service_sector_resolution", "service_sector_unresolved_ids", "service_level_resolution", "service_level_unresolved_ids"):
        require(after["totals"][key] == public["totals"][key], key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PARITE 1.63 et RECETTE 1.65 : OK")
    print("951 autorités, 601 relations ; 698 visibles, 253 exclues")
    print("Projection NON PUBLIABLE : " + str(dest))

if __name__ == "__main__":
    main()
