/* Prototype G05, hors publication. Couche scientifique indépendante. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.AdlfiTerritoiresPrototype=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const colors={'centre-nord':'#b77716','est':'#277c72','centre-est':'#8754a1','sud-est':'#b64f35','sud-ouest':'#758035','ouest':'#536bba','outre-mer':'#78675a'};
function selection(registry,year,reference){
 if(!Number.isInteger(year)||year<1943||year>2026)throw Error('Année hors corpus');
 const date=year+'-01-01';
 const ts=new Map(registry.territories.map(t=>[t.key,t]));
 const bindings=new Map(registry.bindings.map(b=>[b.version_key,b]));
 const active=registry.versions.filter(v=>v.interval.from<=date&&(!v.interval.to_exclusive||date<v.interval.to_exclusive));
 return active.map(v=>{
   const t=ts.get(v.territory_key),b=bindings.get(v.key);
   if(!t||!b)throw Error('Ressort non résolu '+v.key);
   const isReference=b.reference_date!==date;
   return {v,t,b,isReference,visible:reference||!isReference,color:colors[t.key.replace(/^(cira|ctra)-/,'')]||'#555'};
 });
}
function attach(map,L,options){
 const $=id=>document.getElementById(id);
 const control=$('territoires-toggle'), panel=$('territoires-panel'), list=$('territoires-list'), status=$('territoires-status'),detail=$('territoires-detail');
 if(!control||!panel||!list||!status||!detail||!map)return;
 const pane=map.createPane('territoiresReferencePane');
 pane.id='territoires-map-pane';
 pane.style.zIndex='350'; // en dessous du pane administratif Leaflet (400)
 pane.style.pointerEvents='none';
 const renderer=L.canvas({pane:'territoiresReferencePane',padding:0.3});
 let layer=null,source=null,sequence=0,selected=null;
 const cache=new Map();
 function clear(){if(layer){map.removeLayer(layer);layer=null;}if(map.hasLayer(renderer))map.removeLayer(renderer);}
 function fetchJSON(url){
   if(!cache.has(url))cache.set(url,fetch(url,{cache:'force-cache'}).then(r=>{if(!r.ok)throw Error('Source indisponible '+url);return r.json();}).catch(e=>{cache.delete(url);throw e;}));
   return cache.get(url);
 }
 function showDetail(row){
   detail.replaceChildren();
   if(!row)return;
   const h=document.createElement('h3');h.textContent=row.t.label;detail.append(h);
   const p=document.createElement('p');p.textContent='Identifiant candidat : '+row.t.authority_id_candidate+' · '+row.v.interval.from+' – '+(row.v.interval.to_exclusive||'en cours')+' (fin exclusive).';detail.append(p);
   const ul=document.createElement('ul');
   for(const m of row.v.members){const li=document.createElement('li');li.textContent=m.label+' ('+m.code+')';ul.append(li);}
   detail.append(ul);
   const note=document.createElement('p');note.textContent='Contour de référence : '+row.b.reference_date.slice(0,4)+' (édition '+row.b.geometry_edition+'). Ni limite homologuée ni restitution historique.';detail.append(note);
   const reserve=document.createElement('p');reserve.textContent='Autorité candidate, non publiée dans Organismes. Ressort réglementaire, non preuve de compétence exercée sur une opération particulière.';detail.append(reserve);
   for(const k of row.v.sources||[]){
     const s=source.sources[k];if(!s||!/^https:\/\//.test(s.url))continue;
     const a=document.createElement('a');a.href=s.url;a.textContent=k+' — '+(s.locator||'Source');a.target='_blank';a.rel='noopener noreferrer';
     const item=document.createElement('p');item.append(a);detail.append(item);
   }
 }
 async function refresh(){
   const token=++sequence;
   const year=options.year(), reference=options.reference();
   clear();list.replaceChildren();detail.replaceChildren();
   panel.hidden=!control.checked;
   if(!control.checked){selected=null;return;}
   panel.dataset.year=String(year);panel.dataset.state='loading';panel.dataset.active='0';panel.dataset.drawn='0';
   status.textContent='Chargement des ressorts candidats…';
   try{
     source=await fetchJSON(options.root+'registre.json');
     if(token!==sequence)return;
     const rows=selection(source,year,reference);
     if(!rows.some(r=>r.v.key===selected))selected=null;
     const drawable=rows.filter(r=>r.visible);
     const products=[...new Set(drawable.map(r=>r.b.product_key))];
     const fcs=await Promise.all(products.map(k=>fetchJSON(options.root+source.products.find(p=>p.key===k).file)));
     if(token!==sequence)return;
     const features=new Map(fcs.flatMap(fc=>fc.features.map(f=>[String(f.id??f.properties.version_key),f])));
     const byKey=new Map(drawable.map(r=>[r.v.key,r]));
     const displayed=drawable.map(r=>{
       const f=features.get(r.v.key);if(!f)throw Error('Géométrie absente '+r.v.key);
       return f;
     });
     if(displayed.length)layer=L.geoJSON({type:'FeatureCollection',features:displayed},{
       pane:'territoiresReferencePane',renderer,interactive:false,
       style:f=>{const r=byKey.get(String(f.id??f.properties.version_key));return {color:r.color,fillColor:r.color,weight:2.5,opacity:.95,fillOpacity:.18,dashArray:r.isReference?'6,5':null};}
     }).addTo(map);
     for(const r of rows){
       const btn=document.createElement('button');btn.type='button';btn.className='territoires-row';btn.dataset.version=r.v.key;
       const sw=document.createElement('span');sw.className='territoires-swatch';sw.style.backgroundColor=r.color;sw.setAttribute('aria-hidden','true');
       const txt=document.createElement('span');txt.textContent=r.t.label+' · '+r.b.reference_date.slice(0,4)+(r.visible?'':' (contour masqué)');
       btn.append(sw,txt);btn.setAttribute('aria-pressed',String(selected===r.v.key));
       btn.addEventListener('click',()=>{selected=r.v.key;for(const b of list.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b===btn));showDetail(r);});
       list.append(btn);
     }
     if(selected)showDetail(rows.find(r=>r.v.key===selected));
     let msg=rows.length?rows.length+' ressorts réglementaires · '+displayed.length+' tracés affichés.':'Aucune CIRA/CTRA instituée au 1er janvier '+year+' ; cela ne signifie pas absence d’instance d’évaluation.';
     if(rows.some(r=>r.isReference))msg+=' Les millésimes des contours sont indiqués séparément ; les repères hors année sont discontinus et peuvent être masqués.';
     if(year===2017)msg+=' Transition : ancien découpage annexé au 1er janvier ; dénomination législative CTRA depuis 2016, mandats effectifs à instruire.';
     if(year===2015)msg+=' La couche CIRA utilise le fond reconstruit en recette ; le fond administratif actuellement publié reste inchangé.';
     status.textContent=msg;panel.dataset.state='ready';panel.dataset.active=String(rows.length);panel.dataset.drawn=String(displayed.length);
   }catch(e){if(token!==sequence)return;clear();list.replaceChildren();detail.replaceChildren();panel.dataset.state='error';status.textContent='Ressorts indisponibles : '+e.message;}
 }
 control.addEventListener('change',refresh);
 $('year').addEventListener('input',refresh);
 $('year').addEventListener('change',refresh);
 $('reference').addEventListener('change',refresh);
 return {refresh};
}
return {selection,attach};
});
