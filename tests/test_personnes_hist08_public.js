'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(process.argv[2]||path.join(__dirname,'..','docs'));
const read=n=>JSON.parse(fs.readFileSync(path.join(root,'data',n+'.json'),'utf8'));
require(path.join(root,'assets','personnes-editoriales.js'));require(path.join(root,'assets','personnes-hist08.js'));
const api=globalThis.AdlfiHist08,people=read('personnes').authorities,org=read('organismes'),h=read('personnes-fonctions-complementaires');
const x=api.attach(h,people,org);assert.deepEqual(x.totals,{lignes:237,autorites:178,directions:26,compositions:211});
assert.deepEqual(api.summaryLines([],x.byPerson.get('PER-000276')).map(a=>a.label),['Présidence de l’Inrap (depuis 2014)','Vice-présidence du CNRA (2012–2014)','Membre élu du CNRA · Sud-Est (2011)']);
assert.deepEqual(api.summaryLines([],x.byPerson.get('PER-000055')).map(a=>a.label),['Vice-présidence du CNRA (depuis 2024)']);
assert.ok(people.filter(p=>Number(p.id.slice(4))>=1548&&Number(p.id.slice(4))<=1647).every(p=>api.count(x.byPerson.get(p.id))));
assert.ok(api.searchable(x.byPerson.get('PER-001620')).some(s=>s.includes('2025–2029')));
const presidents=h.lignes.filter(r=>r.fonction_code==='CNRA-PRES');
assert.equal(presidents.length,17);
assert.ok(presidents.every(r=>r.libelle.startsWith('Ministre de la Culture, présidence du CNRA (')));
assert.ok(api.searchable(x.byPerson.get('PER-001647')).includes('Ministre de la Culture, présidence du CNRA (depuis 2026)'));
const obsolete=structuredClone(h);
const president=obsolete.lignes.find(r=>r.fonction_code==='CNRA-PRES');
president.libelle=president.libelle.replace('Ministre de la Culture, présidence du CNRA','Présidence du CNRA');
assert.throws(()=>api.attach(obsolete,people,org));
assert.throws(()=>api.attach({...h,publication_status:'CANDIDAT_NON_PUBLIABLE'},people,org));
for(const [field,value] of [['person_id','PER-999999'],['institution_id','ORG-9999'],['libelle','Texte altéré'],['annee_debut_tri',1995],['note','privée']]){const bad=structuredClone(h);bad.lignes[0][field]=value;assert.throws(()=>api.attach(bad,people,org),field);}
const bad=structuredClone(h);bad.lignes.push(bad.lignes[0]);assert.throws(()=>api.attach(bad,people,org));
class El{constructor(tag){this.tagName=tag;this.children=[];this.textContent='';}appendChild(e){this.children.push(e);return e;}}
globalThis.document={createElement:t=>new El(t)};
const card=new El('article');api.render(card,[],x.byPerson.get('PER-000276'));assert.equal(card.children.length,1);assert.equal(card.children[0].children[0].textContent,'Fonctions institutionnelles');assert.equal(card.children[0].children[1].children.length,3);assert.equal(card.children[0].children[1].className,'per-doc-list per-doc-list--functions');
console.log('HIST08 : 237 synthèses, 178 personnes, refus des candidats et données non qualifiées OK');
