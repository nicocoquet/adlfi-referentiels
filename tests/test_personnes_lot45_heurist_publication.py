"""Lot Heurist de 45 autorités : contrôle de la publication et non-régression.

Le jeu de données public ne contient pas les matrices Heurist de qualification.
Contrôle par SHA-256 canonique des 45 PER, 38 articles et 115 relations.
"""
import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

from hist08_21_snapshot import historical_authorities
from hist08_31_snapshot import historical_contributions

ROOT = Path(__file__).resolve().parents[1]
FINGERPRINTS = {
    "people": "88908ce289fe458378d2e90b0a867e6a07dcbfa0bab128ec138adb574d8b09e4",
    "articles": "3cf5bb7662d11804352fa507e8c5efc782e491245b72d7ec7d47b19a2bd3f635",
    "relations": "c7bff3b4c96c2dae4adf92e02409e7e3d98eab0a0b0a9a64678da23815fe3679",
}
SOURCE = "de44407287e2f85132338119354924458320b2dd90cfd4ac30b8b4ee6c44c051"


import sys
sys.path.insert(0, str(ROOT / 'scripts'))
from ca09_historical_rows import restore_historical_rows


def fingerprint(rows):
    rows = restore_historical_rows(rows)
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class TestLot45HeuristPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = json.loads((ROOT / "docs/data/personnes.json").read_text(encoding="utf-8"))
        cls.a = json.loads((ROOT / "docs/data/personnes-articles.json").read_text(encoding="utf-8"))
        cls.m = json.loads((ROOT / "docs/data/manifest.json").read_text(encoding="utf-8"))["modules"]["personnes"]

    def test_jalon_et_empreintes_canonique(self):
        p, a = self.p, self.a
        self.assertGreaterEqual(len(p["authorities"]), 1477)
        self.assertGreaterEqual(len(a["articles"]), 2246)
        self.assertGreaterEqual(len(a["contributions"]), 3893)
        self.assertEqual(fingerprint(historical_authorities()[1432:1477]), FINGERPRINTS["people"])
        self.assertEqual(fingerprint(a["articles"][2208:2246]), FINGERPRINTS["articles"])
        self.assertEqual(fingerprint(historical_contributions()[3778:3893]), FINGERPRINTS["relations"])
        self.assertEqual(a["source_sha256"], SOURCE)

    def test_45_autorites_et_conservation_adlfi(self):
        p = self.p
        group = p["authorities"][1432:1477]
        self.assertEqual([x["id"] for x in group],
                         [f"PER-{i:06d}" for i in range(1433, 1478)])
        ppns = [x["identifiers"]["idref"] for x in p["authorities"] if "idref" in x["identifiers"]]
        self.assertEqual(len(set(ppns)), len(ppns))
        self.assertEqual(len({x["id"] for x in p["authorities"]}),
                         len(p["authorities"]))
        self.assertEqual(sum(len(x["identifiers"]) for x in historical_authorities()[1432:1477]), 90)
        self.assertTrue(all(x["contributions_count"] == 0 for x in group))
        self.assertTrue(all(not any(k in x for k in ("rec_ID", "expert", "reviewer", "source_person_record_id"))
                            for x in group))
        self.assertEqual(sum(bool(x["name_variants"]) for x in group), 3)
        self.assertEqual(sum(len(x["name_variants"]) for x in group), 3)
        ids = {x["id"] for x in group}
        self.assertFalse(any(c["person_id"] in ids for c in p["contributions"]))
        self.assertEqual(len(p["contributions"]), 1980)
        self.assertEqual(p["totals"], {"authorities": len(p["authorities"]),
                                      "contributions": 1980, "notices": 1779})

    def test_38_articles_et_115_relations(self):
        a = self.a
        new = a["articles"][2208:2246]
        links = historical_contributions()[3778:3893]
        self.assertEqual(Counter(x["journal"] for x in new),
                         {"gallia": 4, "gallia_prehistoire": 34})
        self.assertEqual(Counter(x["role"] for x in links),
                         {"auteur": 100, "collaborateur": 15})
        self.assertEqual(sum(not x["doi"] for x in new), 10)
        self.assertTrue(all(x["url"] and x["first_page"] and x["last_page"]
                            and x["volume"] and x["title"] for x in new))
        self.assertTrue(all(x["url"].startswith("https://") for x in new))
        aids = {x["id"] for x in a["articles"]}
        pids = {x["id"] for x in self.p["authorities"]}
        newids = {x["id"] for x in new}
        used = {x["article_id"] for x in links}
        self.assertEqual(len(used), 105)
        self.assertEqual(len(used & newids), 38)
        self.assertEqual(len(used - newids), 67)
        self.assertEqual(len({x["person_id"] for x in links}), 45)
        triples = [(r["article_id"], r["person_id"], r["role"]) for r in a["contributions"]]
        self.assertEqual(len(triples), len(set(triples)))
        self.assertTrue(all(art in aids and person in pids for art, person, _ in triples))
        dois = [x["doi"] for x in a["articles"] if x.get("doi")]
        urls = [x["url"] for x in a["articles"] if x.get("url")]
        self.assertEqual(len(dois), len(set(dois)))
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(a["totals"], {"articles": len(a["articles"]),
                                      "contributions": len(a["contributions"]),
                                      "authorities": len({r["person_id"] for r in a["contributions"]})})
        journal_by_id = {x["id"]: x["journal"] for x in a["articles"]}
        self.assertEqual(Counter((journal_by_id[x["article_id"]], x["role"]) for x in links),
                         {("gallia", "auteur"): 34, ("gallia", "collaborateur"): 8,
                          ("gallia_prehistoire", "auteur"): 66,
                          ("gallia_prehistoire", "collaborateur"): 7})

    def test_manifest(self):
        p, a, m = self.p, self.a, self.m
        self.assertEqual((m["autorites_validees"], m["contributions_adlfi"], m["notices_adlfi"]),
                         (len(p["authorities"]), 1980, 1779))
        x = m["articles_lies"]
        self.assertEqual((x["articles"], x["contributions"], x["autorites_reliees"]),
                         (len(a["articles"]), len(a["contributions"]), a["totals"]["authorities"]))
        roles = Counter(r["role"] for r in a["contributions"])
        self.assertEqual((x["auteurs"], x["collaborateurs"]),
                         (roles["auteur"], roles["collaborateur"]))
        self.assertGreaterEqual(x["auteurs"], 3454)
        self.assertGreaterEqual(x["collaborateurs"], 439)
        revues = Counter(article["journal"] for article in a["articles"])
        self.assertEqual(x["par_revue"], dict(revues))
        self.assertGreaterEqual(revues["gallia"], 1527)
        self.assertGreaterEqual(revues["gallia_prehistoire"], 719)


if __name__ == "__main__":
    unittest.main()
