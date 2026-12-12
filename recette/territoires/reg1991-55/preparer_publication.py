#!/usr/bin/env python3
"""REG1991.55 — préparer une livraison statique bêta dans un worktree de recette."""
import argparse, gzip, hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path
BRANCH='feat/territoires-reg1991-55-beta'
HOME_BLOB='568d9cd9e367362712af3d4e1c0f4506612a06a4'
COMM_BLOB='e4cc6ae80657a13c02fd95116b5821f0250707d3'
HERE=Path(__file__).resolve().parent

def require(c,msg):
    if not c: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(repo,*args): return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
def replace(s,a,b):
    require(s.count(a)==1,'Ancre absente ou répétée : '+a[:90]); return s.replace(a,b,1)
def serial(j): return (json.dumps(j,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()

def home_page(raw):
    s=raw.decode('utf-8'); s=replace(s,'<div class="home-five">','<div class="home-five home-six">')
    s=replace(s,'</head>','<link rel="stylesheet" href="territoires/accueil.css"></head>')
    anchor='</div>\n\n</main><footer'
    card='''<a class="hero-panel home-card home-card--illustrated home-card-link" href="territoires/" aria-label="Consulter le référentiel Territoires, version bêta scientifique"><div class="home-card__body"><p class="eyebrow">Bêta scientifique · 1941–2026</p><h2>Territoires</h2><p>Explorez les ressorts de l’administration de l’archéologie, les circonscriptions historiques et les CIRA/CTRA. Comparez les états documentés et consultez les sources, hypothèses et lacunes des restitutions.</p></div><div class="home-card__art" aria-hidden="true"><img src="territoires/cartouche.svg" alt="" loading="lazy" decoding="async" width="480" height="320"></div></a>\n'''
    return replace(s,anchor,card+anchor).encode()

# Cartouche décoratif : aperçu de géométries réelles du produit 1981-H-100,
# échantillonnage graphique uniquement, aucune géométrie scientifique modifiée.
def cartouche(fc):
    colors=['#487d95','#638b6d','#826e9c','#a37d47','#66889a','#8e7765','#65838a','#9778a1']
    from math import cos, radians
    def point(c): return f'{240+(c[0]-2.1)*28*cos(radians(46.5)):.2f},{166-(c[1]-46.5)*28:.2f}'
    paths=[]
    for i,f in enumerate(fc['features']):
        g=f['geometry']; polygons=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        for poly in polygons:
            ring=poly[0]
            if len(ring)<15:continue
            step=max(1,len(ring)//600); sample=ring[:-1:step]
            if len(sample)<3:continue
            paths.append(f'<path fill="{colors[i%len(colors)]}" d="M'+ ' L'.join(map(point,sample))+' Z"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320"><title>Aperçu décoratif des ressorts de 1981, contours de substitution</title><rect width="480" height="320" fill="#e9f0f1"/><g stroke="#fff" stroke-width="0.6" stroke-linejoin="round" opacity=".85">'+''.join(paths)+'</g></svg>\n').encode()

def build_static(instance,out):
    """Construire uniquement les nouveaux fichiers ; le registre scientifique est conservé à l'identique."""
    require(not out.exists(),'Sortie existante');out.mkdir(parents=True)
    m=json.loads((instance/'manifest_sha256.json').read_text())
    for rel,meta in m.items():
        p=(instance/rel).resolve();require(p.is_relative_to(instance.resolve()) and p.is_file(),'Fichier parent absent '+rel)
        raw=p.read_bytes();require(len(raw)==meta['bytes'] and sha(raw)==meta['sha256'],'Empreinte parent '+rel)
    for name in ['index.html','documentation.html','navigation.css','prototype.css','prototype.js','selection.js']:
        shutil.copyfile(instance/'web'/name,out/name)
    for name in ['comparaison-historique.html','comparaison-commissions.html']:
        (out/name).write_bytes(gzip.decompress((instance/'web'/(name+'.gz')).read_bytes()))
    raw=(instance/'donnees/registre_historique.json').read_bytes();(out/'registre_historique.json').write_bytes(raw);r=json.loads(raw)
    require(r['publication_autorisee'] is False and len(r['etats'])==9 and len(r['produits'])==11 and len(r['occurrences'])==183,'Périmètre parent inattendu')
    (out/'geometries').mkdir()
    for p in r['produits']:
        path=p['web_path']+'.gz';b=(instance/'donnees'/path).read_bytes();d=gzip.decompress(b)
        require(len(b)==p['bytes_gzip'] and sha(b)==p['sha256_gzip'] and len(d)==p['bytes_json'] and sha(d)==p['sha256_json'],'Produit altéré '+path)
        (out/path).write_bytes(b)
    p=out/'selection.js';s=p.read_text();old="const response=await fetcher(new URL(p.web_path,base));if(!response.ok)throw Error('Produit indisponible');\n const bytes=await response.arrayBuffer();if(bytes.byteLength!==p.bytes_json)throw Error('Taille incorrecte');"
    new="""const response=await fetcher(new URL(p.web_path+'.gz',base));if(!response.ok)throw Error('Produit indisponible');
 const compressed=await response.arrayBuffer();
 if(compressed.byteLength!==p.bytes_gzip)throw Error('Taille gzip incorrecte');
 const compressedHash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',compressed)),b=>b.toString(16).padStart(2,'0')).join('');
 if(compressedHash!==p.sha256_gzip)throw Error('Empreinte gzip incorrecte');
 if(typeof DecompressionStream!=='function')throw Error('Navigateur sans décompression gzip intégrée');
 const bytes=await new Response(new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
 if(bytes.byteLength!==p.bytes_json)throw Error('Taille incorrecte');"""
    p.write_text(replace(s,old,new),encoding='utf-8')
    for name in ['index.html','documentation.html','comparaison-historique.html','comparaison-commissions.html']:
        p=out/name;s=p.read_text();s=s.replace(' | Recette',' | Bêta scientifique').replace('Référentiel scientifique · Prototype local','Référentiel scientifique · Bêta').replace('Candidat non publiable','Bêta scientifique · données candidates').replace('CANDIDAT NON PUBLIABLE','BÊTA SCIENTIFIQUE · DONNÉES CANDIDATES').replace('Recette REG1991.54 — candidat non publiable.','Bêta scientifique REG1991.55 — données candidates, non certifiées.').replace('AdlFI · Recette REG1991.54 — données candidates, aucune publication autorisée.','AdlFI · Bêta scientifique REG1991.55 — restitutions candidates et limites documentées.').replace('Lieux n’est pas modifié dans cette recette.','Lieux conserve temporairement la surcouche CIRA/CTRA, jusqu’à la recette de parité.').replace('noindex,nofollow','noindex,follow')
        if name=='index.html':
            s=replace(s,'<span class="tr-status">Bêta scientifique · données candidates</span>','<span class="tr-status">Bêta scientifique · données candidates</span>')
            s=replace(s,'<section class="tr-controls"','<p class="tr-small" role="note">Version ouverte à la consultation et aux observations. Les restitutions historiques restent candidates, non certifiées et non exhaustives. <a href="documentation.html">Sources et limites.</a></p><section class="tr-controls"')
        if name=='comparaison-commissions.html':
            s=replace(s,'</main>','<p class="muted">Fond de substitution 2026 : <a href="https://www.data.gouv.fr/datasets/contours-administratifs">Etalab/IGN, ODbL</a>. Les surfaces ne sont pas des mesures historiques.</p></main>')
        if name=='documentation.html':
            s=replace(s,'</main>','<section><h2>Statut de la bêta et réutilisation</h2><p>La diffusion de cette interface ne vaut pas validation scientifique définitive des états, géométries ou rapprochements. Les indicateurs internes de non-publication du corpus de recette sont conservés comme qualifications de provenance ; ils ne sont pas un visa scientifique. Les produits sont des dérivés de contours Etalab/IGN 2026 diffusés sous ODbL ; se reporter à la source et à la licence pour toute réutilisation.</p><p>Le niveau détaillé au-delà du zoom 8 n’est pas encore intégré pour les circonscriptions historiques. Les comparaisons sont des vues de diffusion, distinctes des données scientifiques de référence.</p></section></main>')
        p.write_text(s,encoding='utf-8')
    p=out/'prototype.js';s=p.read_text();s=s.replace('REG1991.51 — recette locale. Aucune publication des candidats.','REG1991.55 — bêta scientifique. Qualifications des candidats conservées.').replace('Actifs CIRA/CTRA absents. Lancer la recette avec --repo.','Actifs CIRA/CTRA indisponibles.').replace('dans ce prototype','dans cette bêta');p.write_text(s,encoding='utf-8')
    fc=json.loads(gzip.decompress((out/'geometries/1981-H-100.geojson.gz').read_bytes()));(out/'cartouche.svg').write_bytes(cartouche(fc))
    (out/'accueil.css').write_text('/* Six entrées, sans modifier les styles des autres pages. */\n@media(min-width:1281px){.home-five.home-six{grid-template-columns:repeat(3,minmax(0,1fr))}}\n',encoding='utf-8')
    # Seules les données déjà intégrées aux fiches par les correctifs 52 et 52B sont embarquées.
    report={'schema':'adlfi.territoires.beta.diffusion.v0.1','status':'beta_scientifique','scientific_validation':False,'historical_states':9,'products':11,'occurrences':183,'migration_cira_ctra':'non_activee','files':{p.relative_to(out).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(out.rglob('*')) if p.is_file()}}
    (out/'manifest-beta.json').write_bytes(serial(report));return report

def install(repo,parent):
    require(git(repo,'branch','--show-current')==BRANCH,'Utiliser exclusivement la branche '+BRANCH)
    require(not git(repo,'status','--porcelain'),'Worktree non propre ; arrêt avant toute écriture')
    require(blob((repo/'docs/index.html').read_bytes())==HOME_BLOB,'Page d’accueil modifiée ; requalifier le témoin')
    require(blob((repo/'docs/data/territoires/registre.json').read_bytes())==COMM_BLOB,'Registre CIRA/CTRA modifié ; requalifier le témoin')
    recipe=repo/'recette/territoires/reg1991-55'; test=repo/'tests/test_territoires_beta_55.py'
    require(not any(p.exists() for p in [repo/'docs/territoires',recipe,test]),'Module ou recette Territoires déjà présent')
    require(shutil.which('node') is not None,'Node.js 22 ou supérieur nécessaire à la recette')
    require((parent/'preparer.py').is_file(),'Archive REG1991.54 décompressée attendue')
    with tempfile.TemporaryDirectory(prefix='reg55-') as tmp:
        tmp=Path(tmp);inst=tmp/'instance';out=tmp/'territoires'
        subprocess.run([sys.executable,str(parent/'preparer.py'),'--repo',str(repo),'--output',str(inst)],check=True)
        report=build_static(inst,out)
        before=(repo/'docs/index.html').read_bytes();after=home_page(before)
        size=sum(p.stat().st_size for p in (repo/'docs').rglob('*') if p.is_file())+sum(p.stat().st_size for p in out.rglob('*') if p.is_file())+len(after)-len(before)
        require(size<900_000_000,'Budget prudent de 900 Mo du site dépassé : '+str(size))
        # Vérifications statiques et HTTP AVANT écriture dans le worktree.
        subprocess.run([sys.executable,str(HERE/'recette.py'),'--site',str(out),'--repo',str(repo)],check=True)
        try:
            shutil.copytree(out,repo/'docs/territoires');(repo/'docs/index.html').write_bytes(after)
            recipe.mkdir(parents=True)
            for name in ['preparer_publication.py','recette.py','test_static.cjs','test_commissions.cjs','README.md','rapport_local.json','test_territoires_beta_55.py']:
                shutil.copyfile(HERE/name,recipe/name)
            shutil.copyfile(HERE/'test_territoires_beta_55.py',test)
            subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-p','test_territoires_beta_55.py','-v'],cwd=repo,check=True)
        except Exception:
            shutil.rmtree(repo/'docs/territoires',ignore_errors=True);shutil.rmtree(recipe,ignore_errors=True);test.unlink(missing_ok=True);(repo/'docs/index.html').write_bytes(before);raise
    print(json.dumps({'status':'PREPARE_NON_COMMITTE','branch':BRANCH,'module_files':len(report['files'])+1,'site_bytes_estimes':size,'changes':git(repo,'status','--short')},ensure_ascii=False,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True,type=Path);p.add_argument('--parent',type=Path,default=Path.home()/'Downloads/REG1991-54');a=p.parse_args()
    try:install(a.repo.expanduser().resolve(),a.parent.expanduser().resolve())
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as e:raise SystemExit('Arrêt : '+str(e))
