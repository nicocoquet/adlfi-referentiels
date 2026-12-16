"""CA09 : contrôle de la livraison visée des annuaires de 1979 et 1981."""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = "d0478274cc72a8ca01d8935cf88ca8d3588bd327"
VISA = json.loads((ROOT / "recette/personnes/CA09-ANNUAIRES-1979-1981-VISA.json").read_bytes())

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def base(name):
    raw = subprocess.check_output(["git", "show", BASE + ":docs/data/" + name], cwd=ROOT)
    if blob(raw) != VISA["base_git_blob_sha"][name]:
        raise ValueError("Témoin divergent : " + name)
    return raw

def current(name):
    return subprocess.check_output(["git", "show", '54630438ac986527a1542fe3a50c5bd86fb0b73d' + ":docs/data/" + name], cwd=ROOT)

class TestCA09Annuaires19791981(unittest.TestCase):
    def test_exact_delivery_and_conservation(self):
        for name in ("personnes.json", "personnes-fonctions.json", "personnes-articles.json"):
            self.assertEqual(blob(current(name)), VISA["blobs_projection"][name], name)
        self.assertEqual(current("personnes-articles.json"), base("personnes-articles.json"))
        p = json.loads(base("personnes.json"))
        f = json.loads(base("personnes-fonctions.json"))
        delta = VISA["delta"]
        p["authorities"].extend(delta["autorites"])
        p["totals"]["authorities"] = 1534
        f["sources"].extend(delta["sources"])
        f["attestations"].extend(delta["attestations"])
        f["totals"] = {"sources":20,"attestations":473,"authorities":110}
        self.assertEqual(json.loads(current("personnes.json")), p)
        self.assertEqual(json.loads(current("personnes-fonctions.json")), f)
        self.assertEqual(len({a["id"] for a in f["attestations"]}),473)
        self.assertEqual(len({a["person_id"] for a in f["attestations"]}),110)

    def test_delta(self):
        delta = VISA["delta"]
        self.assertEqual([a["id"] for a in delta["autorites"]],["PER-001534"])
        self.assertEqual(len(delta["attestations"]),91)
        self.assertEqual(Counter(a["source_id"] for a in delta["attestations"]),VISA["ajouts_par_source"])
        self.assertEqual(sum(a["function_code"]=="acting_director" for a in delta["attestations"]),6)
        self.assertEqual(VISA["reserve_documentaire"],{"attestations_differees":6,"mention_non_nominative":1})
        for a in delta["attestations"]:
            self.assertEqual(a["validation"],"validated")
            self.assertIsNone(a["institution_id"])
            self.assertIsNone(a["territory_id"])
            self.assertFalse({"start","end","mandate_start","mandate_end","appointment_date","cessation_date"} & a.keys())

    def test_manifest_and_qualification(self):
        from recette.territoires import verifier_organismes_independant as v
        old = json.loads(base("manifest.json"))["modules"]["personnes"]
        new = json.loads(current("manifest.json"))["modules"]["personnes"]
        old["autorites_validees"] = 1534
        old["fonctions_liees"].update(sources=20,attestations=473,autorites_reliees=110)
        self.assertEqual(new,old)
        self.assertEqual(v.qualified_personnes_blobs(new),v.PERSONNES_CA09_1979_1981_BLOBS)
        self.assertEqual(v.verify_personnes('54630438ac986527a1542fe3a50c5bd86fb0b73d'),set(v.PERSONNES_CA09_1979_1981_BLOBS))
        self.assertEqual(v.qualified_personnes_blobs(v.PERSONNES_CA09_HISTORIQUE_MANIFEST),v.PERSONNES_CA09_HISTORIQUE_BLOBS)
        self.assertEqual({k for k in v.PERSONNES_CA09_HISTORIQUE_BLOBS if v.PERSONNES_CA09_HISTORIQUE_BLOBS[k] != v.PERSONNES_CA09_1979_1981_BLOBS[k]}, {"docs/data/personnes.json","docs/data/personnes-fonctions.json"})
        altered=copy.deepcopy(new); altered["fonctions_liees"]["attestations"]+=1
        self.assertIsNone(v.qualified_personnes_blobs(altered))
