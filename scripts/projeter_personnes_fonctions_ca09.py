#!/usr/bin/env python3
"""Simulation privée CA09.5I.4c.5b. Aucune écriture dans docs/data.
Usage : python scripts/projeter_personnes_fonctions_ca09.py --delta ... --out ...
Les attestations ne sont promues en validated qu'en mémoire pour la recette.
La sortie est une enveloppe NON VALIDE, non déployable directement.
"""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import sys

from valider_personnes_fonctions import validate

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def blob_sha(path):
    raw = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


# Liste fermée de régularisations du catalogue de référence.
# La normalisation ne valide pas en elle-même un alignement externe.
BNF_CORRECTIONS = (
    ("PER-000742", "055768342", "cb248148", "cb12587653w", "alignement_corrige"),
    ("PER-001482", "057483604", "130910220", "cb130910220", "prefixe_heurist_notice_a_confirmer"),
    ("PER-001515", "156532034", "16926260t", "cb16926260t", "prefixe_heurist_corrobore"),
)


def regulariser_bnf_base(p):
    """Copie de recette : exactement trois valeurs BnF modifiées, aucun autre champ."""
    result = copy.deepcopy(p)
    rows = result["authorities"]
    index = {a["id"]: a for a in rows}
    require(len(index) == len(rows), "PER dupliqué dans la base")
    changes = []
    for pid, ppn, old, new, qualification in BNF_CORRECTIONS:
        require(pid in index, "Autorité correctif absente : " + pid)
        ids = index[pid]["identifiers"]
        require(ids.get("idref") == ppn and ids.get("bnf") == old,
                "Précondition correctif BnF divergente : " + pid)
        require(not any(a["id"] != pid and a["identifiers"].get("bnf") == new for a in rows),
                "Collision BnF du correctif : " + new)
        ids["bnf"] = new
        changes.append({"person_id": pid, "field": "identifiers.bnf",
                        "before": old, "after": new, "qualification": qualification})
    restored = copy.deepcopy(result)
    restored_index = {a["id"]: a for a in restored["authorities"]}
    for change in changes:
        restored_index[change["person_id"]]["identifiers"]["bnf"] = change["before"]
    require(restored == p, "Différence hors liste fermée de régularisations BnF")
    return result, changes


# Liste fermée des références historiques dont le DOI absent est encodé "".
DOI_ABSENTS_BASE = (
    "heurist:1519:73:41587",
    "heurist:1519:73:41590",
    "heurist:1519:73:41608",
    "heurist:1519:73:41631",
    "heurist:1519:73:41640",
    "heurist:1519:73:41660",
    "heurist:1519:73:41673",
    "heurist:1519:73:41679",
    "heurist:1519:73:41789",
    "heurist:1519:73:41793",
    "heurist:1519:73:579",
    "heurist:1519:73:582",
    "heurist:1519:73:733",
    "heurist:1519:73:1042",
    "heurist:1519:73:1183",
    "heurist:1519:73:1332",
    "heurist:1519:73:1334",
    "heurist:1519:73:1440",
    "heurist:1519:73:1499",
    "heurist:1519:73:1569",
    "heurist:1519:73:3162",
    "heurist:1519:73:3163",
    "heurist:1519:73:3177",
    "heurist:1519:73:3178",
    "heurist:1519:73:3179",
    "heurist:1519:73:3180",
    "heurist:1519:73:3181",
    "heurist:1519:73:3261",
    "heurist:1519:73:3262",
    "heurist:1519:73:3263",
    "heurist:1519:73:4063",
    "heurist:1519:73:4064",
    "heurist:1519:73:4065",
    "heurist:1519:73:4066",
    "heurist:1519:73:4746",
    "heurist:1519:73:4747",
    "heurist:1519:73:4748",
    "heurist:1519:73:4749",
    "heurist:1519:73:4798",
    "heurist:1519:73:4799",
    "heurist:1519:73:4800",
)


def regulariser_doi_base(b):
    """Normalise uniquement les 41 DOI vides attestés dans le blob de base."""
    result = copy.deepcopy(b)
    rows = result["articles"]
    index = {a["id"]: a for a in rows}
    require(len(index) == len(rows), "Article dupliqué dans la base")
    expected = set(DOI_ABSENTS_BASE)
    observed = {a["id"] for a in rows if a.get("doi") == ""}
    require(observed == expected, "Liste des DOI vides divergente de la liste fermée")
    changes = []
    for aid in DOI_ABSENTS_BASE:
        index[aid]["doi"] = None
        changes.append({"article_id": aid, "field": "doi", "before": "", "after": None,
                        "qualification": "normalisation_valeur_absente"})
    restored = copy.deepcopy(result)
    restored_index = {a["id"]: a for a in restored["articles"]}
    for change in changes:
        restored_index[change["article_id"]]["doi"] = change["before"]
    require(restored == b, "Différence hors liste fermée de régularisations DOI")
    return result, changes


def project(p, b, delta):
    require(delta.get("status") == "CANDIDAT_NON_VALIDE", "Delta non visé attendu")
    require(p.get("schema_version") == "0.5.0", "Base Personnes 0.5 attendue")
    require(b.get("schema_version") == "0.1.0", "Base bibliographique 0.1 attendue")
    p, b = copy.deepcopy(p), copy.deepcopy(b)
    old_people, old_articles, old_links = (copy.deepcopy(p["authorities"]), copy.deepcopy(b["articles"]),
                                         copy.deepcopy(b["contributions"]))
    old_adlfi = copy.deepcopy(p["contributions"])
    people = {a["id"]: a for a in old_people}
    identities = {(k, v): a["id"] for a in old_people for k, v in a["identifiers"].items()}
    new_ids = set()
    for a in delta["authorities"]:
        require(a["id"] not in people, "Collision PER : " + a["id"])
        for k, v in a["identifiers"].items():
            require((k, v) not in identities, "Collision identifiant : " + k + " " + v)
            identities[(k, v)] = a["id"]
        require(a["contributions_count"] == 0, "Compteur AdlFI candidat")
        people[a["id"]] = a
        new_ids.add(a["id"])
        p["authorities"].append(copy.deepcopy(a))
    articles = {a["id"]: a for a in old_articles}
    dois = {a["doi"]: a["id"] for a in old_articles if a.get("doi")}
    urls = {a["url"]: a["id"] for a in old_articles if a.get("url")}
    reused, added = 0, 0
    for a in delta["articles"]:
        aid = a["id"]
        if aid in articles:
            require(articles[aid] == a, "Métadonnées divergentes : " + aid)
            reused += 1
            continue
        for key, index in (("doi", dois), ("url", urls)):
            value = a.get(key)
            if value:
                require(value not in index, "Collision " + key + " : " + value)
                index[value] = aid
        articles[aid] = a
        b["articles"].append(copy.deepcopy(a))
        added += 1
    triples = {(r["article_id"], r["person_id"], r["role"]) for r in old_links}
    for r in delta["contributions"]:
        key = (r["article_id"], r["person_id"], r["role"])
        require(r["person_id"] in new_ids, "Relation hors lot")
        require(r["article_id"] in articles, "Article absent")
        require(key not in triples, "Relation dupliquée")
        triples.add(key)
        b["contributions"].append(copy.deepcopy(r))
    f = {"schema_version": "0.1.0", "dataset": "adlfi-referentiels/personnes-fonctions",
         "publication_status": "PUBLIC_PILOT",
         "scope_note": "Simulation privée : attestations documentaires, non mandats.",
         "sources": copy.deepcopy(delta["sources"]), "attestations": []}
    for r in delta["attestations"]:
        require(r["validation"] == "candidate", "Attestation déjà promue")
        require(r["person_id"] in new_ids, "Attestation hors lot")
        require(r["institution_id"] is None and r["territory_id"] is None, "Alignement prématuré")
        f["attestations"].append(dict(r, validation="validated"))
    f["totals"] = {"sources": len(f["sources"]), "attestations": len(f["attestations"]),
                   "authorities": len({r["person_id"] for r in f["attestations"]})}
    p["schema_version"] = "0.6.0"
    p["totals"]["authorities"] = len(p["authorities"])
    p["scope_note"] = ("Catalogue pilote : autorités documentées par AdlFI, les articles de Gallia "
                       "et Gallia Préhistoire ou des attestations institutionnelles ; couverture non exhaustive.")
    b["totals"] = {"articles": len(b["articles"]), "contributions": len(b["contributions"]),
                   "authorities": len({r["person_id"] for r in b["contributions"]})}
    b["scope_note"] = "Corpus bibliographique pilote non exhaustif de Gallia et Gallia Préhistoire, export Heurist du 27 novembre 2026."
    validate(p, b, f)
    require(p["authorities"][:len(old_people)] == old_people, "Autorités antérieures altérées")
    require(p["contributions"] == old_adlfi, "Contributions AdlFI altérées")
    require(b["articles"][:len(old_articles)] == old_articles, "Articles antérieurs altérés")
    require(b["contributions"][:len(old_links)] == old_links, "Relations antérieures altérées")
    report = {"status": "CANDIDAT_NON_VALIDE", "personnes": p["totals"], "bibliographie": b["totals"],
              "fonctions": f["totals"], "articles_ajoutes": added, "articles_reutilises": reused,
              "roles_bibliographiques": dict(Counter(r["role"] for r in b["contributions"])),
              "par_revue": dict(Counter(a["journal"] for a in b["articles"])),
              "preservation_prefixes": True, "mandats": 0}
    # Ne pas exporter de statut validé : la simulation est exclusivement en mémoire.
    for r in f["attestations"]:
        r["validation"] = "candidate"
    for obj in (p, b, f):
        obj["publication_status"] = "CANDIDAT_NON_VALIDE"
    return {"status": "CANDIDAT_NON_VALIDE", "personnes": p, "personnes_articles": b,
            "personnes_fonctions": f, "rapport": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delta", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    require(not out.is_relative_to(ROOT / "docs"), "Sortie privée uniquement, hors docs")
    require(not out.exists(), "Le dossier de sortie doit être nouveau")
    d = read(args.delta)
    paths = {name: ROOT / "docs/data" / name for name in ("personnes.json", "personnes-articles.json")}
    for name, path in paths.items():
        require(blob_sha(path) == d["base_blobs"][name], "Blob de base divergent : " + name)
    people, corrections = regulariser_bnf_base(read(paths["personnes.json"]))
    bibliography, doi_corrections = regulariser_doi_base(read(paths["personnes-articles.json"]))
    result = project(people, bibliography, d)
    result["rapport"]["corrections_base_doi"] = doi_corrections
    result["rapport"]["nombre_doi_vides_normalises"] = len(doi_corrections)
    result["rapport"]["visa_correctif_doi"] = "EN_ATTENTE"
    result["rapport"]["corrections_base_bnf"] = corrections
    result["rapport"]["preservation_prefixes_reference"] = "base apres les trois corrections BnF et les 41 normalisations DOI explicites"
    result["rapport"]["visa_correctif_bnf"] = "EN_ATTENTE"
    # Contrôles de schéma sur copie temporaire, sans promotion persistante.
    from jsonschema import Draft202012Validator
    schema_errors = []
    for key, path in (
        ("personnes", ROOT / "recette/personnes/schemas/personnes-v06.schema.json"),
        ("personnes_articles", ROOT / "docs/schemas/personnes-articles.schema.json"),
        ("personnes_fonctions", ROOT / "recette/personnes/schemas/personnes-fonctions-v01.schema.json"),
    ):
        schema = read(path)
        Draft202012Validator.check_schema(schema)
        candidate = copy.deepcopy(result[key])
        candidate["publication_status"] = "PUBLIC_PILOT"
        if key == "personnes_fonctions":
            for r in candidate["attestations"]:
                r["validation"] = "validated"
        for error in Draft202012Validator(schema).iter_errors(candidate):
            location = "/".join(str(part) for part in error.absolute_path)
            schema_errors.append(f"{key}/{location}: {error.message}")
    require(not schema_errors, "Validation JSON Schema :\n" + "\n".join(schema_errors))
    result["rapport"]["json_schema_validation"] = "OK"
    out.mkdir(parents=True)
    (out / "projection_NON_VALIDE.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "rapport.json").write_text(json.dumps(result["rapport"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["rapport"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
