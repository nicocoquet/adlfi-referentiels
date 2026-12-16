"""Garance 1.68 : conservation exacte du témoin 1.67B1 et qualification des quatre ressources."""
import copy
import hashlib
import json
import subprocess
import unittest
from pathlib import Path
from jsonschema import Draft202012Validator
from recette.organismes.garance.preparer_ressources import prepare

ROOT=Path(__file__).resolve().parents[1]
BASE='aa6fe502f3aaf4b33fd67790d7b838c51c8390d7'
REPORT=ROOT/'recette/organismes/garance/rapport_parite_168.json'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

class Publication168(unittest.TestCase):
    def test_exact_delta(self):
        proof=json.loads(REPORT.read_bytes())
        raw=subprocess.check_output(['git','show','54630438ac986527a1542fe3a50c5bd86fb0b73d'+':docs/data/organismes.json'],cwd=ROOT)
        self.assertEqual(sha(raw),'c428c9b74e3ca8e0e8fd8ccf2afacee02d949086755107f6ad0861ec5a27ebf1')
        self.assertEqual(sha(raw),proof['export_sha256'])
        self.assertEqual(blob(raw),proof['export_git_blob'])
        old_raw=subprocess.check_output(['git','show',BASE+':docs/data/organismes.json'],cwd=ROOT)
        self.assertEqual(sha(old_raw),proof['base_export_sha256'])
        old=json.loads(old_raw)
        new=json.loads(raw)
        self.assertEqual(new['provenance']['source_sha256'],proof['candidate_sha256'])
        self.assertEqual(new['totals'],proof['candidate_totals'])
        self.assertEqual(new['schema_version'],'0.4.0')
        actual={a['id']:a['identifiers']['garance'] for a in new['authorities'] if a['identifiers']['garance'] is not None}
        self.assertEqual(actual,proof['alignements_vises'])
        self.assertEqual(len(actual),4)
        self.assertEqual(len(set(actual.values())),4)
        self.assertEqual(sum(a['identifiers']['garance'] is None for a in new['authorities']),954)
        restored=copy.deepcopy(new)
        restored['schema_version']=old['schema_version']
        restored['provenance']=old['provenance']
        for a in restored['authorities']:
            del a['identifiers']['garance']
        self.assertEqual(restored,old)
        self.assertEqual(json.dumps(restored,ensure_ascii=False,indent=2).encode(),old_raw)

    def test_public_resources_and_manifest(self):
        proof=json.loads(REPORT.read_bytes())
        resources=prepare(ROOT)
        # Conserver la qualification exacte du témoin Garance 1.68,
        # puis vérifier séparément le delta de navigation REG1991.56B2.
        js_path='docs/assets/organismes.js'
        html_path='docs/organismes/index.html'
        for path,expected in proof['resources_git_blobs'].items():
            self.assertEqual(blob(resources[path].encode('utf-8')),expected,path)
        # Le témoin 1.68 conserve exactement ses ressources, indépendamment de 1.69.
        def historical_resource(path):
            return subprocess.check_output(['git','show','54630438ac986527a1542fe3a50c5bd86fb0b73d:'+path],cwd=ROOT)
        pair=tuple(blob(historical_resource(path)) for path in (js_path,html_path))
        initial=tuple(proof['resources_git_blobs'][path] for path in (js_path,html_path))
        migrated=('bc6ba6170ee220bd8729caf950d090059a4de779','30ccdea53e0684065608ca75059b05a4ed78f407')
        self.assertIn(pair,(initial,migrated),'Paire de ressources Organismes non qualifiée')
        if pair==migrated:
            changes={
                js_path:[
                    ("new URLSearchParams({annee:String(e.year),niveau:'region',zoom:e.zoom,ressort:r.id})",
                     "new URLSearchParams({famille:'commissions',annee:String(e.year),zoom:e.zoom,ressort:r.id})"),
                    ('class="organismes-ressort-link" href="../lieux/?',
                     'class="organismes-ressort-link" href="../territoires/?'),
                    ('Le millésime des contours est indiqué dans Lieux.',
                     'Le millésime des contours est indiqué dans Territoires.'),
                ],
                html_path:[
                    ('organismes.js?v=20261209-168-garance',
                     'organismes.js?v=20261209-168-garance-reg1991-56b2'),
                ],
            }
            for path,replacements in changes.items():
                for before,after in replacements:
                    self.assertEqual(resources[path].count(before),1,(path,before))
                    resources[path]=resources[path].replace(before,after,1)
        for path,expected in proof['resources_git_blobs'].items():
            raw=historical_resource(path)
            if pair==migrated and path in (js_path,html_path):
                expected=migrated[(js_path,html_path).index(path)]
            self.assertEqual(blob(raw),expected,path)
            self.assertEqual(raw,resources[path].encode('utf-8'),path)
        schema=json.loads((ROOT/'docs/schemas/organismes.schema.json').read_bytes())
        Draft202012Validator(schema).validate(json.loads((ROOT/'docs/data/organismes.json').read_bytes()))
        current=json.loads(subprocess.check_output(['git','show','54630438ac986527a1542fe3a50c5bd86fb0b73d'+':docs/data/manifest.json'],cwd=ROOT))
        previous=json.loads(subprocess.check_output(['git','show',BASE+':docs/data/manifest.json'],cwd=ROOT))
        previous['modules']['organismes'].update(version_maitre='1.68',data_schema='0.4.0',
                                                 source_sha256=proof['candidate_sha256'])
        self.assertEqual(current,previous)

if __name__=='__main__':
    unittest.main()
