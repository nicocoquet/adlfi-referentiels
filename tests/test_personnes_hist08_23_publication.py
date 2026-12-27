"""HIST08.23 : replay intégral du delta éditorial et conservation du socle HIST08.22."""
import copy
import csv
import json
import re
import unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_22_snapshot import snapshot_json, snapshot_bytes
from hist08_23_snapshot import snapshot_json as hist08_23_json, snapshot_bytes as hist08_23_bytes
ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return hist08_23_json(path)

def rows(path):
    with (ROOT / path).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))

class TestHist0823Publication(unittest.TestCase):
    def test_exact_authority_delta(self):
        path = 'docs/data/personnes.json'
        expected = snapshot_json(path)
        people = {a['id']: a for a in expected['authorities']}
        aligns = rows('recette/personnes/HIST08_23_ALIGNEMENTS.tsv')
        self.assertEqual(Counter(x['decision'] for x in aligns),
                         {'AJOUT': 357, 'REMPLACEMENT': 1, 'RETRAIT': 1})
        for row in aligns:
            ids = people[row['per']]['identifiers']
            key = row['referentiel']
            self.assertEqual(ids.get(key, ''), row['avant'], row)
            if row['decision'] in ('AJOUT', 'REMPLACEMENT'):
                ids[key] = row['proposition']
            elif row['decision'] == 'RETRAIT':
                del ids[key]
            else:
                self.fail(str(row))
        noms = rows('recette/personnes/HIST08_23_NOMS.tsv')
        self.assertEqual(Counter(x['champ'] for x in noms), {'name': 3, 'name_variants': 5})
        for row in noms:
            a = people[row['per']]
            key = row['champ']
            self.assertIn(key, ('name', 'name_variants'))
            self.assertEqual(a[key], json.loads(row['avant_json']), row)
            new = json.loads(row['apres_json'])
            if key == 'name_variants':
                self.assertEqual(new[:-1], a[key], 'Variantes préexistantes conservées')
                self.assertEqual(len(new), len(a[key]) + 1)
            a[key] = new
        self.assertEqual(read(path), expected)
        self.assertEqual(people['PER-000194']['identifiers']['wikidata'], 'Q143162249')
        self.assertNotIn('idhal', people['PER-000194']['identifiers'])
        self.assertEqual(people['PER-000194']['identifiers']['orcid'], '0000-0003-3565-8681')
        self.assertEqual(people['PER-001613']['identifiers']['bnf'], 'cb11920973z')
        self.assertEqual(people['PER-000155']['identifiers']['openedition'], '216266')
        self.assertEqual(people['PER-000156']['identifiers']['openedition'], '134881')
        self.assertEqual(people['PER-001033']['identifiers']['openedition'], '200866')
        self.assertNotIn('openedition', people['PER-001034']['identifiers'])
        self.assertEqual(people['PER-001539']['name'], 'Christophe John Goddard')
        self.assertEqual(people['PER-001572']['name'], 'Wanda Diebolt')

    def test_conservation(self):
        expected = snapshot_json('docs/data/manifest.json')
        expected['modules']['personnes']['revision_alignements'] = 'HIST08.23'
        self.assertEqual(read('docs/data/manifest.json'), expected)
        paths = ('personnes-articles.json', 'personnes-chronologie-adlfi.json',
                 'personnes-fonctions.json', 'personnes-fonctions-editoriales.json',
                 'personnes-fonctions-complementaires.json', 'personnes-relations-institutionnelles.json',
                 'organismes.json')
        for path in paths:
            p = 'docs/data/' + path
            self.assertEqual(hist08_23_bytes(p), snapshot_bytes(p), p)

    def test_page_simplifiee(self):
        path = 'docs/personnes/index.html'
        before = snapshot_bytes(path)
        expected, n = re.subn(rb'(?m)^  <section class="per-notice" aria-labelledby="statut-recette">\n[\s\S]*?^  </section>\n', b'', before)
        self.assertEqual(n, 1)
        expected, n = re.subn(rb'(?m)^  <p class="per-note">Classement initial : [^\n]*</p>\n', b'', expected)
        self.assertEqual(n, 1)
        self.assertEqual((ROOT / path).read_bytes(), expected)
        for marker in (b'id="per-query"', b'id="per-results"', b'id="per-cards"', b'class="site-footer"'):
            self.assertIn(marker, expected)
        self.assertEqual((ROOT / 'docs/assets/personnes.js').read_bytes(),
                         snapshot_bytes('docs/assets/personnes.js'))

    def test_historical_schema_and_ids(self):
        data = read('docs/data/personnes.json')
        Draft202012Validator(read('docs/schemas/personnes.schema.json')).validate(data)
        people = data['authorities']
        values = [(k, v.casefold()) for a in people for k,v in a['identifiers'].items()]
        self.assertEqual(len(values), len(set(values)))
        self.assertEqual(len(people), 1648)
        self.assertEqual(Counter(k for k,v in values), {'idref':1648,'bnf':1091,'persee':1545,
            'openedition':1266,'wikidata':1443,'orcid':474,'idhal':560})
        self.assertEqual(data['totals'], {'authorities':1648,'contributions':1980,'notices':1779})
        for a in people:
            ids = a['identifiers']
            x = ids['idref']
            self.assertRegex(x, r'^[0-9]{8}[0-9X]$')
            self.assertEqual(sum((9-i)*(10 if c=='X' else int(c)) for i,c in enumerate(x)) % 11, 0)
            if 'orcid' in ids:
                x = ids['orcid'].replace('-', '')
                total = 0
                for c in x[:-1]:
                    total = (total + int(c))*2
                check = (12-total%11)%11
                self.assertEqual(x[-1], 'X' if check==10 else str(check))

if __name__ == '__main__':
    unittest.main()
