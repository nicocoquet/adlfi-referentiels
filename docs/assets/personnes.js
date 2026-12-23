(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const norm = x => String(x ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const create = (tag, cls, value) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const allowUrl = (raw, origin) => {
    try {const u = new URL(raw); return u.protocol === 'https:' && u.hostname === origin ? u.href : null;}
    catch {return null;}
  };
  const addLink = (parent, label, url, origin) => {
    const safe = allowUrl(url, origin);
    const child = create(safe ? 'a' : 'span', '', label);
    if (safe) {child.href = safe;child.target='_blank';child.rel='noopener noreferrer';}
    parent.appendChild(child);
  };
  let data;
  let articleWorks=[];
  let adlfiNoticeMetadata=new Map();
  let functionWorks=[];
  const hist=globalThis.AdlfiHist08;
  let histByPerson=new Map();
  const editorial=globalThis.AdlfiEditorial;
  let editorialByPerson=new Map();
  const institutionalRelations=globalThis.AdlfiRelations;
  let relationsByPerson=new Map();
  const functionLabels={
    director_explicit:'Directeur',director_listed:'Directeur (annuaire)',
    acting_director:'Chargé des fonctions de directeur',deputy_director:'Adjoint au directeur',
    honorary_director:'Directeur honoraire',director_unqualified:'Directeur (qualification non précisée)',
    delegated_powers:'Délégation de pouvoirs',conservator:'Conservateur',
    assistant:'Assistant',named_contact_unqualified:'Mention nominative (fonction non précisée)'
  };
  const safeSourceUrl=raw=>{
    try {const u=new URL(raw);return u.protocol==='https:' && u.hostname && !u.username && !u.password ? u.href : null;}
    catch{return null;}
  };
  const nonblank=x=>typeof x==='string' && !!x.trim();
  const attachPublishedFunctions=payload=>{
    if(!['0.6.0','0.7.0','0.8.0'].includes(data.schema_version) || !payload || payload.publication_status!=='PUBLIC_PILOT' ||
       payload.dataset!=='adlfi-referentiels/personnes-fonctions' || payload.schema_version!=='0.1.0' ||
       !Array.isArray(payload.sources) || !Array.isArray(payload.attestations))throw Error('Catalogue fonctionnel non publiable');
    const sources=new Map(), people=new Set(data.authorities.map(p=>p.id)), keys=new Set(), linked=new Set(), works=[];
    for(const source of payload.sources){
      if(!nonblank(source.id) || sources.has(source.id) || !nonblank(source.citation) ||
         !safeSourceUrl(source.url) || !Number.isInteger(source.publication_year) ||
         source.publication_year<1 || source.publication_year>9999)throw Error('Source fonctionnelle invalide');
      sources.set(source.id,source);
    }
    for(const a of payload.attestations){
      const source=sources.get(a.source_id);
      if(!source || !people.has(a.person_id) || keys.has(a.id) ||
         !/^(TERR|NAT)-CA09-A-[0-9]{4}$/.test(a.id) || a.validation!=='validated' ||
         !Object.prototype.hasOwnProperty.call(functionLabels,a.function_code) ||
         ![a.page,a.source_name,a.source_scope].every(nonblank) ||
         !['P','H','national',null].includes(a.series))throw Error('Attestation non publiable');
      keys.add(a.id);linked.add(a.person_id);works.push({...a,source});
    }
    if(!payload.totals || payload.totals.sources!==sources.size ||
       payload.totals.attestations!==works.length || payload.totals.authorities!==linked.size)
      throw Error('Effectifs fonctionnels incohérents');
    functionWorks=works;
  };
  const formatCount=n=>new Intl.NumberFormat('fr-FR').format(n);
  let iconManifest={};
  // MEDIA01 — index indépendant du catalogue des autorités.
  let portraitManifest={};
  // Dimension carrée égale à la hauteur du bloc identité, lorsque la largeur le permet.
  const portraitSizer=typeof ResizeObserver==='function' ? new ResizeObserver(entries=>{
    requestAnimationFrame(()=>{
      for(const {target:body} of entries){
        const identity=body.parentElement;
        if(!identity?.isConnected)continue;
        const limit=Math.min(160,Math.floor(identity.clientWidth*0.40));
        const size=Math.max(1,Math.min(limit,Math.ceil(body.getBoundingClientRect().height)));
        if(identity.style.getPropertyValue('--per-portrait-size')!==size+'px')
          identity.style.setProperty('--per-portrait-size',size+'px');
      }
    });
  }) : null;
  const attachPortrait=(card,head,variant,logos,person)=>{
    const entry=Object.prototype.hasOwnProperty.call(portraitManifest,person.id)?portraitManifest[person.id]:null;
    if(!entry || !/^PER-\d{6}$/.test(person.id))return;
    const identity=create('div','per-portrait-identity');
    const body=create('div','per-portrait-body');
    const figure=create('div','per-portrait');
    const img=create('img','per-portrait-image');
    img.alt='Portrait de '+person.name;img.width=320;img.height=320;img.loading='lazy';img.decoding='async';
    const button=create('button','per-portrait-info','i');button.type='button';
    button.setAttribute('aria-label','Crédits du portrait de '+person.name);
    const panel=create('div','per-portrait-credit');panel.id='credit-'+person.id;panel.hidden=true;
    button.setAttribute('aria-controls',panel.id);button.setAttribute('aria-expanded','false');
    panel.appendChild(create('strong','','Crédits photographiques'));
    for(const [label,value] of [['Auteur',entry.artist],['Attribution',entry.attribution],['Provenance',entry.credit],['Licence',entry.license],['Adaptation',entry.changes]]){
      if(value)panel.appendChild(create('div','',label+' : '+value));
    }
    for(const [label,url] of [['Notice originale',entry.source],['Texte de la licence',entry.license_url]]){
      const safe=safeSourceUrl(url);if(!safe)continue;
      const link=create('a','',label);link.href=safe;link.target='_blank';link.rel='noopener noreferrer';panel.appendChild(link);
    }
    let pinned=false;
    const show=()=>{panel.hidden=false;button.setAttribute('aria-expanded','true');};
    const hide=()=>{panel.hidden=true;button.setAttribute('aria-expanded','false');pinned=false;};
    button.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')show();});
    figure.addEventListener('pointerleave',()=>{if(!pinned&&!figure.contains(document.activeElement))hide();});
    button.addEventListener('focus',show);
    button.addEventListener('click',()=>{if(pinned)hide();else{pinned=true;show();}});
    figure.addEventListener('focusout',e=>{if(!figure.contains(e.relatedTarget))hide();});
    figure.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();button.focus();hide();}});
    figure.append(img,button,panel);identity.append(figure,body);card.insertBefore(identity,head);
    body.appendChild(head);if(variant)body.appendChild(variant);body.appendChild(logos);
    portraitSizer?.observe(body);
    img.addEventListener('error',()=>{portraitSizer?.unobserve(body);card.insertBefore(head,identity);if(variant)card.insertBefore(variant,identity);card.insertBefore(logos,identity);identity.remove();},{once:true});
    img.src='../assets/personnes/'+person.id+'.jpg';
  };
  document.addEventListener('pointerdown',e=>{
    for(const panel of document.querySelectorAll('.per-portrait-credit:not([hidden])')){
      const figure=panel.closest('.per-portrait');if(figure&&!figure.contains(e.target)){
        const button=figure.querySelector('button');panel.hidden=true;button.setAttribute('aria-expanded','false');
        figure.dispatchEvent(new Event('focusout'));
      }
    }
  });

  // Le catalogue AdlFI reste indépendant des éventuelles contributions aux articles.
  const allContributions = () => data.contributions.concat(articleWorks);
  const allowArticleUrl = raw => {
    try {
      const hostname = new URL(raw).hostname;
      return ['journals.openedition.org','www.persee.fr'].includes(hostname) ? allowUrl(raw, hostname) : null;
    } catch {return null;}
  };
  // Chargement interdit pour les projections non visées (CANDIDAT_NON_VALIDE).
  const attachPublishedArticles = payload => {
    if (!payload || payload.publication_status!=='PUBLIC_PILOT' ||
        payload.dataset!=='adlfi-referentiels/personnes-articles' ||
        payload.schema_version!=='0.1.0' || !Array.isArray(payload.articles) ||
        !Array.isArray(payload.contributions)) throw Error('Catalogue complémentaire non publiable');
    const articles=new Map();
    for(const a of payload.articles){
      if(!['gallia','gallia_prehistoire'].includes(a.journal) || articles.has(a.id) ||
         typeof a.title!=='string' || !a.title.trim()) throw Error('Article complémentaire invalide');
      articles.set(a.id,a);
    }
    const people=new Set(data.authorities.map(p=>p.id));
    const pairs=new Set(), works=[], linkedPeople=new Set();
    for(const c of payload.contributions){
      const article=articles.get(c.article_id);
      if(!article || !people.has(c.person_id) || !['auteur','collaborateur'].includes(c.role))
        throw Error('Contribution complémentaire non publiable');
      const pair=[c.article_id,c.person_id,c.role].join('|');
      if(pairs.has(pair)) throw Error('Contribution complémentaire répétée');
      pairs.add(pair);linkedPeople.add(c.person_id);
      works.push({
        person_id:c.person_id, journal:article.journal,
        handle:c.article_id, normalized_roles:[c.role],
        notice:{title:article.title,url:article.url},
        bibliography:{volume:article.volume,year:article.year,
                      first_page:article.first_page,last_page:article.last_page}
      });
    }
    if(!payload.totals || payload.totals.articles!==articles.size ||
       payload.totals.contributions!==works.length ||
       payload.totals.authorities!==linkedPeople.size ||
       new Set(works.map(c=>c.handle)).size!==articles.size)
      throw Error('Effectifs bibliographiques incohérents');
    articleWorks=works;
    // Autoriser la publication progressive d'une revue sans activer l'autre.
    const availableJournals=new Set(works.map(c=>c.journal));
    for(const item of data.role_taxonomy){
      if(availableJournals.has(item.journal)) item.data_status='present';
    }
    for(const item of data.publication_sections){
      if(availableJournals.has(item.journal)) item.data_status='present';
    }
  };
  const iconDefinitions=[
    {key:'idref',name:'IdRef',glyph:'ID',origin:'www.idref.fr',pattern:/^[0-9]{8}[0-9X]$/,url:v=>'https://www.idref.fr/'+v},
    {key:'bnf',name:'BnF',glyph:'BnF',origin:'data.bnf.fr',pattern:/^cb[0-9]{8}[0-9a-z]$/,url:v=>'https://data.bnf.fr/ark:/12148/'+v},
    {key:'orcid',name:'ORCID',glyph:'ORC',origin:'orcid.org',pattern:/^[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9X]{4}$/,url:v=>'https://orcid.org/'+v},
    {key:'idhal',name:'HAL',glyph:'HAL',origin:'cv.hal.science',pattern:/^[A-Za-z0-9_-]+$/,url:v=>'https://cv.hal.science/'+encodeURIComponent(v)},
    {key:'persee',name:'Persée',glyph:'P',origin:'www.persee.fr',pattern:/^[0-9]+$/,url:v=>'https://www.persee.fr/authority/'+v},
    {key:'openedition',name:'OpenEdition',glyph:'OE',origin:'authors.openedition.org',pattern:/^[1-9][0-9]*$/,url:v=>'https://authors.openedition.org/'+v},
    {key:'wikidata',name:'Wikidata',glyph:'W',origin:'www.wikidata.org',pattern:/^Q[1-9][0-9]*$/,url:v=>'https://www.wikidata.org/wiki/'+v}
  ];
  // La forme IdRef inversée fournit une clef de tri patronymique explicite.
  // Secours : patronyme déclaré, puis nom affiché ; tie-break PER stable.
  const familySortKey = person => {
    const idref=String(person.name_idref || '');
    return person.family_name || (idref.includes(',') ? idref.split(',')[0].trim() : person.name);
  };
  const surnameCollator = new Intl.Collator('fr', {sensitivity:'base', numeric:true});
  const surnameOrder = (a,b) =>
    surnameCollator.compare(familySortKey(a),familySortKey(b)) ||
    surnameCollator.compare(a.name,b.name) || a.id.localeCompare(b.id);
  const state = {q:'', selected:new Set(), expanded:new Set(['adlfi']), includeInstitutional:false,includeEditorial:false};
  // Une revue constitue l'union de ses rôles. Les différents filtres sont unis (OU).
  const key = (journal, role='') => journal + ':' + role;
  const isParentSelected = group => state.selected.has(key(group.journal)) || group.roles.every(r => state.selected.has(key(group.journal,r.code)));
  const checkedRole = (group, role) => state.selected.has(key(group.journal)) || state.selected.has(key(group.journal,role.code));
  const matchesSelection = c => !state.selected.size || state.selected.has(key(c.journal)) || c.normalized_roles.some(r => state.selected.has(key(c.journal,r)));
  const labelFor = c => {
    const group = data.role_taxonomy.find(x => x.journal === c.journal);
    if (!group) return c.journal;
    return group.label + ' · ' + c.normalized_roles.map(r => group.roles.find(x => x.code === r)?.label || r).join(', ');
  };
  function changeParent(group, checked) {
    for (const role of group.roles) state.selected.delete(key(group.journal,role.code));
    if (checked) state.selected.add(key(group.journal));
    else state.selected.delete(key(group.journal));
    renderFacets();render();
  }
  function changeChild(group, role, checked) {
    // En décochant un rôle d'une revue entière, conserver l'autre rôle sélectionné.
    if (state.selected.has(key(group.journal))) {
      state.selected.delete(key(group.journal));
      for (const sibling of group.roles) state.selected.add(key(group.journal,sibling.code));
    }
    const id=key(group.journal,role.code);
    if (checked) state.selected.add(id);
    else state.selected.delete(id);
    if (group.roles.every(x=>state.selected.has(key(group.journal,x.code)))) {
      for (const x of group.roles) state.selected.delete(key(group.journal,x.code));
      state.selected.add(key(group.journal));
    }
    renderFacets();render();
  }
  function renderFacets() {
    const root=$('#per-role-facets');root.replaceChildren();
    for (const group of data.role_taxonomy) {
      const block=create('div','per-role-group');
      const header=create('div','per-role-heading');
      const disclosure=create('button','per-role-expand',state.expanded.has(group.journal)?'▾':'▸');
      disclosure.type='button';
      disclosure.setAttribute('aria-label',(state.expanded.has(group.journal)?'Masquer':'Afficher')+' les rôles de '+group.label);
      disclosure.setAttribute('aria-expanded',String(state.expanded.has(group.journal)));
      const childId='per-roles-'+group.journal;
      disclosure.setAttribute('aria-controls',childId);
      disclosure.addEventListener('click',()=>{
        if (state.expanded.has(group.journal))state.expanded.delete(group.journal);
        else state.expanded.add(group.journal);
        renderFacets();
      });
      header.appendChild(disclosure);
      const journalLabel=create('label','per-role-journal-label');
      const parentInput=document.createElement('input');
      parentInput.type='checkbox';parentInput.value=key(group.journal);
      parentInput.dataset.journal=group.journal;
      parentInput.checked=isParentSelected(group);
      parentInput.indeterminate=!parentInput.checked && group.roles.some(role=>checkedRole(group,role));
      parentInput.addEventListener('change',()=>changeParent(group,parentInput.checked));
      journalLabel.appendChild(parentInput);
      journalLabel.appendChild(create('span','per-role-journal-name',group.label));
      header.appendChild(journalLabel);
      const total=allContributions().filter(c=>c.journal===group.journal).length;
      const info=create('span','per-role-status',group.data_status==='present'?`${total} contribution${total>1?'s':''}`:'Données à intégrer');
      header.appendChild(info);
      block.appendChild(header);
      const options=create('div','per-role-options');
      options.id=childId;options.hidden=!state.expanded.has(group.journal);
      for (const role of group.roles) {
        const label=create('label','per-role-option'+(group.data_status==='present'?'':' per-role-option--pending'));
        const input=document.createElement('input');input.type='checkbox';
        input.value=key(group.journal,role.code);input.dataset.role=role.code;input.dataset.journal=group.journal;
        input.disabled=group.data_status!=='present';input.checked=checkedRole(group,role);
        input.addEventListener('change',()=>changeChild(group,role,input.checked));
        label.appendChild(input);label.appendChild(create('span','',role.label));
        if (group.data_status==='present') {
          const count=allContributions().filter(c=>c.journal===group.journal&&c.normalized_roles.includes(role.code)).length;
          label.appendChild(create('span','per-role-count',`${count} contribution${count>1?'s':''}`));
        }
        options.appendChild(label);
      }
      block.appendChild(options);root.appendChild(block);
    }
    updateRoleSummary();
  }
  function updateRoleSummary() {
    const summary=$('#per-role-summary-text');
    if(!summary || !data)return;
    const selected=[];
    for(const group of data.role_taxonomy){
      if(isParentSelected(group))selected.push(group.label);
      else for(const role of group.roles){
        if(state.selected.has(key(group.journal,role.code)))selected.push(group.label+' · '+role.label);
      }
    }
    summary.textContent=selected.length===0?'Tous les rôles':selected.length===1?selected[0]:`${selected.length} filtres sélectionnés`;
    $('#per-role-menu').classList.toggle('per-role-menu--active',selected.length>0);
  }
  const appendIdentifier = (root, identifier, person) => {
    const raw=person.identifiers[identifier.key];
    if (!raw || !identifier.pattern.test(raw)) return;
    const url=identifier.url(raw);
    const safe=allowUrl(url,identifier.origin);
    if(!safe)return;
    const a=create('a','per-logo per-logo--'+identifier.key);
    a.href=safe;a.target='_blank';a.rel='noopener noreferrer';
    const tooltip=identifier.name+' · '+raw+(identifier.key==='orcid'?' (alignement documentaire non authentifié)':'');
    a.title=tooltip;
    a.dataset.tooltip=tooltip;
    a.setAttribute('aria-label','Consulter '+identifier.name+' '+raw+' (nouvel onglet)');
    const label=create('span','per-logo-fallback',identifier.glyph);
    a.appendChild(label);
    const imgPath=iconManifest[identifier.key];
    if(typeof imgPath==='string' && /^[a-z0-9-]+\.(?:png|webp)$/.test(imgPath)){
      const img=create('img','per-logo-image');
      img.src='../assets/personnes-identifiants/'+imgPath;img.alt='';img.width=32;img.height=32;img.decoding='async';
      img.addEventListener('load',()=>a.classList.add('per-logo--image-loaded'));
      img.addEventListener('error',()=>img.remove());
      a.appendChild(img);
    }
    root.appendChild(a);
  };
  // Index indépendant : rapprochement exact Handle/URL et couverture intégrale.
  const attachAdlfiChronologie=payload=>{
    if(!payload || payload.dataset!=='adlfi-referentiels/personnes-chronologie-adlfi' ||
       payload.schema_version!=='0.2.0' || payload.publication_status!=='PUBLIC_PILOT' ||
       payload.source?.field!=='sous_titre_oai' || !/^[0-9a-f]{64}$/.test(payload.source?.sha256||'') ||
       payload.publication_source?.field!=='date_publication' || !/^[0-9a-f]{64}$/.test(payload.publication_source?.sha256||'') ||
       !Array.isArray(payload.notices))throw Error('Chronologie AdlFI non publiable');
    const notices=new Map();
    for(const c of data.contributions){
      const url=c.notice?.url;
      if(notices.has(c.handle)&&notices.get(c.handle)!==url)throw Error('Handle non univoque');
      notices.set(c.handle,url);
    }
    const metadata=new Map(),urls=new Set();
    let dated=0;
    for(const row of payload.notices){
      if(metadata.has(row.handle)||urls.has(row.url)||!notices.has(row.handle)||notices.get(row.handle)!==row.url||
         !Number.isInteger(row.publication_year)||row.publication_year<1991||row.publication_year>2026||
         typeof row.subtitle!=='string')throw Error('Métadonnées AdlFI non qualifiées');
      const match=row.subtitle.match(/\(([0-9]{4})(?:[-–,]\s*([0-9]{4}))?\)\s*$/);
      if(row.subtitle && !match)throw Error('Sous-titre sans date de terrain qualifiée');
      const first=match?Number(match[1]):null;
      const last=match?Number(match[2]||match[1]):null;
      if(row.operation_year!==last || (last!==null&&(first<1991||last>2026||first>last)))throw Error('Date de terrain non qualifiée');
      if(last!==null)dated++;
      metadata.set(row.handle,row);urls.add(row.url);
    }
    if(metadata.size!==notices.size||payload.totals?.notices!==metadata.size||
       payload.totals?.operation_dated!==dated||payload.totals?.operation_undated!==metadata.size-dated)throw Error('Chronologie AdlFI incomplète');
    adlfiNoticeMetadata=metadata;
  };
  const chronologyYear=(row,journal)=>{
    const y=journal==='adlfi'?adlfiNoticeMetadata.get(row.handle)?.operation_year:row.bibliography?.year;
    return Number.isInteger(y)&&y>0?y:null;
  };
  const decorateJournal = (node, section) => {
    const segments={adlfi:['Consulter les notices ','AdlFI',''],gallia:['Consulter les articles dans ','Gallia',''],gallia_prehistoire:['Consulter les articles dans ','Gallia Préhistoire','']}[section.journal];
    if(!segments){node.appendChild(document.createTextNode(section.label));return;}
    node.appendChild(document.createTextNode(segments[0]));
    node.appendChild(create('em','',segments[1]));
    node.appendChild(document.createTextNode(segments[2]));
  };
  const renderPublicationSection = (root, section, works) => {
    const records=works.filter(x=>x.journal===section.journal);
    const byDoc=new Map();
    for(const c of records){
      const docKey=c.notice?.url || c.handle;
      if(!byDoc.has(docKey))byDoc.set(docKey,{notice:c.notice,roles:new Set(),handle:c.handle,bibliography:c.bibliography});
      for(const r of c.normalized_roles||[])byDoc.get(docKey).roles.add(r);
    }
    const count=byDoc.size;
    // Aucun document lié : aucune section, quel que soit le statut de la revue.
    if(count===0)return;
    if(section.data_status!=='present' && !count){
      const inactive=create('div','per-doc-section per-doc-section--pending');
      const p=create('div','per-doc-pending');
      const label=create('span','per-doc-pending-label');decorateJournal(label,section);p.appendChild(label);
      p.appendChild(create('span','per-doc-soon','À venir'));
      inactive.appendChild(p);root.appendChild(inactive);return;
    }
    const details=create('details','per-doc-section');
    const summary=create('summary','per-doc-summary');decorateJournal(summary,section);
    summary.appendChild(create('span','per-doc-count',' ('+count+')'));
    details.appendChild(summary);
    const list=create('ul','per-doc-list per-doc-list--publications');
    // Tri stable ; les dates absentes restent à la fin, sans modifier les contributions.
    const ordered=[...byDoc.values()].sort((a,b)=>(chronologyYear(b,section.journal)??0)-(chronologyYear(a,section.journal)??0));
    for(const row of ordered){
      const li=create('li','per-doc-item');
      const url=section.journal==='adlfi' ? allowUrl(row.notice?.url,'journals.openedition.org') : allowArticleUrl(row.notice?.url);
      const title=row.notice?.title||'Publication sans titre';
      if(url){const a=create('a','per-doc-link',title);a.href=url;a.target='_blank';a.rel='noopener noreferrer';li.appendChild(a);}
      else li.appendChild(create('span','per-doc-title',title));
      if(section.journal==='adlfi'){
        const subtitle=adlfiNoticeMetadata.get(row.handle)?.subtitle;
        if(subtitle)li.appendChild(create('span','per-doc-subtitle',subtitle));
      }else if(row.bibliography){
        const b=row.bibliography;
        const pages=b.first_page && b.last_page ? 'p. '+b.first_page+'–'+b.last_page
          : b.first_page ? 'p. '+b.first_page : '';
        const journal=section.journal==='gallia'?'Gallia':'Gallia Préhistoire';
        // Le champ volume contient déjà le nom de la revue ; ne pas le dupliquer.
        const volume=String(b.volume||'');
        const prefix=journal+', ';
        const number=volume.startsWith(prefix)?volume.slice(prefix.length):volume===journal?'':volume;
        const parts=[number,b.year,pages].filter(Boolean);
        const reference=create('span','per-doc-biblio');
        reference.appendChild(document.createTextNode('dans '));
        reference.appendChild(create('em','',journal));
        if(parts.length)reference.appendChild(document.createTextNode(', '+parts.join(', ')));
        li.appendChild(reference);
      }
      list.appendChild(li);
    }
    details.appendChild(list);root.appendChild(details);
  };
  // Synthèse des attestations, pas une reconstruction des mandats.
  // Les années sont celles des sources ; aucune plage ni continuité n'est inférée.
  const summaryRole=code=>code==='director_listed'||code==='director_explicit'?'director':code;
  const summaryLabel=(role,series,scope)=>{
    const label=role==='director'?'Directeur':functionLabels[role];
    const specialty={P:'préhistoriques',H:'historiques'}[series];
    if(!specialty)return label+' · '+scope;
    if(/^\d+$/.test(scope)){
      const ordinal=scope+(scope==='1'?'ʳᵉ':'ᵉ');
      return label+' de la '+ordinal+' circonscription '+(series==='P'?'préhistorique':'historique');
    }
    return label+' · Antiquités '+specialty+' · '+scope;
  };
  const renderFunctionSummary=(card,functions)=>{
    const groups=new Map();
    for(const a of functions){
      if(a.function_code==='named_contact_unqualified')continue;
      const role=summaryRole(a.function_code);
      // Pas de rapprochement lexical entre ressorts différents, ni entre séries P/H.
      // Les cibles éventuelles sont aussi conservées dans la clef de regroupement.
      const scope=a.source_scope.trim();
      const key=JSON.stringify([role,a.series,scope,a.institution_id??null,a.territory_id??null]);
      if(!groups.has(key))groups.set(key,{label:summaryLabel(role,a.series,scope),years:new Set()});
      groups.get(key).years.add(a.source.publication_year);
    }
    if(!groups.size)return;
    const entries=[...groups.values()].map(g=>({...g,years:[...g.years].sort((a,b)=>a-b)}))
      .sort((a,b)=>a.years[0]-b.years[0] || a.label.localeCompare(b.label,'fr'));
    const zone=create('div','per-function-summary');
    zone.setAttribute('aria-label','Résumé des fonctions institutionnelles attestées');
    for(const g of entries){
      const line=create('div','per-function-summary-line');
      line.appendChild(create('span','per-function-summary-label',g.label));
      const years=create('span','per-function-summary-years',' (publ. '+g.years.join(', ')+')');
      years.title='Années de publication des sources, non bornes de mandat';
      line.appendChild(years);zone.appendChild(line);
    }
    card.appendChild(zone);
  };
  const renderFunctions=(card, functions)=>{
    if(!functions.length)return;
    const details=create('details','per-doc-section');
    const summary=create('summary','per-doc-summary','Fonctions institutionnelles attestées');
    summary.appendChild(create('span','per-doc-count',' ('+functions.length+')'));
    details.appendChild(summary);
    const list=create('ul','per-doc-list');
    for(const a of [...functions].sort((x,y)=>x.source.publication_year-y.source.publication_year || x.id.localeCompare(y.id))){
      const li=create('li','per-doc-item');
      li.appendChild(create('span','per-doc-title',functionLabels[a.function_code]+' · '+a.source_scope));
      const series={P:'Antiquités préhistoriques',H:'Antiquités historiques',national:'Service national'}[a.series];
      li.appendChild(create('span','per-doc-biblio',[series,'Publication : '+a.source.publication_year].filter(Boolean).join(' · ')));
      const source=create('a','per-doc-link',a.source.citation+' · p. '+a.page);
      source.href=safeSourceUrl(a.source.url);source.target='_blank';source.rel='noopener noreferrer';
      li.appendChild(source);
      li.appendChild(create('span','per-doc-role','Forme attestée : '+a.source_name));
      list.appendChild(li);
    }
    details.appendChild(list);
    details.appendChild(create('p','per-note','États documentaires, non bornes de mandat. Les sources peuvent reproduire un même état.'));
    card.appendChild(details);
  };
  const renderFunctionControls=()=>{
    const zone=$('#per-function-field'), toggle=$('#per-functions-only');
    if(zone)zone.hidden=!(functionWorks.length||histByPerson.size);
    if(toggle){toggle.disabled=!(functionWorks.length||histByPerson.size);toggle.checked=state.includeInstitutional;}

  };
  const renderEditorialControls=()=>{
    const zone=$('#per-editorial-field'),toggle=$('#per-editorial-only');
    zone.hidden=!editorialByPerson.size;toggle.disabled=!editorialByPerson.size;toggle.checked=state.includeEditorial;
    
  };
  const renderIntro=()=>{
    const intro=$('#per-intro-counts');
    if(!intro)return;
    const adlfi=data.contributions;
    const text='Catalogue pilote : '+formatCount(data.authorities.length)+' autorités documentées ; '+
      formatCount(new Set(adlfi.map(c=>c.person_id)).size)+' personnes liées à '+
      formatCount(adlfi.length)+' contributions AdlFI ; '+formatCount(new Set(articleWorks.map(c=>c.handle)).size)+
      ' articles Gallia et Gallia Préhistoire liés à '+formatCount(new Set(articleWorks.map(c=>c.person_id)).size)+' personnes'+
      (functionWorks.length?' ; '+formatCount(functionWorks.length)+' attestations fonctionnelles pour '+
       formatCount(new Set(functionWorks.map(c=>c.person_id)).size)+' personnes':'')+
      '. La couverture demeure progressive et non exhaustive.';
    intro.textContent=text+(histByPerson.size?' Fonctions institutionnelles complémentaires : '+formatCount(histByPerson.size)+' personnes.':'')+(editorialByPerson.size?' Fonctions éditoriales : '+formatCount(editorialByPerson.size)+' personnes.':'');
  };
  const renderCard = (person, matchingWorks, allWorks, functions=[]) => {
    const card=create('article','per-card');
    const head=create('div','per-cardhead');
    head.appendChild(create('h2','',person.name));
    card.appendChild(head);
    const variants=(person.name_variants||[]).filter(x=>x && typeof x.value==='string' && x.value.trim() && x.source && x.kind);
    if(variants.length){
      const variantZone=create('div','per-variant-zone');
      variantZone.appendChild(create('span','per-variant-label',variants.length===1?'Autre forme : ':'Autres formes : '));
      variantZone.appendChild(create('span','per-variant-values',variants.map(v=>v.value.trim()).join(' · ')));
      head.appendChild(variantZone);
    }
    head.appendChild(create('span','per-identifier',person.id));
    const editorials=editorialByPerson.get(person.id)||[];
    const logos=create('div','per-idlogos');logos.setAttribute('aria-label','Identifiants pérennes et bases d’autorité');
    for(const descriptor of iconDefinitions)appendIdentifier(logos,descriptor,person);
    card.appendChild(logos);
    attachPortrait(card,head,null,logos,person);
    institutionalRelations.renderDetails(card,relationsByPerson.get(person.id)||[]);
    editorial.renderDetails(card,editorials);
    hist.render(card,functions,histByPerson.get(person.id));
    for(const section of data.publication_sections){renderPublicationSection(card,section,allWorks);}

    return card;
  };
  function render() {
    if(!data)return;
    portraitSizer?.disconnect();
    const container=$('#per-cards');container.replaceChildren();
    const works=allContributions();
    const filtered=works.filter(matchesSelection);
    const matchingByPerson=new Map(),allByPerson=new Map();
    for(const c of works){
      if(!allByPerson.has(c.person_id))allByPerson.set(c.person_id,[]);
      allByPerson.get(c.person_id).push(c);
    }
    for(const c of filtered){
      if(!matchingByPerson.has(c.person_id))matchingByPerson.set(c.person_id,[]);
      matchingByPerson.get(c.person_id).push(c);
    }
    const functionsByPerson=new Map();
    for(const a of functionWorks){
      if(!functionsByPerson.has(a.person_id))functionsByPerson.set(a.person_id,[]);
      functionsByPerson.get(a.person_id).push(a);
    }
    const people=data.authorities.filter(person => {
      const matching=matchingByPerson.get(person.id)||[];
      const functions=functionsByPerson.get(person.id)||[];
      const editorials=editorialByPerson.get(person.id)||[];
      if(!editorial.includePerson(matching.length,functions.length+hist.count(histByPerson.get(person.id)),editorials.length,state))return false;

      if(!state.q)return true;
      const all=allByPerson.get(person.id)||[];
      const haystack=[person.id,person.name,person.name_idref,...(person.name_variants||[]).map(v=>v.value),...Object.values(person.identifiers),...all.map(c=>c.notice.title),...functions.flatMap(a=>[functionLabels[a.function_code],a.source_scope,a.source.citation,a.source_name]),...hist.searchable(histByPerson.get(person.id)),...editorial.searchable(editorials),...institutionalRelations.searchable(relationsByPerson.get(person.id)||[])].join(' ');
      return norm(haystack).includes(norm(state.q));
    }).sort(surnameOrder);
    const visibleContributions=people.reduce((n,p)=>n+(matchingByPerson.get(p.id)||[]).length,0);
    $('#per-results').textContent=`${people.length} autorité${people.length>1?'s':''} affichée${people.length>1?'s':''} · ${visibleContributions} contribution${visibleContributions>1?'s':''} correspondant aux filtres${functionWorks.length?' · '+people.reduce((n,p)=>n+(functionsByPerson.get(p.id)||[]).length,0)+' attestations fonctionnelles':''}`;
    if(histByPerson.size)$('#per-results').textContent+=' · '+people.filter(p=>histByPerson.has(p.id)).length+' personnes avec fonctions institutionnelles complémentaires';
    if(editorialByPerson.size)$('#per-results').textContent+=' · '+people.filter(p=>editorialByPerson.has(p.id)).length+' personnes avec fonctions éditoriales';
    if(!people.length){
      const pending=data.role_taxonomy.filter(g=>g.data_status!=='present' && state.selected.has(key(g.journal)));
      container.appendChild(create('p','per-empty',pending.length && !filtered.length
        ? 'Aucune contribution importée pour '+pending.map(x=>x.label).join(' et ')+'. Les relations Heurist sont encore à intégrer.'
        : 'Aucun résultat pour ces critères.'));
      return;
    }
    for(const person of people) container.appendChild(renderCard(person,matchingByPerson.get(person.id)||[],allByPerson.get(person.id)||[],functionsByPerson.get(person.id)||[]));
  }
  $('#per-query').addEventListener('input',e=>{state.q=e.target.value.trim();render();});
  $('#per-functions-only')?.addEventListener('change',e=>{state.includeInstitutional=e.target.checked;render();});
  $('#per-editorial-only').addEventListener('change',e=>{state.includeEditorial=e.target.checked;render();});
  $('#per-reset').addEventListener('click',()=>{state.q='';state.selected.clear();state.includeInstitutional=false;state.includeEditorial=false;renderFunctionControls();renderEditorialControls();$('#per-query').value='';renderFacets();render();$('#per-query').focus();});
  document.addEventListener('pointerdown',event=>{const menu=$('#per-role-menu');if(menu.open && !menu.contains(event.target))menu.open=false;});
  document.addEventListener('keydown',event=>{if(event.key==='Escape'){$('#per-role-menu').open=false;$('#per-role-menu-trigger').focus();}});
  Promise.all([
    fetch('../data/personnes.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json();}),
    fetch('../assets/personnes-identifiants/manifest.json',{cache:'no-store'}).then(r=>r.ok?r.json():{available:{}}).catch(()=>({available:{}})),
    fetch('../data/personnes-articles.json',{cache:'no-store'})
      .then(r=>r.status===404?null:r.ok?r.json():Promise.reject(Error('HTTP '+r.status)))
      .catch(()=>null),
    fetch('../data/personnes-fonctions.json',{cache:'no-store'})
      .then(r=>r.ok?r.json():null).catch(()=>null),
    fetch('../data/personnes-fonctions-editoriales.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Catalogue éditorial absent');return r.json();}),
    fetch('../data/personnes-relations-institutionnelles.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Relations absentes');return r.json();}),
    fetch('../data/organismes.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Organismes absents');return r.json();}),
    fetch('../assets/personnes/manifest.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null),
    fetch('../data/personnes-fonctions-complementaires.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null),
    fetch('../data/personnes-chronologie-adlfi.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null)
  ]).then(([json,icons,articles,functions,editorials,relations,organismes,portraits,hist08,chronologie])=>{
    iconManifest=icons.available||{};
    if(json.publication_status!=='PUBLIC_PILOT'||json.totals.authorities!==json.authorities.length || json.totals.contributions!==json.contributions.length||!Array.isArray(json.contributions)||!Array.isArray(json.publication_sections))throw Error('Projection de recette inattendue');
    data=json;
    if(chronologie){try{attachAdlfiChronologie(chronologie);}catch{console.warn("Index chronologique AdlFI écarté ; notices conservées.");}}
    portraitManifest=portraits?.schema_version==='1.0' && portraits.available ? portraits.available : {};
    if(articles){
      try {attachPublishedArticles(articles);}
      catch {console.warn('Catalogue bibliographique complémentaire écarté ; données AdlFI conservées.');}
    }
    if(functions){
      try{attachPublishedFunctions(functions);}
      catch{console.warn('Catalogue fonctionnel écarté ; données bibliographiques conservées.');}
    }
    editorialByPerson=editorial.attach(editorials,data.authorities).byPerson;
    relationsByPerson=institutionalRelations.attach(relations,data.authorities,organismes).byPerson;
    if(hist08){try{histByPerson=hist.attach(hist08,data.authorities,organismes).byPerson;}catch{console.warn('Catalogue institutionnel complémentaire écarté ; données antérieures conservées.');}}
    renderIntro();renderFunctionControls();renderEditorialControls();renderFacets();render();
  }).catch(()=>{$('#per-results').textContent='Données indisponibles. Ouvrez ce prototype depuis un serveur HTTP local.';});
})();
