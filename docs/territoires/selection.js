/* Contrat de recette : indépendant de Leaflet et sans écriture publique. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.AdlfiTerritoiresHistorique=api;})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
function selection(reg,commissions,api,req){
 if(req?.famille==='commissions'){
  if(Object.hasOwn(req,'state_id')||!Number.isInteger(req.year)||req.year<1943||req.year>2026||typeof req.reference!=='boolean')throw Error('Sélection CIRA/CTRA invalide');
  if(commissions?.schema!=='adlfi.lieux.ressorts.v2'||typeof api?.selection!=='function')throw Error('Registre CIRA/CTRA incompatible');
  return {status:'registre_existant',date_repere:`${req.year}-01-01`,rows:api.selection(commissions,req.year,req.reference)};
 }
 if(req?.famille==='sra')return {status:'a_instruire',rows:[]};
 if(req?.famille!=='circonscriptions_historiques'||reg?.schema!=='adlfi.territoires.historique.v0.1'||reg.publication_autorisee!==false)throw Error('Registre historique incompatible');
 if(typeof req.state_id!=='string'||Object.hasOwn(req,'year')||!Number.isInteger(req.zoom)||req.zoom<0||req.zoom>22)throw Error('Identifiant explicite et zoom requis');
 const states=reg.etats.filter(s=>s.state_id===req.state_id);
 if(states.length===0)return {status:'indisponible',rows:[],product:null};
 if(states.length!==1)throw Error('État dupliqué');
 const state=states[0];if(state.publication_autorisee!==false||state.selection_automatique_intervalle!==false)throw Error('État incompatible');
 const rows=reg.occurrences.filter(o=>o.state_id===state.state_id),counts={};for(const o of rows)counts[o.role]=(counts[o.role]||0)+1;
 if(new Set(rows.map(o=>o.occurrence_id)).size!==rows.length||Object.keys(counts).length!==Object.keys(state.effectifs).length||Object.keys(counts).some(k=>counts[k]!==state.effectifs[k]))throw Error('Effectifs incompatibles');
 // Pas de repli silencieux au-delà du zoom maximal proposé.
 const products=reg.produits.filter(p=>p.state_id===state.state_id&&p.zoom_max_propose>=req.zoom&&p.status==='essai_non_publiable').sort((a,b)=>b.tolerance_m-a.tolerance_m);
 return {status:products.length?'candidat_non_publiable':'detail_indisponible',state,rows,product:products[0]||null};
}
function verifyFeatures(result,fc){
 if(!result.product||fc?.type!=='FeatureCollection'||!Array.isArray(fc.features))throw Error('Produit absent');
 const key=p=>JSON.stringify([p.role,p.ressort_id_source,p.geometry_id_source]);
 const expected=new Map(result.rows.map(o=>[key(o),o]));
 if(expected.size!==result.rows.length||fc.features.length!==expected.size||fc.features.length!==result.product.feature_count)throw Error('Effectifs produit');
 const seen=new Set();return fc.features.map(f=>{const p=f.properties,k=key(p),o=expected.get(k);if(!o||seen.has(k)||p.state_id!==result.state.state_id||p.publication_autorisee!==false||!['Polygon','MultiPolygon'].includes(f.geometry?.type))throw Error('Produit incompatible');seen.add(k);return {...f,properties:{...p,occurrence_id:o.occurrence_id,label:o.label}};});
}
async function loadProduct(result,base,fetcher=globalThis.fetch){
 const p=result.product;if(!p||!/^geometries\/[A-Za-z0-9-]+\.geojson$/.test(p.web_path))throw Error('Produit non déclaré');
 if(!globalThis.crypto?.subtle)throw Error('Vérification cryptographique indisponible');
 const response=await fetcher(new URL(p.web_path+'.gz',base));if(!response.ok)throw Error('Produit indisponible');
 const compressed=await response.arrayBuffer();
 if(compressed.byteLength!==p.bytes_gzip)throw Error('Taille gzip incorrecte');
 const compressedHash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',compressed)),b=>b.toString(16).padStart(2,'0')).join('');
 if(compressedHash!==p.sha256_gzip)throw Error('Empreinte gzip incorrecte');
 if(typeof DecompressionStream!=='function')throw Error('Navigateur sans décompression gzip intégrée');
 const bytes=await new Response(new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
 if(bytes.byteLength!==p.bytes_json)throw Error('Taille incorrecte');
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');if(hash!==p.sha256_json)throw Error('Empreinte incorrecte');
 return {type:'FeatureCollection',features:verifyFeatures(result,JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes)))};
}
function legacyTarget(raw,base){const u=new URL(raw,base),target=new URL('../territoires/',u);if(!u.pathname.endsWith('/lieux/')||!u.searchParams.has('ressort'))return null;const id=u.searchParams.get('ressort'),year=u.searchParams.get('annee');if(!/^ORG-\d+$/.test(id)|| (year!==null&&!/^\d{4}$/.test(year)))return null;target.searchParams.set('famille','commissions');target.searchParams.set('ressort',id);if(year!==null)target.searchParams.set('annee',year);return target.href;}
return {selection,verifyFeatures,loadProduct,legacyTarget};});
