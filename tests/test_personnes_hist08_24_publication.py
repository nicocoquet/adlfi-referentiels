"""HIST08.24 : preuve de conservation et unicité de la scission Jean Lassus."""
import csv
import json
import re
import unittest
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator
from hist08_23_snapshot import snapshot_bytes, snapshot_json
from hist08_24_snapshot import snapshot_bytes as hist08_24_bytes, snapshot_json as hist08_24_json
ROOT=Path(__file__).resolve().parents[1]
def read(path):return hist08_24_json(path)

class TestHist0824Publication(unittest.TestCase):
    def test_exact_delta(self):
        path='docs/data/personnes.json'
        old=snapshot_json(path)
        old['authorities'].append({'id':'PER-001649','name':'Jean Lassus','family_name':'Lassus',
             'name_idref':'','identifiers':{'idref':'284799130'},'contributions_count':0,'name_variants':[]})
        old['totals']['authorities']+=1
        self.assertEqual(read(path),old)
        path='docs/data/personnes-articles.json'
        expected=snapshot_json(path)
        with (ROOT/'recette/personnes/HIST08_24_SCISSION.tsv').open(encoding='utf-8',newline='') as h:
            rows=list(csv.DictReader(h,delimiter='\t'))
        self.assertEqual(len(rows),1)
        row=rows[0]
        self.assertEqual((row['per_source'],row['per_destination'],row['idref_destination'],row['article_id'],row['role'],row['position_in_role']),
                         ('PER-000488','PER-001649','284799130','heurist:1519:73:236','collaborateur','1'))
        links=[r for r in expected['contributions'] if (r['article_id'],r['person_id'],r['role'],r['position_in_role'])==
               (row['article_id'],row['per_source'],row['role'],int(row['position_in_role']))]
        self.assertEqual(len(links),1)
        links[0]['person_id']=row['per_destination']
        expected['totals']['authorities']+=1
        self.assertEqual(read(path),expected)
        dates={a['id']:a['year'] for a in expected['articles']}
        self.assertEqual(sorted(dates[r['article_id']] for r in expected['contributions'] if r['person_id']=='PER-000488'),[1943,1970,1971])
        self.assertEqual([dates[r['article_id']] for r in expected['contributions'] if r['person_id']=='PER-001649'],[2016])
        self.assertEqual(expected['totals'],{'articles':2334,'contributions':4041,'authorities':1518})
        self.assertEqual(Counter(r['role'] for r in expected['contributions']),{'auteur':3602,'collaborateur':439})

    def test_manifest_and_conservation(self):
        path='docs/data/manifest.json'
        expected=snapshot_json(path)
        m=expected['modules']['personnes']
        m.update(autorites_validees=1649,revision_alignements='HIST08.24')
        m['articles_lies']['autorites_reliees']=1518
        self.assertEqual(read(path),expected)
        for path in ('docs/data/personnes-chronologie-adlfi.json','docs/data/personnes-fonctions.json',
                     'docs/data/personnes-fonctions-editoriales.json','docs/data/personnes-fonctions-complementaires.json',
                     'docs/data/personnes-relations-institutionnelles.json','docs/data/organismes.json',
                     'docs/personnes/index.html','docs/assets/personnes.js','docs/assets/personnes.css'):
            self.assertEqual(hist08_24_bytes(path),snapshot_bytes(path),path)

    def test_historical_schema_and_ids(self):
        p=read('docs/data/personnes.json')
        Draft202012Validator(read('docs/schemas/personnes.schema.json')).validate(p)
        people=p['authorities']
        values=[(k,v.casefold()) for a in people for k,v in a['identifiers'].items()]
        self.assertEqual(len(values),len(set(values)))
        self.assertEqual(len(values),8028)
        self.assertEqual(p['totals'],{'authorities':1649,'contributions':1980,'notices':1779})
        self.assertEqual(len({a['id'] for a in people}),1649)
        for a in people:
            x=a['identifiers']['idref']
            self.assertRegex(x,r'^[0-9]{8}[0-9X]$')
            self.assertEqual(sum((9-i)*(10 if c=='X' else int(c)) for i,c in enumerate(x))%11,0)
        self.assertEqual([a['id'] for a in people if a['name']=='Jean Lassus'],['PER-000488','PER-001649'])

if __name__=='__main__':unittest.main()
