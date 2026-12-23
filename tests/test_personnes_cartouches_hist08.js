'use strict';
// Tests ciblés sur les fonctions extraites du vrai JS de la recette locale.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const [main,relations]=process.argv.slice(2);if(!main||!relations)throw Error('Usage : node test_cartouches.js personnes.js personnes-relations.js');
const src=fs.readFileSync(main,'utf8');
function extract(a,b){const start=src.indexOf(a),end=src.indexOf(b,start+1);assert.ok(start>=0&&end>start,'Ancrages : '+a+' / '+b);return src.slice(start,end);}
class Element{
 constructor(tag){this.tag=tag;this.children=[];this.textContent='';this.parentElement=null;this.events={};this.hidden=false;}
 appendChild(n){n.remove();this.children.push(n);n.parentElement=this;return n;}
 append(...ns){for(const n of ns)this.appendChild(n);}
 insertBefore(n,ref){assert.notEqual(n,ref);n.remove();const i=this.children.indexOf(ref);assert.ok(i>=0);this.children.splice(i,0,n);n.parentElement=this;return n;}
 remove(){if(this.parentElement){const a=this.parentElement.children;a.splice(a.indexOf(this),1);this.parentElement=null;}}
 setAttribute(k,v){this[k]=v;}
 addEventListener(k,v){this.events[k]=v;}
}
const walk=e=>[e,...e.children.flatMap(walk)];
const cls=(e,c)=>walk(e).filter(x=>x.className===c);
const text=e=>e.textContent+e.children.map(text).join(' ');
const document={createElement:t=>new Element(t),createTextNode:t=>{const e=new Element('#text');e.textContent=t;return e;}};
const create=(t,c,v)=>{const e=document.createElement(t);if(c)e.className=c;if(v!==undefined)e.textContent=v;return e;};
const noOp=()=>{};
const journals=['adlfi','gallia','gallia_prehistoire'];
const data={role_taxonomy:journals.map(j=>({journal:j,roles:[{code:'auteur',label:'Auteur'},{code:'collaborateur',label:'Collaborateur'}]})),publication_sections:journals.map(j=>({journal:j,data_status:'present'}))};
const ctx=vm.createContext({document,create,URL,data,adlfiNoticeMetadata:new Map(),portraitManifest:{'PER-000001':{artist:'Artiste',license:'CC BY',source:'https://example.org/photo'}},portraitSizer:null,safeSourceUrl:u=>typeof u==='string'&&u.startsWith('https://')?u:null,allowUrl:u=>u,allowArticleUrl:u=>u,editorialByPerson:new Map(),relationsByPerson:new Map(),histByPerson:new Map(),iconDefinitions:[],appendIdentifier:noOp,institutionalRelations:{renderDetails:noOp},editorial:{renderDetails:noOp},hist:{render:noOp},state:{selected:new Set()}});
const snippet=[extract('  const attachPortrait=','  document.addEventListener(\'pointerdown\',e=>{'),extract('  const chronologyYear=','  // Synthèse des attestations'),extract('  const renderCard =','  function render()'),extract('  const key =','  const labelFor =')].join('\n');
vm.runInContext(snippet+'\nglobalThis.testAPI={renderCard,renderPublicationSection,matchesSelection};',ctx);
vm.runInContext(fs.readFileSync(relations,'utf8'),ctx);
const api=ctx.testAPI;
function test(name,fn){fn();console.log('OK '+name);}
const p={id:'PER-000002',name:'Nom retenu',name_variants:[{value:'Autre nom',kind:'nom_usage',source:'Témoin'}]};
function order(card,variant){const head=cls(card,'per-cardhead')[0];assert.deepEqual(head.children.map(n=>n.className||n.tag),variant?['h2','per-variant-zone','per-identifier']:['h2','per-identifier']);assert.equal(cls(card,'per-variant-zone').length,variant?1:0);}
test('ordre du nom, de la variante et du PER sans portrait',()=>order(api.renderCard(p,[],[]),true));
test('aucun emplacement vide en absence de variante',()=>order(api.renderCard({...p,name_variants:[]},[],[]),false));
test('portrait : même ordre, crédits conservés et repli si image absente',()=>{const c=api.renderCard({...p,id:'PER-000001'},[],[]);order(c,true);const body=cls(c,'per-portrait-body')[0],head=cls(c,'per-cardhead')[0],image=cls(c,'per-portrait-image')[0];assert.equal(head.parentElement,body);assert.equal(cls(c,'per-portrait-credit').length,1);assert.equal(image.width,320);assert.equal(image.height,320);image.events.error();order(c,true);assert.equal(head.parentElement,c);assert.equal(cls(c,'per-portrait').length,0);assert.equal(cls(c,'per-idlogos').length,1);});
function record(j,role){return {journal:j,handle:'test-'+j,notice:{title:'Publication témoin',url:'https://example.org/'+j},bibliography:{volume:(j==='gallia'?'Gallia':'Gallia Préhistoire')+', 42',year:2020,first_page:'1',last_page:'8'},normalized_roles:[role]};}
test('articles Gallia et GP : titres, liens et références conservés, rôles masqués',()=>{for(const j of ['gallia','gallia_prehistoire']){const c=create('article');const rows=[record(j,'auteur'),record(j,'collaborateur')];const before=JSON.stringify(rows);api.renderPublicationSection(c,{journal:j,data_status:'present'},rows);assert.equal(cls(c,'per-doc-role').length,0);assert.equal(cls(c,'per-doc-link').length,1);assert.equal(cls(c,'per-doc-biblio').length,1);const ref=cls(c,'per-doc-biblio')[0];const journal=j==='gallia'?'Gallia':'Gallia Préhistoire';assert.equal(ref.children.map(x=>x.textContent).join(''),'dans '+journal+', 42, 2020, p. 1–8');assert.equal(ref.children[1].tag,'em');assert.equal(JSON.stringify(rows),before);}});
test('notices AdlFI : sous-titre exact, rôles et date de publication non affichés',()=>{const c=create('article');const r=record('adlfi','auteur');ctx.adlfiNoticeMetadata.set(r.handle,{subtitle:'Fouille programmée (2010-2013)',operation_year:2013,publication_year:2020});api.renderPublicationSection(c,{journal:'adlfi',data_status:'present'},[r]);assert.equal(cls(c,'per-doc-role').length,0);assert.equal(cls(c,'per-doc-year').length,0);assert.equal(cls(c,'per-doc-subtitle')[0].textContent,'Fouille programmée (2010-2013)');assert.equal(cls(c,'per-doc-link')[0].textContent,'Publication témoin');ctx.adlfiNoticeMetadata.clear();});
test('tri chronologique décroissant, dates absentes à la fin et égalités stables',()=>{
 for(const j of journals){
  const c=create('article');const entries=[['Ancien',1998],['Sans date',null],['Récent',2025],['Même année',2025]];
  const rows=entries.map(([title,year],i)=>{const r=record(j,'auteur');r.handle='handle-'+i;r.notice={title,url:'https://example.org/'+i};r.bibliography=j==='adlfi'?undefined:{year};if(j==='adlfi')ctx.adlfiNoticeMetadata.set(r.handle,{subtitle:year===null?'':'Fouille programmée ('+year+')',operation_year:year,publication_year:2026-i});return r;});
  const before=JSON.stringify(rows);
  api.renderPublicationSection(c,{journal:j,data_status:'present'},rows);
  assert.deepEqual(cls(c,'per-doc-link').map(x=>x.textContent),['Récent','Même année','Ancien','Sans date']);
  assert.equal(JSON.stringify(rows),before);
  ctx.adlfiNoticeMetadata.clear();
 }
});
test('filtres auteur, collaborateur et revue inchangés',()=>{const a=record('gallia','auteur'),b=record('gallia','collaborateur'),c=record('gallia_prehistoire','auteur');for(const [key,expected] of [['gallia:auteur',[true,false,false]],['gallia:collaborateur',[false,true,false]],['gallia:',[true,true,false]]]){ctx.state.selected=new Set([key]);assert.deepEqual([a,b,c].map(api.matchesSelection),expected);}});
const rel=(kind,id,label,status)=>({relation_type:kind,organisation_id:id,label,temporal_status:status,date_start:null,date_end:null,org:{names:{preferred:label}}});
test('affiliations : deux groupes distincts, ordre et liens conservés',()=>{const c=create('article');const rows=[rel('affiliation','ORG-0001','Laboratoire','current'),rel('employment','ORG-0002','Ancienne université','ended'),rel('employment','ORG-0003','Université','current')];const before=JSON.stringify(rows);ctx.AdlfiRelations.renderDetails(c,rows);const grid=cls(c,'per-relations-groups')[0];assert.equal(grid.children.length,2);assert.deepEqual(grid.children.map(e=>cls(e,'per-relations-label')[0].textContent),['Employeurs','Affiliation']);assert.deepEqual(cls(grid.children[0],'per-relations-link').map(x=>x.href),['../organismes/#ORG-0003','../organismes/#ORG-0002']);assert.match(text(grid),/en cours/);assert.match(text(grid),/terminé/);assert.equal(JSON.stringify(rows),before);});
test('affiliation seule : aucun groupe employeur vide',()=>{const c=create('article');ctx.AdlfiRelations.renderDetails(c,[rel('affiliation','ORG-0001','Laboratoire','current')]);assert.equal(cls(c,'per-relations-groups')[0].children.length,1);const empty=create('article');ctx.AdlfiRelations.renderDetails(empty,[]);assert.equal(empty.children.length,0);});
