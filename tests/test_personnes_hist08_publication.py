"""HIST08 : conservation stricte du socle et du visa éditorial du 17/12/2026."""
import copy, hashlib, json, subprocess, sys, unittest
from pathlib import Path
from jsonschema import ValidationError
ROOT=Path(__file__).resolve().parents[1]
BASE='e3cae02642d4c27578868b698684c502bb099f1e'
HIST08_15B='76ecd2d6b17345b6eb81781cf49a07f8a02b3675'
sys.path.insert(0,str(ROOT/'scripts'))
from valider_personnes_hist08 import validate_hist08
from valider_catalogues_personnes import check
from recette.territoires import verifier_organismes_independant as v

def historical(p):return subprocess.check_output(['git','show',HIST08_15B+':'+p],cwd=ROOT)
def read(p):return json.loads(historical(p))
def old(p):return subprocess.check_output(['git','show',BASE+':'+p],cwd=ROOT)
class PublicationHIST08(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.people=read('docs/data/personnes.json');cls.hist=read('docs/data/personnes-fonctions-complementaires.json');cls.org=read('docs/data/organismes.json');cls.schema=read('docs/schemas/personnes-fonctions-complementaires.schema.json')
 def test_exact_delta(self):
  p=json.loads(old('docs/data/personnes.json'));new=self.people['authorities'][1547:]
  self.assertEqual(self.people['authorities'][:1547],p['authorities']);self.assertEqual([x['id'] for x in new],[f'PER-{n:06d}' for n in range(1548,1622)])
  self.assertEqual(hashlib.sha256(json.dumps(new,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()).hexdigest(),'9ce9d1e0b1494a53a871da265a1492ed14c59459aef73ab3583b1de768412c4d')
  self.assertEqual(sum(len(x['identifiers']) for x in new),180);self.assertTrue(all(x['contributions_count']==0 for x in new))
  self.assertEqual(self.people['totals'],{'authorities':1621,'contributions':1980,'notices':1779})
  self.assertEqual({k:v for k,v in self.people.items() if k not in ('authorities','totals')},{k:v for k,v in p.items() if k not in ('authorities','totals')})
 def test_exact_syntheses(self):
  self.assertEqual(hashlib.sha256(historical('docs/data/personnes-fonctions-complementaires.json')).hexdigest(),'2004acdb4ad779e4334ce2027dea6332b8cb406426f6a42cf34926ef60e523bb')
  self.assertEqual(self.hist['totals'],{'lignes':155,'autorites':146,'directions':9,'compositions':146})
  pids=validate_hist08(self.hist,self.people,self.org,self.schema);self.assertTrue({x['id'] for x in self.people['authorities'][1547:]}<=pids)
 def test_conservation(self):
  for p in ('docs/data/personnes-articles.json','docs/data/personnes-fonctions.json','docs/data/personnes-fonctions-editoriales.json','docs/data/personnes-relations-institutionnelles.json','docs/data/organismes.json','docs/assets/personnes/manifest.json','docs/schemas/personnes.schema.json','docs/schemas/personnes-fonctions.schema.json','docs/assets/personnes-editoriales.js','scripts/synchroniser_portraits_publies.py'):
   with self.subTest(path=p):self.assertEqual(historical(p),old(p))
  before=json.loads(old('docs/data/manifest.json'));after=read('docs/data/manifest.json');expected=copy.deepcopy(before);expected['modules']['personnes']['autorites_validees']=1621;expected['modules']['personnes']['fonctions_complementaires']=v.PERSONNES_HIST08_MANIFEST['fonctions_complementaires'];self.assertEqual(after,expected)
 def test_media(self):
  lines=subprocess.check_output(['git','ls-tree','-r',BASE,'--','docs/assets/personnes','docs/assets/organismes/ORG-0534.jpg','docs/assets/organismes/SER-0118.jpg'],cwd=ROOT,text=True).splitlines()
  self.assertEqual(sum(x.endswith('.jpg') for x in lines),56)
  for line in lines:
   meta,p=line.split('\t',1);self.assertEqual(hashlib.sha1(b'blob '+str(len(historical(p))).encode()+b'\0'+historical(p)).hexdigest(),meta.split()[2],p)
 def test_contract(self):
  self.assertEqual(check()['mode'],'PUBLIC_STRICT');self.assertEqual(v.verify_personnes(HIST08_15B),set(v.PERSONNES_HIST08_BLOBS));self.assertEqual(v.verify_personnes(BASE),set(v.PERSONNES_HIST07_BLOBS))
 def test_refus(self):
  for field,value in [('publication_status','CANDIDAT_NON_PUBLIABLE'),('notes','privées')]:
   h=copy.deepcopy(self.hist);h[field]=value
   with self.subTest(field=field),self.assertRaises((ValueError,ValidationError)):validate_hist08(h,self.people,self.org,self.schema)
  for field,value in [('person_id','PER-999999'),('libelle','Texte non visé'),('annee_debut_tri',1995),('note','privée'),('institution_id','ORG-9999')]:
   h=copy.deepcopy(self.hist);h['lignes'][0][field]=value
   with self.subTest(field=field),self.assertRaises((ValueError,ValidationError)):validate_hist08(h,self.people,self.org,self.schema)
if __name__=='__main__':unittest.main()
