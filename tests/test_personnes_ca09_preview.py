"""Recette du serveur de prévisualisation : aucune donnée CA09 privée dans Git."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from previsualiser_personnes_ca09 import PreviewHandler, prepare_projection, CATALOGUES
from projeter_personnes_fonctions_ca09 import regulariser_bnf_base, regulariser_doi_base


class TestPreviewRouting(unittest.TestCase):
    def handler(self, host, path):
        h = object.__new__(PreviewHandler)
        h.headers = {"Host": host}
        h.preview_port = 8765
        h.path = path
        h.docs = ROOT / "docs"
        h.payloads = {"/data/personnes.json": b'{"test":true}'}
        h.send_error = Mock()
        h.send_bytes = Mock()
        return h

    def test_external_host_refused(self):
        h = self.handler("example.org:8765", "/data/personnes.json")
        h.route()
        h.send_error.assert_called_once_with(403, "Hote local attendu")
        h.send_bytes.assert_not_called()

    def test_overlay(self):
        h = self.handler("127.0.0.1:8765", "/data/personnes.json?test=1")
        h.route()
        h.send_bytes.assert_called_once_with(b'{"test":true}', "application/json; charset=utf-8", False)

    def test_head(self):
        h = self.handler("localhost:8765", "/data/personnes.json")
        h.route(head=True)
        h.send_bytes.assert_called_once_with(b'{"test":true}', "application/json; charset=utf-8", True)

    def test_banner(self):
        h = self.handler("localhost:8765", "/personnes/")
        h.route()
        body, mime, head = h.send_bytes.call_args.args
        self.assertIn(b"RECETTE LOCALE", body)
        self.assertEqual(mime, "text/html; charset=utf-8")
        self.assertFalse(head)

    def test_outside_docs_refused(self):
        h = self.handler("localhost:8765", "/outside")
        h.translate_path = Mock(return_value=str(ROOT / "scripts"))
        h.route()
        h.send_error.assert_called_once_with(403)


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "jsonschema requis pour le contrôle intégral")
class TestPreviewProjection(unittest.TestCase):
    def fixture(self):
        # Base publique, régularisée en mémoire ; aucune identité candidate réelle.
        p, _ = regulariser_bnf_base(json.loads((ROOT / "docs/data/personnes.json").read_text()))
        b, _ = regulariser_doi_base(json.loads((ROOT / "docs/data/personnes-articles.json").read_text()))
        p["schema_version"] = "0.6.0"
        f = {"schema_version": "0.1.0", "dataset": "adlfi-referentiels/personnes-fonctions",
             "scope_note": "Fixture de recette", "sources": [], "attestations": [],
             "totals": {"sources": 0, "attestations": 0, "authorities": 0}}
        for obj in (p, b, f):
            obj["publication_status"] = "CANDIDAT_NON_VALIDE"
        return {"status": "CANDIDAT_NON_VALIDE", "personnes": p, "personnes_articles": b,
                "personnes_fonctions": f, "rapport": {"json_schema_validation": "OK",
                    "personnes": p["totals"], "bibliographie": b["totals"], "fonctions": f["totals"]}}

    def test_in_memory_only(self):
        candidate = self.fixture()
        before = copy.deepcopy(candidate)
        payloads = prepare_projection(candidate)
        self.assertEqual(set(payloads), set(CATALOGUES))
        self.assertEqual(candidate, before)
        self.assertTrue(all(json.loads(raw)["publication_status"] == "PUBLIC_PILOT"
                            for raw in payloads.values()))

    def test_non_candidate_refused(self):
        candidate = self.fixture()
        candidate["status"] = "PUBLIC_PILOT"
        with self.assertRaisesRegex(ValueError, "candidate attendue"):
            prepare_projection(candidate)

    def test_failed_validation_refused(self):
        candidate = self.fixture()
        candidate["rapport"]["json_schema_validation"] = "ECHEC"
        with self.assertRaisesRegex(ValueError, "validation absent"):
            prepare_projection(candidate)

    def test_wrong_report_refused(self):
        candidate = self.fixture()
        candidate["rapport"]["fonctions"] = {"sources": 1, "attestations": 0, "authorities": 0}
        with self.assertRaisesRegex(ValueError, "Effectifs du rapport"):
            prepare_projection(candidate)


if __name__ == "__main__":
    unittest.main()
