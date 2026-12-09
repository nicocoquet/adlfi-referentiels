"""Garance : contrat JSON versionné et ressources candidates, sans publication."""
import copy
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from jsonschema import Draft202012Validator
from recette.organismes.garance.preparer_ressources import prepare, BASE

ROOT=Path(__file__).resolve().parents[1]
PREFIX='https://rdf.archives-nationales.culture.gouv.fr/agent/'

class GaranceRessources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resources=prepare(ROOT)
        schema=json.loads(cls.resources['docs/schemas/organismes.schema.json'])
        Draft202012Validator.check_schema(schema)
        cls.validator=Draft202012Validator(schema)
        cls.old=json.loads(subprocess.check_output(['git','show',BASE+':docs/data/organismes.json'],cwd=ROOT))
        cls.new=copy.deepcopy(cls.old)
        cls.new['schema_version']='0.4.0'
        for a in cls.new['authorities']:
            a['identifiers']['garance']=None

    def test_versions(self):
        self.validator.validate(self.old)
        self.validator.validate(self.new)
        bad=copy.deepcopy(self.old)
        bad['authorities'][0]['identifiers']['garance']=None
        self.assertFalse(self.validator.is_valid(bad))
        bad=copy.deepcopy(self.new)
        del bad['authorities'][0]['identifiers']['garance']
        self.assertFalse(self.validator.is_valid(bad))

    def test_uri(self):
        new=copy.deepcopy(self.new)
        for uri in [PREFIX+'005170', PREFIX+'FRAN_RI_012-a-b', None]:
            new['authorities'][0]['identifiers']['garance']=uri
            self.validator.validate(new)
        for uri in ['123', PREFIX, PREFIX+'a/b', PREFIX+'a\n', PREFIX+'a?b', 123]:
            new['authorities'][0]['identifiers']['garance']=uri
            self.assertFalse(self.validator.is_valid(new),repr(uri))

    def test_interface_syntax_and_cache(self):
        js=self.resources['docs/assets/organismes.js']
        html=self.resources['docs/organismes/index.html']
        self.assertIn('Archives nationales — Garance',js)
        self.assertIn('r.website,r.identifiers.garance',js)
        self.assertIn("'Site officiel','Garance'",js)
        self.assertIn('x.website,x.identifiers.garance',js)
        self.assertIn('organismes.js?v=20261209-168-garance',html)
        with TemporaryDirectory() as d:
            p=Path(d)/'organismes.js'
            p.write_text(js,encoding='utf-8')
            subprocess.run(['node','--check',str(p)],check=True)

if __name__=='__main__':
    unittest.main()
