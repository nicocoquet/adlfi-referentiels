"""Contrat intercatalogues HIST08, distinct du contrat CA09 et HIST07."""
from collections import Counter
from hashlib import sha256
import json
from jsonschema import Draft202012Validator, FormatChecker

ROLES={'membre_elu':'Membre élu du CNRA','membre_nomme':'Membre nommé du CNRA','membre_de_droit':'Membre de droit du CNRA'}
DIRECTIONS={'CNRA-VP':('ORG-0771','Vice-présidence du CNRA'),'INRAP-PRES':('ORG-0008','Présidence de l’Inrap'),'CNRA-PRES':('ORG-0771','Ministre de la Culture, présidence du CNRA')}
INSTANCES={'pleniere':None,'commission_operations_sous_marines':'Commission des opérations sous-marines','delegation_permanente':'Délégation permanente','commission_fouilles_sous_marines':'Commission des fouilles sous-marines','commission_archeologie_outre_mer':'Commission pour l’archéologie d’outre-mer'}

def require(c,m):
    if not c: raise ValueError(m)

def validate_hist08(payload,people,org,schema):
    """Retourne les PER admissibles, après validation structurelle et sémantique."""
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema,format_checker=FormatChecker()).validate(payload)
    require(payload['publication_status']=='PUBLIC_PILOT' and payload['schema_version'] in {'0.1.0','0.2.0'},'HIST08 : statut ou version')
    pids={p['id'] for p in people['authorities']}; oids={o['id'] for o in org['authorities']}
    ids=set(); keys=set(); persons=set(); counts=Counter()
    for r in payload['lignes']:
        require(r['person_id'] in pids and r['institution_id'] in oids,'HIST08 : référence orpheline '+r['id'])
        key=json.dumps([r['person_id'],r['institution_id'],r['nature'],r['fonction_code'],r.get('instance'),r.get('ressort')],ensure_ascii=False,separators=(',',':'))
        require(r['id']=='SYN-HIST08-'+sha256(key.encode()).hexdigest()[:20] and key not in keys and r['id'] not in ids,'HIST08 : clé divergente ou dupliquée')
        ids.add(r['id']);keys.add(key);persons.add(r['person_id'])
        if r['nature']=='synthese_direction':
            oid,label=DIRECTIONS[r['fonction_code']]; start,end=r['annee_debut'],r['annee_fin']
            require(r['institution_id']==oid and start==r['annee_debut_tri'] and (end is None or end>=start),'HIST08 : chronologie de direction')
            period=f'depuis {start}' if end is None else f'{start}–{end}'
            expected=f'{label} ({period})';counts['directions']+=1
        else:
            ys,ts=r['annees_attestees'],r['mandatures_collectives']
            require(ys==sorted(set(ys)) and ts==sorted(set(ts)) and bool(ys or ts),'HIST08 : périodes absentes ou non ordonnées')
            require(r['ressort'] is None or bool(r['ressort'].strip()),'HIST08 : ressort vide')
            periods=sorted([(y,str(y)) for y in ys]+[(2025,'mandature '+t.replace('-','–')) for t in ts],key=lambda t:t[0])
            require(r['annee_debut_tri']==periods[0][0],'HIST08 : clé temporelle')
            if payload['schema_version']=='0.2.0' and r['instance']=='commission_operations_sous_marines' and r['fonction_code']=='membre_nomme':
                label=' · '.join(x for x in ('Membre nommé de la Commission des opérations sous-marines du CNRA',r['ressort']) if x)
            else:
                label=' · '.join(x for x in (ROLES[r['fonction_code']],INSTANCES[r['instance']],r['ressort']) if x)
            expected=label+' ('+', '.join(p[1] for p in periods)+')';counts['compositions']+=1
        require(r['libelle']==expected,'HIST08 : libellé divergent '+r['id'])
    require(payload['totals']=={'lignes':len(ids),'autorites':len(persons),'directions':counts['directions'],'compositions':counts['compositions']},'HIST08 : effectifs divergents')
    return persons
