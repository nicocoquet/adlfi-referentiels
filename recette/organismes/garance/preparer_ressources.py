"""CA09.5I.5f.8c : préparer les ressources v0.4 hors des données publiques."""
from __future__ import annotations
import copy
import hashlib
import json
import subprocess
from pathlib import Path

BASE = 'aa6fe502f3aaf4b33fd67790d7b838c51c8390d7'
BLOBS = {
    'docs/schemas/organismes.schema.json':'5350b5e0c1ae376f9c09539b463ec9d65d799efd',
    'docs/assets/organismes.js':'896a69cc804f1e52080487065b675931e96807da',
    'docs/organismes/index.html':'7138e6f05c6c6ca649c822c4aa826a3335d3d679',
}
# The final negative lookahead enforces absolute end of input in Python and JS.
PATTERN = r'^https://rdf\.archives-nationales\.culture\.gouv\.fr/agent/[A-Za-z0-9_-]+(?![\s\S])'

def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Ancre divergente : '+old[:100])
    return s.replace(old,new,1)

def schema_candidate(data):
    d=copy.deepcopy(data)
    if d['properties']['schema_version'] != {'const':'0.3.0'}:
        raise ValueError('Version source inattendue')
    d['properties']['schema_version']={'enum':['0.3.0','0.4.0']}
    i=d['$defs']['authority']['properties']['identifiers']
    if i != {'type':'object'}:
        raise ValueError('Contrat identifiers divergent')
    i['properties']={'garance':{'oneOf':[{'type':'null'},{'type':'string','pattern':PATTERN}]}}
    def rule(x):
        return {'properties':{'authorities':{'items':{'properties':{'identifiers':x}}}}}
    d.setdefault('allOf',[]).append({'if':{'properties':{'schema_version':{'const':'0.4.0'}}},
        'then':rule({'required':['garance']}),'else':rule({'not':{'required':['garance']}})})
    return d

def js_candidate(s):
    s=once(s,'r.identifiers.rnsr,r.identifiers.lab,r.identifiers.ror,r.website',
           'r.identifiers.rnsr,r.identifiers.lab,r.identifiers.ror,r.website,r.identifiers.garance')
    anchor="    let rnsr=r.identifiers.rnsr?link('https://rnsr.adc.education.fr/structure/'+encodeURIComponent(r.identifiers.rnsr),r.identifiers.rnsr):null;"
    new_line = r"    const garance = typeof r.identifiers.garance === 'string' && /^https:\/\/rdf\.archives-nationales\.culture\.gouv\.fr\/agent\/[A-Za-z0-9_-]+(?![\s\S])/.test(r.identifiers.garance) ? link(r.identifiers.garance, r.identifiers.garance.split('/').pop()) : null;"
    s=once(s,anchor,anchor+'\n'+new_line)
    anchor = "${row('Wikidata',esc(r.identifiers.wikidata||'Non renseigné'))}"
    s=once(s,anchor,anchor+"${garance?row('Archives nationales — Garance',garance):''}")
    s=once(s,"'ROR','RNSR','Site officiel'];","'ROR','RNSR','Site officiel','Garance'];")
    s=once(s,'x.identifiers.ror,x.identifiers.rnsr,x.website]);',
           'x.identifiers.ror,x.identifiers.rnsr,x.website,x.identifiers.garance]);')
    return s

def prepare(repo):
    raw={}
    for path,expected in BLOBS.items():
        data=subprocess.check_output(['git','-C',str(repo),'show',BASE+':'+path])
        if blob(data)!=expected:
            raise ValueError('Blob divergent : '+path)
        raw[path]=data.decode('utf-8')
    return {
        'docs/schemas/organismes.schema.json':json.dumps(schema_candidate(json.loads(raw['docs/schemas/organismes.schema.json'])),ensure_ascii=False,indent=2)+'\n',
        'docs/assets/organismes.js':js_candidate(raw['docs/assets/organismes.js']),
        'docs/organismes/index.html':once(raw['docs/organismes/index.html'],'organismes.js?v=20261203-167B1','organismes.js?v=20261209-168-garance'),
    }
