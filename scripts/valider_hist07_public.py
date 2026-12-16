"""Projection explicite HIST07.10 -> contrat de publication ; aucune écriture Git."""
import json, hashlib, re
from pathlib import Path
from collections import Counter

def require(c,m):
    if not c: raise ValueError(m)
def read(p): return json.loads(Path(p).read_bytes())
def dump(p,v): Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def unique(rows,k):
    ids={r[k] for r in rows}; require(len(ids)==len(rows),'Doublons : '+k); return ids

def validate_public(p,e,r,o):
    require(p['publication_status']=='PUBLIC_PILOT','Personnes non public')
    ids=unique(p['authorities'],'id'); orgs=unique(o['authorities'],'id'); orgmap={x['id']:x for x in o['authorities']}
    require(len(ids)==p['totals']['authorities'] and len(orgs)==o['totals']['authorities'],'Effectifs autorités')
    for d,kind in [(e,'personnes-fonctions-editoriales'),(r,'personnes-relations-institutionnelles')]:
        require(d['publication_status']=='PUBLIC_PILOT' and d['schema_version']=='0.1.0' and d['dataset']=='adlfi-referentiels/'+kind,'Contrat public')
    require(set(e)=={'dataset','schema_version','publication_status','scope_note','attestations','mandats_direction','totals'},'Champs éditoriaux non publics')
    require(set(r)=={'dataset','schema_version','publication_status','scope_note','relations','totals'},'Champs relationnels non publics')
    a=e['attestations']; m=e['mandats_direction']; unique(a+m,'id'); pairs=set()
    for x in a:
        require(set(x)=={'id','person_id','revue','fonction','millesime','continuite'},'Champ annuel non public')
        require(x['person_id'] in ids and x['revue']=='Gallia' and x['fonction']=='membre_comite_redaction' and type(x['millesime']) is int and 1986<=x['millesime']<=2026 and type(x['continuite']) is bool and (not x['continuite'] or x['millesime']==2026),'Attestation invalide')
        k=(x['person_id'],x['millesime']);require(k not in pairs,'Mention dupliquée');pairs.add(k)
    for x in m:
        require(set(x)=={'id','person_id','revue','fonction','annee_debut','annee_fin','date_debut','date_fin','precision_debut','precision_fin'},'Champ mandat non public')
        require(x['person_id'] in ids and x['revue']=='Gallia' and x['fonction']=='direction_revue' and type(x['annee_debut']) is int and 1943<=x['annee_debut']<=2026 and (x['annee_fin'] is None or type(x['annee_fin']) is int and x['annee_debut']<=x['annee_fin']<=2026),'Mandat invalide')
    editorial_ids={x['person_id'] for x in a+m}; require(e['totals']=={'attestations':len(a),'mandats':len(m),'autorites':len(editorial_ids)},'Totaux éditoriaux')
    rows=r['relations']; unique(rows,'id'); pairs=set()
    for x in rows:
        require(set(x)=={'id','person_id','organisation_id','relation_type','date_start','date_end','date_attestation','temporal_status','label','validation_status'},'Champ relationnel non public')
        require(x['person_id'] in ids and x['organisation_id'] in orgs,'Cible orpheline')
        require(x['relation_type'] in ('employment','affiliation') and x['temporal_status'] in ('current','ended','unknown') and x['validation_status']=='editorial_reviewed' and isinstance(x['label'],str) and x['label'].strip(),'Relation invalide')
        require(all(v is None or isinstance(v,str) and re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?',v) for v in (x['date_start'],x['date_end'],x['date_attestation'])),'Date invalide')
        require(not x['date_start'] or not x['date_end'] or x['date_start']<=x['date_end'],'Dates inversées')
        require(x['temporal_status']!='current' or (x['date_end'] is None and orgmap[x['organisation_id']]['activity']['active'] is not False),'Relation en cours incompatible')
        k=tuple(x[i] for i in ('person_id','organisation_id','relation_type','date_start','date_end'));require(k not in pairs,'Relation répétée');pairs.add(k)
    require(r['totals']=={'relations':len(rows),**dict(Counter(x['relation_type'] for x in rows)),'authorities':len({x['person_id'] for x in rows}),'organisations':len({x['organisation_id'] for x in rows})},'Totaux relations')
    return editorial_ids
