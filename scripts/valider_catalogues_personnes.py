#!/usr/bin/env python3
"""Validation exhaustive des catalogues Personnes publiés.

Le mode transitoire --recette-base-ca09 est limité aux deux blobs historiques
identifiés : corrections documentées en mémoire, sans modification de fichiers.
Après basculement, la CI doit appeler ce script sans option.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from projeter_personnes_fonctions_ca09 import (
    blob_sha, regulariser_bnf_base, regulariser_doi_base,
)
from valider_personnes_fonctions import validate
from valider_hist07_public import validate_public
from valider_personnes_hist08 import validate_hist08
from projeter_personnes_chronologie_adlfi import SOURCE, PUBLICATION_SOURCE, SCOPE, operation_year

ROOT = Path(__file__).resolve().parents[1]
BASE_BLOBS = {
    "personnes.json": "3430d0640594279310a0e4455ac42759d0532416",
    "personnes-articles.json": "493816b7354ffa80509d3727a3a90275ed9f8f22",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def schema_errors(obj, path):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = read(path)
    Draft202012Validator.check_schema(schema)
    return [f"{path.name}/{'/'.join(map(str, e.absolute_path))}: {e.message}"
            for e in Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(obj)]


def check_manifest(module, people, bibliography, functions):
    require(module["data"] == "data/personnes.json", "Manifeste Personnes : chemin")
    require(module["data_schema"] == people["schema_version"], "Manifeste Personnes : version")
    require([module[k] for k in ("autorites_validees", "contributions_adlfi", "notices_adlfi")]
            == [people["totals"][k] for k in ("authorities", "contributions", "notices")],
            "Manifeste Personnes : effectifs")
    b = module["articles_lies"]
    require(b["data"] == "data/personnes-articles.json" and b["data_schema"] == bibliography["schema_version"],
            "Manifeste bibliographique : contrat")
    require([b[k] for k in ("articles", "contributions", "autorites_reliees")]
            == [bibliography["totals"][k] for k in ("articles", "contributions", "authorities")],
            "Manifeste bibliographique : effectifs")
    roles = Counter(r["role"] for r in bibliography["contributions"])
    require((b["auteurs"], b["collaborateurs"]) == (roles["auteur"], roles["collaborateur"]),
            "Manifeste bibliographique : rôles")
    require(b["par_revue"] == dict(Counter(a["journal"] for a in bibliography["articles"])),
            "Manifeste bibliographique : revues")
    if functions is not None:
        f = module["fonctions_liees"]
        require(f["data"] == "data/personnes-fonctions.json" and f["data_schema"] == functions["schema_version"],
                "Manifeste fonctions : contrat")
        require([f[k] for k in ("sources", "attestations", "autorites_reliees")]
                == [functions["totals"][k] for k in ("sources", "attestations", "authorities")],
                "Manifeste fonctions : effectifs")
    else:
        require("fonctions_liees" not in module, "Manifeste fonctions prématuré")


def validate_adlfi_chronologie(payload, people, module):
    """Le schéma est contrôlé en amont ; ici, jointure, provenance et effectifs."""
    require(payload["source"] == SOURCE and payload["publication_source"] == PUBLICATION_SOURCE,
            "Chronologie AdlFI : provenance")
    expected = {(r["handle"], r["notice"]["url"]) for r in people["contributions"]
                if r["journal"] == "adlfi"}
    rows = payload["notices"]
    observed = {(r["handle"], r["url"]) for r in rows}
    require(observed == expected and len(rows) == len(expected) and
            len({r["handle"] for r in rows}) == len(rows) and
            len({r["url"] for r in rows}) == len(rows),
            "Chronologie AdlFI : jointure ou doublon")
    require(payload["totals"]["notices"] == len(rows) == people["totals"]["notices"],
            "Chronologie AdlFI : effectifs")
    require(all(r["operation_year"] == operation_year(r["subtitle"]) for r in rows),
            "Chronologie AdlFI : date de terrain incohérente avec le sous-titre")
    dated = sum(r["operation_year"] is not None for r in rows)
    require(payload["totals"] == {"notices":len(rows),"operation_dated":dated,
                                   "operation_undated":len(rows)-dated}, "Chronologie AdlFI : dates")
    require(module == {"status":"pilote","data":"data/personnes-chronologie-adlfi.json",
                       "data_schema":payload["schema_version"],"source":SOURCE["label"],
                       "source_sha256":SOURCE["sha256"],
                       "publication_source_sha256":PUBLICATION_SOURCE["sha256"],"notices":len(rows),
                       "operation_dated":dated,"operation_undated":len(rows)-dated,
                       "perimetre":SCOPE},
            "Chronologie AdlFI : manifeste")


def check(root=ROOT, transitional=False):
    data = root / "docs/data"
    schemas = root / "docs/schemas"
    people = read(data / "personnes.json")
    bibliography = read(data / "personnes-articles.json")
    module = read(data / "manifest.json")["modules"]["personnes"]
    if transitional:
        require(people["schema_version"] == "0.5.0", "Mode transitoire réservé à la version 0.5")
        for filename, sha in BASE_BLOBS.items():
            require(blob_sha(data / filename) == sha, "Base transitoire divergente : " + filename)
        require(not (data / "personnes-fonctions.json").exists(), "Catalogue fonctionnel prématuré")
        check_manifest(module, people, bibliography, None)
        people, bnf = regulariser_bnf_base(people)
        bibliography, doi = regulariser_doi_base(bibliography)
        errors = schema_errors(people, schemas / "personnes.schema.json")
        errors += schema_errors(bibliography, schemas / "personnes-articles.schema.json")
        require(not errors, "\n".join(errors))
        people["schema_version"] = "0.6.0"
        functions = {"schema_version": "0.1.0", "dataset": "adlfi-referentiels/personnes-fonctions",
                     "publication_status": "PUBLIC_PILOT", "scope_note": "Recette de la base historique",
                     "totals": {"sources": 0, "attestations": 0, "authorities": 0},
                     "sources": [], "attestations": []}
        errors = schema_errors(people, root / "recette/personnes/schemas/personnes-v06.schema.json")
        errors += schema_errors(functions, root / "recette/personnes/schemas/personnes-fonctions-v01.schema.json")
        require(not errors, "\n".join(errors))
        validate(people, bibliography, functions)
        return {"mode": "RECETTE_TRANSITOIRE_NON_PUBLIEE", "bnf": len(bnf), "doi": len(doi),
                "personnes": people["totals"], "bibliographie": bibliography["totals"]}
    require(people.get("schema_version") in {"0.6.0", "0.7.0", "0.8.0"}, "Version Personnes publique non qualifiée")
    functions = read(data / "personnes-fonctions.json")
    errors = schema_errors(people, schemas / "personnes.schema.json")
    errors += schema_errors(bibliography, schemas / "personnes-articles.schema.json")
    errors += schema_errors(functions, schemas / "personnes-fonctions.schema.json")
    require(not errors, "\n".join(errors))
    # Les cibles non nulles nécessiteront un résolveur explicite des deux référentiels.
    # Pour le pilote, refuser de les admettre sans contrôle plutôt que les ignorer.
    editorial_ids = None
    if "fonctions_editoriales" in module or "relations_institutionnelles" in module:
        ed = read(data / "personnes-fonctions-editoriales.json")
        rel = read(data / "personnes-relations-institutionnelles.json")
        org = read(data / "organismes.json")
        editorial_ids = validate_public(people, ed, rel, org)
        for key, payload, expected in (
            ("fonctions_editoriales", ed, {"attestations":ed["totals"]["attestations"],"mandats":ed["totals"]["mandats"],"autorites_reliees":ed["totals"]["autorites"]}),
            ("relations_institutionnelles", rel, {"relations":rel["totals"]["relations"],"emplois":rel["totals"]["employment"],"affiliations":rel["totals"]["affiliation"],"autorites_reliees":rel["totals"]["authorities"],"organismes_relies":rel["totals"]["organisations"]}),
        ):
            require(module[key]["data_schema"] == payload["schema_version"] and all(module[key][k] == v for k,v in expected.items()), "Manifeste HIST07 : " + key)
    hist_path = data / "personnes-fonctions-complementaires.json"
    complementary_ids = None
    require(hist_path.exists() == ("fonctions_complementaires" in module), "Manifeste HIST08 : présence")
    if hist_path.exists():
        hist = read(hist_path)
        org = read(data / "organismes.json")
        complementary_ids = validate_hist08(hist, people, org, read(schemas / "personnes-fonctions-complementaires.schema.json"))
        h = module["fonctions_complementaires"]
        require(h["status"] == "pilote" and h["data"] == "data/personnes-fonctions-complementaires.json" and h["data_schema"] == hist["schema_version"], "Manifeste HIST08 : contrat")
        require([h[k] for k in ("lignes", "autorites_reliees", "directions", "compositions")] == [hist["totals"][k] for k in ("lignes", "autorites", "directions", "compositions")], "Manifeste HIST08 : effectifs")
    chrono_path = data / "personnes-chronologie-adlfi.json"
    require(chrono_path.exists() == ("chronologie_notices" in module), "Chronologie AdlFI : présence")
    if chrono_path.exists():
        chronology = read(chrono_path)
        errors = schema_errors(chronology, schemas / "personnes-chronologie-adlfi.schema.json")
        require(not errors, "\n".join(errors))
        validate_adlfi_chronologie(chronology, people, module["chronologie_notices"])
    validate(people, bibliography, functions, editorial_ids=editorial_ids, complementary_ids=complementary_ids)
    check_manifest(module, people, bibliography, functions)
    return {"mode": "PUBLIC_STRICT", "personnes": people["totals"],
            "bibliographie": bibliography["totals"], "fonctions": functions["totals"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recette-base-ca09", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(transitional=args.recette_base_ca09), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
