#!/usr/bin/env node
// G15.3 : trois partitions TopoJSON non quantifiées ; conservation des métadonnées.
// Aucun changement des fonds de référence. Le lecteur GEOS est indépendant.
'use strict';
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),assert=require('node:assert/strict');
const {topology}=require('topojson-server'),{feature}=require('topojson-client');
const BASE='f5f1ed8be1642e3ccae2cb99a09a681509e2b0a4';
const [source,output]=process.argv.slice(2);
assert(source&&output);assert(!fs.existsSync(output));
assert(!path.resolve(output).startsWith(path.resolve(source)+path.sep));
assert.equal(cp.execFileSync('git',['-C',source,'rev-parse','HEAD'],{encoding:'utf8'}).trim(),BASE);
assert.equal(cp.execFileSync('git',['-C',source,'status','--porcelain'],{encoding:'utf8'}).trim(),'');
const root=path.join(source,'docs/data'),read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const reg=read(path.join(root,'territoires/registre.json'));
const years=[2013,...Array.from({length:12},(_,i)=>2015+i)];
const paths=years.flatMap(y=>['regions','departements'].map(l=>`lieux-historique/${l}-${y}.geojson`)).concat(reg.products.map(p=>'territoires/'+p.file));
assert.equal(new Set(paths).size,40);
const yearOf=new Map();
for(const y of years)for(const l of ['regions','departements'])yearOf.set(`lieux-historique/${l}-${y}.geojson`,String(y));
for(const p of reg.products)yearOf.set('territoires/'+p.file,p.key==='g03b'?'outre-mer':p.reference_date.slice(0,4));
const without=(o,keys)=>Object.fromEntries(Object.entries(o).filter(([k])=>!keys.includes(k)));
fs.mkdirSync(output,{recursive:true});
for(const variant of ['collection','millesime','global']){
  const dest=path.join(output,variant);fs.mkdirSync(dest);
  const groups=new Map(),mapping={};let occurrenceCount=0,arcCount=0,coordinateCount=0;
  for(const [i,rel] of paths.entries()){
    const key=variant==='collection'?'c'+String(i).padStart(3,'0'):variant==='millesime'?yearOf.get(rel):'tous';
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push([rel,'c'+String(i).padStart(3,'0')]);
  }
  for(const [group,items] of groups){
    const objects={},metadata={};
    for(const [rel,k] of items){
      const fc=read(path.join(root,rel));assert.equal(fc.type,'FeatureCollection');
      metadata[k]={collection:without(fc,['features']),features:fc.features.map(f=>without(f,['geometry','type','properties','id','bbox']))};
      objects[k]={type:'FeatureCollection',features:fc.features.map(f=>{
        assert.deepEqual(Object.keys(f.geometry).sort(),['coordinates','type']);
        return Object.fromEntries(Object.entries(f).filter(([key])=>['type','geometry','properties','id','bbox'].includes(key)));
      })};
    }
    // Argument de quantification volontairement omis : coordonnées absolues.
    const topo=topology(objects);
    assert(!Object.hasOwn(topo,'transform'));assert.equal(topo.type,'Topology');
    topo.adlfi={schema:'adlfi.recette.topology.v1',metadata};
    const filename=group+'.topojson',raw=JSON.stringify(topo);
    fs.writeFileSync(path.join(dest,filename),raw);
    const parsed=JSON.parse(raw);
    arcCount+=parsed.arcs.length;coordinateCount+=parsed.arcs.reduce((n,a)=>n+a.length,0);
    for(const [rel,k] of items){
      const decoded=feature(parsed,parsed.objects[k]),meta=parsed.adlfi.metadata[k];
      const restored={...meta.collection,features:decoded.features.map((f,i)=>({...f,...meta.features[i]}))};
      const orig=read(path.join(root,rel));
      assert.deepEqual(without(restored,['features']),without(orig,['features']));
      assert.equal(restored.features.length,orig.features.length);
      for(let i=0;i<orig.features.length;i++){
        assert.deepEqual(without(restored.features[i],['geometry']),without(orig.features[i],['geometry']));
        assert.equal(restored.features[i].geometry.type,orig.features[i].geometry.type);
      }
      occurrenceCount+=restored.features.length;
      mapping[rel]={file:filename,object:k};
      // Vérification géométrique indépendante Python sur la sortie réelle du client.
      const target=path.join(dest,'decoded',rel);
      fs.mkdirSync(path.dirname(target),{recursive:true});fs.writeFileSync(target,JSON.stringify(restored));
    }
  }
  assert.equal(occurrenceCount,1607);assert.equal(Object.keys(mapping).length,40);
  fs.writeFileSync(path.join(dest,'manifest.json'),JSON.stringify({mapping,arcCount,coordinateCount,occurrenceCount}));
  console.log('G15 topo construction',JSON.stringify({variant,files:groups.size,arcCount,coordinateCount,occurrenceCount}));
}
