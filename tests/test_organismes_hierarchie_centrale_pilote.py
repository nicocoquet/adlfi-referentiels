"""Recette en mémoire : aucun export ni changement du catalogue publié."""
import copy
import json
import subprocess
import unittest
from datetime import date
from pathlib import Path

from scripts.level_inheritance import apply_level_inheritance
from scripts.sector_inheritance import apply_sector_inheritance

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 12, 2)
TMP_IDS = ("TMP-DGPA", "TMP-PATRIMOINE")
TMP_LINKS = (
    ("TMP-R1", "SER-0037", "TMP-PATRIMOINE"),
    ("TMP-R2", "TMP-PATRIMOINE", "TMP-DGPA"),
    ("TMP-R3", "TMP-DGPA", "ORG-0023"),
)


def prepare(authorities):
    """Retirer les valeurs dérivées, non les déclarations explicites du maître."""
    result = copy.deepcopy(authorities)
    for a in result:
        if a["kind"] != "SER":
            continue
        c = a["classification"]
        for field in ("sector", "level"):
            if (c.get(field + "_origin") or {}).get("method") != "explicit":
                c[field] = None
    return result


def project(authorities, relations):
    rows = prepare(authorities)
    apply_sector_inheritance(rows, relations)
    apply_level_inheritance(rows, relations, as_of=AS_OF)
    return {a["id"]: a for a in rows}


class CentralHierarchyPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(subprocess.check_output(
            ["git", "show", "a3d732cb5605555e94ac95b7cd682623b0e0d041:docs/data/organismes.json"],
            cwd=ROOT, text=True, encoding="utf-8"))
        cls.authorities = data["authorities"]
        cls.relations = data["relations"]
        cls.before = project(cls.authorities, cls.relations)
        base = [r for r in cls.relations if r["id"] == "RSE-0053"]
        if len(base) != 1 or (base[0]["source"], base[0]["target"]) != ("SER-0037", "ORG-0023"):
            raise AssertionError("Le scénario doit être réinstruit sur le nouveau catalogue.")
        cls.pilot_authorities = copy.deepcopy(cls.authorities)
        for ident in TMP_IDS:
            cls.pilot_authorities.append({
                "id": ident, "kind": "SER", "activity": {"active": True},
                "classification": {"sector": None, "level": None,
                                   "type": "service_administration_centrale"},
                "quality": {},
            })
        cls.pilot_relations = copy.deepcopy(cls.relations)
        for r in cls.pilot_relations:
            if r["id"] == "RSE-0053":
                r["type"] = "appartenance_ministerielle"
        cls.pilot_relations += [
            {"id": rid, "source": src, "target": dst, "type": "rattachement_service",
             "validation": "valide", "start": "2010-01-13", "end": None}
            for rid, src, dst in TMP_LINKS
        ]
        cls.after = project(cls.pilot_authorities, cls.pilot_relations)

    def test_existing_sector_and_level_unchanged(self):
        for ident, old in self.before.items():
            for field in ("sector", "level"):
                with self.subTest(id=ident, field=field):
                    self.assertEqual(old["classification"].get(field),
                                     self.after[ident]["classification"].get(field))

    def test_new_services_national_public(self):
        for ident in TMP_IDS:
            c = self.after[ident]["classification"]
            self.assertEqual(c["sector"], "public")
            self.assertEqual(c["level"], "national")
            self.assertEqual(c["level_origin"]["org_ids"], ["ORG-0023"])

    def test_sda_and_cnp_provenance(self):
        for ident in ("SER-0037", "SER-0118"):
            c = self.after[ident]["classification"]
            self.assertEqual(c["level"], "national")
            self.assertTrue({"TMP-R1", "TMP-R2", "TMP-R3"}.issubset(c["level_origin"]["relation_ids"]))
            self.assertNotIn("RSE-0053", c["level_origin"]["relation_ids"])

    def test_ministry_membership_not_organical_attachment(self):
        r = next(r for r in self.pilot_relations if r["id"] == "RSE-0053")
        self.assertEqual(r["type"], "appartenance_ministerielle")
        self.assertEqual((r["source"], r["target"], r["start"], r["end"]),
                         ("SER-0037", "ORG-0023", None, None))
        for ident in ("SER-0037", "SER-0118"):
            c = self.after[ident]["classification"]
            self.assertNotIn("RSE-0053", c["level_origin"]["relation_ids"])
            sector = c["sector_origin"]
            provenance = sector.get("corroborated_by", sector)
            self.assertNotIn("RSE-0053", provenance.get("relation_ids", []))

    def test_no_sra_hierarchy(self):
        graph = {}
        for r in self.pilot_relations:
            if r["type"] == "rattachement_service" and r["validation"] == "valide":
                graph.setdefault(r["source"], []).append(r["target"])
        for a in self.authorities:
            name = a["names"]["preferred"].replace("’", "'").casefold()
            if not name.startswith("service régional de l'archéologie"):
                continue
            seen, todo = set(), [a["id"]]
            while todo:
                ident = todo.pop()
                if ident in seen:
                    continue
                seen.add(ident)
                todo.extend(graph.get(ident, []))
            self.assertNotIn("SER-0037", seen)
            self.assertTrue(set(TMP_IDS).isdisjoint(seen))

    def test_historical_non_overlap(self):
        # Un lien vers une structure créée après la disparition du SER
        # ne peut pas justifier un échelon historique.
        rows = [
            {"id":"O", "kind":"ORG", "classification":{"level":"national"}, "activity":{"start":"1959"}, "quality":{}},
            {"id":"P", "kind":"SER", "classification":{"level":None}, "activity":{"active":True,"start":"2010"}, "quality":{}},
            {"id":"H", "kind":"SER", "classification":{"level":None}, "activity":{"active":False,"start":"1980","end":"1996"}, "quality":{}},
        ]
        rels = [
            {"id":"R1","source":"P","target":"O","type":"rattachement_service","validation":"valide","start":"2010"},
            {"id":"R2","source":"H","target":"P","type":"rattachement_service","validation":"valide"},
        ]
        apply_level_inheritance(rows, rels, as_of=AS_OF)
        self.assertIsNone(rows[-1]["classification"]["level"])


if __name__ == "__main__":
    unittest.main()
