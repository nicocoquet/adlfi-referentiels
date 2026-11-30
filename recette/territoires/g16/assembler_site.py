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
    assets=site/"assets";shutil.copy2(client,assets/"topojson-client-3.1.0.min.js")
    shutil.copy2(license,assets/"topojson-client-3.1.0.LICENSE")
    shutil.copy2(HERE/"territoires-diffusion.js",assets/"territoires-diffusion.js")
    manifest=(site/"data/territoires-diffusion/manifest.json").read_bytes()
    h=hashlib.sha256(manifest).hexdigest()
    require(h in (assets/"territoires-diffusion.js").read_text(),"Manifeste non épinglé")
    replace(assets/"lieux-multiechelon.js","async function loadJSON(url){","async function loadJSON(url){\n if(window.AdlfiTerritoiresDiffusion.handles(url))return window.AdlfiTerritoiresDiffusion.load(url);")
    replace(assets/"territoires.js"," function fetchJSON(url){"," function fetchJSON(url){\n   if(window.AdlfiTerritoiresDiffusion.handles(url))return window.AdlfiTerritoiresDiffusion.load(url);")
    replace(site/"lieux/index.html",'  <script src="../assets/territoires.js?v=20261130-g14" defer></script>','  <script src="../assets/topojson-client-3.1.0.min.js" defer></script>\n  <script src="../assets/territoires-diffusion.js?v='+h+'" defer></script>\n  <script src="../assets/territoires.js?v=20261130-g16" defer></script>')
    replace(site/"lieux/index.html","lieux-multiechelon.js?v=20261130-g14","lieux-multiechelon.js?v=20261130-g16")
    # Les 40 sources restent dans docs ; seulement cette copie ne peut les servir.
    for rel in json.loads(manifest)["mapping"]:(site/"data"/rel).unlink()
    print("G16.3 site isolé",h,"40 GeoJSON retirés de la copie")
    print("G16.3 vendor",json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (client,license)}))
if __name__=="__main__":main()
