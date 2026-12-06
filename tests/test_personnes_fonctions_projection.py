"""Recette synthétique de la simulation privée, sans données nominatives CA09."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from projeter_personnes_fonctions_ca09 import (project, regulariser_bnf_base, BNF_CORRECTIONS,
                                             regulariser_doi_base, DOI_ABSENTS_BASE)


def fixture():
    pid = "PER-000001"
    new = "PER-000002"
    people = {"schema_version": "0.5.0", "publication_status": "PUBLIC_PILOT",
              "authorities": [{"id": pid, "identifiers": {"idref": "111111111"}, "contributions_count": 1}],
              "contributions": [{"person_id": pid, "handle": "test-notice"}],
              "totals": {"authorities": 1, "contributions": 1, "notices": 1}}
    article = {"id": "test-article", "journal": "gallia", "doi": "10.0000/test", "url": "https://example.org/article"}
    bibliography = {"schema_version": "0.1.0", "publication_status": "PUBLIC_PILOT",
                    "articles": [article], "contributions": [{"article_id": article["id"], "person_id": pid,
                                                               "role": "auteur", "position_in_role": 1}],
                    "totals": {"articles": 1, "contributions": 1, "authorities": 1}}
    delta = {"status": "CANDIDAT_NON_VALIDE", "authorities": [
        {"id": new, "identifiers": {"idref": "222222222"}, "contributions_count": 0}],
        "articles": [copy.deepcopy(article)],
        "contributions": [{"article_id": article["id"], "person_id": new, "role": "auteur", "position_in_role": 2}],
        "sources": [{"id": "test-source", "citation": "Source fictive, 1952, p. 1",
                     "url": "https://example.org/source", "publication_year": 1952}],
        "attestations": [{"id": "TERR-CA09-A-9999", "person_id": new, "source_id": "test-source",
                          "page": "1", "source_name": "A. Exemple", "source_scope": "Ressort fictif",
                          "function_code": "director_listed", "series": "P", "institution_id": None,
                          "territory_id": None, "validation": "candidate"}]}
    return people, bibliography, delta


class TestProjectionCA09(unittest.TestCase):
    def test_reuse_article_and_keep_base(self):
        p, b, d = fixture()
        before = copy.deepcopy((p, b, d))
        result = project(p, b, d)
        self.assertEqual((p, b, d), before)
        self.assertEqual(result["personnes"]["authorities"][:1], p["authorities"])
        self.assertEqual(result["personnes_articles"]["articles"], b["articles"])
        self.assertEqual(result["personnes_articles"]["contributions"][:1], b["contributions"])
        self.assertEqual(result["rapport"]["articles_reutilises"], 1)
        self.assertEqual(result["rapport"]["bibliographie"]["contributions"], 2)
        self.assertEqual(result["personnes_fonctions"]["attestations"][0]["validation"], "candidate")
        self.assertTrue(all(result[k]["publication_status"] == "CANDIDAT_NON_VALIDE"
                            for k in ("personnes", "personnes_articles", "personnes_fonctions")))

    def test_function_only(self):
        p, b, d = fixture()
        d["articles"] = []
        d["contributions"] = []
        result = project(p, b, d)
        self.assertEqual(result["rapport"]["personnes"]["authorities"], 2)
        self.assertEqual(result["rapport"]["bibliographie"]["authorities"], 1)

    def test_unqualified_only_refused(self):
        p, b, d = fixture()
        d["articles"], d["contributions"] = [], []
        d["attestations"][0]["function_code"] = "named_contact_unqualified"
        with self.assertRaisesRegex(ValueError, "sans preuve"):
            project(p, b, d)

    def test_differing_metadata_refused(self):
        p, b, d = fixture()
        d["articles"][0]["journal"] = "gallia_prehistoire"
        with self.assertRaisesRegex(ValueError, "Métadonnées divergentes"):
            project(p, b, d)

    def test_ppn_collision_refused(self):
        p, b, d = fixture()
        d["authorities"][0]["identifiers"]["idref"] = p["authorities"][0]["identifiers"]["idref"]
        with self.assertRaisesRegex(ValueError, "Collision identifiant"):
            project(p, b, d)

    def test_doi_collision_refused(self):
        p, b, d = fixture()
        d["articles"][0]["id"] = "autre-id"
        with self.assertRaisesRegex(ValueError, "Collision doi"):
            project(p, b, d)

    def test_already_promoted_refused(self):
        p, b, d = fixture()
        d["attestations"][0]["validation"] = "validated"
        with self.assertRaisesRegex(ValueError, "déjà promue"):
            project(p, b, d)



class TestRegularisationBNF(unittest.TestCase):
    def base(self):
        return {"authorities": [
            {"id": pid, "identifiers": {"idref": ppn, "bnf": old}, "other": "conserve"}
            for pid, ppn, old, _, _ in BNF_CORRECTIONS
        ] + [{"id": "PER-999999", "identifiers": {"idref": "999999999"}}],
                "contributions": [{"person_id": "PER-999999"}]}

    def test_exact_three_changes(self):
        p = self.base()
        before = copy.deepcopy(p)
        corrected, changes = regulariser_bnf_base(p)
        self.assertEqual(p, before)
        self.assertEqual(len(changes), 3)
        expected = copy.deepcopy(before)
        for row, (_, _, _, new, _) in zip(expected["authorities"], BNF_CORRECTIONS):
            row["identifiers"]["bnf"] = new
        self.assertEqual(corrected, expected)
        self.assertIn("a_confirmer", changes[1]["qualification"])

    def test_unexpected_old_value_refused(self):
        p = self.base()
        p["authorities"][0]["identifiers"]["bnf"] = "cb999999999"
        with self.assertRaisesRegex(ValueError, "Précondition"):
            regulariser_bnf_base(p)

    def test_collision_refused(self):
        p = self.base()
        p["authorities"][-1]["identifiers"]["bnf"] = BNF_CORRECTIONS[0][3]
        with self.assertRaisesRegex(ValueError, "Collision BnF"):
            regulariser_bnf_base(p)



class TestRegularisationDOI(unittest.TestCase):
    def base(self):
        return {"articles": [{"id": aid, "doi": "", "title": "Titre fictif"}
                             for aid in DOI_ABSENTS_BASE] + [
                    {"id": "test-null", "doi": None}, {"id": "test-doi", "doi": "10.0000/test"}],
                "contributions": [{"article_id": DOI_ABSENTS_BASE[0], "person_id": "PER-999999"}]}

    def test_exact_41_changes(self):
        b = self.base()
        before = copy.deepcopy(b)
        corrected, changes = regulariser_doi_base(b)
        self.assertEqual(len(DOI_ABSENTS_BASE), 41)
        self.assertEqual(len(set(DOI_ABSENTS_BASE)), 41)
        self.assertEqual(len(changes), 41)
        self.assertEqual(b, before)
        expected = copy.deepcopy(before)
        for row in expected["articles"][:41]:
            row["doi"] = None
        self.assertEqual(corrected, expected)
        self.assertTrue(all(c["field"] == "doi" and c["before"] == "" and c["after"] is None
                            for c in changes))

    def test_unexpected_empty_doi_refused(self):
        b = self.base()
        b["articles"].append({"id": "unexpected", "doi": ""})
        with self.assertRaisesRegex(ValueError, "liste fermée"):
            regulariser_doi_base(b)

    def test_changed_doi_refused(self):
        b = self.base()
        b["articles"][0]["doi"] = "10.0000/found"
        with self.assertRaisesRegex(ValueError, "liste fermée"):
            regulariser_doi_base(b)

    def test_real_base_exact_changes(self):
        import json
        from auditer_transition_personnes_ca09 import read_base
        b = read_base("personnes-articles.json")
        corrected, changes = regulariser_doi_base(b)
        self.assertEqual(len(changes), 41)
        self.assertEqual(corrected["totals"], b["totals"])
        self.assertEqual(corrected["contributions"], b["contributions"])
        self.assertFalse(any(a["doi"] == "" for a in corrected["articles"]))
        self.assertEqual(sum(a["doi"] is None for a in corrected["articles"]),
                         sum(a["doi"] is None for a in b["articles"]) + 41)


if __name__ == "__main__":
    unittest.main()
