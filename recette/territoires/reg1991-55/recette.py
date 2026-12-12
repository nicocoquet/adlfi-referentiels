#!/usr/bin/env python3
"""Recette du site statique, sans serveur applicatif ni Content-Encoding artificiel."""
import argparse,hashlib,json,subprocess,tempfile,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
HERE=Path(__file__).resolve().parent
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass

def run(site,repo=None):
    site=site.resolve();j=json.loads((site/'manifest-beta.json').read_text());files=j['files']
    assert {p.relative_to(site).as_posix() for p in site.rglob('*') if p.is_file()}==set(files)|{'manifest-beta.json'}
    for rel,m in files.items():
        b=(site/rel).read_bytes();assert len(b)==m['bytes'] and hashlib.sha256(b).hexdigest()==m['sha256'],rel
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)/'adlfi-referentiels';d.mkdir();(d/'territoires').symlink_to(site,target_is_directory=True)
        if repo:
            for name in ['assets','data']:(d/name).symlink_to(repo.resolve()/'docs'/name,target_is_directory=True)
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(d.parent)));t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        base=f'http://127.0.0.1:{server.server_port}/adlfi-referentiels/territoires/'
        try:
            subprocess.run(['node',str(HERE/'test_static.cjs'),str(site),base],check=True)
            if repo:subprocess.run(['node',str(HERE/'test_commissions.cjs'),str(site),base],check=True)
        finally:server.shutdown();server.server_close();t.join()
    print(f'Empreintes des {len(files)} ressources : conformes. Commissions : '+('test réel demandé' if repo else 'non testées (dépôt absent)'))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--site',type=Path,required=True);p.add_argument('--repo',type=Path);a=p.parse_args();run(a.site,a.repo)
