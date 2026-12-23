"""Contrat v0.6 préparatoire. La projection publique reste en v0.5 à ce jalon."""
import copy
import subprocess
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from valider_personnes_fonctions import validate, ROLES, ADMISSION_ROLES
from auditer_transition_personnes_ca09 import read_base


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def empty_functions():
    return {
        "schema_version": "0.1.0", "dataset": "adlfi-referentiels/personnes-fonctions",
        "publication_status": "PUBLIC_PILOT", "scope_note": "Fixture de test",
        "totals": {"sources": 0, "attestations": 0, "authorities": 0},
        "sources": [], "attestations": [],
    }


def fixture():
    # Valeurs fictives, aucune autorité publique ajoutée.
    pid = "PER-999999"
    p = {
        "schema_version": "0.6.0", "publication_status": "PUBLIC_PILOT",
        "totals": {"authorities": 1, "contributions": 0, "notices": 0},
        "authorities": [{"id": pid, "identifiers": {"idref": "999999999"}, "contributions_count": 0}],
        "contributions": [],
    }
    b = {"publication_status": "PUBLIC_PILOT", "articles": [], "contributions": []}
    f = empty_functions()
    f["sources"] = [{"id": "test-source", "citation": "Source fictive, 1952, p. 1",
                     "url": "https://example.org/source", "publication_year": 1952}]
    f["attestations"] = [{
        "id": "TERR-CA09-A-9999", "person_id": pid, "source_id": "test-source", "page": "1",
        "source_name": "A. Exemple", "function_code": "director_listed",
        "source_scope": "Ressort fictif", "series": "P", "institution_id": None,
        "territory_id": None, "validation": "validated",
    }]
    f["totals"] = {"sources": 1, "attestations": 1, "authorities": 1}
    return p, b, f


class TestFonctionsContract(unittest.TestCase):
    def test_staged_schema_preserves_authority_shape(self):
        old = json.loads(subprocess.check_output(["git", "show", "dde1873d7bca3c6ca91c2b98061877cb50bdf415:docs/schemas/personnes.schema.json"], cwd=ROOT))
        new = load("recette/personnes/schemas/personnes-v06.schema.json")
        old["properties"]["schema_version"]["const"] = "0.6.0"
        old["description"] = new["description"]
        old["$defs"]["authority"]["properties"]["contributions_count"]["description"] = (
            new["$defs"]["authority"]["properties"]["contributions_count"]["description"]
        )
        self.assertEqual(old, new)

    def test_role_taxonomy_synchronized(self):
        s = load("recette/personnes/schemas/personnes-fonctions-v01.schema.json")
        self.assertEqual(set(s["$defs"]["attestation"]["properties"]["function_code"]["enum"]), ROLES)
        self.assertNotIn("named_contact_unqualified", ADMISSION_ROLES)
        self.assertFalse(s["$defs"]["attestation"]["additionalProperties"])
        self.assertNotIn("mandate_start", s["$defs"]["attestation"]["properties"])

    def test_existing_catalogues_admissible_without_functions(self):
        p = read_base("personnes.json")
        b = read_base("personnes-articles.json")
        # Projection en mémoire uniquement : les données et le schéma publics ne changent pas.
        p["schema_version"] = "0.6.0"
        self.assertEqual(validate(p, b, empty_functions()),
                         {"sources": 0, "attestations": 0, "authorities": 0})

    def test_function_only_admission(self):
        self.assertEqual(validate(*fixture()), {"sources": 1, "attestations": 1, "authorities": 1})

    def test_no_proof(self):
        p, b, _ = fixture()
        with self.assertRaisesRegex(ValueError, "sans preuve"):
            validate(p, b, empty_functions())

    def test_unqualified_mention_not_admission(self):
        p, b, f = fixture()
        f["attestations"][0]["function_code"] = "named_contact_unqualified"
        with self.assertRaisesRegex(ValueError, "sans preuve"):
            validate(p, b, f)

    def test_unqualified_mention_with_bibliography(self):
        p, b, f = fixture()
        f["attestations"][0]["function_code"] = "named_contact_unqualified"
        b["articles"] = [{"id": "test-article"}]
        b["contributions"] = [{"article_id": "test-article", "person_id": "PER-999999", "role": "auteur"}]
        validate(p, b, f)

    def test_orphans_and_missing_fields(self):
        cases = [
            ("person_id", "PER-000000", "PER orpheline"),
            ("source_id", "inconnue", "Source orpheline"),
            ("validation", "candidate", "non validée"),
            ("page", "", "page manquant"),
            ("source_name", "  ", "source_name manquant"),
            ("source_scope", "", "source_scope manquant"),
            ("function_code", "auteur", "Fonction inconnue"),
            ("series", "X", "Série invalide"),
            ("institution_id", "SER-9999", "institution_id non contrôlé"),
            ("territory_id", "fictif", "territory_id non contrôlé"),
            ("mandate_start", "1952", "Date de mandat"),
        ]
        for key, value, message in cases:
            with self.subTest(key=key):
                p, b, f = fixture()
                f["attestations"][0][key] = value
                with self.assertRaisesRegex(ValueError, message):
                    validate(p, b, f)

    def test_resolved_targets(self):
        p, b, f = fixture()
        f["attestations"][0].update(institution_id="SER-9999", territory_id="fictif")
        validate(p, b, f, institution_ids={"SER-9999"}, territory_ids={"fictif"})

    def test_invalid_source(self):
        for key, value in (("citation", ""), ("url", "javascript:alert(1)"), ("publication_year", True)):
            with self.subTest(key=key):
                p, b, f = fixture()
                f["sources"][0][key] = value
                with self.assertRaises(ValueError):
                    validate(p, b, f)

    def test_duplicate_keys(self):
        for key in ("sources", "attestations"):
            with self.subTest(key=key):
                p, b, f = fixture()
                f[key].append(copy.deepcopy(f[key][0]))
                with self.assertRaisesRegex(ValueError, "dupliqué"):
                    validate(p, b, f)

    def test_duplicate_ppn(self):
        p, b, f = fixture()
        p["authorities"].append(dict(p["authorities"][0], id="PER-999998"))
        with self.assertRaisesRegex(ValueError, "IdRef dupliqué"):
            validate(p, b, f)

    def test_counters_independent(self):
        p, b, f = fixture()
        p["authorities"][0]["contributions_count"] = 1
        with self.assertRaisesRegex(ValueError, "Compteur AdlFI"):
            validate(p, b, f)
        p, b, f = fixture()
        f["totals"]["attestations"] = 2
        with self.assertRaisesRegex(ValueError, "Effectifs fonctions"):
            validate(p, b, f)


if __name__ == "__main__":
    unittest.main()
