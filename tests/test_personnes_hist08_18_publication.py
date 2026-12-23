"""HIST08.18 : conservation des témoins, admission strictement visée, delta exact."""
import copy
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from jsonschema import Draft202012Validator, ValidationError
from hist08_21_snapshot import snapshot_bytes
ROOT = Path(__file__).resolve().parents[1]
BASE = 'dde1873d7bca3c6ca91c2b98061877cb50bdf415'
sys.path.insert(0,str(ROOT/'scripts'))
from valider_catalogues_personnes import check, validate_adlfi_chronologie
from valider_personnes_hist08 import validate_hist08
from valider_personnes_fonctions import validate
from valider_hist07_public import validate_public

def old(path):
    return subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT)

def read(path):
    return json.loads(snapshot_bytes(path))

class TestHIST0818(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read('docs/data/personnes.json')
        cls.h = read('docs/data/personnes-fonctions-complementaires.json')
        cls.oldp = json.loads(old('docs/data/personnes.json'))
        cls.oldh = json.loads(old('docs/data/personnes-fonctions-complementaires.json'))
        cls.org = read('docs/data/organismes.json')
        cls.bib = read('docs/data/personnes-articles.json')
        cls.func = read('docs/data/personnes-fonctions.json')
        cls.ed = read('docs/data/personnes-fonctions-editoriales.json')
        cls.rel = read('docs/data/personnes-relations-institutionnelles.json')
        cls.pschema = read('docs/schemas/personnes.schema.json')
        cls.hschema = read('docs/schemas/personnes-fonctions-complementaires.schema.json')
        cls.hids = validate_hist08(cls.h, cls.p, cls.org, cls.hschema)
        cls.edids = validate_public(cls.p, cls.ed, cls.rel, cls.org)
    def test_exact_conservation_and_delta(self):
        self.assertEqual(self.p['authorities'][:1621],self.oldp['authorities'])
        self.assertEqual([a['id'] for a in self.p['authorities'][1621:]],
                         [f'PER-{n:06d}' for n in range(1622,1648)])
        self.assertEqual({k:v for k,v in self.p.items() if k not in ('authorities','totals','schema_version')},
                         {k:v for k,v in self.oldp.items() if k not in ('authorities','totals','schema_version')})
        self.assertEqual(self.p['totals'],{'authorities':1647,'contributions':1980,'notices':1779})
        self.assertEqual(hashlib.sha256(snapshot_bytes('docs/data/personnes.json')).hexdigest(),
                         '8993d70247a5507be535165c4cfefc060c0c5fe28822a561af431adc76b63b68')
        self.assertEqual(hashlib.sha256(snapshot_bytes('docs/data/personnes-fonctions-complementaires.json')).hexdigest(),
                         '29a308e11e8120514173147885118073ae7cff94582fecb9ae2fcac6d6089b76')
    def test_syntheses(self):
        before={r['id']:r for r in self.oldh['lignes']}
        after={r['id']:r for r in self.h['lignes']}
        self.assertEqual(len(before.keys() & after.keys()),155)
        self.assertEqual(len(after.keys()-before.keys()),82)
        self.assertEqual(sum(after[k]==v for k,v in before.items()),140)
        for k,r in before.items():
            n=after[k]
            if n!=r:
                self.assertEqual(set(n['annees_attestees'])-set(r['annees_attestees']),{2011})
                self.assertTrue(set(r['annees_attestees']) <= set(n['annees_attestees']))
                self.assertEqual({k:v for k,v in n.items() if k not in ('annees_attestees','annee_debut_tri','libelle')},
                                 {k:v for k,v in r.items() if k not in ('annees_attestees','annee_debut_tri','libelle')})
        self.assertEqual(self.h['totals'],{'lignes':237,'autorites':178,'directions':26,'compositions':211})
    def test_other_modules_unchanged(self):
        for path in ('docs/data/personnes-articles.json','docs/data/personnes-fonctions.json',
                     'docs/data/personnes-fonctions-editoriales.json','docs/data/personnes-relations-institutionnelles.json',
                     'docs/data/organismes.json','docs/assets/personnes/manifest.json',
                     'docs/personnes/index.html',
                     'docs/schemas/personnes-fonctions.schema.json'):
            self.assertEqual(snapshot_bytes(path),old(path),path)
        m=json.loads(old('docs/data/manifest.json'))
        p=m['modules']['personnes']
        p.update(data_schema='0.7.0',autorites_validees=1647)
        p['fonctions_complementaires'].update(data_schema='0.2.0',lignes=237,autorites_reliees=178,directions=26,compositions=211)
        p['chronologie_notices']={'status': 'pilote', 'data': 'data/personnes-chronologie-adlfi.json', 'data_schema': '0.2.0', 'source': 'OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv', 'source_sha256': '8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3', 'publication_source_sha256': '098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280', 'notices': 1779, 'operation_dated': 1778, 'operation_undated': 1, 'perimetre': 'Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément'}
        self.assertEqual(read('docs/data/manifest.json'),m)
    def test_compact_function_lists_only(self):
        path = 'docs/assets/personnes.css'
        expected = '\n/* HIST08.19 — espacement compact, limité aux listes de fonctions. */\n.per-doc-list--functions > .per-doc-item{margin-bottom:3px!important}\n.per-doc-list--functions > .per-doc-item:last-child{margin-bottom:0!important}\n'.encode('utf-8')
        self.assertEqual(snapshot_bytes(path), old(path)+expected+'\n/* HIST08.20 — bordure du disque Wikidata sur fond blanc. */\n.per-logo--wikidata.per-logo--image-loaded .per-logo-image{outline:1px solid #c5ced1;outline-offset:0}\n'.encode('utf-8')+'\n/* HIST08.21 — bibliographie et sous-titres alignés sur le titre, sans marge héritée. */\n.per-card .per-doc-list--publications > li > .per-doc-biblio,\n.per-card .per-doc-list--publications > li > .per-doc-subtitle{display:block;color:#71838b;font-size:11px;margin:3px 0 0;padding:0;text-indent:0}\n.per-card .per-doc-list--publications > li > .per-doc-title{margin-left:0}\n.per-doc-list--publications .per-doc-biblio em{font-style:italic}\n'.encode('utf-8'))
        path = 'docs/assets/personnes-editoriales.js'
        self.assertEqual(snapshot_bytes(path),
                         old(path).replace(b"make('ul','per-doc-list')",
                                           b"make('ul','per-doc-list per-doc-list--functions')",1))
    def test_ministres_presidence_cnra(self):
        rows = [r for r in self.h['lignes'] if r['fonction_code']=='CNRA-PRES']
        self.assertEqual(len(rows),17)
        self.assertTrue(all(r['libelle'].startswith("Ministre de la Culture, présidence du CNRA (")
                            for r in rows))
        self.assertTrue(all(r['institution_id']=='ORG-0771' for r in rows))
        bad=copy.deepcopy(self.h)
        r=next(r for r in bad['lignes'] if r['fonction_code']=='CNRA-PRES')
        r['libelle']=r['libelle'].replace("Ministre de la Culture, présidence du CNRA","Présidence du CNRA")
        with self.assertRaises((ValueError,ValidationError)):
            validate_hist08(bad,self.p,self.org,self.hschema)
    def test_adlfi_chronology_exact(self):
        path = 'docs/data/personnes-chronologie-adlfi.json'
        chrono = read(path)
        self.assertEqual(hashlib.sha256(snapshot_bytes(path)).hexdigest(),
                         "6b58ddb4ceb95f59e70d2aa04b76f1fb911127ef363bd27ef4719e4ef301f829")
        meta = read('docs/data/manifest.json')['modules']['personnes']['chronologie_notices']
        validate_adlfi_chronologie(chrono,self.p,meta)
        self.assertEqual(chrono["totals"],{"notices":1779,"operation_dated":1778,"operation_undated":1})
        self.assertEqual((min(r["publication_year"] for r in chrono["notices"]),max(r["publication_year"] for r in chrono["notices"])),(2001,2026))
        dates=[r["operation_year"] for r in chrono["notices"] if r["operation_year"] is not None]
        self.assertEqual((min(dates),max(dates)),(1991,2025))
        self.assertEqual([r["handle"] for r in chrono["notices"] if r["operation_year"] is None],["20.500.13089/1474m"])
        self.assertTrue(any(r["subtitle"]=="Fouille programmée (2009, 2012)" and r["operation_year"]==2012 for r in chrono["notices"]))
        self.assertEqual(sum(bool(r["subtitle"]) for r in chrono["notices"]),1778)
        for mutation in ('missing','duplicate','wrong_url','source','date','publication_source'):
            bad=copy.deepcopy(chrono)
            if mutation=='missing':bad['notices'].pop()
            elif mutation=='duplicate':bad['notices'].append(bad['notices'][0])
            elif mutation=='wrong_url':bad['notices'][0]['url']='https://journals.openedition.org/adlfi/999999999'
            elif mutation=='source':bad['source']['sha256']='0'*64
            elif mutation=='publication_source':bad['publication_source']['sha256']='0'*64
            else:bad['notices'][0]['operation_year']=1990
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                validate_adlfi_chronologie(bad,self.p,meta)
    def test_exception_idref_exact(self):
        new=self.p['authorities'][1621:]
        absent={a['id'] for a in self.p['authorities'] if 'idref' not in a['identifiers']}
        self.assertEqual(absent,{'PER-001623','PER-001624','PER-001626','PER-001627','PER-001628','PER-001630'})
        self.assertTrue(all(a['id'] in self.hids and a['contributions_count']==0 and a['identifiers'] for a in new))
        self.assertEqual(sum(len(a['identifiers']) for a in new),74)
        all_ids=[(k,v.casefold()) for a in self.p['authorities'] for k,v in a['identifiers'].items()]
        self.assertEqual(len(set(all_ids)),len(all_ids))
        self.assertFalse(absent & {x['person_id'] for x in self.bib['contributions']})
        self.assertFalse(absent & {x['person_id'] for x in self.p['contributions']})
        with self.assertRaisesRegex(ValueError,'IdRef obligatoire hors admission HIST08'):
            validate(self.p,self.bib,self.func,editorial_ids=self.edids,complementary_ids=self.hids-{'PER-001624'})
        b=copy.deepcopy(self.p)
        next(a for a in b['authorities'] if a['id']=='PER-001624')['identifiers']={}
        with self.assertRaises(ValidationError):Draft202012Validator(self.pschema).validate(b)
        b=copy.deepcopy(self.p);b['schema_version']='0.6.0'
        with self.assertRaises(ValidationError):Draft202012Validator(self.pschema).validate(b)
    def test_backward_compatibility_and_strict_catalogue(self):
        Draft202012Validator(self.pschema).validate(self.oldp)
        validate_hist08(self.oldh,self.oldp,self.org,self.hschema)
        self.assertEqual(check(root=ROOT)['mode'],'PUBLIC_STRICT')
        bad=copy.deepcopy(self.h);bad['schema_version']='0.1.0'
        with self.assertRaises(ValidationError):validate_hist08(bad,self.p,self.org,self.hschema)
    def test_pegard(self):
        row=next(x for x in self.h['lignes'] if x['person_id']=='PER-001647')
        self.assertEqual((row['fonction_code'],row['annee_debut'],row['annee_fin']),('CNRA-PRES',2026,None))

if __name__=='__main__':unittest.main()
