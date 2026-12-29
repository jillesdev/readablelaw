
(function(){
const D = JSON.parse(document.getElementById('data').textContent);
const DX = JSON.parse(document.getElementById('docs').textContent);
const DOCS = DX.docs, AX = DX.actsExtra, ETSI = {}; DX.etsi.forEach(e => ETSI[e.key] = e);
const CONS = JSON.parse(document.getElementById('cons').textContent);
const NLD = JSON.parse(document.getElementById('nl').textContent);
// normen die een wijzigingshandeling in de geconsolideerde tekst van een andere handeling heeft gezet: nr -> {norm: [wijzigingshandelingen]}
const CREF = {}, VREF = {}, VERS = {}, GSREF = {}, CUR = {};
(function () {
  const plain = t => t.replace(/<[^>]+>/g, ' ').replace(/&nbsp;|\u00a0/g, ' ');
  const pats = DX.etsi.map(e => { const m = e.key.match(/^[A-Z]{2}\s+(\d{3})\s+(\d{3})(-\d+)?/); return m ? [e.key, new RegExp('(?<![\\d-])' + m[1] + '\\s*' + m[2] + (m[3] ? '\\' + m[3] : '') + '(?![\\d-])')] : null; }).filter(Boolean);
  const found = t => new Set(pats.filter(([, re]) => re.test(t)).map(([k]) => k));
  Object.keys(CONS).forEach(id => {
    const nr = id.replace(/^cir-/, '').replace('-', '/');
    const was = found(plain(JSON.stringify(DOCS[id] || {}) + JSON.stringify((NLD.docs || {})[id] || {}))), nu = found(plain(JSON.stringify(CONS[id])));
    const door = D.acts.filter(a => (a.amends || []).includes(nr)).map(a => a.nr);
    nu.forEach(k => { if (was.has(k)) return; const by = door.filter(d => ETSI[k].refs.some(r => r.nr === d)); (CREF[nr] = CREF[nr] || {})[k] = by.length ? by : door; });
    // wat de geconsolideerde tekst nu nog noemt: zonder doorgehaalde tekst en oude versies
    const nuTxt = c => { const tpl = document.createElement('template'), out = [];
      const walk = (o, key) => { if (key === 'old' || key === 'oldsegs') return; if (typeof o === 'string') { if (o.includes('<')) { tpl.innerHTML = o; tpl.content.querySelectorAll('del.cdel, div.cdel, div.coldin, details.cold, div.amrow, div.amsum').forEach(n => n.remove()); out.push(tpl.content.textContent); } else out.push(o); }
        else if (Array.isArray(o)) o.forEach(v => walk(v)); else if (o && typeof o === 'object') Object.entries(o).forEach(([k, v]) => walk(v, k)); };
      walk(c); return out.join(' ').replace(/\u00a0/g, ' '); };
    const huidig = found(nuTxt(CONS[id]));
    CUR[nr] = huidig;
    Object.keys((AX[nr] || {}).etsi || {}).forEach(k => { if (pats.some(([pk]) => pk === k) && !huidig.has(k)) { const by = door.filter(d => ETSI[k].refs.some(r => r.nr === d)); (VREF[nr] = VREF[nr] || {})[k] = by.length ? by : door; } });
    // nieuwe versie in ingevoegde tekst
    const wasTxt = plain(JSON.stringify(DOCS[id] || {}) + JSON.stringify((NLD.docs || {})[id] || {})), nuT = nuTxt(CONS[id]);
    const versies = (t, re) => new Set([...t.matchAll(new RegExp(re.source + '[^\\n]{0,40}?(?:V|version |versie )(\\d+\\.\\d+\\.\\d+)', 'g'))].map(m => m[1]));
    pats.forEach(([k, re]) => { if (!was.has(k) || !huidig.has(k)) return; const vo = versies(wasTxt, re), vn = versies(nuT, re);
      const nieuw = [...vn].filter(v => !vo.has(v)); if (!nieuw.length || [...vo].some(v => vn.has(v))) return;
      const by = door.filter(d => ETSI[k].refs.some(r => r.nr === d)); (VERS[nr] = VERS[nr] || {})[k] = {v: nieuw.sort().pop(), door: by.length ? by : door}; });
  });
  // in de wijzigingshandeling zelf: een norm die zij alleen noemt omdat ze hem schrapt
  D.acts.forEach(a => (a.amends || []).forEach(y => Object.keys((VREF[y] || {})).forEach(k => { if (VREF[y][k].includes(a.nr) && ((AX[a.nr] || {}).etsi || {})[k] && !a.amends.some(z => CUR[z] && CUR[z].has(k))) ((GSREF[a.nr] = GSREF[a.nr] || {})[k] = GSREF[a.nr][k] || []).push(y); })));
})();
const vvTxt = (nr, k) => VREF[nr] && VREF[nr][k] ? `vervallen sinds ${VREF[nr][k].join(', ')}` : GSREF[nr] && GSREF[nr][k] ? `geschrapt in ${GSREF[nr][k].join(', ')}` : '';
const isCur = (nr, k) => !vvTxt(nr, k);
const curKeys = nr => Object.keys((AX[nr] || {}).etsi || {}).filter(k => isCur(nr, k)).concat(cvKeys(nr));
const normChips = nr => { const x = AX[nr] || {}; return Object.keys(x.etsi || {}).map(k => { const vv = vvTxt(nr, k), vs = VERS[nr] && VERS[nr][k]; let c = echip(k, x.etsi[k]);
  if (vv) c = c.replace('class="echip', 'class="echip vv').replace(/title="([^"]*)"/, (m, t) => `title="${t} · ${esc(vv)}"`).replace('</button>', `<small>${esc(vv)}</small></button>`);
  else if (vs) c = c.replace(/<small>[^<]*<\/small>/, '').replace(/title="([^"]*)"/, (m, t) => `title="${t} · sinds ${esc(vs.door.join(', '))} geldt V${esc(vs.v)}"`).replace('</button>', `<small>${(x.etsi[k] || []).length ? `<s>V${esc(x.etsi[k].join(', V'))}</s> ` : ''}V${esc(vs.v)} sinds ${esc(vs.door.join(', '))}</small></button>`);
  return c; }).join('') + cvChips(nr); };
const normNote = nr => { const x = AX[nr] || {}, n = []; const vv = Object.keys(x.etsi || {}).filter(k => vvTxt(nr, k)), cv = cvKeys(nr);
  if (cv.length) n.push(`Gestippeld: verwijzing ingevoegd door ${esc([...new Set(cv.flatMap(k => CREF[nr][k]))].map(d => (A[d] || {code: d}).code).join(', '))}; staat in de geconsolideerde tekst.`);
  if (vv.length) n.push(GSREF[nr] ? 'Doorgehaald: deze handeling noemt de norm alleen omdat zij hem schrapt.' : 'Doorgehaald: verwijzing vervallen door een latere wijziging; de geconsolideerde tekst noemt deze norm niet meer.');
  return n.length ? `<span class="cvnote">${n.join(' ')}</span>` : ''; };
const cvKeys = nr => Object.keys(CREF[nr] || {}).filter(k => !((AX[nr] || {}).etsi || {})[k]);
const normActs = k => [...new Set((ETSI[k] ? ETSI[k].refs.map(r => r.nr).filter(nr => isCur(nr, k)) : []).concat(Object.keys(CREF).filter(nr => CREF[nr][k])))];
const cvChips = nr => cvKeys(nr).map(k => echip(k).replace('class="echip', 'class="echip cv').replace(/title="([^"]*)"/, (m, t) => `title="${t} · ${esc(cvTxt(nr, k))}"`).replace('</button>', `<small>via ${esc(CREF[nr][k].join(', '))}</small></button>`)).join('');
const cvTxt = (nr, k) => CREF[nr] && CREF[nr][k] ? `sinds ${CREF[nr][k].map(d => (A[d] || {code: d}).code).join(', ')} (geconsolideerde tekst)` : '';
let LANG = 'en';
LANG = RL.tekstTaal('en');   // gedeeld met de andere leesversies (bouw/gedeeld/gedeeld.js)
if (!['en', 'nl', 'both'].includes(LANG)) LANG = 'en';
document.body.classList.add('lang-' + LANG);
const TST = {volledig: 'Volledige tekst', gedeeltelijk: 'Tekst deels samengevat', samenvatting: 'Alleen samenvatting', geen: 'Tekst niet beschikbaar'};
const U = D.units, A = {}; D.acts.forEach(a => A[a.nr] = a);
const byId = {}; U.forEach(u => byId[u.id] = u);
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const STL = {I: 'Ingevoegd bij 2024/1183', R: 'Gewijzigd bij 2024/1183', B: 'Ongewijzigd sinds 2014', C: 'Gerectificeerd'};
const cap = s => s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
const unitLabel = u => u.annex ? u.num.replace('ANNEX', 'Annex') : 'Art. ' + u.num;

/* ---------- theme: in bouw/gedeeld/gedeeld.js ---------- */

const EX = JSON.parse(document.getElementById('extra').textContent);
/* Nederlandse titel voor de inhoudsopgave: bij bijlagen staat die soms alleen als eerste regel en in hoofdletters */
function nlTocTitle(id) {
  const c = NLD.cons[id]; let t = c.title || '';
  if (!t && /^annex/.test(id) && c.groups && c.groups[0] && c.groups[0].segs[0]) t = c.groups[0].segs[0].h.replace(/<[^>]+>/g, '');
  if (t && t === t.toUpperCase() && /[A-Z]{4}/.test(t)) t = t.charAt(0) + t.slice(1).toLowerCase();
  return t;
}
/* afgeleide data: termijnen die lopen vanaf bekendmaking of inwerkingtreding van uitvoeringshandelingen */
const AFGJ = JSON.parse(document.getElementById('afgeleid').textContent);
const isoAdd = (iso, days, months) => { const [y, m, d] = iso.split('-').map(Number); const x = new Date(Date.UTC(y, m - 1 + (months || 0), d + (days || 0))); return x.toISOString().slice(0, 10); };
const AFG = AFGJ.termijnen.map(t => {
  const h = AFGJ.handelingen[t.acts[0]];
  const pb = h.pb, itw = isoAdd(h.pb, h.itw), start = t.vanaf === 'pb' ? pb : itw;
  return Object.assign({}, t, {pb, itw, start, v: isoAdd(start, 0, t.mnd), k: 'd', afg: true});
});
const AFGBY = {}; AFG.forEach(x => AFGBY[x.at] = x);
const fmtD = iso => new Date(iso + 'T12:00:00').toLocaleDateString('nl-NL', {day: 'numeric', month: 'long', year: 'numeric'});
const nrsTxt = a => a.length > 1 ? a.slice(0, -1).join(', ') + ' en ' + a[a.length - 1] : a[0];
function afgCalc(x) {
  const per = x.mnd % 12 === 0 && x.mnd >= 36 ? (x.mnd / 12) + ' jaar' : x.mnd + ' maanden';
  return x.vanaf === 'pb'
    ? `Afgeleid: ${per} na de bekendmaking van ${esc(x.grond)} op ${fmtD(x.pb)}.`
    : `Afgeleid: ${per} na de inwerkingtreding van ${esc(x.grond)} (${esc(nrsTxt(x.acts))}). Die zijn bekendgemaakt op ${fmtD(x.pb)} en op ${fmtD(x.itw)} in werking getreden.`;
}
const ARF = JSON.parse(document.getElementById('arf').textContent);
const UIDS_L = D.units.map(u => u.id).sort((a, b) => b.length - a.length);
const unitOfT = x => UIDS_L.find(id => x === id || x.startsWith(id + '-'));
const ARFU = {}, ARFDA = {};
ARF.hlr.forEach((h, i) => {
  [['x', h.x], ['o', h.o]].forEach(([kind, lst]) => lst.forEach(tg => {
    if (tg[0] === 'r') { const u = unitOfT(tg[1]); if (!u) return; const m = ARFU[u] = ARFU[u] || new Map(); if (!m.has(i) || kind === 'x') m.set(i, kind); }
    else { const k = tg[1] + '|' + (tg[2] || ''); const m = ARFDA[k] = ARFDA[k] || new Map(); if (!m.has(i) || kind === 'x') m.set(i, kind); }
  }));
});
const UX = ARF.ux;
function uxUnitN(uid) { const r = UX.u[uid]; if (!r) return 0; const s = new Set(); r.forEach(x => x[2].forEach(y => s.add(y[0]))); return s.size; }
function uxBtnDoc(did, aid) { const r = UX.d[did + '|' + aid]; return r ? `<button class="abtn arfx" data-arfx="d:${did}|${aid}" title="Paragrafen uit de ARF-hoofdtekst die dit artikel toelichten (eigen koppeling, niet bindend)">ARF-uitleg <b>${r.length}</b></button>` : ''; }
function arfBtnDoc(did, aid) { const m = ARFDA[did + '|' + aid]; return m && m.size ? `<button class="abtn arf" data-arfd="${did}|${aid}" title="High-level requirements uit de ARF die aan dit artikel zijn gekoppeld (niet bindend)">ARF <b>${m.size}</b></button>` : ''; }
/* ---------- definitions ---------- */
/* In de verordening en de uitvoeringshandelingen zijn de begrippen bij het bouwen bepaald (bouw/definities_eidas.py): in de tekst staat
   <span data-def="r12"> (begrip 12 van de verordening) of "e3" (begrip 3 van de handeling zelf). zetDefs maakt daar de stippellijn van.
   Alleen in het ARF-tabblad (geen wettekst) zoekt wrapDefs de begrippen zelf op. */
function zetDefs(root, ctx, langOf) {
  root.querySelectorAll('[data-def]').forEach(e => {
    if (e.closest(DEF_SKIP + ',.oldblk,.gone')) return;     // niet in links, koppen en oude tekst
    e.className = 'dft'; e.dataset.dc = ctx; e.dataset.dl = langOf(e.firstChild); e.dataset.di = e.dataset.def; e.tabIndex = 0;
  });
}
function defVan(dc, dl, di) {
  if (/^\d/.test(di)) return defSet(dc, dl).list[+di];
  const eigen = di[0] === 'e', x = (eigen ? DEF.docs[dc][dl] : DEF.reg[dl])[+di.slice(1)];
  return x && Object.assign({doc: eigen ? dc : null}, x);
}
const DEF = JSON.parse(document.getElementById('defs').textContent);
DEF.docs['arf-main'] = {en: ARF.defs, nl: []};
DOCS['arf-main'] = {kind: 'arf', key: 'arf-main', html: ARF.doc.html, toc: ARF.doc.toc, status: 'volledig', file: 'arf' + ARF.meta.ver + ')', pre: '', nrs: []};
const DEFRX = {};
function defSet(ctx, lang) {
  const key = ctx + ':' + lang; if (DEFRX[key]) return DEFRX[key];
  const own = ctx !== 'reg' && DEF.docs[ctx] ? DEF.docs[ctx][lang].map(x => Object.assign({doc: ctx}, x)) : [];
  const seen = new Set(own.map(x => x.t.toLowerCase()));
  const list = own.concat(DEF.reg[lang].filter(x => !seen.has(x.t.toLowerCase())).map(x => Object.assign({doc: null}, x)));
  list.sort((a, b) => b.t.length - a.t.length);
  const re = new RegExp('(?<![\\p{L}\\p{N}-])(?:' + list.map(x => '(' + x.p + ')').join('|') + ')(?![\\p{L}\\p{N}-])', 'giu');
  return DEFRX[key] = {list, re};
}
const DEF_SKIP = 'a,code,pre,sup,h1,h2,h3,h4,h5,h6,del,button,label,mark,.dft,.abtns,.uitv-wrap,.anum,.pn,.langtag,.ol,.delnote,.diffhint,.chap,.secth,.opennote,.dlang,details.preface,.ambadge,.amsum,.amrow,.statusnote,.note';
const ACTTITLE = /electronic\s+identification\s+and\s+trust\s+services\s+for\s+electronic\s+transactions|elektronische\s+identificatie\s+en\s+vertrouwensdiensten\s+voor\s+elektronische\s+transacties/gi;
const QUOTED = /[‘„“"]([^’”"‘„“]{1,160})[’”"]/g;
function wrapDefs(root, ctx, langOf) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {acceptNode: n => (n.nodeValue.length < 3 || n.parentElement.closest(DEF_SKIP)) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
  const nodes = []; while (w.nextNode()) nodes.push(w.currentNode);
  let cnt = 0;
  // alleen de eerste keer in elk lid krijgt een begrip een stippellijn (besluit 19 december 2026). De tekst met en zonder
  // wijzigingen (.vd en .vc) staat allebei in de pagina en telt apart: wat nu niet te zien is, telt niet mee.
  const gezien = new Map();
  const lidVan = n => { const e = n.parentElement, k = e.closest('.par') || e.closest('p,li,td,.pp') || e; if (!gezien.has(k)) gezien.set(k, {beide: new Set(), vc: new Set(), vd: new Set()}); return gezien.get(k); };
  nodes.forEach(n => {
    const lang = langOf(n), S = defSet(ctx, lang), s = n.nodeValue;
    S.re.lastIndex = 0; if (!S.re.test(s)) return; S.re.lastIndex = 0;
    const prot = []; for (const q of s.matchAll(QUOTED)) prot.push([q.index, q.index + q[0].length]);
    for (const q of s.matchAll(ACTTITLE)) prot.push([q.index, q.index + q[0].length]);
    for (const q of s.matchAll(/(^|\s)'([^'\n]{1,120})'(?=\s+means\b)/g)) prot.push([q.index, q.index + q[0].length]);
    const lid = lidVan(n), soort = n.parentElement.closest('.vd') ? 'vd' : n.parentElement.closest('.vc') ? 'vc' : 'beide';
    const frag = document.createDocumentFragment(); let last = 0, m, any = false;
    while ((m = S.re.exec(s))) {
      const a = m.index, b = a + m[0].length;
      if (prot.some(r => a < r[1] && b > r[0])) continue;
      let gi = 1; while (m[gi] === undefined) gi++;
      if (lid.beide.has(gi) || (soort === 'beide' ? lid.vc.has(gi) && lid.vd.has(gi) : lid[soort].has(gi))) continue;
      lid[soort].add(gi);
      if (a > last) frag.appendChild(document.createTextNode(s.slice(last, a)));
      const sp = document.createElement('span'); sp.className = 'dft'; sp.dataset.dc = ctx; sp.dataset.dl = lang; sp.dataset.di = gi - 1; sp.tabIndex = 0;
      sp.textContent = m[0]; frag.appendChild(sp); last = b; any = true; cnt++;
    }
    if (!any) return;
    if (last < s.length) frag.appendChild(document.createTextNode(s.slice(last)));
    n.parentNode.replaceChild(frag, n);
  });
  return cnt;
}
const langOfText = n => n.parentElement.closest('.nl') ? 'nl' : 'en';
/* taal van de tekst: de pagina is Nederlands (html lang="nl"), de wettekst staat in elementen met klasse en of nl.
   Ook voor alles wat later wordt toegevoegd, zodat een schermlezer de tekst in de goede taal uitspreekt. Gelijk aan de lezer. */
const zetTaal = root => {
  if (root.nodeType !== 1) return;
  const els = root.matches('.en,.nl') ? [root, ...root.querySelectorAll('.en,.nl')] : root.querySelectorAll('.en,.nl');
  els.forEach(e => { const t = e.classList.contains('nl') ? 'nl' : 'en'; if (e.lang !== t) e.lang = t; });
};
new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(zetTaal))).observe(document.documentElement, {childList: true, subtree: true});
window.__defs = {defSet, wrapDefs, langOfText};

/* ---------- render text ---------- */
function chipHtml(nr, role) {
  const a = A[nr]; if (!a) return '';
  const cls = role === 'z' ? 'z' : (a.repealedBy ? 'old' : (a.amends ? 'amd' : ''));
  const t = role === 'z' ? 'Zie ook' : '';
  return `<button class="chip ${cls}" data-act="${a.nr}" title="${esc(a.type + ' ' + a.nr + (t ? ' (' + t.toLowerCase() + ')' : ''))}"><code>${a.code}</code>${esc(a.short)}</button>`;
}
function actsRow(list) {
  if (!list || !list.length) return '';
  const g = list.filter(x => x[1] === 'g'), z = list.filter(x => x[1] === 'z');
  let h = '';
  if (g.length) h += `<div class="uitv"><span class="lbl">Uitgewerkt in</span>${g.map(x => chipHtml(x[0], 'g')).join('')}</div>`;
  if (z.length) h += `<div class="uitv"><span class="lbl">Zie ook</span>${z.map(x => chipHtml(x[0], 'z')).join('')}</div>`;
  return h;
}
function dv(s) { return s.hd ? `<span class="vc">${s.h}</span><span class="vd">${s.hd}</span>` : s.h; }
/* Een weergave voor beide talen. Alleen wat in het Publicatieblad per taal verschilt, verschilt hier:
   het label van een punt ((a) tegenover a)) en het nummer van een lid of definitie ((5a) en 1a. tegenover 5 bis. en 1 bis.). */
function segsHtml(segs, nl) {
  let h = '';
  segs.forEach(s => {
    if (s.del) { h += `<div class="delnote inl">[onderdeel geschrapt bij 2024/1183]</div>`; return; }
    const m = s.s && s.s !== 'B' ? ' m-' + s.s : '';
    const tip = m ? ` title="${STL[s.s] || ''}"` : '';
    if (s.l || s.cont) {
      const lab = !s.l ? '' : (s.l === '—' || s.l === '–') ? '—' : nl ? (/^\d+$/.test(s.l) ? s.l + '.' : s.l + ')') : `(${s.l})`;
      h += `<div class="pt d${Math.max(1, s.d)}${s.cont ? ' cont' : ''}${m}"${tip}><span class="pl">${lab}</span><div>${dv(s)}</div></div>`;
    } else h += `<div class="seg lead${m}"${tip}>${dv(s)}</div>`;
  });
  return h;
}
/* alinea's van een lid: de Engelse gegevens hebben ze als blokken (p.b), de Nederlandse als een rij (g.segs)
   waarin elke volgende alinea op lidniveau een nieuw blok begint */
function blocksOf(x) {
  if (x.b) return x.b;
  const out = [];
  x.segs.forEach((s, j) => { if (!j || (!s.l && !s.cont && !s.del && !s.d)) out.push([]); out[out.length - 1].push(s); });
  return out;
}
/* nummer in de kantlijn; de Latijnse toevoeging (bis, ter) staat eronder, zodat de kolom in beide talen even breed is */
function parNum(x, nl) {
  if (!x.n) return '';
  if (!nl) return x.k === 'd' ? `(${esc(x.n)})` : esc(x.n) + '.';
  const m = /^(\S+)\s+(.+)$/.exec(x.n);
  return m ? `${esc(m[1])}<small>${esc(m[2])}.</small>` : esc(x.n) + '.';
}
function parHtml(x, lang, uid, i, id) {
  const nl = lang === 'nl', num = parNum(x, nl);
  const cb = uid ? RL.citeKnop(`data-cu="${uid}" data-ci="${i}"`, 'Citeer deze bepaling') : '';
  const ob = x.oldBlock ? `<div class="oldblk"><span class="ol">${nl ? 'Tekst 2014, vervangen' : 'Text 2014, replaced'}</span><del>${x.oldBlock}</del></div>` : '';
  return `<div class="par ${lang}${x.k === 'd' ? ' def' : ''}"><div class="pn">${id && num ? `<a class="pn" href="#${id}" title="Link naar dit onderdeel">${num}</a>` : num}${cb}</div><div class="pb"><div class="langtag">${nl ? 'NL' : 'EN'}</div>${ob}${blocksOf(x).map(b => `<div class="blk">${segsHtml(b, nl)}</div>`).join('')}</div></div>`;
}
const nlPar = (g, uid, i, id) => parHtml(g, 'nl', uid, i, id);
const adrRow = () => '';
function unitHtml(u) {
  const nRec = u.recN.length + u.recO.length;
  const nAct = u.acts.length;
  let h = `<article class="art" id="${u.id}" data-st="${u.st}" data-acts="${nAct}">`;
  const N = NLD.cons[u.id];
  h += `<div class="ah"><div class="anum"><a class="self" href="#${u.id}"><span class="en">${u.annex ? esc(u.num) : 'Article ' + esc(u.num)}</span>${N ? `<span class="nl">${esc(N.label)}</span>` : ''}</a>`;
  h += `<span class="pill ${u.st}">${STL[u.st]}</span>`;
  if (u.st === 'B' && u.tst === 'R') h += `<span class="pill R">Titel vervangen</span>`;
  h += `</div>${N ? `<div class="anum2"><a class="self" href="#${u.id}">${esc(N.label)}</a></div>` : ''}<div class="abtns">`;
  if (nRec) h += `<button class="abtn rec" data-rec="${u.id}" title="Overwegingen bij dit artikel">Overwegingen <b>${nRec}</b></button>`;
  const nUx = uxUnitN(u.id);
  if (nUx) h += `<button class="abtn arfx" data-arfx="u:${u.id}" title="Paragrafen uit de ARF-hoofdtekst die dit artikel toelichten (eigen koppeling, niet bindend)">ARF-uitleg <b>${nUx}</b></button>`;
  const nRef = (EX.refs.en[u.id] || []).length;
  if (nRef) h += `<button class="abtn ref" data-refs="${u.id}" title="Waar wordt naar dit ${u.annex ? 'onderdeel' : 'artikel'} verwezen, in de verordening en in de uitvoeringshandelingen">Verwezen vanuit <b>${nRef}</b></button>`;
  const nArf = ARFU[u.id] ? ARFU[u.id].size : 0;
  if (nArf) h += `<button class="abtn arf" data-arfu="${u.id}" title="High-level requirements uit de ARF die aan dit artikel zijn gekoppeld (niet bindend)">ARF <b>${nArf}</b></button>`;
  const tv = (plain, hd) => hd ? `<span class="vc">${esc(plain)}</span><span class="vd">${hd}</span>` : esc(plain);
  h += `</div><h2 class="at"><span class="en">${tv(u.title, u.titleHd)}</span>${N ? `<span class="nl">${tv(N.title || '', N.titleHd)}</span>` : ''}</h2></div>`;
  if (u.st === 'R') h += `<div class="diffhint">Vergeleken met de tekst van 2014: <ins>nieuw</ins> <del>vervallen</del>. Onderdelen met een groene balk zijn in hun geheel nieuw.</div>`;
  if (u.st === 'I') h += `<div class="diffhint">Dit artikel is in zijn geheel ingevoegd bij 2024/1183 en bestond niet in 2014.</div>`;
  const enPar = (p, i) => parHtml(p, 'en', u.id, i, p.id);
  const extras = p => { let x = actsRow(p.acts); if (p.open) x += `<div class="opennote">○ ${esc(p.open)}</div>`; const af = p.id && AFGBY[p.id]; if (af) x += `<div class="dlhint"><span class="lbl">Termijn</span><b>${fmtD(af.v)}</b><span class="afgtag" title="${esc(afgCalc(af).replace(/<[^>]+>/g, ''))}">afgeleid</span><a href="#view/dl">naar Termijnen</a></div>`; return x ? `<div class="uitv-wrap">${x}</div>` : ''; };
  if (N && N.ok) {
    u.paras.forEach((p, i) => {
      if (p.k === 'x') { h += `<div class="delnote">[lid geschrapt bij ${p.by === 'M1' ? 'Richtlijn (EU) 2022/2555' : '2024/1183'}]</div>` + (p.gone || p.goneNl ? `<div class="gone">${p.gone ? `<div class="en"><span class="ol">Geschrapte tekst (2014)</span><del>${p.gone}</del></div>` : ''}${p.goneNl ? `<div class="nl"><span class="ol">Geschrapte tekst (2014)</span><del>${p.goneNl}</del></div>` : ''}</div>` : ''); return; }
      const g = N.groups[N.rows[i]];
      h += `<div class="pp"${p.id ? ` id="${p.id}"` : ''}>` + adrRow(u, p) + enPar(p, i) + (g ? nlPar(g, u.id, i, p.id) : '') + extras(p) + `</div>`;
    });
  } else {
    h += `<div class="pp unit"><div class="en">`;
    u.paras.forEach((p, i) => {
      if (p.k === 'x') { h += `<div class="delnote">[lid geschrapt bij ${p.by === 'M1' ? 'Richtlijn (EU) 2022/2555' : '2024/1183'}]</div>` + (p.gone || p.goneNl ? `<div class="gone">${p.gone ? `<div class="en"><span class="ol">Geschrapte tekst (2014)</span><del>${p.gone}</del></div>` : ''}${p.goneNl ? `<div class="nl"><span class="ol">Geschrapte tekst (2014)</span><del>${p.goneNl}</del></div>` : ''}</div>` : ''); return; }
      h += `<div class="pp"${p.id ? ` id="${p.id}"` : ''}>` + adrRow(u, p) + enPar(p, i) + extras(p) + `</div>`;
    });
    h += `</div>`;
    if (N) h += `<div class="nl">${N.groups.map(g => nlPar(g)).join('')}</div>`;
    h += `</div>`;
  }
  if (u.lvlActs && u.lvlActs.length) h += `<div style="margin-left:2.4em">${actsRow(u.lvlActs)}</div>`;
  h += `</article>`;
  return h;
}
const GOTO_HTML = '<div class="goto"><input id="goto" type="text" inputmode="search" autocomplete="off" spellcheck="false" placeholder="Ga naar artikel of onderwerp" aria-label="Ga naar artikel: een nummer zoals 5a, 45e lid 2 of bijlage II, of een woord uit de titel"><kbd title="Sneltoets">/</kbd></div><div class="gotohint" id="gotohint"></div>';
const CHEV = '<svg class="chev" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 3.5 5 6.5 8 3.5"/></svg>';
let html = '', tocH = GOTO_HTML + '<div class="toctools"><button type="button" data-tocall="close" title="Alle hoofdstukken en afdelingen inklappen">Alles inklappen</button><button type="button" data-tocall="open" title="Alles uitklappen">Alles uitklappen</button></div>', lastCh = null, lastSec = null, tocCh = false, tocSec = false;
const CHNL = {'CHAPTER I': 'Algemene bepalingen', 'CHAPTER II': 'Elektronische identificatie', 'CHAPTER III': 'Vertrouwensdiensten', 'CHAPTER IV': 'Elektronische documenten', 'CHAPTER IVa': 'Governancekader', 'CHAPTER V': 'Bevoegdheidsdelegaties en uitvoeringsbepalingen', 'CHAPTER VI': 'Slotbepalingen'};
const SECNL = {'CHAPTER II|SECTION 1': 'Europese portemonnee voor digitale identiteit', 'CHAPTER II|SECTION 2': 'Stelsels voor elektronische identificatie',
  'CHAPTER III|SECTION 1': 'Algemene bepalingen', 'CHAPTER III|SECTION 2': 'Niet-gekwalificeerde vertrouwensdiensten', 'CHAPTER III|SECTION 3': 'Vertrouwensdiensten',
  'CHAPTER III|SECTION 4': 'Elektronische handtekeningen', 'CHAPTER III|SECTION 5': 'Elektronische zegels', 'CHAPTER III|SECTION 6': 'Elektronisch tijdstempel',
  'CHAPTER III|SECTION 7': 'Diensten voor elektronisch aangetekende bezorging', 'CHAPTER III|SECTION 8': 'Authenticatie van websites', 'CHAPTER III|SECTION 9': 'Elektronische attestering van attributen',
  'CHAPTER III|SECTION 10': 'Elektronische archiveringsdiensten', 'CHAPTER III|SECTION 11': 'Elektronische registers'};
U.forEach(u => {
  const ch = u.annex ? 'ANNEXES' : u.ch;
  if (ch !== lastCh) {
    lastCh = ch; lastSec = null;
    const v = u.annex ? 'Annexes' : u.cht;
    html += `<div class="chap" id="ch-${esc(ch).replace(/\s+/g, '-')}"><div class="k">${u.annex ? '' : `<span class="en">${esc(ch)}</span><span class="nl">${esc(ch.replace('CHAPTER', 'Hoofdstuk').replace(/^(Hoofdstuk [IVX]+)a$/, '$1 bis'))}</span>`}</div><div class="v"><span class="en">${esc(v)}</span><span class="nl">${esc(u.annex ? 'Bijlagen' : (CHNL[ch] || v))}</span></div></div>`;
    if (tocSec) tocH += '</div></div>'; if (tocCh) tocH += '</div></div>'; tocSec = false; tocCh = true;
    tocH += `<div class="tg ch" data-g="${esc(ch)}"><button type="button" class="tgh" aria-expanded="true">${CHEV}<span class="tgt">${u.annex ? '<span class="en">Annexes</span><span class="nl">Bijlagen</span>' : `<span class="en" title="${esc(ch.replace('CHAPTER', 'Chapter'))}"><b>${esc(ch.replace('CHAPTER ', ''))}</b>${esc(cap((u.cht || '').toLowerCase()))}</span><span class="nl" title="${esc(ch.replace('CHAPTER', 'Hoofdstuk').replace(/^(Hoofdstuk [IVX]+)a$/, '$1 bis'))}"><b>${esc(ch.replace('CHAPTER ', '').replace(/^([IVX]+)a$/, '$1 bis'))}</b>${esc(CHNL[ch] || cap((u.cht || '').toLowerCase()))}</span>`}</span><span class="tgc"></span></button><div class="tgb">`;
  }
  if (!u.annex && u.sec !== lastSec) {
    lastSec = u.sec;
    if (tocSec) { tocH += '</div></div>'; tocSec = false; }
    if (u.sec) {
      html += `<div class="secth"><span class="sg en"><span class="sk">${esc(u.sec.replace('SECTION', 'Section'))}</span><span class="sv">${esc(cap(u.sect))}</span></span><span class="sg nl"><span class="sk">${esc(u.sec.replace('SECTION', 'Afdeling'))}</span><span class="sv">${esc(SECNL[ch + '|' + u.sec] || cap(u.sect))}</span></span></div>`;
      tocH += `<div class="tg sec" data-g="${esc(ch + '|' + u.sec)}"><button type="button" class="tgh" aria-expanded="true">${CHEV}<span class="tgt"><span class="en">${esc(u.sec.replace('SECTION', 'Section'))} · ${esc(cap(u.sect))}</span><span class="nl">${esc(u.sec.replace('SECTION', 'Afdeling'))} · ${esc(SECNL[ch + '|' + u.sec] || cap(u.sect))}</span></span><span class="tgc"></span></button><div class="tgb">`; tocSec = true;
    }
  }
  if (u.pre && u.pre.length) html += `<div class="delnote" style="margin:14px 0 0">[Artikelen 17 en 18 geschrapt bij 2024/1183, zie nu artikelen <a class="xref" href="#art-46b">46b</a> en <a class="xref" href="#art-46d">46d</a>. Artikel 19 geschrapt bij Richtlijn (EU) 2022/2555 (NIS2).]</div>`;
  if (u.goneArts && u.goneArts.length) html += `<div class="gonearts"><div class="en"><span class="ol">Geschrapte artikelen (tekst 2014)</span>${u.goneArts.map(a => `<h4><del>Article ${a.n} · ${esc(a.t)}</del></h4><del>${a.h}</del>`).join('')}</div><div class="nl"><span class="ol">Geschrapte artikelen (tekst 2014)</span>${(u.goneArtsNl || []).map(a => `<h4><del>Artikel ${a.n} · ${esc(a.t)}</del></h4><del>${a.h}</del>`).join('')}</div></div>`;
  html += unitHtml(u);
  const n = u.annex ? u.num.replace('ANNEX ', '') : u.num;
  const nNl = !u.annex && NLD.cons[u.id] ? NLD.cons[u.id].label.replace(/^Artikel\s+/, '').replace(/\.$/, '') : n;
  tocH += `<a href="#${u.id}" data-u="${u.id}"><span class="dot ${u.st}" title="${STL[u.st]}"></span><span class="n">${nNl !== n ? `<span class="en">${esc(n)}</span><span class="nl">${esc(nNl.replace(/\s.*$/, ''))}<small>${esc(nNl.replace(/^\S+\s*/, ''))}</small></span>` : esc(n)}</span><span class="t"><span class="en" title="${esc(u.title)}">${esc(u.title)}</span>${NLD.cons[u.id] ? `<span class="nl" title="${esc(nlTocTitle(u.id))}">${esc(nlTocTitle(u.id))}</span>` : ''}</span><span class="c">${u.acts.length ? u.acts.length : ''}</span></a>`;
});
if (tocSec) tocH += '</div></div>'; if (tocCh) tocH += '</div></div>';
// de drie keuzes over wijzigingen achter een knop, gelijk aan de lezer (RL.wijzMenu in bouw/gedeeld/gedeeld.js)
$('#wmplek').outerHTML = RL.wijzMenu.html('Wijzigingen', 'alleen gewijzigd', [
  {id: 'optMark', aan: true, streep: true, tekst: 'Gewijzigde tekst markeren', uitleg: 'Streep bij wat 2024/1183 heeft ingevoegd of gewijzigd'},
  {id: 'optDiff', tekst: 'Vergelijken met 2014', uitleg: 'Nieuwe woorden groen, vervallen woorden doorgehaald'},
  {id: 'optOnly', filter: true, tekst: 'Alleen gewijzigde artikelen', uitleg: 'Verbergt artikelen die 2024/1183 niet heeft geraakt'},
]);
$('#text').innerHTML = html;
zetDefs($('#text'), 'reg', langOfText);
$('#toc').innerHTML = tocH;
$('#fns').innerHTML = '<b>Voetnoten bij de geconsolideerde tekst</b><ol>' + Object.keys(D.fn).map(k => `<li id="fn-${k}">${D.fn[k]}</li>`).join('') + '</ol>';

/* stats */
const nArt = U.filter(u => !u.annex).length;
const nI = U.filter(u => u.st === 'I').length, nR = U.filter(u => u.st === 'R').length;
const actsIn = D.acts.filter(a => !a.repealedBy).length;
$('#stats').innerHTML = `${nArt} artikelen en 7 bijlagen · ${nI} ingevoegd en ${nR} gewijzigd bij 2024/1183 · ${actsIn} uitvoeringshandelingen · ${Object.keys(D.recN).length + Object.keys(D.recO).length} overwegingen`;
/* gewijzigd sinds vorige stand */
const STAND = JSON.parse(document.getElementById('standdata').textContent);
(() => {
  const fd = iso => new Date(iso + 'T12:00:00').toLocaleDateString('nl-NL', {day: 'numeric', month: 'long', year: 'numeric'});
  const it = x => `<li><span class="sd">${fd(x.d)}</span><span class="st ${x.soort === 'Regelgeving' ? 'reg' : 'lv'}">${esc(x.soort)}</span><span class="sw">${x.wat}</span></li>`;
  const L = STAND.items.slice().sort((a, b) => b.d.localeCompare(a.d));
  $('#stand').innerHTML = `<ul>${L.map(it).join('')}</ul>`;
  $('#overhelp').innerHTML = document.getElementById('helptxt').innerHTML;
})();

/* ---------- panel ---------- */
let lastPanel = null;
let PKIND = null;
const LOSPANEL = ['Hulp']; // panelen die niet bij een weergave horen en bij wisselen dichtgaan
function panelSync() {}
// openen, sluiten, kruisje en Escape: RL.paneel in bouw/gedeeld/gedeeld.js
function openPanel(kind, title, body) { PKIND = kind; RL.paneel.open(kind, title, body, null, true); panelSync(); }
function closePanel() { RL.paneel.sluit(); }
RL.paneel.naSluiten(panelSync);
$('#helpBtn').onclick = () => openPanel('Hulp', 'Zo werkt de leesversie', document.getElementById('helptxt').innerHTML + RL.feedbackHulp());
document.addEventListener('keydown', e => { if (e.key === 'Escape') document.body.classList.remove('toc-open'); });

function refLink(r) {
  const m = r.match(/^(\d+[a-z]{0,2})(?:\((\d+[a-z]?)\))?$/);
  if (!m) return esc(r);
  const art = m[1], par = m[2];
  let id = par ? `art-${art}-${par}` : `art-${art}`;
  if (!document.getElementById(id)) id = `art-${art}`;
  if (!document.getElementById(id)) return `Art. ${esc(r)} <span class="tag off">geschrapt</span>`;
  return `<a class="xref" href="#${id}">Art. ${esc(r)}</a>`;
}
// EUR-Lex-link van een handeling: de versie die de pagina toont (test_browser.py). DOCS[id].tekst is het nummer van de
// geconsolideerde versie; staat het vinkje Geconsolideerd uit, dan gaat de link naar de oorspronkelijke tekst.
function eurLex(a) {
  const id = 'cir-' + a.nr.replace('/', '-'), v = (DOCS[id] || {}).tekst;
  return v && (CONSON || !CONS[id]) ? { url: `https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:${v}`, naam: 'Geconsolideerde versie op EUR-Lex' }
                                    : { url: a.eli.replace(/\/eng$/, '/nld'), naam: 'Officiële tekst op EUR-Lex' };
}
function actPanel(nr) {
  const a = A[nr];
  let b = `<p class="ent">“${esc(a.type === 'Uitvoeringsverordening' ? 'Commission Implementing Regulation' : 'Commission Implementing Decision')} (EU) ${a.nr} of ${a.date.split('-').reverse().join('-').replace(/^(\d{4})-(\d\d)-(\d\d)$/, (m, y, mo, d) => `${+d} ${['January','February','March','April','May','June','July','August','September','October','November','December'][+mo - 1]} ${y}`)} laying down rules for the application of Regulation (EU) No 910/2014 ${esc(a.en)}”</p>`;
  b += `<p class="desc">${esc(a.nl)}</p>`;
  const x = AX[a.nr] || {};
  b += `<div class="btnrow">` + (x.doc ? `<a class="btnlink solid" href="#doc/${x.doc}">Lees de tekst</a>` : '') + `<span class="tstat ${x.tstatus}"><i class="tdot ${x.tstatus}"></i>${TST[x.tstatus] || ''}</span></div>`;
  b += `<dl class="kv">`;
  b += `<dt>Vastgesteld</dt><dd>${a.date.replace(/-/g, '-')}</dd>`;
  b += `<dt>Grondslag</dt><dd>${a.basis.map(refLink).join(', ')}<br><span class="tag ${a.chk ? 'ok' : 'warn'}">${a.chk ? 'getoetst aan preambule' : 'afgeleid uit titel en artikel 1'}</span></dd>`;
  if (a.at && a.at.length) b += `<dt>Zie ook</dt><dd>${a.at.map(refLink).join(', ')}</dd>`;
  let st = '';
  if (a.repealedBy) st += `<span class="tag off">ingetrokken</span> bij <a class="xref" data-act="${a.repealedBy}" href="javascript:void 0">${A[a.repealedBy] ? A[a.repealedBy].code : a.repealedBy}</a>`;
  else if (a.amends) st += `<span class="tag">wijzigingshandeling</span>`;
  else st += `<span class="tag ok">van kracht</span>`;
  if (a.era === 1 && !a.repealedBy) st += `<br><span style="font-size:12.5px;color:var(--muted)">Vastgesteld onder eIDAS 1. Volgens EUR-Lex van kracht (gecontroleerd op 31 oktober 2026).</span>`;
  b += `<dt>Status</dt><dd>${st}</dd>`;
  if (a.amends) b += `<dt>Wijzigt</dt><dd>${a.amends.map(n => `<a class="xref" data-act="${n}" href="javascript:void 0">${A[n] ? A[n].code : n}</a>`).join(', ')}</dd>`;
  if (a.amendedBy) b += `<dt>Gewijzigd bij</dt><dd>${a.amendedBy.map(n => `<a class="xref" data-act="${n}" href="javascript:void 0">${A[n] ? A[n].code : n}</a>`).join(', ')}</dd>`;
  if (a.repeals) b += `<dt>Trekt in</dt><dd>${a.repeals.map(n => `<a class="xref" data-act="${n}" href="javascript:void 0">${A[n] ? A[n].code : n}</a>`).join(', ')}</dd>`;
  const ek = Object.keys(x.etsi || {}), cvk = cvKeys(a.nr);
  b += `<dt>ETSI-normen</dt><dd>${ek.length || cvk.length ? `<div class="echips">${normChips(a.nr)}</div>${normNote(a.nr)}` : '<span style="color:var(--muted)">' + (x.etsiUnknown ? esc(x.etsiUnknown) : (x.tstatus === 'geen' ? 'Onbekend: tekst niet beschikbaar in deze leesversie.' : 'Geen ETSI-verwijzing in de tekst.')) + '</span>'}${x.etsiSec ? '<br><span class="tag warn">afgeleid uit secundaire bron (docs.igrant.io), niet getoetst</span>' : ''}</dd>`;
  b += `</dl>`;
  b += `<a class="btnlink" href="${eurLex(a).url}" target="_blank" rel="noopener">${eurLex(a).naam} <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 3H3v10h10v-3M9 2h5v5M14 2 7 9"/></svg></a>`;
  openPanel(a.type, `${a.code} <span style="font-weight:400;color:var(--muted)">· ${esc(a.short)}</span>`, b);
}
function echip(k, vers) {
  const e = ETSI[k]; if (!e) return '';
  const v = (vers && vers.length) ? `<small>V${vers.join(', V')}</small>` : '';
  return `<button class="echip${e.doc ? ' in' : ''}" data-etsi="${esc(k)}" title="${esc(e.desc || k)}">${esc(k)}${v}</button>`;
}
function etsiPanel(k) {
  const e = ETSI[k];
  let b = e.title ? `<p class="ent">${esc(e.title)}</p>` : '';
  if (e.desc) b += `<p class="desc">${esc(e.desc)}</p>`;
  b += `<div class="btnrow">` + (e.doc ? `<a class="btnlink solid" href="#doc/${e.doc}">Lees de tekst</a>` : '') + `<a class="btnlink" href="${e.url}" target="_blank" rel="noopener">Op etsi.org ↗</a></div>`;
  b += `<dl class="kv"><dt>Volledige tekst</dt><dd>${e.doc ? `ja, V${e.ver} (${e.vdate})` : 'nee'}</dd>`;
  b += `<dt>Verwezen vanuit</dt><dd>${e.refs.length ? e.refs.map(r => {
      const mism = e.doc && r.v.length && !r.v.includes(e.ver);
      const vv = vvTxt(r.nr, k);
      return `<div${vv ? ' class="vvref"' : ''}><a class="xref" data-act="${r.nr}" href="#">${A[r.nr].code}</a>${vv ? ` <span class="tag">${esc(vv)}</span>` : ''} ${r.v.length ? 'V' + r.v.join(', V') : '<span style="color:var(--faint)">geen versie</span>'}${mism ? ` <span class="vwarn" title="De leesversie bevat V${e.ver}">≠ leesversie</span>` : ''}${r.sec ? ' <span class="tag warn">secundair</span>' : ''}</div>`; }).join('') : '<span style="color:var(--muted)">Geen handeling in de inventarisatie</span>'}</dd></dl>`;
  const cvs = Object.keys(CREF).filter(nr => CREF[nr][k] && !e.refs.some(r => r.nr === nr));
  if (cvs.length) b += `<p class="note">Staat ook in de geconsolideerde tekst van ${cvs.map(nr => `<a class="xref" data-act="${nr}" href="#">${A[nr].code}</a> (${esc(cvTxt(nr, k).replace(/ \(geconsolideerde tekst\)$/, ''))})`).join(', ')}. De wijzigingshandeling voegde de verwijzing in; de oorspronkelijke tekst noemt deze norm niet.</p>`;
  if (e.doc && e.refs.some(r => r.v.length && !r.v.includes(e.ver))) b += `<p class="note">Let op: een of meer handelingen verwijzen naar een andere versie dan de versie in deze leesversie (V${e.ver}).</p>`;
  openPanel('ETSI-norm', `ETSI ${esc(k)}`, b);
}
function recText(set, n) {
  const en = (set === 'N' ? D.recN : D.recO)[n] || '', nl = (set === 'N' ? NLD.recN : NLD.recO)[n] || '';
  return `<p class="en">${en}</p><p class="nl">${nl}</p>`;
}
function recItem(set, n, selfId) {
  const txt = recText(set, n);
  const others = (D.rev[set][n] || []).filter(id => id !== selfId);
  return `<div class="rc"><div class="rn">(${n})</div>${txt}${others.length ? `<div class="also">Ook gekoppeld aan: ${others.map(id => `<a href="#${id}">${unitLabel(byId[id])}</a>`).join('')}</div>` : ''}</div>`;
}
function recPanel(id) {
  const u = byId[id]; lastPanel = () => recPanel(id);
  let b = `<p class="note">Eigen koppeling op inhoud, niet officieel. De overwegingen van 910/2014 horen bij de oorspronkelijke tekst.</p>`;
  if (u.recNote) b += `<p class="note">${esc(u.recNote)}</p>`;
  if (u.recN.length) b += `<div class="rgrp">Verordening (EU) 2024/1183 · ${u.recN.length}</div>` + u.recN.slice().sort((a, b) => a - b).map(n => recItem('N', String(n), id)).join('');
  if (u.recO.length) b += `<div class="rgrp">Verordening (EU) 910/2014 · ${u.recO.length}</div>` + u.recO.slice().sort((a, b) => a - b).map(n => recItem('O', String(n), id)).join('');
  openPanel('Overwegingen', `${u.annex ? esc(u.num) : 'Article ' + esc(u.num)} <span style="font-weight:400;color:var(--muted)">· ${esc(u.title)}</span>`, b);
}
function uactsPanel(id) {
  const u = byId[id];
  let b = `<p class="note">Handelingen die op een lid van dit artikel zijn gebaseerd, of die er inhoudelijk bij horen ("zie ook"). Klik voor details.</p>`;
  b += u.acts.map(nr => { const a = A[nr]; return `<div class="arow" data-act="${a.nr}" style="grid-template-columns:8.5em 1fr"><div class="nr">${a.code}<small>${a.date}</small></div><div class="tt">${esc(a.short)}<small>${esc(a.nl)}</small></div></div>`; }).join('');
  openPanel('Uitvoering', `Article ${esc(u.num)} <span style="font-weight:400;color:var(--muted)">· ${esc(u.title)}</span>`, b);
}

document.addEventListener('click', e => {
  const lk = e.target.closest('a[href]');
  const plain = lk && !lk.hasAttribute('data-act') && !lk.hasAttribute('data-etsi') && lk.getAttribute('href') !== '#';
  const c = !plain && e.target.closest('[data-act]'); if (c) { e.preventDefault(); actPanel(c.dataset.act); return; }
  const et = !plain && e.target.closest('[data-etsi]'); if (et) { e.preventDefault(); etsiPanel(et.dataset.etsi); return; }
  const r = e.target.closest('[data-rec]'); if (r) { recPanel(r.dataset.rec); return; }
  const ua = e.target.closest('[data-uacts]'); if (ua) { uactsPanel(ua.dataset.uacts); return; }
  const rf = e.target.closest('[data-refs]'); if (rf) { refsPanel(rf.dataset.refs); return; }
  const ufx = e.target.closest('[data-arfx]'); if (ufx) { uxPanel(ufx.dataset.arfx); return; }
  const afu = e.target.closest('[data-arfu]'); if (afu) { arfPanel('u', afu.dataset.arfu); return; }
  const afd = e.target.closest('[data-arfd]'); if (afd) { arfPanel('d', afd.dataset.arfd); return; }
  const afi = e.target.closest('[data-arfid]'); if (afi) { e.preventDefault(); arfOpen({id: afi.dataset.arfid}); return; }
  const afs = e.target.closest('[data-arfscope]'); if (afs) { e.preventDefault(); arfOpen({scope: afs.dataset.arfscope}); return; }
  const x = e.target.closest('a[href^="#"]');
  if (x) {
    const href = x.getAttribute('href');
    if (href === '#') { e.preventDefault(); return; }
    document.body.classList.remove('toc-open');
    if (window.innerWidth <= 1340 && x.closest('#panel')) closePanel();
    if (href === location.hash) { e.preventDefault(); RL.plekLos(); route(); }   // geen hashchange: zelf de leesplek loslaten die het paneel bij sluiten vasthoudt
  }
});

/* ---------- toc groups ---------- */
/* In- en uitklappen, kruimelpad en afkortingen staan in tocnav.js (gedeeld met de leesversie Vennootschapsrichtlijn). */
function markTocOn() { TOCNAV.apply(); }
function applyTocState() { TOCNAV.apply(); }

/* ---------- toc toggle & active ---------- */
$('#tocBtn').onclick = () => { const o = document.body.classList.toggle('toc-open'); $('#tocBtn').setAttribute('aria-expanded', o); };
const tocLinks = {}; document.querySelectorAll('#toc a[data-u]').forEach(a => tocLinks[a.dataset.u] = a);
/* ---------- ga naar artikel of onderwerp (linkerbalk) ---------- */
const gtNorm = x => x.toLowerCase().replace(/[-,·]/g, ' ').replace(/\s+/g, ' ').trim();
function gtParse(v) {
  v = gtNorm(v).replace(/^(artikel|article|art\.?)\s*/, '');
  const an = v.match(/^(?:bijlage|annex)\s*([ivx]+)?$/);
  if (an) return {annex: true, rom: an[1] ? an[1].toUpperCase() : null};
  const ov = v.match(/^(?:overweging|ov\.?|recital|rec\.?)\s*\(?(\d+)\)?$/);
  if (ov) return {ov: ov[1]};
  // 5a, 45e lid 2, 5a(4), 5a(4)(f), 5a lid 4 onder f
  const m = v.match(/^(\d+[a-z]{0,2})(?:\s*(?:lid\s*|paragraph\s*|[.,:]\s*|\s|\()\s*(\d+[a-z]?)\)?)?(?:\s*(?:(?:onderdeel|onder|punt|point)\s*\(?|\()([a-z]{1,4})\)?)?$/);
  if (m) return {nr: m[1], lid: m[2] || null, punt: m[3] || null};
  return {txt: v.length >= 2 ? v : null};
}
const gotoNr = a => a.dataset.u.replace(/^art-/, '');
function gotoMatches(q) {
  const ls = [...document.querySelectorAll('#toc a[data-u]')];
  if (q.annex) return ls.filter(a => a.dataset.u.startsWith('annex') && (!q.rom || a.dataset.u === 'annex-' + q.rom));
  if (q.nr) return ls.filter(a => !a.dataset.u.startsWith('annex') && gotoNr(a).startsWith(q.nr));
  if (q.txt) return ls.filter(a => gtNorm(a.textContent).includes(q.txt));
  return [];
}
function gotoLabel(a) { const id = a.dataset.u; return id.startsWith('annex') ? 'Bijl. ' + id.replace('annex-', '').toUpperCase() : 'Art. ' + gotoNr(a); }
function gotoTitle(a) { const t = a.querySelector('.t'); if (!t) return ''; const s = t.querySelector(LANG === 'nl' ? '.nl' : '.en'); return (s || t).textContent.trim(); }
function gotoOpen(a) {
  let g = a.closest('.tg');
  while (g) { if (g.classList.contains('closed')) { g.classList.remove('closed'); const b = g.querySelector(':scope > .tgh'); if (b) b.setAttribute('aria-expanded', 'true'); } g = g.parentElement.closest('.tg'); }
}
// een overweging: eerst in de set die openstaat (2024 of 2014), anders in de andere; dan ook van set wisselen
function ovSet(n) { const src = x => x === 'N' ? D.recN : D.recO, ander = rset === 'N' ? 'O' : 'N'; return src(rset)[n] ? rset : src(ander)[n] ? ander : null; }
function gotoOv(n) {
  const x = ovSet(n); if (!x) return;
  if (x !== rset) { const b = document.querySelector(`#rtabs button[data-r="${x}"]`); if (b) b.click(); }
  const h = `view/recs/rec-${x}-${n}`; if (location.hash === '#' + h) route(); else location.hash = h;
}
function gotoUpdate() {
  const inp = $('#goto'), hint = $('#gotohint'); if (!inp || !hint) return;
  document.querySelectorAll('#toc a.match, #toc a.exact').forEach(a => a.classList.remove('match', 'exact'));
  const v = inp.value.trim(); if (!v) { hint.innerHTML = ''; return; }
  const q = gtParse(v), ms = gotoMatches(q);
  if (q.ov) { const x = ovSet(q.ov); hint.textContent = x ? `Enter: overweging ${q.ov} (${x === 'N' ? '2024/1183' : '910/2014'})` : 'Niet gevonden'; return; }
  if (q.txt) hint.innerHTML = ms.length ? ms.slice(0, 8).map((a, i) => `<a href="#${a.dataset.u}"${i ? '' : ' class="first"'}><b>${esc(gotoLabel(a))}</b> ${esc(gotoTitle(a))}</a>`).join('') + (ms.length > 8 ? `<span>en nog ${ms.length - 8}</span>` : '') : 'Geen titel gevonden';
  else hint.textContent = ms.length ? '' : 'Niet gevonden';
  const exact = q.nr ? ms.find(a => gotoNr(a) === q.nr) : q.annex && q.rom ? ms[0] : null;
  ms.forEach((a, i) => a.classList.add(q.txt ? (i ? 'match' : 'exact') : a === exact ? 'exact' : 'match'));
  const first = exact || ms[0];
  if (first) { gotoOpen(first); first.scrollIntoView({block: 'nearest'}); }
}
document.addEventListener('input', e => { if (e.target && e.target.id === 'goto') gotoUpdate(); });
document.addEventListener('keydown', e => {
  if (e.target && e.target.id === 'goto') {
    if (e.key === 'Escape') { e.target.value = ''; gotoUpdate(); e.target.blur(); e.stopPropagation(); return; }
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const q = gtParse(e.target.value), ms = gotoMatches(q);
    if (q.ov) { gotoOv(q.ov); return; }
    const t = (q.nr && ms.find(x => gotoNr(x) === q.nr)) || ms[0]; if (!t) return;
    let id = t.dataset.u;
    if (q.lid && document.getElementById(id + '-' + q.lid)) id += '-' + q.lid;
    if (t.classList.contains('hide')) resetFilters();
    PUNT = q.punt;
    if (location.hash === '#' + id) route(); else location.hash = id;
    e.target.select();
    if (window.innerWidth <= 1000) document.body.classList.remove('toc-open');
    return;
  }
  if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey) return;
  const tg = e.target; if (tg && (tg.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(tg.tagName))) return;
  const inp = $('#goto'); if (!inp || $('#v-text').hidden) return;
  e.preventDefault(); document.body.classList.add('toc-open'); inp.focus(); inp.select();
});
let curOn = null;
applyTocState();
const io = new IntersectionObserver(ents => {
  ents.forEach(en => {
    if (en.isIntersecting) {
      const l = tocLinks[en.target.id]; if (!l || l === curOn) return;
      if (curOn) curOn.classList.remove('on'); curOn = l; l.classList.add('on'); markTocOn();
      if (!l.offsetParent) return;
      const toc = $('#toc'); const r = l.getBoundingClientRect(), tr = toc.getBoundingClientRect();
      if (r.top < tr.top + 40 || r.bottom > tr.bottom - 40) toc.scrollTop += r.top - tr.top - tr.height / 3;
    }
  });
}, {rootMargin: '-60px 0px -70% 0px'});
document.querySelectorAll('article.art').forEach(a => io.observe(a));

/* ---------- filters & search ---------- */
const arts = [...document.querySelectorAll('article.art')];
const origHtml = new Map(arts.map(a => [a, a.innerHTML]));
function clearMarks(a) { if (a.dataset.marked) { a.innerHTML = origHtml.get(a); delete a.dataset.marked; } }
function markText(node, re) {
  const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT, {acceptNode: n => n.parentNode.closest('.abtns,.uitv,.anum,.pn') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
  const nodes = []; while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(n => {
    if (!re.test(n.nodeValue)) return; re.lastIndex = 0;
    const span = document.createElement('span');
    span.innerHTML = esc(n.nodeValue).replace(re, m => `<mark>${m}</mark>`);
    n.parentNode.replaceChild(span, n); re.lastIndex = 0;
  });
}
let qTimer;
let ROL = null;
// zoeken: alle treffers markeren, Enter springt naar de volgende (zoals in de algemene lezer);
// filteren op treffer alleen met de knop "Alleen artikelen met treffer"
let HITS = [], HITI = -1;
function applyFilters() {
  const q = ($('#q').value || $('#q2').value || '').trim();
  const only = $('#optOnly').checked, onlyActs = $('#optActs').checked, onlyHits = $('#optHits').checked;
  const re = q.length > 1 ? new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi') : null;
  $('#hitsChip').hidden = !re;
  let shown = 0, firstHit = null, nArt = 0; const elders = [], ziet = m => m.checkVisibility ? m.checkVisibility() : !!m.offsetParent;
  document.querySelectorAll('#toc a.hit').forEach(l => l.classList.remove('hit'));
  arts.forEach(a => {
    clearMarks(a);
    let ok = true, hit = false;
    if (only && a.dataset.st === 'B') ok = false;
    if (onlyActs && a.dataset.acts === '0') ok = false;
    // beide talen staan in de pagina: alleen treffers die de lezer kan zien, tellen mee
    if (re) {
      a.classList.remove('hit-hide'); re.lastIndex = 0; const kan = re.test(a.textContent); re.lastIndex = 0;
      if (kan) { markText(a, re); a.dataset.marked = 1; hit = [...a.querySelectorAll('mark')].some(ziet); if (!hit) elders.push(a); }
    }
    if (re && onlyHits && !hit) ok = false;
    a.classList.toggle('hit-hide', !ok);
    const l = tocLinks[a.id]; if (l) { l.classList.toggle('hide', !ok); if (ok && hit) { l.classList.add('hit'); gotoOpen(l); } }
    if (ok) { shown++; if (hit) { nArt++; if (!firstHit) firstHit = a; } }
  });
  document.querySelectorAll('.chap, .secth').forEach(h => {
    let n = h.nextElementSibling, any = false;
    while (n && !n.classList.contains('chap') && !(h.classList.contains('secth') && n.classList.contains('secth'))) { if (n.matches('article.art:not(.hit-hide)')) { any = true; break; } n = n.nextElementSibling; }
    h.style.display = any ? '' : 'none';
  });
  document.querySelectorAll('#toc .tg').forEach(g => {
    const v = g.querySelectorAll('a[data-u]:not(.hide)').length;
    g.classList.toggle('hide', !v);
    const c = g.querySelector(':scope > .tgh .tgc'); if (c) c.textContent = v;
  });
  $('#toc').classList.toggle('searching', !!re && onlyHits);
  TOCNAV.counts();
  HITS = [...document.querySelectorAll('#text mark')].filter(ziet); HITI = -1;
  const filt = only || onlyActs || (re && onlyHits);
  $('#count').innerHTML = re ? `<b>${HITS.length} ${HITS.length === 1 ? 'treffer' : 'treffers'}</b> · ${nArt} ${nArt === 1 ? 'artikel' : 'artikelen'}${filt ? ` · ${shown} van ${arts.length}` : ''}`
    : filt ? `${shown} van ${arts.length}` : '';
  if (re && !HITS.length && !filt) {
    // geen treffers: zeg of het woord wel in de andere taal staat, net als in de lezer
    const t = LANG === 'nl' ? 'en' : 'nl', n = LANG === 'both' ? 0 : elders.reduce((k, a) => k + [...a.querySelectorAll('mark')].filter(m => m.closest('.' + t) && (DIFF || !m.closest('.vd,.gone,.gonearts,.oldblk'))).length, 0);
    $('#count').innerHTML = '<b>0 treffers</b> · ' + (n ? `<button type="button" class="andertaal" data-t="${t}">${n} in de ${t === 'nl' ? 'Nederlandse' : 'Engelse'} tekst</button>` : 'gezocht in de verordening, niet in de andere handelingen');
  }
  return firstHit;
}
function nextHit(r) {
  if (!HITS.length) return;
  if (HITI >= 0 && HITS[HITI]) HITS[HITI].classList.remove('nu');
  HITI = (HITI + r + HITS.length) % HITS.length;
  const m = HITS[HITI]; m.classList.add('nu'); m.scrollIntoView({block: 'center'});
  const c = $('#count b'); if (c) c.textContent = `${HITI + 1}/${HITS.length} ${HITS.length === 1 ? 'treffer' : 'treffers'}`;
}
function resetFilters() { $('#q').value = ''; $('#q2').value = ''; $('#optOnly').checked = false; $('#optActs').checked = false; $('#optHits').checked = false; applyFilters(); }
['#q', '#q2'].forEach(s => $(s).addEventListener('input', e => {
  if (s === '#q') $('#q2').value = e.target.value; else $('#q').value = e.target.value;
  if ($('#v-text').hidden) showView('text');
  clearTimeout(qTimer); qTimer = setTimeout(() => { const f = applyFilters(); if (f && e.target.value.trim().length > 1) f.scrollIntoView({block: 'start'}); }, 220);
}));
['#optOnly', '#optActs'].forEach(x => { $(x).onchange = () => { const plek = RL.plekHouden(); applyFilters(); plek(); }; });
$('#optHits').onchange = applyFilters;
['#q', '#q2'].forEach(s => $(s).addEventListener('keydown', e => {
  if (e.key === 'Enter') { e.preventDefault(); if (!$('#v-text').hidden) nextHit(e.shiftKey ? -1 : 1); }
  else if (e.key === 'Escape') { $('#q').value = ''; $('#q2').value = ''; applyFilters(); e.target.blur(); }
}));
$('#count').addEventListener('click', e => { const b = e.target.closest('.andertaal'); if (b) { setLang(b.dataset.t); nextHit(1); } });
$('#optMark').onchange = e => { const plek = RL.plekHouden(); document.body.classList.toggle('nomark', !e.target.checked); plek(); };
applyFilters();

/* ---------- acts view ---------- */
const GROUPS = ['Wallet', 'Elektronische identificatie', 'Vertrouwensdiensten algemeen', 'Handtekeningen en zegels', 'Overige vertrouwensdiensten', 'Attestaties van attributen', 'Toezicht en samenwerking'];
const GL = {'Wallet': 'European Digital Identity Wallets', 'Elektronische identificatie': 'Elektronische identificatie', 'Vertrouwensdiensten algemeen': 'Vertrouwensdiensten: algemeen', 'Handtekeningen en zegels': 'Elektronische handtekeningen en zegels', 'Overige vertrouwensdiensten': 'Tijdstempels, bezorging, websitecertificaten, archivering, grootboeken', 'Attestaties van attributen': 'Elektronische attestaties van attributen', 'Toezicht en samenwerking': 'Toezicht en samenwerking'};
function artSort(r) { const m = r.match(/^(\d+)([a-z]*)/); return m ? +m[1] * 100 + (m[2] ? m[2].charCodeAt(0) - 96 : 0) : 0; }
let ah = '';
GROUPS.forEach(g => {
  const list = D.acts.filter(a => a.group === g).sort((x, y) => artSort(x.basis[0]) - artSort(y.basis[0]) || x.date.split('-').reverse().join('').localeCompare(y.date.split('-').reverse().join('')));
  if (!list.length) return;
  ah += `<div class="grp" data-g="${esc(g)}"><h3>${esc(GL[g])}</h3>`;
  list.forEach(a => {
    const tags = [];
    if (a.repealedBy) tags.push(`<span class="tag off">ingetrokken</span>`);
    if (a.amends) tags.push(`<span class="tag">wijzigt ${a.amends.join(', ')}</span>`);
    if (a.amendedBy) tags.push(`<span class="tag warn">gewijzigd bij ${a.amendedBy.join(', ')}</span>`);
    if (a.era === 1) tags.push(`<span class="tag">eIDAS 1</span>`);
    const xx = AX[a.nr] || {};
    tags.push(`<span class="tag ${xx.tstatus === 'volledig' ? 'ok' : xx.tstatus === 'geen' ? '' : 'warn'}">${TST[xx.tstatus]}</span>`);
    ah += `<div class="arow${a.repealedBy ? ' rep' : ''}" data-act="${a.nr}" data-rep="${a.repealedBy ? 1 : 0}" data-file="${a.file ? 1 : 0}" data-s="${esc((a.code + ' ' + a.short + ' ' + a.nl + ' ' + a.en + ' ' + a.basis.join(' ')).toLowerCase())}">
      <div class="nr">${a.code}<small>${a.date}</small></div>
      <div class="tt">${esc(a.short)}<small>${esc(a.nl)}</small><div style="margin-top:5px">${tags.join('')}</div></div>
      <div class="gr">${a.basis.map(r => refLink(r)).join('')}</div></div>`;
  });
  ah += `</div>`;
});
/* grondslagen zonder vastgestelde handeling (uit de notities bij de leden) */
const OPEN = [];
U.forEach(u => u.paras.forEach(p => { if (p.open && p.id) OPEN.push({u, p}); }));
if (OPEN.length) {
  ah += `<div class="grp ogrp"><h3>Grondslagen zonder vastgestelde handeling · <span id="ocount">${OPEN.length}</span></h3><p class="onote">Bepalingen die de Commissie opdragen of toestaan een uitvoeringshandeling of gedelegeerde handeling vast te stellen, waarop volgens de inventarisatie nog niets is vastgesteld.</p>`;
  OPEN.forEach(({u, p}) => {
    const soort = /^Gedelegeerde/.test(p.open) ? 'gedelegeerde handeling' : (/Facultatie/.test(p.open) ? 'facultatief' : (/beoordeelt/.test(p.open) ? 'beoordeling' : 'uitvoeringshandeling'));
    const ref = `${u.num}(${p.n})`;
    ah += `<a class="orow" href="#${p.id}" data-s="${esc((ref + ' ' + u.title + ' ' + p.open + ' ' + soort).toLowerCase())}">
      <div class="nr">Art. ${esc(ref)}</div>
      <div class="tt">${esc(u.title)}<small>${esc(p.open)}</small><div style="margin-top:5px"><span class="tag ${soort === 'beoordeling' ? 'warn' : ''}">${soort}</span></div></div>
      <div class="gr">naar de tekst →</div></a>`;
  });
  ah += `</div>`;
}
$('#actlist').innerHTML = ah;
function filterActs() {
  const q = $('#qa').value.trim().toLowerCase(), rep = $('#optRep').checked, bron = $('#optBron').checked;
  let n = 0;
  document.querySelectorAll('#actlist .arow').forEach(r => {
    const ok = (!q || r.dataset.s.includes(q)) && (rep || r.dataset.rep === '0') && (!bron || r.dataset.file === '1');
    r.classList.toggle('hide', !ok); if (ok) n++;
  });
  document.querySelectorAll('#actlist .grp:not(.ogrp)').forEach(g => g.style.display = g.querySelector('.arow:not(.hide)') ? '' : 'none');
  let no = 0; document.querySelectorAll('#actlist .orow').forEach(r => { const ok = !q || r.dataset.s.includes(q); r.classList.toggle('hide', !ok); if (ok) no++; });
  const og = document.querySelector('#actlist .ogrp'); if (og) { og.style.display = no ? '' : 'none'; $('#ocount').textContent = no; }
  $('#acount').textContent = `${n} handelingen`;
}
$('#qa').oninput = filterActs; $('#optRep').onchange = filterActs; $('#optBron').onchange = filterActs; filterActs();

/* ---------- recitals view ---------- */
let rset = 'N';
function renderRecs() {
  const src = rset === 'N' ? D.recN : D.recO, gen = (D.general[rset] || []).map(String);
  const q = ($('#qr').value || '').trim().toLowerCase();
  let h = '', n = 0;
  Object.keys(src).sort((a, b) => a - b).forEach(k => {
    const links = (D.rev[rset][k] || []);
    const nls = (rset === 'N' ? NLD.recN : NLD.recO)[k] || '';
    const ok = !q || src[k].toLowerCase().includes(q) || nls.toLowerCase().includes(q);
    if (ok) n++;
    h += `<div class="recrow${ok ? '' : ' hide'}" id="rec-${rset}-${k}"><div class="rn">(${k})</div><div class="both"><p class="en">${src[k]}</p><p class="nl">${nls}</p></div><div class="links">${links.length ? links.map(id => `<a href="#${id}">${unitLabel(byId[id])}</a>`).join('') : `<span>${gen.includes(k) ? 'Algemeen: niet aan één artikel gekoppeld' : 'Niet gekoppeld'}</span>`}</div></div>`;
  });
  $('#reclist').innerHTML = h || '<p class="empty">Geen overwegingen gevonden.</p>';
}
document.querySelectorAll('#rtabs button').forEach(b => b.onclick = () => {
  rset = b.dataset.r; document.querySelectorAll('#rtabs button').forEach(x => x.setAttribute('aria-selected', x === b)); renderRecs();
});
$('#qr').oninput = renderRecs; renderRecs();

/* ---------- ETSI view ---------- */
function etsiRow(e) {
  const refs = e.refs.map(r => { const vv = vvTxt(r.nr, e.key); return `<span class="chipdemo${vv ? ' vv' : ''}" style="margin:0 4px 3px 0;display:inline-block"${vv ? ` title="${esc(vv)}"` : ''}>${A[r.nr].code}${r.v.length ? ' · V' + r.v.join('/') : ''}${vv ? ' · ' + esc(vv) : ''}</span>`; }).join('') + Object.keys(CREF).filter(nr => CREF[nr][e.key] && !e.refs.some(r => r.nr === nr)).map(nr => `<span class="chipdemo cv" style="margin:0 4px 3px 0;display:inline-block" title="${esc(cvTxt(nr, e.key))}">${A[nr].code} · via ${esc(CREF[nr][e.key].join(', '))}</span>`).join('');
  return `<div class="erow" data-etsi="${esc(e.key)}" data-s="${esc((e.key + ' ' + e.desc + ' ' + e.title + ' ' + e.refs.map(r => r.nr).join(' ')).toLowerCase())}">
    <div class="nr">${esc(e.key)}<small>${e.doc ? 'volledig · V' + e.ver : 'alleen verwijzing'}</small></div>
    <div class="tt">${esc(e.desc || e.title || '')}${e.title ? `<small>${esc(e.title)}</small>` : '<small></small>'}<div>${refs || '<span style="font-size:12px;color:var(--faint)">Niet genoemd in de beschikbare teksten</span>'}</div></div>
    <div class="go">${e.doc ? `<a class="xref" href="#doc/${e.doc}">Lees</a>` : `<a class="xref" href="${e.url}" target="_blank" rel="noopener">etsi.org ↗</a>`}</div></div>`;
}
const eIn = DX.etsi.filter(e => e.doc), eOut = DX.etsi.filter(e => !e.doc);
$('#etsilist').innerHTML = (eIn.length ? `<div class="grp"><h3>Volledige tekst · ${eIn.length}</h3>${eIn.map(etsiRow).join('')}</div>` : '') + `<div class="grp"><h3>Normen · ${eOut.length}</h3>${eOut.map(etsiRow).join('')}</div>`;
$('#qe').oninput = () => { const q = $('#qe').value.trim().toLowerCase(); document.querySelectorAll('#etsilist .erow').forEach(r => r.classList.toggle('hide', !!q && !r.dataset.s.includes(q))); };

/* ---------- map ---------- */
const liveActs = D.acts.filter(a => !a.repealedBy);
const order = [];
GROUPS.forEach(g => {
  const list = liveActs.filter(a => a.group === g && !a.amends).sort((x, y) => artSort(x.basis[0]) - artSort(y.basis[0]));
  list.forEach(a => { order.push(a); liveActs.filter(m => m.amends && m.amends[m.amends.length - 1] === a.nr).forEach(m => order.push(m)); });
});
const artNodes = {};
liveActs.forEach(a => a.basis.forEach(r => { const m = r.match(/^(\d+[a-z]{0,2})(?:\((\d+[a-z]?)\))?$/); if (!m || !byId['art-' + m[1]]) return; (artNodes[m[1]] = artNodes[m[1]] || new Set()); if (m[2]) artNodes[m[1]].add(m[2]); }));
const edges = [];
liveActs.forEach(a => {
  new Set(a.basis.map(r => r.match(/^(\d+[a-z]{0,2})/)[1])).forEach(n => { if (artNodes[n]) edges.push(['a:' + n, 'c:' + a.nr, false]); });
  const x = AX[a.nr] || {}; Object.keys(x.etsi || {}).filter(k => isCur(a.nr, k)).forEach(k => edges.push(['c:' + a.nr, 'e:' + k, !!x.etsiSec]));
  (a.amends || []).forEach(n => edges.push(['c:' + a.nr, 'c:' + n, false, true]));
  Object.entries(CREF[a.nr] || {}).forEach(([k, by]) => { if (!(x.etsi || {})[k]) edges.push(['c:' + a.nr, 'e:' + k, false, false, by]); });
});
let mh = '', lastCh2 = null;
Object.keys(artNodes).sort((x, y) => artSort(x) - artSort(y)).forEach(n => {
  const u = byId['art-' + n];
  if (u.ch !== lastCh2) { lastCh2 = u.ch; mh += `<div class="mgrp">${esc(u.ch.replace('CHAPTER', 'Hoofdstuk'))} · ${esc((u.cht || '').toLowerCase())}</div>`; }
  const ps = [...artNodes[n]].sort((x, y) => parseInt(x) - parseInt(y) || x.localeCompare(y));
  mh += `<div class="node a" data-n="a:${n}" data-ch="${esc(u.ch)}"><div class="k">Art. ${n}${ps.length ? ` <span style="font-weight:400;color:var(--muted)">lid ${ps.join(', ')}</span>` : ''}</div><div class="d">${esc(u.title)}</div></div>`;
});
$('#mcolA').insertAdjacentHTML('beforeend', mh);
mh = ''; let lastG = null;
order.forEach(a => {
  if (a.group !== lastG) { lastG = a.group; mh += `<div class="mgrp" data-g="${esc(a.group)}">${esc(GL[a.group])}</div>`; }
  const x = AX[a.nr] || {};
  mh += `<div class="node c${a.amends ? ' amd' : ''}" data-n="c:${a.nr}" data-g="${esc(a.group)}"><div class="k"><i class="tdot ${x.tstatus}" title="${TST[x.tstatus]}"></i>${a.code}</div><div class="d">${esc(a.short)}${a.amends ? ` · wijzigt ${a.amends.join(', ')}` : ''}${a.era === 1 ? ' · eIDAS 1' : ''}</div></div>`;
});
$('#mcolC').insertAdjacentHTML('beforeend', mh);
const usedE = new Set(edges.filter(e => e[1].startsWith('e:')).map(e => e[1].slice(2)));
mh = '';
[['in', DX.etsi.filter(e => e.doc)], ['out', DX.etsi.filter(e => !e.doc && usedE.has(e.key))]].forEach(([w, list]) => {
  mh += `<div class="mgrp">${w === 'in' ? 'Volledige tekst' : 'Alleen verwijzing (etsi.org)'}</div>`;
  list.forEach(e => { mh += `<div class="node e${e.doc ? ' in' : ''}" data-n="e:${esc(e.key)}"><div class="k">${esc(e.key)}${e.doc ? ` <span style="font-weight:400;color:var(--muted)">V${e.ver}</span>` : ''}</div><div class="d">${esc(e.desc)}</div></div>`; });
});
$('#mcolE').insertAdjacentHTML('beforeend', mh);
const mapEl = $('#map'), svg = $('#maplines');
const nodeEls = {}; mapEl.querySelectorAll('.node').forEach(n => nodeEls[n.dataset.n] = n);
const adj = {}; edges.forEach(([f, to]) => { (adj[f] = adj[f] || new Set()).add(to); (adj[to] = adj[to] || new Set()).add(f); });
// lijnen: gebundeld per groep van handelingen (naar Holten 2006), of los
// doorverwijzingen: artikel X verwijst in zijn tekst naar artikel Y (alleen naar artikelen die zelf grondslag zijn)
const XREF = {}; // 'a:45f' -> {'a:24': ['2'], ...}
(function () {
  const txt = x => Array.isArray(x) ? x.map(txt).join(' ') : x && typeof x === 'object' ? (typeof x.h === 'string' ? x.h : Object.values(x).map(txt).join(' ')) : '';
  D.units.forEach(u => {
    if (!u.id.startsWith('art-') || !nodeEls['a:' + u.num]) return;
    (u.paras || []).forEach(p => {
      const re = /href="#art-(\d+[a-z]{0,2})(?:-[^"]*)?"/g; let m; const h = txt(p.b || []);
      while ((m = re.exec(h))) { const t = 'a:' + m[1]; if (m[1] === u.num || !nodeEls[t]) continue; const o = (XREF['a:' + u.num] = XREF['a:' + u.num] || {}); (o[t] = o[t] || []); if (p.n && !o[t].includes(p.n)) o[t].push(p.n); }
    });
  });
})();
let XRON = true;
try { XRON = localStorage.getItem('eidas-xref') !== '0'; } catch (e) {}
let mapVia = new Set();
let BUNDLE = true;
try { BUNDLE = localStorage.getItem('eidas-bundle') !== '0'; } catch (e) {}
let mapPin = null;
const mvis = el => !!el && !el.classList.contains('hide') && !el.classList.contains('fhide');
function drawLines() {
  if ($('#v-map').hidden || !mapEl.offsetWidth) return;
  const mr = mapEl.getBoundingClientRect();
  const geo = [];
  edges.forEach(([f, to, sec, amd, cv]) => {
    const A1 = nodeEls[f], B1 = nodeEls[to];
    if (!mvis(A1) || !mvis(B1)) return;
    const a = A1.getBoundingClientRect(), b = B1.getBoundingClientRect();
    const cn = nodeEls[f.startsWith('c:') ? f : to];
    geo.push({f, to, sec, amd, cv: !!cv, x1: (amd ? a.left : a.right) - mr.left, y1: a.top - mr.top + a.height / 2, x2: b.left - mr.left, y2: b.top - mr.top + b.height / 2, k: (f.startsWith('a:') ? '1|' : '2|') + (cn.dataset.g || '')});
  });
  const hub = {};
  if (BUNDLE && !mapPin) geo.forEach(g => { if (g.amd) return; const h = hub[g.k] = hub[g.k] || [0, 0]; h[0] += (g.y1 + g.y2) / 2; h[1]++; });
  let p = '';
  if (mapPin && mapPin.startsWith('a:') && XRON && XREF[mapPin] && mvis(nodeEls[mapPin])) {
    const a = nodeEls[mapPin].getBoundingClientRect();
    Object.keys(XREF[mapPin]).forEach(t => { const B1 = nodeEls[t]; if (!mvis(B1)) return; const b = B1.getBoundingClientRect();
      const x1 = a.right - mr.left, y1 = a.top - mr.top + a.height / 2, x2 = b.right - mr.left, y2 = b.top - mr.top + b.height / 2, bx = Math.max(x1, x2) + 34;
      p += `<path class="xr" d="M${x1} ${y1} C${bx} ${y1}, ${bx} ${y2}, ${x2} ${y2}" marker-end="url(#xrarrow)"/>`; });
  }
  geo.forEach(g => {
    const {x1, y1, x2, y2} = g; let d;
    if (g.amd) d = `M${x1} ${y1} C${x1 - 26} ${y1}, ${x1 - 8} ${y2}, ${x2} ${y2}`;
    else if (hub[g.k] && hub[g.k][1] > 1) {
      const hy = hub[g.k][0] / hub[g.k][1], ym = .8 * hy + .2 * (y1 + y2) / 2, xm = (x1 + x2) / 2, w = x2 - x1;
      d = `M${x1} ${y1} C${x1 + w * .3} ${y1}, ${xm - w * .22} ${ym}, ${xm} ${ym} S${x2 - w * .3} ${y2}, ${x2} ${y2}`;
    } else { const dx = (x2 - x1) * .5; d = `M${x1} ${y1} C${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`; }
    const cls = [(g.sec || g.amd) ? 'sec' : '', g.cv ? 'cv' : '', mapPin ? 'on' : '', mapVia.has(g.f) || mapVia.has(g.to) ? 'via' : ''].filter(Boolean).join(' ');
    p += `<path d="${d}" data-f="${esc(g.f)}" data-t="${esc(g.to)}"${cls ? ` class="${cls}"` : ''}/>`;
  });
  svg.innerHTML = '<defs><marker id="xrarrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8 z"/></marker></defs>' + p;
}
function mapHood(id) {
  // twee stappen langs de lagen: artikel -> handelingen -> normen (en terug)
  const set = new Set([id]);
  const first = adj[id] || new Set();
  first.forEach(n => set.add(n));
  if (id.startsWith('a:') || id.startsWith('e:')) first.forEach(n => { if (n.startsWith('c:')) (adj[n] || []).forEach(m => { if (id.startsWith('a:') ? !m.startsWith('a:') : !m.startsWith('e:')) set.add(m); }); });
  // bij een gewijzigde of wijzigende handeling: alleen de normen van de andere handeling erbij, niet haar overige handelingen
  if (id.startsWith('c:')) first.forEach(n => { if (n.startsWith('c:')) (adj[n] || []).forEach(m => { if (m.startsWith('e:')) set.add(m); }); });
  return set;
}
function focusNode(id) {
  if (mapPin) return;
  if (!id) { mapEl.classList.remove('focus'); mapEl.querySelectorAll('.on').forEach(x => x.classList.remove('on')); return; }
  const set = mapHood(id);
  mapEl.classList.add('focus');
  Object.entries(nodeEls).forEach(([k, el]) => el.classList.toggle('on', set.has(k)));
  svg.querySelectorAll('path').forEach(p => p.classList.toggle('on', set.has(p.dataset.f) && set.has(p.dataset.t)));
}
function syncMapGroups() {
  mapEl.querySelectorAll('.mgrp').forEach(g => { let n = g.nextElementSibling, any = false; while (n && !n.classList.contains('mgrp')) { if (mvis(n)) { any = true; break; } n = n.nextElementSibling; } g.classList.toggle('hide', !any); });
}
const MAPKIND = {a: 'artikel', c: 'handeling', e: 'norm'};
function mapPinBar() {
  const el = $('#mappin'); el.hidden = !mapPin; if (!mapPin) return;
  const set = mapHood(mapPin), t = mapPin[0];
  const n = x => [...set].filter(k => k[0] === x).length;
  const cnt = [['a', 'grondslag', 'grondslagen'], ['c', 'handeling', 'handelingen'], ['e', 'norm', 'normen']].filter(([x]) => x !== t && n(x)).map(([x, s, m]) => `${n(x)} ${n(x) === 1 ? s : m}`).join(' · ');
  const lab = nodeEls[mapPin].querySelector('.k').textContent.replace(/\s+/g, ' ').trim();
  let xr = '';
  if (t === 'a' && XREF[mapPin]) {
    const num = mapPin.slice(2);
    const refs = Object.entries(XREF[mapPin]).map(([y, l]) => `${l.length ? 'lid ' + l.join(', ') : 'tekst'} → art. ${y.slice(2)}`).join('; ');
    const nv = x => [...mapVia].filter(k => k[0] === x).length;
    const vc = [['c', 'handeling', 'handelingen'], ['e', 'norm', 'normen']].filter(([x]) => nv(x)).map(([x, s1, m]) => `${nv(x)} ${nv(x) === 1 ? s1 : m}`).join(', ');
    xr = `<span class="mpxr">Art. ${esc(num)} verwijst naar: ${esc(refs)}.${XRON ? (vc ? ' Via die artikelen: ' + esc(vc) + ' (gestippeld).' : ' Die artikelen voegen geen andere handelingen toe.') : ''}</span><button type="button" data-mp="xr" aria-pressed="${XRON}">${XRON ? 'Doorverwijzingen verbergen' : 'Doorverwijzingen tonen'}</button>`;
  }
  el.innerHTML = `<span>Focus op ${MAPKIND[t]} <b>${esc(lab)}</b>${cnt ? ' · ' + cnt : ''}</span><button type="button" data-mp="open">${t === 'a' ? 'Lees artikel' : 'Details'}</button><button type="button" data-mp="clear">Alles tonen</button><kbd>Esc</kbd>${xr}`;
}
function mapViaSet(id) {
  // via een doorverwijzing: het genoemde artikel, zijn handelingen en hun normen
  const via = new Set(); if (!id || !id.startsWith('a:') || !XRON || !XREF[id]) return via;
  const direct = mapHood(id);
  Object.keys(XREF[id]).forEach(t => mapHood(t).forEach(n => { if (!direct.has(n) && !n.startsWith('a:') || n === t) via.add(n); }));
  direct.forEach(n => via.delete(n));
  return via;
}
function mapSetPin(id) {
  mapPin = null; focusNode(null);
  mapPin = id || null;
  mapVia = mapViaSet(mapPin);
  const set = id ? new Set([...mapHood(id), ...mapVia]) : null;
  Object.entries(nodeEls).forEach(([k, el]) => { el.classList.toggle('fhide', !!set && !set.has(k)); el.classList.toggle('pin', k === id); el.classList.toggle('via', mapVia.has(k)); });
  mapEl.classList.toggle('pinned', !!id);
  syncMapGroups(); drawLines(); mapPinBar();
  if (id) { const top = $('#v-map .mapscroll').getBoundingClientRect().top; if (top < headerH() || top > innerHeight * .6) scrollTo({top: scrollY + top - headerH() - 70, behavior: 'smooth'}); }
}
$('#mappin').addEventListener('click', e => {
  const b = e.target.closest('[data-mp]'); if (!b || !mapPin) return;
  if (b.dataset.mp === 'clear') { mapSetPin(null); return; }
  if (b.dataset.mp === 'xr') { XRON = !XRON; try { localStorage.setItem('eidas-xref', XRON ? '1' : '0'); } catch (x) {} const keep = scrollY; mapSetPin(mapPin); scrollTo(0, keep); return; }
  const v = mapPin.slice(2);
  if (mapPin[0] === 'a') location.hash = 'art-' + v; else if (mapPin[0] === 'c') actPanel(v); else etsiPanel(v);
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && mapPin && curView === 'map' && !document.body.classList.contains('panel-open')) mapSetPin(null); }, true);
mapEl.addEventListener('mouseover', e => { const n = e.target.closest('.node'); if (n) focusNode(n.dataset.n); });
mapEl.addEventListener('mouseleave', () => focusNode(null));
mapEl.addEventListener('click', e => {
  const n = e.target.closest('.node'); if (!n) return;
  mapSetPin(mapPin === n.dataset.n ? null : n.dataset.n);
});
let mapG = 'all';
const MAPG = [['all', 'Alles']].concat(GROUPS.filter(g => liveActs.some(a => a.group === g)).map(g => [g, GL[g].replace('Tijdstempels, bezorging, websitecertificaten, archivering, grootboeken', 'Overige vertrouwensdiensten')]));
$('#mapfilter').innerHTML = MAPG.map(([k, l]) => `<button data-g="${esc(k)}" aria-pressed="${k === 'all'}">${esc(l)}</button>`).join('');
$('#mapfilter').onclick = e => {
  const b = e.target.closest('button'); if (!b) return; mapG = b.dataset.g;
  $('#mapfilter').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b));
  const visC = new Set(order.filter(a => mapG === 'all' || a.group === mapG).map(a => 'c:' + a.nr));
  const vis = new Set(visC); visC.forEach(c => (adj[c] || []).forEach(n => vis.add(n)));
  Object.entries(nodeEls).forEach(([k, el]) => el.classList.toggle('hide', mapG !== 'all' && !vis.has(k)));
  if (mapPin) mapSetPin(null); else { syncMapGroups(); focusNode(null); drawLines(); }
};
function syncBundleSw() { $('#bundlesw').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', (b.dataset.b === '1') === BUNDLE)); }
$('#bundlesw').onclick = e => {
  const b = e.target.closest('button'); if (!b) return; BUNDLE = b.dataset.b === '1';
  try { localStorage.setItem('eidas-bundle', BUNDLE ? '1' : '0'); } catch (x) {}
  syncBundleSw(); drawLines();
};
syncBundleSw();
window.addEventListener('resize', () => { clearTimeout(window._rl); window._rl = setTimeout(drawLines, 120); });
if (window.ResizeObserver) { let lw = 0; new ResizeObserver(() => { if (mapEl.offsetWidth && mapEl.offsetWidth !== lw) { lw = mapEl.offsetWidth; clearTimeout(window._rl); window._rl = setTimeout(drawLines, 60); } }).observe(mapEl); }

/* ---------- structured implementing acts ---------- */
const STR = JSON.parse(document.getElementById('struct').textContent);
let CONSON = true;
try { CONSON = localStorage.getItem('eidas-cons') !== '0'; } catch (e) {}
const SRC = id => (CONSON && CONS[id]) ? CONS[id] : STR[id];
const CNOTE = (wat, ref, door) => `<p class="delnote cdeln">[${wat} geschrapt bij ${esc(door.replace('cir-', '').replace('-', '/'))}${ref ? ', ' + esc(ref) : ''}]</p>`;
const CITEB_D = (did, k, i) => RL.citeKnop(`data-cd="${did}" data-ck="${k}" data-ci="${i}"`, 'Citeer deze bepaling');
function sLab(l, nl) { if (l === '—' || l === '–') return '—'; return nl ? l + ')' : '(' + l + ')'; }
function sSegs(segs, nl, pst, door) {
  let h = '';
  segs.forEach(s => {
    const st = s.st || pst, m = st === 'R' || st === 'I' ? ' m-' + st : '';
    if (s.oldsegs && s.st !== 'D') h += `<div class="oldblk cold-seg"><span class="ol">Oude tekst</span>${sSegs(s.oldsegs, nl)}</div>`;
    if (s.st === 'D') { h += `<div class="pt d${Math.max(1, s.d)}"><span class="pl">${sLab(s.l, nl)}</span><div>${CNOTE('Punt', s.ref, door || '')}</div></div><div class="oldblk cold-seg"><span class="ol">Geschrapte tekst</span>${sSegs(s.oldsegs || [s], nl)}</div>`; return; }
    if (s.raw) { h += `<div class="seg raw">${s.h}</div>`; return; }
    if (s.l) { h += `<div class="pt d${Math.max(1, s.d)}${m}"${s.aid ? ` data-aid="${s.aid}"` : ''}><span class="pl">${sLab(s.l, nl)}</span><div>${s.h}</div></div>`; return; }
    if (s.q || s.d > 0) { h += `<div class="pt d${Math.max(1, s.d)} cont${s.q ? ' q' : ''}${m}"><span class="pl"></span><div>${s.h}</div></div>`; return; }
    h += `<div class="seg ${s.sub ? 'sub' : 'lead'}${m}">${s.h}</div>`;
  });
  return h;
}
function sPar(p, lang, cb, door) {
  const num = p.n ? p.n + '.' : '';
  const body = p.st === 'D' ? CNOTE('Lid', p.ref, door || '') : sSegs(p.segs, lang === 'nl', p.st === 'R' || p.st === 'I' ? p.st : null, door);
  return `<div class="par ${lang}"><div class="pn">${num}${cb}</div><div class="pb"><div class="langtag">${lang.toUpperCase()}</div><div class="blk">${body}</div></div></div>`;
}
function sOld(p, q, lab) {
  return `<div class="pp oldrow"><div class="oldblk en"><span class="ol">${lab}</span>${sPar(p, 'en', '')}</div>${q ? `<div class="oldblk nl"><span class="ol">${lab}</span>${sPar(q, 'nl', '')}</div>` : ''}</div>`;
}
function sArt(did, k, a, b, door) {
  let h = `<article class="art dart${a.cst ? ' c' + a.cst : ''}" id="${a.id}">${a.tid ? `<span id="${a.tid}"></span>` : ''}`;
  const tE = a.title || a.htitle, tN = b.title || b.htitle;
  h += `<div class="ah"><div class="anum"><a class="self" href="#doc/${did}/${a.id}"><span class="en">${esc(a.label)} ${esc(a.num)}</span><span class="nl">${esc(b.label)} ${esc(b.num)}</span></a></div><div class="anum2"><a class="self" href="#doc/${did}/${a.id}">${esc(b.label)} ${esc(b.num)}</a></div><div class="abtns">${uxBtnDoc(did, a.id)}${arfBtnDoc(did, a.id)}</div>`;
  h += `<h2 class="at"><span class="en">${tE}</span><span class="nl">${tN}</span></h2></div>`;
  if (a.am.length) h += a.am.join('');
  const pid = (p, i) => a.id + '-' + (p.n || 'u' + i);
  if (a.old) h += `<div class="pp oldrow"><div class="oldblk en"><span class="ol">Oude tekst van het artikel</span><div class="otitle">${a.old.title}</div>${a.old.paras.map(p => sPar(p, 'en', '')).join('')}</div>${b.old ? `<div class="oldblk nl"><span class="ol">Oude tekst van het artikel</span><div class="otitle">${b.old.title}</div>${b.old.paras.map(p => sPar(p, 'nl', '')).join('')}</div>` : ''}</div>`;
  if (a.rows) {
    a.paras.forEach((p, i) => {
      const q = b.paras[a.rows[i]];
      if (p.old) h += sOld(p.old, q && q.old, 'Oude tekst');
      if (p.st === 'D') h += sOld(Object.assign({}, p, {st: null}), q && Object.assign({}, q, {st: null}), 'Geschrapte tekst');
      const cb = p.st === 'D' ? '' : CITEB_D(did, k, i);
      h += `<div class="pp${p.st ? ' c' + p.st : ''}" id="${pid(p, i)}">` + sPar(p, 'en', cb, door) + (q ? sPar(q, 'nl', cb, door) : '') + `</div>`;
    });
  } else {
    h += `<div class="pp unit"><div class="en">${a.paras.map((p, i) => `<div class="pp" id="${pid(p, i)}">` + sPar(p, 'en', CITEB_D(did, k, i)) + `</div>`).join('')}</div><div class="nl">${b.paras.map(p => sPar(p, 'nl', '')).join('')}</div></div>`;
  }
  if (a.tail || b.tail) h += `<div class="dtail"><div class="en">${a.tail}</div><div class="nl">${b.tail.replace(/ id="/g, ' data-nlid="')}</div></div>`;
  return h + `</article>`;
}
function structBody(id) {
  const S = SRC(id); const L = LANG;
  let out = '';
  S.en.forEach((it, k) => {
    const nt = S.nl[k];
    if (it.k === 'raw') {
      let eh = it.h;
      const am = eh.match(/<div class="amsum">[\s\S]*?<\/ul>\s*<\/div>|<div class="amsum">[\s\S]*?<\/div>/);
      if (am) { out += am[0]; eh = eh.replace(am[0], ''); }
      if (L === 'en') out += eh;
      else if (L === 'nl') out += nt.h;
      else out += pairDoc(eh, nt.h, id);
      return;
    }
    out += sArt(id, k, it, nt, S.door);
  });
  return out;
}

/* ---------- reader ---------- */
const textToc = $('#toc').innerHTML;
let curDoc = null;
function docTitle(d) {
  if (d.kind === 'arf') return {kind: 'Architecture and Reference Framework · niet bindend', code: 'ARF v' + ARF.meta.ver, short: 'EUDI Wallet', sub: 'European Digital Identity Wallet Architecture and Reference Framework, hoofddocument (' + ARF.meta.date + ')'};
  if (d.kind === 'etsi') { const e = ETSI[d.key]; return {kind: 'ETSI ' + ({EN: 'European Standard', TS: 'Technical Specification', TR: 'Technical Report'}[d.key.slice(0, 2)] || ''), code: 'ETSI ' + d.key, short: e.desc, sub: d.title}; }
  const a = A[d.nrs[0]];
  return {kind: a.type + (d.nrs.length > 1 ? ' (met wijziging ' + d.nrs.slice(1).join(', ') + ')' : ''), code: a.code, short: a.short, sub: 'Commission Implementing ' + (a.kind === 'reg' ? 'Regulation' : 'Decision') + ' ' + a.en};
}
function splitSections(htmlStr, id) {
  const tpl = document.createElement('template'); tpl.innerHTML = htmlStr;
  const secs = []; let cur = {key: '_start', nodes: []};
  const re = new RegExp('^' + id + '-(art-[0-9a-z]+|annex(-[a-z]+)?)(-\\d+)?$');
  [...tpl.content.childNodes].forEach(n => {
    if (n.nodeType === 1 && /^H[1-4]$/.test(n.tagName) && n.id && re.test(n.id)) { secs.push(cur); cur = {key: n.id, nodes: []}; }
    cur.nodes.push(n);
  });
  secs.push(cur);
  return secs.map(s => ({key: s.key, html: s.nodes.map(n => n.nodeType === 1 ? n.outerHTML : (n.nodeType === 3 ? n.textContent : '')).join('')}));
}
function pairDoc(enH, nlH, id) {
  const en = splitSections(enH, id), nl = splitSections(nlH, id);
  const nlMap = {}; nl.forEach(s => nlMap[s.key] = s);
  const used = new Set(); let out = '';
  en.forEach(s => {
    const n = nlMap[s.key]; if (n) used.add(s.key);
    const nlHtml = n ? n.html.replace(/ id="/g, ' data-nlid="') : '<p class="note">Geen overeenkomend Nederlands onderdeel gevonden.</p>';
    out += `<div class="dpair${s.key === '_start' ? ' dpre' : ''}"><div><div class="dlang">EN</div>${s.html}</div><div><div class="dlang">NL</div>${nlHtml}</div></div>`;
  });
  nl.filter(s => !used.has(s.key)).forEach(s => { out += `<div class="dpair"><div></div><div><div class="dlang">NL</div>${s.html.replace(/ id="/g, ' data-nlid="')}</div></div>`; });
  return out;
}
/* inhoudsopgave van een handeling in dezelfde opmaak als die van de verordening: stip, nummer, titel op een regel */
function cirToc(id, list, nlList) {
  // het Engels is het geraamte (EN als uitgangspunt), het Nederlands levert alleen de titels
  const nlById = {}; (nlList || []).forEach(x => nlById[x.id] = x);
  const row = (href, n, t, x, extra) => {
    const c = x && x.am ? (x.cst || 'R') : null, tl = c ? {I: 'Ingevoegd', R: 'Gewijzigd', D: 'Geschrapt'}[c] : '';
    return `<a class="crow${extra || ''}${x && x.cst === 'D' ? ' tdel' : ''}" href="${href}" title="${esc((n ? n + ' · ' : '') + t + (tl ? ' (' + tl.toLowerCase() + ')' : ''))}"><i class="dot ${c || 'B'}"></i><span class="n">${esc(n)}</span><span class="t">${esc(t)}</span></a>`;
  };
  const RV = {i: 1, v: 5, x: 10};
  const rom = r => { let v = 0; for (let k = 0; k < r.length; k++) { const a = RV[r[k]], b = RV[r[k + 1]] || 0; v += a < b ? -a : a; } return v; };
  let out = row(`#doc/${id}`, '', 'Aanhef', null, ' cpre'), last = -1;
  // nummers zoals in de inhoudsopgave van de verordening (5a, ook in het Nederlands), bijlagen als I, Ia; tussenkoppen vervallen
  list.forEach(x => {
    const ma = x.id.match(/-art-([0-9a-z]+)$/), mx = x.id.match(/-annex(?:-([ivx]+)([a-z]?))?$/);
    const src = LANG === 'nl' && nlById[x.id] ? nlById[x.id] : x;
    if (ma) {
      const m = src.t.match(/^(?:Article|Artikel)\s+(.+?)(?:\s*·\s*(.*))?$/);
      out += row(`#doc/${id}/${x.id}`, ma[1], m && m[2] ? m[2] : '', x);
    } else if (mx) {
      // alleen bijlagen in oplopende volgorde; koppen van vervangende bijlagen in een wijzigingshandeling vallen weg
      const v = mx[1] ? rom(mx[1]) + (mx[2] ? (mx[2].charCodeAt(0) - 96) / 100 : 0) : 0;
      if (last >= 0 && v <= last) return;
      last = v;
      out += row(`#doc/${id}/${x.id}`, mx[1] ? mx[1].toUpperCase() + mx[2] : '', LANG === 'nl' ? 'Bijlage' : 'Annex', x);
    }
  });
  return out;
}
function renderDoc(id) {
  const d = DOCS[id]; if (!d) return false;
  const T = docTitle(d);
  let h = `<div class="dh"><div class="crumbs"><button onclick="history.back()">← Terug</button><a href="#view/text">eIDAS-tekst</a><a href="#view/${d.kind === 'etsi' ? 'etsi' : (d.kind === 'arf' ? 'arf' : 'acts')}">${d.kind === 'etsi' ? 'Alle ETSI-normen' : (d.kind === 'arf' ? 'ARF-eisen' : 'Alle uitvoeringshandelingen')}</a><a href="#view/map">Overzicht</a></div>`;
  h += `<div class="eyebrow">${esc(T.kind)}</div><h1>${esc(T.code)} · ${esc(T.short || '')}</h1>`;
  if (T.sub) h += `<p class="sub">${esc(T.sub)}</p>`;
  h += `<span class="tstat ${d.status}"><i class="tdot ${d.status}"></i>${TST[d.status]}</span>`;
  if (d.status !== 'volledig') h += `<div class="statusnote">${esc(DX.statusTxt[d.status])}</div>`;
  if (d.kind === 'arf') h += `<div class="arfbanner" style="margin-top:10px">${ARF_BANNER}</div>`;
  h += `<div class="dmeta">`;
  if (d.kind === 'cir') {
    const a = A[d.nrs[0]], x = AX[a.nr] || {};
    h += `<span>Grondslag ${a.basis.map(refLink).join(', ')}</span>`;
    h += `<a class="xref" data-act="${a.nr}" href="#">Details</a><a class="xref" href="${eurLex(a).url}" target="_blank" rel="noopener">EUR-Lex ↗</a>`;
    const ek = Object.keys(x.etsi || {}); if (ek.length || cvKeys(a.nr).length) h += `<span class="echips">${normChips(a.nr)}</span>`;
  } else if (d.kind === 'arf') {
    h += `<span>Versie in deze leesversie: ${esc(ARF.meta.ver)} (${esc(ARF.meta.date)})</span><a class="xref" href="https://github.com/eu-digital-identity-wallet/eudi-doc-architecture-and-reference-framework" target="_blank" rel="noopener">GitHub ↗</a><span>© Europese Commissie, <a class="xref" href="https://creativecommons.org/licenses/by/4.0/deed.nl" target="_blank" rel="noopener">CC BY 4.0</a></span><a class="xref" href="#view/arf">${ARF.hlr.length} high-level requirements</a>`;
  } else {
    const e = ETSI[d.key];
    h += `<span>Versie in deze leesversie: V${esc(d.ver)} (${esc(d.vdate)})</span><a class="xref" href="${e.url}" target="_blank" rel="noopener">etsi.org ↗</a><a class="xref" data-etsi="${esc(d.key)}" href="#">Verwezen vanuit ${e.refs.length} handeling${e.refs.length === 1 ? '' : 'en'}</a>`;
  }
  if (CONS[id]) h += `<label class="opt" title="Toon de tekst zoals gewijzigd bij ${esc(docCode(CONS[id].door))}, of de tekst zoals oorspronkelijk vastgesteld"><input type="checkbox" id="optCons" ${CONSON ? 'checked' : ''}> Geconsolideerd</label><label class="opt" title="Toon bij gewijzigde onderdelen ook de oude tekst"><input type="checkbox" id="optDiff2" ${DIFF ? 'checked' : ''}${CONSON ? '' : ' disabled'}> Wijzigingen tonen</label>`;
  h += `${d.kind !== 'etsi' ? `<label class="opt" title="Onderstreep gedefinieerde begrippen (definities van deze handeling en van artikel 3 eIDAS)"><input type="checkbox" id="optDefs2"> Definities</label>` : ''}</div>`;
  h += `</div>`;
  $('#dochead').innerHTML = h;
  const dn = NLD.docs[id];
  if (!dn) h += '';
  let bodyH = d.html, tocList = d.toc;
  if (dn && LANG === 'nl') { bodyH = dn.html; tocList = dn.toc; }
  if (CONSON && CONS[id]) tocList = LANG === 'nl' ? CONS[id].tocnl : CONS[id].toc;
  else if (dn && LANG === 'both') bodyH = pairDoc(d.html, dn.html, id);
  if (STR[id] && STR[id].ok && dn) bodyH = '<p class="structnote">De artikelen staan in dezelfde opmaak als de verordening: nummers in de kantlijn, punten ingesprongen, Engels en Nederlands per lid naast elkaar en een citeerknop per lid. ' + (CONSON && CONS[id] ? 'De aanhef en de overwegingen komen uit het Publicatieblad.' : 'De aanhef en de overwegingen komen uit het Publicatieblad.') + (CONSON && CONS[id] ? ' De wijzigingen bij ' + esc(docCode(CONS[id].door)) + ' zijn verwerkt in de officiële geconsolideerde tekst van het Publicatiebureau. Een consolidatie heeft geen rechtskracht.' : '') + '</p>' + structBody(id);
  const noNl = !dn && LANG !== 'en' ? `<p class="note">Van dit document is geen Nederlandse versie beschikbaar${d.kind === 'etsi' ? ': ETSI-normen verschijnen alleen in het Engels' : ''}.</p>` : '';
  $('#docbody').innerHTML = noNl + (d.pre ? `<details class="preface"><summary>Bron</summary>${d.pre}</details>` : '') + bodyH;
  if ($('#optCons')) {
    $('#optCons').onchange = ev => { CONSON = ev.target.checked; try { localStorage.setItem('eidas-cons', CONSON ? '1' : '0'); } catch (e) {} const plek = RL.plekHouden(); renderDoc(id); plek(); };
    $('#optDiff2').onchange = ev => setDiff(ev.target.checked);
  }
  if (d.kind !== 'etsi') {
    const hasNl = !!dn;
    // taal van de handeling: Engels, of Nederlands als die er is en gekozen; bij EN+NL de rechterkolom Nederlands
    const dl = !hasNl || LANG === 'en' ? 'en' : (LANG === 'nl' ? 'nl' : 'en');
    $('#docbody').querySelectorAll(':scope > :not(p.note)').forEach(e => { if (!e.lang) e.lang = dl; });
    if (hasNl && LANG === 'both') $('#docbody').querySelectorAll('.dpair > div:nth-child(2)').forEach(e => { e.lang = 'nl'; });
    (d.kind === 'arf' ? wrapDefs : zetDefs)($('#docbody'), id, n => !hasNl || LANG === 'en' ? 'en' : (LANG === 'nl' ? 'nl' : (n.parentElement.closest('.dpair > div:nth-child(2), .nl') ? 'nl' : 'en')));
    const o2 = $('#optDefs2'); if (o2) { o2.checked = DEFS_ON; o2.onchange = ev => setDefs(ev.target.checked); }
  }
  $('#toc').innerHTML = `<h4>${esc(T.code)}</h4>` + (d.kind === 'cir' ? cirToc(id, (CONSON && CONS[id]) ? CONS[id].toc : d.toc, (CONSON && CONS[id]) ? CONS[id].tocnl : (dn ? dn.toc : [])) : tocList.map(x => { const c = x.cst || 'R', tl = {I: 'Ingevoegd', R: 'Gewijzigd', D: 'Geschrapt'}[c]; return `<a class="l${x.l}${x.cst === 'D' ? ' tdel' : ''}" href="#doc/${id}/${x.id}"${x.am ? ` title="${tl}"` : ''}><span class="t">${esc(x.t)}${x.am ? ` <span class="dot ${c}" style="display:inline-block;width:7px;height:7px;border-radius:50%;margin-left:4px"></span>` : ''}</span></a>`; }).join('')) || '<p style="color:var(--muted)">Geen kopjes</p>';
  $('#toc').classList.toggle('cirtoc', d.kind === 'cir');
  $('#toc').classList.add('doctoc');
  curDoc = id; return true;
}

/* ---------- sticky filter strip: schaduw bij vastzitten in bouw/gedeeld/gedeeld.js ---------- */

/* ---------- changes vs 2014 ---------- */
let DIFF = false;
try { DIFF = localStorage.getItem('eidas-diff') === '1'; } catch (e) {}
function setDiff(on) {
  const keep = (typeof topAnchor === 'function') ? topAnchor() : null;
  DIFF = on; document.body.classList.toggle('diff', on);
  try { localStorage.setItem('eidas-diff', on ? '1' : '0'); } catch (e) {}
  $('#optDiff').checked = on; const o2 = document.getElementById('optDiff2'); if (o2) o2.checked = on;
  if (keep) restoreAnchor(keep);
}
$('#optDiff').onchange = e => setDiff(e.target.checked);
document.body.classList.toggle('diff', DIFF); $('#optDiff').checked = DIFF;

/* ---------- definition popup ---------- */
let DEFS_ON = true;
try { DEFS_ON = localStorage.getItem('eidas-defs') !== '0'; } catch (e) {}
function setDefs(on) {
  DEFS_ON = on; document.body.classList.toggle('nodefs', !on);
  try { localStorage.setItem('eidas-defs', on ? '1' : '0'); } catch (e) {}
  $('#optDefs').checked = on; const o2 = $('#optDefs2'); if (o2) o2.checked = on;
  if (!on) hideDef();
}
$('#optDefs').onchange = e => setDefs(e.target.checked);
function boldTerm(h) { return h.replace(/^(\s*)([‘„“"'])([^’”"']+)([’”"'])/, '$1$2<b>$3</b>$4'); }
function showDef(el) {
  const x = defVan(el.dataset.dc, el.dataset.dl, el.dataset.di); if (!x) return '';
  let src, href, kind;
  if (x.doc) {
    const T = docTitle(DOCS[x.doc]);
    src = x.doc === 'arf-main' ? 'Annex 1, tabel 3 · ' + T.code : (x.a === 'B' ? 'Bijlage' : 'Art. ' + x.a) + ', punt ' + x.n + ' · ' + T.code;
    href = x.doc === 'arf-main' ? '#view/gloss' : '#doc/' + x.doc + '/' + (LANG === 'nl' && x.nlid ? x.nlid : x.id);
    kind = x.doc === 'arf-main' ? '<span class="arfk">Definitie in de ARF · niet bindend</span>' : '<span class="own">Definitie in deze handeling</span>';
  } else {
    src = 'Art. 3, punt ' + x.n + ' · eIDAS-verordening';
    href = '#' + x.id;
    kind = '<span>Definitie in de verordening</span>';
  }
  const sameDoc = el.dataset.dc !== 'reg';
  return `<div class="dk">${kind}<span style="color:var(--faint);font-weight:500">${el.dataset.dl.toUpperCase()}</span></div><div class="dd">${boldTerm(x.h)}</div><div class="dsrc"><a href="${href}">${esc(src)} →</a>${sameDoc && !x.doc ? '<span>Geldt ook voor deze handeling</span>' : ''}</div>`;
}
// tonen, plaatsen, aanwijzen en tikken: RL.definities in bouw/gedeeld/gedeeld.js
const canHover = matchMedia('(hover: hover)').matches;
const DEFPOP = RL.definities({ kies: '.dft', vul: showDef, aan: () => DEFS_ON, boven: headerH });
function hideDef() { DEFPOP.verberg(); }
document.body.classList.toggle('nodefs', !DEFS_ON); $('#optDefs').checked = DEFS_ON;


/* ---------- shared helpers ---------- */
const docCode = id => { const d = DOCS[id]; if (!d) return id; if (d.kind === 'etsi') return 'ETSI ' + d.key; const a = A[d.nrs[0]]; return a ? a.code : id; };
const docShort = id => { const d = DOCS[id]; if (!d) return ''; if (d.kind === 'etsi') return (ETSI[d.key] || {}).desc || ''; const a = A[d.nrs[0]]; return a ? a.short : ''; };
const UORD = {}; U.forEach((u, i) => UORD[u.id] = i);
const plainOf = h => { const x = document.createElement('div'); x.innerHTML = h; x.querySelectorAll('sup, del, .vd').forEach(n => n.remove()); return x.textContent.replace(/\s+/g, ' ').trim(); };
const DOCORD = id => { const c = docCode(id); const m = c.match(/(\d{4})\/(\d+)/); return m ? +m[1] * 10000 + +m[2] : 99999999; };

/* ---------- incoming references ---------- */
function tgtLabel(u, tgt, L) {
  if (tgt === u.id) return '';
  const i = u.paras.findIndex(p => p.id === tgt); if (i < 0) return '';
  const p = u.paras[i]; let n = p.n;
  if (L === 'nl') { const N = NLD.cons[u.id]; if (N && N.ok && N.groups[N.rows[i]] && N.groups[N.rows[i]].n) n = N.groups[N.rows[i]].n.replace(/[„“”]/g, '').trim(); }
  return n ? (p.k === 'd' ? 'punt ' : 'lid ') + n : '';
}
function refsPanel(id) {
  const u = byId[id]; lastPanel = () => refsPanel(id);
  const L = LANG === 'nl' ? 'nl' : 'en';
  const list = EX.refs[L][id] || [];
  const regs = list.filter(x => x.k === 'r').sort((a, b) => UORD[a.src] - UORD[b.src]);
  const docs = list.filter(x => x.k === 'd');
  const item = (x, href, lab) => { const tl = tgtLabel(u, x.tgt, L); return `<div class="rf"><div class="rfh"><a href="${href}">${esc(lab)}</a>${tl ? `<span class="rft">verwijst naar ${esc(tl)}</span>` : ''}</div><div class="rfs">${x.s}</div></div>`; };
  let b = `<p class="note">Plaatsen waar de tekst met een link naar dit ${u.annex ? 'onderdeel' : 'artikel'} verwijst${L === 'nl' ? ' (Nederlandse tekst)' : ''}. Verwijzingen binnen hetzelfde artikel tellen niet mee. Een verwijzing die niet als link is herkend, zoals "dat artikel" of "de in lid 1 bedoelde handeling", staat er niet bij.</p>`;
  if (regs.length) b += `<div class="rgrp">In de verordening · ${regs.length}</div>` + regs.map(x => item(x, '#' + x.at, x.lab)).join('');
  if (docs.length) {
    const by = {}; docs.forEach(x => (by[x.src] = by[x.src] || []).push(x));
    b += `<div class="rgrp">In uitvoeringshandelingen · ${docs.length}</div>`;
    Object.keys(by).sort((a, c) => DOCORD(a) - DOCORD(c)).forEach(did => {
      b += `<div class="rfd"><a href="#doc/${did}">${esc(docCode(did))}</a><span>${esc(docShort(did))} · ${by[did].length}×</span></div>`;
      b += by[did].map(x => item(x, '#doc/' + did + (x.at ? '/' + x.at : ''), x.lab)).join('');
    });
  }
  if (!regs.length && !docs.length) b += '<p class="empty">Geen verwijzingen gevonden.</p>';
  openPanel('Verwezen vanuit', `${esc(unitLabel(u))} <span style="font-weight:400;color:var(--muted)">· ${esc(u.title)}</span>`, b);
}

/* ---------- citation ---------- */
function nlNumOf(u, i) {
  const N = NLD.cons[u.id], p = u.paras[i];
  if (N && N.ok) { const g = N.groups[N.rows[i]]; if (g && g.n) return g.n.replace(/[„“”]/g, '').trim(); }
  return p.n;
}
function pointsOf(p) { const out = []; p.b.forEach(b => b.forEach(s => { if (s.l && s.d === 1 && s.l !== '—' && !s.del) out.push(s.l); })); return out; }
function segText(segs, pt, nlStyle) {
  let on = !pt, d0 = 0; const lines = [];
  segs.forEach(s => {
    if (s.del) return;
    if (pt) {
      if (!on && s.l === pt && s.d === 1) { on = true; d0 = s.d; }
      else if (on && s.l && s.d <= d0 && s.l !== pt) on = false;
      else if (on && !s.l && s.d < d0) on = false;
    }
    if (!on) return;
    const lab = s.l ? (s.l === '—' || s.l === '–' ? '— ' : (nlStyle ? s.l + ') ' : '(' + s.l + ') ')) : '';
    lines.push('  '.repeat(Math.max(0, (s.d || 0) - (pt ? 1 : 0))) + lab + plainOf(s.h || ''));
  });
  return lines.join('\n');
}
function citeString(u, i, f, pt) {
  const p = u.paras[i], isDef = p.k === 'd', N = NLD.cons[u.id];
  const nlArt = N ? N.label.replace(/^Artikel\s+/i, '').replace(/^BIJLAGE\s+/i, '') : u.num;
  const nlN = p.n ? nlNumOf(u, i) : '';
  const roman = u.num.replace('ANNEX ', '');
  if (f === 'en') {
    if (u.annex) return (p.n ? `point ${p.n}${pt ? '(' + pt + ')' : ''} of ` : (pt ? `point (${pt}) of ` : '')) + `Annex ${roman} to Regulation (EU) No 910/2014`;
    let s = `Article ${u.num}`;
    if (p.n && !isDef) s += `(${p.n})`;
    if (isDef) s += `, point (${p.n})${pt ? '(' + pt + ')' : ''},`;
    else if (pt) s += `, point (${pt}),`;
    return s + ' of Regulation (EU) No 910/2014';
  }
  if (f === 'off') {
    if (u.annex) { const x = (nlN ? `, punt ${nlN}` : '') + (pt ? `, punt ${pt})` : ''); return `bijlage ${roman}` + x + (x ? ', bij' : ' bij') + ' Verordening (EU) nr. 910/2014'; }
    const x = (nlN ? (isDef ? `, punt ${nlN}` : `, lid ${nlN}`) : '') + (pt ? `, punt ${pt})` : '');
    return `artikel ${nlArt}` + x + (x ? ', van' : ' van') + ' Verordening (EU) nr. 910/2014';
  }
  if (u.annex) return `bijlage ${roman}` + (nlN ? ` punt ${nlN}` : '') + (pt ? ` onder ${pt}` : '') + ' eIDAS';
  return `artikel ${nlArt}` + (nlN ? (isDef ? ` punt ${nlN}` : ` lid ${nlN}`) : '') + (pt ? ` onder ${pt}` : '') + ' eIDAS';
}
function citeText(u, i, f, pt) {
  if (f === 'en') return segText(u.paras[i].b.flat(), pt, false);
  const N = NLD.cons[u.id];
  if (N && N.ok) { const g = N.groups[N.rows[i]]; if (g) return segText(g.segs, pt, true); }
  return '';
}
const NOTATIES = [['kort', 'Kort (NL)'], ['off', 'Officieel (NL)'], ['en', 'English']];
function regCtx(uid, i) {
  const u = byId[uid], p = u.paras[i];
  const nlOk = !!(NLD.cons[u.id] && NLD.cons[u.id].ok);
  return {kop: unitLabel(u) + (p.n ? (p.k === 'd' ? ', punt ' : ', lid ') + p.n : ''), onderdelen: pointsOf(p), heel: p.k === 'd' ? 'heel punt' : 'heel lid', notaties: NOTATIES,
    heeftTekst: f => nlOk || f === 'en', str: (f, pt) => citeString(u, i, f, pt), txt: (f, pt) => citeText(u, i, f, pt)};
}
function docCtx(did, k, i) {
  const S = SRC(did), a = S.en[k], b = S.nl[k], p = a.paras[i], q = a.rows ? b.paras[a.rows[i]] : null;
  const act = A[DOCS[did].nrs[0]], dec = act && act.kind !== 'reg';
  const nlName = (dec ? 'Uitvoeringsbesluit (EU) ' : 'Uitvoeringsverordening (EU) ') + act.nr, enName = (dec ? 'Implementing Decision (EU) ' : 'Implementing Regulation (EU) ') + act.nr;
  const pts = []; p.segs.forEach(s => { if (s.l && s.d === 1 && s.l !== '—' && s.l !== '–') pts.push(s.l); });
  const isNum = x => /^\d/.test(x);
  const str = (f, pt) => {
    if (f === 'en') return `Article ${a.num}` + (p.n ? `(${p.n})` : '') + (pt ? `, point (${pt}),` : '') + ` of ${enName}`;
    const an = b && b.num ? b.num : a.num, ln = q && q.n ? q.n : p.n;
    if (f === 'off') { const x = (ln ? `, lid ${ln}` : '') + (pt ? (isNum(pt) ? `, punt ${pt}` : `, punt ${pt})`) : ''); return `artikel ${an}` + x + (x ? ', van ' : ' van ') + nlName; }
    return `artikel ${an}` + (ln ? ` lid ${ln}` : '') + (pt ? (isNum(pt) ? ` punt ${pt}` : ` onder ${pt}`) : '') + ` ${nlName}`;
  };
  const txt = (f, pt) => f === 'en' ? segText(p.segs, pt, false) : (q ? segText(q.segs, pt, true) : '');
  return {kop: docCode(did) + ' · art. ' + a.num + (p.n ? ', lid ' + p.n : ''), onderdelen: pts, heel: p.n ? 'heel lid' : 'hele alinea', notaties: NOTATIES, heeftTekst: f => !!q || f === 'en', str, txt};
}
const CITE = RL.citeer({
  ctx: b => b.dataset.cd ? docCtx(b.dataset.cd, +b.dataset.ck, +b.dataset.ci) : regCtx(b.dataset.cu, +b.dataset.ci),
  woorden: () => ({titel: 'Citeren', notatie: 'Notatie', onderdeel: 'Onderdeel', tekst: 'Tekst', alleen: 'Alleen vindplaats', met: 'Met tekst',
    geenTekst: 'Geen Nederlandse tekst per lid beschikbaar', kopieer: 'Kopiëren', ok: 'Gekopieerd', mislukt: 'Kopiëren lukte niet, selecteer de tekst hierboven'}),
  boven: headerH, voorOpenen: () => hideDef()
});

/* ---------- glossary ---------- */
let GF = 'all';
const gnorm = h => plainOf(h).toLowerCase().replace(/^[‘„“"'][^’”"']+[’”"']\s*(means|:)\s*:?/, '').replace(/[^\p{L}\p{N}]/gu, '');
function srcChip(s) { return s.s === 'reg' ? `<span class="reg">Art. 3(${esc(s.n)})</span>` : `<span>${esc(docCode(s.s))}</span>`; }
function srcLink(s, L) {
  if (s.s === 'reg') return `<a href="#${s.id}">Art. 3, punt ${esc(L === 'nl' && s.nn || s.n)} · eIDAS</a>`;
  const where = s.a === 'B' ? 'bijlage' : 'art. ' + s.a;
  return `<a href="#doc/${s.s}/${L === 'nl' && s.nlid ? s.nlid : s.id}">${esc(docCode(s.s))} · ${where}, punt ${esc(s.n)}</a>`;
}
function occOf(r, L) {
  const u = {}, d = {};
  r.src.forEach(s => {
    Object.entries(L === 'nl' ? s.oun : s.ou).forEach(([k, v]) => u[k] = (u[k] || 0) + v);
    Object.entries(L === 'nl' ? s.odn : s.od).forEach(([k, v]) => d[k] = (d[k] || 0) + v);
  });
  const tot = Object.values(u).reduce((a, b) => a + b, 0) + Object.values(d).reduce((a, b) => a + b, 0);
  return {u, d, tot};
}
function renderGloss() {
  const q = ($('#qg').value || '').trim().toLowerCase();
  const L = LANG === 'nl' ? 'nl' : 'en';
  const nlT = r => r.nlv.length ? r.nlv[0][0] : '';
  const rows = EX.gloss.slice();
  if (L === 'nl') rows.sort((a, b) => nlT(a).localeCompare(nlT(b), 'nl', {sensitivity: 'base'}));
  let h = '', n = 0;
  rows.forEach(r => {
    const isReg = r.src.some(s => s.s === 'reg');
    if (GF === 'reg' && !isReg) return; if (GF === 'acts' && isReg) return;
    if (GF === 'vary' && !r.vary) return; if (GF === 'dvar' && !r.dvar) return; if (GF === 'arf') return;
    if (q && !(r.en.toLowerCase().includes(q) || r.nlv.some(v => v[0].toLowerCase().includes(q)))) return;
    n++;
    const o = occOf(r, L);
    const chips = r.src.length > 3 ? r.src.slice(0, 2).map(srcChip).join('') + `<span>+${r.src.length - 2}</span>` : r.src.map(srcChip).join('');
    const nlv = r.nlv.map((v, i) => i ? `<i>/ ${esc(v[0])}</i>` : esc(v[0])).join(' ');
    let body = '';
    if (r.vary) body += `<div class="gvar"><b>Nederlandse vertaling wisselt.</b> ${r.nlv.map(v => `“${esc(v[0])}” in ${v[1].map(s => s === 'reg' ? 'de verordening' : esc(docCode(s))).join(', ')}`).join('; ')}.</div>`;
    if (r.dvar) body += `<div class="gvar"><b>De definitie verschilt per handeling.</b> Hieronder staat elke versie apart, met de handelingen die haar gebruiken.</div>`;
    const groups = []; r.src.forEach(s => { const k = gnorm(s.he) + '|' + gnorm(s.hn || ''); let g = groups.find(x => x.k === k); if (!g) groups.push(g = {k, s: []}); g.s.push(s); });
    groups.forEach(g => {
      const s0 = g.s[0];
      body += `<div class="gdef"><div class="gsrc">${g.s.map(s => srcLink(s, L)).join('<span>·</span>')}</div><div class="gtx"><div data-l="EN" class="gen">${boldTerm(s0.he)}</div><div data-l="NL" class="gnl">${s0.hn ? boldTerm(s0.hn) : '<span style="color:var(--faint)">Geen Nederlandse tekst</span>'}</div></div></div>`;
    });
    const ul = Object.keys(o.u).sort((a, b) => UORD[a] - UORD[b]);
    const dl = Object.keys(o.d).sort((a, b) => DOCORD(a) - DOCORD(b));
    if (ul.length || dl.length) {
      body += `<div class="gocc">`;
      if (ul.length) body += `<div>In de verordening in ${ul.length} ${ul.length === 1 ? 'artikel of bijlage' : 'artikelen en bijlagen'}:</div><div class="chips">${ul.map(id => `<a href="#${id}" title="${o.u[id]}×">${esc(unitLabel(byId[id]).replace('Art. ', ''))}</a>`).join('')}</div>`;
      if (dl.length) body += `<div style="margin-top:8px">In ${dl.length} uitvoeringshandeling${dl.length === 1 ? '' : 'en'}:</div><div class="chips">${dl.map(id => `<a href="#doc/${id}">${esc(docCode(id))} · ${o.d[id]}×</a>`).join('')}</div>`;
      body += `</div>`;
    } else body += `<div class="gocc">Komt buiten de definitie zelf niet voor in de ${L === 'nl' ? 'Nederlandse' : 'Engelse'} tekst.</div>`;
    const badges = (r.vary ? `<span class="warn">NL wisselt</span>` : '') + (r.dvar ? `<span class="warn">def. wisselt</span>` : '');
    h += `<details class="grw"><summary><span class="ge">${esc(r.en)}</span><span class="gn">${nlv}</span><span class="gs">${chips}${badges}</span><span class="go" title="Aantal keer dat het begrip voorkomt (${L.toUpperCase()})">${o.tot}×</span></summary><div class="gb">${body}</div></details>`;
  });
  const head = `<div class="gcount">${n} van ${EX.gloss.length} begrippen${L === 'nl' ? ', gesorteerd op de Nederlandse term' : ''}</div><div class="ghead"><span>Engels</span><span>Nederlands</span><span>Gedefinieerd in</span><span>Voorkomen</span></div>`;
  const ab = arfGloss(q);
  $('#glist').innerHTML = (n ? head + h : (GF === 'arf' ? '' : '<p class="empty">Geen begrippen gevonden.</p>')) + ab;
}
$('#gfilter').addEventListener('click', e => { const b = e.target.closest('[data-gf]'); if (!b) return; GF = b.dataset.gf; $('#gfilter').querySelectorAll('[data-gf]').forEach(x => x.setAttribute('aria-pressed', x === b)); renderGloss(); });
$('#qg').addEventListener('input', () => { clearTimeout(window._gq); window._gq = setTimeout(renderGloss, 150); });

/* ---------- deadlines ---------- */
let DK = 'all', DS = 'all';
const fmtDate = iso => new Date(iso + 'T12:00:00').toLocaleDateString('nl-NL', {day: 'numeric', month: 'long', year: 'numeric'});
function relDays(iso) {
  const now = new Date(); now.setHours(12, 0, 0, 0);
  const d = Math.round((new Date(iso + 'T12:00:00') - now) / 864e5);
  if (d === 0) return 'vandaag';
  const a = Math.abs(d), s = a < 60 ? a + ' dagen' : (a < 730 ? Math.round(a / 30.4) + ' maanden' : (a / 365.25).toFixed(1).replace('.', ',') + ' jaar');
  return d > 0 ? 'over ' + s : s + ' geleden';
}
function dlLink(x) {
  if (x.src === 'reg') return `<a href="#${x.at}">${esc(x.lab)}</a>`;
  return `<a href="#doc/${x.src}${x.at ? '/' + x.at : ''}">${esc(docCode(x.src))} · ${esc(x.lab)}</a>`;
}
function renderDl() {
  const L = LANG === 'nl' ? 'nl' : 'en';
  const q = ($('#qd').value || '').trim().toLowerCase();
  const items = EX.dl[L].filter(x => {
    if (DS === 'reg' && x.src !== 'reg') return false; if (DS === 'acts' && x.src === 'reg') return false;
    if (DK !== 'all' && x.k !== DK) return false;
    if (q) { const hay = (x.lab + ' ' + (x.src === 'reg' ? '' : docCode(x.src)) + ' ' + x.s.replace(/<[^>]+>/g, '') + ' ' + (x.wat || '') + ' ' + x.v).toLowerCase(); if (!hay.includes(q)) return false; }
    return true;
  });
  const today = new Date(); const tiso = today.getFullYear() + '-' + String(today.getMonth() + 1).padStart(2, '0') + '-' + String(today.getDate()).padStart(2, '0');
  let h = '';
  const afg = DK === 'p' ? [] : AFG.filter(x => {
    if (DS === 'reg' && x.src !== 'reg') return false; if (DS === 'acts' && x.src === 'reg') return false;
    const per = EX.dl[L].find(y => y.src === x.src && y.at === x.at && y.k === 'p');
    x.s = per ? per.s : '';
    x.lab2 = L === 'nl' ? x.labnl : x.lab;
    if (q) { const hay = (x.lab2 + ' ' + (x.src === 'reg' ? '' : docCode(x.src)) + ' ' + x.s.replace(/<[^>]+>/g, '') + ' ' + x.wat + ' afgeleid').toLowerCase(); if (!hay.includes(q)) return false; }
    return true;
  });
  const dates = items.filter(x => x.k === 'd').concat(afg);
  if (dates.length) {
    const by = {}; dates.forEach(x => (by[x.v] = by[x.v] || []).push(x));
    const fut = Object.keys(by).filter(d => d >= tiso).sort(), past = Object.keys(by).filter(d => d < tiso).sort().reverse();
    const nF = fut.reduce((a, d) => a + by[d].length, 0), nP = past.reduce((a, d) => a + by[d].length, 0);
    const day = d => {
      const its = by[d].sort((a, b) => (a.src === 'reg' ? -1 : DOCORD(a.src)) - (b.src === 'reg' ? -1 : DOCORD(b.src)) || (UORD[(a.at || '').replace(/-(\d+|def-.*)$/, '')] || 0) - (UORD[(b.at || '').replace(/-(\d+|def-.*)$/, '')] || 0));
      return `<div class="dlday ${d < tiso ? 'past' : 'fut'}"><div><div class="dd1">${fmtDate(d)}</div><div class="dd2">${relDays(d)}</div></div><div>${its.map(x => x.afg
        ? `<div class="dli afg"><div class="dlh">${dlLink(Object.assign({}, x, {lab: x.lab2}))}<span class="afgtag">afgeleid</span></div><div class="dlw">${esc(x.wat)}</div><div class="dls">${x.s}</div><div class="dlr">${afgCalc(x)}</div></div>`
        : `<div class="dli"><div class="dlh">${dlLink(x)}</div>${x.wat ? `<div class="dlw">${esc(x.wat)}</div>` : ''}<div class="dls">${x.s}</div></div>`).join('')}</div></div>`;
    };
    h += `<div class="dlsec">Komende data · ${nF}</div>` + (fut.length ? fut.map(day).join('') : '<p class="empty">Geen komende data.</p>');
    h += `<div class="dltoday">Vandaag · ${fmtDate(tiso)}</div>`;
    if (past.length) h += `<details class="dlpast"${DK === 'd' || q ? ' open' : ''}><summary class="dlsec">Verstreken data · ${nP} <span>(nieuwste eerst)</span></summary>${past.map(day).join('')}</details>`;
  }
  const pers = items.filter(x => x.k === 'p');
  if (pers.length) {
    h += `<div class="dlsec">Termijnen · ${pers.length}</div>`;
    const by = {}; pers.forEach(x => (by[x.src] = by[x.src] || []).push(x));
    Object.keys(by).sort((a, b) => (a === 'reg' ? -1 : DOCORD(a)) - (b === 'reg' ? -1 : DOCORD(b))).forEach(src => {
      h += src === 'reg' ? `<div class="dlgrp"><a href="#view/text">eIDAS-verordening</a><span>${by[src].length} termijn${by[src].length === 1 ? '' : 'en'}</span></div>` : `<div class="dlgrp"><a href="#doc/${src}">${esc(docCode(src))}</a><span>${esc(docShort(src))} · ${by[src].length}</span></div>`;
      h += by[src].map(x => { const af = AFG.find(y => y.src === x.src && y.at === x.at); return `<div class="dli"><div class="dlh">${dlLink(x)}<span class="dlv">${esc(x.v)}</span>${af ? `<span class="afgtag" title="${esc(afgCalc(af).replace(/<[^>]+>/g, ''))}">${fmtD(af.v)} · afgeleid</span>` : ''}</div><div class="dls">${x.s}</div></div>`; }).join('');
    });
  }
  $('#dllist').innerHTML = h || '<p class="empty">Niets gevonden.</p>';
}
$('#dlfilter').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.dk) { DK = b.dataset.dk; $('#dlfilter').querySelectorAll('[data-dk]').forEach(x => x.setAttribute('aria-pressed', x === b)); }
  if (b.dataset.ds) { DS = b.dataset.ds; $('#dlfilter').querySelectorAll('[data-ds]').forEach(x => x.setAttribute('aria-pressed', x === b)); }
  renderDl();
});
$('#qd').addEventListener('input', () => { clearTimeout(window._dq); window._dq = setTimeout(renderDl, 150); });
renderGloss(); renderDl();


/* ---------- hoofdlijnen: lagenkaart ---------- */
const CHNOTE = {'CHAPTER V': 'Artikel 48 regelt de comitéprocedure waarlangs alle uitvoeringshandelingen worden vastgesteld.'};
/* doorwerking van de ETSI-normen per handeling: v = verplicht, p = vermoeden van conformiteit, r = referentie */
const MODE = {
  '2024/2979': ['v', 'Art. 12, lid 2, onder c, van de handeling: toepassingen voor het aanmaken van handtekeningen moeten "at least the mandatory formats referred to in Annex IV" ondersteunen. Verplicht is alleen PAdES (EN 319 142-1, sinds 2026/1731 V1.2.1); XAdES, JAdES, CAdES en ASiC staan in bijlage IV onder "optional signature or seal formats".'],
  '2025/848': ['v', 'Bijlage IV, punt 3, en bijlage V, punt 3, van de handeling (via art. 7): het certificaatbeleid "shall … comply with" ETSI EN 319 411-1. Sinds 2026/1730: TS 119 411-8 (toegangscertificaten) en TS 119 475 (registratiecertificaten). Voor de API van het register (art. 3, lid 5 en 6, en bijlage II) wijst de handeling geen norm aan. Bijlage II stelt alleen functionele eisen: REST, JSON, ondertekend volgens JWS, OpenAPI 3. De technische specificatie TS5 van de Commissie werkt die API uit, maar is niet bindend. ETSI zet TS5 om in EN 319 486, die nog in voorbereiding is (stable draft van 23 november 2026).'],
  '2026/1730': ['v', 'Bijlage II en III van de handeling vervangen de normtekst in bijlage IV en V van 2025/848: "shall, as applicable, comply with standard ETSI TS 119 411-8" en "shall comply with ETSI TS 119 475". EN 319 411-1 wordt daarbij geschrapt.'],
  '2026/1731': ['v', 'Art. 1 tot en met 4 van de handeling: "shall comply with at least one of the standards" en "shall ensure … comply with the technical specifications".'],
  '2025/2162': ['v', 'Art. 2 en 6 van de handeling: accreditatie en conformiteitsbeoordelingsschema\'s moeten de normen uit de bijlagen bevatten ("shall").'],
  '2015/1505': ['v', 'Art. 1 tot en met 3 van het besluit: vertrouwenslijsten "shall comply with the technical specifications set out in Annex I".'],
  '2025/2164': ['v', 'Wijzigt bijlage I van 2015/1505; de verwijzing is even dwingend als daar.'],
  '2025/1566': ['v', 'Art. 24, lid 1 bis en 1 ter, eIDAS: de identiteitsverificatie gebeurt "in accordance with the implementing acts referred to in paragraph 1c".'],
  '2026/248': ['e', 'Art. 1 van de handeling: lidstaten die een geavanceerde handtekening of een geavanceerd zegel eisen "shall recognise" de formaten uit de bijlagen. Art. 2 laat alternatieve formaten toe; ondertekenaars zijn niet verplicht de normen te volgen.'],
  '2025/2527': ['v', 'Art. 45, lid 1, eIDAS: de beoordeling van de naleving "shall be carried out in accordance with" de normen.'],
  '2025/1569': ['v', 'Art. 3 van de handeling: aanbieders "shall comply with the list of reference standards and specifications set out in Annex I". Let op: de verordening zelf formuleert dit voor de Pub-EAA als vermoeden (art. 45 septies, lid 5: "shall be deemed to be compliant") en voor de QEAA als beoordelingsmaatstaf (art. 45 quinquies, lid 2). Of de normen voor een Pub-EAA-uitgever een plicht zijn of een route naar dat vermoeden, is daarmee niet uitgemaakt.'],
  '2026/1735': ['v', 'Wijzigt 2025/1569; de vervangen bijlagen zijn even dwingend ("shall comply with the requirements set out in Annex II").'],
  '2025/2160': ['p', 'Art. 19 bis, lid 2, eIDAS: naleving wordt vermoed als aan de normen is voldaan.'],
  '2025/1943': ['p', 'Art. 28, lid 6, en art. 38, lid 6, eIDAS: naleving van bijlage I en III wordt vermoed als het certificaat aan de normen voldoet.'],
  '2025/1945': ['p', 'Art. 32, lid 1, en art. 32 bis, lid 3, eIDAS: naleving wordt vermoed als de validering aan de normen voldoet.'],
  '2025/1942': ['p', 'Art. 33, lid 2, eIDAS: naleving wordt vermoed als de valideringsdienst aan de normen voldoet.'],
  '2025/1946': ['p', 'Art. 34, lid 1 bis, eIDAS: naleving wordt vermoed als de bewaringsdienst aan de normen voldoet.'],
  '2025/1929': ['p', 'Art. 42, lid 1 bis, eIDAS: naleving wordt vermoed als binding en tijdsbron aan de normen voldoen.'],
  '2025/1944': ['p', 'Art. 44, lid 1 bis, eIDAS: naleving wordt vermoed als het verzenden en ontvangen aan de normen voldoet.'],
  '2025/2532': ['p', 'Art. 45 decies, lid 2, eIDAS: naleving wordt vermoed als de archiveringsdienst aan de normen voldoet.'],
  '2025/2531': ['p', 'Art. 45 duodecies, lid 2, eIDAS: naleving wordt vermoed als het register aan de normen voldoet.'],
  '2026/798': ['c', 'Bijlage van de handeling (art. 5 bis, lid 24, eIDAS): "Conformance is assessed against" ETSI TS 119 461. Volgens overweging 6 moet de aanbieder van PID (of wie namens die de identiteit verifieert) daaraan voldoen bij onboarding op afstand.'],
  '2025/1567': ['r', 'Art. 29 bis, lid 2, eIDAS: een lijst normen "for the purposes of paragraph 1". Verordening en handeling bevatten geen uitdrukkelijke verplichting of vermoeden.']
};
const MLAB = {v: 'Verplicht', c: 'Verplicht onder voorwaarden', p: 'Vermoeden van conformiteit', e: 'Erkenningsplicht (lidstaten)', r: 'Referentie'};
const MORD = 'vcper';
const MCLS = {v: 'mv', c: 'mvw', p: 'mp', e: 'mek', r: 'mr'};
const romanOf = ch => ch.replace('CHAPTER ', '');
const chNl = ch => 'Hoofdstuk ' + romanOf(ch).replace(/a$/, ' bis');
function layerCols() {
  const cols = [], by = {}, unitCol = {};
  U.forEach(u => {
    if (u.annex) return;
    const k = u.ch + '|' + (u.sec || '');
    if (!by[k]) { by[k] = {k, ch: u.ch, cht: u.cht, sec: u.sec, sect: u.sect, units: [], acts: new Map(), norms: new Map()}; cols.push(by[k]); }
    by[k].units.push(u); unitCol[u.num] = by[k];
  });
  D.acts.filter(a => !a.repealedBy).forEach(a => (a.basis || []).forEach(b => {
    const m = b.match(/^(\d+[a-z]?)/); const c = m && unitCol[m[1]]; if (!c) return;
    if (!c.acts.has(a.nr)) c.acts.set(a.nr, []); c.acts.get(a.nr).push(b);
  }));
  cols.forEach(c => c.acts.forEach((bs, nr) => {
    const md = (MODE[nr] || ['r'])[0];
    curKeys(nr).forEach(k => { if (!c.norms.has(k)) c.norms.set(k, new Set()); c.norms.get(k).add(md); });
  }));
  return cols;
}
const LCOLS = layerCols();
const secCode = c => romanOf(c.ch) + (c.sec ? '.' + c.sec.replace('SECTION ', '') : '');
const strongest = s => [...MORD].find(m => s.has(m)) || 'r';
function artLabel(u) { if (LANG === 'nl' && NLD.cons[u.id]) return NLD.cons[u.id].label.replace(/^Artikel\s+/, ''); return u.num; }
function lcard(c) {
  const n = c.units.length, first = c.units[0], last = c.units[n - 1];
  const nI = c.units.filter(u => u.st === 'I').length, nR = c.units.filter(u => u.st === 'R').length;
  const k = c.ch + '|' + (c.sec || '');
  const title = c.sec ? (SECNL[k] || cap(c.sect)) : (CHNL[c.ch] || cap((c.cht || '').toLowerCase()));
  const titleEn = c.sec ? cap(c.sect) : cap((c.cht || '').toLowerCase());
  const lk = chNl(c.ch) + (c.sec ? ' · ' + c.sec.replace('SECTION', 'Afdeling') : '');
  const range = n > 1 ? `art. ${artLabel(first)} – ${artLabel(last)}` : `art. ${artLabel(first)}`;
  let h = `<div class="lcard"><div class="lt l1"><div class="lk">${esc(lk)}</div><div class="lh"><a href="#${first.id}">${esc(title)}</a></div><div class="len">${esc(titleEn)}</div>`;
  h += `<div class="lm">${range} · ${n} artikel${n === 1 ? '' : 'en'}${nI ? ` · <b>${nI} ingevoegd</b>` : ''}${nR ? ` · <b class="r">${nR} gewijzigd</b>` : ''}</div>`;
  const arfSet = new Set(); c.units.forEach(u => ARFU[u.id] && ARFU[u.id].forEach((k, i) => arfSet.add(i)));
  if (arfSet.size) h += `<div class="lm" style="margin-top:3px"><a href="#" class="arfl" data-arfscope="sec:${esc(c.k)}" title="Gekoppelde high-level requirements uit de ARF (niet bindend)">ARF: ${arfSet.size} eisen →</a></div>`;
  h += `</div>`;
  // connector 1: grondslagen
  const bas = [...new Set([...c.acts.values()].flat())].sort((a, b) => artSort(a) - artSort(b));
  h += `<div class="lc">${bas.length ? 'grondslag in art. ' + bas.map(esc).join(', ') : `<span class="none">${esc(CHNOTE[c.ch] || 'geen grondslag voor uitvoeringshandelingen')}</span>`}</div>`;
  // tier 2: acts
  const acts = [...c.acts.keys()].sort((a, b) => DOCORD('cir-' + a.replace('/', '-')) - DOCORD('cir-' + b.replace('/', '-')));
  h += `<div class="lt l2">`;
  if (acts.length) {
    h += `<div class="ln"><b>${acts.length}</b>uitvoeringshandeling${acts.length === 1 ? '' : 'en'}</div><div class="lacts">`;
    h += acts.map(nr => { const a = A[nr], md = (MODE[nr] || [null])[0], et = curKeys(nr).length;
      return `<button class="lact${a.amends ? ' amd' : ''}" data-act="${a.nr}" title="${esc(a.code + ' · ' + a.nl)}"><i class="${et && md ? MCLS[md] : ''}" style="${et && md ? '' : 'background:transparent;border:1px solid var(--rule)'}"></i><code>${esc(a.nr)}</code><span>${esc(a.short)}</span></button>`; }).join('');
    h += `</div>`;
  } else h += `<div class="empty2">Geen uitvoeringshandelingen</div>`;
  h += `</div>`;
  // connector 2: doorwerking
  const cnt = {v: 0, c: 0, p: 0, e: 0, r: 0}; acts.forEach(nr => { if (curKeys(nr).length) cnt[(MODE[nr] || ['r'])[0]]++; });
  const parts = [...MORD].filter(m => cnt[m]).map(m => `${cnt[m]} ${MLAB[m].toLowerCase()}`);
  h += `<div class="lc">${parts.length ? 'handelingen met ETSI-verwijzing: ' + parts.join(' · ') : `<span class="none">${acts.length ? 'geen verwijzing naar ETSI-normen' : '–'}</span>`}</div>`;
  // tier 3: norms
  h += `<div class="lt l3">`;
  if (c.norms.size) {
    const ks = [...c.norms.keys()].sort((a, b) => { const ma = MORD.indexOf(strongest(c.norms.get(a))), mb = MORD.indexOf(strongest(c.norms.get(b))); return ma - mb || a.localeCompare(b, 'en', {numeric: true}); });
    h += `<div class="ln"><b>${ks.length}</b>ETSI-norm${ks.length === 1 ? '' : 'en'}</div><div class="echips">` + ks.map(k => { const s = c.norms.get(k), m = strongest(s); return echip(k).replace('class="echip', `class="echip m-${m}`).replace(/title="([^"]*)"/, (x, tt) => `title="${tt} · ${[...s].map(z => MLAB[z].toLowerCase()).join(' en ')}"`); }).join('') + `</div>`;
  } else h += `<div class="empty2">${acts.length ? 'Geen ETSI-normen. De handelingen in deze afdeling verwijzen niet naar ETSI.' : 'Geen ETSI-normen'}</div>`;
  h += `</div></div>`;
  return h;
}
function renderLayers() {
  const el = document.getElementById('layers'); if (!el) return;
  const nActs = D.acts.filter(a => !a.repealedBy).length, nE = Object.keys(ETSI).length;
  let h = `<h1>Verordening, uitvoeringshandelingen en normen</h1><p class="lead">Per hoofdstuk en afdeling van de verordening: hoeveel artikelen er zijn, welke uitvoeringshandelingen erop zijn gebaseerd en naar welke ETSI-normen die handelingen verwijzen. De kleur geeft aan hoe een norm doorwerkt. Klik op een handeling of norm voor de details; de tab Details toont alle afzonderlijke verbanden.</p>`;
  h += `<div class="lexpl">
    <div><b class="h">Verordening</b><span class="who">Europees Parlement en Raad</span><br>Verordening (EU) 910/2014, gewijzigd bij 2024/1183. Werkt rechtstreeks in alle lidstaten. Bevat de eisen en geeft de Commissie op veel plaatsen de opdracht om met uitvoeringshandelingen normen, specificaties en procedures vast te stellen.</div>
    <div><b class="h">Uitvoeringshandelingen</b><span class="who">Europese Commissie · art. 48</span><br>${nActs} uitvoeringsverordeningen en uitvoeringsbesluiten. De Commissie stelt ze vast via de onderzoeksprocedure: een comité van de lidstaten moet instemmen. Ze zijn bindend, werken de eisen technisch uit en wijzen vaak ETSI-normen aan.</div>
    <div><b class="h">ETSI-normen</b><span class="who">ETSI · private normalisatie</span><br>${nE} normen waarnaar de handelingen verwijzen. Een norm is uit zichzelf niet bindend en werkt alleen door via de handeling, op een van vijf manieren:
      <ul><li><i class="mv"></i><b>Verplicht</b>: de handeling of de verordening schrijft voor dat de norm wordt toegepast.</li>
      <li><i class="mp"></i><b>Vermoeden van conformiteit</b>: wie de norm volgt, wordt vermoed aan de eisen van de verordening te voldoen. Aantonen op een andere manier blijft in beginsel mogelijk.</li>
      <li><i class="mvw"></i><b>Verplicht onder voorwaarden</b>: de norm moet worden toegepast, maar alleen in een bepaalde situatie of door een bepaalde partij.</li>
      <li><i class="mek"></i><b>Erkenningsplicht (lidstaten)</b>: lidstaten moeten wat volgens de norm is gemaakt erkennen; wie ondertekent of uitgeeft mag ook andere formaten gebruiken.</li>
      <li><i class="mr"></i><b>Referentie</b>: de handeling noemt de normen zonder uitdrukkelijke verplichting of vermoeden.</li></ul></div></div>`;
  const blocks = [
    ['Hoofdstuk I en II · Algemeen en elektronische identificatie', c => c.ch === 'CHAPTER I' || c.ch === 'CHAPTER II'],
    ['Hoofdstuk III · Vertrouwensdiensten', c => c.ch === 'CHAPTER III'],
    ['Hoofdstuk IV tot en met VI · Documenten, governance, uitvoering en slotbepalingen', c => !['CHAPTER I', 'CHAPTER II', 'CHAPTER III'].includes(c.ch)]];
  blocks.forEach(([t, f]) => { h += `<div class="lblock"><h2>${esc(t)}</h2><div class="lgrid">${LCOLS.filter(f).map(lcard).join('')}</div></div>`; });
  // shared norms
  const sh = new Map(); LCOLS.forEach(c => c.norms.forEach((s, k) => { if (!sh.has(k)) sh.set(k, []); sh.get(k).push(c); }));
  const shared = [...sh.entries()].filter(([, cs]) => cs.length > 1).sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0], 'en', {numeric: true}));
  if (shared.length) {
    h += `<div class="lblock"><h2>Normen die in meer dan één afdeling terugkomen · ${shared.length}</h2><div class="lshared">`;
    h += shared.map(([k, cs]) => { const ms = new Set(); cs.forEach(c => c.norms.get(k).forEach(m => ms.add(m)));
      return `<div class="row"><div>${echip(k).replace('class="echip', `class="echip m-${strongest(ms)}`)}</div><div class="secs">${cs.map(c => `<a href="#${c.units[0].id}" title="${esc(c.sec ? (SECNL[c.k] || c.sect) : (CHNL[c.ch] || c.cht))}">${esc(secCode(c))}</a>`).join('')}</div><div class="n">${ETSI[k] ? ETSI[k].refs.length : 0} handeling${ETSI[k] && ETSI[k].refs.length === 1 ? '' : 'en'} · ${[...ms].map(m => MLAB[m].toLowerCase()).join(', ')}</div></div>`; }).join('');
    h += `</div></div>`;
  }
  // rationale
  const rows = D.acts.filter(a => !a.repealedBy && curKeys(a.nr).length).sort((a, b) => MORD.indexOf((MODE[a.nr] || ['r'])[0]) - MORD.indexOf((MODE[b.nr] || ['r'])[0]) || DOCORD('cir-' + a.nr.replace('/', '-')) - DOCORD('cir-' + b.nr.replace('/', '-')));
  h += `<details class="lwhy"><summary>Hoe is de doorwerking per handeling bepaald?</summary><p>Per handeling met ETSI-verwijzingen is gekeken naar de grondslag in de verordening en naar de artikelen van de handeling zelf. Bevat het artikel van de verordening een vermoeden van conformiteit ("shall be presumed"), dan staat er vermoeden. Schrijft de handeling of de verordening voor dat de normen worden toegepast ("shall comply with", "in accordance with"), dan staat er verplicht. Binnen één handeling kan een enkele norm anders werken, bijvoorbeeld als die alleen informatief wordt genoemd; dat is hier niet per norm uitgesplitst. Dit is een eigen juridische duiding, controleer bij gebruik de bepaling zelf.</p><table><thead><tr><th>Handeling</th><th>Doorwerking</th><th>Onderbouwing</th></tr></thead><tbody>`;
  h += rows.map(a => { const m = (MODE[a.nr] || ['r', 'Niet beoordeeld.']); return `<tr><td><a href="#doc/cir-${a.nr.replace('/', '-')}">${esc(a.code)}</a></td><td><span class="mt"><i class="${MCLS[m[0]]}"></i>${MLAB[m[0]]}</span></td><td>${esc(m[1])}</td></tr>`; }).join('');
  h += `</tbody></table></details>`;
  el.innerHTML = h;
}
/* ---------- normenrooster (ETSI TR 119 000) ---------- */
const RAREA = {0: 'Generiek', 1: 'Aanmaken en valideren van handtekeningen', 2: 'Middelen voor het aanmaken van handtekeningen', 3: 'Cryptografische suites', 4: 'Verleners van vertrouwensdiensten', 5: 'Aanbieders van vertrouwenstoepassingen', 6: 'Vertrouwenslijsten'};
const RTYPE = {0: 'Richtsnoeren', 1: 'Beleids- en beveiligingseisen', 2: 'Technische specificaties', 3: 'Conformiteitsbeoordeling', 4: 'Testen en interoperabiliteit'};
const RTYPEX = {1: 'eisen aan de organisatie en de processen van de aanbieder, getoetst bij de conformiteitsbeoordeling', 2: 'formaten, profielen en protocollen die je implementeert', 3: 'eisen aan de instantie die de aanbieder beoordeelt'};
const RSUB = {10: 'Algemeen', 12: 'CAdES', 13: 'XAdES', 14: 'PAdES', 16: 'ASiC-containers', 17: 'Handtekeningbeleid', 18: 'JAdES',
  40: 'Alle vertrouwensdiensten', 41: 'Certificaten', 42: 'Tijdstempels', 43: 'Ondertekenen op afstand', 44: 'Validatiediensten', 46: 'Identiteitsverificatie', 47: 'Attestaties van attributen en de wallet', 49: 'Betaaldiensten (PSD2)',
  51: 'Bewaardiensten', 52: 'Aangetekende elektronische bezorging', 53: 'Registered electronic mail', 61: 'Vertrouwenslijsten'};
const RDT = {TS: 'Technische specificatie (ETSI)', TR: 'Technisch rapport (ETSI)', EN: 'Europese norm', ES: 'ETSI-standaard', EG: 'ETSI-gids', SR: 'Speciaal rapport (ETSI)'};
function rParse(k) {
  const m = k.match(/^([A-Z]{2})\s+(\d)19\s+(\d)(\d)(\d)(?:-(\d+))?$/);
  return m ? {dt: m[1], area: +m[3], sub: +(m[3] + m[4]), type: +m[5], part: m[6] || ''} : null;
}
const RN = DX.etsi.map(e => ({e, p: rParse(e.key)})).filter(x => x.p);
const RACTS = new Map(); // nr -> set van normen
D.acts.forEach(a => { const ks = curKeys(a.nr); if (ks.length) RACTS.set(a.nr, new Set(ks)); });
let RSEL = null;
function rStrong(e) { const s = new Set(normActs(e.key).map(nr => (MODE[nr] || ['r'])[0])); return strongest(s); }
function renderRooster() {
  const el = $('#rooster'); if (!el) return;
  const types = [0, 1, 2, 3, 4].filter(t => RN.some(x => x.p.type === t));
  const outside = RN.filter(x => x.p.type > 4);
  const cols = types.concat(outside.length ? ['x'] : []);
  const missing = [0, 1, 2, 3, 4].filter(t => !types.includes(t));
  const chip = x => { const e = x.e, n = normActs(e.key).length;
    return `<button class="rchip${e.doc ? ' in' : ''} m-${rStrong(e)}" data-rk="${esc(e.key)}" title="${esc(e.key + ' · ' + (e.desc || '') + ' · ' + RDT[x.p.dt])}"><span class="rk"><i>${esc(x.p.dt)}</i>${esc(e.key.replace(/^[A-Z]{2}\s+/, ''))}</span><span class="rd">${esc(e.desc || '')}</span><span class="rn" title="${n} handeling${n === 1 ? '' : 'en'} verwijzen hiernaar">${n}</span></button>`; };
  let h = `<h1>Normen ingedeeld volgens het ETSI-kader</h1>
  <p class="lead">ETSI nummert zijn normen voor elektronische handtekeningen en vertrouwensdiensten volgens een vast schema (ETSI TR 119 000). In bijvoorbeeld EN 319 <b>4</b>1<b>1</b> geeft het eerste cijfer na 19 het gebied (4: verleners van vertrouwensdiensten), het tweede het subgebied (1: certificaten) en het laatste het soort document (1: beleids- en beveiligingseisen). Zo zie je per handeling naar wat voor normen die verwijst. Kies een handeling: het rooster toont dan alleen de rijen met normen waarnaar die handeling verwijst.</p>
  <div class="rexpl">${types.filter(t => RTYPEX[t]).map(t => `<div><b>${t} · ${esc(RTYPE[t])}</b><span>${esc(RTYPEX[t])}</span></div>`).join('')}</div>
  <div class="rsel"><div class="rselh"><span>Kies een handeling</span><button type="button" id="rclear" hidden>Alles tonen</button></div><div class="rsum" id="rsum"></div><div class="racts">`;
  GROUPS.forEach(g => {
    const list = D.acts.filter(a => !a.repealedBy && a.group === g && RACTS.has(a.nr)).sort((x, y) => DOCORD('cir-' + x.nr.replace('/', '-')) - DOCORD('cir-' + y.nr.replace('/', '-')));
    if (!list.length) return;
    h += `<div class="rgrp"><div class="rgl">${esc(GL[g].replace('Tijdstempels, bezorging, websitecertificaten, archivering, grootboeken', 'Overige vertrouwensdiensten'))}</div>`;
    h += list.map(a => { const md = (MODE[a.nr] || ['r'])[0]; return `<button class="ract" data-ract="${a.nr}" aria-pressed="false" title="${esc(a.code + ' · ' + a.short + ' · ' + MLAB[md].toLowerCase())}"><i class="${MCLS[md]}"></i><code>${esc(a.nr)}</code><span>${esc(a.short)}</span><small>${RACTS.get(a.nr).size}</small></button>`; }).join('');
    h += `</div>`;
  });
  h += `</div></div>`;
  h += `<div class="rlegend"><span><i class="rlg in"></i>volledige tekst aanwezig</span><span><i class="rlg"></i>alleen verwijzing</span><span><i class="rlg m-v"></i>verplicht</span><span><i class="rlg m-c"></i>verplicht onder voorwaarden</span><span><i class="rlg m-p"></i>vermoeden van conformiteit</span><span><i class="rlg m-e"></i>erkenningsplicht</span><span><i class="rlg m-r"></i>referentie</span><span><b class="rlgn">3</b>aantal handelingen</span><span>EN Europese norm · TS technische specificatie · TR technisch rapport</span></div>`;
  h += `<div class="rwrap"><table class="rst"><thead><tr><th class="rsa">Gebied en subgebied</th>${cols.map(t => t === 'x' ? `<th><span class="rtd">–</span>Buiten het schema</th>` : `<th><span class="rtd">${t}</span>${esc(RTYPE[t])}</th>`).join('')}</tr></thead><tbody>`;
  [0, 1, 2, 3, 4, 5, 6].forEach(ar => {
    const inA = RN.filter(x => x.p.area === ar); if (!inA.length) return;
    h += `<tr class="rar" data-ar="${ar}"><th colspan="${cols.length + 1}"><span class="rtd">${ar}</span>${esc(RAREA[ar])}<small>${inA.length} norm${inA.length === 1 ? '' : 'en'}</small></th></tr>`;
    [...new Set(inA.map(x => x.p.sub))].sort((a, b) => a - b).forEach(sb => {
      const inS = inA.filter(x => x.p.sub === sb);
      h += `<tr data-sub="${sb}" data-ar="${ar}"><th class="rsa"><span class="rtd">${sb}</span>${esc(RSUB[sb] || 'Subgebied ' + sb)}</th>`;
      cols.forEach(t => { const cs = inS.filter(x => t === 'x' ? x.p.type > 4 : x.p.type === t).sort((a, b) => a.e.key.localeCompare(b.e.key, 'en', {numeric: true})); h += `<td>${cs.map(chip).join('')}</td>`; });
      h += `</tr>`;
    });
  });
  h += `</tbody></table></div>`;
  const notes = [];
  if (missing.length) notes.push(`Geen van de normen waarnaar de handelingen verwijzen valt onder ${missing.map(t => RTYPE[t].toLowerCase() + ' (' + t + ')').join(' of ')}; die kolommen zijn weggelaten.`);
  if (outside.length) notes.push(`${outside.length} recente normen volgen het schema niet: ${outside.map(x => x.e.key).join(', ')}. Hun laatste cijfer is geen soort document; ze staan onder Buiten het schema.`);
  notes.push('De namen van gebieden en soorten document volgen ETSI TR 119 000. De namen van subgebieden zijn een eigen omschrijving op basis van de titels van de normen. De kleur links op een norm is de sterkste doorwerking via de handelingen die ernaar verwijzen.');
  h += `<p class="rnote">${notes.map(esc).join(' ')}</p>`;
  el.innerHTML = h;
  rApply();
}
function rApply() {
  const el = $('#rooster'); if (!el) return;
  const set = RSEL ? RACTS.get(RSEL) : null;
  el.classList.toggle('rsel-on', !!set);
  el.querySelectorAll('.rchip').forEach(c => c.classList.toggle('on', !!set && set.has(c.dataset.rk)));
  el.querySelectorAll('.ract').forEach(b => b.setAttribute('aria-pressed', b.dataset.ract === RSEL));
  el.querySelectorAll('tbody tr[data-sub]').forEach(tr => tr.classList.toggle('rhide', !!set && !tr.querySelector('.rchip.on')));
  el.querySelectorAll('tbody tr.rar').forEach(tr => tr.classList.toggle('rhide', !!set && !el.querySelector(`tbody tr[data-sub][data-ar="${tr.dataset.ar}"]:not(.rhide)`)));
  $('#rclear').hidden = !RSEL;
  const s = $('#rsum');
  if (!set) { s.innerHTML = ''; return; }
  const a = A[RSEL], md = (MODE[RSEL] || ['r'])[0];
  const cnt = {}; set.forEach(k => { const p = rParse(k); const t = p ? (p.type > 4 ? 'x' : p.type) : 'x'; cnt[t] = (cnt[t] || 0) + 1; });
  const parts = Object.keys(cnt).sort().map(t => `${t === 'x' ? 'buiten het schema' : RTYPE[t].toLowerCase()} (${cnt[t]})`);
  const ncv = [...set].filter(k => CREF[RSEL] && CREF[RSEL][k] && !((AX[RSEL] || {}).etsi || {})[k]);
  s.innerHTML = `<a href="#doc/${esc((AX[RSEL] || {}).doc || 'cir-' + RSEL.replace('/', '-'))}">${esc(a.code)}</a> verwijst naar ${set.size} norm${set.size === 1 ? '' : 'en'}: ${parts.join(', ')}.${ncv.length ? ` Daarvan ${ncv.length === 1 ? 'staat' : 'staan'} ${ncv.map(esc).join(', ')} pas in de geconsolideerde tekst, ${esc(cvTxt(RSEL, ncv[0]).replace(/ \(geconsolideerde tekst\)$/, ''))}.` : ''} Doorwerking: ${MLAB[md].toLowerCase()}.`;
}
$('#rooster').addEventListener('click', e => {
  const b = e.target.closest('[data-ract]'); if (b) { RSEL = RSEL === b.dataset.ract ? null : b.dataset.ract; rApply(); return; }
  const c = e.target.closest('[data-rk]'); if (c) { etsiPanel(c.dataset.rk); return; }
  if (e.target.closest('#rclear')) { RSEL = null; rApply(); }
});
$('#rooster').addEventListener('mouseover', e => {
  if (RSEL) return; const c = e.target.closest('[data-rk]');
  const refs = c ? new Set(normActs(c.dataset.rk)) : null;
  $('#rooster').querySelectorAll('.ract').forEach(b => b.classList.toggle('hl', !!refs && refs.has(b.dataset.ract)));
});
$('#rooster').addEventListener('mouseleave', () => $('#rooster').querySelectorAll('.ract.hl').forEach(b => b.classList.remove('hl')));
/* ---------- dekkingsmatrix: rollen, grondslagen en normen per handeling ---------- */
const DGS = {'Wallet': 'Wallets', 'Elektronische identificatie': 'eID', 'Vertrouwensdiensten algemeen': 'Vertrouwensdiensten', 'Handtekeningen en zegels': 'Handtekeningen', 'Overige vertrouwensdiensten': 'Overig', 'Attestaties van attributen': 'EAA', 'Toezicht en samenwerking': 'T'};
const DTYPE = {1: 'eisen', 2: 'spec', 3: 'conf'};
const DOC2NR = {};
liveActs.forEach(a => { DOC2NR[(AX[a.nr] || {}).doc || 'cir-' + a.nr.replace('/', '-')] = a.nr; DOC2NR['cir-' + a.nr.replace('/', '-')] = a.nr; });
// grondslagen per handeling: unit -> nr -> [leden]
const DBASIS = {};
liveActs.forEach(a => a.basis.forEach(r => { const m = r.match(/^(\d+[a-z]{0,2})(?:\((\d+[a-z]?)\))?$/); if (!m || !byId['art-' + m[1]]) return; const u = 'art-' + m[1]; ((DBASIS[u] = DBASIS[u] || {})[a.nr] = DBASIS[u][a.nr] || []); if (m[2]) DBASIS[u][a.nr].push(m[2]); }));
const DUNITS = [...new Set(Object.keys(DBASIS))].filter(id => byId[id]).sort((x, y) => U.indexOf(byId[x]) - U.indexOf(byId[y]));
// normen per handeling
const DNORM = {}; // key -> Set(nr)
liveActs.forEach(a => curKeys(a.nr).forEach(k => (DNORM[k] = DNORM[k] || new Set()).add(a.nr)));
const DNORMS = DX.etsi.filter(e => DNORM[e.key]).map(e => ({e, p: rParse(e.key)})).sort((x, y) => {
  const a = x.p || {area: 9, sub: 99, type: 9}, b = y.p || {area: 9, sub: 99, type: 9};
  return a.area - b.area || a.sub - b.sub || Math.min(a.type, 5) - Math.min(b.type, 5) || x.e.key.localeCompare(y.e.key, 'en', {numeric: true});
});
let DSEL = null; // {t: 'act', v}
function dkCols() {
  if (!DSEL) return order;
  const a = A[DSEL.v]; const rel = new Set([a.nr].concat(a.amends || [], liveActs.filter(m => (m.amends || []).includes(a.nr)).map(m => m.nr)));
  return order.filter(x => rel.has(x.nr));
}
function dkUnitLabel(id) {
  const u = byId[id];
  const lab = id.startsWith('annex') ? 'Bijlage ' + u.num.replace(/^ANNEX\s*/i, '') : 'Art. ' + u.num;
  const t = LANG === 'nl' && NLD.cons[id] ? nlTocTitle(id) : u.title;
  return [lab, t || ''];
}
function renderDek() {
  const el = $('#dekking'); if (!el) return;
  const cols = dkCols(), cset = new Set(cols.map(a => a.nr));
  // kop
  let h = `<h1>Dekkingsmatrix: grondslagen en normen per handeling</h1>
  <p class="lead">Elke kolom is een uitvoeringshandeling. De rijen tonen de bepalingen van de verordening die de grondslag zijn, en de ETSI-normen waarnaar de handeling verwijst, ingedeeld zoals in het normenrooster. Klik op een handeling om alleen die te tonen.</p>
  <div class="mappin dkpin" id="dkpin"${DSEL ? '' : ' hidden'}></div>
  <div class="dklegend"><span><i class="dki gs"></i>grondslag</span><span><i class="dki mv"></i>verwijzing, verplicht</span><span><i class="dki mvw"></i>verwijzing, verplicht onder voorwaarden</span><span><i class="dki mp"></i>verwijzing, vermoeden van conformiteit</span><span><i class="dki mek"></i>verwijzing, erkenningsplicht</span><span><i class="dki mr"></i>verwijzing, referentie</span><span><i class="dki cv"></i>verwijzing via een wijziging</span><span class="dkamd">2026/1731</span>wijzigingshandeling</div>`;
  h += `<div class="dkwrap"><table class="dk"><colgroup><col class="dkl"><col class="dkg">${cols.map(() => '<col class="dkc">').join('')}<col class="dks"></colgroup><thead><tr><th class="dkl" rowspan="2"></th><th class="dkg" rowspan="2"></th>`;
  let lg = null, span = 0; const gh = [];
  cols.forEach(a => { if (a.group !== lg) { if (lg) gh.push([lg, span]); lg = a.group; span = 0; } span++; }); if (lg) gh.push([lg, span]);
  h += gh.map(([g, n]) => `<th colspan="${n}" class="dkgh" title="${esc(GL[g])}">${esc(n >= 3 ? DGS[g] : n === 2 ? DGS[g].slice(0, 4) : DGS[g][0])}</th>`).join('');
  h += `<th class="dks" rowspan="2" title="aantal handelingen in deze rij">Σ</th></tr><tr>`;
  h += cols.map((a, i) => `<th class="dkch${a.amends ? ' amd' : ''}${a.group !== (cols[i - 1] || {}).group ? ' gst' : ''}" data-ci="${i}"><button type="button" data-dkact="${esc(a.nr)}" aria-pressed="${!!DSEL && DSEL.t === 'act' && DSEL.v === a.nr}" title="${esc(a.code + ' · ' + a.short + (a.amends ? ' · wijzigt ' + a.amends.join(', ') : ''))}"><span>${esc(a.nr)}</span></button></th>`).join('');
  h += `</tr></thead><tbody>`;
  const band = (t, sub) => `<tr class="dkband"><th colspan="${cols.length + 3}"><span>${esc(t)}</span>${sub ? `<small>${esc(sub)}</small>` : ''}</th></tr>`;
  const sub = t => `<tr class="dksub"><th colspan="${cols.length + 3}">${esc(t)}</th></tr>`;
  const acells = fn => cols.map((a, i) => { const c = fn(a); return `<td class="dc${a.group !== (cols[i - 1] || {}).group ? ' gst' : ''}${c ? ' ' + c[0] : ''}" data-ci="${i}"${c ? ` title="${esc(c[1])}"` : ''}>${c ? '<i></i>' : ''}</td>`; }).join('');
  const cnt = fn => cols.filter(a => fn(a)).length;
  // 2. bepalingen
  h += band('Verordening (EU) 910/2014', 'bepalingen met een grondslag of een rol');
  let lastCh = null, nU = 0;
  DUNITS.forEach(id => {
    const u = byId[id], bas = DBASIS[id] || {};
    const fn = a => bas[a.nr] ? ['dkgb', `${dkUnitLabel(id)[0]}${bas[a.nr].length ? ' lid ' + [...new Set(bas[a.nr])].join(', ') : ''} is grondslag van ${a.code}`] : null;
    const hits = cnt(fn);
    if (DSEL && !hits) return;
    const ch = id.startsWith('annex') ? 'Bijlagen' : (u.ch || '').replace('CHAPTER', 'Hoofdstuk') + (u.cht ? ' · ' + u.cht.toLowerCase() : '');
    if (ch !== lastCh) { lastCh = ch; h += sub(ch); }
    const [lab, t] = dkUnitLabel(id); nU++;
    h += `<tr><th class="dkl"><a href="#${esc(id)}" data-go="text"><b>${esc(lab)}</b> <span>${esc(t)}</span></a></th><td class="dkg"></td>${acells(fn)}<td class="dks">${hits || ''}</td></tr>`;
  });
  // 3. normen
  h += band('ETSI-normen', 'ingedeeld volgens ETSI TR 119 000, zoals in het normenrooster');
  let lastAr = null, nN = 0;
  DNORMS.forEach(({e, p}) => {
    const refs = DNORM[e.key];
    const fn = a => { if (!refs.has(a.nr)) return null; const cv = !((AX[a.nr] || {}).etsi || {})[e.key]; return ['dkm' + (MODE[a.nr] || ['r'])[0] + (cv ? ' dkcv' : ''), `${a.code} verwijst naar ${e.key}${cv ? ' ' + cvTxt(a.nr, e.key) : ''} · ${MLAB[(MODE[a.nr] || ['r'])[0]].toLowerCase()}`]; };
    const hits = cnt(fn);
    if (DSEL && !hits) return;
    const ar = p ? p.area : 9;
    if (ar !== lastAr) { lastAr = ar; h += sub(p ? `${ar} · ${RAREA[ar]}` : 'Buiten het schema'); }
    const tag = p ? (p.type > 4 ? '–' : DTYPE[p.type] || p.type) : '–';
    nN++;
    h += `<tr><th class="dkl"><button type="button" data-dkn="${esc(e.key)}" title="${esc(e.key + ' · ' + (e.desc || ''))}"><em>${p ? p.sub : ''}</em><i class="dt t${p ? p.type : 'x'}">${esc(tag)}</i><b>${esc(e.key.replace(/^[A-Z]{2}\s+/, ''))}</b> <span>${esc(e.desc || '')}</span></button></th><td class="dkg"></td>${acells(fn)}<td class="dks">${hits || ''}</td></tr>`;
  });
  h += `</tbody></table></div>`;
  h += `<p class="rnote">De kleur van een verwijzing is de doorwerking van de handeling als geheel. In de normkolom staat eerst het subgebied, dan het soort document: eisen (beleids- en beveiligingseisen), spec (technische specificatie) of conf (conformiteitsbeoordeling).</p>`;
  el.innerHTML = h;
  dkFit();
  if (DSEL) {
    const pin = $('#dkpin');
    const what = `handeling <b>${esc(A[DSEL.v].code)}</b>${cols.length > 1 ? ' met de handelingen die ermee samenhangen' : ''}`;
    pin.innerHTML = `<span>Alleen ${what} · ${cols.length} handeling${cols.length === 1 ? '' : 'en'}, ${nU} bepaling${nU === 1 ? '' : 'en'}, ${nN} norm${nN === 1 ? '' : 'en'}</span>${DSEL.t === 'act' ? '<button type="button" data-dkp="open">Details</button>' : ''}<button type="button" data-dkp="clear">Alles tonen</button><kbd>Esc</kbd>`;
  }
}
$('#dekking').addEventListener('click', e => {
  const a = e.target.closest('[data-dkact]'); if (a) { DSEL = DSEL && DSEL.t === 'act' && DSEL.v === a.dataset.dkact ? null : {t: 'act', v: a.dataset.dkact}; renderDek(); return; }
  const n = e.target.closest('[data-dkn]'); if (n) { etsiPanel(n.dataset.dkn); return; }
  const p = e.target.closest('[data-dkp]'); if (p) { if (p.dataset.dkp === 'clear') { DSEL = null; renderDek(); } else actPanel(DSEL.v); }
});
function dkFit() { const w = $('#dekking .dkwrap'); if (!w || !w.offsetWidth) return; w.classList.remove('scroll'); w.classList.toggle('scroll', w.querySelector('table').offsetWidth > w.clientWidth + 1); }
window.addEventListener('resize', () => { clearTimeout(window._dkf); window._dkf = setTimeout(dkFit, 120); });
if (window.ResizeObserver) new ResizeObserver(() => dkFit()).observe($('#dekking'));
let dkHov = -1;
$('#dekking').addEventListener('mouseover', e => {
  const c = e.target.closest('[data-ci]'); const i = c ? +c.dataset.ci : -1; if (i === dkHov) return;
  const cg = $('#dekking colgroup'); if (!cg) return;
  if (dkHov >= 0 && cg.children[dkHov + 7]) cg.children[dkHov + 7].classList.remove('hov');
  dkHov = i; if (i >= 0 && cg.children[i + 7]) cg.children[i + 7].classList.add('hov');
});
$('#dekking').addEventListener('mouseleave', () => { const cg = $('#dekking colgroup'); if (cg && dkHov >= 0 && cg.children[dkHov + 7]) cg.children[dkHov + 7].classList.remove('hov'); dkHov = -1; });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && DSEL && curView === 'map' && MAPMODE === 'dek' && !document.body.classList.contains('panel-open')) { DSEL = null; renderDek(); } }, true);
let MAPMODE = 'sum';
try { MAPMODE = localStorage.getItem('eidas-mapmode') || 'sum'; } catch (e) {}
if (!['sum', 'det', 'rst', 'dek'].includes(MAPMODE)) MAPMODE = 'sum';
function setMapMode(m) {
  MAPMODE = m; ['sum', 'det', 'rst', 'dek'].forEach(x => document.getElementById('v-map').classList.toggle('m-' + x, m === x));
  if (m !== 'det' && mapPin) mapSetPin(null);
  document.querySelectorAll('#mapmode [data-mm]').forEach(b => b.setAttribute('aria-selected', b.dataset.mm === m));
  try { localStorage.setItem('eidas-mapmode', m); } catch (e) {}
  if (m === 'det' && !document.getElementById('v-map').hidden) requestAnimationFrame(drawLines);
}
document.getElementById('mapmode').addEventListener('click', e => { const b = e.target.closest('[data-mm]'); if (b) setMapMode(b.dataset.mm); });
renderLayers(); renderRooster(); renderDek(); window.DKREADY = true; setMapMode(MAPMODE);


/* ---------- ARF: register ---------- */
const ARF_BANNER = `<b>Niet bindend.</b> De ARF is een werkdocument van de Commissie en de lidstaten (versie ${ARF.meta.ver}, ${ARF.meta.date}). Zes handelingen (2024/2979, 2024/2981, 2024/2982, 2025/846, 2025/849 en 2025/1569) zeggen in artikel 1 dat ze worden bijgewerkt in lijn met dit werk, maar de eisen hieronder zijn zelf geen recht. Bij strijd gaan de verordening en de uitvoeringshandelingen voor. <b>In de tekst</b> betekent dat de eis zelf naar die bepaling verwijst. <b>Eigen koppeling</b> is een inhoudelijke koppeling per topic, een eigen duiding. Tekst uit de ARF: © Europese Commissie, <a class="xref" href="https://creativecommons.org/licenses/by/4.0/deed.nl" target="_blank" rel="noopener">CC BY 4.0</a>. Opgemaakt en per artikel gekoppeld, de tekst zelf is niet gewijzigd.`;
document.getElementById('arfbanner').innerHTML = ARF_BANNER;
const ARFCATS = ['Wallet Providers', 'Attestation & PID Providers', 'Relying Parties', 'Member States & Registrars', 'Data Models & Attestation Rules', 'Protocols & Interoperability'];
const ARFCATNL = {'Wallet Providers': 'Wallet-aanbieders', 'Attestation & PID Providers': 'Aanbieders van PID en attestaties', 'Relying Parties': 'Vertrouwende partijen', 'Member States & Registrars': 'Lidstaten en registers', 'Data Models & Attestation Rules': 'Datamodellen en rulebooks', 'Protocols & Interoperability': 'Protocollen en interoperabiliteit'};
const AF = {cat: '', topic: '', mod: '', pub: false, x: false, q: '', scope: null};
function tgtLab(tg) {
  if (tg[0] === 'r') {
    const id = tg[1], u = unitOfT(id), U0 = byId[u]; if (!U0) return id;
    const rest = id.slice(u.length + 1);
    if (!rest) return unitLabel(U0);
    const m = rest.match(/^def-(.+)$/); if (m) return unitLabel(U0) + ', punt ' + m[1];
    return unitLabel(U0) + '(' + rest + ')';
  }
  const S = SRC(tg[1]); let a = '';
  if (tg[2] && S) { const it = S.en.find(x => x.id === tg[2]); if (it) a = ' art. ' + it.num; }
  return docCode(tg[1]) + a;
}
const tgtHref = tg => tg[0] === 'r' ? '#' + tg[1] : '#doc/' + tg[1] + (tg[2] ? '/' + tg[2] : '');
const modBadges = h => h.m.map(m => `<span class="hmod ${m.replace(' ', '_')}">${m}</span>`).join('');
function hlrHtml(h, opts) {
  const lx = h.x.map(tg => `<a class="kx" href="${tgtHref(tg)}" title="De eis verwijst hier zelf naar">${esc(tgtLab(tg))}</a>`).join('');
  const lo = h.o.map(tg => `<a class="ko" href="${tgtHref(tg)}" title="Eigen koppeling per topic, geen officiële">${esc(tgtLab(tg))}</a>`).join('');
  return `<div class="hl" id="hlr-${h.id}"><div class="hlh"><code>${h.id}</code><span class="hix">${esc(h.ix)}</span>${modBadges(h)}<span class="hcat">${esc(ARFCATNL[h.cat] || h.cat)}</span></div><div class="hlt">${h.h}</div>${h.nt ? `<details class="hnt"><summary>Toelichting in de ARF</summary><div>${h.nt}</div></details>` : ''}<div class="hlk">${lx ? 'In de tekst: ' + lx : ''}${lo ? `<span style="margin-left:${lx ? 8 : 0}px">Eigen koppeling:</span>` + lo : ''}</div></div>`;
}
function arfScopeSet(scope) {
  if (!scope) return null;
  const [k, v] = [scope.slice(0, scope.indexOf(':')), scope.slice(scope.indexOf(':') + 1)];
  const s = new Set();
  if (k === 'u') (ARFU[v] || new Map()).forEach((x, i) => s.add(i));
  if (k === 'd') (ARFDA[v] || new Map()).forEach((x, i) => s.add(i));
  if (k === 'sec') { const c = LCOLS.find(c => c.k === v); if (c) c.units.forEach(u => (ARFU[u.id] || new Map()).forEach((x, i) => s.add(i))); }
  return s;
}
function arfScopeLabel(scope) {
  const [k, v] = [scope.slice(0, scope.indexOf(':')), scope.slice(scope.indexOf(':') + 1)];
  if (k === 'u') return 'Gekoppeld aan ' + unitLabel(byId[v]);
  if (k === 'd') { const [d, a] = v.split('|'); return 'Gekoppeld aan ' + tgtLab(['d', d, a]); }
  if (k === 'sec') { const c = LCOLS.find(c => c.k === v); return 'Gekoppeld aan ' + (c ? (c.sec ? romanOf(c.ch) + ' afdeling ' + c.sec.replace('SECTION ', '') + ' · ' + (SECNL[c.k] || c.sect) : chNl(c.ch) + ' · ' + (CHNL[c.ch] || '')) : v); }
  return scope;
}
function renderArf() {
  const sc = arfScopeSet(AF.scope), q = AF.q.toLowerCase();
  const pass = (h, i, skipCat) => {
    if (sc && !sc.has(i)) return false;
    if (!skipCat && AF.cat && h.cat !== AF.cat) return false;
    if (AF.topic && h.tn !== AF.topic) return false;
    if (AF.mod && !h.m.includes(AF.mod)) return false;
    if (AF.pub && !h.pub) return false;
    if (AF.x && !h.x.length) return false;
    if (q && !(h.id.toLowerCase().includes(q) || h.ix.toLowerCase().includes(q) || (h.h + ' ' + h.nt).replace(/<[^>]+>/g, '').toLowerCase().includes(q))) return false;
    return true;
  };
  const cnt = {}; let tot = 0; ARF.hlr.forEach((h, i) => { if (pass(h, i, true)) { cnt[h.cat] = (cnt[h.cat] || 0) + 1; tot++; } });
  document.getElementById('arfcat').innerHTML = `<button data-ac="" aria-pressed="${!AF.cat}">Alle actoren · ${tot}</button>` + ARFCATS.map(c => `<button data-ac="${esc(c)}" aria-pressed="${AF.cat === c}">${esc(ARFCATNL[c])} · ${cnt[c] || 0}</button>`).join('');
  const sel = document.getElementById('arftopic');
  if (!sel.options.length) { const seen = new Map(); ARF.hlr.forEach(h => { if (!seen.has(h.tn)) seen.set(h.tn, h.tt); }); sel.innerHTML = `<option value="">Alle topics</option>` + [...seen.entries()].map(([n, t]) => `<option value="${n}">Topic ${n} · ${esc(t)}</option>`).join(''); }
  document.getElementById('arfscope').innerHTML = AF.scope ? `<span class="pill2">${esc(arfScopeLabel(AF.scope))}<button type="button" id="arfscopex" title="Filter wissen">×</button></span>` : '';
  let h = '', n = 0, lastT = null, lastS = null;
  const groups = new Map();
  ARF.hlr.forEach((x, i) => { if (!pass(x, i)) return; if (!groups.has(x.tn)) groups.set(x.tn, []); groups.get(x.tn).push(x); n++; });
  groups.forEach((arr, tn) => {
    h += `<div class="arftopic"><b>Topic ${tn} · ${esc(arr[0].tt)}</b><span>${arr.length} eis${arr.length === 1 ? '' : 'en'}</span></div>`;
    let ls = null;
    arr.forEach(x => { if (x.sub && x.sub !== ls) { h += `<div class="arfsub">${esc(x.sub)}</div>`; ls = x.sub; } h += hlrHtml(x); });
  });
  document.getElementById('arflist').innerHTML = (n ? `<div class="gcount">${n} van ${ARF.hlr.length} eisen</div>` : '') + (h || '<p class="empty">Geen eisen gevonden.</p>');
}
function arfOpen(o) {
  if (o.scope) { Object.assign(AF, {scope: o.scope, cat: '', topic: '', mod: '', pub: false, x: false, q: ''}); }
  if (o.id) { Object.assign(AF, {scope: null, cat: '', topic: '', mod: '', pub: false, x: false, q: o.id}); }
  document.getElementById('qarf').value = AF.q; document.getElementById('arftopic').value = AF.topic; document.getElementById('arfmod').value = AF.mod;
  document.getElementById('arfpub').checked = AF.pub; document.getElementById('arfx').checked = AF.x;
  if (window.innerWidth <= 1340) closePanel();
  if (location.hash !== '#view/arf') location.hash = 'view/arf'; else { showView('arf'); }
  renderArf(); window.scrollTo(0, 0);
}
document.getElementById('arfcat').addEventListener('click', e => { const b = e.target.closest('[data-ac]'); if (b) { AF.cat = b.dataset.ac; renderArf(); } });
document.getElementById('arftopic').addEventListener('change', e => { AF.topic = e.target.value; renderArf(); });
document.getElementById('arfmod').addEventListener('change', e => { AF.mod = e.target.value; renderArf(); });
document.getElementById('arfpub').addEventListener('change', e => { AF.pub = e.target.checked; renderArf(); });
document.getElementById('arfx').addEventListener('change', e => { AF.x = e.target.checked; renderArf(); });
document.getElementById('qarf').addEventListener('input', e => { clearTimeout(window._aq); window._aq = setTimeout(() => { AF.q = e.target.value.trim(); renderArf(); }, 180); });
document.getElementById('arfscope').addEventListener('click', e => { if (e.target.id === 'arfscopex') { AF.scope = null; renderArf(); } });
document.getElementById('arfgl').addEventListener('click', e => { e.preventDefault(); GF = 'arf'; document.querySelectorAll('#gfilter [data-gf]').forEach(x => x.setAttribute('aria-pressed', x.dataset.gf === 'arf')); renderGloss(); location.hash = 'view/gloss'; });
function arfPanel(kind, key) {
  const m = kind === 'u' ? ARFU[key] : ARFDA[key]; if (!m) return;
  lastPanel = () => arfPanel(kind, key);
  const items = [...m.entries()].map(([i, k]) => ({h: ARF.hlr[i], k})).sort((a, b) => (a.k === 'x' ? 0 : 1) - (b.k === 'x' ? 0 : 1) || (+a.h.tn) - (+b.h.tn));
  let title;
  if (kind === 'u') title = `${esc(unitLabel(byId[key]))} <span style="font-weight:400;color:var(--muted)">· ${esc(byId[key].title)}</span>`;
  else { const [d, a] = key.split('|'); title = esc(tgtLab(['d', d, a])); }
  const nx = items.filter(x => x.k === 'x').length;
  let b = `<p class="note">${items.length} high-level requirement${items.length === 1 ? '' : 's'} uit de ARF v${ARF.meta.ver}, waarvan ${nx} met een verwijzing in de tekst van de eis zelf. De rest is een eigen koppeling per topic. De ARF is niet bindend.</p>`;
  b += `<p><a class="xref" href="#" data-arfscope="${kind}:${esc(key)}">Toon in het register met filters →</a></p>`;
  let lastT = null;
  items.forEach(({h, k}) => {
    if (h.tn !== lastT) { b += `<div class="rgrp">Topic ${h.tn} · ${esc(h.tt)}</div>`; lastT = h.tn; }
    b += `<div class="rf"><div class="rfh"><a href="#" data-arfid="${h.id}">${h.id}</a>${modBadges(h)}<span class="hk ${k}">${k === 'x' ? 'in de tekst' : 'eigen koppeling'}</span></div><div class="rfs" style="color:var(--ink)">${h.h}</div></div>`;
  });
  openPanel('ARF', title, b);
}
function uxItem(n, k, seen) {
  const s = UX.sec[n], again = seen.has(n); seen.add(n);
  const head = `<div class="rfh"><a href="#doc/arf-main/${s.id}">§ ${n}</a><span class="uxt">${esc(s.t)}</span>${k === 'x' ? '<span class="hk x">genoemd in de ARF</span>' : ''}${again ? '<span class="rft">zie hierboven</span>' : ''}</div>`;
  return again ? `<div class="rf">${head}</div>` : `<div class="rf">${head}<div class="rfs">${esc(s.ex)}</div><div class="rfh" style="margin-top:4px"><a href="#doc/arf-main/${s.id}">Lees in de ARF →</a></div></div>`;
}
function uxPanel(key) {
  const kind = key.slice(0, 1), v = key.slice(2);
  lastPanel = () => uxPanel(key);
  let title, groups;
  if (kind === 'u') {
    const u = byId[v];
    title = `${esc(unitLabel(u))} <span style="font-weight:400;color:var(--muted)">· ${esc(u.title)}</span>`;
    groups = UX.u[v].map(r => ({pid: r[0], lab: r[1], items: r[2]}));
  } else {
    const [d, a] = v.split('|');
    title = esc(tgtLab(['d', d, a]));
    groups = [{pid: null, lab: '', items: UX.d[v]}];
  }
  const n = new Set(groups.flatMap(g => g.items.map(i => i[0]))).size;
  const nx = new Set(groups.flatMap(g => g.items.filter(i => i[1] === 'x').map(i => i[0]))).size;
  let b = `<p class="note">${n} paragra${n === 1 ? 'af' : 'fen'} uit de hoofdtekst van ARF v${ARF.meta.ver} die dit artikel toelichten. Dit is een eigen koppeling: de ARF noemt zelf zelden artikelnummers${nx ? `. Bij ${nx} paragra${nx === 1 ? 'af' : 'fen'} verwijst de ARF-tekst wel zelf naar deze bepaling (<span class="hk x">genoemd in de ARF</span>)` : ''}. De ARF is uitleg van de Commissie en de lidstaten, geen wetgeving; bij strijd gaat de wettekst voor.</p>`;
  const seen = new Set();
  groups.forEach(g => {
    if (kind === 'u' && (groups.length > 1 || g.pid)) b += `<div class="rgrp">${g.pid ? `<a href="#${g.pid}">${esc(g.lab.charAt(0).toUpperCase() + g.lab.slice(1))}</a>` : 'Artikel als geheel'}</div>`;
    b += g.items.map(([n, k]) => uxItem(n, k, seen)).join('');
  });
  if (kind === 'u' && UX.u[v].some(r => r[0])) {
    const u = byId[v], cov = new Set(UX.u[v].map(r => r[0]).filter(Boolean));
    const rest = u.paras.filter(p => p.id && p.k !== 'x' && !cov.has(p.id)).map(p => p.n);
    if (rest.length && UX.u[v].every(r => r[0])) b += `<p class="uxnote" style="margin-top:14px">Geen gerichte ARF-uitleg bij ${u.num === '3' ? 'de overige punten' : (rest.length === 1 ? 'lid ' : 'leden ') + rest.join(', ')}.</p>`;
  }
  openPanel('ARF-uitleg', title, b);
}
function arfGloss(q) {
  if (GF !== 'all' && GF !== 'arf') return '';
  const legal = new Map(EX.gloss.map(r => [r.en.toLowerCase(), r]));
  const rows = ARF.defs.filter(d => !q || d.full.toLowerCase().includes(q) || d.h.replace(/<[^>]+>/g, '').toLowerCase().includes(q)).sort((a, b) => a.t.localeCompare(b.t, 'en'));
  if (!rows.length) return GF === 'arf' ? '<p class="empty">Geen ARF-begrippen gevonden.</p>' : '';
  let h = `<div class="arfgl"><h3>Begrippen uit de ARF · niet bindend · ${rows.length}</h3><p class="note">Eigen definities uit Annex 1, tabel 3 van ARF v${ARF.meta.ver}. De ARF zegt zelf dat bij strijd de definities van de verordening en de uitvoeringshandelingen voorgaan. Deze begrippen worden alleen in het ARF-hoofddocument onderstreept, niet in de wetteksten.</p>`;
  rows.forEach(d => {
    const lg = legal.get(d.t.toLowerCase());
    let body = `<div class="gdef"><div class="gsrc"><span>ARF v${ARF.meta.ver} · Annex 1, tabel 3</span></div><div class="gtx" style="grid-template-columns:1fr"><div data-l="EN">${d.h}</div></div></div>`;
    if (lg) { const s0 = lg.src[0]; body += `<div class="gvar"><b>Ook juridisch gedefinieerd.</b> ${s0.s === 'reg' ? 'Artikel 3, punt ' + esc(s0.n) + ', van de verordening' : esc(docCode(s0.s))}: ${boldTerm(s0.he)}</div>`; }
    h += `<details class="grw"><summary><span class="ge">${esc(d.full)}</span><span class="gn">–</span><span class="gs"><span class="arfc">ARF</span>${lg ? '<span class="warn">ook juridisch</span>' : ''}</span><span class="go"></span></summary><div class="gb">${body}</div></details>`;
  });
  return h + `</div>`;
}
renderArf();

/* ---------- language switch ---------- */
function headerH() {
  const bar = document.querySelector('.bar').offsetHeight;
  const fb = document.getElementById('filterbar');
  return bar + (curView === 'text' && fb && fb.offsetParent ? fb.offsetHeight : 0);
}
function anchorList() {
  if (curView === 'text') return [...document.querySelectorAll('#text article.art > .ah, #text .pp[id]')].filter(e => e.offsetParent && !e.closest('.hit-hide'));
  if (curView === 'doc') return [...document.querySelectorAll('#docbody h1[id], #docbody h2[id], #docbody h3[id], #docbody h4[id], #docbody article.art > .ah, #docbody .pp[id]')].filter(e => e.offsetParent);
  if (curView === 'recs') return [...document.querySelectorAll('#reclist .recrow[id]')].filter(e => e.offsetParent);
  return [];
}
function keyOf(el) { return el.classList.contains('ah') ? 'ah:' + el.parentElement.id : el.id; }
function byKey(k) {
  if (k.startsWith('ah:')) { const a = document.getElementById(k.slice(3)); return a && a.querySelector(':scope > .ah'); }
  const el = document.getElementById(k); if (!el) return null;
  if (el.offsetParent) return el;
  const art = el.closest('article.art'); return art ? art.querySelector(':scope > .ah') : null;
}
// Returns the element at the reading line plus the relative position inside it.
function topAnchor() {
  const list = anchorList(); if (!list.length) return null;
  const y = headerH() + 12;
  if (curView === 'doc') {
    // sections: from one heading to the next
    let i = -1;
    for (let k = 0; k < list.length; k++) { if (list[k].getBoundingClientRect().top <= y) i = k; else break; }
    if (i < 0) return {key: list[0].id, ratio: 0, before: list[0].getBoundingClientRect().top - y};
    const top = list[i].getBoundingClientRect().top;
    const next = list[i + 1] ? list[i + 1].getBoundingClientRect().top : document.querySelector('#docbody').getBoundingClientRect().bottom;
    return {key: list[i].id, ratio: Math.min(1, Math.max(0, (y - top) / Math.max(1, next - top))), sec: true};
  }
  for (const el of list) {
    const r = el.getBoundingClientRect();
    if (r.bottom <= y) continue;
    if (r.top <= y) return {key: keyOf(el), ratio: (y - r.top) / Math.max(1, r.height)};
    return {key: keyOf(el), ratio: 0, before: r.top - y};
  }
  return null;
}
function restoreAnchor(k) {
  if (!k) return;
  const y = headerH() + 12;
  if (k.sec) {
    const list = anchorList(); const i = list.findIndex(e => e.id === k.key); if (i < 0) return;
    const top = list[i].getBoundingClientRect().top;
    const next = list[i + 1] ? list[i + 1].getBoundingClientRect().top : document.querySelector('#docbody').getBoundingClientRect().bottom;
    window.scrollBy(0, top + k.ratio * (next - top) - y); return;
  }
  const el = byKey(k.key); if (!el) return;
  const r = el.getBoundingClientRect();
  if (k.before !== undefined) window.scrollBy(0, r.top - y - k.before);
  else window.scrollBy(0, r.top + k.ratio * r.height - y);
}
function setLang(l) {
  const keep = topAnchor();
  LANG = l;
  RL.bewaarTekstTaal(l);
  ['en', 'nl', 'both'].forEach(x => document.body.classList.toggle('lang-' + x, x === l));
  document.querySelectorAll('#langsw button').forEach(b => b.setAttribute('aria-pressed', b.dataset.lang === l));
  renderRecs();
  if (curView === 'doc' && curDoc) { const c = curDoc; curDoc = null; renderDoc(c); }
  if (document.body.classList.contains('panel-open') && lastPanel && ['Overwegingen', 'Verwezen vanuit'].includes($('#pk').textContent)) lastPanel();
  if (($('#q').value || $('#q2').value || '').trim().length > 1) applyFilters();
  renderGloss(); renderDl(); renderLayers(); if (window.DKREADY) renderDek(); CITE.verberg(); if (typeof renderStart === 'function') renderStart();
  restoreAnchor(keep);
  if (curView === 'map') drawLines();
}
document.querySelectorAll('#langsw button').forEach(b => { b.setAttribute('aria-pressed', b.dataset.lang === LANG); b.onclick = () => {
  if (window.innerWidth <= 720) setLang(RL.volgendeTaal(LANG));
  else setLang(b.dataset.lang);
}; });

/* ---------- begrippen: samenhang en trapjes ---------- */
const DM = (() => {
  const T = {};
  const stOf = {};
  const a3 = byId['art-3'];
  if (a3) a3.paras.forEach(p => { if (p.id) { const s = p.b && p.b[0] && p.b[0][0] && p.b[0][0].s; stOf[p.id] = s; } });
  EX.gloss.forEach(r => {
    const rs = r.src.find(s => s.s === 'reg');
    const k = rs ? 'r:' + rs.n : 'c:' + r.en.toLowerCase();
    T[k] = {k, en: r.en, reg: !!rs, n: rs ? rs.n : null, src: rs ? [rs] : r.src, st: rs ? stOf[rs.id] : null, dvar: !!r.dvar, out: new Set(), inn: new Set(), gen: null, segs: []};
  });
  const keyOfX = x => x.doc ? 'c:' + x.t.toLowerCase() : 'r:' + x.n;
  function scan(text, ctx) {
    const S = defSet(ctx, 'en'), res = [];
    const prot = [];
    for (const q of text.matchAll(QUOTED)) prot.push([q.index, q.index + q[0].length]);
    for (const q of text.matchAll(/(^|\s)'([^'\n]{1,120})'(?=\s+means\b)/g)) prot.push([q.index, q.index + q[0].length]);
    S.re.lastIndex = 0; let m;
    while ((m = S.re.exec(text))) {
      const a = m.index, b = a + m[0].length;
      if (prot.some(r => a < r[1] && b > r[0])) continue;
      let gi = 1; while (m[gi] === undefined) gi++;
      res.push({a, b, k: keyOfX(S.list[gi - 1])});
    }
    return res;
  }
  Object.values(T).forEach(t => {
    t.src.forEach(s => {
      const ctx = s.s === 'reg' ? 'reg' : s.s, text = s.he || '';
      const hits = scan(text, ctx).filter(h => h.k !== t.k && T[h.k]);
      t.segs.push({s, text, hits});
      hits.forEach(h => { t.out.add(h.k); T[h.k].inn.add(t.k); });
      if (!t.gen) {
        const mm = text.match(/\bmeans\b/);
        if (mm) { const st = mm.index + mm[0].length, h0 = hits.find(h => h.a >= st); if (h0 && /^\s*(?:an?|the|any)?\s*$/i.test(text.slice(st, h0.a))) t.gen = h0.k; }
      }
    });
  });
  // punt 16 spreekt van "timestamps" (één woord), wat de automatische herkenning van "time stamp" mist
  [['r:16', 'r:33']].forEach(([a, b]) => { if (T[a] && T[b]) { T[a].out.add(b); T[b].inn.add(a); } });
  return T;
})();
const dmC = s => 'c:' + s;
const DMZ = [
  {band: 'Wallet-ecosysteem, in de volgorde van de ARF'},
  {id: 'src', cls: 'flow', h: 'Bron en uitgifte', s: 'Wie de gegevens levert en uitgeeft', g: [
    ['Persoonsidentificatiegegevens', ['r:3', dmC('provider of person identification data')]],
    ['Attributen en attestaties', ['r:43', 'r:44', 'r:45', 'r:46', 'r:47']],
    ['Schema’s en catalogi · CIR 2025/1569', [dmC('catalogue of attributes'), dmC('scheme for the attestation of attributes'), dmC('type of electronic attestation of attributes'), dmC('catalogue of schemes for the attestation of attributes'), dmC('owner of a scheme for the attestation of attributes')]]]},
  {id: 'wal', cls: 'flow', h: 'Gebruiker en wallet', s: 'Houder en wallet als één eenheid', g: [
    ['Artikel 3', ['r:42', 'r:5a', 'r:50', 'r:57']],
    ['Opbouw van de wallet', [dmC('wallet solution'), dmC('wallet unit'), dmC('wallet instance'), dmC('wallet secure cryptographic application'), dmC('wallet secure cryptographic device'), dmC('wallet cryptographic operation'), dmC('critical assets')]],
    ['Aanbieder, gebruiker en binding', [dmC('wallet provider'), dmC('wallet user'), dmC('wallet unit attestation'), dmC('cryptographic binding'), dmC('embedded disclosure policy')]]]},
  {id: 'rp', h: 'Vertrouwende partij', s: 'Wie op de gegevens vertrouwt', g: [
    ['Artikel 3', ['r:6']],
    ['Wallet-relying party', [dmC('wallet-relying party')]],
    ['Toegang en registratie', [dmC('wallet-relying party access certificate'), dmC('provider of wallet-relying party access certificates'), dmC('wallet-relying party registration certificate'), dmC('provider of wallet-relying party registration certificates'), dmC('registrar of wallet-relying parties'), dmC('register of wallet-relying parties'), dmC('national register of wallet-relying parties')]]]},
  {band: 'De twee pijlers van de verordening'},
  {id: 'eid', h: 'Elektronische identificatie', s: 'Identificatie, authenticatie en betrouwbaarheid', g: [
    ['Artikel 3', ['r:1', 'r:2', 'r:4', 'r:5', 'r:51', 'r:55']],
    ['Betrouwbaarheidsniveaus · CIR 2015/1502', [dmC('authoritative source'), dmC('authentication factor'), dmC('possession-based authentication factor'), dmC('knowledge-based authentication factor'), dmC('inherent authentication factor'), dmC('dynamic authentication')]],
    ['Interoperabiliteit · CIR 2015/1501', [dmC('node'), dmC('node operator')]]]},
  {id: 'ts', cls: 'ts', h: 'Vertrouwensdiensten', s: 'Punt 16 en de veertien diensten, gegroepeerd per object', g: [
    ['Algemeen', ['r:16', 'r:17', 'r:19', 'r:20', 'r:41', 'r:40', 'r:35']],
    ['Elektronische handtekening', ['r:9', 'r:10', 'r:11', 'r:12', 'r:13', 'r:14', 'r:15', 'r:22', 'r:23', 'r:23a']],
    ['Elektronisch zegel', ['r:24', 'r:25', 'r:26', 'r:27', 'r:28', 'r:29', 'r:30', 'r:31', 'r:32', 'r:23b']],
    ['Tijdstempel en aangetekende bezorging', ['r:33', 'r:34', 'r:36', 'r:37']],
    ['Websitecertificaat en archivering', ['r:38', 'r:39', 'r:48', 'r:49']],
    ['Elektronisch grootboek', ['r:52', 'r:53', 'r:56']],
    ['Grootboek · CIR 2025/2531', [dmC('distributed electronic ledger'), dmC('qualified distributed electronic ledger'), dmC('provider of qualified electronic ledger'), dmC('distributed electronic ledger system'), dmC('distributed electronic ledger network'), dmC('distributed electronic ledger node'), dmC('governing rules'), dmC('consensus'), dmC('consensus mechanism'), dmC('finality'), dmC('transaction'), dmC('validated transaction'), dmC('cryptographic link'), dmC('work process'), dmC('ledger report')]]]},
  {band: 'Publieke sector, toezicht en conformiteit'},
  {id: 'sup', cls: 'sup', h: 'Publieke sector, toezicht en conformiteit', s: 'Wie de regels toepast en wie toetst', g: [
    ['Publieke sector en gegevens', ['r:7', 'r:8', 'r:54']],
    ['Conformiteitsbeoordeling · art. 3 en CIR 2025/2162', ['r:18', 'r:21', dmC('accreditation'), dmC('flexible scope accreditation'), dmC('national accreditation body'), dmC('conformity assessment scheme'), dmC('conformity assessment report'), dmC('certificate of conformity'), dmC('certification decision'), dmC('scheme owner')]],
    ['Certificering van wallets · CIR 2024/2981', [dmC('certification body'), dmC('object of certification'), dmC('risk register'), dmC('incident')]],
    ['Informatiebeveiliging · CIR 2015/1502', [dmC('information security management system')]]]}
];
const DMNOTES = [
  {l: 'a', h: 'De wallet is juridisch een identificatiemiddel', k: ['r:42', 'r:2', 'r:3', 'r:44', 'r:12', 'r:27'],
    t: 'Punt [[42]] omschrijft de wallet als een “electronic identification means” (punt [[2]]). Daarnaast bewaart de wallet persoonsidentificatiegegevens (punt [[3]]) en attestaties (punt [[44]]), en kan de gebruiker er gekwalificeerd mee ondertekenen (punt [[12]]) en zegelen (punt [[27]]). Het begrip wallet verbindt zo de twee pijlers van de verordening.'},
  {l: 'b', h: 'Authenticatie heeft twee betekenissen', k: ['r:5', 'r:1', 'r:44', 'r:38', 'r:51'],
    t: 'Punt [[5]] omvat twee processen: de elektronische identificatie van een persoon bevestigen, en herkomst en integriteit van gegevens bevestigen. De definities gebruiken het werkwoord ook voor attributen (punt [[44]]) en websites (punt [[38]]). Welke betekenis daar geldt, zegt artikel 3 niet. Sterke gebruikersauthenticatie (punt [[51]]) gaat alleen over de eerste betekenis.'},
  {l: 'c', h: 'Is de uitgever van een PuB-EAA een vertrouwensdienstverlener?', k: ['r:46', 'r:44', 'r:16', 'r:19', 'r:7', 'r:47', 'r:45', 'r:20'],
    t: 'Punt [[46]] maakt de PuB-EAA een soort attestatie (punt [[44]]). De uitgifte van attestaties is een vertrouwensdienst (punt [[16]], onder g), en wie een vertrouwensdienst verleent is vertrouwensdienstverlener (punt [[19]]). Punt 46 noemt geen vertrouwensdienstverlener, maar een publieke instantie (punt [[7]]) die verantwoordelijk is voor een authentieke bron (punt [[47]]), of een instantie die de lidstaat daarvoor aanwijst. Punt 16 omschrijft een vertrouwensdienst bovendien als een dienst die “normally provided for remuneration” is. Of de uitgever van een PuB-EAA ook vertrouwensdienstverlener is, beslist artikel 3 niet. Dit is een open punt.'},
  {l: 'd', h: 'Gekwalificeerd loopt per begrip via een andere route', k: ['r:20', 'r:17', 'r:15', 'r:30', 'r:39', 'r:45', 'r:49', 'r:53', 'r:34', 'r:37', 'r:12', 'r:27'],
    t: 'Bij de certificaten (punten [[15]], [[30]] en [[39]]), de attestatie (punt [[45]]), de archivering (punt [[49]]) en het grootboek (punt [[53]]) noemt de definitie zelf de gekwalificeerde vertrouwensdienstverlener (punt [[20]]). Bij het tijdstempel (punt [[34]]) en de aangetekende bezorging (punt [[37]]) verwijst de definitie alleen naar een artikel met eisen. Bij handtekening en zegel (punten [[12]] en [[27]]) volgt de kwalificatie uit het gekwalificeerde middel en het gekwalificeerde certificaat. De weergave Trapjes zet dit naast elkaar.'},
  {l: 'e', h: 'Kernbegrippen van de wallet staan alleen in de uitvoeringshandelingen', k: [dmC('wallet provider'), dmC('provider of person identification data'), dmC('wallet unit'), dmC('wallet-relying party')].concat(Object.values(DM).filter(t => t.dvar).map(t => t.k)),
    t: 'De [[c:wallet provider|wallet provider]], de [[c:provider of person identification data|provider of person identification data]], de [[c:wallet unit|wallet unit]] en de [[c:wallet-relying party|wallet-relying party]] hebben geen definitie in artikel 3. De uitvoeringshandelingen definiëren ze zelf, en herhalen dat in elke handeling waarin ze nodig zijn, tot negen keer toe. Vijf begrippen hebben niet in elke handeling dezelfde definitie. Die zijn gemarkeerd met ≠. Een definitie in een uitvoeringshandeling geldt alleen voor die handeling.'},
  {l: 'f', h: 'Authoritative source is iets anders dan authentic source', k: [dmC('authoritative source'), 'r:47', 'r:46'],
    t: 'CIR 2015/1502 over de betrouwbaarheidsniveaus definieert een [[c:authoritative source|authoritative source]] als elke bron, ongeacht de vorm, die betrouwbare gegevens levert waarmee identiteit kan worden aangetoond. Punt [[47]] definieert een “authentic source” als een register of systeem dat als primaire bron geldt of naar Unie- of nationaal recht als authentiek is erkend. De twee begrippen hebben een ander doel en een andere reikwijdte. De PuB-EAA (punt [[46]]) bouwt voort op het tweede begrip.'},
  {l: 'g', h: '“Electronic attestation” heeft geen eigen definitie', k: ['r:14', 'r:29', 'r:38', 'r:44'],
    t: 'De certificaten voor handtekening, zegel en website (punten [[14]], [[29]] en [[38]]) zijn omschreven als “an electronic attestation”. Dat begrip is in artikel 3 niet gedefinieerd. Gedefinieerd is alleen de “electronic attestation of attributes” (punt [[44]]). Hoe die twee zich tot elkaar verhouden, maakt artikel 3 niet duidelijk.'},
  {l: 'h', h: 'Gebruiker en vertrouwende partij staan in beide pijlers', k: ['r:5a', 'r:6', dmC('wallet user'), dmC('wallet-relying party')],
    t: 'De gebruiker (punt [[5a]]) gebruikt vertrouwensdiensten of identificatiemiddelen. De vertrouwende partij (punt [[6]]) vertrouwt op elektronische identificatie, wallets of vertrouwensdiensten. De uitvoeringshandelingen bouwen daarop voort met de [[c:wallet user|wallet user]] en de [[c:wallet-relying party|wallet-relying party]], die alleen het walletdeel dekken.'}
];
const DMNK = {}; DMNOTES.forEach(n => n.k.forEach(k => (DMNK[k] = DMNK[k] || []).push(n.l)));
const DMORD = {}; let dmI = 0;
DMZ.forEach(z => (z.g || []).forEach(g => g[1].forEach(k => { if (!(k in DMORD)) DMORD[k] = dmI++; })));
const dmOrd = (a, b) => (DMORD[a] ?? 1e6) - (DMORD[b] ?? 1e6) || a.localeCompare(b);
const dmFmt = s => esc(s).replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (m, k, l) => { const key = k.startsWith('c:') ? k : 'r:' + k; return `<a class="dr" data-k="${key}">${l || k}</a>`; });
function dmChip(k, plain) {
  const t = DM[k]; if (!t) return '';
  const code = t.reg ? t.n : (t.src.length > 1 ? t.src.length + '×' : docCode(t.src[0].s).replace(/^\S+\s/, ''));
  const tip = t.reg ? 'Art. 3, punt ' + t.n + (t.st ? ' · ' + STL[t.st] : '') : 'Gedefinieerd in ' + t.src.map(s => docCode(s.s)).join(', ');
  const nb = plain ? '' : (DMNK[k] || []).map(l => `<i class="nb">${l}</i>`).join('');
  return `<button type="button" class="dmc ${t.reg ? 'r' : 'c'}" data-k="${esc(k)}" title="${esc(tip)}">${t.reg ? `<i class="sd ${t.st || 'B'}"></i>` : ''}<code>${esc(code)}</code><span>${esc(t.en)}</span>${t.dvar ? '<b class="dv">≠</b>' : ''}${nb ? `<span class="nbs">${nb}</span>` : ''}</button>`;
}
(function dmRender() {
  const placed = new Set();
  let h = '';
  DMZ.forEach(z => {
    if (z.band) { h += `<div class="dmband">${esc(z.band)}</div>`; return; }
    h += `<div class="dz ${z.cls || ''}" data-z="${z.id}"><h3>${esc(z.h)}</h3><div class="zs">${esc(z.s)}</div><div class="dgs">`;
    z.g.forEach(([gt, ks]) => { h += `<div class="dg"><div class="gt">${esc(gt)}</div><div class="cs">${ks.filter(k => DM[k] && !placed.has(k) && placed.add(k)).map(k => dmChip(k)).join('')}</div></div>`; });
    h += `</div></div>`;
  });
  const rest = Object.keys(DM).filter(k => !placed.has(k)).sort();
  if (rest.length) h += `<div class="dz sup"><h3>Overig</h3><div class="zs">Nog niet ingedeeld</div><div class="cs">${rest.map(k => dmChip(k)).join('')}</div></div>`;
  $('#dm').insertAdjacentHTML('beforeend', h);
  $('#dmnotes').innerHTML = DMNOTES.map(n => `<button type="button" data-note="${n.l}"><i class="nb">${n.l}</i><span>${esc(n.h)}</span></button>`).join('');
  const all = Object.values(DM), nE = all.reduce((a, t) => a + t.out.size, 0);
  $('#dmcount').textContent = `${all.length} begrippen · ${all.filter(t => t.reg).length} uit artikel 3 · ${all.filter(t => !t.reg).length} uit uitvoeringshandelingen · ${nE} verwijzingen`;
})();
const dmEl = $('#dm'), dmSvg = $('#dmlines');
const dmChips = {}; dmEl.querySelectorAll('.dmc').forEach(c => dmChips[c.dataset.k] = c);
let dmPin = null, dmCur = null;
function dmEdge(r, c, to) {
  const hw = r.width / 2 + 2, hh = r.height / 2 + 2, dx = to[0] - c[0], dy = to[1] - c[1];
  if (!dx && !dy) return c;
  const s = Math.min(dx ? hw / Math.abs(dx) : Infinity, dy ? hh / Math.abs(dy) : Infinity);
  return [c[0] + dx * s, c[1] + dy * s];
}
function dmCurve(ra, rb, R) {
  const c1 = [ra.left + ra.width / 2 - R.left, ra.top + ra.height / 2 - R.top], c2 = [rb.left + rb.width / 2 - R.left, rb.top + rb.height / 2 - R.top];
  const e1 = dmEdge(ra, c1, c2), e2 = dmEdge(rb, c2, c1);
  const dx = e2[0] - e1[0], dy = e2[1] - e1[1], L = Math.hypot(dx, dy) || 1, bend = Math.min(36, L * .16);
  const mx = (e1[0] + e2[0]) / 2 - dy / L * bend, my = (e1[1] + e2[1]) / 2 + dx / L * bend;
  return `M${e1[0].toFixed(1)} ${e1[1].toFixed(1)} Q${mx.toFixed(1)} ${my.toFixed(1)} ${e2[0].toFixed(1)} ${e2[1].toFixed(1)}`;
}
const dmVis = el => el && !el.classList.contains('hide') && el.offsetParent;
function dmLines(k) {
  const a = dmChips[k]; if (!dmVis(a)) { dmSvg.innerHTML = ''; return; }
  const R = dmEl.getBoundingClientRect(), ra = a.getBoundingClientRect(), t = DM[k];
  let p = `<defs><marker id="dmaO" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" style="fill:var(--act)"/></marker><marker id="dmaI" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" style="fill:var(--rep)"/></marker></defs>`;
  new Set([...t.out, ...t.inn]).forEach(x => {
    const b = dmChips[x]; if (!dmVis(b)) return;
    const rb = b.getBoundingClientRect(), out = t.out.has(x), gen = t.gen === x || DM[x].gen === k;
    p += `<path class="${out ? 'out' : 'in'}${gen ? ' gen' : ''}" marker-end="url(#${out ? 'dmaO' : 'dmaI'})" d="${out ? dmCurve(ra, rb, R) : dmCurve(rb, ra, R)}"/>`;
  });
  dmSvg.innerHTML = p;
}
function dmClear() {
  dmEl.querySelectorAll('.dmc.on').forEach(c => c.classList.remove('on', 'self', 'out', 'in', 'mark'));
  dmSvg.innerHTML = ''; dmEl.classList.remove('focus');
}
function dmFocus(k) {
  dmCur = k; dmClear(); if (!k || !DM[k]) return;
  const t = DM[k]; dmEl.classList.add('focus');
  const add = (x, c) => { const el = dmChips[x]; if (el) el.classList.add('on', c); };
  add(k, 'self'); t.out.forEach(x => add(x, 'out')); t.inn.forEach(x => add(x, 'in'));
  dmLines(k);
}
function dmMark(l) {
  dmCur = 'note:' + l; dmClear();
  const n = DMNOTES.find(x => x.l === l); if (!n) return;
  dmEl.classList.add('focus'); n.k.forEach(x => { const el = dmChips[x]; if (el) el.classList.add('on', 'mark'); });
}
function dmRestore() {
  if (dmPin && dmPin.k) { if (dmCur !== dmPin.k) dmFocus(dmPin.k); }
  else if (dmPin && dmPin.note) { if (dmCur !== 'note:' + dmPin.note) dmMark(dmPin.note); }
  else if (dmCur) { dmCur = null; dmClear(); }
  $('#dmnotes').querySelectorAll('button').forEach(b => b.classList.toggle('on', !!(dmPin && dmPin.note === b.dataset.note)));
  dmPinBar();
}
const dmPinEl = document.createElement('div'); dmPinEl.className = 'dmpin'; dmPinEl.id = 'dmpin'; dmPinEl.hidden = true; document.body.appendChild(dmPinEl);
function dmPinBar() {
  const on = !!dmPin && !$('#v-dmap').hidden;
  dmPinEl.hidden = !on; if (!on) return;
  const lab = dmPin.k ? esc(DM[dmPin.k].en) : 'kanttekening ' + esc(dmPin.note);
  dmPinEl.innerHTML = `<span>Vastgezet: <b>${lab}</b></span><button type="button" id="dmunpin">Loslaten</button><kbd>Esc</kbd>`;
}
function dmUnpin() { dmPin = null; dmRestore(); }
dmPinEl.addEventListener('click', e => { if (e.target.closest('#dmunpin')) dmUnpin(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && dmPin && curView === 'dmap') dmUnpin(); });
function dmText(sg) {
  let h = '', last = 0;
  sg.hits.forEach(x => { h += esc(sg.text.slice(last, x.a)) + `<a class="dr" data-k="${esc(x.k)}">${esc(sg.text.slice(x.a, x.b))}</a>`; last = x.b; });
  return boldTerm(h + esc(sg.text.slice(last)));
}
function dmOpen(k) {
  const t = DM[k]; if (!t) return;
  const groups = [];
  t.segs.forEach(sg => { const key = gnorm(sg.text); let g = groups.find(x => x.key === key); if (!g) groups.push(g = {key, segs: []}); g.segs.push(sg); });
  let b = '';
  if (t.dvar) b += `<div class="note">De definitie verschilt per handeling. Elke versie staat hieronder apart, met de handelingen die haar gebruiken.</div>`;
  groups.forEach(g => {
    const tag = t.reg && t.st ? `<span class="tag${t.st === 'I' ? ' ok' : t.st === 'R' ? ' warn' : ''}">${esc(STL[t.st])}</span>` : '';
    b += `<div class="dmdef"><div class="dmsrc">${g.segs.map(sg => srcLink(sg.s, 'en')).join('<span>·</span>')}${tag}</div><p class="dmtx">${dmText(g.segs[0])}</p></div>`;
  });
  const list = (h, keys) => keys.length ? `<div class="dmh">${h} (${keys.length})</div><div class="cs">${keys.map(x => dmChip(x, true)).join('')}</div>` : '';
  const subs = Object.values(DM).filter(x => x.gen === k).map(x => x.k).sort(dmOrd);
  if (t.gen) b += list('Is een soort van', [t.gen]);
  if (subs.length) b += list('Soorten', subs);
  b += list('Verwijst naar', [...t.out].filter(x => x !== t.gen).sort(dmOrd));
  b += list('Komt terug in de definitie van', [...t.inn].filter(x => !subs.includes(x)).sort(dmOrd));
  if (!t.out.size && !t.inn.size) b += `<p class="dmnone">Deze definitie verwijst niet naar andere gedefinieerde begrippen en komt in geen andere definitie terug.</p>`;
  const ns = DMNOTES.filter(n => n.k.includes(k));
  if (ns.length) b += `<div class="dmh">Kanttekeningen</div>` + ns.map(n => `<button type="button" class="dmnb" data-note="${n.l}"><i class="nb">${n.l}</i><span>${esc(n.h)}</span></button>`).join('');
  b += `<div class="dmbtns">${curView !== 'dmap' ? `<a class="btnlink" href="#view/dmap" data-dmk="${esc(k)}">Toon in de samenhang</a>` : ''}<a class="btnlink" href="#view/gloss" data-gq="${esc(t.en)}">In de begrippenlijst</a></div>`;
  openPanel(t.reg ? 'Begrip · art. 3, punt ' + t.n : 'Begrip · ' + (t.src.length > 1 ? t.src.length + ' uitvoeringshandelingen' : docCode(t.src[0].s)), esc(t.en), b);
}
function dmNote(l) {
  const n = DMNOTES.find(x => x.l === l); if (!n) return;
  let b = `<p class="notep">${dmFmt(n.t)}</p><div class="dmh">Betrokken begrippen (${n.k.length})</div><div class="cs">${n.k.filter(k => DM[k]).map(k => dmChip(k, true)).join('')}</div>`;
  if (curView !== 'dmap') b += `<div class="dmbtns"><a class="btnlink" href="#view/dmap" data-dmn="${l}">Toon in de samenhang</a></div>`;
  openPanel('Kanttekening ' + l, esc(n.h), b);
}
function dmPick(k) {
  if (curView === 'dmap') { dmPin = {k}; dmFocus(k); dmRestore(); const el = dmChips[k]; if (dmVis(el)) { const r = el.getBoundingClientRect(); if (r.top < headerH() || r.bottom > innerHeight) el.scrollIntoView({block: 'center', behavior: 'smooth'}); } }
  dmOpen(k);
}
function dmPickNote(l) { if (curView === 'dmap') { dmPin = {note: l}; dmMark(l); dmRestore(); } dmNote(l); }
let dmHT = null;
dmEl.addEventListener('mouseover', e => {
  if (!canHover || dmPin) return;
  const c = e.target.closest('.dmc');
  clearTimeout(dmHT);
  if (c) { if (c.dataset.k !== dmCur) dmFocus(c.dataset.k); } else dmHT = setTimeout(dmRestore, 140);
});
dmEl.addEventListener('mouseleave', () => { clearTimeout(dmHT); dmRestore(); });
dmEl.addEventListener('click', e => {
  const c = e.target.closest('.dmc');
  if (c) { if (dmPin && dmPin.k === c.dataset.k) dmUnpin(); else dmPick(c.dataset.k); return; }
  if (dmPin) dmUnpin();
});
$('#dmnotes').addEventListener('click', e => { const b = e.target.closest('[data-note]'); if (b) dmPickNote(b.dataset.note); });
$('#dmnotes').addEventListener('mouseover', e => { if (!canHover || dmPin) return; const b = e.target.closest('[data-note]'); if (b) dmMark(b.dataset.note); });
$('#dmnotes').addEventListener('mouseleave', dmRestore);
$('#pbody').addEventListener('click', e => {
  const q = e.target.closest('a[data-gq]');
  if (q) { $('#qg').value = q.dataset.gq; GF = 'all'; $('#gfilter').querySelectorAll('[data-gf]').forEach(x => x.setAttribute('aria-pressed', x.dataset.gf === 'all')); renderGloss(); return; }
  const s = e.target.closest('a[data-dmk], a[data-dmn]');
  if (s) { const k = s.dataset.dmk, l = s.dataset.dmn; setTimeout(() => { if (k) { dmPin = {k}; dmFocus(k); } else { dmPin = {note: l}; dmMark(l); } dmRestore(); const el = k ? dmChips[k] : null; if (el) el.scrollIntoView({block: 'center'}); }, 30); return; }
  const c = e.target.closest('[data-k]');
  if (c) { e.preventDefault(); dmPick(c.dataset.k); return; }
  const n = e.target.closest('[data-note]');
  if (n) { e.preventDefault(); dmPickNote(n.dataset.note); }
});
let dmF = 'all';
function dmApply() {
  const q = ($('#qdm').value || '').trim().toLowerCase();
  Object.entries(dmChips).forEach(([k, el]) => {
    const t = DM[k];
    el.classList.toggle('hide', (dmF === 'reg' && !t.reg) || (dmF === 'acts' && t.reg));
    el.classList.toggle('hit', !!q && (t.en.toLowerCase().includes(q) || (t.reg && t.n === q)));
  });
  dmEl.querySelectorAll('.dg').forEach(g => g.classList.toggle('hide', !g.querySelector('.dmc:not(.hide)')));
  dmEl.classList.toggle('searching', !!q);
  if (dmCur && !dmCur.startsWith('note:')) dmLines(dmCur);
}
$('#dmfilter').addEventListener('click', e => { const b = e.target.closest('[data-dmf]'); if (!b) return; dmF = b.dataset.dmf; $('#dmfilter').querySelectorAll('[data-dmf]').forEach(x => x.setAttribute('aria-pressed', x === b)); dmApply(); });
$('#qdm').addEventListener('input', dmApply);
$('#qdm').addEventListener('keydown', e => { if (e.key === 'Enter') { const h = dmEl.querySelector('.dmc.hit:not(.hide)'); if (h) dmPick(h.dataset.k); } });
if (window.ResizeObserver) new ResizeObserver(() => { if (curView === 'dmap' && dmCur && !dmCur.startsWith('note:')) dmLines(dmCur); }).observe(dmEl);
window.addEventListener('resize', () => { clearTimeout(window._dml); window._dml = setTimeout(() => { if (curView === 'dmap' && dmCur && !dmCur.startsWith('note:')) dmLines(dmCur); }, 120); });

/* trapjes */
const LAD = [
  {o: 'Electronic signature', b: ['10'], a: ['11'], q: ['12'], qt: 'via', svc: 'c, d, e',
    w: 'Geavanceerd: voldoet aan art. 26. Gekwalificeerd: aangemaakt met een gekwalificeerd middel (punt [[23]]) en gebaseerd op een gekwalificeerd certificaat (punt [[15]]).'},
  {o: 'Certificate for electronic signature', b: ['14'], q: ['15'], qt: 'ja', svc: 'a, b, e', w: 'Uitgegeven door een gekwalificeerde vertrouwensdienstverlener en voldoet aan Bijlage I.'},
  {o: 'Electronic signature creation device', b: ['22'], q: ['23', '23a'], qt: 'deels', svc: 'f',
    w: 'Gekwalificeerd: voldoet aan Bijlage II. Op afstand (punt [[23a]]): beheerd door een gekwalificeerde vertrouwensdienstverlener volgens art. 29 bis, namens de ondertekenaar.'},
  {o: 'Electronic seal', b: ['25'], a: ['26'], q: ['27'], qt: 'via', svc: 'c, d, e',
    w: 'Geavanceerd: voldoet aan art. 36. Gekwalificeerd: aangemaakt met een gekwalificeerd middel (punt [[32]]) en gebaseerd op een gekwalificeerd certificaat (punt [[30]]).'},
  {o: 'Certificate for electronic seal', b: ['29'], q: ['30'], qt: 'ja', svc: 'a, b, e', w: 'Uitgegeven door een gekwalificeerde vertrouwensdienstverlener en voldoet aan Bijlage III.'},
  {o: 'Electronic seal creation device', b: ['31'], q: ['32', '23b'], qt: 'deels', svc: 'f',
    w: 'Gekwalificeerd: voldoet mutatis mutandis aan Bijlage II. Op afstand (punt [[23b]]): beheerd door een gekwalificeerde vertrouwensdienstverlener volgens art. 39 bis, namens de zegelaar.'},
  {o: 'Electronic time stamp', b: ['33'], q: ['34'], qt: 'nee', svc: 'i, j', w: 'Voldoet aan art. 42. De definitie noemt geen vertrouwensdienstverlener.'},
  {o: 'Electronic registered delivery service', b: ['36'], q: ['37'], qt: 'nee', svc: 'k, l', w: 'Voldoet aan art. 44. De definitie noemt geen vertrouwensdienstverlener.'},
  {o: 'Certificate for website authentication', b: ['38'], q: ['39'], qt: 'ja', svc: 'a, b', w: 'Uitgegeven door een gekwalificeerde vertrouwensdienstverlener en voldoet aan Bijlage IV.'},
  {o: 'Electronic attestation of attributes', b: ['44'], q: ['45', '46'], qt: 'deels', svc: 'g, h',
    w: 'Punt [[45]]: uitgegeven door een gekwalificeerde vertrouwensdienstverlener en voldoet aan Bijlage V. Punt [[46]]: uitgegeven door een publieke instantie die verantwoordelijk is voor een authentieke bron, of een aangewezen instantie, volgens art. 45 septies en Bijlage VII. Punt 46 is geen gekwalificeerde variant maar een eigen route naast de QEAA (kanttekening c).'},
  {o: 'Electronic archiving', b: ['48'], q: ['49'], qt: 'ja', svc: 'm', w: 'Verleend door een gekwalificeerde vertrouwensdienstverlener en voldoet aan art. 45 undecies.'},
  {o: 'Electronic ledger', b: ['52'], q: ['53'], qt: 'ja', svc: 'n', w: 'Verleend door een gekwalificeerde vertrouwensdienstverlener en voldoet aan art. 45 terdecies.'}
];
const QTL = {ja: '<span class="tag ok">ja</span>', nee: '<span class="tag">nee</span>', via: '<span class="tag">via het certificaat</span>', deels: '<span class="tag warn">niet bij elke variant</span>'};
const SVC = [
  ['a', 'issuance of certificates for electronic signatures, electronic seals, website authentication or other trust services', ['14', '29', '38']],
  ['b', 'validation of those certificates', ['41', '14', '29', '38']],
  ['c', 'creation of electronic signatures or electronic seals', ['10', '25']],
  ['d', 'validation of electronic signatures or electronic seals', ['41', '40', '10', '25']],
  ['e', 'preservation of electronic signatures, seals and the certificates for them', ['10', '25', '14', '29']],
  ['f', 'management of remote electronic signature or seal creation devices', ['23a', '23b']],
  ['g', 'issuance of electronic attestations of attributes', ['44', '45', '46']],
  ['h', 'validation of electronic attestations of attributes', ['41', '44']],
  ['i', 'creation of electronic time stamps', ['33', '34']],
  ['j', 'validation of electronic time stamps', ['41', '33']],
  ['k', 'provision of electronic registered delivery services', ['36', '37']],
  ['l', 'validation of data transmitted through electronic registered delivery services and related evidence', ['41', '36']],
  ['m', 'electronic archiving of electronic data and electronic documents', ['48', '49', '35']],
  ['n', 'recording of electronic data in an electronic ledger', ['52', '53', '56']]
];
(function ladRender() {
  const cell = ks => ks && ks.length ? `<div class="cs">${ks.map(n => dmChip('r:' + n, true)).join('')}</div>` : '<span class="nil">·</span>';
  let h = `<thead><tr><th>Object</th><th>Basis</th><th>Geavanceerd</th><th>Gekwalificeerd</th><th>Wat de definitie voor gekwalificeerd noemt</th><th>Vertrouwensdienstverlener in de definitie</th><th>Punt 16</th></tr></thead><tbody>`;
  LAD.forEach(r => { h += `<tr><td class="o">${esc(r.o)}</td><td>${cell(r.b)}</td><td>${cell(r.a)}</td><td>${cell(r.q)}</td><td class="why">${dmFmt(r.w)}</td><td>${QTL[r.qt]}</td><td class="svc">${esc(r.svc)}</td></tr>`; });
  $('#ladder').innerHTML = h + '</tbody>';
  $('#ladnote').innerHTML = dmFmt('Gekwalificeerd bij een vertrouwensdienst in het algemeen (punt [[17]]) betekent dat de dienst voldoet aan de toepasselijke eisen van de verordening. Een gekwalificeerde vertrouwensdienstverlener (punt [[20]]) heeft die status gekregen van het toezichthoudende orgaan. Dat orgaan is zelf niet in artikel 3 gedefinieerd.');
  $('#svcnote').innerHTML = dmFmt('Punt [[16]] somt de diensten op die een vertrouwensdienst kunnen zijn. Alleen de aangetekende bezorging (punt [[36]]) en de archivering (punt [[48]]) zijn als dienst gedefinieerd. Voor validatie (b, d, h, j en l) geldt de algemene definitie van punt [[41]]. Voor de andere diensten definieert artikel 3 alleen het object waarop de dienst betrekking heeft.');
  $('#svcl').innerHTML = `<div class="hd">16</div><div class="hd">Dienst (Engelse tekst, verkort)</div><div class="hd k">Begrippen</div>` + SVC.map(([l, t, ks]) => `<div class="l">${l}</div><div class="t">${esc(t)}</div><div class="k"><div class="cs">${ks.map(n => dmChip('r:' + n, true)).join('')}</div></div>`).join('');
})();
$('#v-ladder').addEventListener('click', e => { const c = e.target.closest('[data-k]'); if (c) { e.preventDefault(); dmPick(c.dataset.k); } });

/* ---------- keten per artikel: artikel, handeling, norm ---------- */
function renderChains() {
  document.querySelectorAll('article.art .keten').forEach(e => e.remove());
  U.forEach(u => {
    if (u.annex || !u.acts.length) return;
    const el = document.getElementById(u.id); if (!el) return;
    const base = u.acts.filter(nr => A[nr] && !(A[nr].amends || []).length);
    const lone = u.acts.filter(nr => A[nr] && (A[nr].amends || []).length && !A[nr].amends.some(t => u.acts.includes(t)));
    const rows = base.concat(lone).map(nr => {
      const x = A[nr], md = (MODE[nr] || [null])[0], ks = curKeys(nr);
      const am = (x.amendedBy || []).length ? `<span class="kam">gewijzigd bij ${x.amendedBy.map(n => `<a href="#doc/cir-${n.replace('/', '-')}">${esc(n)}</a>`).join(', ')}</span>` : '';
      const norms = ks.length ? `<span class="kn">${md ? `<span class="kmd" title="${esc(MLAB[md] + '. ' + MODE[nr][1])}"><i class="${MCLS[md]}"></i>${esc(MLAB[md].toLowerCase())}</span>` : ''}${ks.slice(0, 5).map(k => echip(k)).join('')}${ks.length > 5 ? `<a class="kmore" href="#doc/cir-${nr.replace('/', '-')}">en ${ks.length - 5} meer</a>` : ''}</span>` : '';
      return `<div class="kr"><span class="karr" aria-hidden="true">→</span><span class="ka"><a class="chip" href="#doc/cir-${nr.replace('/', '-')}" data-act="${esc(nr)}" title="${esc(x.nl || '')}"><code>${esc(x.code)}</code></a><span class="ks">${esc(x.short)}</span>${am}</span>${norms}</div>`;
    }).join('');
    const d = document.createElement('div'); d.className = 'keten';
    d.innerHTML = `<button type="button" class="kl" data-uacts="${u.id}" title="Alle handelingen bij dit artikel, met toelichting">Uitvoering</button><div class="krs">${rows}</div>`;
    const ah = el.querySelector(':scope > .ah'); if (ah) ah.after(d);
  });
}
renderChains();

/* ---------- kop van het tabblad Tekst: standregel, structuurbalk, termijnen, rollen ---------- */
function renderStart() {
  const fdl = iso => new Date(iso + 'T12:00:00').toLocaleDateString('nl-NL', {day: 'numeric', month: 'long', year: 'numeric'});
  const L = STAND.items.slice().sort((x, y) => y.d.localeCompare(x.d));
  $('#standline').innerHTML = `<span>Tekst: consolidatie van ${fdl(STAND.tekst)}</span><span>Handelingen: stand ${fdl(STAND.handelingen)}</span><a href="#view/over/over-wijzigingen">Laatst gewijzigd ${fdl(L[0].d)}</a><a href="#view/over/over-bronnen">Bronnen en beperkingen</a>`;
  // structuurbalk: een vak per hoofdstuk, breedte naar het aantal artikelen, daaronder een vakje per artikel
  const groups = [];
  U.forEach(u => { const k = u.annex ? 'ANNEX' : u.ch; let g = groups[groups.length - 1]; if (!g || g.k !== k) { g = {k, units: []}; groups.push(g); } g.units.push(u); });
  const nActs = ch => { const s = new Set(); LCOLS.filter(c => c.ch === ch).forEach(c => c.acts.forEach((v, nr) => s.add(nr))); return s.size; };
  const ttl = u => LANG === 'nl' && NLD.cons[u.id] ? nlTocTitle(u.id) : u.title;
  const ulab = u => u.annex ? 'Bijlage ' + u.num.replace(/^ANNEX\s*/i, '') : 'Art. ' + artLabel(u);
  const STL = {I: 'ingevoegd', R: 'gewijzigd', B: 'ongewijzigd'};
  let top = '', cells = '';
  groups.forEach(g => {
    const n = g.units.length, ax = g.k === 'ANNEX';
    const name = ax ? 'Bijlagen' : (CHNL[g.k] || cap((g.units[0].cht || '').toLowerCase()));
    const rom = ax ? '' : romanOf(g.k).replace(/a$/, ' bis');
    const na = ax ? 0 : nActs(g.k);
    const meta = ax ? `${n} bijlagen` : `${n} ${n === 1 ? 'artikel' : 'artikelen'}${na ? ` · ${na} ${na === 1 ? 'handeling' : 'handelingen'}` : ''}`;
    const tip = (ax ? 'Bijlagen' : `${chNl(g.k)} · ${name}`) + ` · ${ulab(g.units[0])}${n > 1 ? ' tot en met ' + ulab(g.units[n - 1]).replace(/^(Art\.|Bijlage) /, '') : ''} · ${meta}`;
    top += `<a tabindex="-1" class="sbseg${n < 3 ? ' xs' : n < 10 ? ' sm' : ''}" style="flex:${n}" href="#${g.units[0].id}" title="${esc(tip)}"><b>${esc(rom || 'Bijl.')}</b><span>${esc(rom ? name : '')}</span><small>${esc(meta)}</small></a>`;
    cells += `<span class="sbg" style="flex:${n}">${g.units.map(u => `<a tabindex="-1" class="sbc ${u.st}" href="#${u.id}" title="${esc(ulab(u) + ' · ' + ttl(u) + ' · ' + STL[u.st])}"></a>`).join('')}</span>`;
  });
  $('#sbar').innerHTML = `<div class="sbtop">${top}</div><div class="sbcells">${cells}</div>`;
  // eerstvolgende termijnen, uit dezelfde gegevens als de tijdlijn
  const TL = JSON.parse(document.getElementById('tijdlijndata').textContent);
  const today = new Date().toISOString().slice(0, 10);
  const its = TL.items.map(it => { const af = it.afg && AFG.find(x => x.at === it.afg); return {d: af ? af.v : it.d, lab: it.lab, href: it.href, rol: it.rol}; }).filter(it => it.d && it.d >= today).sort((x, y) => x.d.localeCompare(y.d));
  const dates = [...new Set(its.map(x => x.d))].slice(0, 2);
  const inD = d => { const n = Math.round((new Date(d + 'T12:00:00') - new Date(today + 'T12:00:00')) / 864e5); return n === 0 ? 'vandaag' : n === 1 ? 'morgen' : n < 100 ? `over ${n} dagen` : ''; };
  $('#startdl').innerHTML = `<div class="sch">Eerstvolgende termijnen</div>` + (dates.length ? dates.map(d => `<div class="sdl"><div class="sdd"><b>${fdl(d)}</b><span>${inD(d)}</span></div><ul>${its.filter(x => x.d === d).map(x => `<li>${x.href ? `<a href="${esc(x.href)}">${esc(x.lab)}</a>` : esc(x.lab)}</li>`).join('')}</ul></div>`).join('') : '<p class="scn">Geen komende data op de tijdlijn.</p>') + `<a class="scm" href="#view/dl">Alle termijnen</a>`;
}
renderStart();

/* ---------- views & routing ---------- */
const VIEWS = ['text', 'map', 'acts', 'etsi', 'arf', 'recs', 'gloss', 'dmap', 'ladder', 'dl', 'over', 'doc'];
let curView = 'text';
function showView(v) {
  if (v !== 'doc' && curView === 'doc') { $('#toc').innerHTML = textToc; $('#toc').classList.remove('doctoc'); curDoc = null; rebindToc(); }
  document.querySelectorAll('.bar .tabs:not(.langsw) button').forEach(b => b.setAttribute('aria-selected', b.dataset.view === v || (b.dataset.view === 'gloss' && (v === 'dmap' || v === 'ladder'))));
  VIEWS.forEach(x => $('#v-' + x).hidden = x !== v);
  document.body.classList.toggle('v-other', v !== 'text' && v !== 'doc');
  VIEWS.forEach(x => document.body.classList.toggle('v-' + x, x === v));
  const changed = curView !== v; curView = v; syncPad();
  if (changed && LOSPANEL.includes(PKIND) && document.body.classList.contains('panel-open')) closePanel();
  if (v === 'map' && MAPMODE === 'det') requestAnimationFrame(drawLines);
  if (v === 'dmap') requestAnimationFrame(() => { if (dmCur && !dmCur.startsWith('note:')) dmLines(dmCur); });
  dmPinBar();
  return changed;
}
function rebindToc() {
  document.querySelectorAll('#toc a[data-u]').forEach(a => tocLinks[a.dataset.u] = a);
  curOn = null; applyTocState(); applyFilters();
}
function syncPad() { document.documentElement.style.scrollPaddingTop = (headerH() + 16) + 'px'; }
window.addEventListener('resize', syncPad);
function flash(el) { el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
let PUNT = null;   // letter uit "Ga naar"
function route() {
  document.querySelectorAll('.nietgev').forEach(x => x.remove());
  const h = decodeURIComponent(location.hash.slice(1));
  if (h.startsWith('doc/')) {
    const [, id, anc] = h.split('/');
    if (curDoc !== id && !renderDoc(id)) { showView('text'); return; }
    showView('doc');
    let el = anc && document.getElementById(anc);
    if (anc && (!el || !el.offsetParent)) { const alt = [...document.querySelectorAll('[data-aid="' + anc + '"]')].find(x => x.offsetParent); if (alt) el = alt; }
    if (el) { el.scrollIntoView({block: 'start'}); flash(el); } else { window.scrollTo(0, 0); if (anc) nietGevonden(anc, $('#docbody')); }
    if (window.innerWidth <= 1340) closePanel();
    return;
  }
  if (h.startsWith('view/')) { const [v, anc] = h.slice(5).split('/'); if (VIEWS.includes(v)) { showView(v); const el = anc && document.getElementById(anc); if (el) el.scrollIntoView({block: 'start'}); else window.scrollTo(0, 0); } return; }
  showView('text');
  if (!h) return;
  let el = document.getElementById(h);
  if (el) {
    const art = el.closest('article'); if (art && art.classList.contains('hit-hide')) resetFilters();
    if (!el.offsetParent && art) el = art;
    // een letter uit "Ga naar" (5a(4)(f)): dat onderdeel in het midden en gemarkeerd
    const pt = PUNT && [...el.querySelectorAll('.pt > .pl')].find(x => x.textContent.replace(/[()]/g, '') === PUNT && x.offsetParent); PUNT = null;
    requestAnimationFrame(() => { if (pt) { pt.parentElement.scrollIntoView({block: 'center'}); flash(pt.parentElement); } else { el.scrollIntoView({block: 'start'}); flash(el); } });
  } else nietGevonden(h, $('#text'));
}
/* een link naar een bepaling die hier niet (meer) staat: zeg dat bovenaan, net als in de lezer */
function nietGevonden(h, bij) {
  const a = /^(art|annex|rct)-([0-9a-z]+)/i.exec(h), p = document.createElement('p'); p.className = 'statusnote nietgev'; p.setAttribute('role', 'status');
  p.textContent = `${a ? ({art: 'Artikel', annex: 'Bijlage', rct: 'Overweging'})[a[1].toLowerCase()] + ' ' + a[2] : 'De bepaling uit de link'} staat niet in deze tekst. Zoek het artikel in de inhoudsopgave of met "Ga naar".`;
  bij.before(p); p.scrollIntoView({block: 'center'});
}
document.querySelectorAll('.bar .tabs:not(.langsw) button').forEach(b => b.onclick = () => { location.hash = 'view/' + b.dataset.view; });
$('#panel').addEventListener('click', e => { if (!e.target.closest('[data-dkopen]')) return; closePanel(); setMapMode('dek'); location.hash = 'view/map'; scrollTo(0, 0); });

/* ---------- tijdlijn op het tabblad Termijnen ---------- */
function renderTimeline() {
  const TL = JSON.parse(document.getElementById('tijdlijndata').textContent);
  const BAAN = {Wal: 'Wallet', Ide: 'Identificatie', Ver: 'Vertrouwensdiensten', Alg: 'Algemeen', X: 'Overige data'};
  const y0 = 2024, y1 = 2031, W = 1000, LW = 112, TOP = 28;
  const t = iso => { const [y, m, d] = iso.split('-').map(Number); return y + (m - 1) / 12 + (d - 1) / 365; };
  const x = iso => LW + (t(iso) - y0) / (y1 - y0) * (W - LW - 16);
  const today = new Date().toISOString().slice(0, 10);
  const items = TL.items.map(it => { const af = it.afg && AFG.find(a => a.at === it.afg); return Object.assign({}, it, {d: af ? af.v : it.d, uit: it.uit || (af ? afgCalc(af).replace(/<[^>]+>/g, '') : '')}); });
  const lanes = TL.banen.concat(['X']);
  // labels per baan over zoveel regels als nodig, zodat ze elkaar niet overlappen
  const plan = {};
  lanes.forEach(ln => {
    if (ln === 'X') { plan[ln] = {rows: 1, its: []}; return; }
    const its = items.filter(it => it.rol === ln).sort((p, q) => p.d.localeCompare(q.d));
    const ends = [];
    its.forEach(it => {
      const xx = x(it.d), w = it.lab.length * 5.7 + 16;
      let r = ends.findIndex(e => xx > e); if (r < 0) { r = ends.length; ends.push(0); }
      ends[r] = xx + w; it._r = r; it._x = xx;
    });
    plan[ln] = {rows: Math.max(1, ends.length), its};
  });
  const RH = 17, PAD = 12;
  const laneH = ln => ln === 'X' ? 40 : plan[ln].rows * RH + PAD * 2 - 4;
  const H = TOP + lanes.reduce((n, ln) => n + laneH(ln), 0) + 8;
  let g = '';
  // jaren
  for (let y = y0; y <= y1; y++) { const xx = x(y + '-01-01'); g += `<line class="tly" x1="${xx}" x2="${xx}" y1="${TOP - 6}" y2="${H - 6}"/><text class="tlyl" x="${xx + 3}" y="${TOP - 10}">${y}</text>`; }
  const xt = x(today);
  g += `<line class="tltoday" x1="${xt}" x2="${xt}" y1="${TOP - 4}" y2="${H - 6}"/><text class="tltodayl" x="${xt + 4}" y="${H - 2}">vandaag</text>`;
  let yy = TOP;
  lanes.forEach((ln, i) => {
    const LH = laneH(ln);
    g += `<rect class="tlband ${i % 2 ? 'odd' : ''}" x="0" y="${yy}" width="${W}" height="${LH}"/><text class="tlln r${ln}" x="8" y="${yy + LH / 2 + 4}">${BAAN[ln]}</text>`;
    if (ln === 'X') {
      const ex = EX.dl.en.filter(d => d.k === 'd' && d.v >= y0 + '-01-01' && d.v < y1 + '-01-01');
      ex.forEach(d => { const xx = x(d.v); const lab = (d.src === 'reg' ? '' : docCode(d.src) + ' ') + d.lab; g += `<a href="#view/dl"><line class="tlx${d.v < today ? ' past' : ''}" x1="${xx}" x2="${xx}" y1="${yy + 10}" y2="${yy + LH - 10}"><title>${esc(fmtDate(d.v) + ' · ' + lab + ': ' + d.s.replace(/<[^>]+>/g, '').slice(0, 160))}</title></line></a>`; });
      yy += LH; return;
    }
    const its = plan[ln].its;
    if (!its.length) { g += `<text class="tlnone" x="${LW + 6}" y="${yy + LH / 2 + 4}">Geen sleuteldata</text>`; yy += LH; return; }
    its.forEach(it => {
      const xx = it._x, past = it.d < today, cy = yy + PAD + it._r * RH + 2;
      const mark = it.soort === 'extern' ? `<rect class="tlm ext r${ln}" x="${xx - 5}" y="${cy - 5}" width="10" height="10" transform="rotate(45 ${xx} ${cy})"/>` : `<circle class="tlm ${it.soort} r${ln}" cx="${xx}" cy="${cy}" r="5"/>`;
      const tip = `${fmtDate(it.d)} · ${it.lab}${it.soort === 'afgeleid' ? ' (afgeleid)' : it.soort === 'extern' ? ' (niet uit eIDAS)' : ''}. ${it.uit || ''}`;
      const body = `<g class="tli${past ? ' past' : ''}">${mark}<text class="tlt" x="${xx + 9}" y="${cy + 4}">${esc(it.lab)}</text><title>${esc(tip)}</title></g>`;
      g += it.href ? `<a href="${it.href}">${body}</a>` : body;
    });
    yy += LH;
  });
  // vandaag
  $('#dltl').innerHTML = `<div class="tlscroll"><svg class="tl" viewBox="0 0 ${W} ${H + 6}" role="img" aria-label="Tijdlijn met sleuteldata per onderwerp">${g}</svg></div><div class="tlleg"><span><i class="lg vast"></i>vaste datum</span><span><i class="lg afgeleid"></i>afgeleid</span>${TL.items.some(it => it.soort === 'extern') ? '<span><i class="lg ext"></i>niet uit eIDAS</span>' : ''}<span><i class="lg x"></i>overige data uit de tekst</span><span class="tlnb">De indeling naar onderwerp is een eigen duiding. Klik op een punt voor de bepaling.</span></div>`;
}
renderTimeline();
window.addEventListener('hashchange', route);
route();
})();
