/* Test Node sans navigateur : le complément Gallia reste facultatif et non publiable sans visa. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../docs/assets/personnes.js'),'utf8');
const modules=['personnes-editoriales.js','personnes-relations.js','personnes-hist08.js'].map(n=>fs.readFileSync(path.join(__dirname,'../docs/assets',n),'utf8'));
const emptyEditorial=()=>({dataset:'adlfi-referentiels/personnes-fonctions-editoriales',schema_version:'0.1.0',publication_status:'PUBLIC_PILOT',attestations:[],mandats_direction:[],totals:{attestations:0,mandats:0,autorites:0}});
const emptyRelations=()=>({dataset:'adlfi-referentiels/personnes-relations-institutionnelles',schema_version:'0.1.0',publication_status:'PUBLIC_PILOT',relations:[],totals:{relations:0,employment:0,affiliation:0,authorities:0,organisations:0}});
const readData=n=>JSON.parse(fs.readFileSync(path.join(__dirname,'../docs/data',n+'.json'),'utf8'));

class Element {
  constructor(tag,text=''){
    this.tag=tag;this.textContent=text;this.children=[];this.dataset={};
    this.events={};this.checked=false;this.hidden=false;this.open=false;
    this.classList={add(){},toggle(){},remove(){}};
  }
  appendChild(item){
    if(item.parentElement)item.remove();
    this.children.push(item);
    item.parentElement=this;
    return item;
  }
  append(...items){
    for(const item of items)this.appendChild(item);
  }
  insertBefore(item,reference){
    if(item===reference)return item;
    if(item.parentElement)item.remove();
    const index=this.children.indexOf(reference);
    if(index<0)throw new Error('Référence DOM absente');
    this.children.splice(index,0,item);
    item.parentElement=this;
    return item;
  }
  matches(selector){
    if(selector.startsWith('.')){
      return (this.className||'').split(/\s+/)
        .includes(selector.slice(1));
    }
    return this.tag===selector;
  }
  querySelector(selector){
    for(const child of this.children){
      if(child.matches(selector))return child;
      const found=child.querySelector(selector);
      if(found)return found;
    }
    return null;
  }
  contains(item){
    return this===item ||
      this.children.some(child=>child.contains(item));
  }
  closest(selector){
    if(this.matches(selector))return this;
    return this.parentElement?.closest(selector)||null;
  }
  replaceChildren(...items){
    for(const child of this.children)child.parentElement=null;
    this.children=[];
    this.append(...items);
  }
  setAttribute(name,value){this[name]=value;}
  addEventListener(name,fn){this.events[name]=fn;}
  remove(){
    if(!this.parentElement)return;
    const siblings=this.parentElement.children;
    const index=siblings.indexOf(this);
    if(index>=0)siblings.splice(index,1);
    this.parentElement=null;
  }
  focus(){}
}
const collectText=e=>(e.textContent||'')+e.children.map(collectText).join(' ');
const collectNodes=(e,tag)=>[...(e.tag===tag?[e]:[]),...e.children.flatMap(n=>collectNodes(n,tag))];

const base=()=>{
  const journal=(id,label,present,roles)=>({
    journal:id,label,data_status:present?'present':'awaiting_relations',
    roles:roles.map(([code,label])=>({code,label,source_code:null}))
  });
  const sections=['adlfi','gallia','gallia_prehistoire'].map((journal,i)=>({
    journal,label:journal,kind:i===0?'notice':'article',
    data_status:i===0?'present':'awaiting_relations'
  }));
  return {
    publication_status:'PUBLIC_PILOT',
    totals:{authorities:1,contributions:1,notices:1},
    authorities:[{id:'PER-000001',name:'Personne Exemple',family_name:'Exemple',
                  name_idref:'',identifiers:{idref:'028293290'},contributions_count:1,name_variants:[]}],
    contributions:[{person_id:'PER-000001',journal:'adlfi',
                    handle:'20.500.13089/xyz',roles:['aut'],
                    normalized_roles:['auteur'],
                    notice:{title:'Notice AdlFI',url:'https://journals.openedition.org/adlfi/123'}}],
    role_taxonomy:[
      journal('adlfi','AdlFI',true,[['auteur','Auteur'],['responsable_operation','Responsable d’opération']]),
      journal('gallia','Gallia',false,[['auteur','Auteur'],['collaborateur','Collaborateur']]),
      journal('gallia_prehistoire','Gallia Préhistoire',false,[['auteur','Auteur'],['collaborateur','Collaborateur']])
    ],
    publication_sections:sections
  };
};
const supplement=()=>({
  schema_version:'0.1.0',
  dataset:'adlfi-referentiels/personnes-articles',
  publication_status:'PUBLIC_PILOT',
  totals:{articles:1,contributions:2,authorities:1},
  articles:[{id:'heurist:1519:73:718',journal:'gallia',title:'Article de test',
             year:2020,volume:'Gallia, 77',first_page:'1',last_page:'8',
             url:'https://www.persee.fr/doc/xyz',doi:'10.4000/test'}],
  contributions:[
    {article_id:'heurist:1519:73:718',person_id:'PER-000001',role:'auteur',position_in_role:1},
    {article_id:'heurist:1519:73:718',person_id:'PER-000001',role:'collaborateur',position_in_role:1}
  ]
});
async function renderWith(optional, status=200, profile=base, functions=null, ed=emptyEditorial(), rel=emptyRelations(), org={authorities:[]}, portraits=null, hist08=null, chronologie=null){
  const nodes=new Map();
  const page=fs.readFileSync(path.join(__dirname,'../docs/personnes/index.html'),'utf8');
  assert.doesNotMatch(page,/id="per-intro-counts"|id="statut-recette"|Classement initial :/);
  const document={
    querySelector(selector){
      // Simule fidèlement la suppression du bloc introductif.
      if(selector==='#per-intro-counts')return null;
      if(!nodes.has(selector))nodes.set(selector,new Element(selector));
      return nodes.get(selector);
    },
    createElement(tag){return new Element(tag);},
    createTextNode(value){return new Element('#text',value);},
    addEventListener(){}
  };
  const fetch=async url=>{
    if(url.endsWith('/personnes.json'))return {ok:true,status:200,json:async()=>profile()};
    if(url.endsWith('/personnes/manifest.json')){
      return {
        ok:!!portraits,
        status:portraits?200:404,
        json:async()=>portraits
      };
    }
    if(url.endsWith('/manifest.json'))return {ok:true,status:200,json:async()=>({available:{}})};
    if(url.endsWith('/personnes-articles.json'))return {
      ok:status!==404,status,
      json:async()=>optional
    };
    if(url.endsWith('/personnes-chronologie-adlfi.json'))return {ok:!!chronologie,status:chronologie?200:404,json:async()=>chronologie};
    if(url.endsWith('/personnes-fonctions-complementaires.json'))return {ok:!!hist08,status:hist08?200:404,json:async()=>hist08};
    if(url.endsWith('/personnes-fonctions.json'))return {ok:!!functions,status:functions?200:404,json:async()=>functions};
    if(url.endsWith('/personnes-fonctions-editoriales.json'))return {ok:true,status:200,json:async()=>ed};
    if(url.endsWith('/personnes-relations-institutionnelles.json'))return {ok:true,status:200,json:async()=>rel};
    if(url.endsWith('/organismes.json'))return {ok:true,status:200,json:async()=>org};
    throw new Error('URL fetch inattendue : '+url);
  };
  const ctx=vm.createContext({document,fetch,URL,Intl,Promise,Set,Map,console,location:{hostname:'nicocoquet.github.io'}});
  for(const module of modules)vm.runInContext(module,ctx);
  vm.runInContext(source,ctx);
  await new Promise(resolve=>setImmediate(resolve));
  return nodes;
}
(async()=>{
  const valid=await renderWith(supplement());
  const cards=valid.get('#per-cards');
  assert.equal(cards.children.length,1);
  assert.match(collectText(cards),/Article de test/);
  assert.match(collectText(cards),/Gallia\s*, 77.*2020.*1–8/);
  assert.equal(collectNodes(cards,'span').filter(x=>x.className==='per-doc-role').length,0,'Rôles masqués même sans sous-titres');
  const reference=collectNodes(cards,'span').find(x=>x.className==='per-doc-biblio');
  assert.equal(reference.children.map(x=>x.textContent).join(''),'dans Gallia, 77, 2020, p. 1–8');
  assert.equal(collectNodes(reference,'em')[0].textContent,'Gallia');
  assert.match(valid.get('#per-results').textContent,/3 contributions/);
  const links=collectNodes(cards,'a');
  assert.ok(links.some(link=>link.href==='https://www.persee.fr/doc/xyz'));
  const allText=collectText(valid.get('#per-role-facets'));
  assert.match(allText,/2 contributions/);

  const notValidated=supplement();
  notValidated.publication_status='CANDIDAT_NON_VALIDE';
  const excluded=await renderWith(notValidated);
  assert.doesNotMatch(collectText(excluded.get('#per-cards')),/Article de test/);
  assert.match(excluded.get('#per-results').textContent,/1 contribution/);

  const unexpected=supplement();
  unexpected.contributions[0].role='role_non_public';
  const rejected=await renderWith(unexpected);
  assert.doesNotMatch(collectText(rejected.get('#per-cards')),/Article de test/);

  // Une nouvelle autorité Heurist peut exister avec des articles Gallia,
  // sans aucune relation et sans aucune notice AdlFI fictive.
  const galliaOnlyPersons=()=>{
    const p=base();
    p.authorities.push({
      id:'PER-000203',name:'Personne Gallia uniquement',family_name:'Gallia',
      name_idref:'',identifiers:{idref:'99000001X'},
      contributions_count:0,name_variants:[]
    });
    p.totals.authorities=2;
    return p;
  };
  const galliaOnlyArticles=()=>{
    const a=supplement();
    a.contributions.push({
      article_id:'heurist:1519:73:718',person_id:'PER-000203',
      role:'collaborateur',position_in_role:1
    });
    a.totals.contributions=3;
    a.totals.authorities=2;
    return a;
  };
  const extra=await renderWith(galliaOnlyArticles(),200,galliaOnlyPersons);
  const extendedCards=extra.get('#per-cards');
  assert.equal(extendedCards.children.length,2);
  const galliaCard=extendedCards.children.find(x=>collectText(x).includes('Personne Gallia uniquement'));
  assert.ok(galliaCard,'L’autorité sans notice AdlFI doit être affichée');
  assert.match(collectText(galliaCard),/Article de test/);
  assert.equal(collectNodes(galliaCard,'span').filter(x=>x.className==='per-doc-role').length,0,'Rôle Gallia masqué');
  assert.doesNotMatch(collectText(galliaCard),/Consulter les notices AdlFI/);
  assert.match(extra.get('#per-results').textContent,/2 autorités.*4 contributions/);

  const absent=await renderWith(null,404);
  assert.match(absent.get('#per-results').textContent,/1 contribution/);
  assert.doesNotMatch(collectText(absent.get('#per-cards')),/Article de test/);
  // Catalogue fonctionnel facultatif, seulement pour la version 0.6 et les données visées.
  const functionalPeople=()=>{
    const p=galliaOnlyPersons();
    p.schema_version='0.6.0';
    p.authorities[1].name='Personne Fonction uniquement';
    return p;
  };
  const functionalData=()=>({
    schema_version:'0.1.0',dataset:'adlfi-referentiels/personnes-fonctions',
    publication_status:'PUBLIC_PILOT',totals:{sources:1,attestations:1,authorities:1},
    sources:[{id:'src-test',citation:'Source fictive, 1952',url:'https://example.org/source',publication_year:1952}],
    attestations:[{id:'TERR-CA09-A-9999',person_id:'PER-000203',source_id:'src-test',page:'1',
      source_name:'F. Exemple',source_scope:'Ressort fictif',series:'P',function_code:'director_listed',
      institution_id:null,territory_id:null,validation:'validated'}]
  });
  const functional=await renderWith(supplement(),200,functionalPeople,functionalData());
  assert.equal(functional.get('#per-cards').children.length,1,'Fonctions seules exclues par défaut');
  assert.equal(functional.get('#per-function-field').hidden,false);
  assert.equal(functional.has('#per-intro-counts'),false);
  assert.match(functional.get('#per-results').textContent,/1 autorité/);
  const toggle=functional.get('#per-functions-only');
  toggle.events.change({target:{checked:true}});
  assert.equal(functional.get('#per-cards').children.length,2,'Inclusion additive');
  assert.match(collectText(functional.get('#per-cards')),/Fonctions institutionnelles/);
  assert.match(collectText(functional.get('#per-cards')),/Ressort fictif/);
  assert.match(functional.get('#per-results').textContent,/3 contributions.*1 attestations fonctionnelles/);
  const role=collectNodes(functional.get('#per-role-facets'),'input').find(x=>x.value==='adlfi:');
  role.checked=true;role.events.change();
  assert.match(functional.get('#per-results').textContent,/2 autorités.*1 contribution/);
  functional.get('#per-reset').events.click();
  assert.equal(functional.get('#per-cards').children.length,1);
  functional.get('#per-query').events.input({target:{value:'ressort fictif'}});
  assert.match(functional.get('#per-results').textContent,/0 autorité/);
  toggle.events.change({target:{checked:true}});
  assert.match(functional.get('#per-results').textContent,/1 autorité.*0 contribution/);
  // La section dépliable condense les fonctions documentaires, jamais les mandats.
  const summaryData=functionalData();
  const first=summaryData.attestations[0];
  first.source_scope='8';
  summaryData.sources.push(
    {id:'src-copy',citation:'Source répétée, 1952',url:'https://example.org/copy',publication_year:1952},
    {id:'src-later',citation:'Source ultérieure, 1956',url:'https://example.org/later',publication_year:1956},
    {id:'src-contact',citation:'Annuaire, 1980',url:'https://example.org/contact',publication_year:1980}
  );
  summaryData.attestations.push(
    {...first,id:'TERR-CA09-A-9998',source_id:'src-copy'},
    {...first,id:'TERR-CA09-A-9997',source_id:'src-later',function_code:'director_explicit'},
    {...first,id:'TERR-CA09-A-9996',series:'H'},
    {...first,id:'TERR-CA09-A-9995',source_id:'src-later',function_code:'deputy_director'},
    {...first,id:'NAT-CA09-A-9994',source_id:'src-contact',series:'national',
      source_scope:'Contact non qualifié',function_code:'named_contact_unqualified'}
  );
  summaryData.totals={sources:4,attestations:6,authorities:1};
  const summarized=await renderWith(supplement(),200,functionalPeople,summaryData);
  summarized.get('#per-functions-only').events.change({target:{checked:true}});
  const summaryCards=summarized.get('#per-cards').children;
  const summaryCard=summaryCards.find(x=>collectText(x).includes('Personne Fonction uniquement'));
  assert.ok(summaryCard);
  assert.ok(!summaryCard.children.some(x=>x.className==='per-function-summary'),'Pas de résumé sous le nom');
  const section=summaryCard.children.find(x=>x.tag==='details'&&collectText(x).startsWith('Fonctions institutionnelles'));
  assert.ok(section,'Section fonctionnelle dépliable');
  const summaryLines=collectNodes(section,'li').map(collectText);
  assert.equal(summaryLines.length,4,'Séries, rôles et mentions distincts ; doublons regroupés');
  assert.ok(summaryLines.some(x=>x.includes('Direction de la 8ᵉ circonscription des Antiquités préhistoriques (1952, 1956)')));
  assert.ok(summaryLines.some(x=>x.includes('Direction de la 8ᵉ circonscription des Antiquités historiques (1952)')));
  assert.ok(summaryLines.some(x=>x.includes('Adjoint au directeur · 8ᵉ circonscription des Antiquités préhistoriques (1956)')));
  assert.doesNotMatch(collectText(section),/1952[–-]1956/);
  assert.match(collectText(section),/Contact non qualifié/);
  assert.doesNotMatch(collectText(section),/Source répétée|Source fictive/);
  const ordinaryCard=summaryCards.find(x=>x!==summaryCard);
  assert.ok(!ordinaryCard.children.some(x=>x.className==='per-function-summary'));
  const mentionOnly=functionalData();
  mentionOnly.attestations[0].function_code='named_contact_unqualified';
  const mentioned=await renderWith(supplement(),200,functionalPeople,mentionOnly);
  assert.ok(mentioned.get('#per-cards').children.every(x=>!x.children.some(n=>n.className==='per-function-summary')));
  const candidate=functionalData();candidate.publication_status='CANDIDAT_NON_VALIDE';
  const excludedFunctions=await renderWith(supplement(),200,functionalPeople,candidate);
  assert.equal(excludedFunctions.get('#per-cards').children.length,1);
  assert.equal(excludedFunctions.get('#per-function-field').hidden,true);
  const invalidFunction=functionalData();invalidFunction.attestations[0].validation='candidate';
  const invalidFunctions=await renderWith(supplement(),200,functionalPeople,invalidFunction);
  assert.equal(invalidFunctions.get('#per-cards').children.length,1);
  const unsafeSource=functionalData();unsafeSource.sources[0].url='javascript:alert(1)';
  const unsafeFunctions=await renderWith(supplement(),200,functionalPeople,unsafeSource);
  assert.equal(unsafeFunctions.get('#per-cards').children.length,1);
  const oldContract=await renderWith(supplement(),200,galliaOnlyPersons,functionalData());
  assert.equal(oldContract.get('#per-cards').children.length,1);
  // Recette d'intégration sur les données effectivement publiées, en complément des fixtures.
  const realPeople=JSON.parse(fs.readFileSync(path.join(__dirname,'../docs/data/personnes.json'),'utf8'));
  const realArticles=JSON.parse(fs.readFileSync(path.join(__dirname,'../docs/data/personnes-articles.json'),'utf8'));
  const realFunctions=JSON.parse(fs.readFileSync(path.join(__dirname,'../docs/data/personnes-fonctions.json'),'utf8'));
  const live=await renderWith(realArticles,200,()=>realPeople,realFunctions,readData('personnes-fonctions-editoriales'),readData('personnes-relations-institutionnelles'),readData('organismes'),
    JSON.parse(fs.readFileSync(
      path.join(__dirname,
        '../docs/assets/personnes/manifest.json'),'utf8')),readData('personnes-fonctions-complementaires'),readData('personnes-chronologie-adlfi'));
  const biblioIds=new Set([...realPeople.contributions,...realArticles.contributions].map(x=>x.person_id));
  assert.equal(live.get('#per-cards').children.length,biblioIds.size,'Filtrage bibliographique par défaut');
  live.get('#per-functions-only').events.change({target:{checked:true}});
  live.get('#per-editorial-only').events.change({target:{checked:true}});
  const liveCards=live.get('#per-cards');
  // Les effectifs affichés doivent suivre les catalogues publiés et non rester
  // figés sur le troisième lot ; les jalons antérieurs restent contrôlés ci-dessous.
  assert.equal(liveCards.children.length,realPeople.totals.authorities);
  const noticeMeta=new Map(readData('personnes-chronologie-adlfi').notices.map(r=>[r.url,r]));
  let testedAdlfiLists=0;
  for(const card of liveCards.children){
    for(const section of collectNodes(card,'details')){
      const isAdlfi=collectNodes(section,'summary').some(x=>collectNodes(x,'em').some(e=>e.textContent==='AdlFI'));
      if(!isAdlfi)continue;
      const years=collectNodes(section,'li').map(li=>{
        const link=collectNodes(li,'a').find(a=>a.href?.startsWith('https://journals.openedition.org/adlfi/'));
        assert.ok(link);
        const meta=noticeMeta.get(link.href);
        const spans=collectNodes(li,'span');
        assert.equal(spans.find(x=>x.className==='per-doc-subtitle')?.textContent||'',meta.subtitle);
        assert.ok(!spans.some(x=>['per-doc-year','per-doc-role'].includes(x.className)));
        return meta.operation_year??0;
      });
      assert.deepEqual(years,[...years].sort((a,b)=>b-a),'Chronologie des notices AdlFI');
      if(years.length>1)testedAdlfiLists++;
    }
  }
  assert.ok(testedAdlfiLists>0,'Des listes AdlFI multiples ont été testées');
  const monteilNoticeCard=liveCards.children.find(c=>collectNodes(c,'span').some(x=>x.className==='per-identifier'&&x.textContent==='PER-000055'));
  const monteilAdlfi=collectNodes(monteilNoticeCard,'details').find(section=>collectNodes(section,'summary').some(x=>collectNodes(x,'em').some(e=>e.textContent==='AdlFI')));
  assert.deepEqual(collectNodes(monteilAdlfi,'span').filter(x=>x.className==='per-doc-subtitle').map(x=>x.textContent),
    ['Projet collectif de recherche (2020)','Projet collectif de recherche (2019)','Fouille programmée (2011)','Prospection thématique et sondage (2010)','Fouille programmée (2010)','Prospection thématique (2009)','Fouille programmée (2009)','Fouille programmée (2008)','Projet collectif de recherche (2008)']);

  assert.equal(realPeople.totals.authorities,2149);
  assert.equal(realArticles.totals.articles,2434);
  assert.equal(realArticles.totals.contributions,4545);
  // HIST08.22c : aucune fusion par le nom, chaque homonyme conserve sa contribution.
  const levequeCard=id=>liveCards.children.find(c=>collectNodes(c,'span').some(n=>n.className==='per-identifier'&&n.textContent===id));
  const geophysicien=levequeCard('PER-000468'),prehistorien=levequeCard('PER-001648');
  assert.ok(geophysicien&&prehistorien);
  assert.match(collectText(geophysicien),/François Lévêque/);
  assert.match(collectText(prehistorien),/François Lévêque/);
  assert.match(collectText(geophysicien),/Quid du port romain estuarien/);
  assert.doesNotMatch(collectText(geophysicien),/Cartes des industries paléolithiques/);
  assert.match(collectText(prehistorien),/Cartes des industries paléolithiques/);
  assert.doesNotMatch(collectText(prehistorien),/Quid du port romain estuarien/);
  assert.ok(collectNodes(geophysicien,'a').some(x=>x.href==='https://www.wikidata.org/wiki/Q78805002'));
  assert.ok(collectNodes(prehistorien,'a').some(x=>x.href==='https://www.idref.fr/279763840'));
  assert.ok(collectNodes(prehistorien,'a').some(x=>x.href==='https://www.wikidata.org/wiki/Q115921983'));
  assert.ok(collectNodes(geophysicien,'a').some(x=>x.href==='https://www.persee.fr/authority/288214'));
  assert.ok(!collectNodes(prehistorien,'a').some(x=>x.href==='https://www.persee.fr/authority/288214'));
  // HIST08.24 : séparation des deux Jean Lassus, respect des contributions historiques.
  const lassusHistorique=levequeCard('PER-000488'),lassusContemporain=levequeCard('PER-001649');
  assert.ok(lassusHistorique&&lassusContemporain);
  assert.match(collectText(lassusHistorique),/Jean Lassus/);
  assert.match(collectText(lassusContemporain),/Jean Lassus/);
  assert.match(collectText(lassusHistorique),/Les fouilles de Gergovie/);
  assert.doesNotMatch(collectText(lassusHistorique),/La station de Bergusium/);
  assert.match(collectText(lassusContemporain),/La station de Bergusium/);
  assert.doesNotMatch(collectText(lassusContemporain),/Les fouilles de Gergovie/);
  assert.ok(collectNodes(lassusHistorique,'a').some(x=>x.href==='https://www.idref.fr/026967855'));
  assert.ok(collectNodes(lassusContemporain,'a').some(x=>x.href==='https://www.idref.fr/284799130'));
  assert.ok(!collectNodes(lassusContemporain,'a').some(x=>x.href==='https://www.persee.fr/authority/211421'));
  const hist08Cards=liveCards.children.filter(x=>collectNodes(x,'span').some(n=>n.className==='per-identifier'&&/^PER-001(?:5(?:4[8-9]|[5-9][0-9])|6(?:[01][0-9]|2[01]))$/.test(n.textContent)));
  assert.equal(hist08Cards.length,74,'Inclusion des 74 nouvelles autorités');
  assert.ok(hist08Cards.every(c=>collectText(c).includes('Fonctions institutionnelles')));
  const newHist08Cards=liveCards.children.filter(x=>collectNodes(x,'span').some(n=>n.className==='per-identifier'&&/^PER-0016(?:2[2-9]|3[0-9]|4[0-7])$/.test(n.textContent)));
  assert.equal(newHist08Cards.length,26,'Inclusion des 26 autorités HIST08.18');
  assert.ok(newHist08Cards.every(c=>collectText(c).includes('Fonctions institutionnelles')));
  for(const [id,label] of [['PER-001624','Membre nommé de la Commission des opérations sous-marines du CNRA (2012)'],['PER-001647','Ministre de la Culture, présidence du CNRA (depuis 2026)']]){
    const card=newHist08Cards.find(c=>collectNodes(c,'span').some(n=>n.className==='per-identifier'&&n.textContent===id));
    assert.ok(card,id);
    assert.ok(collectText(card).includes(label),label);
  }

  const garcia=liveCards.children.find(x=>collectNodes(x,'span').some(n=>n.className==='per-identifier'&&n.textContent==='PER-000276'));
  const garciaSection=collectNodes(garcia,'details').find(x=>collectText(x).startsWith('Fonctions institutionnelles'));
  assert.deepEqual(collectNodes(garciaSection,'span').filter(x=>x.className==='per-doc-title').map(x=>x.textContent),['Présidence de l’Inrap (depuis 2014)','Vice-présidence du CNRA (2012–2014)','Membre élu du CNRA · Sud-Est (2011)']);
  const compact=list=>list.className.split(/\s+/).includes('per-doc-list--functions');
  assert.equal(collectNodes(garciaSection,'ul').filter(compact).length,1,'Fonctions institutionnelles compactes');
  const monteil=liveCards.children.find(x=>collectNodes(x,'span').some(n=>n.className==='per-identifier'&&n.textContent==='PER-000055'));
  const editorialSection=collectNodes(monteil,'details').find(x=>collectText(x).startsWith('Fonctions éditoriales'));
  assert.equal(collectNodes(editorialSection,'ul').filter(compact).length,1,'Fonctions éditoriales compactes');
  const galliaSection=collectNodes(garcia,'details').find(x=>collectNodes(x,'summary').some(y=>collectNodes(y,'em').some(e=>e.textContent==='Gallia')));
  assert.ok(galliaSection,'Rubrique bibliographique conservée');
  assert.equal(collectNodes(galliaSection,'ul').filter(compact).length,0,'Bibliographie non compactée');


  // MEDIA01 : tous les portraits indexés et eux seuls.
  const portraitIndex=JSON.parse(fs.readFileSync(
    path.join(__dirname,
      '../docs/assets/personnes/manifest.json'),'utf8'));
  const portraits=collectNodes(liveCards,'img')
    .filter(x=>x.className==='per-portrait-image');
  assert.equal(Object.keys(portraitIndex.available).length,54);
  assert.equal(portraits.length,54);
  assert.deepEqual(
    portraits.map(x=>x.src).sort(),
    Object.keys(portraitIndex.available)
      .map(id=>'../assets/personnes/'+id+'.jpg').sort()
  );
  for(const image of portraits){
    assert.equal(image.loading,'lazy');
    assert.equal(image.width,320);
    assert.equal(image.height,320);
    assert.ok(image.alt.startsWith('Portrait de '));
  }
  const editorialOnly=liveCards.children.find(x=>collectText(x).includes('PER-001540'));
  assert.ok(editorialOnly,'Nouvelle autorité éditoriale visible avec inclusion');
  assert.match(collectText(editorialOnly),/Fonctions éditoriales/);
  const affiliated=liveCards.children.find(x=>collectText(x).includes('PER-000243'));
  assert.ok(collectNodes(affiliated,'a').some(a=>a.href==='../organismes/#ORG-0601'),'Lien HARTIS');
  assert.ok(liveCards.children.length>=602,'Le quatrième lot de 160 PER doit rester publié');
  assert.ok(liveCards.children.length>=802,'Le cinquième lot de 200 PER doit rester publié');
  assert.equal(realPeople.totals.contributions,1980,'Les contributions AdlFI restent constantes');
  assert.ok(realArticles.totals.contributions>=1960,'Le quatrième lot bibliographique doit rester publié');
  const displayContributions=realPeople.totals.contributions+realArticles.totals.contributions;
  assert.match(live.get('#per-results').textContent,
               new RegExp(realPeople.totals.authorities+' autorités affichées.*'+displayContributions+' contributions'));
  const newPerson=liveCards.children.find(x=>collectText(x).includes('PER-000203'));
  assert.ok(newPerson,'Une nouvelle autorité bibliographique doit apparaître');
  assert.match(collectText(newPerson),/Christine Oberlin/);
  assert.match(collectText(newPerson),/Gallia/);
  assert.doesNotMatch(collectText(newPerson),/Consulter les notices AdlFI/);
  const noUrlPerson=liveCards.children.find(x=>collectText(x).includes('PER-000231'));
  assert.ok(noUrlPerson,'La fiche contenant un article dépourvu d’URL doit apparaître');
  const noUrlTitle='Découverte de la tombe d\'un oculiste à Lyon';
  assert.match(collectText(noUrlPerson),/Découverte de la tombe d'un oculiste à Lyon/);
  assert.ok(!collectNodes(noUrlPerson,'a').some(x=>(x.textContent||'').includes(noUrlTitle)),
            'Un article sans URL ne doit pas recevoir un lien artificiel');
  const secondPilot=liveCards.children.find(x=>collectText(x).includes('PER-000243'));
  assert.ok(secondPilot,'Une autorité du deuxième pilote Heurist doit apparaître');
  assert.match(collectText(secondPilot),/Frédérique Blaizot/);
  assert.match(collectText(secondPilot),/Gallia/);
  assert.doesNotMatch(collectText(secondPilot),/Consulter les notices AdlFI/);
  const oldNoUrl=liveCards.children.find(x=>collectText(x).includes('PER-000312'));
  assert.ok(oldNoUrl,'La fiche du nouveau pilote liée à un article sans URL doit apparaître');
  assert.match(collectText(oldNoUrl),/XIIe Circonscription \[préhistorique\]/);
  // Plusieurs articles historiques ont le même titre : cibler la notice
  // bibliographique de 1957 et non toutes les autres occurrences de ce titre.
  const unlinked1957=collectNodes(oldNoUrl,'li').find(x=>
    collectText(x).includes('XIIe Circonscription [préhistorique]') &&
    /Gallia\s*, 15-3/.test(collectText(x)) && collectText(x).includes('1957'));
  assert.ok(unlinked1957,'La référence de 1957 sans URL doit être affichée');
  assert.equal(collectNodes(unlinked1957,'a').length,0,
               'La référence de 1957 sans URL ne doit pas recevoir de lien');
  const thirdPilot=liveCards.children.find(x=>collectText(x).includes('PER-000323'));
  assert.ok(thirdPilot,'La première autorité du troisième pilote Heurist doit apparaître');
  assert.match(collectText(thirdPilot),/Aurélia Borvon/);
  assert.match(collectText(thirdPilot),/Gallia/);
  assert.doesNotMatch(collectText(thirdPilot),/Consulter les notices AdlFI/);
  const thirdNoUrl=liveCards.children.find(x=>collectText(x).includes('PER-000442'));
  assert.ok(thirdNoUrl,'La dernière autorité du troisième pilote doit apparaître');
  const missingLinkRef=collectNodes(thirdNoUrl,'li').find(x=>
    collectText(x).includes('Recherches archéologiques en Gaule en 1954') &&
    /Gallia\s*, 15-3/.test(collectText(x)) && collectText(x).includes('1957'));
  assert.ok(missingLinkRef,'L’article de 1957 sans URL doit être rendu avec sa référence');
  assert.equal(collectNodes(missingLinkRef,'a').length,0,
               'L’article sans URL ne doit pas recevoir un lien fabriqué');
  // Quatrième lot : 160 autorités bibliographiques sans création de notice AdlFI.
  const fourthAuthorities=realPeople.authorities.filter(x=>{
    const num=Number(x.id.replace('PER-',''));
    return num>=443 && num<=602;
  });
  assert.equal(fourthAuthorities.length,160);
  assert.ok(fourthAuthorities.every(x=>x.contributions_count===0));
  const fourthRelations=realArticles.contributions.filter(x=>{
    const num=Number(x.person_id.replace('PER-',''));
    return num>=443 && num<=602;
  });
  // 551 relations au jalon historique ; HIST08.22c et HIST08.24 réaffectent exactement deux relations.
  assert.equal(fourthRelations.length,549);
  assert.ok(realArticles.contributions.some(r=>r.article_id==='heurist:1519:73:236'&&r.person_id==='PER-001649'&&r.role==='collaborateur'&&r.position_in_role===1));
  assert.ok(realArticles.contributions.some(r=>r.article_id==='heurist:1519:73:42229'&&r.person_id==='PER-001648'));
  const fourthFirst=liveCards.children.find(x=>collectText(x).includes('PER-000443'));
  assert.ok(fourthFirst,'La première autorité du quatrième lot doit être affichée');
  assert.match(collectText(fourthFirst),/Yves Desfossés/);
  assert.doesNotMatch(collectText(fourthFirst),/Consulter les notices AdlFI/);
  const fourthLast=liveCards.children.find(x=>collectText(x).includes('PER-000602'));
  assert.ok(fourthLast,'La dernière autorité du quatrième lot doit être affichée');
  assert.match(collectText(fourthLast),/Laurent Klaric/);
  assert.doesNotMatch(collectText(fourthLast),/Consulter les notices AdlFI/);
  // Cinquième lot : 200 autorités exclusivement bibliographiques.
  const fifthAuthorities=realPeople.authorities.filter(x=>{
    const num=Number(x.id.replace('PER-',''));
    return num>=603 && num<=802;
  });
  assert.equal(fifthAuthorities.length,200);
  assert.ok(fifthAuthorities.every(x=>x.contributions_count===0));
  const fifthRelations=realArticles.contributions.filter(x=>{
    const num=Number(x.person_id.replace('PER-',''));
    return num>=603 && num<=802;
  });
  assert.ok(fifthRelations.length>=479);
  assert.ok(fifthRelations.some(x=>x.role==='auteur'));
  assert.ok(fifthRelations.some(x=>x.role==='collaborateur'));
  const fifthFirst=liveCards.children.find(x=>collectText(x).includes('PER-000603'));
  const fifthLast=liveCards.children.find(x=>collectText(x).includes('PER-000802'));
  assert.ok(fifthFirst && fifthLast,'Les autorités extrêmes du cinquième lot doivent apparaître');
  assert.match(collectText(fifthFirst),/Claude Constantin/);
  assert.match(collectText(fifthLast),/Philippe Guillerault/);
  assert.doesNotMatch(collectText(fifthFirst),/Consulter les notices AdlFI/);
  assert.doesNotMatch(collectText(fifthLast),/Consulter les notices AdlFI/);
  // Sixième lot : 200 autorités exclusivement bibliographiques, sans notices fictives.
  const sixthAuthorities=realPeople.authorities.filter(x=>{
    const num=Number(x.id.replace('PER-',''));
    return num>=803 && num<=1002;
  });
  assert.equal(sixthAuthorities.length,200);
  assert.ok(sixthAuthorities.every(x=>x.contributions_count===0));
  const sixthRelations=realArticles.contributions.filter(x=>{
    const num=Number(x.person_id.replace('PER-',''));
    return num>=803 && num<=1002;
  });
  assert.equal(sixthRelations.length,453);
  // HIST08.40 : trois collaborateurs de Saint-Martin-au-Val deviennent auteurs.
  assert.equal(sixthRelations.filter(x=>x.role==='auteur').length,388);
  assert.equal(sixthRelations.filter(x=>x.role==='collaborateur').length,65);
  const sixthFirst=liveCards.children.find(x=>collectText(x).includes('PER-000803'));
  const sixthLast=liveCards.children.find(x=>collectText(x).includes('PER-001002'));
  assert.ok(sixthFirst && sixthLast,'Les autorités extrêmes du sixième lot doivent apparaître');
  assert.match(collectText(sixthFirst),/Jean Le Gall/);
  assert.match(collectText(sixthLast),/Amable Audin/);
  assert.doesNotMatch(collectText(sixthFirst),/Consulter les notices AdlFI/);
  assert.doesNotMatch(collectText(sixthLast),/Consulter les notices AdlFI/);
  assert.match(collectText(sixthFirst),/Gallia Préhistoire/);
  // Septième lot : 200 autorités exclusivement bibliographiques, sans notices fictives.
  const seventhAuthorities=realPeople.authorities.filter(x=>{
    const num=Number(x.id.replace('PER-',''));
    return num>=1003 && num<=1202;
  });
  assert.equal(seventhAuthorities.length,200);
  assert.ok(seventhAuthorities.every(x=>x.contributions_count===0));
  const seventhRelations=realArticles.contributions.filter(x=>{
    const num=Number(x.person_id.replace('PER-',''));
    return num>=1003 && num<=1202;
  });
  assert.equal(seventhRelations.length,587);
  assert.equal(seventhRelations.filter(x=>x.role==='auteur').length,542);
  assert.equal(seventhRelations.filter(x=>x.role==='collaborateur').length,45);
  const seventhFirst=liveCards.children.find(x=>collectText(x).includes('PER-001003'));
  const seventhLast=liveCards.children.find(x=>collectText(x).includes('PER-001202'));
  assert.ok(seventhFirst && seventhLast,'Les autorités extrêmes du septième lot doivent apparaître');
  assert.match(collectText(seventhFirst),/Guillaume Asselin/);
  assert.match(collectText(seventhLast),/Sandrine Paradis-Grenouillet/);
  assert.doesNotMatch(collectText(seventhFirst),/Consulter les notices AdlFI/);
  assert.doesNotMatch(collectText(seventhLast),/Consulter les notices AdlFI/);
  assert.match(collectText(seventhFirst),/Gallia/);
  // Huitième lot : 200 autorités exclusivement bibliographiques, sans notices fictives.
  const eighthAuthorities=realPeople.authorities.filter(x=>{
    const num=Number(x.id.replace('PER-',''));
    return num>=1203 && num<=1402;
  });
  assert.equal(eighthAuthorities.length,200);
  assert.ok(eighthAuthorities.every(x=>x.contributions_count===0));
  const eighthRelations=realArticles.contributions.filter(x=>{
    const num=Number(x.person_id.replace('PER-',''));
    return num>=1203 && num<=1402;
  });
  assert.equal(eighthRelations.length,261);
  assert.equal(eighthRelations.filter(x=>x.role==='auteur').length,235);
  assert.equal(eighthRelations.filter(x=>x.role==='collaborateur').length,26);
  const eighthFirst=liveCards.children.find(x=>collectText(x).includes('PER-001203'));
  const eighthLast=liveCards.children.find(x=>collectText(x).includes('PER-001402'));
  assert.ok(eighthFirst && eighthLast,'Les autorités extrêmes du huitième lot doivent apparaître');
  assert.match(collectText(eighthFirst),/Benoît Mille/);
  assert.match(collectText(eighthLast),/Richard Boudet/);
  assert.doesNotMatch(collectText(eighthFirst),/Consulter les notices AdlFI/);
  assert.doesNotMatch(collectText(eighthLast),/Consulter les notices AdlFI/);
  const eighthNoUrl=liveCards.children.find(x=>collectText(x).includes('PER-001235'));
  const eighthNoUrlArticle=collectNodes(eighthNoUrl,'li').find(x=>
    collectText(x).includes('Développement et abandon d') && collectText(x).includes('Sains-du-Nord'));
  assert.ok(eighthNoUrlArticle,'L’article sans URL doit être rendu avec sa référence');
  assert.equal(collectNodes(eighthNoUrlArticle,'a').length,0,'Aucun lien artificiel sur cet article');
  // HIST08.28 : chaque nouvelle autorité possède son cartouche et sa relation.
  const lot28=realPeople.authorities.slice(1649,1689);
  assert.equal(lot28.length,40);
  for(const person of lot28){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  assert.ok(collectNodes(levequeCard('PER-001659'),'a').some(x=>x.href==='https://www.persee.fr/authority/170229'));
  assert.ok(!collectNodes(levequeCard('PER-001659'),'a').some(x=>x.href==='https://www.persee.fr/authority/593085'));
  assert.ok(collectNodes(levequeCard('PER-001684'),'a').some(x=>x.href==='https://www.persee.fr/authority/363918'));
  assert.ok(collectNodes(levequeCard('PER-001666'),'a').some(x=>x.href==='https://www.persee.fr/doc/galip_0016-4127_1997_num_39_1_2152'));
  assert.ok(collectNodes(levequeCard('PER-001680'),'a').some(x=>x.href==='https://orcid.org/0000-0003-0644-4019'));
  const lot29=realPeople.authorities.slice(1689,1728);
  assert.equal(lot29.length,39);
  for(const person of lot29){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  assert.ok(lot29.some(x=>x.name==='Romain Boisseau' && !x.identifiers.orcid && !x.identifiers.wikidata));
  assert.ok(lot29.some(x=>x.name==='Dominique Lefèbvre' && x.identifiers.persee==='76790'));
  assert.ok(!lot29.some(x=>x.name==='Henri Verdier'));
  const lot30=realPeople.authorities.slice(1728,1767);
  assert.equal(lot30.length,39);
  for(const person of lot30){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [['Stéphane Renault','https://www.persee.fr/authority/148431'],['Alexander Heising','https://orcid.org/0000-0002-2388-799X'],['Hansjörg Brem','https://orcid.org/0000-0001-7099-6497']]){
    const person=lot30.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!lot30.some(x=>x.name==='Marie Millet'));
  assert.ok(lot30.some(x=>x.name==='Julien Vial' && !x.identifiers.wikidata));
  assert.deepEqual(realArticles.contributions.filter(x=>x.article_id==='heurist:1519:73:42062').map(x=>x.position_in_role).sort((a,b)=>a-b),[1,2,3,4,7,8,10]);
  const lot31=realPeople.authorities.slice(1767,1805);
  assert.equal(lot31.length,38);
  for(const person of lot31){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [['Franck Ducreux','https://www.persee.fr/authority/172098'],['Jimmy Linton','https://www.persee.fr/authority/386862'],['Jacques Planchon','https://data.bnf.fr/ark:/12148/cb16559395d'],['Jennifer Morscheiser-Niebergall','https://data.bnf.fr/ark:/12148/cb165147615']]){
    const person=lot31.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!lot31.some(x=>['Pierre Larderet','Robert Soulignac'].includes(x.name)));
  const veyssiere=lot31.find(x=>x.name==='Frédéric Veyssière');
  assert.deepEqual(realArticles.contributions.find(x=>x.person_id===veyssiere.id),{article_id:"heurist:1519:73:851",person_id:veyssiere.id,role:"auteur",position_in_role:2});
  const lot32=realPeople.authorities.slice(1805,1844);
  assert.equal(lot32.length,39);
  for(const person of lot32){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [['Anna Flückiger','https://orcid.org/0000-0002-6543-100X'],['Johan van Heesch','https://www.wikidata.org/wiki/Q60676961'],['Johan van Heesch','https://orcid.org/0000-0002-3008-1468'],['Sylvie Robin','https://data.bnf.fr/ark:/12148/cb12013561z']]){
    const person=lot32.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  const dessaint=lot32.find(x=>x.name==='Philippe Dessaint');
  assert.ok(dessaint);assert.ok(!dessaint.identifiers.persee);
  assert.ok(!lot32.some(x=>x.name==='Robert Fabre'));
  const robin=lot32.find(x=>x.name==='Sylvie Robin');
  const pilet=lot32.find(x=>x.name==='Christian Pilet');
  assert.deepEqual(realArticles.contributions.filter(x=>x.article_id==='heurist:1519:73:423'),[{article_id:'heurist:1519:73:423',person_id:'PER-000143',role:'auteur',position_in_role:1},{article_id:'heurist:1519:73:423',person_id:robin.id,role:'auteur',position_in_role:2}]);
  assert.deepEqual(realArticles.contributions.filter(x=>x.article_id==='heurist:1519:73:3159'),[{article_id:'heurist:1519:73:3159',person_id:pilet.id,role:'auteur',position_in_role:1}]);
  const lot33=realPeople.authorities.slice(1844,1884);
  assert.equal(lot33.length,40);
  for(const person of lot33){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [['Stefanie Jacomet','https://orcid.org/0000-0002-3270-8973'],['Géraldine Bérard','https://data.bnf.fr/ark:/12148/cb131889166'],['Yves Jeannin','https://data.bnf.fr/ark:/12148/cb12614865f']]){
    const person=lot33.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  const berard=lot33.find(x=>x.name==='Géraldine Bérard'),jeannin=lot33.find(x=>x.name==='Yves Jeannin');
  assert.ok(!berard.identifiers.wikidata);
  assert.ok(!jeannin.identifiers.wikidata&&!jeannin.identifiers.persee);
  const conges=lot33.find(x=>x.name==='Gaétan Congès'),rossi=lot33.find(x=>x.name==='Frédéric Rossi'),steiner=lot33.find(x=>x.name==='Lucie Steiner');
  assert.ok(!conges.identifiers.wikidata);
  assert.ok(!lot33.find(x=>x.name==='Michel Pernot').identifiers.wikidata);
  for(const [aid,expected] of [
    ['heurist:1519:73:437',[['PER-001989',1],['PER-000543',2],[conges.id,3]]],
    ['heurist:1519:73:919',[['PER-000566',1],['PER-000848',2],['PER-001389',3],[rossi.id,4],[steiner.id,5]]]
  ])assert.deepEqual(realArticles.contributions.filter(x=>x.article_id===aid).sort((a,b)=>a.position_in_role-b.position_in_role).map(x=>[x.person_id,x.position_in_role]),expected);
  const lot34=realPeople.authorities.slice(1884,1925);
  assert.equal(lot34.length,41);
  for(const person of lot34){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [['Sandrine Linger-Riquier','https://www.idref.fr/091303702'],['Franz Schubert','https://www.wikidata.org/wiki/Q137001439'],['Almudena Domínguez Arranz','https://orcid.org/0000-0001-6122-3433'],['Loïc Gaëtan','https://orcid.org/0009-0004-2850-8743']]){
    const person=lot34.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  const kohn=lot34.find(x=>x.name==='Alison Kohn');
  assert.deepEqual(kohn.identifiers,{idref:'243538898',persee:'223673'});
  const order34={"heurist:1519:73:505": [["PER-000359", "auteur", 1], ["PER-001187", "auteur", 2], ["PER-001351", "collaborateur", 1], ["PER-000663", "collaborateur", 3], ["PER-001184", "collaborateur", 4], ["PER-000835", "collaborateur", 6], ["PER-000713", "collaborateur", 7], ["PER-000724", "collaborateur", 8], ["PER-001901", "collaborateur", 9], ["PER-001198", "collaborateur", 10], ["PER-001073", "collaborateur", 11], ["PER-000542", "collaborateur", 12], ["PER-001951", "collaborateur", 5], ["PER-002068", "collaborateur", 2]], "heurist:1519:73:37565": [["PER-000471", "auteur", 2], ["PER-000832", "collaborateur", 1], ["PER-000418", "collaborateur", 2], ["PER-000106", "collaborateur", 4], ["PER-000107", "collaborateur", 5], ["PER-001518", "collaborateur", 6], ["PER-001895", "collaborateur", 8], ["PER-001925", "collaborateur", 9], ["PER-001380", "collaborateur", 10], ["PER-000819", "collaborateur", 12], ["PER-001908", "collaborateur", 13], ["PER-000075", "collaborateur", 14], ["PER-001012", "collaborateur", 15], ["PER-000671", "collaborateur", 16], ["PER-001938", "collaborateur", 17], ["PER-002018", "collaborateur", 11], ["PER-002070", "auteur", 1], ["PER-002051", "collaborateur", 3], ["PER-002078", "collaborateur", 7]]};
  for(const [aid,expected] of Object.entries(order34)){
    const norm=xs=>xs.map(x=>JSON.stringify(x)).sort();
    assert.deepEqual(norm(realArticles.contributions.filter(x=>x.article_id===aid).map(x=>[x.person_id,x.role,x.position_in_role])),norm(expected));
  }
  assert.equal(lot34.find(x=>x.name==='Jean-François Guéguen').identifiers.idref,'302241930');
  assert.ok(realArticles.contributions.some(x=>x.person_id==='PER-001925'&&x.article_id==='heurist:1519:73:37565'&&x.role==='collaborateur'&&x.position_in_role===9));
  const lot35=realPeople.authorities.slice(1925,1963);
  assert.equal(lot35.length,38);
  for(const person of lot35){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [["Benjamin Saint-Jean-Vitus", "https://cv.hal.science/benjamin-saint-jean-vitus"], ["Laurent Chrzanovski", "https://orcid.org/0000-0002-1554-6538"], ["Sabine Panzram", "https://orcid.org/0000-0002-5722-7869"], ["Sophie Martin", "https://www.persee.fr/authority/224705"], ["Tomoo Mukai", "https://orcid.org/0000-0002-5918-6992"]]){
    const person=lot35.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!realPeople.authorities.some(x=>['Louis Clanché','Stéphane Gaillot'].includes(x.name)));
  const gergovie=[["PER-000153", "auteur", 1], ["PER-000173", "collaborateur", 1], ["PER-001889", "collaborateur", 2], ["PER-000358", "collaborateur", 3], ["PER-001323", "collaborateur", 4], ["PER-001960", "collaborateur", 5], ["PER-001831", "collaborateur", 6], ["PER-000610", "collaborateur", 8], ["PER-000630", "collaborateur", 9], ["PER-000472", "collaborateur", 10], ["PER-000245", "collaborateur", 11], ["PER-000659", "collaborateur", 12], ["PER-000180", "collaborateur", 13], ["PER-001962", "collaborateur", 14], ["PER-001252", "collaborateur", 16], ["PER-001970", "collaborateur", 15], ["PER-002032", "collaborateur", 7]];
  const norm35=xs=>xs.map(x=>JSON.stringify(x)).sort();
  assert.deepEqual(norm35(realArticles.contributions.filter(x=>x.article_id==='heurist:1519:73:494').map(x=>[x.person_id,x.role,x.position_in_role])),norm35(gergovie));
  const lot36=realPeople.authorities.slice(1963,2002);
  assert.equal(lot36.length,39);
  for(const person of lot36){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [["Linda Herveux", "https://orcid.org/0009-0000-8553-8026"], ["Laurent Deschodt", "https://www.persee.fr/authority/246996"], ["Mathieu Linlaud", "https://data.bnf.fr/ark:/12148/cb16769464z"], ["Mathieu Linlaud", "https://www.persee.fr/authority/458816"], ["Werner Schoch", "https://www.persee.fr/authority/34255"], ["Claude Malagoli", "https://orcid.org/0009-0005-0440-4058"]]){
    const person=lot36.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!realPeople.authorities.some(x=>x.name==='Guy Arnaud'));
  const order36={"heurist:1519:73:395": [["PER-000691", "auteur", 1], ["PER-001865", "auteur", 2], ["PER-001969", "collaborateur", 1], ["PER-000355", "collaborateur", 2], ["PER-000529", "collaborateur", 3], ["PER-000635", "collaborateur", 4], ["PER-000683", "collaborateur", 5], ["PER-000375", "collaborateur", 6]], "heurist:1519:73:37577": [["PER-000139", "auteur", 1], ["PER-001370", "auteur", 2], ["PER-001991", "auteur", 3], ["PER-000557", "auteur", 4], ["PER-001910", "collaborateur", 1], ["PER-000171", "collaborateur", 2], ["PER-001355", "collaborateur", 3], ["PER-000435", "collaborateur", 4], ["PER-000209", "collaborateur", 7], ["PER-002011", "collaborateur", 6]], "heurist:1519:73:474": [["PER-001065", "auteur", 1], ["PER-001509", "auteur", 2], ["PER-001864", "auteur", 3], ["PER-001229", "auteur", 4], ["PER-000638", "auteur", 5], ["PER-000046", "auteur", 6], ["PER-002001", "auteur", 7], ["PER-000851", "auteur", 8]], "heurist:1519:73:334": [["PER-001235", "auteur", 1], ["PER-001042", "collaborateur", 1], ["PER-000263", "collaborateur", 3], ["PER-001039", "collaborateur", 6], ["PER-001973", "collaborateur", 7], ["PER-002015", "collaborateur", 4], ["PER-002098", "collaborateur", 2]], "heurist:1519:73:499": [["PER-000547", "auteur", 1], ["PER-001999", "auteur", 2], ["PER-000352", "collaborateur", 1], ["PER-000204", "collaborateur", 2]], "heurist:1519:73:288": [["PER-000712", "auteur", 1], ["PER-000211", "auteur", 2], ["PER-000725", "auteur", 3], ["PER-000350", "collaborateur", 1], ["PER-001975", "collaborateur", 2], ["PER-001020", "collaborateur", 4], ["PER-000883", "collaborateur", 5], ["PER-000255", "collaborateur", 6]]};
  for(const [aid,expected] of Object.entries(order36)){
    assert.deepEqual(norm35(realArticles.contributions.filter(x=>x.article_id===aid).map(x=>[x.person_id,x.role,x.position_in_role])),norm35(expected),aid);
  }
  const lot37=realPeople.authorities.slice(2002,2041);
  assert.equal(lot37.length,39);
  for(const person of lot37){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,url] of [["Benjamin Jagou", "https://www.persee.fr/authority/168459"], ["Joachim Le Bomin", "https://orcid.org/0000-0001-5445-8963"], ["Frédéric Broes", "https://cv.hal.science/frederic-broes"], ["Frédéric Broes", "https://orcid.org/0000-0002-1588-6030"]]){
    const person=lot37.find(x=>x.name===name);
    assert.ok(person,name);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!realPeople.authorities.some(x=>x.name==='Jacques Cogné'));
  for(const name of ['Hitomi Fujii','Joachim Le Bomin']){
    const person=lot37.find(x=>x.name===name);
    assert.ok(!person.identifiers.persee,name);
    assert.ok(!collectNodes(levequeCard(person.id),'a').some(x=>x.href.includes('/authority/202711')||x.href.includes('/authority/825484')),name);
  }
  assert.equal(lot37.find(x=>x.name==='Daniel Frugier').identifiers.persee,'172877');
  assert.equal(lot37.find(x=>x.name==='David Asensio').name_variants[0].value,'David Asensio i Vilaró');
  const order37={"heurist:1519:73:422": [["PER-001475", "auteur", 1], ["PER-000679", "auteur", 2], ["PER-002005", "auteur", 3]], "heurist:1519:73:779": [["PER-001054", "auteur", 1], ["PER-002022", "collaborateur", 1]], "heurist:1519:73:1007": [["PER-002037", "auteur", 1], ["PER-001093", "auteur", 2], ["PER-000220", "auteur", 3], ["PER-000202", "auteur", 4], ["PER-000360", "auteur", 5], ["PER-001494", "auteur", 6]], "heurist:1519:73:532": [["PER-000547", "auteur", 1], ["PER-000675", "collaborateur", 1], ["PER-000176", "collaborateur", 2], ["PER-001396", "collaborateur", 3], ["PER-000331", "collaborateur", 4], ["PER-001878", "collaborateur", 5], ["PER-000214", "collaborateur", 6], ["PER-000222", "collaborateur", 8], ["PER-002023", "collaborateur", 10], ["PER-002045", "collaborateur", 7]]};
  for(const [aid,expected] of Object.entries(order37)){
    assert.deepEqual(norm35(realArticles.contributions.filter(x=>x.article_id===aid).map(x=>[x.person_id,x.role,x.position_in_role])),norm35(expected),aid);
  }
  const lot38=realPeople.authorities.slice(2041,2081);
  assert.equal(lot38.length,40);
  for(const person of lot38){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,key,value,url] of [
    ['David Carbon','persee','173932','https://www.persee.fr/authority/173932'],
    ['Elven Le Goff','persee','1711272','https://www.persee.fr/authority/1711272'],
    ['Monika Oberhänsli','orcid','0000-0003-1958-0765','https://orcid.org/0000-0003-1958-0765'],
    ['Jérôme Hénique','idref','272464023','https://www.idref.fr/272464023']
  ]){
    const person=lot38.find(x=>x.name===name);
    assert.equal(person.identifiers[key],value);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!lot38.find(x=>x.name==='Franck Mallet').identifiers.persee);
  assert.ok(!lot38.find(x=>x.name==='Claude Bassier').identifiers.wikidata);
  assert.equal(lot38.find(x=>x.name==='Monika Oberhänsli').identifiers.bnf,'cb17802318w');
  assert.equal(lot38.find(x=>x.name==='Thomas Le Saint Quinio').name_variants[0].value,'Thomas Le Saint-Quinio');
  const order38={"heurist:1519:73:42722": [["PER-000091", "auteur", 3], ["PER-000099", "collaborateur", 7], ["PER-000642", "collaborateur", 5], ["PER-001041", "collaborateur", 6], ["PER-001268", "auteur", 2], ["PER-002054", "auteur", 1], ["PER-000326", "collaborateur", 2], ["PER-000847", "collaborateur", 3], ["PER-000267", "collaborateur", 4], ["PER-002125", "auteur", 4]], "heurist:1519:73:43364": [["PER-000132", "auteur", 9], ["PER-000710", "auteur", 1], ["PER-001432", "collaborateur", 4], ["PER-001961", "auteur", 3], ["PER-001992", "auteur", 7], ["PER-002075", "auteur", 4], ["PER-002143", "auteur", 2]]};
  for(const [aid,expected] of Object.entries(order38)){
    assert.deepEqual(norm35(realArticles.contributions.filter(x=>x.article_id===aid).map(x=>[x.person_id,x.role,x.position_in_role])),norm35(expected),aid);
  }
  const lot39=realPeople.authorities.slice(2081,2121);
  assert.equal(lot39.length,40);
  for(const person of lot39){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,key,value,url] of [
    ['François Berthelot','wikidata','Q138572081','https://www.wikidata.org/wiki/Q138572081'],
    ['Nathalie Bloch','persee','252805','https://www.persee.fr/authority/252805'],
    ['Bernard-Noël Chagny','persee','269317','https://www.persee.fr/authority/269317'],
    ['Mathias Higelin','wikidata','Q133689578','https://www.wikidata.org/wiki/Q133689578']
  ]){
    const person=lot39.find(x=>x.name===name);
    assert.equal(person.identifiers[key],value);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  const order39={"heurist:1519:73:1064": [["PER-001317", "auteur", 2], ["PER-002102", "auteur", 1]]};
  for(const [aid,expected] of Object.entries(order39)){
    assert.deepEqual(norm35(realArticles.contributions.filter(x=>x.article_id===aid).map(x=>[x.person_id,x.role,x.position_in_role])),norm35(expected),aid);
  }
  assert.ok(realArticles.articles.find(x=>x.id==='heurist:1519:73:419').title.includes('années 260'));
  assert.match(collectText(levequeCard(lot39.find(x=>x.name==='Nathalie Bloch').id)),/années 260/);
  const lot40=realPeople.authorities.slice(2121);
  assert.equal(lot40.length,28);
  for(const person of lot40){
    const card=levequeCard(person.id);
    assert.ok(card,'Nouveau cartouche absent : '+person.id);
    assert.ok(collectNodes(card,'a').some(x=>x.href==='https://www.idref.fr/'+person.identifiers.idref));
    assert.equal(realArticles.contributions.filter(x=>x.person_id===person.id).length,1);
    assert.doesNotMatch(collectText(card),/Consulter les notices AdlFI/);
  }
  for(const [name,key,value,url] of [
    ['André Desmarais','wikidata','Q138572225','https://www.wikidata.org/wiki/Q138572225'],
    ['Tristan Allegro','orcid','0009-0005-9580-8831','https://orcid.org/0009-0005-9580-8831'],
    ['Emmanuel Bouilly','persee','1719407','https://www.persee.fr/authority/1719407']
  ]){
    const person=lot40.find(x=>x.name===name);
    assert.equal(person.identifiers[key],value);
    assert.ok(collectNodes(levequeCard(person.id),'a').some(x=>x.href===url),name);
  }
  assert.ok(!realPeople.authorities.some(x=>x.name==='Jean-Luc Schütz'));
  const order40={"heurist:1519:73:530": [["PER-000343", "auteur", 8], ["PER-000519", "auteur", 9], ["PER-000640", "auteur", 10], ["PER-000829", "auteur", 1], ["PER-000810", "auteur", 5], ["PER-000819", "auteur", 6], ["PER-000827", "auteur", 11], ["PER-002145", "auteur", 2]], "heurist:1519:73:42722": [["PER-000091", "auteur", 3], ["PER-000099", "collaborateur", 7], ["PER-000642", "collaborateur", 5], ["PER-001041", "collaborateur", 6], ["PER-001268", "auteur", 2], ["PER-002054", "auteur", 1], ["PER-000326", "collaborateur", 2], ["PER-000847", "collaborateur", 3], ["PER-000267", "collaborateur", 4], ["PER-002125", "auteur", 4]], "heurist:1519:73:43364": [["PER-000132", "auteur", 9], ["PER-000710", "auteur", 1], ["PER-001432", "collaborateur", 4], ["PER-001961", "auteur", 3], ["PER-001992", "auteur", 7], ["PER-002075", "auteur", 4], ["PER-002143", "auteur", 2]]};
  for(const [aid,expected] of Object.entries(order40)){
    assert.deepEqual(norm35(realArticles.contributions.filter(x=>x.article_id===aid).map(x=>[x.person_id,x.role,x.position_in_role])),norm35(expected),aid);
  }
  assert.ok(realArticles.articles.find(x=>x.id==='heurist:1519:73:42903').title.startsWith('La ferme à enclos'));
  assert.match(collectText(levequeCard(lot40.find(x=>x.name==='Agnès De Lil').id)),/La ferme à enclos/);
  console.log('OK : interface réelle '            +realPeople.totals.authorities+' PER / '+displayContributions+
              ' contributions, lots Heurist conservés, HIST08.28/29/30/31/32/33/34/35/36/37/38/39/40 et références sans URL');

})().catch(err=>{console.error(err);process.exitCode=1;});
