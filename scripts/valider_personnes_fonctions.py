"""Contrôle intercatalogues Personnes v0.6 (recette, sans publication).
Les attestations sont des observations documentaires, jamais des mandats.
Aucune dépendance externe ; compléter avec la validation JSON Schema en recette.
"""
from collections import Counter
import re
from urllib.parse import urlsplit

ROLES = frozenset({
    "director_explicit", "director_listed", "acting_director", "deputy_director",
    "honorary_director", "director_unqualified", "delegated_powers",
    "conservator", "assistant", "named_contact_unqualified",
})
ADMISSION_ROLES = ROLES - {"named_contact_unqualified"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def unique_index(rows, key, label):
    indexed = {}
    for row in rows:
        value = row.get(key)
        require(nonblank(value), f"{label} : identifiant vide")
        require(value not in indexed, f"{label} : identifiant dupliqué {value}")
        indexed[value] = row
    return indexed


def check_https(value):
    if not nonblank(value) or any(c.isspace() for c in value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
    except ValueError:
        return False


def validate(people, bibliography, functions, *, institution_ids=None, territory_ids=None, editorial_ids=None, complementary_ids=None):
    """Refuse toute admission sans preuve et toute référence orpheline.

    Les cibles institutionnelles/territoriales non résolues restent nulles.
    Une cible renseignée exige la liste contrôlée du référentiel correspondant.
    Retourne les effectifs du catalogue fonctionnel après validation.
    """
    require(people.get("schema_version") in {"0.6.0", "0.7.0", "0.8.0"}, "Version Personnes attendue : 0.6.0/0.7.0/0.8.0")
    require(people.get("publication_status") == "PUBLIC_PILOT", "Statut Personnes")
    require(bibliography.get("publication_status") == "PUBLIC_PILOT", "Statut bibliographique")
    require(functions.get("schema_version") == "0.1.0", "Version fonctions")
    require(functions.get("dataset") == "adlfi-referentiels/personnes-fonctions", "Jeu fonctions")
    require(functions.get("publication_status") == "PUBLIC_PILOT", "Statut fonctions")
    require(nonblank(functions.get("scope_note")), "Périmètre fonctions")
    authorities = unique_index(people["authorities"], "id", "PER")
    editorial_ids = set(editorial_ids or ())
    require(editorial_ids <= set(authorities), "Autorité éditoriale orpheline")
    complementary_ids = set(complementary_ids or ())
    require(complementary_ids <= set(authorities), "Autorité institutionnelle complémentaire orpheline")
    ppns = set()
    sans_idref = set()
    externes = set()
    for pid, row in authorities.items():
        if people["schema_version"] in {"0.7.0", "0.8.0"}:
            for referentiel, value in row.get("identifiers", {}).items():
                require(nonblank(value), f"Identifiant externe vide : {pid}")
                key = (referentiel, value.casefold())
                require(key not in externes, f"Identifiant externe dupliqué : {referentiel} {value}")
                externes.add(key)
        require(matches(r"PER-[0-9]{6}", pid), f"PER mal formé : {pid}")
        ppn = row.get("identifiers", {}).get("idref")
        if ppn is None:
            require(people["schema_version"] == "0.7.0" and pid in complementary_ids
                    and bool(row.get("identifiers")) and "idref" not in row["identifiers"],
                    f"IdRef obligatoire hors admission HIST08 qualifiée : {pid}")
            sans_idref.add(pid)
        else:
            require(matches(r"[0-9]{8}[0-9X]", ppn), f"IdRef invalide : {pid}")
            require(ppn not in ppns, f"IdRef dupliqué : {ppn}")
            ppns.add(ppn)
    adlfi = Counter()
    for row in people["contributions"]:
        pid = row["person_id"]
        require(pid in authorities, f"Contribution AdlFI orpheline : {pid}")
        adlfi[pid] += 1
    articles = unique_index(bibliography["articles"], "id", "Article")
    bibliographic = set()
    for row in bibliography["contributions"]:
        pid = row["person_id"]
        require(pid in authorities, f"Relation bibliographique orpheline : {pid}")
        require(row["article_id"] in articles, "Article orphelin")
        require(row.get("role") in {"auteur", "collaborateur"}, "Rôle bibliographique")
        bibliographic.add(pid)
    sources = unique_index(functions["sources"], "id", "Source")
    for sid, source in sources.items():
        require(nonblank(source.get("citation")), f"Référence bibliographique vide : {sid}")
        require(check_https(source.get("url")), f"URL source invalide : {sid}")
        year = source.get("publication_year")
        require(type(year) is int and 1 <= year <= 9999, f"Millésime source invalide : {sid}")
        if "evidence_group" in source:
            require(nonblank(source["evidence_group"]), f"Groupe documentaire vide : {sid}")
    attestations = unique_index(functions["attestations"], "id", "Attestation")
    functional = set()
    qualified = set()
    for aid, row in attestations.items():
        require(matches(r"(TERR|NAT)-CA09-A-[0-9]{4}", aid), f"Clé attestation invalide : {aid}")
        pid = row.get("person_id")
        require(pid in authorities, f"Attestation PER orpheline : {aid}")
        require(row.get("source_id") in sources, f"Source orpheline : {aid}")
        require(row.get("validation") == "validated", f"Attestation non validée : {aid}")
        for field in ("page", "source_name", "source_scope"):
            require(nonblank(row.get(field)), f"{field} manquant : {aid}")
        role = row.get("function_code")
        require(role in ROLES, f"Fonction inconnue : {aid}")
        require("series" in row and row["series"] in ("P", "H", "national", None), f"Série invalide : {aid}")
        for field, targets in (("institution_id", institution_ids), ("territory_id", territory_ids)):
            require(field in row, f"{field} absent : {aid}")
            target = row[field]
            if target is not None:
                require(nonblank(target), f"{field} vide : {aid}")
                if field == "institution_id":
                    require(matches(r"(ORG|SER)-[0-9]{4}", target), f"Institution mal formée : {aid}")
                require(targets is not None and target in targets, f"{field} non contrôlé ou orphelin : {aid}")
        require(not ({"start", "end", "mandate_start", "mandate_end", "appointment_date", "cessation_date"} & row.keys()),
                f"Date de mandat interdite dans une attestation : {aid}")
        functional.add(pid)
        if role in ADMISSION_ROLES:
            qualified.add(pid)
    for pid, row in authorities.items():
        count = row.get("contributions_count")
        require(type(count) is int and count == adlfi[pid], f"Compteur AdlFI incohérent : {pid}")
        if pid in sans_idref:
            require(count == 0 and pid not in bibliographic, f"IdRef obligatoire pour les contributions et relations bibliographiques : {pid}")
        require(pid in adlfi or pid in bibliographic or pid in qualified or pid in editorial_ids or pid in complementary_ids, f"Autorité sans preuve admissible : {pid}")
    totals = {"sources": len(sources), "attestations": len(attestations), "authorities": len(functional)}
    require(functions.get("totals") == totals, "Effectifs fonctions incohérents")
    require(people.get("totals") == {"authorities": len(authorities), "contributions": len(people["contributions"]),
                                     "notices": len({r["handle"] for r in people["contributions"]})},
            "Effectifs Personnes incohérents")
    return totals
