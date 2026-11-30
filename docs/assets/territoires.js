/* Ressorts réglementaires CIRA/CTRA — couche scientifique indépendante. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.AdlfiTerritoires=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const colors={'centre-nord':'#b77716','est':'#277c72','centre-est':'#8754a1','sud-est':'#b64f35','sud-ouest':'#758035','ouest':'#536bba','outre-mer':'#78675a'};
function selection(registry,year,reference){
 if(!Number.isInteger(year)||year<1943||year>2026)throw Error('Année hors corpus');
 const date=year+'-01-01';
 const ts=new Map(registry.territories.map(t=>[t.key,t]));
 const bindings=new Map();
 for(const b of registry.bindings){
   if(!bindings.has(b.version_key))bindings.set(b.version_key,new Map());
   const byDate=bindings.get(b.version_key);
   if(byDate.has(b.reference_date))throw Error('Millésime dupliqué '+b.version_key);
   byDate.set(b.reference_date,b);
 }
 const active=registry.versions.filter(v=>v.interval.from<=date&&(!v.interval.to_exclusive||date<v.interval.to_exclusive));
 return active.map(v=>{
   const t=ts.get(v.territory_key),byDate=bindings.get(v.key);
   const fallback=byDate?.get(v.geometry?.reference_date);
   if(!t||!fallback||fallback.product_key!==v.geometry.product_key)throw Error('Ressort non résolu '+v.key);
   const b=byDate.get(date)||fallback;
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
 pane.style.zIndex='450'; // trait scientifique au-dessus des limites administratives
 pane.style.pointerEvents='none';
 let renderer=null;
 let layer=null,source=null,sequence=0,selected=null,drawnByKey=new Map(),rowsByKey=new Map();
 const cache=new Map();
 // Le mode croisé est activé uniquement par l'assemblage G06 après contrôle du catalogue.
 const crossLinks=true;
 let pending=crossLinks?new URLSearchParams(location.search).get('ressort'):null;
 function syncLink(row){
   if(!crossLinks)return;
   const url=new URL(location.href);
   if(row)url.searchParams.set('ressort',row.t.authority_id);
   else url.searchParams.delete('ressort');
   history.replaceState(null,'',url);
 }
 function clear(){if(layer){map.removeLayer(layer);layer=null;}if(renderer&&map.hasLayer(renderer))map.removeLayer(renderer);renderer=null;drawnByKey=new Map();rowsByKey=new Map();}
 function featureStyle(r){const active=selected===r.v.key;return {color:r.color,fillColor:r.color,weight:active?4.5:3.1,opacity:active?1:.95,fillOpacity:active?.30:.12,dashArray:r.isReference?'8,5':null};}
 function highlight(){for(const [k,l] of drawnByKey){l.setStyle(featureStyle(rowsByKey.get(k)));if(k===selected)l.bringToFront();}panel.dataset.selected=selected||'';}
 function fetchJSON(url){
   if(window.AdlfiTerritoiresDiffusion.handles(url))return window.AdlfiTerritoiresDiffusion.load(url);
   if(!cache.has(url))cache.set(url,fetch(url,{cache:'force-cache'}).then(r=>{if(!r.ok)throw Error('Source indisponible '+url);return r.json();}).catch(e=>{cache.delete(url);throw e;}));
   return cache.get(url);
 }
 function showDetail(row){
   detail.replaceChildren();
   if(!row)return;
   const header=document.createElement('div');header.className='territoires-detail-head';
   const h=document.createElement('h3');h.textContent=row.t.label;header.append(h);
   const actions=document.createElement('div');actions.className='territoires-actions';
   if(row.visible&&!row.t.key.endsWith('-outre-mer')&&drawnByKey.has(row.v.key)){
     const zoom=document.createElement('button');zoom.type='button';zoom.className='territoires-fit';zoom.textContent='Cadrer le ressort';zoom.addEventListener('click',()=>map.fitBounds(drawnByKey.get(row.v.key).getBounds(),{padding:[35,35],maxZoom:9,animate:false}));actions.append(zoom);
   }
   const close=document.createElement('button');close.type='button';close.className='territoires-close';close.textContent='Fermer';close.setAttribute('aria-label','Fermer la fiche du ressort');
   close.addEventListener('click',()=>{const previous=selected;selected=null;syncLink(null);highlight();detail.replaceChildren();for(const b of list.querySelectorAll('button')){b.setAttribute('aria-pressed','false');if(b.dataset.version===previous)b.focus();}});actions.append(close);header.append(actions);detail.append(header);
   const p=document.createElement('p');p.className='territoires-meta';p.textContent='Identifiant institutionnel : '+row.t.authority_id+' · '+row.v.interval.from+' – '+(row.v.interval.to_exclusive||'en cours')+' (fin exclusive).';detail.append(p);
   const subtitle=document.createElement('h4');subtitle.textContent='Composition du ressort';detail.append(subtitle);
   const ul=document.createElement('ul');
   for(const m of row.v.members){const li=document.createElement('li');li.textContent=m.label+' ('+m.code+')';ul.append(li);}
   detail.append(ul);
   const note=document.createElement('p');note.className='territoires-note';note.textContent='Contour de référence : '+row.b.reference_date.slice(0,4)+' (édition '+row.b.geometry_edition+'). Ni limite homologuée ni restitution historique.';detail.append(note);
   const reserve=document.createElement('p');reserve.textContent='Ressort réglementaire, non preuve de compétence exercée sur une opération particulière.';detail.append(reserve);
   if(crossLinks&&source.catalogue_links?.includes(row.t.authority_id)){
     const a=document.createElement('a');a.className='territoires-organisme-link';a.href='../organismes/#'+encodeURIComponent(row.t.authority_id);a.textContent='Consulter la fiche dans Organismes';detail.append(a);
   }
   const evidence=document.createElement('details');evidence.className='territoires-sources';const summary=document.createElement('summary');summary.textContent='Sources réglementaires et documentaires';evidence.append(summary);
   for(const k of row.v.sources||[]){
     const s=source.sources[k];if(!s||!/^https:\/\//.test(s.url))continue;
     const a=document.createElement('a');a.href=s.url;a.textContent=k+' — '+(s.locator||'Source');a.target='_blank';a.rel='noopener noreferrer';
     const item=document.createElement('p');item.append(a);evidence.append(item);
   }
   detail.append(evidence);
 }
 async function refresh(){
   const token=++sequence;
   const year=options.year(), reference=options.reference();
   clear();list.replaceChildren();detail.replaceChildren();
   panel.hidden=!control.checked;
   if(!control.checked){selected=null;pending=null;syncLink(null);panel.dataset.selected='';return;}
   panel.dataset.year=String(year);panel.dataset.state='loading';panel.dataset.active='0';panel.dataset.drawn='0';
   status.textContent='Chargement des ressorts…';
   try{
     source=await fetchJSON(options.root+'registre.json?v=20261130-g14');
     if(token!==sequence)return;
     const rows=selection(source,year,reference);
     let inactiveRequest=false;
     if(pending!==null){
       const wanted=rows.find(r=>r.t.authority_id===pending&&source.catalogue_links?.includes(pending));
       selected=wanted?.v.key||null;inactiveRequest=!wanted;pending=null;
     }
     if(!rows.some(r=>r.v.key===selected))selected=null;
     const drawable=rows.filter(r=>r.visible);
     const products=[...new Set(drawable.map(r=>r.b.product_key))];
     const fcs=await Promise.all(products.map(k=>fetchJSON(options.root+source.products.find(p=>p.key===k).file+(k==='g02b'?'?v=20261129-g08':''))));
     if(token!==sequence)return;
     const features=new Map();
     fcs.forEach((fc,i)=>{
       const byVersion=new Map();
       for(const f of fc.features){
         const key=String(f.id??f.properties.version_key);
         if(byVersion.has(key))throw Error('Géométrie dupliquée '+key);
         byVersion.set(key,f);
       }
       features.set(products[i],byVersion);
     });
     const byKey=new Map(drawable.map(r=>[r.v.key,r]));rowsByKey=byKey;
     const displayed=drawable.map(r=>{
       const f=features.get(r.b.product_key)?.get(r.v.key);if(!f)throw Error('Géométrie absente '+r.v.key);
       return f;
     });
     if(displayed.length){renderer=L.canvas({pane:'territoiresReferencePane',padding:0.3});layer=L.geoJSON({type:'FeatureCollection',features:displayed},{
       pane:'territoiresReferencePane',renderer,interactive:false,
       style:f=>featureStyle(byKey.get(String(f.id??f.properties.version_key))),
       onEachFeature:(f,l)=>drawnByKey.set(String(f.id??f.properties.version_key),l)
     }).addTo(map);}
     for(const r of rows){
       const btn=document.createElement('button');btn.type='button';btn.className='territoires-row';btn.dataset.version=r.v.key;btn.dataset.geometryYear=r.b.reference_date.slice(0,4);btn.dataset.product=r.b.product_key;
       const sw=document.createElement('span');sw.className='territoires-swatch';sw.style.color=r.color;sw.classList.toggle('is-reference',r.isReference);sw.classList.toggle('is-hidden',!r.visible);sw.setAttribute('aria-hidden','true');
       const txt=document.createElement('span');txt.className='territoires-row-text';
       const name=document.createElement('strong');name.textContent=r.t.label;
       const meta=document.createElement('small');meta.textContent=(r.isReference?'Repère ':'Contour ')+r.b.reference_date.slice(0,4)+(r.visible?'':' · masqué');
       txt.append(name,meta);btn.append(sw,txt);btn.setAttribute('aria-pressed',String(selected===r.v.key));
       btn.addEventListener('click',()=>{selected=selected===r.v.key?null:r.v.key;for(const b of list.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.version===selected));syncLink(selected?r:null);highlight();showDetail(selected?r:null);});
       list.append(btn);
     }
     const selectedRow=rows.find(r=>r.v.key===selected);syncLink(selectedRow);highlight();if(selectedRow)showDetail(selectedRow);
     let msg=rows.length?rows.length+' ressorts réglementaires · '+displayed.length+' tracés activés.':'Aucune CIRA/CTRA instituée au 1er janvier '+year+' ; cela ne signifie pas absence d’instance d’évaluation.';
     if(rows.some(r=>r.isReference))msg+=' Les millésimes des contours sont indiqués séparément ; les repères hors année sont discontinus et peuvent être masqués.';
     if(inactiveRequest)msg+=' Le ressort demandé n’est pas attesté pour cette année, ou son identifiant est inconnu.';
     if(year===2017)msg+=' Transition : ancien découpage annexé au 1er janvier ; dénomination législative CTRA depuis 2016, mandats effectifs à instruire.';
     if(year===2016)msg+=' CIRA métropolitaines : contours 2016 issus des départements rattachés aux anciennes régions COG 2015 ; la nouvelle région Occitanie chevauche deux ressorts. ';
     else if(year===2017)msg+=' CIRA métropolitaines : composition au 1er janvier, contours de référence IGN de juin 2017, rattachés aux anciennes régions COG 2015. ';
     else if(year===2013)msg+=' CIRA métropolitaines : contours IGN du 13 novembre 2013, issus du même fond administratif métropolitain. ';
     else if(year>=1995&&year<=2017)msg+=year===2015?' CIRA métropolitaines : fond de référence 2015 reconstruit à partir du même fond administratif.':' CIRA métropolitaines : fond de référence 2015 reconstruit topologiquement, distinct du millésime sélectionné.';
     status.textContent=msg;panel.dataset.state='ready';panel.dataset.active=String(rows.length);panel.dataset.drawn=String(displayed.length);
   }catch(e){if(token!==sequence)return;clear();list.replaceChildren();detail.replaceChildren();panel.dataset.state='error';status.textContent='Ressorts indisponibles : '+e.message;}
 }
 control.addEventListener('change',refresh);
 let timer=null;
 $('year').addEventListener('input',()=>{clearTimeout(timer);++sequence;clear();list.replaceChildren();detail.replaceChildren();if(control.checked){panel.dataset.state='loading';panel.dataset.active='0';panel.dataset.drawn='0';status.textContent='Actualisation des ressorts…';timer=setTimeout(refresh,160);}});
 $('year').addEventListener('change',()=>{clearTimeout(timer);refresh();});
 $('reference').addEventListener('change',refresh);
 if(pending!==null){control.checked=true;refresh();}
 return {refresh};
}
return {selection,attach};
});
