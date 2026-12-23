/* HIST07 — fonctions éditoriales publiques et condensation des fonctions institutionnelles. */
(() => {
  'use strict';
  const require = (condition, message) => {if(!condition)throw Error(message);};
  const txt = v => typeof v==='string' && v.trim().length>0;
  const make = (tag, cls, value) => {const e=document.createElement(tag);if(cls)e.className=cls;if(value!==undefined)e.textContent=value;return e;};
  function attach(payload, people) {
    require(payload?.publication_status==='PUBLIC_PILOT' && payload.dataset==='adlfi-referentiels/personnes-fonctions-editoriales' && payload.schema_version==='0.1.0','Catalogue éditorial public attendu');
    require(Array.isArray(payload.attestations)&&Array.isArray(payload.mandats_direction),'Collections absentes');
    const peopleIds=new Set(people.map(p=>p.id)), ids=new Set(), pairs=new Set(), byPerson=new Map();
    const totals={attestations:0,mandats:0,autorites:0};
    for(const [key,kind] of [['attestations','attestation'],['mandats_direction','mandat']]){
      for(const row of payload[key]){
        require(txt(row.id)&&!ids.has(row.id)&&peopleIds.has(row.person_id)&&row.revue==='Gallia','Relation éditoriale invalide');
        if(kind==='attestation'){
          const year=row.millesime, pair=row.person_id+'|'+year;
          require(row.fonction==='membre_comite_redaction'&&Number.isInteger(year)&&year>=1986&&year<=2026&&typeof row.continuite==='boolean'&&(!row.continuite||year===2026)&&!pairs.has(pair),'Mention annuelle invalide');
          pairs.add(pair);totals.attestations++;
        }else{
          require(row.fonction==='direction_revue'&&Number.isInteger(row.annee_debut)&&row.annee_debut>=1943&&row.annee_debut<=2026&&(row.annee_fin===null||Number.isInteger(row.annee_fin)&&row.annee_fin>=row.annee_debut&&row.annee_fin<=2026),'Mandat invalide');totals.mandats++;
        }
        ids.add(row.id);if(!byPerson.has(row.person_id))byPerson.set(row.person_id,[]);
        byPerson.get(row.person_id).push({...row,kind});
      }
    }
    totals.autorites=byPerson.size;
    for(const [key,n] of Object.entries(totals))require(payload.totals?.[key]===n,'Compteur éditorial incohérent : '+key);
    return {byPerson,totals};
  }
  function mandatePeriod(r){return r.annee_fin===null?'depuis '+r.annee_debut:r.annee_debut+'–'+r.annee_fin;}
  function summaries(rows){return condensedEditorial(rows).map(r=>r.before+r.journal+r.after);}
  // Projection de consultation : aucune modification des attestations ou mandats.
  const ranges=years=>{
    const spans=[];
    for(const y of [...new Set(years)].sort((a,b)=>a-b)){
      const last=spans.at(-1);
      if(last && y===last[1]+1)last[1]=y;
      else spans.push([y,y]);
    }
    return spans;
  };
  const period=([a,b])=>a===b?String(a):a+'–'+b;
  function condensedEditorial(rows){
    const lines=[];
    const groups=new Map();
    for(const r of rows){
      if(!groups.has(r.revue))groups.set(r.revue,[]);
      groups.get(r.revue).push(r);
    }
    for(const [revue,records] of groups){
      const mandates=records.filter(r=>r.kind==='mandat').sort((a,b)=>a.annee_debut-b.annee_debut);
      if(mandates.length)lines.push({before:'Direction de ',journal:revue,after:' ('+mandates.map(mandatePeriod).join(', ')+')'});
      const spans=ranges(records.filter(r=>r.kind==='attestation').map(r=>r.millesime));
      // La continuité qualifie le dernier bloc attesté, sans ajouter de millésime futur.
      const continuing=records.some(r=>r.kind==='attestation'&&r.millesime===2026&&r.continuite===true);
      if(spans.length)lines.push({before:'Membre du comité de rédaction de ',journal:revue,after:' ('+spans.map((span,i)=>i===spans.length-1&&span[1]===2026&&continuing?'depuis '+span[0]:period(span)).join(', ')+')'});
    }
    return lines;
  }
  const institutionalLabels={
    director:'Direction',acting_director:'Chargé des fonctions de directeur',
    deputy_director:'Adjoint au directeur',honorary_director:'Directeur honoraire',
    director_unqualified:'Directeur (qualification non précisée)',delegated_powers:'Délégation de pouvoirs',
    conservator:'Conservateur',assistant:'Assistant',named_contact_unqualified:'Mention nominative (fonction non précisée)'
  };
  function institutionalTitle(role,series,scope){
    const label=institutionalLabels[role];
    const speciality={P:'préhistoriques',H:'historiques'}[series];
    if(speciality){
      if(/^\d+$/.test(scope)){
        const ordinal=scope+(scope==='1'?'ʳᵉ':'ᵉ');
        return label+' '+(role==='director'?'de la ':'· ')+ordinal+' circonscription des Antiquités '+speciality;
      }
      return (role==='director'?'Direction des Antiquités ':label+' · Antiquités ')+speciality+' · '+scope;
    }
    if(role==='director'&&/^Direction\b/i.test(scope))return scope;
    return label+' · '+scope;
  }
  function condensedInstitutional(rows){
    const groups=new Map();
    for(const a of rows){
      const role=['director_explicit','director_listed'].includes(a.function_code)?'director':a.function_code;
      const scope=a.source_scope.trim();
      const key=JSON.stringify([role,a.series,scope,a.institution_id??null,a.territory_id??null]);
      if(!groups.has(key))groups.set(key,{label:institutionalTitle(role,a.series,scope),years:[]});
      groups.get(key).years.push(a.source.publication_year);
    }
    return [...groups.values()].sort((a,b)=>Math.min(...a.years)-Math.min(...b.years)||a.label.localeCompare(b.label,'fr')).map(g=>g.label+' ('+ranges(g.years).map(period).join(', ')+')');
  }
  function renderCondensed(card,title,lines){
    if(!lines.length)return;
    const section=make('details','per-doc-section');
    section.appendChild(make('summary','per-doc-summary',title));
    const list=make('ul','per-doc-list per-doc-list--functions');
    for(const line of lines){
      const li=make('li','per-doc-item');
      const content=make('span','per-doc-title');
      if(typeof line==='string')content.textContent=line;
      else{content.appendChild(document.createTextNode(line.before));content.appendChild(make('em','',line.journal));content.appendChild(document.createTextNode(line.after));}
      li.appendChild(content);list.appendChild(li);
    }
    section.appendChild(list);card.appendChild(section);
  }
  function renderDetails(card,rows){renderCondensed(card,'Fonctions éditoriales',condensedEditorial(rows));}
  function renderInstitutionalDetails(card,rows){renderCondensed(card,'Fonctions institutionnelles',condensedInstitutional(rows));}
  const searchable=rows=>summaries(rows);
  // Les cases sont des options d’inclusion, non des filtres restrictifs.
  const includePerson=(matching,functions,editorials,state)=>Boolean(matching || (state.includeInstitutional && functions) || (state.includeEditorial && editorials));
  globalThis.AdlfiEditorial={includePerson,attach,summaries,renderDetails,renderInstitutionalDetails,condensedEditorial,condensedInstitutional,searchable,ranges};
})();
