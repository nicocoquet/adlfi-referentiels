#!/usr/bin/env python3
import argparse,json,re,subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path.cwd());p.add_argument('--registry',type=Path);p.add_argument('--write',action='store_true');a=p.parse_args()
    root=a.repo.resolve();folder=root/'docs/assets/personnes';dest=folder/'manifest.json'
    manifest=json.loads((a.registry or dest).read_text());assert manifest['schema_version']=='1.0'
    entries=manifest['available'];known={x['id'] for x in json.loads((root/'docs/data/personnes.json').read_text())['authorities']}
    files={x.stem for x in folder.glob('*.jpg')};ids=set(entries)
    if ids!=files: raise SystemExit(f'JPEG sans visa/manifeste : {sorted(files-ids)} ; JPEG absents : {sorted(ids-files)}')
    if ids-known: raise SystemExit(f'PER inconnus : {sorted(ids-known)}')
    for i,e in entries.items():
        if not re.fullmatch(r'PER-\d{6}',i) or not all(isinstance(e.get(k),str) and e[k].strip() for k in ('license','source','changes')): raise SystemExit(f'Métadonnées invalides : {i}')
        if not e['source'].startswith('https://'): raise SystemExit(f'Source non HTTPS : {i}')
        if e['license'].startswith('CC BY') and (not e.get('license_url','').startswith('https://') or not (e.get('artist') or e.get('attribution'))): raise SystemExit(f'Attribution/licence incomplète : {i}')
    for x in folder.iterdir():
        if x.is_file() and x.name not in ('manifest.json','.DS_Store') and x.suffix!='.jpg': raise SystemExit(f'Fichier inattendu : {x.name}')
    result=json.dumps({'schema_version':'1.0','available':dict(sorted(entries.items()))},ensure_ascii=False,indent=2)+'\n'
    if a.write: dest.write_text(result)
    elif not dest.exists() or dest.read_text()!=result: print('Manifeste à synchroniser : utiliser --write après contrôle')
    print(f'Contrôle OK : {len(ids)} JPEG, aucun PER orphelin. Écriture : {a.write}')
if __name__=='__main__': main()
