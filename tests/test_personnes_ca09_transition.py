"""Audit du passage CA09, avec delta synthétique et véritable base immuable."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from auditer_transition_personnes_ca09 import audit, read_base
from projeter_personnes_fonctions_ca09 import regulariser_bnf_base, regulariser_doi_base


class TestTransitionCA09(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_people = read_base("personnes.json")
        cls.base_articles = read_base("personnes-articles.json")

    def fixture(self):
        p, _ = regulariser_bnf_base(self.base_people)
        b, _ = regulariser_doi_base(self.base_articles)
        ids = [f"PER-{i:06d}" for i in range(1523, 1533)]
        p["authorities"].extend({"id": pid} for pid in ids)
        p["totals"]["authorities"] = 1532
        b["articles"].extend({"id": f"test-{i}"} for i in range(16))
        b["contributions"].extend({"person_id": ids[i % 3], "article_id": f"test-{i % 16}"}
                                  for i in range(17))
        b["totals"] = {"articles": 2334, "contributions": 4041, "authorities": 1516}
        f = {"sources": [{"id": f"test-{i}"} for i in range(9)],
             "attestations": [{"person_id": ids[i % 10], "institution_id": None, "territory_id": None}
                              for i in range(22)],
             "totals": {"sources": 9, "attestations": 22, "authorities": 10}}
        return p, b, f

    def audit(self, p, b, f):
        return audit(self.base_people, self.base_articles, p, b, f)

    def test_exact_conservation(self):
        p, b, f = self.fixture()
        before = copy.deepcopy((p, b, f))
        r = self.audit(p, b, f)
        self.assertEqual((p, b, f), before)
        self.assertEqual(r["preservation_historique"], "OK")
        self.assertEqual(len(r["corrections_bnf"]), 3)
        self.assertEqual(len(r["corrections_doi"]), 41)

    def test_unrelated_authority_change_refused(self):
        p, b, f = self.fixture()
        p["authorities"][0]["name"] = "Modification non autorisée"
        with self.assertRaisesRegex(ValueError, "autorités historiques"):
            self.audit(p, b, f)

    def test_other_article_change_refused(self):
        p, b, f = self.fixture()
        b["articles"][0]["title"] = "Modification non autorisée"
        with self.assertRaisesRegex(ValueError, "articles historiques"):
            self.audit(p, b, f)

    def test_corrected_value_change_refused(self):
        p, b, f = self.fixture()
        p["authorities"][741]["identifiers"]["bnf"] = "cb999999999"
        with self.assertRaisesRegex(ValueError, "autorités historiques"):
            self.audit(p, b, f)

    def test_historical_relation_change_refused(self):
        p, b, f = self.fixture()
        b["contributions"][0]["position_in_role"] += 1
        with self.assertRaisesRegex(ValueError, "Relations bibliographiques historiques"):
            self.audit(p, b, f)


if __name__ == "__main__":
    unittest.main()
