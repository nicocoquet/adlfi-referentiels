#!/usr/bin/env python3
"""G15.4/5 : trois copies isolées du site G14, avec lecteur TopoJSON local."""
import argparse
import json
import shutil
from pathlib import Path
from prototyper_g15_blocs import require

ADAPTER=r"""(()=>{
'use strict';
const cache=new Map();
const root=new URL('../data/g15-topologies/',location.href);
function read(url){
  if(!cache.has(url))cache.set(url,fetch(url,{cache:'force-cache'}).then(r=>{
    if(!r.ok)throw Error('Source topologique indisponible : '+url);
    return r.json();
  }).catch(e=>{cache.delete(url);throw e;}));
  return cache.get(url);
}
function handles(url){
  return /\/data\/(lieux-historique\/(regions|departements)-\d{4}|territoires\/(cira-metropole-reference|ctra-metropole-reference|commissions-outre-mer-reference)-\d{4})\.geojson$/.test(new URL(url,location.href).pathname);
}
async function load(url){
  const rel=new URL(url,location.href).pathname.split('/data/').pop();
  const manifest=await read(new URL('manifest.json',root).href);
  const m=manifest.mapping[rel];
  if(!m)throw Error('Collection topologique absente : '+rel);
  const topo=await read(new URL(m.file,root).href);
  const obj=topo.objects[m.object],meta=topo.adlfi.metadata[m.object];
  if(!obj||!meta||topo.transform)throw Error('Topologie incompatible : '+rel);
  const fc=topojson.feature(topo,obj);
  if(fc.features.length!==meta.features.length)throw Error('Effectifs topologiques : '+rel);
  return {...meta.collection,features:fc.features.map((f,i)=>({...f,...meta.features[i]}))};
}
window.AdlfiG15Topology={handles,load};
})();
"""
SHARED_ADAPTER=ADAPTER.replace(
    """  const topo=await read(new URL(m.file,root).href);
  const obj=topo.objects[m.object],meta=topo.adlfi.metadata[m.object];
  if(!obj||!meta||topo.transform)throw Error('Topologie incompatible : '+rel);
  const fc=topojson.feature(topo,obj);
  if(fc.features.length!==meta.features.length)throw Error('Effectifs topologiques : '+rel);
  return {...meta.collection,features:fc.features.map((f,i)=>({...f,...meta.features[i]}))};""",
    """  if(manifest.schema!=='adlfi.recette.topology-shared.v1')throw Error('Manifeste incompatible');
  if(!/^topologies\\/[a-f0-9]{64}\\.json$/.test(m.topology)||!/^metadata\\/[a-f0-9]{64}\\.json$/.test(m.metadata))throw Error('Ressource invalide : '+rel);
  const [topo,metadata]=await Promise.all([readHashed(m.topology),readHashed(m.metadata)]);
  const obj=topo.objects[m.object],meta=metadata.collections[rel];
  if(topo.type!=='Topology'||metadata.schema!=='adlfi.recette.topology-metadata.v1'||!obj||!meta||topo.transform)throw Error('Topologie incompatible : '+rel);
  const fc=topojson.feature(topo,obj);
  if(fc.features.length!==meta.features.length||meta.features.map(f=>f.index).sort((a,b)=>a-b).some((n,i)=>n!==i))throw Error('Effectifs topologiques : '+rel);
  return {...meta.collection,features:meta.features.map(f=>({...f.metadata,geometry:fc.features[f.index].geometry}))};"""
).replace("function handles(url){",r"""function readHashed(rel){
  const url=new URL(rel,root).href;
  if(!cache.has(url))cache.set(url,fetch(url,{cache:'force-cache'}).then(async r=>{
    if(!r.ok)throw Error('Source topologique indisponible : '+url);
    const raw=await r.arrayBuffer();
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),b=>b.toString(16).padStart(2,'0')).join('');
    if(hash!==rel.split('/').pop().slice(0,-5))throw Error('Empreinte invalide : '+rel);
    return JSON.parse(new TextDecoder().decode(raw));
  }).catch(e=>{cache.delete(url);throw e;}));
  return cache.get(url);
}
function handles(url){""")
require("readHashed(m.topology)" in SHARED_ADAPTER and "m.file" not in SHARED_ADAPTER,"Ancre lecteur partagé")
def replace(p,old,new):
    s=p.read_text();require(s.count(old)==1,"Ancre "+str(p));p.write_text(s.replace(old,new,1))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--prototype",type=Path,required=True);p.add_argument("--shared",type=Path,required=True);p.add_argument("--client",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(a.source.resolve()),"Sortie interdite")
    for variant in ("collection","millesime","partage"):
        site=a.output/variant;shutil.copytree(a.source/"docs",site)
        dest=site/"data/g15-topologies";dest.mkdir()
        src=a.shared if variant=="partage" else a.prototype/variant
        for f in src.iterdir():
            if f.is_file():shutil.copy2(f,dest/f.name)
            elif f.name in ("topologies","metadata"):shutil.copytree(f,dest/f.name)
        shutil.copy2(a.client,site/"assets/topojson-client-g15.min.js")
        (site/"assets/g15-topology.js").write_text(SHARED_ADAPTER if variant=="partage" else ADAPTER)
        replace(site/"assets/lieux-multiechelon.js","async function loadJSON(url){","async function loadJSON(url){\n if(window.AdlfiG15Topology.handles(url))return window.AdlfiG15Topology.load(url);")
        replace(site/"assets/territoires.js"," function fetchJSON(url){"," function fetchJSON(url){\n   if(window.AdlfiG15Topology.handles(url))return window.AdlfiG15Topology.load(url);")
        replace(site/"lieux/index.html",'  <script src="../assets/territoires.js?v=20261130-g14" defer></script>','  <script src="../assets/topojson-client-g15.min.js" defer></script>\n  <script src="../assets/g15-topology.js" defer></script>\n  <script src="../assets/territoires.js?v=g15-recette" defer></script>')
        replace(site/"lieux/index.html","lieux-multiechelon.js?v=20261130-g14","lieux-multiechelon.js?v=g15-recette")
        # Supprimer les 40 fonds uniquement dans la copie : aucun repli implicite.
        manifest=json.loads((dest/"manifest.json").read_bytes())
        for rel in manifest["mapping"]:(site/"data"/rel).unlink()
        print("G15 site",variant,"40 fonds remplacés dans la copie uniquement")
if __name__=="__main__":main()
