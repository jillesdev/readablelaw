// Algemene lezer van Readable Law. Leest het gegevensblok #wet (gemaakt door naar_lezer.py).
(function () {
'use strict';
const W = JSON.parse(document.getElementById('wet').textContent);
const $ = (s, el) => (el || document).querySelector(s);
const ACTS = {}; W.handelingen.forEach(h => { ACTS[h.id] = h; });
const PER_CELEX = {}; W.handelingen.forEach(h => { PER_CELEX[h.celex] = h; });

// ---------- talen: UI volgt de taal van de site, de wettekst kies je apart ----------
let UI = 'en';
try { UI = localStorage.getItem('taal') || ((navigator.language || '').toLowerCase().startsWith('nl') ? 'nl' : 'en'); } catch (e) {}
let TEKST = UI;
try { TEKST = localStorage.getItem('wettekst') || UI; } catch (e) {}
const ALLEEN_NL = Array.isArray(W.talen) && W.talen.length === 1 && W.talen[0] === 'nl';
if (ALLEEN_NL) { UI = 'nl'; TEKST = 'nl'; }
const S = {
  en: { art: 'Article', annex: 'Annex', recitals: 'Recitals', contents: 'Contents', goto: 'Article…', top: 'Title and recitals',
        oj: 'Text: Official Journal of the European Union', cons: 'Consolidated version of', nocons: 'There is no consolidated version yet.',
        eurlex: 'Open on EUR-Lex', notnl: 'This part is not in the Dutch version of the Official Journal. The English text is shown.',
        notnl2: 'Not in the Dutch version of the Official Journal.', defin: 'Definition in', all: 'whole act', checked: 'Texts checked on',
        foot: 'Texts: Publications Office of the European Union (Cellar), © European Union, reused under Decision 2011/833/EU.',
        part: 'Part of', link: 'Link to this article', notfound: 'Not found:',
        ontbreekt: 'The Publications Office has not yet included these amendments in a consolidated text. Read them separately:' },
  nl: { art: 'Artikel', annex: 'Bijlage', recitals: 'Overwegingen', contents: 'Inhoud', goto: 'Artikel…', top: 'Titel en overwegingen',
        oj: 'Tekst: Publicatieblad van de Europese Unie', cons: 'Geconsolideerde versie van', nocons: 'Er is nog geen geconsolideerde versie.',
        eurlex: 'Openen op EUR-Lex', notnl: 'Dit deel staat niet in de Nederlandse versie van het Publicatieblad. De Engelse tekst staat hieronder.',
        notnl2: 'Staat niet in de Nederlandse versie van het Publicatieblad.', defin: 'Definitie in', all: 'hele handeling', checked: 'Teksten gecontroleerd op',
        foot: 'Teksten: Publicatiebureau van de Europese Unie (Cellar), © Europese Unie, hergebruikt volgens Besluit 2011/833/EU.',
        part: 'Onderdeel van', link: 'Link naar dit artikel', notfound: 'Niet gevonden:',
        ontbreekt: 'Het Publicatiebureau heeft deze wijzigingen nog niet in een geconsolideerde tekst verwerkt. Lees ze apart:' }
};
const s = k => S[UI][k];
const MAAND = { en: ['January','February','March','April','May','June','July','August','September','October','November','December'],
                nl: ['januari','februari','maart','april','mei','juni','juli','augustus','september','oktober','november','december'] };
const datum = (iso, t) => { const m = /^(\d{4})-?(\d{2})-?(\d{2})$/.exec(iso || ''); return m ? `${+m[3]} ${MAAND[t][+m[2] - 1]} ${m[1]}` : ''; };
const esc = t => String(t || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const L = (o, t) => (o && (o[t] || o.en || o.nl)) || '';

// ---------- ingangen: welke eenheden horen erbij ----------
const IN_INGANG = {};   // act -> Set(unit id)
W.ingangen.forEach(ing => ing.delen.forEach(d => {
  const h = ACTS[d.h]; if (!h) return;
  const set = IN_INGANG[d.h] || (IN_INGANG[d.h] = new Set());
  const ids = h.eenheden.map(u => u.id);
  const a = d.van ? ids.indexOf(d.van) : 0, b = d.tot ? ids.indexOf(d.tot) : ids.length - 1;
  ids.slice(a, b + 1).forEach(i => set.add(i));
}));

// ---------- begrippen ----------
const TERMEN = {};   // act|taal -> {re, defs}
function termen(h, t) {
  const k = h.id + '|' + t;
  if (TERMEN[k] !== undefined) return TERMEN[k];
  const defs = h.begrippen.filter(b => b.taal === t && b.term.length > 3);
  if (!defs.length) return (TERMEN[k] = null);
  const lijst = [...new Set(defs.map(d => d.term))].sort((a, b) => b.length - a.length);
  const re = new RegExp('(^|[^\\p{L}\\p{N}])(' + lijst.map(x => esc(x).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')(?=[^\\p{L}\\p{N}]|$)', 'giu');
  const per = {}; defs.forEach((d, i) => { const lk = d.term.toLowerCase(); if (!(lk in per)) per[lk] = i; });
  return (TERMEN[k] = { re, defs, per });
}

// ---------- verwijzingen ----------
const ROMEINS = { bis: 'a', ter: 'b', quater: 'c', quinquies: 'd', sexies: 'e', septies: 'f', octies: 'g', nonies: 'h', decies: 'i' };
function eli(soort, a, b) {
  // nieuwe nummering jaar/nummer, oude nummer/jaar
  let jaar = a, nr = b;
  if (!(a.length === 4 && +a >= 1950)) { jaar = b; nr = a; }
  const sl = /^(Regulation|Verordening)/i.test(soort) ? 'reg' : /^(Directive|Richtlijn)/i.test(soort) ? 'dir' : 'dec';
  const celex = '3' + jaar + (sl === 'reg' ? 'R' : sl === 'dir' ? 'L' : 'D') + String(nr).padStart(4, '0');
  return { celex, url: `https://eur-lex.europa.eu/eli/${sl}/${jaar}/${nr}/oj` };
}
function doelHandeling(soort, a, b) {
  const e = eli(soort, a, b); const h = PER_CELEX[e.celex];
  if (h) return { intern: h };
  const st = (W.site || {})[e.celex];   // dezelfde wet in een andere leesversie op deze site
  return st ? { url: st.basis, site: st } : { url: e.url };
}
// Wat er tussen "Article 3" en "of Directive (EU) 2018/1673" mag staan: alleen verwijswoorden, nummers en haakjes.
const TUSSEN_EN = String.raw`(?:\s|,|\(\w{1,4}\)|\d+[a-z]?\b|paragraphs?\b|points?\b|subparagraphs?\b|first\b|second\b|third\b|fourth\b|fifth\b|sixth\b|seventh\b|and\b|to\b|or\b)*?`;
const TUSSEN_NL = String.raw`(?:\s|,|\(\w{1,4}\)|\b\w{1,3}\)|\d+[a-z]?\b|leden\b|lid\b|punten\b|punt\b|onder\b|alinea\b|eerste\b|tweede\b|derde\b|vierde\b|vijfde\b|zesde\b|en\b|tot\b|met\b|of\b)*?`;
const NA_EN = new RegExp('^' + TUSSEN_EN + String.raw`\b(?:of|in) (this (?:Regulation|Directive)|(Regulation|Directive|Decision) (?:\((?:EU|EC|EU, Euratom)\) (?:No )?)?(\d{1,4})\/(\d{1,4})(?:\/(?:EU|EC|EEC))?)`);
const NA_NL = new RegExp('^' + TUSSEN_NL + String.raw`\bvan (deze (?:verordening|richtlijn)|(Verordening|Richtlijn|Besluit) (?:\((?:EU|EG)\) (?:nr\. )?)?(\d{1,4})\/(\d{1,4})(?:\/(?:EU|EG|EEG))?)`);
function verwijzingen(html, h, t) {
  const heeft = (act, id) => act.eenheden.some(u => u.id === id);
  if (t === 'en') {
    html = html.replace(/\b(Articles?) (\d+[a-z]?)((?:\(\d+[a-z]?\))?)/g, (m, w, n, lid, off, str) => {
      const na = NA_EN.exec(str.slice(off + m.length, off + m.length + 160));
      let act = h, url = null, site = null;
      if (na && na[2]) { const d = doelHandeling(na[2], na[3], na[4]); if (d.intern) act = d.intern; else { url = d.url; site = d.site; } }
      if (site) return `<a class="xr" href="${site.art.replace('{n}', n)}">${m}</a>`;
      if (url) return `<a class="xr ext" href="${url}" target="_blank" rel="noopener">${m}</a>`;
      if (h.wijzigt && !(na && na[2])) return m;   // in een wijzigingsbesluit gaat "Article 1" meestal over het gewijzigde besluit
      if (!heeft(act, 'art-' + n)) return m;
      const doel = lid && heeft(act, 'art-' + n) ? `${act.id}/art-${n}-${lid.slice(1, -1)}` : `${act.id}/art-${n}`;
      return `<a class="xr" href="#${doel}">${m}</a>`;
    });
    html = html.replace(/\bAnnex ([IVXL]+)\b(?! (?:to|of) (?:Regulation|Directive|Decision))/g, (m, n) => heeft(h, 'annex-' + n) ? `<a class="xr" href="#${h.id}/annex-${n}">${m}</a>` : m);
    html = html.replace(/\b(Regulation|Directive|Decision) (?:\((?:EU|EC|EU, Euratom)\) (?:No )?(\d{1,4})\/(\d{1,4})|(\d{4})\/(\d{1,4})\/(?:EU|EC|EEC)\b)/g, (m, soort, a, b, c, d) => link(m, doelHandeling(soort, a || c, b || d), h));
  } else {
    html = html.replace(/\b(artikelen|artikel) (\d+)( (?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?/gi, (m, w, n, r, off, str) => {
      const na = NA_NL.exec(str.slice(off + m.length, off + m.length + 160));
      let act = h, url = null, site = null;
      if (na && na[2]) { const d = doelHandeling(na[2], na[3], na[4]); if (d.intern) act = d.intern; else { url = d.url; site = d.site; } }
      const nr = n + (r ? ROMEINS[r.trim().toLowerCase()] || '' : '');
      if (site) return `<a class="xr" href="${site.art.replace('{n}', nr)}">${m}</a>`;
      if (url) return `<a class="xr ext" href="${url}" target="_blank" rel="noopener">${m}</a>`;
      if (h.wijzigt && !(na && na[2])) return m;
      const id = 'art-' + nr;
      return heeft(act, id) ? `<a class="xr" href="#${act.id}/${id}">${m}</a>` : m;
    });
    html = html.replace(/\b(bijlage) ([IVXL]+)\b(?! (?:bij|van) (?:Verordening|Richtlijn|Besluit))/gi, (m, w, n) => heeft(h, 'annex-' + n) ? `<a class="xr" href="#${h.id}/annex-${n}">${m}</a>` : m);
    html = html.replace(/\b(Verordening|Richtlijn|Besluit) (?:\((?:EU|EG)\) (?:nr\. )?(\d{1,4})\/(\d{1,4})|(\d{4})\/(\d{1,4})\/(?:EU|EG|EEG)\b)/g, (m, soort, a, b, c, d) => link(m, doelHandeling(soort, a || c, b || d), h));
  }
  return html;
}
function link(tekst, d, h) {
  if (d.intern) return d.intern === h ? tekst : `<a class="xr" href="#${d.intern.id}">${tekst}</a>`;
  if (d.site) return `<a class="xr" href="${d.site.basis}">${tekst}</a>`;
  return `<a class="xr ext" href="${d.url}" target="_blank" rel="noopener">${tekst}</a>`;
}

function fmt(t, h, taal, opts) {
  let html = esc(String(t || '').replace(/\s*\{fn:[^}]*\}/g, ''));
  const tm = !(opts && opts.geenTermen) && termen(h, taal);
  if (tm) html = html.replace(tm.re, (m, voor, term) => {
    const i = tm.per[term.toLowerCase()];
    return i === undefined ? m : `${voor}<span class="term" data-h="${h.id}" data-t="${taal}" data-i="${i}" tabindex="0">${term}</span>`;
  });
  if (h.bwb) return html.replace(/([^]*)([^]*)/g, (m, doel, tekst) =>
    doel.startsWith('#') ? `<a class="xr" href="${doel}">${tekst}</a>` : `<a class="xr ext" href="${doel}" target="_blank" rel="noopener">${tekst}</a>`);
  return verwijzingen(html, h, taal);
}

// ---------- tekst van een eenheid ----------
function parHtml(p, u, h, taal) {
  const def = p.k === 'd';
  const id = p.n ? (def ? `${u.id}-def-${p.n}` : `${u.id}-${p.n}`) : '';
  const nr = p.n ? (def && !h.bwb ? `(${esc(p.n)})` : `${esc(p.n)}.`) : '';
  let binnen = '';
  p.b.forEach(blok => blok.forEach(sg => {
    const d = Math.min(sg.d || 0, 3);
    binnen += `<p class="d${d}">${sg.l ? `<span class="lb">(${esc(sg.l)})</span>` : ''}${fmt(sg.t, h, taal, { geenTermen: def })}</p>`;
  }));
  return `<div class="par${def ? ' d' : ''}"${id && taal === TEKST1() ? ` id="${h.id}/${id}"` : ''}><span class="pn">${nr}</span><div>${binnen}</div></div>`;
}
const TEKST1 = () => (TEKST === 'nl' ? 'nl' : 'en');   // de taal die de ankers draagt
function kolom(u, h, taal) {
  const ps = u[taal];
  if (!ps || !ps.length) return `<div class="mist">${esc(taal === 'nl' ? S.nl.notnl2 : 'Not in the English version.')}</div>`;
  return ps.map(p => parHtml(p, u, h, taal)).join('');
}
function eenheidHtml(u, h) {
  const lt = TEKST === 'nl' ? 'nl' : TEKST === 'en' ? 'en' : UI;   // label in de taal van de tekst
  const label = u.annex ? `${S[lt].annex} ${esc(u.num)}` : `${S[lt].art} ${esc(u.num)}`;
  const tTaal = TEKST === 'nl' && u.nl.length ? 'nl' : 'en';
  const titel = TEKST === 'both' ? [L(u.titel, 'en'), u.titel.nl].filter(Boolean).filter((x, i, a) => a.indexOf(x) === i).join(' · ') : L(u.titel, tTaal);
  let body;
  if (TEKST === 'both') body = `<div class="kol twee"><div class="txt"><div class="lt">EN</div>${kolom(u, h, 'en')}</div><div class="txt"><div class="lt">NL</div>${kolom(u, h, 'nl')}</div></div>`;
  else if (TEKST === 'nl' && !u.nl.length) body = `<div class="mist">${esc(S.nl.notnl)}</div><div class="txt">${kolom(u, h, 'en')}</div>`;
  else body = `<div class="txt">${kolom(u, h, TEKST)}</div>`;
  const ub = IN_INGANG[h.id] && IN_INGANG[h.id].has(u.id);
  return `<article class="u${ub ? ' ub' : ''}${u.vervallen ? ' verv' : ''}" id="${h.id}/${u.id}"><div class="uh"><span class="n">${label}</span>${titel ? `<h3>${esc(titel)}</h3>` : ''}<a class="anker" href="#${h.id}/${u.id}" title="${esc(s('link'))}">#</a></div>${body}</article>`;
}

// ---------- indeling ----------
// Platte lijst koppen (deel, titel, hoofdstuk, afdeling) met niveau; NL-labels op volgorde gekoppeld.
function indeling(h) {
  const en = h.indeling.en || [], nl = h.indeling.nl || [];
  const metNl = TEKST === 'nl' && nl.length === en.length;
  return en.map((k, i) => ({ ...k, label: metNl ? nl[i].label : k.label, titel: metNl ? nl[i].titel : k.titel }));
}
// eerste woorden van een artikel zonder opschrift, voor de inhoudsopgave
function voorproef(u, t) {
  const p = (u[t] && u[t].length ? u[t] : u.en || [])[0];
  const z = p && p.b[0] && p.b[0][0] ? String(p.b[0][0].t).replace(/\uE000[^\uE001]*\uE001([^\uE002]*)\uE002/g, '$1') : '';
  return z.length > 60 ? z.slice(0, 60).replace(/\s\S*$/, '') + '…' : z;
}
const topNiveau = ind => ind.length ? Math.min(...ind.map(k => k.niveau)) : 0;

// ---------- weergave ----------
let HUIDIG = null;
function tabs() {
  $('#acts').innerHTML = W.handelingen.map(h => `<button type="button" role="tab" data-h="${h.id}" aria-selected="${h === HUIDIG}">${esc(h.kort)}</button>`).join('');
}
function toc(h) {
  const ind = indeling(h), t = TEKST === 'nl' ? 'nl' : 'en', top = topNiveau(ind);
  const lnk = u => `<a href="#${h.id}/${u.id}"${IN_INGANG[h.id] && IN_INGANG[h.id].has(u.id) ? ' class="ub"' : ''}${u.vervallen ? ' style="opacity:.55"' : ''}><span class="n">${u.annex ? esc(s('annex').slice(0, 3) + '. ' + u.num) : esc(u.num)}</span><span class="t${L(u.titel, t) ? '' : ' voorproef'}">${esc(L(u.titel, t) || voorproef(u, t))}</span></a>`;
  const per = {}; h.eenheden.forEach(u => { per[u.id] = u; });
  let out = `<a class="top" href="#${h.id}">${esc(h.overwegingen.length ? s('top') : L(h.naam, t))}</a>`, open = false;
  const gehad = new Set();
  ind.forEach(k => {
    if (k.niveau === top) {
      if (open) out += '</details>';
      out += `<details data-c="${esc(k.id)}"><summary><span><span class="hk">${esc(k.label)}</span> ${esc(k.titel)}</span></summary>`;
      open = true;
    } else {
      out += `<div class="sk" style="padding-left:${10 + (k.niveau - top) * 12}px">${esc(k.label)} ${esc(k.titel)}</div>`;
    }
    k.direct.forEach(id => { if (per[id] && !gehad.has(id)) { out += lnk(per[id]); gehad.add(id); } });
  });
  if (open) out += '</details>';
  const rest = h.eenheden.filter(u => !gehad.has(u.id));
  if (rest.length) out += (ind.length ? `<details open><summary><span class="hk">${esc(t === 'nl' ? 'Bijlagen en overig' : 'Annexes and other')}</span></summary>` : '') + rest.map(lnk).join('') + (ind.length ? '</details>' : '');
  $('#toc').innerHTML = out;
}
function ingangHtml(h) {
  if (!W.ingangen.length) return '';
  return W.ingangen.map(ing => {
    const items = ing.delen.map(d => {
      const a = ACTS[d.h]; if (!a) return '';
      const u1 = a.eenheden.find(u => u.id === d.van), u2 = a.eenheden.find(u => u.id === d.tot);
      const bereik = d.van ? `${s('art')} ${u1 ? u1.num : ''}–${u2 ? u2.num : ''}` : s('all');
      return `<li><a href="#${a.id}/${d.van || ''}"><b>${esc(a.kort)}</b>${esc(bereik)}</a></li>`;
    }).join('');
    return `<section class="ingang"><div><h2>${esc(L(ing.titel, UI))}</h2><p>${esc(L(ing.uitleg, UI))}</p><ul>${items}</ul></div></section>`;
  }).join('');
}
function kopHtml(h) {
  const t = TEKST === 'nl' ? 'nl' : 'en';
  const cons = h.tekst && h.tekst.includes('-');
  const bron = cons ? `${s('cons')} ${datum(h.tekst.split('-')[1], UI)} (CELEX ${esc(h.tekst)}).` : `${s('oj')} (CELEX ${esc(h.celex)}). ${s('nocons')}`;
  const eur = `https://eur-lex.europa.eu/legal-content/${UI === 'nl' ? 'NL' : 'EN'}/TXT/?uri=CELEX:${h.celex}`;
  const bronTekst = h.bron ? `${esc(L(h.bron, UI))} <a href="${h.link}" target="_blank" rel="noopener">${UI === 'nl' ? 'Openen op wetten.overheid.nl' : 'Open on wetten.overheid.nl'}</a>`
                           : `${bron} <a href="${eur}" target="_blank" rel="noopener">${esc(s('eurlex'))}</a>`;
  return `<header class="hkop" id="${h.id}/top"><div class="soort"><span class="tag">${esc(h.label || 'EU')}</span><span>${esc(h.kort)}</span></div>
<h1>${esc(L(h.naam, t))} <span style="font-weight:400;color:var(--muted)">${esc(L(h.datum, t))}</span></h1>
<p class="ond">${esc(L(h.titel, t))}</p>
<div class="bron">${bronTekst}</div>${ontbreektHtml(h)}</header>`;
}
function ontbreektHtml(h) {
  if (!h.ontbreekt || !h.ontbreekt.length) return '';
  const links = h.ontbreekt.map(o => {
    const doel = PER_CELEX[o.celex], naam = esc(L(o.naam, UI));
    return doel ? `<a href="#${doel.id}">${naam}</a>` : `<a class="ext" href="https://eur-lex.europa.eu/legal-content/${UI === 'nl' ? 'NL' : 'EN'}/TXT/?uri=CELEX:${o.celex}" target="_blank" rel="noopener">${naam}</a>`;
  }).join(', ');
  return `<div class="let">${esc(s('ontbreekt'))} ${links}.</div>`;
}
function owHtml(h) {
  if (!h.overwegingen.length) return '';
  return `<details class="ow" id="${h.id}/recitals"><summary>${esc(s('recitals'))} (${h.overwegingen.length})</summary><div class="owin"></div></details>`;
}
function vulOw(h, el) {
  const t = TEKST;
  el.innerHTML = h.overwegingen.map(o => {
    const tekst = t === 'both' ? `<div class="kol twee"><span>${fmt(o.en, h, 'en')}</span><span>${fmt(o.nl, h, 'nl')}</span></div>` : fmt(t === 'nl' && o.nl ? o.nl : o.en, h, t === 'nl' && o.nl ? 'nl' : 'en');
    return `<div class="rij" id="${h.id}/rct-${o.n}"><b>(${esc(o.n)})</b><div>${tekst}</div></div>`;
  }).join('');
}
function render(h) {
  HUIDIG = h; tabs(); toc(h);
  const ind = indeling(h), top = topNiveau(ind);
  const kopVoor = {};
  ind.forEach(k => {
    const eerste = k.items[0] || k.direct[0]; if (!eerste) return;
    kopVoor[eerste] = (kopVoor[eerste] || '') + (k.niveau === top
      ? `<h2 class="hst">${esc(k.label)}<span>${esc(k.titel)}</span></h2>`
      : `<h4 class="sct n${Math.min(k.niveau - top, 3)}">${esc(k.label)}<span>${esc(k.titel)}</span></h4>`);
  });
  let html = kopHtml(h) + ingangHtml(h) + owHtml(h);
  h.eenheden.forEach(u => { html += (kopVoor[u.id] || '') + eenheidHtml(u, h); });
  html += `<footer class="voet"><p>${esc(W.voet ? L(W.voet, UI) : s('foot'))}</p><p>${esc(s('checked'))} ${datum(W.opgehaald, UI)}.</p></footer>`;
  $('#main').innerHTML = html;
  const ow = $('details.ow'); if (ow) ow.addEventListener('toggle', () => { if (ow.open && !ow.dataset.vol) { vulOw(h, $('.owin', ow)); ow.dataset.vol = 1; } });
  document.title = `${h.kort} · ${document.title.split(' · ').slice(-2).join(' · ')}`;
}

// ---------- navigatie ----------
function ga(hash, schuif) {
  const m = /^#?([^/]+)(?:\/(.+))?$/.exec(decodeURIComponent(hash || ''));
  const h = (m && ACTS[m[1]]) || HUIDIG || W.handelingen[0];
  if (h !== HUIDIG) render(h);
  if (m && m[2]) {
    let doel = document.getElementById(`${h.id}/${m[2]}`);
    if (!doel && /^rct-/.test(m[2])) { const ow = $('details.ow'); if (ow) { ow.open = true; vulOw(h, $('.owin', ow)); ow.dataset.vol = 1; doel = document.getElementById(`${h.id}/${m[2]}`); } }
    if (!doel) doel = document.getElementById(`${h.id}/${m[2].replace(/-[^-]+$/, '')}`);
    if (doel) {
      const art = doel.closest('article.u') || doel;
      const ind = indeling(h), top = topNiveau(ind);
      const c = (ind.find(k => k.niveau === top && k.items.includes(art.id.split('/')[1])) || {}).id;
      if (c) { const d = $(`nav.toc details[data-c="${c}"]`); if (d) d.open = true; }
      if (schuif !== false) doel.scrollIntoView({ block: 'start' });
      art.classList.remove('flits'); void art.offsetWidth; art.classList.add('flits');
    }
  } else if (schuif !== false) window.scrollTo(0, 0);
  document.body.classList.remove('toc-open');
}
window.addEventListener('hashchange', () => ga(location.hash));
document.addEventListener('click', e => {
  const tab = e.target.closest('#acts button');
  if (tab) { location.hash = tab.dataset.h; return; }
  const tl = e.target.closest('#talen button');
  if (tl) { zetTekst(tl.dataset.t); return; }
  const term = e.target.closest('.term');
  if (term) { toonTerm(term); return; }
  if (!e.target.closest('.pop')) sluitPop();
  if (e.target.closest('#tocBtn')) { const open = document.body.classList.toggle('toc-open'); $('#tocBtn').setAttribute('aria-expanded', open); }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') sluitPop(); if (e.key === 'Enter' && e.target.classList.contains('term')) toonTerm(e.target); });
function zetTekst(t) {
  TEKST = t; try { localStorage.setItem('wettekst', t); } catch (e) {}
  document.querySelectorAll('#talen button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === t));
  const y = window.scrollY, h = HUIDIG; HUIDIG = null; render(h); window.scrollTo(0, y);
}
$('#ga').addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  const v = e.target.value.trim().replace(/^(art(ikel|icle)?\.?|annex|bijlage)\s*/i, '');
  if (!v) return;
  const h = HUIDIG;
  const kand = [`art-${v.toLowerCase()}`, `annex-${v.toUpperCase()}`];
  const id = kand.find(k => h.eenheden.some(u => u.id === k));
  if (id) { location.hash = `${h.id}/${id}`; e.target.value = ''; }
  else { e.target.setCustomValidity(`${s('notfound')} ${v}`); e.target.reportValidity(); setTimeout(() => e.target.setCustomValidity(''), 1500); }
});

// ---------- begrip tonen ----------
let POP = null;
function sluitPop() { if (POP) { POP.remove(); POP = null; } }
function toonTerm(el) {
  sluitPop();
  const h = ACTS[el.dataset.h], t = el.dataset.t, tm = termen(h, t), d = tm && tm.defs[+el.dataset.i];
  if (!d) return;
  const u = h.eenheden.find(x => x.id === d.id);
  const p = u && (u[t] || []).find(x => x.k === 'd' && x.n === d.n);
  const tekst = p ? p.b.map(bl => bl.map(sg => (sg.l ? `(${sg.l}) ` : '') + sg.t).join(' ')).join(' ').replace(/[^]*([^]*)/g, '$1') : '';
  POP = document.createElement('div'); POP.className = 'pop';
  const waar = `${t === 'nl' ? 'Artikel' : 'Article'} ${u ? u.num : ''}${d.n ? (h.bwb ? `, onderdeel ${d.n}` : t === 'nl' ? `, punt ${d.n}` : `, point (${d.n})`) : ''}`;
  POP.innerHTML = `<b>${esc(d.term)}</b>${esc(tekst.length > 700 ? tekst.slice(0, 700) + '…' : tekst)}<div class="src">${esc(s('defin'))} <a href="#${h.id}/${d.id}-def-${d.n}">${esc(waar)}</a></div>`;
  document.body.appendChild(POP);
  const r = el.getBoundingClientRect();
  const x = Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - POP.offsetWidth - 12);
  POP.style.left = Math.max(8, x) + 'px'; POP.style.top = (window.scrollY + r.bottom + 6) + 'px';
}

// ---------- start ----------
document.documentElement.lang = UI;
if (ALLEEN_NL) { const tl = $('#talen'); if (tl) tl.hidden = true; }
$('#ga').placeholder = s('goto');
$('#toc').setAttribute('aria-label', s('contents'));
document.querySelectorAll('#talen button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === TEKST));
ga(location.hash || '#' + W.handelingen[0].id, !!location.hash);
})();
