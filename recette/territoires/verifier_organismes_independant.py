"""Isoler la publication Organismes des recettes cartographiques historiques.

Une nouvelle version n'est admise que si son export a été qualifié séparément.
La parité G06 et le lien entre commissions et ressorts restent vérifiés.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAT = "docs/data/organismes.json"
ARCHIVE = ROOT / "recette/territoires/organismes_165_CANDIDAT.json"
REPORTS = {
    "1.66": ROOT / "recette/organismes/hierarchie-centrale-pilote/rapport_parite_166.json",
    "1.67": ROOT / "recette/organismes/hierarchie-historique/rapport_parite_167A.json",
    "1.67B1": ROOT / "recette/organismes/hierarchie-historique/rapport_parite_167B1.json",
}


def verify_organismes():
    raw = (ROOT / CAT).read_bytes()
    archived = ARCHIVE.read_bytes()
    data = json.loads(raw)
    manifest = json.loads((ROOT / "docs/data/manifest.json").read_bytes())["modules"]["organismes"]
    version = manifest.get("version_maitre")
    if raw == archived:
        if version != "1.65":
            raise ValueError("Version Organismes historique incohérente")
    else:
        if version not in REPORTS:
            raise ValueError("Version Organismes non qualifiée")
        report = json.loads(REPORTS[version].read_bytes())
        if hashlib.sha256(raw).hexdigest() != report["export_sha256"]:
            raise ValueError("Export Organismes différent de l'instantané qualifié")
        if data["provenance"]["source_sha256"] != report["candidate_sha256"]:
            raise ValueError("Provenance Organismes incohérente")
        if data["totals"] != report["candidate_totals"]:
            raise ValueError("Effectifs Organismes incohérents")
    expected = {"version_maitre": version,
                "source_sha256": data["provenance"]["source_sha256"],
                "relations": len(data["relations"])}
    for k, v in (("autorites", "authorities"), ("organismes", "organismes"),
                 ("services", "services"), ("autorites_visibles", "catalog_included"),
                 ("autorites_exclues", "catalog_excluded")):
        expected[k] = data["totals"][v]
    if any(manifest.get(k) != v for k, v in expected.items()):
        raise ValueError("Manifeste Organismes incohérent")
    registry = json.loads((ROOT / "docs/data/territoires/registre.json").read_bytes())
    old = {a["id"]: a for a in json.loads(archived)["authorities"]}
    new = {a["id"]: a for a in data["authorities"]}
    links = registry["catalogue_links"]
    if len(links) != manifest["ressorts_lies"]:
        raise ValueError("Effectif des autorités liées aux ressorts")
    for ident in links:
        if ident not in old or ident not in new:
            raise ValueError("Autorité territoriale manquante : " + ident)
        for field in ("kind", "names", "classification", "activity", "validation"):
            if new[ident][field] != old[ident][field]:
                raise ValueError("Autorité territoriale modifiée : " + ident + " " + field)
        if not new[ident]["presentation"]["visible"]:
            raise ValueError("Autorité territoriale masquée : " + ident)


def manifest_territoires_equal(actual, expected):
    # Le module Organismes est contrôlé indépendamment et intégralement.
    verify_organismes()
    def scoped(value):
        return dict(value, modules={k: v for k, v in value["modules"].items()
                                    if k != "organismes"})
    return scoped(actual) == scoped(expected)
