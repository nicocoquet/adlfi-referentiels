#!/usr/bin/env node
// Construction non quantifiée et restitution via les bibliothèques TopoJSON verrouillées.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {topology}=require('topojson-server'),{feature}=require('topojson-client');
const [mode,input,output]=process.argv.slice(2);
assert(input&&output&&!fs.existsSync(output));
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const write=(p,o)=>{fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,JSON.stringify(o));};
if(mode==='build'){
  const objects=read(input);
  const topo=topology(objects);
  assert.equal(topo.type,'Topology');assert(!Object.hasOwn(topo,'transform'));
  for(const [key,obj] of Object.entries(topo.objects)){
    assert.equal(obj.type,'GeometryCollection');
    assert.equal(obj.geometries.length,objects[key].features.length);
    for(const g of obj.geometries){
      assert(['Polygon','MultiPolygon'].includes(g.type));
      assert.deepEqual(Object.keys(g).sort(),['arcs','type']);
    }
  }
  write(output,topo);
}else if(mode==='decode'){
  const manifest=read(path.join(input,'manifest.json'));
  assert.equal(manifest.schema,'adlfi.territoires.diffusion.v1');
  const cache=new Map();
  function load(rel,kind){
    assert(new RegExp('^'+kind+'/[a-f0-9]{64}\\.json$').test(rel));
    if(!cache.has(rel)){
      const raw=fs.readFileSync(path.join(input,rel));
      assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),path.basename(rel,'.json'));
      assert.equal(raw.length,manifest.resources[rel].bytes);
      cache.set(rel,JSON.parse(raw));
    }
    return cache.get(rel);
  }
  let n=0;
  for(const [rel,m] of Object.entries(manifest.mapping)){
    assert(/^(lieux-historique|territoires)\/[a-z0-9-]+\.geojson$/.test(rel));
    const topo=load(m.topology,'topologies'),meta=load(m.metadata,'metadata');
    assert.equal(topo.type,'Topology');assert(!Object.hasOwn(topo,'transform'));
    assert.equal(meta.schema,'adlfi.territoires.diffusion.metadata.v1');
    const entry=meta.collections[rel],obj=topo.objects[m.object];
    assert(entry&&obj);
    const decoded=feature(topo,obj);
    assert.equal(decoded.features.length,m.features);
    assert.equal(entry.features.length,m.features);
    assert.deepEqual(entry.features.map(f=>f.index).sort((a,b)=>a-b),Array.from({length:m.features},(_,i)=>i));
    const restored={...entry.collection,features:entry.features.map(f=>({...f.metadata,geometry:decoded.features[f.index].geometry}))};
    write(path.join(output,rel),restored);n+=restored.features.length;
  }
  assert.equal(n,manifest.counts.features);
  assert.equal(cache.size,Object.keys(manifest.resources).length);
  console.log('G16 décodage',n,'géométries,',cache.size,'ressources vérifiées');
}else throw Error('Mode inconnu');
