// Collecteurs à exécuter dans le navigateur, un par portail, sur la page indiquée.
// Mode d'emploi : ouvrir l'URL de la source, coller tout ce fichier dans la console
// (ou l'exécuter via un outil JavaScript), puis appeler la fonction indiquée.
// Chaque collecteur télécharge un fichier JSON daté (src-<code>-AAAAMMJJ.json).
//
// SOURCES (url à ouvrir -> appel) :
//  reliefweb  https://reliefweb.int/jobs                                         -> await rwCollect()
//  uncareers  https://careers.un.org/jobopening?language=en                      -> await unCollect()
//  pam        https://wd3.myworkdaysite.com/recruiting/wfp/job_openings          -> await wdCollect('wfp','job_openings','Programme alimentaire mondial','PAM','pam')
//  hcr        https://unhcr.wd3.myworkdayjobs.com/External                       -> await wdCollect('unhcr','External','Haut-Commissariat des Nations Unies pour les réfugiés','HCR','hcr')
//  pnud etc.  https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs
//             -> await orCollect('CX_1','Programme des Nations Unies pour le développement','PNUD','pnud')
//                await orCollect('CX_2003','Fonds des Nations Unies pour la population','UNFPA','unfpa')
//                await orCollect('CX_1001','ONU Femmes','ONU Femmes','onufemmes')
//                await orCollect('CX_3001',"Organisation de l'aviation civile internationale",'OACI','oaci')
//                await orCollect('CX_5001','Organisation météorologique mondiale','OMM','omm')
//  oim        https://fa-evlj-saasfaprod1.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/jobs
//             -> await orCollect('CX_1001','Organisation internationale pour les migrations','OIM','oim')
//  unicef     https://jobs.unicef.org/jobs/search                               -> await unicefCollect()
//  fao        https://jobs.fao.org/careersection/fao_external/jobsearch.ftl?lang=en -> await taleoCollect("Organisation des Nations Unies pour l'alimentation et l'agriculture",'FAO','fao')
//  oms        https://careers.who.int/careersection/ex/jobsearch.ftl?lang=en     -> await taleoCollect('Organisation mondiale de la Santé','OMS','oms')
//  oit        https://jobs.ilo.org/search/?q=&locale=fr_FR                       -> await sfApiCollect('Organisation internationale du Travail','OIT','oit',['en_GB','fr_FR','es_ES'])
//  unesco     https://careers.unesco.org/search/?q=&locale=fr_FR                 -> await sfTableCollect("Organisation des Nations Unies pour l'éducation, la science et la culture",'UNESCO','unesco','fr_FR')
//  bid        https://careers.isdb.org/search/?q=&locale=en_US                   -> await bidCollect()
//  unops      https://careers.unops.org/careersmarketplace/SearchJobs            -> await unopsCollect()
//  bm         https://worldbankgroup.csod.com/ux/ats/careersite/1/home?c=worldbankgroup -> await bmCollect()   (attendre 3 s après le chargement)
//  bad        https://www.afdb.org/en/about-careers/current-vacancies            -> await badCollect()
//  vnu        https://app.unv.org/                                              -> await unvCollect()
//  seae       https://www.eeas.europa.eu/eeas/vacancies_en                      -> await seaeCollect()
//  expertisefrance https://expertise-france.gestmax.fr/search/list?lang=fr_FR   -> await gestmaxCollect('Expertise France','Expertise France','expertisefrance')
//  enabel     https://jobs.enabel.be/search/?q=&locale=fr_FR                    -> await sfAutoCollect('Enabel','Enabel','enabel','fr_FR')
//  cicr       https://careers.icrc.org/search/?q=&locale=fr_FR                  -> await sfAutoCollect('Comité international de la Croix-Rouge','CICR','cicr','fr_FR')
//  ua         https://jobs.au.int/search/?q=&locale=en_US                       -> await sfAutoCollect('Union africaine','UA','ua','en_US')

window.__jour = () => new Date().toISOString().slice(0, 10).replace(/-/g, '');
window.__telecharger = (obj, code) => {
  window.__resultat = obj;  // lu directement par le collecteur automatique (collecter.py)
  if (window.__sansTelechargement) return `src-${code}-${__jour()}.json`;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(obj)], {type: 'application/json'}));
  a.download = `src-${code}-${__jour()}.json`;
  document.body.appendChild(a); a.click();
  return a.download;
};
window.__pause = ms => new Promise(r => setTimeout(r, ms));

// ---------------------------------------------------------------- ReliefWeb
window.rwCollect = async () => {
  const nom = h => { try { return decodeURIComponent((new URL(h, location.origin)).searchParams.get('list') || '').replace(/ Jobs$/, ''); } catch (e) { return ''; } };
  const parse = doc => [...doc.querySelectorAll('article.rw-river-article--job')].map(a => {
    const t = a.querySelector('.rw-river-article__title a');
    const tm = c => a.querySelector('.rw-entity-meta__tag-value--' + c + ' time')?.getAttribute('datetime') || null;
    return {id: a.dataset.id, titre: t?.textContent.trim(), lien: t?.href,
      pays: [...a.querySelectorAll('.rw-entity-country-slug a')].map(x => ({court: x.textContent.trim(), nom: nom(x.getAttribute('href'))})),
      orgs: [...a.querySelectorAll('.rw-entity-meta__tag-value--source a')].map(x => ({sigle: x.textContent.trim(), nom: nom(x.getAttribute('href'))})),
      publiee: tm('posted'), limite: tm('closing-date')};
  });
  const out = []; const vus = new Set();
  for (let p = 0; p < 150; p++) {
    const l = parse(new DOMParser().parseFromString(await fetch('/jobs?page=' + p).then(r => r.text()), 'text/html'));
    if (!l.length) break;
    l.forEach(j => { if (!vus.has(j.id)) { vus.add(j.id); out.push(j); } });
    await __pause(300);
  }
  return {n: out.length, fichier: __telecharger({recupere: new Date().toISOString(), offres: out}, 'reliefweb')};
};

// ---------------------------------------------------------------- UN Careers
window.unCollect = async () => {
  const f = await fetch('/api/public/opening/jo-filter/list/en').then(r => r.json());
  const ds = (f.data || f).find(g => g.shortname === 'ds').values;
  const dsMap = {}; ds.forEach(v => { dsMap[v.name.toLowerCase()] = v.countryName; dsMap[v.code.toLowerCase()] = v.countryName; });
  const all = {};
  for (const lang of ['en', 'fr']) for (let p = 0; p < 30; p++) {
    const r = await fetch('/api/public/opening/jo/list/filteredV2/' + lang, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({filterConfig: {}, pagination: {page: p, itemPerPage: 100, sortBy: 'startDate', sortDirection: -1}})}).then(r => r.json());
    const l = r.data.list; if (!l.length) break;
    l.forEach(x => { if (!all[x.jobId] || x.language === 'FR') all[x.jobId] = {id: x.jobId, langue: x.language, titre: x.postingTitle || x.jobTitle, niveau: x.jobLevel,
      lieux: (x.dutyStation || []).map(d => d.description), debut: x.startDate, fin: x.endDate, dept: x.dept?.name, reseau: x.jn?.name, famille: x.jf?.Name, cat: x.categoryCode, type: x.recrttype?.name}; });
    if (l.length < 100) break;
  }
  const offres = Object.values(all);
  return {n: offres.length, fichier: __telecharger({recupere: new Date().toISOString(), source: 'careers.un.org', offres, dsMap}, 'uncareers')};
};

// ---------------------------------------------------------------- Workday (PAM, HCR)
window.wdCollect = async (tenant, site, org, sigle, code) => {
  const base = `/wday/cxs/${tenant}/${site}`;
  const post = (facets, offset) => fetch(base + '/jobs', {method: 'POST', headers: {'Content-Type': 'application/json', 'Accept': 'application/json', 'Accept-Language': 'fr-FR'},
    body: JSON.stringify({appliedFacets: facets, limit: 20, offset, searchText: ''})}).then(r => r.json());
  const all = async facets => { let out = [], off = 0, total = 1; while (off < total) { const j = await post(facets, off); if (off === 0) total = j.total || 0; const l = j.jobPostings || []; if (!l.length) break; out.push(...l); off += l.length; } return out; };
  const first = await post({}, 0);
  const trouve = (fs, p) => { for (const f of fs || []) { if (f.facetParameter === p) return f; const s = trouve(f.values, p); if (s) return s; } };
  const cf = trouve(first.facets, 'locationCountry') || trouve(first.facets, 'Location_Country');
  const pays = {};
  if (cf) for (const v of cf.values) (await all({[cf.facetParameter]: [v.id]})).forEach(j => { (pays[j.externalPath] ||= []).push(v.descriptor); });
  const jobs = await all({}); const out = [];
  for (let i = 0; i < jobs.length; i += 6) await Promise.all(jobs.slice(i, i + 6).map(async j => {
    let info = {}; try { info = (await fetch(base + j.externalPath, {headers: {'Accept': 'application/json', 'Accept-Language': 'fr-FR'}}).then(r => r.json())).jobPostingInfo || {}; } catch (e) {}
    out.push({id: j.bulletFields?.[0] || j.externalPath, titre: j.title, lieux: info.location ? [info.location, ...(info.additionalLocations || [])] : [j.locationsText],
      pays: pays[j.externalPath] || (info.country?.descriptor ? [info.country.descriptor] : []), debut: info.startDate || null, fin: info.endDate || null,
      type: info.timeType || '', lien: info.externalUrl || (location.origin + location.pathname.replace(/\/$/, '') + j.externalPath)});
  }));
  return {n: out.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres: out}, code)};
};

// ---------------------------------------------------------------- Oracle Recruiting (PNUD, UNFPA, ONU Femmes, OACI, OMM, OIM)
window.orCollect = async (site, org, sigle, code) => {
  const H = {headers: {Accept: 'application/json'}};
  const list = []; let off = 0, total = 1;
  while (off < total) {
    const j = await fetch(`/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber=${site},limit=100,offset=${off},sortBy=POSTING_DATES_DESC`, H).then(r => r.json());
    const it = j.items?.[0]; if (!it) break; total = it.TotalJobsCount || 0; const l = it.requisitionList || []; if (!l.length) break; list.push(...l); off += l.length;
  }
  const out = [];
  for (let i = 0; i < list.length; i += 6) await Promise.all(list.slice(i, i + 6).map(async r => {
    let d = {}; try { d = (await fetch(`/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id=%22${r.Id}%22,siteNumber=${site}`, H).then(x => x.json())).items?.[0] || {}; } catch (e) {}
    out.push({id: r.Id, titre: r.Title, lieux: [r.PrimaryLocation, ...(r.secondaryLocations || []).map(s => s.Name)].filter(Boolean),
      iso2: [r.PrimaryLocationCountry, ...(r.secondaryLocations || []).map(s => s.CountryCode)].filter(Boolean),
      debut: (d.ExternalPostedStartDate || r.PostedDate || '').slice(0, 10), fin: (d.ExternalPostedEndDate || '').slice(0, 10) || null,
      type: d.RequisitionType || '', lien: `${location.origin}/hcmUI/CandidateExperience/en/sites/${site}/job/${r.Id}`});
  }));
  return {n: out.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres: out}, code)};
};

// ---------------------------------------------------------------- UNICEF
window.unicefCollect = async () => {
  const parse = doc => [...doc.querySelectorAll('.job-search-results-card-body')].map(c => {
    const a = c.querySelector('.job-search-results-card-title a'); const g = s => c.querySelector(s)?.innerText.trim() || '';
    return {id: a?.href, titre: a?.textContent.trim(), lien: a?.href, lieux: [g('.job-component-location span')].filter(Boolean),
      categorie: g('.job-component-category span'), type: g('.job-component-employment-type span'), fin: g('.job-component-closing-at span').replace(/^Closing at:\s*/, '')};
  });
  const out = []; const vus = new Set();
  for (let p = 1; p <= 150; p++) {
    const l = parse(new DOMParser().parseFromString(await fetch('/jobs/search?page=' + p).then(r => r.text()), 'text/html'));
    if (!l.length) break;
    l.forEach(o => { if (!vus.has(o.id)) { vus.add(o.id); out.push(o); } });
    await __pause(200);
  }
  return {n: out.length, fichier: __telecharger({source: "Fonds des Nations Unies pour l'enfance", sigle: 'UNICEF', recupere: new Date().toISOString(), offres: out}, 'unicef')};
};

// ---------------------------------------------------------------- Taleo (FAO, OMS)
window.taleoCollect = async (org, sigle, code) => {
  const section = location.pathname.split('/')[2];
  const portal = document.documentElement.outerHTML.match(/portal[=:'"\s]+(\d{6,})/i)?.[1];
  const body = p => JSON.stringify({multilineEnabled: false, sortingSelection: {sortBySelectionParam: '3', ascendingSortingOrder: 'false'}, fieldData: {fields: {KEYWORD: '', LOCATION: ''}, valid: true},
    filterSelectionParam: {searchFilterSelections: []}, advancedSearchFiltersSelectionParam: {searchFilterSelections: []}, pageNo: p});
  const out = []; const vus = new Set();
  for (let p = 1; p <= 60; p++) {
    const j = await fetch(`/careersection/rest/jobboard/searchjobs?lang=en&portal=${portal}`, {method: 'POST', headers: {'Content-Type': 'application/json', 'tz': 'GMT+03:00', 'tzname': 'Asia/Riyadh'}, body: body(p)}).then(r => r.json());
    const l = j.requisitionList || []; if (!l.length) break; let ajout = 0;
    for (const r of l) { if (vus.has(r.jobId)) continue; vus.add(r.jobId); ajout++;
      let lieux = []; try { lieux = JSON.parse(r.column[r.locationsColumns?.[0] ?? 1]); } catch (e) { lieux = [r.column[1]]; }
      out.push({id: r.contestNo || r.jobId, titre: r.column[0], lieux, fin: r.column.find((c, i) => i > 1 && /\d{4}/.test(c || '')) || null,
        lien: `${location.origin}/careersection/${section}/jobdetail.ftl?job=${r.contestNo || r.jobId}&lang=en`}); }
    if (!ajout) break;
  }
  return {n: out.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres: out}, code)};
};

// ---------------------------------------------------------------- SuccessFactors avec API (OIT)
window.sfApiCollect = async (org, sigle, code, locales) => {
  const csrf = window.CSRFToken || document.documentElement.outerHTML.match(/CSRFToken\s*=\s*["']([^"']+)/)?.[1] || document.documentElement.outerHTML.match(/"X-CSRF-Token"\s*:\s*"([^"]+)"/)?.[1];
  const appel = (loc, p) => fetch('/services/recruiting/v1/jobs', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf, 'Accept': 'application/json'},
    body: JSON.stringify({locale: loc, pageNumber: p, sortBy: '', keywords: '', location: '', facetFilters: {}, brand: '', skills: [], categoryId: 0, alertId: '', rcmCandidateId: ''})}).then(r => r.json());
  const out = {};
  for (const loc of locales) for (let p = 0; p < 40; p++) {
    const l = (await appel(loc, p)).jobSearchResult || [];
    l.forEach(x => { const r = x.response; out[r.id] ||= {id: r.id, titre: r.unifiedStandardTitle, lieux: (r.jobLocationShort || []).map(s => s.trim()), debut: r.unifiedStandardStart, fin: r.unifiedStandardEnd,
      type: (r.filter3 || [])[0] || '', niveau: (r.filter4 || [])[0] || '', lien: `${location.origin}/job/${r.urlTitle}/${r.id}-${loc}`}; });
    if (l.length < 10) break;
  }
  const offres = Object.values(out);
  return {n: offres.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres}, code)};
};

// ---------------------------------------------------------------- SuccessFactors en tableau (UNESCO)
window.sfTableCollect = async (org, sigle, code, locale) => {
  const parse = doc => [...doc.querySelectorAll('tr.data-row')].map(tr => {
    const a = tr.querySelector('a.jobTitle-link'); const cell = c => tr.querySelector('.' + c)?.innerText.trim() || '';
    const txt = tr.innerText.replace(/\s+/g, ' '); const dates = txt.match(/\d{2}\/\d{2}\/\d{4}/g) || [];
    return {id: a?.getAttribute('href'), titre: a?.textContent.trim(), lien: a ? new URL(a.getAttribute('href'), location.origin).href : '',
      lieux: [cell('colLocation') || cell('jobLocation')].filter(Boolean), debut: cell('colDate') || cell('jobDate'), fin: dates[dates.length - 1] || null};
  });
  const out = [];
  for (let s = 0; s < 1000; s += 25) {
    const l = parse(new DOMParser().parseFromString(await fetch(`/search/?q=&sortColumn=referencedate&sortDirection=desc&locale=${locale}&startrow=${s}`).then(r => r.text()), 'text/html'));
    out.push(...l); if (l.length < 25) break;
  }
  return {n: out.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres: out}, code)};
};

// ---------------------------------------------------------------- Banque islamique de développement
window.bidCollect = async () => {
  await __pause(2000);
  const vus = new Set(); const offres = [];
  [...document.querySelectorAll('a[href*="/job/"]')].forEach(a => {
    if (vus.has(a.href) || !a.textContent.trim()) return; vus.add(a.href);
    let el = a; for (let i = 0; i < 6 && !/Location/.test(el.innerText); i++) el = el.parentElement;
    const loc = el.innerText.match(/Location\s*\n\s*([^\n]+)/)?.[1]?.trim();
    offres.push({id: a.href.match(/(\d+)\/?$/)?.[1] || a.href, titre: a.textContent.trim(), lien: a.href, lieux: [], iso2: loc ? [loc.split(',').pop().trim()] : []});
  });
  return {n: offres.length, fichier: __telecharger({source: 'Banque islamique de développement', sigle: 'BID', recupere: new Date().toISOString(), offres}, 'bid')};
};

// ---------------------------------------------------------------- UNOPS
window.unopsCollect = async () => {
  const out = []; const vus = new Set(); let off = 0;
  for (let i = 0; i < 60; i++) {
    const d = new DOMParser().parseFromString(await fetch(`/careersmarketplace/SearchJobs?jobOffset=${off}`).then(r => r.text()), 'text/html');
    const arts = [...d.querySelectorAll('article.article--result')]; if (!arts.length) break; let ajout = 0;
    arts.forEach(ar => { const a = ar.querySelector('a[href*="JobDetail"]'); if (!a || vus.has(a.href)) return; vus.add(a.href); ajout++;
      const g = c => ar.querySelector(`[class="${c}"]`)?.textContent.trim() || '';
      out.push({id: a.href.split('/').pop(), titre: a.textContent.trim(), lien: a.href, lieux: [g('list-item-Duty Station')].filter(Boolean), niveau: g('list-item-Seniority Level'), fin: g('list-item-posted')}); });
    if (!ajout) break; off += arts.length;
  }
  return {n: out.length, fichier: __telecharger({source: "Bureau des Nations Unies pour les services d'appui aux projets", sigle: 'UNOPS', recupere: new Date().toISOString(), offres: out}, 'unops')};
};

// ---------------------------------------------------------------- Banque mondiale (lecture de la page affichée)
window.bmCollect = async () => {
  const lire = () => [...document.querySelectorAll('a[href*="/requisition/"]')].map(a => {
    let el = a; for (let i = 0; i < 6 && !/\d{1,2}\/\d{1,2}\/\d{4}/.test(el.innerText); i++) el = el.parentElement;
    const lignes = el.innerText.split('\n').map(s => s.trim()).filter(Boolean);
    return {id: a.getAttribute('href').match(/requisition\/(\d+)/)[1], titre: a.textContent.trim(), lien: new URL(a.getAttribute('href'), location.origin).href,
      lieux: [lignes.find(l => l !== a.textContent.trim() && !/\d{1,2}\/\d{1,2}\/\d{4}/.test(l)) || ''], debut: lignes.find(l => /\d{1,2}\/\d{1,2}\/\d{4}/.test(l)) || null};
  });
  const out = {};
  for (let p = 0; p < 30; p++) {
    lire().forEach(o => out[o.id] ||= o);
    const suiv = [...document.querySelectorAll('button, a')].find(b => /^Next Page/.test(b.getAttribute('aria-label') || ''));
    if (!suiv || suiv.disabled || suiv.getAttribute('aria-disabled') === 'true') break;
    const avant = document.querySelector('a[href*="/requisition/"]')?.href; suiv.click();
    for (let i = 0; i < 20; i++) { await __pause(300); if (document.querySelector('a[href*="/requisition/"]')?.href !== avant) break; }
  }
  const offres = Object.values(out);
  return {n: offres.length, fichier: __telecharger({source: 'Groupe de la Banque mondiale', sigle: 'BM', recupere: new Date().toISOString(), offres}, 'bm')};
};

// ---------------------------------------------------------------- Banque africaine de développement
window.badCollect = async () => {
  const parse = doc => [...doc.querySelectorAll('table tbody tr')].map(tr => {
    const tds = [...tr.querySelectorAll('td')].map(td => td.innerText.trim()); const a = tr.querySelector('a[href]');
    return {titre: a?.textContent.trim() || tds[0], lien: a ? new URL(a.getAttribute('href'), location.origin).href : '', cols: tds};
  }).filter(x => x.lien);
  const brut = [];
  for (const chemin of ['/en/about-careers/current-vacancies', '/en/about-us/careers/current-vacancies/consultants']) for (let p = 0; p < 10; p++) {
    const l = parse(new DOMParser().parseFromString(await fetch(chemin + '?page=' + p).then(r => r.text()), 'text/html')).filter(x => !brut.some(o => o.lien === x.lien));
    if (!l.length) break; l.forEach(x => { x.cons = chemin.includes('consult'); brut.push(x); });
  }
  const offres = brut.map(o => { const c = o.cols; return {id: o.lien.split('-').pop(), titre: o.titre, lien: o.lien, niveau: o.cons ? '' : c[1],
    type: o.cons ? (c[1] || 'Consultant') : 'Personnel', lieux: o.cons ? [] : [c[2]], debut: c[c.length - 2], fin: c[c.length - 1]}; });
  return {n: offres.length, fichier: __telecharger({source: 'Banque africaine de développement', sigle: 'BAD', recupere: new Date().toISOString(), offres}, 'bad')};
};

// ---------------------------------------------------------------- Volontaires des Nations Unies (app.unv.org, liste chargée par « Load more »)
window.unvCollect = async () => {
  await __pause(3000);
  const bouton = () => [...document.querySelectorAll('button')].find(b => /load more|charger plus|voir plus/i.test(b.textContent));
  let avant = -1;
  for (let i = 0; i < 200; i++) {
    const n = document.querySelectorAll('a[href*="/opportunities/"]').length;
    const b = bouton(); if (!b || n === avant) break; avant = n; b.click();
    for (let k = 0; k < 30; k++) { await __pause(300); if (document.querySelectorAll('a[href*="/opportunities/"]').length > n) break; }
  }
  const vus = new Set(); const offres = [];
  document.querySelectorAll('a[href*="/opportunities/"]').forEach(a => {
    const id = (a.getAttribute('href').match(/opportunities\/(\d+)/) || [])[1]; if (!id || vus.has(id)) return; vus.add(id);
    const titre = (a.querySelector('h3')?.textContent || '').replace(/\s+/g, ' ').trim();
    const l = a.innerText.split('\n').map(x => x.replace(/\s+/g, ' ').trim()).filter(x => x && !/^(onsite|remote|hybrid|sur site|à distance|hybride)$/i.test(x));
    const iDuree = l.findIndex(x => /^\d+\s*(months?|weeks?|days?|mois|semaines?|jours?)$/i.test(x));
    const pays = iDuree > 0 ? l[iDuree - 1] : '';
    const hote = l[l.indexOf(titre) + 1] || a.querySelector('h4')?.textContent.trim() || '';
    const fin = l.find(x => /^\d{2}\/\d{2}\/\d{4}$/.test(x)) || null;
    offres.push({id, titre: hote && hote !== pays ? `${titre} (${hote})` : titre, lien: location.origin + '/opportunities/' + id,
      pays: pays ? [pays] : [], lieux: pays ? [pays] : [], fin, type: 'Volontaire ONU'});
  });
  return {n: offres.length, fichier: __telecharger({source: 'Programme des Volontaires des Nations Unies', sigle: 'VNU', recupere: new Date().toISOString(), offres}, 'vnu')};
};

// ---------------------------------------------------------------- Service européen pour l'action extérieure (délégations de l'UE, missions PSDC)
window.seaeCollect = async () => {
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const offres = []; const vus = new Set();
  for (let p = 0; p < 40; p++) {
    const doc = new DOMParser().parseFromString(await fetch('/eeas/vacancies_en?page=' + p).then(r => r.text()), 'text/html');
    let ajout = 0;
    doc.querySelectorAll('h3 a[href]').forEach(a => {
      const lien = new URL(a.getAttribute('href'), location.origin).href; if (vus.has(lien)) return;
      let c = a; for (let i = 0; i < 8 && c && !/Deadline/.test(c.textContent); i++) c = c.parentElement;
      if (!c) return; const t = norm(c.textContent);
      const categorie = (t.match(/Category\s+(.+?)\s+Deadline/) || [])[1] || '';
      if (!categorie) return;  // marchés publics et appels d'offres : pas de catégorie d'emploi
      vus.add(lien); ajout++;
      const lieu = (t.match(/Location\s+(.+?)\s+(Category|Deadline)/) || [])[1] || '';
      const deleg = (lien.match(/\/delegations\/([^/]+)\//) || [])[1];
      const fin = (c.querySelector('time')?.textContent.trim() || (t.match(/Deadline\s+(\d{2}\.\d{2}\.\d{4})/) || [])[1] || '').replace(/\./g, '/') || null;
      offres.push({id: lien.replace(/^.*\/([^/]+?)(_en)?$/, '$1'), titre: norm(a.textContent), lien, type: categorie,
        lieux: [lieu].filter(Boolean), indices: [deleg ? deleg.replace(/-/g, ' ') : '', norm(a.textContent)].filter(Boolean), fin});
    });
    if (!ajout) break;
    await __pause(300);
  }
  return {n: offres.length, fichier: __telecharger({source: "Service européen pour l'action extérieure (UE)", sigle: 'SEAE', recupere: new Date().toISOString(), offres}, 'seae')};
};

// ---------------------------------------------------------------- Gestmax / Kioskemploi (Expertise France)
window.gestmaxCollect = async (org, sigle, code) => {
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const offres = []; const vus = new Set();
  for (let p = 1; p <= 60; p++) {
    const url = p === 1 ? '/search/list?lang=fr_FR' : `/search/list/page-${p}?lang=fr_FR`;
    const doc = new DOMParser().parseFromString(await fetch(url).then(r => r.text()), 'text/html');
    let ajout = 0;
    doc.querySelectorAll('h2').forEach(h => {
      const a = h.closest('a[href]'); if (!a) return;
      const lien = new URL(a.getAttribute('href'), location.origin).href.split('?')[0]; if (vus.has(lien)) return;
      let c = a; for (let i = 0; i < 6 && c && !/Date limite|Deadline/i.test(c.textContent); i++) c = c.parentElement;
      if (!c) return; vus.add(lien); ajout++;
      const forts = [...c.querySelectorAll('strong')].map(s => norm(s.textContent)).filter(Boolean);
      const t = norm(c.textContent);
      const apres = forts.length ? (t.split(forts[forts.length - 1]).pop() || '') : '';
      const titre = norm(h.textContent).replace(/\s*\((Nouvelle fenêtre|New window)\)\s*$/i, '');
      offres.push({id: (lien.match(/gestmax\.fr\/(\d+)\//) || [])[1] || lien, titre, lien,
        pays: forts[1] ? [forts[1]] : [], lieux: [forts[2] ? `${forts[2]}, ${forts[1]}` : (forts[1] || '')].filter(Boolean),
        type: norm(apres.split(/Secteurs|Sectors/)[0]), fin: (t.match(/(?:Date limite de candidature|Deadline)\s*:\s*(\d{2}\/\d{2}\/\d{4})/i) || [])[1] || null});
    });
    if (!ajout) break;
    await __pause(300);
  }
  return {n: offres.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres}, code)};
};

// ---------------------------------------------------------------- SuccessFactors, mise en page inconnue (Enabel, CICR, Union africaine)
// Essaie le tableau classique, puis l'API, puis la lecture des cartes d'offres.
window.sfAutoCollect = async (org, sigle, code, locale) => {
  const ok = () => window.__resultat && window.__resultat.sigle === sigle && (window.__resultat.offres || []).length;
  window.__resultat = null;
  try { await sfTableCollect(org, sigle, code, locale); if (ok()) return {n: __resultat.offres.length}; } catch (e) {}
  try { await sfApiCollect(org, sigle, code, [locale]); if (ok()) return {n: __resultat.offres.length}; } catch (e) {}
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const offres = []; const vus = new Set();
  const lire = doc => { let ajout = 0;
    doc.querySelectorAll('a[href*="/job/"]').forEach(a => {
      const lien = new URL(a.getAttribute('href'), location.origin).href; if (vus.has(lien) || !norm(a.textContent)) return;
      vus.add(lien); ajout++;
      let c = a; for (let i = 0; i < 6 && c && !/\d{2}\/\d{2}\/\d{4}|Pays|Country|Location|Lieu/.test(c.textContent); i++) c = c.parentElement;
      const t = norm(c ? c.textContent : '');
      const champ = re => (t.match(re) || [])[1] || '';
      const pays = champ(/(?:Pays|Country)\s+(.+?)\s+(?:Localisation|Location|Lieu|Domaine|Type|Date|$)/);
      const lieu = champ(/(?:Localisation|Location|Lieu)\s+(.+?)\s+(?:Domaine|Type|Date|Field|Contract|$)/);
      const dates = t.match(/\d{2}\/\d{2}\/\d{4}/g) || [];
      offres.push({id: (lien.match(/\/(\d+)\/?$/) || [])[1] || lien, titre: norm(a.textContent), lien, pays: pays ? [pays] : [], lieux: [lieu || pays].filter(Boolean),
        type: champ(/(?:Type de contrat|Contract type)\s+(.+?)\s+(?:Date|$)/), fin: dates[dates.length - 1] || null});
    }); return ajout; };
  for (let s = 0; s < 1000; s += 25) {
    const doc = new DOMParser().parseFromString(await fetch(`/search/?q=&locale=${locale}&startrow=${s}`).then(r => r.text()), 'text/html');
    if (!lire(doc)) break;
  }
  if (!offres.length) lire(document);
  return {n: offres.length, fichier: __telecharger({source: org, sigle, recupere: new Date().toISOString(), offres}, code)};
};

'collecteurs chargés';
