"""Contrôles communs des requêtes historiques GeoJSON et de leur diffusion G16."""
import json
from urllib.parse import urlsplit

def diffusion(site):
    # L'existence du magasin ne signifie pas que le lecteur est activé.
    html=(site/"lieux/index.html").read_text()
    if "territoires-diffusion.js" not in html:return None
    return json.loads((site/"data/territoires-diffusion/manifest.json").read_bytes())

def product_requested(site,requests,*filenames):
    manifest=diffusion(site)
    paths={urlsplit(u).path for u in requests}
    if manifest is None:
        return any(p.endswith("/"+f) for p in paths for f in filenames)
    for f in filenames:
        m=manifest["mapping"].get("territoires/"+f)
        if m is None:continue
        if all(any(p.endswith("/territoires-diffusion/"+m[k]) for p in paths) for k in ("topology","metadata")):
            return True
    return False

def no_original_requests(site,requests):
    m=diffusion(site)
    if m is None:return True
    return not any(urlsplit(u).path.endswith("/data/"+p) for u in requests for p in m["mapping"])
