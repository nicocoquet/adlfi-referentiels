"""Lot Gallia Heurist : recette de 45 autorités et 131 relations.

Les matrices privées et l'export source restent hors du dépôt public.
Cette recette verrouille par empreintes les seules données destinées à publication.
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
    "people": "f4cc08e76120b7a8aefd7fda6e76433e97331aeb6bce2759397d4dce2fb377aa",
    "articles": "8d9efa6d876404f3ab838084e92c38d4cd7395ae5accf7f8d1d1286652d3177c",
    "relations": "717164c1dda25e28111e39dbd6ade12a748931a639b3b23e11151c52a6663920",
}
SOURCE_SHA256 = "de44407287e2f85132338119354924458320b2dd90cfd4ac30b8b4ee6c44c051"


import sys
sys.path.insert(0, str(ROOT / 'scripts'))
from ca09_historical_rows import restore_historical_rows


def fingerprint(rows):
    rows = restore_historical_rows(rows)
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def valid_ppn(value):
    return (
        isinstance(value, str)
        and len(value) == 9
        and value[:8].isdigit()
        and (value[8].isdigit() or value[8] == "X")
        and sum((10 if ch == "X" else int(ch)) * (9 - i)
                for i, ch in enumerate(value)) % 11 == 0
    )


class TestLot45GalliaHeuristPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.persons = json.loads((ROOT / "docs/data/personnes.json").read_text(encoding="utf-8"))
        cls.biblio = json.loads((ROOT / "docs/data/personnes-articles.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((ROOT / "docs/data/manifest.json").read_text(encoding="utf-8"))["modules"]["personnes"]

    def test_jalon_et_empreintes_immuables(self):
        p, a = self.persons, self.biblio
        self.assertGreaterEqual(len(p["authorities"]), 1522)
        self.assertGreaterEqual(len(a["articles"]), 2318)
        self.assertGreaterEqual(len(a["contributions"]), 4024)
        self.assertEqual(fingerprint(historical_authorities()[1477:1522]), FINGERPRINTS["people"])
        self.assertEqual(fingerprint(a["articles"][2246:2318]), FINGERPRINTS["articles"])
        self.assertEqual(fingerprint(historical_contributions()[3893:4024]), FINGERPRINTS["relations"])
        self.assertEqual(a["source_sha256"], SOURCE_SHA256)

    def test_45_autorites_et_alignements(self):
        allp = self.persons["authorities"]
        group = allp[1477:1522]
        self.assertEqual([p["id"] for p in group], [f"PER-{i:06d}" for i in range(1478, 1523)])
        self.assertTrue(all(valid_ppn(p["identifiers"]["idref"]) for p in group))
        ppns = [p["identifiers"]["idref"] for p in allp if "idref" in p["identifiers"]]
        self.assertEqual(len(set(ppns)), len(ppns))
        self.assertEqual(len({p["id"] for p in allp}), len(allp))
        self.assertEqual(sum(len(p["identifiers"]) - 1 for p in historical_authorities()[1477:1522]), 91)
        ids = {}
        for p in allp:
            for kind, value in p["identifiers"].items():
                if value:
                    ids.setdefault((kind, value), set()).add(p["id"])
        self.assertTrue(all(len(ids[(kind, value)]) == 1
                            for p in group for kind, value in p["identifiers"].items()))
        self.assertTrue(all(p["contributions_count"] == 0 for p in group))
        self.assertEqual(sum(len(p["name_variants"]) for p in group), 0)
        self.assertTrue(all(not any(k in p for k in ("rec_ID", "source_person_record_id",
                                                   "expert", "reviewer", "heurist_person_id"))
                            for p in group))

    def test_72_articles_et_131_relations(self):
        a = self.biblio
        new_articles = a["articles"][2246:2318]
        new_links = historical_contributions()[3893:4024]
        self.assertTrue(all(x["journal"] == "gallia" for x in new_articles))
        self.assertTrue(all(x["journal"] != "gallia_informations" for x in new_articles))
        self.assertEqual(sum(not x["doi"] for x in new_articles), 31)
        self.assertTrue(all(x["title"] and x["year"] and x["volume"]
                            and x["first_page"] and x["last_page"]
                            and x["url"].startswith("https://") for x in new_articles))
        self.assertEqual(Counter(x["role"] for x in new_links), {"auteur": 131})
        self.assertTrue(all(isinstance(x["position_in_role"], int)
                            and x["position_in_role"] > 0 for x in new_links))
        article_ids = {x["id"] for x in a["articles"]}
        person_ids = {x["id"] for x in self.persons["authorities"]}
        used_articles = {x["article_id"] for x in new_links}
        new_article_ids = {x["id"] for x in new_articles}
        self.assertEqual(len(used_articles), 123)
        self.assertEqual(len(used_articles & new_article_ids), 72)
        self.assertEqual(len(used_articles - new_article_ids), 51)
        self.assertEqual(len({x["person_id"] for x in new_links}), 45)
        triples = [(x["article_id"], x["person_id"], x["role"]) for x in a["contributions"]]
        self.assertEqual(len(triples), len(set(triples)))
        self.assertTrue(all(art in article_ids and per in person_ids
                            for art, per, _ in triples))
        dois = [x["doi"].lower() for x in a["articles"] if x.get("doi")]
        urls = [x["url"] for x in a["articles"] if x.get("url")]
        self.assertEqual(len(dois), len(set(dois)))
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(a["totals"], {"articles": len(a["articles"]),
                                      "contributions": len(a["contributions"]),
                                      "authorities": len({x["person_id"] for x in a["contributions"]})})

    def test_manifest_et_conservation_adlfi(self):
        p, a, m = self.persons, self.biblio, self.manifest
        self.assertEqual(len(p["contributions"]), 1980)
        self.assertEqual(p["totals"], {"authorities": len(p["authorities"]),
                                      "contributions": 1980, "notices": 1779})
        self.assertEqual(m["autorites_validees"], len(p["authorities"]))
        self.assertEqual((m["contributions_adlfi"], m["notices_adlfi"]), (1980, 1779))
        x = m["articles_lies"]
        self.assertEqual((x["articles"], x["contributions"], x["autorites_reliees"]),
                         (len(a["articles"]), len(a["contributions"]), a["totals"]["authorities"]))
        # Conservation du jalon historique.
        self.assertEqual(
            Counter(r["role"] for r in historical_contributions()[:4024]),
            {"auteur": 3585, "collaborateur": 439}
        )
        self.assertEqual(
            Counter(r["journal"] for r in a["articles"][:2318]),
            {"gallia": 1599, "gallia_prehistoire": 719}
        )
        # Parité dynamique du manifeste courant.
        roles = Counter(r["role"] for r in a["contributions"])
        self.assertEqual(
            (x["auteurs"], x["collaborateurs"]),
            (roles["auteur"], roles["collaborateur"])
        )
        self.assertEqual(
            x["par_revue"],
            dict(Counter(r["journal"] for r in a["articles"]))
        )


if __name__ == "__main__":
    unittest.main()
