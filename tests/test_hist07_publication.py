"""Contrat de conservation de la livraison HIST07, indépendante des recettes anciennes."""
import copy, hashlib, json, subprocess, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE='54630438ac986527a1542fe3a50c5bd86fb0b73d'

def read(name):return json.loads((ROOT/'docs/data'/name).read_bytes())
def old(name):return subprocess.check_output(['git','show',BASE+':docs/data/'+name],cwd=ROOT)
class PublicationHIST07(unittest.TestCase):
    def test_people(self):
        a=json.loads(old('personnes.json'));b=json.loads(subprocess.check_output(['git','show','e3cae02642d4c27578868b698684c502bb099f1e:docs/data/personnes.json'],cwd=ROOT))
        self.assertEqual(b['authorities'][:1534],a['authorities'])
        self.assertEqual([x['id'] for x in b['authorities'][1534:]],[f'PER-{n:06d}' for n in range(1535,1548)])
        self.assertEqual(b['totals'],{'authorities':1547,'contributions':1980,'notices':1779})
        for k in a.keys()-{'authorities','totals','scope_note'}:self.assertEqual(a[k],b[k],k)
        for n in ('personnes-articles.json','personnes-fonctions.json'):self.assertEqual(subprocess.check_output(['git','show','e3cae02642d4c27578868b698684c502bb099f1e:docs/data/'+n],cwd=ROOT),old(n))
    def test_organismes(self):
        from jsonschema import Draft202012Validator
        a=json.loads(old('organismes.json'));b=read('organismes.json')
        raw=(ROOT/'docs/data/organismes.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'8185bcdbdac51832b971724ce14a92c45824b318e8d2226372daae1758de0f18')
        self.assertEqual(b['provenance']['source_sha256'],'2d402f3fd2db4ecdb171db1a8138202754b404eb490abb737d37b071c440f4e0')
        before={x['id']:x for x in a['authorities']};after={x['id']:x for x in b['authorities']}
        self.assertEqual(len(after),len(b['authorities']));self.assertTrue(before.keys()<=after.keys())
        self.assertEqual(after.keys()-before.keys(),{'ORG-0773','ORG-0774','ORG-0775'})
        acronyms={'ORG-'+x for x in '0002 0014 0087 0173 0196 0206 0339 0403 0491 0537 0588 0661 0671 0672 0673 0674 0687 0688 0717 0720 0746'.split()}
        names={'ORG-0173':'JCB Lyannaj','ORG-0687':'Belisama','ORG-0688':'GraF&MERS','ORG-0720':'Terra novA'}
        expected=copy.deepcopy(before)
        for k in acronyms:expected[k]['names']['acronym']=None
        for k,v in names.items():expected[k]['names']['preferred']=v
        expected['ORG-0771']['identifiers']['wikidata']='https://www.wikidata.org/wiki/Q2994162'
        expected['ORG-0771']['website']='https://www.culture.gouv.fr/thematiques/archeologie/acteurs-formations/les-instances-scientifiques-de-l-archeologie/le-conseil-national-de-la-recherche-archeologique'
        expected['ORG-0771']['quality']['no_website']=False
        self.assertEqual({k:after[k] for k in before},expected)
        for k in ('relations','locations','aliases'):self.assertEqual(a[k],b[k],k)
        self.assertIsNone(after['ORG-0774']['classification']['sector'])
        schema=json.loads((ROOT/'docs/schemas/organismes.schema.json').read_bytes());Draft202012Validator(schema).validate(b)
    def test_organismes_resources(self):
        expected={
            'docs/assets/organismes.js':'189161396efb4cf6775acdcebe96d44dba5a8153',
            'docs/organismes/index.html':'e34f0866dc4548bf0f49c8484084fa28084fb9bd',
        }
        from recette.territoires.verifier_organismes_independant import verify_jasper
        jasper = verify_jasper()
        if jasper:
            expected['docs/organismes/index.html'] = jasper['docs/organismes/index.html']
        for path, digest in expected.items():
            raw=(ROOT/path).read_bytes()
            self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),digest,path)
    def test_cross_catalogues(self):
        from recette.territoires import verifier_organismes_independant as v
        v.verify_organismes();self.assertEqual(v.verify_personnes(ref='e3cae02642d4c27578868b698684c502bb099f1e'),set(v.PERSONNES_HIST07_BLOBS))
        self.assertEqual(v.verify_personnes(ref="dde1873d7bca3c6ca91c2b98061877cb50bdf415"),set(v.PERSONNES_HIST08_BLOBS))
        self.assertEqual(v.verify_personnes(ref="a950da1b565c3221ea6447984b160161fa2f816d"),set(v.PERSONNES_HIST08_18_BLOBS))
        self.assertEqual(v.verify_personnes(ref="ead9389716b5451597cffc3de301519a3cdc4014"),set(v.PERSONNES_HIST08_22_BLOBS))
        self.assertEqual(v.verify_personnes(ref="f0f742617227ab7e00e14f21d496ae84d1eeb90f"),set(v.PERSONNES_HIST08_23_BLOBS))
        self.assertEqual(v.verify_personnes(ref="aae70f96782841398e6c63d91d481e863dda27f3"),set(v.PERSONNES_HIST08_24_BLOBS))
        self.assertEqual(v.verify_personnes(ref="78ea7106f34b3b75d866ab227c21c8b98f75ac5f"),set(v.PERSONNES_HIST08_25_BLOBS))
        self.assertEqual(v.verify_personnes(ref="43c5d72a85cd6e4671cf277cdb21a4d4d51f7e0b"),set(v.PERSONNES_HIST08_26_BLOBS))
        self.assertEqual(v.verify_personnes(ref="64c240ff777fc9c4dfdaf2ebcfed206acc0fc2e5"),set(v.PERSONNES_HIST08_27_BLOBS))
        self.assertEqual(v.verify_personnes(ref="3c88b21aa808c9e6d1d57a1ea7d5d14a8251b148"),set(v.PERSONNES_HIST08_28_BLOBS))
        self.assertEqual(v.verify_personnes(ref="0d8eff01946a4307b9f937078df1094d0ba5c0c1"),set(v.PERSONNES_HIST08_29_BLOBS))
        self.assertEqual(v.verify_personnes(ref="8ed869974e00c6740548df96f6a2764ae04f5f25"),set(v.PERSONNES_HIST08_30_BLOBS))
        self.assertEqual(v.verify_personnes(ref="da6ccdea76255acdf246705d2aa4397582712e96"),set(v.PERSONNES_HIST08_31_BLOBS))
        self.assertEqual(v.verify_personnes(ref="73a055dc823cb187f763afd62f176cc88dfef903"),set(v.PERSONNES_HIST08_32_BLOBS))
        self.assertEqual(v.verify_personnes(ref="e5e044ce4cb7e7d31bdf35433b60e31bd8be8099"),set(v.PERSONNES_HIST08_33_BLOBS))
        self.assertEqual(v.verify_personnes(ref="caf75f9804abf011c56c28dbd769eef14bc17d21"),set(v.PERSONNES_HIST08_34_BLOBS))
        self.assertEqual(v.verify_personnes(ref="61f167c569573afd3e2e4d5c25bab8ff249f0cbe"),set(v.PERSONNES_HIST08_35_BLOBS))
        self.assertEqual(v.verify_personnes(ref="fed985cbd86d69f16984fd2a9ec9fb02ba271198"),set(v.PERSONNES_HIST08_36_BLOBS))
        self.assertEqual(v.verify_personnes(ref="ef0264d51adc1ae61c05efe956ae7324f781001f"),set(v.PERSONNES_HIST08_37_BLOBS))
        self.assertEqual(v.verify_personnes(ref="ad263d755e957dcc06ac27896759a3a52bd62903"),set(v.PERSONNES_HIST08_38_BLOBS))
        self.assertEqual(v.verify_personnes(ref="d6b428bb08c419ff6417f3dbcac261aa357553fe"),set(v.PERSONNES_HIST08_39_BLOBS))
        self.assertEqual(v.verify_personnes(),set(v.PERSONNES_HIST08_40_BLOBS))
        m=read('manifest.json');before=json.loads(old('manifest.json'))
        self.assertEqual({k:w for k,w in m['modules'].items() if k not in ('organismes','personnes')},{k:w for k,w in before['modules'].items() if k not in ('organismes','personnes')})
        self.assertEqual(m['modules']['organismes']['version_maitre'],'1.69')
if __name__=='__main__':unittest.main()
