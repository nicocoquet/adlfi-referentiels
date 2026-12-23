/* HIST08 — synthèses publiques ; les preuves et actes restent dans le corpus documentaire. */
(() => {
  'use strict';
  const need=(c,m)=>{if(!c)throw Error(m);};
  const str=v=>typeof v==='string'&&v.trim().length>0;
  const year=v=>Number.isInteger(v)&&v>=1994&&v<=2026;
  const fields=(v,ks)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).sort().join('|')===ks.slice().sort().join('|');
  const roles={membre_elu:'Membre élu du CNRA',membre_nomme:'Membre nommé du CNRA',membre_de_droit:'Membre de droit du CNRA'};
  const directions={'CNRA-VP':['ORG-0771','Vice-présidence du CNRA'],'INRAP-PRES':['ORG-0008','Présidence de l’Inrap'],'CNRA-PRES':['ORG-0771','Ministre de la Culture, présidence du CNRA']};
  const instances={pleniere:null,commission_operations_sous_marines:'Commission des opérations sous-marines',delegation_permanente:'Délégation permanente',commission_fouilles_sous_marines:'Commission des fouilles sous-marines',commission_archeologie_outre_mer:'Commission pour l’archéologie d’outre-mer'};
  const make=(tag,cls,value)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(value!==undefined)e.textContent=value;return e;};
  const common=['id','person_id','institution_id','annee_debut_tri','libelle','nature','fonction_code'];
  function attach(payload,people,orgs){
    need(fields(payload,['schema_version','dataset','publication_status','scope_note','totals','lignes'])&&['0.1.0','0.2.0'].includes(payload.schema_version)&&payload.dataset==='adlfi-referentiels/personnes-fonctions-complementaires'&&payload.publication_status==='PUBLIC_PILOT'&&str(payload.scope_note)&&Array.isArray(payload.lignes),'Catalogue HIST08 public attendu');
    const persons=new Set(people.map(x=>x.id)),institutions=new Set(orgs.authorities.map(x=>x.id)),ids=new Set(),keys=new Set(),byPerson=new Map();
    const totals={lignes:0,autorites:0,directions:0,compositions:0};
    for(const r of payload.lignes){
      need(r&&/^SYN-HIST08-[0-9a-f]{20}$/.test(r.id)&&!ids.has(r.id)&&persons.has(r.person_id)&&institutions.has(r.institution_id)&&year(r.annee_debut_tri)&&str(r.libelle),'Synthèse invalide ou orpheline');
      let label,key;
      if(r.nature==='synthese_direction'){
        need(fields(r,[...common,'annee_debut','annee_fin'])&&Object.hasOwn(directions,r.fonction_code)&&(payload.schema_version==='0.2.0'||r.fonction_code!=='CNRA-PRES')&&directions[r.fonction_code][0]===r.institution_id&&year(r.annee_debut)&&r.annee_debut_tri===r.annee_debut&&(r.annee_fin===null||year(r.annee_fin)&&r.annee_fin>=r.annee_debut),'Séquence direction invalide');
        label=directions[r.fonction_code][1]+' ('+(r.annee_fin===null?'depuis '+r.annee_debut:r.annee_debut+'–'+r.annee_fin)+')';
        totals.directions++;
      }else{
        need(r.nature==='mentions_composition'&&fields(r,[...common,'instance','ressort','annees_attestees','mandatures_collectives'])&&r.institution_id==='ORG-0771'&&Object.hasOwn(roles,r.fonction_code)&&Object.hasOwn(instances,r.instance)&&(payload.schema_version==='0.2.0'||['pleniere','commission_operations_sous_marines'].includes(r.instance))&&(r.ressort===null||str(r.ressort)),'Mention composition invalide');
        const ys=r.annees_attestees,ts=r.mandatures_collectives;
        need(Array.isArray(ys)&&ys.every(year)&&ys.every((v,i)=>!i||ys[i-1]<v)&&Array.isArray(ts)&&ts.length<=1&&ts.every(t=>t==='2025-2029')&&ys.length+ts.length>0,'Périodes de composition invalides');
        const periods=[...ys.map(y=>({start:y,label:String(y)})),...ts.map(t=>({start:2025,label:'mandature '+t.replace('-','–')}))].sort((a,b)=>a.start-b.start);
        need(r.annee_debut_tri===periods[0].start,'Clé de tri incohérente');
        const role=payload.schema_version==='0.2.0'&&r.instance==='commission_operations_sous_marines'&&r.fonction_code==='membre_nomme'?['Membre nommé de la Commission des opérations sous-marines du CNRA']: [roles[r.fonction_code],instances[r.instance]];
        label=[...role,r.ressort].filter(Boolean).join(' · ')+' ('+periods.map(p=>p.label).join(', ')+')';
        totals.compositions++;
      }
      key=JSON.stringify([r.person_id,r.institution_id,r.nature,r.fonction_code,r.instance??null,r.ressort??null]);
      need(!keys.has(key)&&r.libelle===label,'Libellé ou regroupement incohérent');
      keys.add(key);ids.add(r.id);totals.lignes++;
      if(!byPerson.has(r.person_id))byPerson.set(r.person_id,[]);
      byPerson.get(r.person_id).push(r);
    }
    totals.autorites=byPerson.size;
    need(fields(payload.totals,Object.keys(totals))&&Object.entries(totals).every(([k,n])=>payload.totals[k]===n),'Effectifs HIST08 incohérents');
    return {byPerson,totals};
  }
  const count=rows=>rows?.length||0;
  const searchable=rows=>(rows||[]).flatMap(r=>[r.libelle,r.institution_id]);
  function summaryLines(legacy,rows){
    const lines=[], groups=new Map();
    for(const a of legacy){
      const role=['director_explicit','director_listed'].includes(a.function_code)?'director':a.function_code;
      const key=JSON.stringify([role,a.series,a.source_scope.trim(),a.institution_id??null,a.territory_id??null]);
      if(!groups.has(key))groups.set(key,[]);groups.get(key).push(a);
    }
    for(const g of groups.values())for(const label of globalThis.AdlfiEditorial.condensedInstitutional(g))lines.push({start:Math.min(...g.map(x=>x.source.publication_year)),label});
    for(const r of rows||[])lines.push({start:r.annee_debut_tri,label:r.libelle});
    return lines.sort((a,b)=>b.start-a.start||a.label.localeCompare(b.label,'fr'));
  }
  function render(card,legacy,rows){
    const lines=summaryLines(legacy,rows);if(!lines.length)return;
    const section=make('details','per-doc-section');section.appendChild(make('summary','per-doc-summary','Fonctions institutionnelles'));
    const list=make('ul','per-doc-list per-doc-list--functions');
    for(const {label} of lines){const li=make('li','per-doc-item');li.appendChild(make('span','per-doc-title',label));list.appendChild(li);}
    section.appendChild(list);card.appendChild(section);
  }
  globalThis.AdlfiHist08={attach,count,searchable,summaryLines,render};
})();
