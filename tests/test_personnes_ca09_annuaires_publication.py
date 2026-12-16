"""CA09.5I.5b : contrôle exact de la livraison qualifiée des quatre annuaires."""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = 'de7e5937beacb6846e71a57bbf073542f9787374'
BLOBS = {'personnes.json': '694a7f879ea11690d23e2d8fa730d54233a553dd', 'personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80', 'personnes-fonctions.json': '3b525044098f37e6100da9ae89df81be4a9ee88e', 'manifest.json': '75a793b45d47f31fecee96d7013ae19b9ef32faf'}
EXPECTED_COUNTS = {'PERSEE-galip_0016-4127_1984_num_27_2_2219': 45, 'PERSEE-galip_0016-4127_1985_num_28_2_2238': 47, 'PERSEE-galip_0016-4127_1986_num_29_2_2390': 47, 'PERSEE-galia_0016-4119_1986_num_44_2_2874': 46}
EXPECTED_FUNCTIONS = 'ec380bb6fa95119a0840ce540f9ee2134cdadef8011f912d9d716912eab836e2'


def read_base(name):
    raw = subprocess.check_output(["git", "show", BASE + ":docs/data/" + name], cwd=ROOT)
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual != BLOBS[name]:
        raise ValueError("Témoin historique divergent : " + name)
    return raw


DELIVERY = '540399a06f42a042c2a4e0aaaeee945b6f035ae5'
DELIVERY_BLOBS = {'personnes.json': '694a7f879ea11690d23e2d8fa730d54233a553dd', 'personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80', 'personnes-fonctions.json': '97ec5f12e53d7889445b57571b482a52cdbe4fda', 'manifest.json': '58fe37f4143e2ca087bf635606ca7c1a446018da'}

def read_delivery(name):
    raw = subprocess.check_output(["git", "show", DELIVERY + ":docs/data/" + name], cwd=ROOT)
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual != DELIVERY_BLOBS[name]:
        raise ValueError("Témoin annuaires divergent : " + name)
    return raw


class TestCA09AnnuairesPublication(unittest.TestCase):
    def test_exact_delivery_and_unchanged_catalogues(self):
        for name in ("personnes.json", "personnes-articles.json"):
            self.assertEqual(read_delivery(name), read_base(name))
        raw = read_delivery('personnes-fonctions.json')
        self.assertEqual(hashlib.sha256(raw).hexdigest(), EXPECTED_FUNCTIONS)

    def test_historical_attestations_and_sources(self):
        old = json.loads(read_base("personnes-fonctions.json"))
        new = json.loads(read_delivery('personnes-fonctions.json'))
        self.assertEqual(new["sources"], old["sources"])
        before = {a["id"]: a for a in old["attestations"]}
        after = {a["id"]: a for a in new["attestations"]}
        self.assertEqual(len(before), 22)
        self.assertEqual(len(after), len(new["attestations"]))
        self.assertTrue(before.keys() <= after.keys())
        corrections = {"TERR-CA09-A-0001", "TERR-CA09-A-0046"}
        for aid, original in before.items():
            target = copy.deepcopy(original)
            if aid in corrections:
                self.assertEqual(target["source_name"], "André Thé venin")
                target["source_name"] = "André Thévenin"
            self.assertEqual(after[aid], target, aid)
        additions = [after[aid] for aid in after.keys() - before.keys()]
        self.assertEqual(len(additions), 185)
        self.assertEqual(len({a["person_id"] for a in additions}), 41)
        self.assertEqual(Counter(a["source_id"] for a in additions), EXPECTED_COUNTS)
        self.assertEqual(new["totals"], {"sources": 9, "attestations": 207, "authorities": 51})
        self.assertEqual(len({a["person_id"] for a in after.values()}), 51)
        for a in additions:
            self.assertEqual(a["validation"], "validated")
            self.assertIsNone(a["institution_id"])
            self.assertIsNone(a["territory_id"])
            self.assertFalse({"start", "end", "mandate_start", "mandate_end"} & a.keys())

    def test_manifest_personnes(self):
        # Le manifeste entier est contrôlé à la livraison par le préparateur ;
        # ce test pérenne ne doit pas interdire une évolution indépendante d'un autre module.
        old = json.loads(read_base("manifest.json"))["modules"]["personnes"]
        new = json.loads(read_delivery('manifest.json'))["modules"]["personnes"]
        old["fonctions_liees"].update(attestations=207, autorites_reliees=51)
        self.assertEqual(new, old)

    def test_two_qualified_deliveries(self):
        from recette.territoires import verifier_organismes_independant as v
        self.assertEqual(v.qualified_personnes_blobs(v.PERSONNES_CA09_MANIFEST), v.PERSONNES_CA09_BLOBS)
        self.assertEqual(v.qualified_personnes_blobs(v.PERSONNES_CA09_ANNUAIRES_MANIFEST), v.PERSONNES_CA09_ANNUAIRES_BLOBS)
        self.assertEqual({k for k in v.PERSONNES_CA09_BLOBS if v.PERSONNES_CA09_BLOBS[k] != v.PERSONNES_CA09_ANNUAIRES_BLOBS[k]},
                         {"docs/data/personnes-fonctions.json"})
        altered = copy.deepcopy(v.PERSONNES_CA09_ANNUAIRES_MANIFEST)
        altered["fonctions_liees"]["attestations"] += 1
        self.assertIsNone(v.qualified_personnes_blobs(altered))
        self.assertEqual(v.verify_personnes('540399a06f42a042c2a4e0aaaeee945b6f035ae5'), set(v.PERSONNES_CA09_ANNUAIRES_BLOBS))


if __name__ == "__main__":
    unittest.main()
