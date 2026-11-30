#!/usr/bin/env node
// Décodeur indépendant du constructeur Python G15.5 ; client TopoJSON standard.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {feature}=require('topojson-client');
const [root,output]=process.argv.slice(2);
assert(root&&output&&!fs.existsSync(output));
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const manifest=read(path.join(root,'manifest.json'));
assert.equal(manifest.schema,'adlfi.recette.topology-shared.v1');
const cache=new Map();
function readHashed(rel){
  if(!cache.has(rel)){
    assert.match(rel,/^(topologies|metadata)\/[a-f0-9]{64}\.json$/);
    const raw=fs.readFileSync(path.join(root,rel));
    assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),path.basename(rel,'.json'));
    cache.set(rel,JSON.parse(raw));
  }
  return cache.get(rel);
}
let n=0;
for(const [rel,m] of Object.entries(manifest.mapping)){
  const topo=readHashed(m.topology),meta=readHashed(m.metadata);
  assert.equal(topo.type,'Topology');assert(!Object.hasOwn(topo,'transform'));
  const object=topo.objects[m.object],entry=meta.collections[rel];
  assert(object&&entry);
  const decoded=feature(topo,object);
  assert.equal(decoded.features.length,entry.features.length);
  assert.deepEqual(entry.features.map(f=>f.index).sort((a,b)=>a-b),Array.from({length:decoded.features.length},(_,i)=>i));
  const restored={...entry.collection,features:entry.features.map(f=>({...f.metadata,geometry:decoded.features[f.index].geometry}))};
  const dest=path.join(output,rel);fs.mkdirSync(path.dirname(dest),{recursive:true});
  fs.writeFileSync(dest,JSON.stringify(restored));n+=restored.features.length;
}
assert.equal(n,1607);assert.equal(Object.keys(manifest.mapping).length,40);
console.log('G15.5 décodage',n,'occurrences,',cache.size,'ressources vérifiées');
