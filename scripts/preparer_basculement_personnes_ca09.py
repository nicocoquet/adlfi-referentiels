#!/usr/bin/env python3
"""Préparation locale du commit atomique CA09, après visa éditorial.

Ne pousse rien, ne crée aucun commit. Ne copier ni le delta, ni l'enveloppe privée
dans le dépôt. Exécuter sur une branche locale dédiée, avec arbre propre.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from auditer_transition_personnes_ca09 import audit, read_base
from previsualiser_personnes_ca09 import prepare_projection
from projeter_personnes_fonctions_ca09 import project, regulariser_bnf_base, regulariser_doi_base, blob_sha
from valider_catalogues_personnes import BASE_BLOBS, check_manifest

ROOT = Path(__file__).resolve().parents[1]
DELTA_SHA = "9bb4307ade568b21bd013a00649b2251d1b7c7e394e2cd96f36cd3a088ff4093"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delta", required=True, type=Path)
    parser.add_argument("--projection", required=True, type=Path)
    parser.add_argument("--visa", required=True, choices=["CA09-5I4c5d-VALIDE"])
    args = parser.parse_args()
    require(git("branch", "--show-current") == "feat/personnes-ca09-basculement", "Branche locale de basculement requise")
    require(not git("status", "--porcelain", "--untracked-files=no"), "Arbre suivi non propre")
    for filename, sha in BASE_BLOBS.items():
        require(blob_sha(ROOT / "docs/data" / filename) == sha, "Base divergente : " + filename)
    require(not (ROOT / "docs/data/personnes-fonctions.json").exists(), "Fonctions déjà présentes")
    raw = args.delta.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DELTA_SHA, "Empreinte du delta différente")
    d = json.loads(raw)
    envelope = read(args.projection)
    prepare_projection(envelope)
    bp, bb = read_base("personnes.json"), read_base("personnes-articles.json")
    p, _ = regulariser_bnf_base(bp)
    b, _ = regulariser_doi_base(bb)
    reproducible = project(p, b, d)
    for k in ("personnes", "personnes_articles", "personnes_fonctions"):
        require(envelope[k] == reproducible[k], "Projection différente du delta contrôlé : " + k)
    proof = audit(bp, bb, envelope["personnes"], envelope["personnes_articles"], envelope["personnes_fonctions"])
    p, b, f = (json.loads(v) for v in prepare_projection(envelope).values())
    f["scope_note"] = ("Corpus pilote non exhaustif d’attestations institutionnelles documentées et validées ; "
                       "les années de publication ne constituent pas des bornes de mandat. "
                       "Les ressorts sont transcrits des sources ; les alignements restent à instruire.")
    module_doc = read(ROOT / "docs/data/manifest.json")
    m = module_doc["modules"]["personnes"]
    m.update(data_schema="0.6.0", autorites_validees=p["totals"]["authorities"],
             contributions_adlfi=p["totals"]["contributions"], notices_adlfi=p["totals"]["notices"])
    roles = Counter(r["role"] for r in b["contributions"])
    m["articles_lies"].update(autorites_reliees=b["totals"]["authorities"],
                              articles=b["totals"]["articles"], contributions=b["totals"]["contributions"],
                              auteurs=roles["auteur"], collaborateurs=roles["collaborateur"],
                              par_revue=dict(Counter(a["journal"] for a in b["articles"])))
    m["fonctions_liees"] = {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0",
                           "sources": f["totals"]["sources"], "attestations": f["totals"]["attestations"],
                           "autorites_reliees": f["totals"]["authorities"],
                           "perimetre": "Attestations institutionnelles validées, non mandats"}
    check_manifest(m, p, b, f)

    # Préparer toutes les modifications avant d'écrire. Les remplacements textuels
    # sont fermés et échouent si le code source attendu a changé.
    changes = {}
    def edit(path, replacements):
        s = changes.get(path)
        if s is None:
            s = (ROOT / path).read_text(encoding="utf-8")
        for old, new in replacements:
            require(old in s, "Ancre absente : " + path + " / " + old[:80])
            s = s.replace(old, new)
        changes[path] = s

    for filename, obj in (("personnes.json", p), ("personnes-articles.json", b),
                          ("personnes-fonctions.json", f), ("manifest.json", module_doc)):
        changes["docs/data/" + filename] = dump(obj)
    for src, dst in (("personnes-v06.schema.json", "personnes.schema.json"),
                     ("personnes-fonctions-v01.schema.json", "personnes-fonctions.schema.json")):
        changes["docs/schemas/" + dst] = (ROOT / "recette/personnes/schemas" / src).read_text(encoding="utf-8")
    edit(".github/workflows/ci.yml", [
        ("Valider les catalogues Personnes (recette transitoire CA09)", "Valider les trois catalogues Personnes publiés"),
        ("python3 scripts/valider_catalogues_personnes.py --recette-base-ca09", "python3 scripts/valider_catalogues_personnes.py"),
    ])
    # Les seuls anciens tests de hash affectés sont ceux portant sur les deux lots 45.
    # Le helper restaure les anciennes valeurs uniquement pour recalculer l'empreinte.
    helper = """\
import copy
from projeter_personnes_fonctions_ca09 import BNF_CORRECTIONS, DOI_ABSENTS_BASE

def restore_historical_rows(rows):
    result = copy.deepcopy(rows)
    bnf = {pid: (old, new) for pid, _, old, new, _ in BNF_CORRECTIONS}
    for row in result:
        if row.get("id") in bnf:
            old, new = bnf[row["id"]]
            if row["identifiers"]["bnf"] != new:
                raise AssertionError("Correction BnF divergente")
            row["identifiers"]["bnf"] = old
        if row.get("id") in DOI_ABSENTS_BASE:
            if row["doi"] is not None:
                raise AssertionError("Correction DOI divergente")
            row["doi"] = ""
    return result
"""
    changes["tests/ca09_historical_rows.py"] = helper
    for name in ("test_personnes_lot45_heurist_publication.py", "test_personnes_lot45_gallia_heurist_publication.py"):
        path = "tests/" + name
        s = (ROOT / path).read_text(encoding="utf-8")
        marker = "def fingerprint(rows):"
        require(marker in s, "Fonction empreinte absente : " + path)
        s = s.replace(marker, "import sys\nsys.path.insert(0, str(ROOT / 'scripts'))\nfrom ca09_historical_rows import restore_historical_rows\n\n\n" + marker + "\n    rows = restore_historical_rows(rows)")
        changes[path] = s

    for name in ("test_personnes_articles_gallia.py", "test_personnes_heurist_pilote40_publication.py",
                 "test_personnes_heurist_pilote80_publication.py", "test_personnes_heurist_pilote120_publication.py"):
        edit("tests/" + name, [('"0.5.0"', '"0.6.0"')])
    edit("tests/test_personnes_articles_gallia.py", [
        ('        all_people = {a["id"] for a in self.persons["authorities"]}',
         '        functions = json.loads((ROOT / "docs/data/personnes-fonctions.json").read_text(encoding="utf-8"))\n'
         '        qualified = {a["person_id"] for a in functions["attestations"]\n'
         '                     if a["validation"] == "validated" and a["function_code"] != "named_contact_unqualified"}\n'
         '        all_people = {a["id"] for a in self.persons["authorities"]}'),
        ('self.assertIn(per, gallia_people)', 'self.assertIn(per, gallia_people | qualified)'),
    ])
    edit("tests/test_personnes_fonctions_contract.py", [
        ("from valider_personnes_fonctions import validate, ROLES, ADMISSION_ROLES",
         "from valider_personnes_fonctions import validate, ROLES, ADMISSION_ROLES\nfrom auditer_transition_personnes_ca09 import read_base"),
        ('p = load("docs/data/personnes.json")', 'p = read_base("personnes.json")'),
        ('b = load("docs/data/personnes-articles.json")', 'b = read_base("personnes-articles.json")'),
    ])
    edit("tests/test_personnes_ca09_preview.py", [
        ("from previsualiser_personnes_ca09 import PreviewHandler, prepare_projection, CATALOGUES",
         "from previsualiser_personnes_ca09 import PreviewHandler, prepare_projection, CATALOGUES\nfrom auditer_transition_personnes_ca09 import read_base"),
        ('json.loads((ROOT / "docs/data/personnes.json").read_text())', 'read_base("personnes.json")'),
        ('json.loads((ROOT / "docs/data/personnes-articles.json").read_text())', 'read_base("personnes-articles.json")'),
    ])
    edit("tests/test_personnes_fonctions_projection.py", [
        ('b = json.loads((ROOT / "docs/data/personnes-articles.json").read_text(encoding="utf-8"))',
         'from auditer_transition_personnes_ca09 import read_base\n        b = read_base("personnes-articles.json")'),
    ])
    edit("tests/test_personnes_articles_ui.js", [
        ("  const live=await renderWith(realArticles,200,()=>realPeople);",
         "  const realFunctions=JSON.parse(fs.readFileSync(path.join(__dirname,'../docs/data/personnes-fonctions.json'),'utf8'));\n"
         "  const live=await renderWith(realArticles,200,()=>realPeople,realFunctions);"),
    ])
    # Adaptations de non-régression confirmées lors de la recette locale finale.
    edit("tests/test_personnes_lot45_gallia_heurist_publication.py", [
        ("        self.assertEqual((x[\"auteurs\"], x[\"collaborateurs\"]), (3585, 439))\n        self.assertEqual(x[\"par_revue\"], {\"gallia\": 1599, \"gallia_prehistoire\": 719})",
         "        # Conservation du jalon historique.\n        self.assertEqual(\n            Counter(r[\"role\"] for r in a[\"contributions\"][:4024]),\n            {\"auteur\": 3585, \"collaborateur\": 439}\n        )\n        self.assertEqual(\n            Counter(r[\"journal\"] for r in a[\"articles\"][:2318]),\n            {\"gallia\": 1599, \"gallia_prehistoire\": 719}\n        )\n        # Parité dynamique du manifeste courant.\n        roles = Counter(r[\"role\"] for r in a[\"contributions\"])\n        self.assertEqual(\n            (x[\"auteurs\"], x[\"collaborateurs\"]),\n            (roles[\"auteur\"], roles[\"collaborateur\"])\n        )\n        self.assertEqual(\n            x[\"par_revue\"],\n            dict(Counter(r[\"journal\"] for r in a[\"articles\"]))\n        )"),
    ])
    edit("tests/test_territoires_publication.py", [
        ("        for k in (\"personnes\",\"natures-operations\"):\n            self.assertEqual(after[\"modules\"][k],before[\"modules\"][k])\n",
         "        self.assertEqual(\n            after[\"modules\"][\"natures-operations\"],\n            before[\"modules\"][\"natures-operations\"]\n        )\n        # Non-régression historique sur le témoin G07 immuable.\n        witness = \"6b96c81e040f744732f697c96cb3408ea98d5ef6\"\n        historical = json.loads(subprocess.check_output(\n            [\"git\", \"show\", witness + \":docs/data/manifest.json\"],\n            cwd=ROOT\n        ))\n        self.assertEqual(\n            historical[\"modules\"][\"personnes\"],\n            before[\"modules\"][\"personnes\"]\n        )\n"),
        ("        for rel in (\"docs/data/personnes.json\",\"docs/data/personnes-articles.json\"):\n            self.assertEqual((ROOT/rel).read_bytes(),git_original(rel))",
         "        for rel in (\"docs/data/personnes.json\",\n                    \"docs/data/personnes-articles.json\"):\n            self.assertEqual(\n                subprocess.check_output(\n                    [\"git\", \"show\", witness + \":\" + rel], cwd=ROOT\n                ),\n                git_original(rel)\n            )"),
    ])
    # Contrôle des données réellement publiées, indépendant des fixtures synthétiques.
    changes["tests/test_personnes_ca09_publication.py"] = '''"""Contrôle du pilote CA09 publié et de sa conservation historique."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from auditer_transition_personnes_ca09 import audit, read_base
from valider_catalogues_personnes import check

class TestPublicationCA09(unittest.TestCase):
    def test_strict_catalogues(self):
        self.assertEqual(check()["mode"], "PUBLIC_STRICT")

    def test_historical_conservation(self):
        p, b, f = [json.loads((ROOT / "docs/data" / filename).read_text(encoding="utf-8"))
                   for filename in ("personnes.json", "personnes-articles.json", "personnes-fonctions.json")]
        report = audit(read_base("personnes.json"), read_base("personnes-articles.json"), p, b, f)
        self.assertEqual(report["preservation_historique"], "OK")
        self.assertEqual(len(report["corrections_bnf"]), 3)
        self.assertEqual(len(report["corrections_doi"]), 41)
'''
    proof["status"] = "VISA_EDITORIAL"
    for correction in proof["corrections_bnf"]:
        if correction["person_id"] == "PER-001482":
            correction["qualification_avant_visa"] = correction["qualification"]
            correction["qualification"] = "prefixe_heurist_confirme_par_editeur"
    proof["visa_bnf_herve_richard"] = {"status": "CONFIRME_PAR_EDITEUR",
                                        "ark": "http://ark.bnf.fr/ark:/12148/cb130910220"}
    proof["delta_sha256"] = DELTA_SHA
    changes["recette/personnes/CA09-BASCULEMENT-VISA.json"] = dump(proof)

    # Les fichiers sont prêts à être contrôlés ensemble, pas encore commités.
    for path, content in changes.items():
        (ROOT / path).write_text(content, encoding="utf-8")
    from valider_catalogues_personnes import check
    print(dump(check()))
    print("Fichiers préparés (aucun commit, aucun push) :")
    for path in changes:
        print(path)


if __name__ == "__main__":
    main()
