# CA09.5I.5d : conservation des lots et contrôle du corpus historique qualifié.
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = '540399a06f42a042c2a4e0aaaeee945b6f035ae5'
BLOBS = {'personnes.json': '694a7f879ea11690d23e2d8fa730d54233a553dd', 'personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80', 'personnes-fonctions.json': '97ec5f12e53d7889445b57571b482a52cdbe4fda', 'manifest.json': '58fe37f4143e2ca087bf635606ca7c1a446018da'}
DELIVERY = {'personnes.json': 'd30f86291ef2ee3314171fec258d38aa6ea6c75b', 'personnes-fonctions.json': '12e36c95f9d926e067bd3ed73cd44e6a1aa9b147', 'manifest.json': '3fbb2cee2555b1210dc13361b25cb5b888ce2331', 'personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80'}
COUNTS = {'PERSEE-bspf_0249-7638_1952_num_49_8_5077': 31, 'PERSEE-galia_0016-4119_1946_num_4_1_2009': 4, 'PERSEE-anami_0003-4398_1942_num_54_213_5613': 8, 'PERSEE-bspf_0249-7638_1951_num_48_9_2931': 1, 'PERSEE-galia_0016-4119_1948_num_6_2_2112': 32, 'PERSEE-galia_0016-4119_1950_num_8_1_1286': 1, 'PERSEE-galia_0016-4119_1947_num_5_1_2037': 30, 'PERSEE-galia_0016-4119_1956_num_14_2_1485': 32, 'PERSEE-galia_0016-4119_1952_num_10_1_3401': 1, 'PERSEE-galia_0016-4119_1953_num_11_2_1355': 32, 'PERSEE-galia_0016-4119_1954_num_12_2_1418': 3}
GAUTHIER = {'name': 'Henri Gauthier', 'family_name': 'Gauthier', 'name_idref': '', 'identifiers': {'idref': '076934578', 'persee': '651189', 'bnf': 'cb16143291d', 'wikidata': 'Q138572307'}, 'contributions_count': 0, 'name_variants': [], 'id': 'PER-001533'}


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def historical(name):
    raw = subprocess.check_output(['git','show',BASE+':docs/data/'+name],cwd=ROOT)
    if blob(raw) != BLOBS[name]:
        raise ValueError('Témoin de référence divergent : '+name)
    return raw


def current(name):
    return subprocess.check_output(['git','show','d0478274cc72a8ca01d8935cf88ca8d3588bd327:docs/data/'+name],cwd=ROOT)


class TestCA09CorpusHistorique(unittest.TestCase):
    def test_exact_delivery(self):
        for name in ('personnes.json','personnes-fonctions.json','personnes-articles.json'):
            self.assertEqual(blob(current(name)), DELIVERY[name], name)
        self.assertEqual(current('personnes-articles.json'), historical('personnes-articles.json'))

    def test_preservation_people(self):
        old=json.loads(historical('personnes.json'))
        new=json.loads(current('personnes.json'))
        self.assertEqual(new['authorities'],old['authorities']+[GAUTHIER])
        self.assertEqual(new['totals'],{'authorities':1533,'contributions':1980,'notices':1779})
        new['authorities']=old['authorities'];new['totals']=old['totals']
        self.assertEqual(new,old)

    def test_preservation_functions(self):
        old=json.loads(historical('personnes-fonctions.json'))
        new=json.loads(current('personnes-fonctions.json'))
        before={a['id']:a for a in old['attestations']}
        after={a['id']:a for a in new['attestations']}
        self.assertEqual(len(before),207)
        self.assertEqual(len(after),382)
        self.assertEqual(len(after),len(new['attestations']))
        self.assertEqual({k:after[k] for k in before},before)
        sources={s['id']:s for s in new['sources']}
        self.assertEqual(len(sources),18)
        self.assertEqual({s['id']:sources[s['id']] for s in old['sources']},{s['id']:s for s in old['sources']})
        adds=[a for k,a in after.items() if k not in before]
        self.assertEqual(len(adds),175)
        self.assertEqual(Counter(a['source_id'] for a in adds),COUNTS)
        self.assertEqual(len({(a['person_id'],a['source_id'],a['series'],a['source_scope'],a['function_code']) for a in adds}),175)
        self.assertEqual({a['id'] for a in adds if a['person_id']=='PER-001533'},{'TERR-CA09-A-0355','TERR-CA09-A-0413'})
        for a in adds:
            self.assertEqual(a['validation'],'validated')
            self.assertIsNone(a['institution_id']);self.assertIsNone(a['territory_id'])
            self.assertFalse({'start','end','mandate_start','mandate_end','appointment_date','cessation_date'} & a.keys())
        self.assertEqual(new['totals'],{'sources':18,'attestations':382,'authorities':92})
        self.assertEqual(len({a['person_id'] for a in after.values()}),92)
        new['sources']=old['sources'];new['attestations']=old['attestations'];new['totals']=old['totals']
        self.assertEqual(new,old)

    def test_manifest_and_qualification(self):
        from recette.territoires import verifier_organismes_independant as v
        old=json.loads(historical('manifest.json'))['modules']['personnes']
        new=json.loads(current('manifest.json'))['modules']['personnes']
        old['autorites_validees']=1533
        old['fonctions_liees'].update(sources=18,attestations=382,autorites_reliees=92)
        self.assertEqual(new,old)
        self.assertEqual(v.qualified_personnes_blobs(new),v.PERSONNES_CA09_HISTORIQUE_BLOBS)
        self.assertEqual(v.verify_personnes('d0478274cc72a8ca01d8935cf88ca8d3588bd327'),set(v.PERSONNES_CA09_HISTORIQUE_BLOBS))
        self.assertEqual(v.qualified_personnes_blobs(v.PERSONNES_CA09_MANIFEST),v.PERSONNES_CA09_BLOBS)
        self.assertEqual(v.qualified_personnes_blobs(v.PERSONNES_CA09_ANNUAIRES_MANIFEST),v.PERSONNES_CA09_ANNUAIRES_BLOBS)
        self.assertEqual({k for k in v.PERSONNES_CA09_ANNUAIRES_BLOBS if v.PERSONNES_CA09_ANNUAIRES_BLOBS[k]!=v.PERSONNES_CA09_HISTORIQUE_BLOBS[k]}, {'docs/data/personnes.json','docs/data/personnes-fonctions.json'})
        altered=copy.deepcopy(new);altered['fonctions_liees']['attestations']+=1
        self.assertIsNone(v.qualified_personnes_blobs(altered))
