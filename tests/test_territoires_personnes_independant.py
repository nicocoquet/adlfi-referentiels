"""Non-régression intermodules : une livraison Personnes ne neutralise pas G07-G14."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from recette.territoires import verifier_organismes_independant as verifier


class TestPersonnesIndependant(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((verifier.ROOT / "docs/data/manifest.json").read_bytes())
        self.historical = copy.deepcopy(self.manifest)
        old = json.loads(verifier.historical_personnes_file("docs/data/manifest.json"))
        self.historical["modules"]["personnes"] = old["modules"]["personnes"]

    def test_exact_delivery(self):
        self.assertEqual(verifier.verify_personnes(ref="e3cae02642d4c27578868b698684c502bb099f1e"), set(verifier.PERSONNES_HIST07_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="dde1873d7bca3c6ca91c2b98061877cb50bdf415"), set(verifier.PERSONNES_HIST08_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="a950da1b565c3221ea6447984b160161fa2f816d"), set(verifier.PERSONNES_HIST08_18_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="ead9389716b5451597cffc3de301519a3cdc4014"), set(verifier.PERSONNES_HIST08_22_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="f0f742617227ab7e00e14f21d496ae84d1eeb90f"), set(verifier.PERSONNES_HIST08_23_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="aae70f96782841398e6c63d91d481e863dda27f3"), set(verifier.PERSONNES_HIST08_24_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="78ea7106f34b3b75d866ab227c21c8b98f75ac5f"), set(verifier.PERSONNES_HIST08_25_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="43c5d72a85cd6e4671cf277cdb21a4d4d51f7e0b"), set(verifier.PERSONNES_HIST08_26_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="64c240ff777fc9c4dfdaf2ebcfed206acc0fc2e5"), set(verifier.PERSONNES_HIST08_27_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="3c88b21aa808c9e6d1d57a1ea7d5d14a8251b148"), set(verifier.PERSONNES_HIST08_28_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="0d8eff01946a4307b9f937078df1094d0ba5c0c1"), set(verifier.PERSONNES_HIST08_29_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="8ed869974e00c6740548df96f6a2764ae04f5f25"), set(verifier.PERSONNES_HIST08_30_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="da6ccdea76255acdf246705d2aa4397582712e96"), set(verifier.PERSONNES_HIST08_31_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="73a055dc823cb187f763afd62f176cc88dfef903"), set(verifier.PERSONNES_HIST08_32_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="e5e044ce4cb7e7d31bdf35433b60e31bd8be8099"), set(verifier.PERSONNES_HIST08_33_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="caf75f9804abf011c56c28dbd769eef14bc17d21"), set(verifier.PERSONNES_HIST08_34_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="61f167c569573afd3e2e4d5c25bab8ff249f0cbe"), set(verifier.PERSONNES_HIST08_35_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="fed985cbd86d69f16984fd2a9ec9fb02ba271198"), set(verifier.PERSONNES_HIST08_36_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="ef0264d51adc1ae61c05efe956ae7324f781001f"), set(verifier.PERSONNES_HIST08_37_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="ad263d755e957dcc06ac27896759a3a52bd62903"), set(verifier.PERSONNES_HIST08_38_BLOBS))
        self.assertEqual(verifier.verify_personnes(ref="d6b428bb08c419ff6417f3dbcac261aa357553fe"), set(verifier.PERSONNES_HIST08_39_BLOBS))
        self.assertEqual(verifier.verify_personnes(), set(verifier.PERSONNES_HIST08_40_BLOBS))
        self.assertEqual(len(verifier.PERSONNES_CA09_BLOBS), 8)
        with patch.object(verifier, "verify_organismes"):
            self.assertTrue(verifier.manifest_territoires_equal(self.manifest, self.historical))

    def test_unknown_manifest_refused(self):
        bad = copy.deepcopy(self.manifest)
        bad["modules"]["personnes"]["autorites_validees"] += 1
        with patch.object(verifier, "verify_organismes"):
            self.assertFalse(verifier.manifest_territoires_equal(bad, self.historical))

    def test_other_module_change_refused(self):
        bad = copy.deepcopy(self.manifest)
        bad["modules"]["lieux"]["unexpected"] = True
        with patch.object(verifier, "verify_organismes"):
            self.assertFalse(verifier.manifest_territoires_equal(bad, self.historical))

    def test_unqualified_resource_refused(self):
        target = verifier.ROOT / "docs/data/personnes-fonctions.json"
        read = Path.read_bytes
        def tampered(path):
            result = read(path)
            return result + b" " if path == target else result
        with patch.object(Path, "read_bytes", tampered):
            with self.assertRaisesRegex(ValueError, "Ressource Personnes non qualifiée"):
                verifier.verify_personnes()

    def test_historical_files_still_controlled(self):
        for path in ("docs/data/personnes.json", "docs/data/personnes-articles.json"):
            historical = verifier.historical_personnes_file(path)
            self.assertTrue(verifier.personnes_original_equal(path, historical))
            self.assertFalse(verifier.personnes_original_equal(path, historical + b" "))


if __name__ == "__main__":
    unittest.main()
