"""JASPER : qualification fermée de l'interface, maintien des témoins historiques."""
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch
from recette.territoires import verifier_organismes_independant as v


class TestJasperPublication(unittest.TestCase):
    def test_exact_delivery(self):
        self.assertEqual(len(v.JASPER_UI_BLOBS), 13)
        self.assertEqual(v.verify_jasper(), v.JASPER_HIST08_23_UI_BLOBS)
        self.assertEqual(set(v.JASPER_HIST08_23_UI_BLOBS), set(v.JASPER_UI_BLOBS))
        self.assertEqual({k for k in v.JASPER_UI_BLOBS
                          if v.JASPER_UI_BLOBS[k] != v.JASPER_HIST08_23_UI_BLOBS[k]},
                         {'docs/personnes/index.html'})
        self.assertEqual(v.PERSONNES_HIST08_BLOBS['docs/personnes/index.html'],
                         '08c770a221f7b6f1cd350659af72cfa0468149e3')
        self.assertEqual(v.verify_personnes(ref="dde1873d7bca3c6ca91c2b98061877cb50bdf415"), set(v.PERSONNES_HIST08_BLOBS))
        self.assertEqual(v.verify_personnes(ref="a950da1b565c3221ea6447984b160161fa2f816d"), set(v.PERSONNES_HIST08_18_BLOBS))
        self.assertEqual(v.verify_personnes(ref="ead9389716b5451597cffc3de301519a3cdc4014"), set(v.PERSONNES_HIST08_22_BLOBS))
        self.assertEqual(v.verify_personnes(ref="f0f742617227ab7e00e14f21d496ae84d1eeb90f"), set(v.PERSONNES_HIST08_23_BLOBS))
        self.assertEqual(v.verify_personnes(ref="aae70f96782841398e6c63d91d481e863dda27f3"), set(v.PERSONNES_HIST08_24_BLOBS))
        self.assertEqual(v.verify_personnes(ref="78ea7106f34b3b75d866ab227c21c8b98f75ac5f"), set(v.PERSONNES_HIST08_25_BLOBS))
        self.assertEqual(v.verify_personnes(ref="43c5d72a85cd6e4671cf277cdb21a4d4d51f7e0b"), set(v.PERSONNES_HIST08_26_BLOBS))
        self.assertEqual(v.verify_personnes(ref="64c240ff777fc9c4dfdaf2ebcfed206acc0fc2e5"), set(v.PERSONNES_HIST08_27_BLOBS))
        self.assertEqual(v.verify_personnes(ref="3c88b21aa808c9e6d1d57a1ea7d5d14a8251b148"), set(v.PERSONNES_HIST08_28_BLOBS))
        self.assertEqual(v.verify_personnes(ref="0d8eff01946a4307b9f937078df1094d0ba5c0c1"), set(v.PERSONNES_HIST08_29_BLOBS))
        self.assertEqual(v.verify_personnes(ref="8ed869974e00c6740548df96f6a2764ae04f5f25"), set(v.PERSONNES_HIST08_30_BLOBS))
        self.assertEqual(v.verify_personnes(ref="da6ccdea76255acdf246705d2aa4397582712e96"), set(v.PERSONNES_HIST08_31_BLOBS))
        self.assertEqual(v.verify_personnes(ref="73a055dc823cb187f763afd62f176cc88dfef903"), set(v.PERSONNES_HIST08_32_BLOBS))
        self.assertEqual(v.verify_personnes(ref="e5e044ce4cb7e7d31bdf35433b60e31bd8be8099"), set(v.PERSONNES_HIST08_33_BLOBS))
        self.assertEqual(v.verify_personnes(ref="caf75f9804abf011c56c28dbd769eef14bc17d21"), set(v.PERSONNES_HIST08_34_BLOBS))
        self.assertEqual(v.verify_personnes(ref="61f167c569573afd3e2e4d5c25bab8ff249f0cbe"), set(v.PERSONNES_HIST08_35_BLOBS))
        self.assertEqual(v.verify_personnes(ref="fed985cbd86d69f16984fd2a9ec9fb02ba271198"), set(v.PERSONNES_HIST08_36_BLOBS))
        self.assertEqual(v.verify_personnes(ref="ef0264d51adc1ae61c05efe956ae7324f781001f"), set(v.PERSONNES_HIST08_37_BLOBS))
        self.assertEqual(v.verify_personnes(ref="ad263d755e957dcc06ac27896759a3a52bd62903"), set(v.PERSONNES_HIST08_38_BLOBS))
        self.assertEqual(v.verify_personnes(ref="d6b428bb08c419ff6417f3dbcac261aa357553fe"), set(v.PERSONNES_HIST08_39_BLOBS))
        self.assertEqual(v.verify_personnes(), set(v.PERSONNES_HIST08_40_BLOBS))

    def test_tampered_interface_refused(self):
        original = Path.read_bytes
        for rel in ('docs/assets/site.css', 'docs/personnes/index.html',
                    'docs/territoires/manifest-beta.json'):
            target = v.ROOT / rel
            def tampered(path):
                raw = original(path)
                return raw + b' ' if path == target else raw
            with self.subTest(path=rel), patch.object(Path, 'read_bytes', tampered):
                with self.assertRaisesRegex(ValueError, 'Ressource JASPER non qualifiée'):
                    v.verify_jasper()
                if rel == 'docs/personnes/index.html':
                    with self.assertRaisesRegex(ValueError, 'Ressource Personnes non qualifiée'):
                        v.verify_personnes()

    def test_comparators_byte_parity(self):
        import subprocess
        base = '76ecd2d6b17345b6eb81781cf49a07f8a02b3675'
        old = '<header>Référentiels AdlFI · Territoires</header>'.encode()
        new = '<header>JASPER · Territoires</header>'.encode()
        for name in ('comparaison-commissions.html', 'comparaison-historique.html'):
            rel = 'docs/territoires/' + name
            before = subprocess.check_output(['git', 'show', base + ':' + rel], cwd=v.ROOT)
            after = (v.ROOT / rel).read_bytes()
            with self.subTest(path=rel):
                self.assertEqual(before.count(old), 1)
                self.assertEqual(after.count(new), 1)
                self.assertEqual(hashlib.sha256(after.replace(new, old, 1)).digest(),
                                 hashlib.sha256(before).digest())


if __name__ == '__main__':
    unittest.main()
