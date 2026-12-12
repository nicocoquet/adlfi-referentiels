"""Contrôles structurels de la première diffusion bêta de Territoires."""
import hashlib,json,unittest,gzip
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class TestTerritoiresBeta55(unittest.TestCase):
    def test_manifest(self):
        root=ROOT/'docs/territoires';m=json.loads((root/'manifest-beta.json').read_text());self.assertEqual(m['schema'],'adlfi.territoires.beta.diffusion.v0.1');self.assertFalse(m['scientific_validation'])
        self.assertEqual(m['migration_cira_ctra'],'non_activee');self.assertEqual(set(m['files'])|{'manifest-beta.json'},{p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()})
        for name,meta in m['files'].items():
            b=(root/name).read_bytes();self.assertEqual(len(b),meta['bytes'],name);self.assertEqual(hashlib.sha256(b).hexdigest(),meta['sha256'],name)
    def test_data_and_navigation(self):
        root=ROOT/'docs/territoires';r=json.loads((root/'registre_historique.json').read_text());self.assertFalse(r['publication_autorisee']);self.assertEqual((len(r['etats']),len(r['produits']),len(r['occurrences'])),(9,11,183))
        for p in r['produits']:
            raw=(root/(p['web_path']+'.gz')).read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),p['sha256_gzip']);self.assertEqual(hashlib.sha256(gzip.decompress(raw)).hexdigest(),p['sha256_json'])
        home=(ROOT/'docs/index.html').read_text();self.assertEqual(home.count('href="territoires/"'),1)
        for name in ['index.html','documentation.html','comparaison-historique.html','comparaison-commissions.html']:
            html=(root/name).read_text();self.assertIn('navigation.css',html);self.assertIn('noindex,follow',html);self.assertIn('bêta scientifique',html.lower());self.assertIn('ODbL',html)
