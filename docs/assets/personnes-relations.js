/* HIST07 : relations institutionnelles publiques, sans inférence. */
(() => {
  'use strict';
  const require=(v,m)=>{if(!v)throw Error(m);};
  const txt=v=>typeof v==='string'&&v.trim().length>0;
  const date=v=>v===null||typeof v==='string'&&/^\d{4}(?:-\d{2}(?:-\d{2})?)?$/.test(v);
  const make=(tag,cls,value)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(value!==undefined)e.textContent=value;return e;};
  function attach(payload,people,orgs){
    require(payload?.dataset==='adlfi-referentiels/personnes-relations-institutionnelles'&&payload.schema_version==='0.1.0'&&payload.publication_status==='PUBLIC_PILOT'&&Array.isArray(payload.relations),'Catalogue public attendu');
    const p=new Set(people.map(x=>x.id)),o=new Map(orgs.authorities.map(x=>[x.id,x])), byPerson=new Map(), ids=new Set(),pairs=new Set(),organisations=new Set();
    const totals={relations:0,employment:0,affiliation:0,authorities:0,organisations:0};
    for(const r of payload.relations){
      const a=o.get(r.organisation_id);
      require(p.has(r.person_id)&&a&&/^(ORG|SER)-\d{4}$/.test(r.organisation_id)&&txt(a.names?.preferred),'Référence orpheline');
      require(/^REL-PER-[0-9a-f]{16}$/.test(r.id)&&!ids.has(r.id)&&txt(r.label)&&r.validation_status==='editorial_reviewed','Relation invalide');
      require(['employment','affiliation'].includes(r.relation_type)&&['current','ended','unknown'].includes(r.temporal_status)&&[r.date_start,r.date_end,r.date_attestation].every(date),'Type, statut ou date invalide');
      require(!r.date_start||!r.date_end||r.date_start<=r.date_end,'Dates inversées');
      require(r.temporal_status!=='current'||(a.activity?.active!==false&&r.date_end===null),'Lien en cours incompatible');
      const key=JSON.stringify([r.person_id,r.organisation_id,r.relation_type,r.date_start,r.date_end]);require(!pairs.has(key),'Relation répétée');
      ids.add(r.id);pairs.add(key);organisations.add(r.organisation_id);totals.relations++;totals[r.relation_type]++;
      if(!byPerson.has(r.person_id))byPerson.set(r.person_id,[]);
      byPerson.get(r.person_id).push({...r,org:a});
    }
    totals.authorities=byPerson.size;totals.organisations=organisations.size;
    for(const [k,v] of Object.entries(totals))require(payload.totals?.[k]===v,'Total incohérent '+k);
    return {byPerson,totals};
  }
  const period=r=>{
    const start=r.date_start,end=r.date_end;
    if(start&&end)return start+'–'+end;
    if(r.temporal_status==='current')return start?'depuis '+start:'en cours';
    if(r.temporal_status==='ended')return end?'jusqu’en '+end:start?'début '+start+' ; terminé':'terminé';
    if(start)return 'début '+start+' ; statut non précisé';
    if(end)return 'fin '+end+' ; statut non précisé';
    return 'statut non précisé';
  };
  function renderDetails(card,rows){
    if(!rows.length)return;
    const details=make('details','per-doc-section per-relations-section');
    details.appendChild(make('summary','per-doc-summary','Affiliations connues'));
    const groups=make('div','per-relations-groups');
    for(const [type,label] of [['employment','Employeur'],['affiliation','Affiliation']]){
      const group=rows.filter(r=>r.relation_type===type);
      if(!group.length)continue;
      const zone=make('div','per-relations-group');
      zone.appendChild(make('div','per-relations-label',label+(group.length>1?'s':'')));
      const list=make('ul','per-relations-list');
      const ranks={current:0,ended:1,unknown:2};
      for(const r of [...group].sort((a,b)=>ranks[a.temporal_status]-ranks[b.temporal_status])){
        const li=make('li','per-relations-item');
        const a=make('a','per-relations-link',r.label);
        a.href='../organismes/#'+r.organisation_id;
        a.title=r.org.names.preferred+' · '+r.organisation_id;
        li.appendChild(a);li.appendChild(document.createTextNode(' ('+period(r)+')'));list.appendChild(li);
      }
      zone.appendChild(list);groups.appendChild(zone);
    }
    details.appendChild(groups);card.appendChild(details);
  }
  const searchable=rows=>rows.flatMap(r=>[r.label,r.org.names.preferred,r.org.names.acronym??'',r.organisation_id,r.relation_type==='employment'?'Employeur':'Affiliation']);
  globalThis.AdlfiRelations={attach,period,renderDetails,searchable};
})();
