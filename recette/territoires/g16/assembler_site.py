#!/usr/bin/env python3
"""Assembler une copie intégrée G16.3 ; les sources publiques restent intactes."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from generer import HERE, require

def replace(p,old,new):
    s=p.read_text()
    require(s.count(old)==1,"Ancre "+str(p))
    p.write_text(s.replace(old,new,1))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--docs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(a.docs.resolve()),"Sortie interdite")
    site=a.output
    shutil.copytree(a.docs,site)
    vendor=HERE/"node_modules/topojson-client"
    client=vendor/"dist/topojson-client.min.js"
    license=vendor/"LICENSE"
    require(client.is_file() and license.is_file(),"Client npm")
    assets=site/"assets"
    manifest=(site/"data/territoires-diffusion/manifest.json").read_bytes()
    h=hashlib.sha256(manifest).hexdigest()
    proof=json.loads((HERE/"rapport-g16-3-synthese.json").read_bytes())["vendor"]
    for original,name,key in ((client,"topojson-client-3.1.0.min.js","topojson-client.min.js"),(license,"topojson-client-3.1.0.LICENSE","LICENSE")):
        require(hashlib.sha256(original.read_bytes()).hexdigest()==proof[key],"Vendor npm "+key)
        require((assets/name).read_bytes()==original.read_bytes(),"Vendor public "+name)
    require((assets/"territoires-diffusion.js").read_bytes()==(HERE/"territoires-diffusion.js").read_bytes(),"Lecteur public divergent")
    require(h in (assets/"territoires-diffusion.js").read_text(),"Manifeste non épinglé")
    html=(site/"lieux/index.html").read_text()
    require("territoires-diffusion.js?v="+h in html,"Lecteur non versionné")
    if 'id="territoires-link"' in html:
        require(html.index("topojson-client-3.1.0.min.js")<html.index("territoires-diffusion.js")<html.index("lieux-multiechelon.js?v=20261130-g16-reg1991-56b3"),"Ordre scripts Lieux migré")
        require('src="../assets/territoires.js' not in html and 'id="territoires-toggle"' not in html,"Surcouche résiduelle")
        tr=(site/"territoires/index.html").read_text()
        require(tr.index("topojson-client-3.1.0.min.js")<tr.index("territoires-diffusion.js")<tr.index("territoires.js")<tr.index("selection.js")<tr.index("prototype.js"),"Ordre scripts Territoires autonome")
    else:
        require(html.index("topojson-client-3.1.0.min.js")<html.index("territoires-diffusion.js")<html.index("territoires.js?v=20261130-g16")<html.index("lieux-multiechelon.js?v=20261130-g16"),"Ordre scripts historique")
    # Les 40 sources restent dans docs ; seulement cette copie ne peut les servir.
    for rel in json.loads(manifest)["mapping"]:(site/"data"/rel).unlink()
    print("G16.3 site isolé",h,"40 GeoJSON retirés de la copie")
    print("G16.3 vendor",json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (client,license)}))
if __name__=="__main__":main()
