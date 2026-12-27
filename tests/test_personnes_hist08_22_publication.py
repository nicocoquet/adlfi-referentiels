"""Contrôles du delta public HIST08.22, relativement au témoin HIST08.21."""
import copy
import csv
import json
import re
import unittest
from pathlib import Path
from collections import Counter
from jsonschema import Draft202012Validator
from hist08_21_snapshot import snapshot_json
from hist08_22_snapshot import snapshot_json as hist08_22_json

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return hist08_22_json(path)

class TestHist0822Publication(unittest.TestCase):
    def test_exact_authority_delta(self):
        path = 'docs/data/personnes.json'
        old = snapshot_json(path)
        expected = copy.deepcopy(old)
        expected['schema_version'] = '0.8.0'
        expected['authorities'].append({
            'id': 'PER-001648', 'name': 'François Lévêque',
            'family_name': 'Lévêque', 'name_idref': '',
            'identifiers': {}, 'contributions_count': 0, 'name_variants': []
        })
        expected['totals']['authorities'] += 1
        people = {a['id']: a for a in expected['authorities']}
        with (ROOT / 'recette/personnes/HIST08_22_ALIGNEMENTS.tsv').open(encoding='utf-8') as f:
            for row in csv.DictReader(f, delimiter='\t'):
                ids = people[row['per']]['identifiers']
                key = row['referentiel']
                self.assertEqual(ids.get(key, ''), row['avant'], row)
                if row['decision'] in ('AJOUT', 'REMPLACEMENT'):
                    ids[key] = row['proposition']
                elif row['decision'] == 'RETRAIT':
                    del ids[key]
                elif row['decision'] != 'REITERATION':
                    self.fail(str(row))
        actual = read(path)
        self.assertEqual(expected, actual)
        self.assertEqual(people['PER-000468']['identifiers']['orcid'], '0000-0003-0090-9110')
        self.assertEqual(people['PER-000468']['identifiers']['persee'], '288214')
        self.assertEqual(people['PER-001648']['identifiers']['idref'], '279763840')
        self.assertEqual(people['PER-000035']['identifiers']['persee'], '309034')
        self.assertEqual(people['PER-000035']['identifiers']['openedition'], '135121')

    def test_exact_bibliographic_delta(self):
        path = 'docs/data/personnes-articles.json'
        expected = snapshot_json(path)
        rows = [r for r in expected['contributions'] if
                r['person_id'] == 'PER-000468' and r['article_id'] == 'heurist:1519:73:42229']
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['role'], rows[0]['position_in_role']), ('auteur', 4))
        rows[0]['person_id'] = 'PER-001648'
        expected['totals']['authorities'] += 1
        self.assertEqual(read(path), expected)
        self.assertTrue(any(r['person_id'] == 'PER-000468' and r['article_id'] == 'heurist:1519:73:902'
                            for r in expected['contributions']))
        self.assertEqual(expected['totals'], {'articles': 2334, 'contributions': 4041, 'authorities': 1517})

    def test_manifest_and_id_checks(self):
        expected = snapshot_json('docs/data/manifest.json')
        module = expected['modules']['personnes']
        module.update(data_schema='0.8.0', autorites_validees=1648)
        module['articles_lies']['autorites_reliees'] = 1517
        self.assertEqual(read('docs/data/manifest.json'), expected)
        actual = read('docs/data/personnes.json')
        schema = read('docs/schemas/personnes.schema.json')
        Draft202012Validator(schema).validate(actual)
        people = actual['authorities']
        values = [(k, v.casefold()) for a in people for k, v in a['identifiers'].items()]
        self.assertEqual(len(values), len(set(values)))
        self.assertEqual(Counter(k for k, v in values), {
            'idref': 1648, 'bnf': 1073, 'persee': 1459, 'wikidata': 1437,
            'openedition': 1069, 'orcid': 456, 'idhal': 529})
        for a in people:
            ids = a['identifiers']
            x = ids['idref']
            self.assertRegex(x, r'^[0-9]{8}[0-9X]$')
            self.assertEqual(sum((9-i)*(10 if c == 'X' else int(c)) for i,c in enumerate(x)) % 11, 0)
            if 'orcid' in ids:
                x = ids['orcid'].replace('-', '')
                total = 0
                for c in x[:-1]:
                    total = (total + int(c))*2
                check = (12 - total % 11) % 11
                self.assertEqual(x[-1], 'X' if check == 10 else str(check))

if __name__ == '__main__':
    unittest.main()
