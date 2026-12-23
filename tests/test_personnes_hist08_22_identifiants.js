'use strict';
// Test ciblé sur le JS effectivement livré et les deux fichiers fournis.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=process.argv[2];if(!root)throw Error('Usage : node test_identifiants_HIST08_22.js RACINE');
const script=fs.readFileSync(path.join(root,'docs/assets/personnes.js'),'utf8');
const dir=path.join(root,'docs/assets/personnes-identifiants');
const icons=JSON.parse(fs.readFileSync(path.join(dir,'manifest.json'),'utf8')).available;
const start=script.indexOf('  const iconDefinitions='),end=script.indexOf('  // La forme IdRef inversée',start);
const a=script.indexOf('  const appendIdentifier ='),b=script.indexOf('  // Index indépendant',a);
assert.ok(start>=0&&end>start&&a>=0&&b>a);
class Element{
 constructor(t,c,v){this.tag=t;this.className=c;this.textContent=v;this.children=[];this.dataset={};this.events={};this.classList={add:()=>{}}}
 appendChild(n){this.children.push(n)}
 setAttribute(k,v){this[k]=v}
 addEventListener(k,v){this.events[k]=v}
}
const ctx=vm.createContext({iconManifest:icons,create:(...xs)=>new Element(...xs),allowUrl:(url,host)=>{const u=new URL(url);return u.protocol==='https:'&&u.hostname===host?u.href:null}});
vm.runInContext(script.slice(start,end)+'\n'+script.slice(a,b)+'\nglobalThis.testAPI={iconDefinitions,appendIdentifier};',ctx);
const api=ctx.testAPI, keys=Array.from(api.iconDefinitions,x=>x.key);
assert.deepEqual(keys,['idref','bnf','orcid','idhal','persee','openedition','wikidata']);
assert.equal(icons.wikidata,'wikidata.webp');assert.equal(icons.openedition,'openedition.webp');
for(const k of ['wikidata','openedition']){const image=fs.readFileSync(path.join(dir,icons[k]));assert.equal(image.toString('ascii',0,4),'RIFF');assert.equal(image.toString('ascii',8,12),'WEBP')}
const p={identifiers:{idref:'194069060',bnf:'cb18027608s',orcid:'0000-0003-3258-4920',idhal:'clement-nicolas',persee:'386771',openedition:'250966',wikidata:'Q78805002'}};
const card=new Element('div');
for(const d of api.iconDefinitions) api.appendIdentifier(card,d,p);
assert.equal(card.children.length,7);
assert.equal(card.children[5].href,'https://authors.openedition.org/250966');
assert.equal(card.children[5].children[1].src,'../assets/personnes-identifiants/openedition.webp');
assert.equal(card.children[6].children[1].src,'../assets/personnes-identifiants/wikidata.webp');
assert.equal(card.children[5].rel,'noopener noreferrer');
for(const invalid of ['0','123x','https://foo.org','../evil','']){
 const root=new Element('div');api.appendIdentifier(root,api.iconDefinitions[5],{identifiers:{openedition:invalid}});assert.equal(root.children.length,0);
}
assert.match(script,/\.\.\.Object\.values\(person\.identifiers\)/,'Recherche non raccordée aux identifiants externes');
console.log('OK : sept pictogrammes dans l’ordre demandé, liens HTTPS, images WebP, repli et rejet des valeurs invalides.');
