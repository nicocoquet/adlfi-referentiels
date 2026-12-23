#!/usr/bin/env python3
"""Sous-titres et chronologie de terrain AdlFI, sans modifier les relations Personnes.

Sources : titres_soustitres_oai.csv (sous-titres MODS) et notices_oai.csv
(années de publication). Jointure exacte Handle + URL et statut actif.
Dernière année attestée du sous-titre pour le tri, jamais le datestamp OAI.
"""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from collections import defaultdict

DATASET = 'adlfi-referentiels/personnes-chronologie-adlfi'
SOURCE_SHA256 = '098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280'
PUBLICATION_SOURCE = {'label':'OpenEdition, moisson OAI-PMH/MODS du 23 novembre 2026',
          'field':'date_publication','sha256':SOURCE_SHA256}

SUBTITLE_SHA256 = "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3"
SOURCE = {'label':'OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv',
          'field':'sous_titre_oai','sha256':SUBTITLE_SHA256}
SCOPE = 'Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément'

def operation_year(subtitle):
    if subtitle == '':
        return None
    match = re.search(r'\(([0-9]{4})(?:[-–,]\s*([0-9]{4}))?\)\s*$', subtitle)
    if not match:
        raise ValueError('Date de terrain non interprétable : '+subtitle)
    years = [int(x) for x in match.groups() if x is not None]
    if not all(1991 <= y <= 2026 for y in years) or years != sorted(years):
        raise ValueError('Date de terrain non qualifiée : '+subtitle)
    return years[-1]

def project(people, source, subtitles):
    if hashlib.sha256(subtitles.read_bytes()).hexdigest()!=SUBTITLE_SHA256:
        raise ValueError('Source des sous-titres différente du fichier qualifié')
    if hashlib.sha256(source.read_bytes()).hexdigest()!=SOURCE_SHA256:
        raise ValueError('Source OAI différente de la moisson qualifiée')
    target={(r['handle'],r['notice']['url']) for r in people['contributions'] if r['journal']=='adlfi'}
    if len(target)!=people['totals']['notices'] or len({h for h,u in target})!=len(target) or len({u for h,u in target})!=len(target):
        raise ValueError('Notice du catalogue Personnes non univoque')
    found=defaultdict(list)
    with source.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f,delimiter=';'):
            key=(r['oai_handle'],r['url_notice'])
            if key in target and r['statut_oai']=='actif':
                found[key].append(r)
    subtitle_matches=defaultdict(list)
    with subtitles.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f,delimiter=';'):
            key=(r['oai_handle'],r['url_notice'])
            if key in target and r['statut']=='actif':
                subtitle_matches[key].append(r['sous_titre_oai'])
    result=[]
    for h,u in sorted(target):
        matches=found[(h,u)]
        if len(matches)!=1:
            raise ValueError('Notice absente ou ambiguë : '+h)
        year=matches[0]['date_publication']
        if len(year)!=4 or not year.isascii() or not year.isdigit() or not 1991<=int(year)<=2026:
            raise ValueError('Année OAI invalide : '+h)
        subs=subtitle_matches[(h,u)]
        if len(subs)!=1:
            raise ValueError('Sous-titre absent du fichier ou ambigu : '+h)
        subtitle=subs[0]
        result.append({'handle':h,'url':u,'publication_year':int(year),
                       'subtitle':subtitle,'operation_year':operation_year(subtitle)})
    dated=sum(r['operation_year'] is not None for r in result)
    return {'schema_version':'0.2.0','dataset':DATASET,'publication_status':'PUBLIC_PILOT',
            'source':SOURCE,'publication_source':PUBLICATION_SOURCE,
            'totals':{'notices':len(result),'operation_dated':dated,
                      'operation_undated':len(result)-dated},'notices':result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--personnes',type=Path,required=True)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--subtitles',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    payload=project(json.loads(a.personnes.read_bytes()),a.source,a.subtitles)
    # Interdit d'écraser un fichier existant, y compris le catalogue maître.
    with a.output.open('x',encoding='utf-8') as f:
        f.write(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':main()
