/* AdlFI — lecteur des ressources de diffusion topologique v1.
 * Aucun repli implicite sur les GeoJSON, qui restent le corpus de référence.
 */
(()=>{
'use strict';
const ROOT=new URL('../data/',document.currentScript.src);
const DIST=new URL('territoires-diffusion/',ROOT);
const MANIFEST_SHA='65bc5781d81d24952410ff51dc540f08103f3637249428b8d6749c62c3f850d1';
const cache=new Map();
const collections=new Map();
function sourcePath(url){
  const u=new URL(url,document.baseURI);
  if(u.origin!==ROOT.origin||!u.pathname.startsWith(ROOT.pathname))return null;
  const rel=u.pathname.slice(ROOT.pathname.length);
  return /^(lieux-historique\/(regions|departements)-\d{4}|territoires\/(cira-metropole-reference|ctra-metropole-reference|commissions-outre-mer-reference)-\d{4})\.geojson$/.test(rel)?rel:null;
}
async function verified(url,hash,bytes,policy){
  if(!globalThis.crypto?.subtle)throw Error('Vérification cryptographique indisponible : HTTPS requis');
  const r=await fetch(url,{cache:policy});
  if(!r.ok)throw Error('Source topologique indisponible ('+r.status+')');
  const raw=await r.arrayBuffer();
  if(bytes!==undefined&&raw.byteLength!==bytes)throw Error('Taille de ressource invalide');
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),b=>b.toString(16).padStart(2,'0')).join('');
  if(digest!==hash)throw Error('Empreinte de ressource invalide');
  return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
}
function once(map,key,loader){
  if(!map.has(key))map.set(key,Promise.resolve().then(loader).catch(e=>{map.delete(key);throw e;}));
  return map.get(key);
}
function manifest(){
  return once(cache,'manifest',async()=>{
    const m=await verified(new URL('manifest.json?v='+MANIFEST_SHA,DIST),MANIFEST_SHA,undefined,'no-cache');
    if(m.schema!=='adlfi.territoires.diffusion.v1'||m.quantization!==false||
       !m.mapping||!m.resources||!m.sources||Object.keys(m.mapping).length!==m.counts?.collections||
       Object.keys(m.resources).length!==m.counts.topologies+m.counts.metadata)throw Error('Manifeste topologique incompatible');
    return m;
  });
}
function resource(m,rel,kind){
  const re=new RegExp('^'+kind+'/([a-f0-9]{64})\\.json$'),match=typeof rel==='string'&&rel.match(re);
  const entry=match&&m.resources[rel];
  if(!entry||entry.kind!==kind||entry.sha256!==match[1]||!Number.isSafeInteger(entry.bytes)||entry.bytes<=0)throw Error('Ressource topologique non déclarée');
  return once(cache,rel,()=>verified(new URL(rel,DIST),entry.sha256,entry.bytes,'force-cache'));
}
async function restore(rel){
  const m=await manifest(),mapping=m.mapping[rel],src=m.sources[rel];
  if(!mapping||!src||mapping.features!==src.features||!['regions','departements','commissions'].includes(mapping.object))throw Error('Collection topologique absente : '+rel);
  const [topo,metadata]=await Promise.all([resource(m,mapping.topology,'topologies'),resource(m,mapping.metadata,'metadata')]);
  const object=topo.objects?.[mapping.object],entry=metadata.collections?.[rel];
  if(topo.type!=='Topology'||Object.hasOwn(topo,'transform')||object?.type!=='GeometryCollection'||
     metadata.schema!=='adlfi.territoires.diffusion.metadata.v1'||entry?.collection?.type!=='FeatureCollection'||
     !Array.isArray(entry.features)||entry.features.length!==mapping.features)throw Error('Collection topologique incompatible : '+rel);
  if(typeof globalThis.topojson?.feature!=='function')throw Error('Décodeur TopoJSON indisponible');
  const decoded=globalThis.topojson.feature(topo,object);
  const n=mapping.features;
  if(decoded.type!=='FeatureCollection'||decoded.features.length!==n||
     entry.features.map(f=>f.index).sort((a,b)=>a-b).some((i,j)=>i!==j))throw Error('Effectifs topologiques invalides : '+rel);
  return {...entry.collection,features:entry.features.map(f=>({...f.metadata,geometry:decoded.features[f.index].geometry}))};
}
function load(url){
  const rel=sourcePath(url);
  if(!rel)return Promise.reject(Error('Source hors diffusion topologique'));
  return once(collections,rel,()=>restore(rel));
}
window.AdlfiTerritoiresDiffusion=Object.freeze({handles:url=>sourcePath(url)!==null,load});
})();
