#!/usr/bin/env python3
"""Audit de transition CA09 : preuve de conservation des catalogues historiques.

Lecture du commit immuable de référence, comparaison avec la projection privée
ou, après visa, avec les fichiers effectivement publiés. Aucun fichier modifié.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess

from projeter_personnes_fonctions_ca09 import regulariser_bnf_base, regulariser_doi_base
from valider_catalogues_personnes import BASE_BLOBS

ROOT = Path(__file__).resolve().parents[1]
BASE_COMMIT = "c378b16e8ab4c608d2f5ea63ba6ad24cd4654f07"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def read_base(filename, root=ROOT):
    raw = subprocess.check_output(["git", "show", f"{BASE_COMMIT}:docs/data/{filename}"], cwd=root)
    sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(sha == BASE_BLOBS[filename], "Blob historique divergent : " + filename)
    return json.loads(raw)


def audit(base_people, base_articles, people, articles, functions):
    expected_people, corrections_bnf = regulariser_bnf_base(base_people)
    expected_articles, corrections_doi = regulariser_doi_base(base_articles)
    p0, b0 = len(base_people["authorities"]), len(base_articles["articles"])
    r0 = len(base_articles["contributions"])
    require(people["authorities"][:p0] == expected_people["authorities"],
            "Modification non autorisée des autorités historiques")
    require(people["contributions"] == base_people["contributions"],
            "Contributions AdlFI altérées")
    require(articles["articles"][:b0] == expected_articles["articles"],
            "Modification non autorisée des articles historiques")
    require(articles["contributions"][:r0] == base_articles["contributions"],
            "Relations bibliographiques historiques altérées")
    require(people["role_taxonomy"] == base_people["role_taxonomy"], "Taxonomie historique altérée")
    require(people["publication_sections"] == base_people["publication_sections"], "Sections historiques altérées")
    require(articles["source_sha256"] == base_articles["source_sha256"], "Provenance bibliographique altérée")
    new_people = people["authorities"][p0:]
    new_articles = articles["articles"][b0:]
    new_relations = articles["contributions"][r0:]
    require([a["id"] for a in new_people] == [f"PER-{i:06d}" for i in range(1523, 1533)],
            "Séquence PER candidate divergente")
    require((len(new_people), len(new_articles), len(new_relations)) == (10, 16, 17),
            "Effectifs du delta divergents")
    require({r["person_id"] for r in new_relations} <= {a["id"] for a in new_people},
            "Relations nouvelles hors lot")
    require({r["person_id"] for r in functions["attestations"]} == {a["id"] for a in new_people},
            "Périmètre des fonctions divergent")
    require(functions["totals"] == {"sources": 9, "attestations": 22, "authorities": 10},
            "Effectifs fonctionnels divergents")
    require(people["totals"] == {"authorities": 1532, "contributions": 1980, "notices": 1779},
            "Effectifs Personnes divergents")
    require(articles["totals"] == {"articles": 2334, "contributions": 4041, "authorities": 1516},
            "Effectifs bibliographiques divergents")
    require(all(r["institution_id"] is None and r["territory_id"] is None for r in functions["attestations"]),
            "Alignement prématuré")
    # Reconstruction exacte des préfixes avant correction : les empreintes historiques restent opposables.
    restored_people = copy.deepcopy(people["authorities"][:p0])
    restored_articles = copy.deepcopy(articles["articles"][:b0])
    by_per = {a["id"]: a for a in restored_people}
    by_article = {a["id"]: a for a in restored_articles}
    for c in corrections_bnf:
        require(by_per[c["person_id"]]["identifiers"]["bnf"] == c["after"], "Correction BnF divergente")
        by_per[c["person_id"]]["identifiers"]["bnf"] = c["before"]
    for c in corrections_doi:
        require(by_article[c["article_id"]]["doi"] is None, "Correction DOI divergente")
        by_article[c["article_id"]]["doi"] = c["before"]
    require(restored_people == base_people["authorities"], "Préfixe Personnes non reconstructible")
    require(restored_articles == base_articles["articles"], "Préfixe articles non reconstructible")
    return {"base_commit": BASE_COMMIT, "preservation_historique": "OK",
            "corrections_bnf": corrections_bnf, "corrections_doi": corrections_doi,
            "empreintes_historiques": {"authorities": fingerprint(restored_people),
                                       "articles": fingerprint(restored_articles),
                                       "contributions_adlfi": fingerprint(people["contributions"]),
                                       "contributions_bibliographiques": fingerprint(articles["contributions"][:r0])},
            "delta": {"authorities": len(new_people), "articles": len(new_articles), "contributions": len(new_relations),
                      "sources": len(functions["sources"]), "attestations": len(functions["attestations"])},
            "mandats": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, required=True)
    args = parser.parse_args()
    envelope = json.loads(args.projection.read_text(encoding="utf-8"))
    require(envelope.get("status") == "CANDIDAT_NON_VALIDE", "Projection privée attendue")
    require(envelope.get("rapport", {}).get("json_schema_validation") == "OK", "Rapport incomplet")
    from previsualiser_personnes_ca09 import prepare_projection
    prepare_projection(envelope)
    report = audit(read_base("personnes.json"), read_base("personnes-articles.json"),
                   envelope["personnes"], envelope["personnes_articles"], envelope["personnes_fonctions"])
    report["status"] = "CANDIDAT_NON_VALIDE"
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
