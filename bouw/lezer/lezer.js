// Algemene lezer van Readable Law. Leest het gegevensblok #wet (gemaakt door naar_lezer.py).
(function () {
'use strict';
const W = JSON.parse(document.getElementById('wet').textContent);
const $ = (s, el) => (el || document).querySelector(s);
const ACTS = {}; W.handelingen.forEach(h => { ACTS[h.id] = h; });
const PER_CELEX = {}; W.handelingen.forEach(h => { PER_CELEX[h.celex] = h; });

// ---------- talen: knoppen en labels volgen de gekozen tekst (NL of EN, zoals op de eIDAS-pagina); bij EN+NL de taal van de site ----------
let SITETAAL = 'en';
try { SITETAAL = localStorage.getItem('taal') || ((navigator.language || '').toLowerCase().startsWith('nl') ? 'nl' : 'en'); } catch (e) {}
let TEKST = RL.tekstTaal(SITETAAL);   // gedeeld met de andere leesversies (bouw/gedeeld/gedeeld.js)
let UI = TEKST === 'both' ? SITETAAL : TEKST;
let MARK = true, WIJZ = false, OFF = false, DEFS = true, ALLEEN = false, HITS = false;   // OFF: officiële consolidatie in plaats van de eigen consolidatie
try { MARK = localStorage.getItem('markering') !== '0'; WIJZ = localStorage.getItem('wijzigingen') === '1'; OFF = localStorage.getItem('officieel') === '1'; DEFS = localStorage.getItem('eidas-defs') !== '0'; } catch (e) {}   // eidas-defs: zelfde keuze als op de eIDAS-pagina
const ALLEEN_NL = Array.isArray(W.talen) && W.talen.length === 1 && W.talen[0] === 'nl';
if (ALLEEN_NL) { UI = 'nl'; TEKST = 'nl'; }
const S = {
  en: { art: 'Article', annex: 'Annex', tekst: 'Text', recitals: 'Recitals', owNote: 'Recitals linked to this article by content, with the help of AI (Claude). Not official.', owOok: 'Also with', owBij: 'With', owVan: 'Recitals of', owWijzKop: 'Recitals of the amendment by', owWijzNote: 'An amending act has its own recitals with their own numbering: recital {n} below is not recital {n} of {x}.', owBijW: 'With the amendment', owOrig: 'Original text',
        uhNote: 'Acts in this reading version that name this article as a legal basis in their preamble. Read from the preambles automatically. This says nothing about what an act means for the article.', uhGrond: 'Legal basis according to the preamble:', contents: 'Contents', goto: 'Article…', top: 'Title and recitals',
        oj: 'Text: Official Journal of the European Union', cons: 'Consolidated version of', nocons: 'There is no consolidated version yet.',
        eurlex: 'Open on EUR-Lex', eurlexOff: 'Open the latest official version on EUR-Lex', notnl: 'This part is not in the Dutch version of the Official Journal. The English text is shown.',
        notnl2: 'Not in the Dutch version of the Official Journal.', defin: 'Definition in', all: 'whole act', checked: 'Texts checked on',
        foot: 'Texts: Publications Office of the European Union (Cellar), © European Union, reused under Decision 2011/833/EU.',
        part: 'Part of', link: 'Link to this article', notfound: 'Not found:',
        later: 'This version applies from {d}. The text that applies now may differ.',
        ontbreekt: 'The Publications Office has not yet included these amendments in a consolidated text. Read them separately:',
        ins: 'Inserted by', gew: 'Amended by', weg: 'Deleted by', cor: 'Corrected by corrigendum', corKort: 'corrected',
        eigen: 'Own consolidation. This text also incorporates {w}, which the Publications Office has not yet included in the consolidated version. This is not an official text; check the amending act on EUR-Lex.',
        eigenOff: 'Official consolidated version only (without {w})', vanaf: 'applies from', deels: 'partly from', eigenTip: 'Incorporated by Readable Law; not yet in the official consolidated text',
        opdr: 'Amendment not incorporated automatically', en_: 'and',
        hulpKop: 'Help', hulpTitel: 'How this reading version works',
        kDefs: 'Definitions', kOff: 'Official text only', kHits: 'Only articles with a hit',
        tDefs: 'Underline defined terms; point at a term or tap it to see the definition', tHits: 'Show only articles that contain the search term',
        treffer: 'hit', treffers: 'hits', artikel1: 'article', artikelen: 'articles', van: 'of', balk: 'View and filters',
        begr: 'Definitions', verw: 'Referred to from', verwUitleg: 'Places where the text links to this article. References within the same article are not counted. A reference that was not recognised as a link is not included.', hierH: 'In this act', hierR: 'In this regulation', defHier: 'Definition in', zoek: 'Search or article…', alle: 'All legislation', geen: 'No results',
        toel: 'Explanatory notes', toelUitleg: 'Newest first. Linked automatically: for the original act by article number, for an amendment through the part of the amending act that changes this article. An explanation of an amendment covers that amendment, not the whole article. Article numbers in an explanatory memorandum follow the bill.',
        toelGeen: 'No explanation per article found. The explanation is in the document as a whole.', toelLees: 'Read on officielebekendmakingen.nl', toelFout: 'The explanatory notes could not be loaded. Reload the page or try again later.',
        meer: 'Show all', minder: 'Show less',
        via: { nummer: 'on this article', onderdeel: 'on the part of the amending act', artikel: 'on the amending article', vermeld: 'mentions this article', regeling: 'on the amendment of this regulation', doc: 'document' } },
  nl: { art: 'Artikel', annex: 'Bijlage', tekst: 'Tekst', recitals: 'Overwegingen', owNote: 'Overwegingen die op inhoud aan dit artikel zijn gekoppeld, met hulp van AI (Claude). Niet officieel.', owOok: 'Ook bij', owBij: 'Bij', owVan: 'Overwegingen van', owWijzKop: 'Overwegingen bij de wijziging door', owWijzNote: 'Een wijzigingsbesluit heeft eigen overwegingen met een eigen nummering: overweging {n} hieronder is niet overweging {n} van {x}.', owBijW: 'Bij de wijziging', owOrig: 'Oorspronkelijke tekst',
        uhNote: 'Handelingen in deze leesversie die dit artikel in hun aanhef als grondslag noemen. Automatisch uit de aanhef gelezen. Dit zegt niets over wat een handeling voor het artikel betekent.', uhGrond: 'Grondslag volgens de aanhef:', contents: 'Inhoud', goto: 'Artikel…', top: 'Titel en overwegingen',
        oj: 'Tekst: Publicatieblad van de Europese Unie', cons: 'Geconsolideerde versie van', nocons: 'Er is nog geen geconsolideerde versie.',
        eurlex: 'Openen op EUR-Lex', eurlexOff: 'Laatste officiële versie openen op EUR-Lex', notnl: 'Dit deel staat niet in de Nederlandse versie van het Publicatieblad. De Engelse tekst staat hieronder.',
        notnl2: 'Staat niet in de Nederlandse versie van het Publicatieblad.', defin: 'Definitie in', all: 'hele handeling', checked: 'Teksten gecontroleerd op',
        foot: 'Teksten: Publicatiebureau van de Europese Unie (Cellar), © Europese Unie, hergebruikt volgens Besluit 2011/833/EU.',
        part: 'Onderdeel van', link: 'Link naar dit artikel', notfound: 'Niet gevonden:',
        later: 'Deze versie is van toepassing vanaf {d}. De tekst die nu geldt, kan anders zijn.',
        ontbreekt: 'Het Publicatiebureau heeft deze wijzigingen nog niet in een geconsolideerde tekst verwerkt. Lees ze apart:',
        ins: 'Ingevoegd bij', gew: 'Gewijzigd bij', weg: 'Geschrapt bij', cor: 'Gerectificeerd', corKort: 'gerectificeerd',
        eigen: 'Eigen consolidatie. Deze tekst verwerkt ook {w}, die het Publicatiebureau nog niet in de geconsolideerde versie heeft opgenomen. Dit is geen officiële tekst; controleer bij twijfel het wijzigingsbesluit op EUR-Lex.',
        eigenOff: 'Alleen de officiële geconsolideerde versie (zonder {w})', vanaf: 'toe te passen vanaf', deels: 'deels vanaf', eigenTip: 'Verwerkt door Readable Law; nog niet in de officiële geconsolideerde tekst',
        opdr: 'Wijziging niet automatisch verwerkt', en_: 'en',
        hulpKop: 'Hulp', hulpTitel: 'Zo werkt de leesversie',
        kDefs: 'Definities', kOff: 'Alleen officiële tekst', kHits: 'Alleen artikelen met treffer',
        tDefs: 'Onderstreep begrippen die zijn gedefinieerd; wijs een begrip aan of tik erop voor de definitie', tHits: 'Toon alleen artikelen waarin het zoekwoord staat',
        treffer: 'treffer', treffers: 'treffers', artikel1: 'artikel', artikelen: 'artikelen', van: 'van', balk: 'Weergave en filters',
        begr: 'Begrippen', verw: 'Verwezen vanuit', verwUitleg: 'Plaatsen waar de tekst met een link naar dit artikel verwijst. Verwijzingen binnen hetzelfde artikel tellen niet mee. Een verwijzing die niet als link is herkend, staat er niet bij.', hierH: 'In deze handeling', hierR: 'In deze regeling', defHier: 'Definitie in', zoek: 'Zoeken of artikel…', alle: 'Alle wetgeving', geen: 'Geen treffers',
        toel: 'Toelichting', toelUitleg: 'Nieuwste eerst. De koppeling is automatisch gemaakt: bij de oorspronkelijke regeling op artikelnummer, bij een wijziging via het onderdeel van de wijzigingswet dat dit artikel wijzigt. De toelichting bij een wijziging gaat over die wijziging, niet over het hele artikel. Artikelnummers in een memorie van toelichting volgen het wetsvoorstel.',
        toelGeen: 'Geen toelichting per artikel gevonden. De toelichting staat in het document als geheel.', toelLees: 'Lees op officielebekendmakingen.nl', toelFout: 'De toelichtingen konden niet worden geladen. Laad de pagina opnieuw of probeer het later nog eens.',
        meer: 'Toon alles', minder: 'Toon minder',
        via: { nummer: 'bij dit artikel', onderdeel: 'bij het onderdeel van de wijziging', artikel: 'bij het wijzigingsartikel', vermeld: 'noemt dit artikel', regeling: 'over de wijziging van deze regeling', doc: 'document' } }
};
const s = k => S[UI][k];
let CITE = null;   // citeervenster, gemaakt na de definitiepopup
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

// ---------- verwijzingen ----------
// Ingevoegde EU-artikelen: 5a heet in de Nederlandse tekst 5 bis, 86t heet 86 unvicies (zoals op de eIDAS-pagina, tocnav.js)
const LAT_NL = ['bis', 'ter', 'quater', 'quinquies', 'sexies', 'septies', 'octies', 'nonies', 'decies', 'undecies', 'duodecies', 'terdecies', 'quaterdecies',
  'quindecies', 'sexdecies', 'septdecies', 'octodecies', 'novodecies', 'vicies', 'unvicies', 'duovicies', 'tervicies', 'quatervicies'];
const LAT_KORT = { quater: 'qua', quinquies: 'qui', sexies: 'sex', septies: 'sep', octies: 'oct', nonies: 'non', decies: 'dec', undecies: 'und', duodecies: 'duo',
  terdecies: 'terd', quaterdecies: 'quad', quindecies: 'quid', sexdecies: 'sexd', septdecies: 'sepd', octodecies: 'octd', novodecies: 'novd', vicies: 'vic',
  unvicies: 'unv', duovicies: 'duov', tervicies: 'terv', quatervicies: 'quav' };
const ROMEINS = Object.fromEntries(LAT_NL.map((w, i) => [w, String.fromCharCode(97 + i)]));
const LAT_RE = [...LAT_NL].sort((a, b) => b.length - a.length).join('|');   // langste eerst: terdecies voor ter
// het artikelnummer zoals de tekst in taal t het schrijft; Nederlandse wetten (bwb) en bijlagen houden hun eigen nummer
function numT(u, t, h) {
  const n = String((u && u.num) || '');
  if (t !== 'nl' || !u || u.annex || (h || HUIDIG || {}).bwb) return n;
  const m = /^(\d+)([a-w])$/.exec(n);
  return m ? `${m[1]} ${LAT_NL[m[2].charCodeAt(0) - 97]}` : n;
}
const numKort = x => x.replace(/ ([a-z]+)$/, (m, w) => ' ' + (LAT_KORT[w] || w));
// "5 bis" en "45 terdecies" in het zoekveld als 5a en 45l
const latNaarLetter = v => v.replace(new RegExp(`(\\d+)\\s+(${LAT_RE})\\b`, 'gi'), (m, n, w) => n + ROMEINS[w.toLowerCase()]);
// De links in de tekst zijn bij het bouwen bepaald (bouw/links.py): x = [[begin, eind, doel], ...], plaatsen in de tekst t.
// Ze gaan als paar tekens (LB, LE) mee door fmt, zodat escapen en voetnoten ze niet raken; metLinks maakt er de links van.
// De gedefinieerde begrippen net zo (bouw/definities.py): m = [[begin, eind, plaats in h.begrippen], ...], tekens TB en TE.
const LB = '\uE020', LE = '\uE021', TB = '\uE022', TE = '\uE023';
function merk(t, x, m) {
  let uit = '', i = 0;
  [...x.map(([b, e]) => [b, e, LB, LE]), ...m.map(([b, e]) => [b, e, TB, TE])].sort((a, b) => a[0] - b[0]).forEach(([b, e, open, dicht]) => { uit += t.slice(i, b) + open + t.slice(b, e) + dicht; i = e; });
  return uit + t.slice(i);
}
const aLink = (doel, tekst) => /^https:/.test(doel) ? `<a class="xr ext" href="${esc(doel)}" target="_blank" rel="noopener">${tekst}</a>` : `<a class="xr" href="${esc(doel)}">${tekst}</a>`;
function metLinks(html, x) {
  let i = 0;
  return html.replace(new RegExp(`${LB}([^${LE}]*)${LE}`, 'g'), (m, tekst) => aLink(x[i++][2], tekst));
}

// afbeeldingen: in de tekst staat \uE010naam\uE011 (omzetten.py); het bestand staat in img/ naast de pagina
const AFB = /\s*\uE010([0-9a-f]{16}\.(?:jpg|png|gif))(?:@(\d+))?\uE011\s*/g;
const afb = (html, taal) => html.replace(AFB, (m, n, b) => `<a class="afb" href="img/${n}" target="_blank" rel="noopener"><img src="img/${n}" loading="lazy"${b ? ` style="width:${b}px"` : ''} alt="${taal === 'nl' ? 'Afbeelding uit het Publicatieblad' : 'Image from the Official Journal'}"></a>`);
// tekst met <ins>, <del> en <b> uit de bouwstraat: alleen die tags blijven staan, de rest wordt ge-escaped
function veilig(html) {
  return String(html || '').replace(/\s*\{fn:[^}]*\}/g, '').split(/(<\/?(?:ins|del|b)>)/).map((x, i) => i % 2 ? x : esc(x.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'))).join('').replace(/\s*\{noot:(\d+)\}/g, '<sup class="noot">$1</sup>').replace(AFB, ' ');
}
// opts.gezien: begrippen die in dit lid al zijn onderstreept; alleen de eerste keer krijgt een streep (besluit 19 december 2026)
// opts.x en opts.m: de links en de begrippen in deze tekst (zie merk)
function fmt(t, h, taal, opts) {
  const x = (opts && opts.x) || [], m = (opts && opts.m) || [];
  let html = esc((x.length || m.length ? merk(String(t || ''), x, m) : String(t || '')).replace(/\s*\{fn:[^}]*\}/g, '')).replace(/[^\S\n]*\{noot:(\d+)\}/g, '<sup class="noot">$1</sup>');   // een regeleinde vóór een noot blijft (noten onder een tabel)
  const gezien = (opts && opts.gezien) || new Set();
  let i = 0;
  if (m.length) html = html.replace(new RegExp(`${TB}([^${TE}]*)${TE}`, 'g'), (heel, tekst) => {
    const nr = m[i++][2];
    if (gezien.has(nr)) return tekst;
    gezien.add(nr);
    return `<span class="term" data-h="${h.id}" data-t="${taal}" data-i="${nr}" tabindex="0">${tekst}</span>`;
  });
  html = afb(html, taal);
  if (h.bwb) return html.replace(/([^]*)([^]*)/g, (m, doel, tekst) =>
    doel.startsWith('#') ? `<a class="xr" href="${doel}">${tekst}</a>` : `<a class="xr ext" href="${doel}" target="_blank" rel="noopener">${tekst}</a>`);
  return metLinks(html, x);
}

// gegevenstabel uit de bron (omzetten.py, veld "tabel"): de eerste rij als kop; lege cellen blijven leeg
function tabelHtml(rijen, spans, d, m, h, taal) {
  // geen links in een tabel: in een concordantietabel gaat de linkerkolom over een andere handeling
  const cel = (c, tag, sp) => `<${tag}${sp && sp[0] > 1 ? ` colspan="${sp[0]}"` : ''}${sp && sp[1] > 1 ? ` rowspan="${sp[1]}"` : ''}>${fmt(c, h, taal).replace(/\n/g, '<br>')}</${tag}>`;
  const rij = (r, i, tag) => `<tr>${r.map((c, j) => cel(c, tag, spans && spans[i] && spans[i][j])).join('')}</tr>`;
  // aantal kolommen (met colspan meegeteld), voor de verdeling op de telefoon (lezer.css)
  const k = Math.max(1, ...rijen.map((r, i) => r.reduce((n, c, j) => n + ((spans && spans[i] && spans[i][j] && spans[i][j][0]) || 1), 0)));
  return `<div class="tbl d${d}${m}"><table style="--k:${k}">${rijen.length ? `<thead>${rij(rijen[0], 0, 'th')}</thead>` : ''}<tbody>${rijen.slice(1).map((r, i) => rij(r, i + 1, 'td')).join('')}</tbody></table></div>`;
}
// ---------- tekst van een eenheid ----------
const STREEP = /^[—–−•-]$/;   // een opsommingsteken is geen nummer: zonder haakjes, zoals in de bron en op de eIDAS-pagina
function parHtml(p, u, h, taal) {
  if (p.k === 'x') return WIJZ ? `<div class="par weg"><span class="pn">${esc(p.was || '')}</span><div><p class="gone">${veilig(String(p.gone || '').replace(/^\s*(?:<b>)?\s*\(?[0-9a-z]{1,4}[.)]\s*(?:<\/b>)?\s*/i, ''))}</p><p class="door">${esc(S[taal === 'nl' ? 'nl' : 'en'].weg)} ${esc(p.door)}</p></div></div>` : '';
  const def = p.k === 'd';
  const id = p.n ? (def ? `${u.id}${p.lid ? `-${p.lid}` : ''}-def-${p.n}` : `${u.id}-${p.n}`) : '';
  const nr = p.n ? (def && !h.bwb ? `(${esc(p.n)})` : `${esc(p.n)}.`) : '';
  let binnen = ''; const gezien = new Set();
  p.b.forEach(blok => blok.forEach(sg => {
    const d = Math.min(sg.d || 0, 3);
    const m = MARK && sg.s ? ` m-${sg.s}` : '';
    if (sg.tabel && !(WIJZ && sg.hd)) { binnen += tabelHtml(sg.tabel, sg.spans, d, m, h, taal); return; }
    const inhoud = WIJZ && sg.hd ? veilig(sg.hd) : fmt(sg.t, h, taal, { gezien, x: sg.x, m: sg.m });
    // label: (a), (1), (iv); een meerdelig nummer (6.7.3) als 6.7.3. in een bredere kolom
    // een woord of code (sg.w, zie woord_als_label in naar_lezer.py) zoals in de bron, en "(b bis)" en "(xiv)": zo breed als nodig; van drie
    // tekens passen alleen iii, vii en xii in de kolom van 2em. Met een echte spatie, anders plakt het label bij kopiëren aan de tekst
    const breed = sg.l && (sg.w || sg.l.length > 2 && !/^(iii|vii|xii)$/.test(sg.l));
    const lb = !sg.l ? '' : /^\d+(\.\d+)+$/.test(sg.l) || (sg.kop && /^\d+$/.test(sg.l)) ? `<span class="lb lang">${esc(sg.l)}.</span>` : breed ? `<span class="lb breed">${esc(sg.w ? sg.l : `(${sg.l})`)}</span> ` : `<span class="lb">${esc(STREEP.test(sg.l) ? sg.l : `(${sg.l})`)}</span>`;
    const kid = sg.kop && KOPT && KOPT.u === u.id && KOPT.taal === taal ? ` id="${h.id}/${u.id}-kop${KOPT.n++}"` : '';
    binnen += `<p class="d${d}${m}${sg.kop ? ' kop' : ''}"${kid}${m && sg.door ? ` title="${esc((sg.s === 'I' ? S[UI].ins : S[UI].gew) + ' ' + sg.door)}"` : m && sg.s === 'C' ? ` title="${esc(S[UI].cor)}"` : ''}>${lb}${inhoud}</p>`;
  }));
  const ci = (u[taal] || []).indexOf(p);
  const knop = ci < 0 ? '' : RL.citeKnop(`data-ch="${h.id}" data-cu="${u.id}" data-ct="${taal}" data-ci="${ci}"`, CW[UI].knop);
  return `<div class="par${def ? ' d' : ''}"${id && taal === TEKST1() ? ` id="${h.id}/${id}"` : ''}><span class="pn">${nr}${knop}</span><div>${binnen}</div></div>`;
}
// de korte naam in de taal van de interface; in een Nederlandse citatie altijd de Nederlandse (AVG, niet GDPR; kort_nl in bouw/wetten)
const kortVan = (h, t) => ((t || UI) === 'nl' && h.kort_nl) || h.kort;
const TEKST1 = () => (TEKST === 'nl' ? 'nl' : 'en');   // de taal die de ankers draagt
// tussenkoppen in een bijlage krijgen een anker (u.id-kop0, -kop1, ...) in de taal die de inhoudsopgave toont; zie tussenkoppen()
let KOPT = null;
const kopTaal = u => (TEKST === 'nl' && u.nl && u.nl.length ? 'nl' : 'en');
function kolom(u, h, taal) {
  const ps = u[taal];
  if (!ps || !ps.length) return `<div class="mist" lang="${taal}">${esc(taal === 'nl' ? S.nl.notnl2 : 'Not in the English version.')}</div>`;
  return ps.map(p => parHtml(p, u, h, taal)).join('');
}
// "Ingevoegd bij 2019/1151" of "Gewijzigd bij 2019/1151, 2019/2121"
function herkomst(u, t) {
  t = t || UI;
  if (!MARK || !u.st || u.st === 'B') return '';
  const door = new Set();
  [...(u.en || []), ...(u.nl || [])].forEach(p => (p.b || []).forEach(bl => bl.forEach(sg => { if (sg.door) door.add(sg.door); })));
  const cor = [...(u.en || []), ...(u.nl || [])].some(p => (p.b || []).some(bl => bl.some(sg => sg.s === 'C')));
  const corPill = cor ? `<span class="pill C">${esc(S[t].cor)}</span>` : '';
  if (!door.size) return corPill;
  const lijst = [...door].sort().map(d => { const doel = W.handelingen.find(x => x.kort === d); return doel ? `<a href="#${doel.id}">${esc(d)}</a>` : esc(d); }).join(', ');
  const h = HUIDIG || {}, eig = [...door].filter(d => (h.eigen || []).some(e => e.kort === d));
  const datum_ = eig.length ? eig.map(d => eigenDatum(h, d, u)).filter(Boolean)[0] : '';
  return `<span class="pill ${u.st === 'I' ? 'I' : 'R'}${eig.length ? ' eigen' : ''}"${eig.length ? ` title="${esc(S[UI].eigenTip)}"` : ''}>${esc(u.st === 'I' ? S[t].ins : S[t].gew)} ${lijst}${datum_ ? ' · ' + esc(datum_) : ''}</span>${corPill ? ' ' + corPill : ''}`;
}
function opdrHtml(u, t) {
  const l = u.opdr && !OFF ? (u.opdr[t] || u.opdr.en || []) : [];
  return l.map(o => `<div class="opdr"><b>${esc(S[UI].opdr)} (${esc(o.door)})</b> ${esc(o.t)}</div>`).join('');
}
function eenheidHtml(u, h) {
  u = zichtbaar(u); if (!u) return '';
  if (u.weg) {
    if (!WIJZ) return '';
    const lt0 = TEKST === 'nl' ? 'nl' : 'en';
    return `<article class="u weg" id="${h.id}/${u.id}" lang="${lt0}"><div class="ah"><div class="anum"><span>${S[lt0].art} ${esc(numT(u, lt0, h))}</span><span class="pill B">${esc(S[UI].weg)} ${esc((u.door || []).join(', '))}</span></div><h3 class="at">${esc(L(u.titel, lt0))}</h3></div></article>`;
  }
  const ub = IN_INGANG[h.id] && IN_INGANG[h.id].has(u.id);
  KOPT = u.annex ? { u: u.id, taal: kopTaal(u), n: 0 } : null;
  if (TEKST === 'both') return eenheidDuo(u, h, ub);
  const lt = TEKST === 'nl' ? 'nl' : 'en';   // label in de taal van de tekst
  const lab = t => u.tekst ? S[t].tekst : `${u.annex ? S[t].annex : S[t].art} ${esc(numT(u, t, h))}`;
  const label = lab(lt);
  const tTaal = TEKST === 'nl' && u.nl.length ? 'nl' : 'en';
  const titel = esc(zin(L(u.titel, tTaal)));
  let body;
  if (TEKST === 'nl' && !u.nl.length) body = `<div class="mist" lang="nl">${esc(S.nl.notnl)}</div><div class="txt" lang="en">${kolom(u, h, 'en')}</div>`;
  else body = `<div class="txt" lang="${TEKST}">${kolom(u, h, TEKST)}</div>`;
  return `<article class="u${ub ? ' ub' : ''}${u.vervallen ? ' verv' : ''}" id="${h.id}/${u.id}" data-st="${u.st || 'B'}"><div class="ah"><div class="anum" lang="${lt}"><a class="self" href="#${h.id}/${u.id}" title="${esc(s('link'))}">${label}</a>${herkomst(u, lt)}</div><div class="abtns">${owKnop(u, h)}${uhKnop(u, h)}${esKnop(u, h)}${u.tl ? `<button type="button" class="abtn tlk" data-k="${h.id}/${u.id}" aria-expanded="false">${esc(S[UI].toel)} <b>${u.tl}</b></button>` : ''}</div>${titel ? `<h3 class="at" lang="${tTaal}">${titel}</h3>` : ''}</div>${opdrHtml(u, lt)}${body}</article>`;
}
// EN+NL: twee gelijke kolommen in rijen, zodat elk lid in beide talen op dezelfde hoogte begint (zoals op de eIDAS-pagina)
function eenheidDuo(u, h, ub) {
  const kop = t => `<div class="anum" lang="${t}"><a class="self" href="#${h.id}/${u.id}" title="${esc(S[t].link)}">${u.tekst ? S[t].tekst : (u.annex ? S[t].annex : S[t].art) + ' ' + esc(numT(u, t, h))}</a>${herkomst(u, t)}</div>`;
  const tit = t => { const x = zin(t === 'en' ? L(u.titel, 'en') : (u.titel.nl || '')); return x ? `<h3 class="at" lang="${t}">${esc(x)}</h3>` : '<div></div>'; };
  const zicht = ps => (ps || []).filter(p => p.k !== 'x' || WIJZ);
  const en = zicht(u.en), nl = zicht(u.nl);
  let rijen = '';
  for (let i = 0; i < Math.max(en.length, nl.length); i++) {
    const r = en[i] ? parHtml(en[i], u, h, 'en') : '';
    const l = nl[i] ? parHtml(nl[i], u, h, 'nl') : (i === 0 && !nl.length ? `<div class="mist" lang="nl">${esc(S.nl.notnl2)}</div>` : '');
    rijen += `<div class="pr"><div class="txt" lang="en">${r}</div><div class="txt" lang="nl">${l}</div></div>`;
  }
  return `<article class="u duo${ub ? ' ub' : ''}${u.vervallen ? ' verv' : ''}" id="${h.id}/${u.id}" data-st="${u.st || 'B'}"><div class="pr kopr">${kop('en')}<div class="nlk">${kop('nl')}<div class="abtns">${owKnop(u, h)}${uhKnop(u, h)}${esKnop(u, h)}</div></div></div><div class="pr titr">${tit('en')}${tit('nl')}</div>${opdrHtml(u, UI)}${rijen}</article>`;
}

// ---------- indeling ----------
// Platte lijst koppen (deel, titel, hoofdstuk, afdeling) met niveau; NL-labels op volgorde gekoppeld.
function indeling(h) {
  const en = h.indeling.en || [], nl = h.indeling.nl || [];
  const metNl = TEKST === 'nl' && nl.length === en.length;
  return en.map((k, i) => ({ ...k, label: metNl ? nl[i].label : k.label, titel: metNl ? nl[i].titel : k.titel, oud: metNl ? nl[i].oud : k.oud }));
}
// eerste woorden van een artikel zonder opschrift, voor de inhoudsopgave
function voorproef(u, t) {
  const p = (u[t] && u[t].length ? u[t] : u.en || []).find(x => x.b);
  const z = p && p.b[0] && p.b[0][0] ? String(p.b[0][0].t).replace(/\uE000[^\uE001]*\uE001([^\uE002]*)\uE002/g, '$1') : '';
  return z.length > 60 ? z.slice(0, 60).replace(/\s\S*$/, '') + '…' : z;
}
// Tussenkoppen van een bijlage voor de inhoudsopgave, in dezelfde volgorde als de ankers in de tekst (parHtml).
// Een los label en de titel erna worden één regel ("Clause 1 · Purpose and scope"); tabeltitels ("Table 3" met
// omschrijving) vallen weg. Niveau naar de soort kop: een soort die al eerder voorkwam krijgt hetzelfde niveau terug,
// een nieuwe soort komt een niveau dieper (zoals PART > SECTION > Clause, of 1. > 1.1.).
const KOP_LABEL = /^[“‘"']?(?:PART|Part|SECTION|Section|CHAPTER|Chapter|TITLE|Title|Clause|DEEL|Deel|AFDELING|Afdeling|HOOFDSTUK|Hoofdstuk|TITEL|Titel|Clausule|Bepaling|ANNEX|Annex|BIJLAGE|BĲLAGE|Bijlage|APPENDIX|Appendix|AANHANGSEL|Aanhangsel)(?:\s+[0-9IVXLC]+[a-z]?\.?)?$/;
const KOP_TABEL = /^(?:Table|Tabel|TABLE|TABEL|Figure|Figuur)\s+[0-9]+[a-z]?\.?$/;
function kopSoort(t) {
  const m = t.match(/^(\d+(?:\.\d+)*)\.?\s/); if (m) return 'n' + m[1].split('.').length;
  if (/^[“‘"']?(PART|DEEL|TITLE|TITEL)\b/i.test(t)) return 'deel';
  if (/^[“‘"']?(SECTION|AFDELING)\b/i.test(t)) return 'afd';
  if (/^[“‘"']?(CHAPTER|HOOFDSTUK)\b/i.test(t)) return 'hst';
  if (/^[“‘"']?(ANNEX|BIJLAGE|BĲLAGE|APPENDIX|AANHANGSEL)\b/i.test(t)) return 'bijl';
  if (/^(Clause|Clausule|Bepaling)\b/.test(t)) return 'clause';
  if (/^[IVXL]+\.\s/.test(t)) return 'rom';
  if (/^[A-Z]\.\s/.test(t)) return 'ABC';
  if (/^[a-z]\.\s/.test(t)) return 'abc';
  if (/^\(\d+\)\s/.test(t)) return 'haak';
  return /[a-zà-ÿ]/.test(t) ? 'gewoon' : 'kapitaal';
}
function tussenkoppen(u, taal) {
  const ps = u[taal] || [], lijst = [];
  let volg = 0;
  ps.forEach(p => {
    if (p.k === 'x' || !p.b) { volg += 2; return; }
    p.b.forEach((blok, bi) => blok.forEach((sg, si) => {
      volg++;
      if (!sg.kop || (sg.tabel && !(WIJZ && sg.hd))) return;
      let t = String(sg.t || '').replace(/\uE000[^\uE001]*\uE001([^\uE002]*)\uE002/g, '$1').replace(/\{fn:[^}]*\}/g, '').replace(/\s+/g, ' ').trim();
      if (sg.l) t = `${sg.l} ${t}`;   // kop als genummerd punt ("2.1 Normative references", zie kop_als_punt in naar_lezer.py)
      else if (p.n && bi === 0 && si === 0) t = `${p.n}. ${t}`;   // een genummerd deel van de bijlage: het nummer staat als lidnummer
      lijst.push({ k: lijst.length, volg, t });
    }));
  });
  const ks = [];
  for (let i = 0; i < lijst.length; i++) {
    const x = lijst[i], vlg = lijst[i + 1], naast = vlg && vlg.volg === x.volg + 1;
    if (KOP_TABEL.test(x.t)) { if (naast) i++; continue; }
    if (!x.t) continue;
    let t = x.t;
    if (KOP_LABEL.test(x.t) && naast && !KOP_LABEL.test(vlg.t)) { t = `${x.t} · ${vlg.t}`; i++; }
    ks.push({ k: x.k, t, soort: kopSoort(t) });
  }
  // genummerde koppen (1., 2.1, 4.2.13) krijgen hun niveau uit de diepte van het nummer, gerekend vanaf het kortste
  // nummer in de bijlage, onder de andere soorten koppen die erboven staan
  const diepte = x => (/^n(\d)$/.exec(x) || [])[1] | 0, minN = Math.min(9, ...ks.map(x => diepte(x.soort) || 9));
  const uit = [], stapel = [];
  ks.forEach(x => {
    const n = diepte(x.soort), soort = n ? 'n' : x.soort, j = stapel.indexOf(soort);
    if (j >= 0) stapel.length = j + 1; else stapel.push(soort);
    const niv = n ? stapel.length + n - minN : stapel.length;
    uit.push({ k: x.k, t: x.t, niv: Math.min(niv, 3) });
  });
  return uit;
}
const topNiveau = ind => ind.length ? Math.min(...ind.map(k => k.niveau)) : 0;

// ---------- weergave ----------
let HUIDIG = null;
// handelingen bovenin: een knop per hoofdtekst; de overige handelingen in een menu als het er meer dan één zijn
const HW = {
  en: { kies: 'choose an act', wet: 'Law', wetten: 'Laws', uitv: 'Implementing acts', wijz: 'Amending acts', zoek: 'Search by number or subject…', geen: 'Nothing found',
        g: { uvo: 'Implementing regulations', ub: 'Implementing decisions', gedel: 'Delegated acts', wijz: 'Amending acts', overig: 'Other acts' } },
  nl: { kies: 'kies een handeling', wet: 'Wet', wetten: 'Wetten', uitv: 'Uitvoeringshandelingen', wijz: 'Wijzigingen', zoek: 'Zoek op nummer of onderwerp…', geen: 'Niets gevonden',
        g: { uvo: 'Uitvoeringsverordeningen', ub: 'Uitvoeringsbesluiten', gedel: 'Gedelegeerde handelingen', wijz: 'Wijzigingen', overig: 'Overige handelingen' } },
};
const GROEPEN = ['uvo', 'ub', 'gedel', 'wijz', 'overig'];
function soortVan(h) {
  const n = (h.naam && h.naam.en) || '';
  if (h.wijzigt) return 'wijz';
  if (/Delegated/i.test(n)) return 'gedel';
  if (/Implementing Regulation/i.test(n)) return 'uvo';
  if (/Implementing Decision/i.test(n)) return 'ub';
  return 'overig';
}
const naarSoort = hs => GROEPEN.map(g => [g, hs.filter(h => soortVan(h) === g)]).filter(([, l]) => l.length);   // [[soort, handelingen], ...]
const overige = () => W.handelingen.filter(h => !h.hoofd);
const onderwerpVan = h => (h.onderwerp && (h.onderwerp[UI] || h.onderwerp.en)) || '';
function tabs() {
  // een groep knoppen (aria-pressed), geen tabbladen: elke knop opent een andere handeling op dezelfde pagina
  const knop = h => `<button type="button" data-h="${h.id}" aria-pressed="${h === HUIDIG}" title="${esc(kortVan(h))}">${esc(kortVan(h))}</button>`;
  const a = document.activeElement, vorige = a && a.closest && a.closest('#acts') ? (a.id === 'hknop' || a.id === 'hmob' ? '#' + a.id : `[data-h="${CSS.escape(a.dataset.h || '')}"]`) : (HK_FOCUS ? '#' + (hKnop() || {}).id : null);
  HK_FOCUS = false;
  const rest = overige(), w = HW[UI];
  let html = W.handelingen.filter(h => h.hoofd).map(knop).join('');
  if (rest.length === 1) html += knop(rest[0]);
  else if (rest.length > 1) {
    const open = rest.includes(HUIDIG);
    const naam = rest.every(h => h.wijzigt) ? w.wijz : w.uitv;
    const lab = open ? `${esc(kortVan(HUIDIG))}<span class="hond"> · ${esc(onderwerpVan(HUIDIG))}</span>` : esc(naam);
    html += `<button type="button" id="hknop"${open ? ' class="op"' : ''} aria-haspopup="true" aria-expanded="${!!HMENU}" title="${esc(naam)}">${lab}<span class="hc">${rest.length}</span><span class="hpijl" aria-hidden="true">▾</span></button>`;
  }
  // telefoon: een knop met de naam van de open handeling en het aantal andere; het menu heeft dan ook de wet zelf (gekozen 19 december 2026)
  const n = W.handelingen.length - 1;
  if (n > 0) html += `<button type="button" id="hmob" aria-haspopup="true" aria-expanded="${!!HMENU}" title="${esc(w.kies)}" aria-label="${esc(`${kortVan(HUIDIG)} +${n}: ${w.kies}`)}"><span class="hmn">${esc(kortVan(HUIDIG))}</span><span class="hc">+${n}</span><span class="hpijl" aria-hidden="true">▾</span></button>`;
  $('#acts').innerHTML = html; $('#acts').classList.toggle('metmenu', n > 0);
  // de knoppen zijn opnieuw getekend: de focus blijft op dezelfde knop
  if (vorige) { const n = $('#acts').querySelector(vorige); if (n) n.focus({ preventScroll: true }); }
}
let HMENU = null, HK_FOCUS = false;
const hKnop = () => ['#hmob', '#hknop'].map(x => $(x)).find(k => k && k.offsetParent) || null;   // de menuknop die nu te zien is
function sluitHmenu() { if (HMENU) { HMENU.remove(); HMENU = null; document.querySelectorAll('#hknop,#hmob').forEach(k => k.setAttribute('aria-expanded', 'false')); } }
function toonHmenu(knop) {
  sluitHmenu();
  const rest = overige(), w = HW[UI], hoofd = knop.id === 'hmob' ? W.handelingen.filter(h => h.hoofd) : [];
  const rij = h => `<a role="menuitem" href="#${esc(h.id)}"${h === HUIDIG ? ' aria-current="true"' : ''} data-z="${esc((h.kort + ' ' + kortVan(h) + ' ' + onderwerpVan(h) + ' ' + (h.titel && h.titel[UI] || '')).toLowerCase())}"><b>${esc(kortVan(h))}</b><span>${esc(onderwerpVan(h))}</span></a>`;
  const groepen = naarSoort(rest);
  const kop = groepen.length > 1 || rest.length > 6 || hoofd.length;
  HMENU = document.createElement('div'); HMENU.className = 'hmenu'; HMENU.setAttribute('role', 'menu');
  HMENU.innerHTML = (rest.length > 10 ? `<input class="hzk" type="search" placeholder="${esc(w.zoek)}" aria-label="${esc(w.zoek)}">` : '')
    + (hoofd.length ? `<div class="hgr hhoofd"><div class="hgk">${esc(hoofd.length > 1 ? w.wetten : w.wet)}</div>${hoofd.map(rij).join('')}</div>` : '')
    + groepen.map(([g, l]) => `<div class="hgr">${kop ? `<div class="hgk">${esc(w.g[g])} (${l.length})</div>` : ''}${l.map(rij).join('')}</div>`).join('')
    + `<p class="hgeen" hidden>${esc(w.geen)}</p>`;
  document.body.appendChild(HMENU);
  const r = knop.getBoundingClientRect(), br = document.documentElement.clientWidth;
  HMENU.style.left = Math.max(8, Math.min(r.left, br - HMENU.offsetWidth - 8)) + 'px';
  HMENU.style.top = (r.bottom + 6) + 'px';
  HMENU.style.maxHeight = (window.innerHeight - r.bottom - 18) + 'px';
  knop.setAttribute('aria-expanded', 'true');
  const hier = HMENU.querySelector('[aria-current]'); if (hier) hier.scrollIntoView({ block: 'nearest' });
  const zk = HMENU.querySelector('.hzk');
  if (zk) {
    if (window.innerWidth > 720) zk.focus();
    zk.addEventListener('input', () => {
      const q = zk.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      let n = 0;
      HMENU.querySelectorAll('a').forEach(a => { const ok = q.every(x => a.dataset.z.includes(x)); a.hidden = !ok; if (ok) n++; });
      HMENU.querySelectorAll('.hgr').forEach(g => { g.hidden = !g.querySelector('a:not([hidden])'); });
      HMENU.querySelector('.hgeen').hidden = n > 0;
    });
    zk.addEventListener('keydown', e => { if (e.key === 'Enter') { const a = HMENU.querySelector('a:not([hidden])'); if (a) { a.click(); } } });
  }
  // met het toetsenbord geopend en zonder zoekveld in beeld: de focus naar de open handeling of de eerste
  if (RL.toets && !(zk && document.activeElement === zk)) { const a = HMENU.querySelector('a[aria-current]') || HMENU.querySelector('a'); if (a) a.focus({ preventScroll: true }); }
}
window.addEventListener('resize', sluitHmenu);
document.addEventListener('keydown', e => {
  if (HMENU && RL.menuToetsen(e, HMENU, hKnop(), sluitHmenu)) return;
  if (e.key === 'Escape' && HMENU) { sluitHmenu(); const k = hKnop(); if (k) k.focus(); }
});
// koppen in hoofdletters ("GENERAL PROVISIONS", "CHAPTER II") als zin, zoals op de eIDAS-pagina
function zin(t) {
  t = String(t || ''); if (/[a-zà-ÿ]/.test(t) || !/[A-ZÀ-Ý]{2}/.test(t)) return t;
  const z = t.replace(/[A-ZÀ-Ý]+/g, w => w.length === 1 || /^[IVXLC]+$/.test(w) ? w : w.toLowerCase());   // losse letters en Romeinse cijfers blijven staan
  return z.charAt(0).toUpperCase() + z.slice(1);
}
function kopLabel(l) { return String(l || '').replace(/^([A-ZÀ-Ý])([A-ZÀ-Ý]+)\b/, (m, a, b) => a + b.toLowerCase()); }
const CHEV = '<svg class="chev" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="m2 3.5 3 3 3-3"/></svg>';
function toc(h) {
  const ind = indeling(h), t = TEKST === 'nl' ? 'nl' : 'en', top = topNiveau(ind);
  const per = {}; h.eenheden.forEach(u => { const z = zichtbaar(u); if (z) per[u.id] = z; });
  const mark = MARK && h.gewijzigd;
  const lnk = u => { const sb = subs(u); return lnk1(u, !!sb) + sb; };
  const subs = u => {
    if (!u.annex) return '';
    const kt = t === 'nl' && u.nl && u.nl.length ? 'nl' : 'en', ks = tussenkoppen(u, kt);
    if (ks.length < 2) return '';
    const zk = x => x.split(' · ').map(d => d.replace(/^((?:\d+\.)+\s+|[IVXL]+\.\s+|[A-Z]\.\s+)?(.*)$/, (m, nr, r) => (nr || '') + zin(r).replace(/^([“‘"']?)(\p{Ll})/u, (x, q, l) => q + l.toUpperCase()))).join(' · ');   // "1. GEOSPATIAL" als "1. Geospatial"
    return `<div class="uks">${ks.map(x => { const z = zk(x.t); return `<a class="uk n${x.niv}" href="#${h.id}/${u.id}-kop${x.k}" title="${esc(z)}"><span class="t">${esc(z)}</span></a>`; }).join('')}</div>`;
  };
  // een bijlage zonder titel maar met tussenkoppen (kaal): voluit "Bijlage", zonder voorproef (dat zou de eerste kop zijn)
  const lnk1 = (u, kaal) => `<a class="ua${u.annex ? ' bijl' : ''}${IN_INGANG[h.id] && IN_INGANG[h.id].has(u.id) ? ' ub' : ''}${u.vervallen ? ' verv' : ''}" href="#${h.id}/${u.id}"><span class="dot${mark && /^[IRC]$/.test(u.st || '') ? ' ' + u.st : ''}"></span><span class="n">${u.annex ? esc(kaal && !L(u.titel, t) ? (s('annex') + ' ' + u.num).trim() : s('annex').slice(0, 3) + '. ' + u.num) : numT(u, t, h) === String(u.num) ? esc(u.num) : `<span title="${esc(numT(u, t, h))}">${esc(numKort(numT(u, t, h)))}</span>`}</span><span class="t${L(u.titel, t) || kaal ? '' : ' voorproef'}">${esc(zin(L(u.titel, t)) || (kaal ? '' : voorproef(u, t)))}</span></a>`;
  const kop = (cls, tgt, ids) => {
    const us = ids.map(id => per[id]).filter(u => u && !u.weg);
    const nI = us.filter(u => u.st === 'I').length, nR = us.filter(u => u.st === 'R').length, nC = us.filter(u => u.st === 'C').length;
    // het getal met een label: de kleur alleen zegt niet welke soort wijziging het is (WCAG 1.4.1)
    const tl = (n, k) => { const w = { I: ['inserted', 'ingevoegd'], R: ['amended', 'gewijzigd'], C: ['corrected', 'gerectificeerd'] }[k][UI === 'nl' ? 1 : 0]; return `<i class="${k}" title="${n} ${w}" aria-label="${n} ${w}">${n}</i>`; };
    const tgm = mark && (nI || nR || nC) ? `<span class="tgm">${nI ? tl(nI, 'I') : ''}${nR ? tl(nR, 'R') : ''}${nC ? tl(nC, 'C') : ''}</span>` : '';
    return `<div class="tg ${cls} closed"><button type="button" class="tgh">${CHEV}<span class="tgt">${tgt}</span>${tgm}<span class="tgc" title="${us.length} ${us.length === 1 ? s('artikel1') : s('artikelen')}">${us.length}</span></button><div class="tgb">`;
  };
  let out = `<div class="toctools" lang="${UI}">${mark ? `<span class="tleg">${h.eenheden.some(u => u.st === 'I') ? `<span><i class="I"></i>${esc(UI === 'nl' ? 'ingevoegd' : 'inserted')}</span>` : ''}${h.eenheden.some(u => u.st === 'R') ? `<span><i class="R"></i>${esc(UI === 'nl' ? 'gewijzigd' : 'amended')}</span>` : ''}${h.eenheden.some(u => u.st === 'C') ? `<span><i class="C"></i>${esc(S[UI].corKort)}</span>` : ''}</span>` : ''}<button type="button" data-tt="dicht">${esc(UI === 'nl' ? 'Alles dicht' : 'Collapse all')}</button><button type="button" data-tt="open">${esc(UI === 'nl' ? 'Alles open' : 'Expand all')}</button></div>`;
  out += `<a class="top" href="#${h.id}">${esc(h.overwegingen.length ? s('top') : L(h.naam, t))}</a>`;
  const stapel = [], gehad = new Set();
  ind.forEach(k => {
    while (stapel.length && stapel[stapel.length - 1] >= k.niveau) { out += '</div></div>'; stapel.pop(); }
    const tgt = k.niveau === top
      ? (() => { const nr = String(k.label || '').replace(/^\S+\s+/, ''); return `${nr && nr !== k.label ? `<b>${esc(nr)}</b>` : ''}${esc(zin(kopTitel(k)) || kopLabel(k.label))}`; })()
      : `${esc(kopLabel(k.label))}${k.titel ? ' · ' + esc(zin(kopTitel(k))) : ''}`;
    out += kop(k.niveau === top ? 'ch' : 'sec', tgt, k.items && k.items.length ? k.items : k.direct);
    stapel.push(k.niveau);
    k.direct.forEach(id => { if (per[id] && !gehad.has(id)) { out += lnk(per[id]); gehad.add(id); } });
  });
  while (stapel.length) { out += '</div></div>'; stapel.pop(); }
  const rest = h.eenheden.filter(u => !gehad.has(u.id) && !u.weg && per[u.id]).map(u => per[u.id]);
  if (rest.length) out += ind.length ? kop('ch', esc(t === 'nl' ? 'Bijlagen en overig' : 'Annexes and other'), rest.map(u => u.id)) + rest.map(lnk).join('') + '</div></div>' : rest.map(lnk).join('');
  const nav = $('#toc'); nav.innerHTML = out; nav.lang = t;
  TOC_AUTO = new Set(); TOC_DICHT = new Set();
  // nummerkolom op maat van het langste artikelnummer (monoletter: 0,6 em per teken); bijlagen schuiven zelf op
  const lang = Math.max(2, ...h.eenheden.filter(u => !u.annex).map(u => (u.annex ? String(u.num) : numKort(numT(u, t, h))).length));
  nav.style.setProperty('--tocn', `${Math.ceil(lang * 0.6 * 11.5) + 4}px`);
}
// het artikel in beeld in de inhoudsopgave, zoals op de eIDAS-pagina (tocnav.js): de groepen eromheen gaan open, groepen
// die eerder vanzelf opengingen weer dicht; wat de lezer zelf openklikt blijft open, en een groep rond het artikel die de
// lezer dichtklikt blijft dicht tot hij een ander deel leest
let TOC_AUTO = new Set(), TOC_DICHT = new Set(), TOC_ID = null;
function tocActief(id) {
  const nav = $('#toc'); if (!nav) return;
  const a = nav.querySelector(`a.ua[href="#${CSS.escape(id)}"]`); if (!a) return;
  TOC_ID = id;
  nav.querySelectorAll('a.ua.on').forEach(x => x.classList.remove('on'));
  nav.querySelectorAll('.tg.has-on').forEach(g => g.classList.remove('has-on'));
  a.classList.add('on');
  const rond = new Set(); for (let g = a.closest('.tg'); g; g = g.parentElement.closest('.tg')) rond.add(g);
  TOC_AUTO.forEach(g => { if (!rond.has(g)) { g.classList.add('closed'); TOC_AUTO.delete(g); } });
  TOC_DICHT.forEach(g => { if (!rond.has(g)) TOC_DICHT.delete(g); });
  rond.forEach(g => { g.classList.add('has-on'); if (g.classList.contains('closed') && !TOC_DICHT.has(g)) { g.classList.remove('closed'); TOC_AUTO.add(g); } });
  if (!nav.offsetParent && getComputedStyle(nav).visibility === 'hidden') return;
  if (a.offsetTop < nav.scrollTop + 40 || a.offsetTop > nav.scrollTop + nav.clientHeight - 40) nav.scrollTop = a.offsetTop - nav.clientHeight / 3;
}
// meelopen: het artikel dat bovenin het beeld staat (onder de vaste balken) wordt het actieve
let TOC_SPY = null;
function tocVolgen() {
  if (TOC_SPY) TOC_SPY.disconnect();
  if (!('IntersectionObserver' in window)) return;
  const f = $('#filterbar'), boven = Math.round(f && f.offsetParent ? Math.max(RL.barOnder(), f.getBoundingClientRect().bottom) : RL.barOnder());
  TOC_SPY = new IntersectionObserver(ents => {
    const in_ = ents.filter(e => e.isIntersecting);
    if (in_.length) tocActief(in_[in_.length - 1].target.id);
  }, { rootMargin: `-${boven + 8}px 0px -70% 0px` });
  document.querySelectorAll('#main article.u').forEach(x => TOC_SPY.observe(x));
}
function ingangHtml(h) {
  if (!W.ingangen.length) return '';
  return W.ingangen.map(ing => {
    const items = ing.delen.map(d => {
      const a = ACTS[d.h]; if (!a) return '';
      const u1 = a.eenheden.find(u => u.id === d.van), u2 = a.eenheden.find(u => u.id === d.tot);
      const bereik = d.van ? `${s('art')} ${u1 ? numT(u1, UI, a) : ''}–${u2 ? numT(u2, UI, a) : ''}` : s('all');
      return `<li><a href="#${a.id}/${d.van || ''}"><b>${esc(kortVan(a))}</b>${esc(bereik)}</a></li>`;
    }).join('');
    return `<section class="ingang"><div><h2>${esc(L(ing.titel, UI))}</h2><p>${esc(L(ing.uitleg, UI))}</p><ul>${items}</ul></div></section>`;
  }).join('');
}
function kopHtml(h) {
  const t = TEKST === 'nl' ? 'nl' : 'en';
  const cons = h.tekst && h.tekst.includes('-');
  const bron = cons ? `${s('cons')} ${datum(h.tekst.split('-')[1], UI)} (CELEX ${esc(h.tekst)}).` : `${s('oj')} (CELEX ${esc(h.celex)}). ${s('nocons')}`;
  // de link opent de versie die de pagina noemt; bij een eigen consolidatie is dat de laatste officiële (test_browser.py)
  const eur = `https://eur-lex.europa.eu/legal-content/${UI === 'nl' ? 'NL' : 'EN'}/TXT/?uri=CELEX:${cons ? h.tekst : h.celex}`;
  const eurNaam = s(h.eigen && h.eigen.length ? 'eurlexOff' : 'eurlex');
  const bronTekst = h.bron ? `${esc(L(h.bron, UI))} <a href="${h.link}" target="_blank" rel="noopener">${UI === 'nl' ? 'Openen op wetten.overheid.nl' : 'Open on wetten.overheid.nl'}</a>`
                           : `${bron} <a href="${eur}" target="_blank" rel="noopener">${esc(eurNaam)}</a>`;
  return `<header class="hkop" id="${h.id}/top"><div class="soort"><span class="tag">${esc(h.label || 'EU')}</span><span>${esc(kortVan(h))}</span></div>
<h1 lang="${t}">${esc(L(h.naam, t))} <span style="font-weight:400;color:var(--muted)">${esc(L(h.datum, t))}</span></h1>
<p class="ond" lang="${t}">${esc(L(h.titel, t))}</p>
<div class="bron">${bronTekst}</div>${laterHtml(h)}${eigenHtml(h)}${ontbreektHtml(h)}${sbarHtml(h)}</header>${balkHtml(h)}`;
}
// ---------- verbonden wetten: verwijzingen van en naar deze wet (site/verbanden.json, bouw/verwijzingen.py) ----------
const VW = {
  en: { knop: 'Connected laws', titel: 'Connected laws', uit: 'refers to', in: 'cited by', geen: 'No references to or from other laws on this site.',
        uitleg: 'References between the main text of this law and the main texts of the other laws on this site. Click a law for the articles.',
        wet: '(whole act)', fout: 'Could not load the references.', alle: 'All references between the laws' },
  nl: { knop: 'Verbonden wetten', titel: 'Verbonden wetten', uit: 'verwijst naar', in: 'genoemd door', geen: 'Geen verwijzingen van of naar andere wetten op deze site.',
        uitleg: 'Verwijzingen tussen de hoofdtekst van deze wet en de hoofdteksten van de andere wetten op deze site. Klik op een wet voor de artikelen.',
        wet: '(hele wet)', fout: 'De verwijzingen konden niet worden geladen.', alle: 'Alle verwijzingen tussen de wetten' },
};
const openbaar = () => !(RL.SITE.alle && RL.SITE.alle.href !== '../');   // niet in de werkset
const hierMap = () => ((RL.SITE.leesversies || []).find(l => l.hier) || {}).map;
let VBD = null;
function laadVerbanden() { return VBD || (VBD = fetch('../verbanden.json').then(r => { if (!r.ok) throw 0; return r.json(); })); }
const KLV = { groen: '--ins', paars: '--cor', rood: '--red', oranje: '--rep', blauw: '--act', geel: '--rec' };
function vwLijst(rs, kant, wetten, v) {
  // kant 'uit': deze wet verwijst; 'in': deze wet wordt genoemd. Per andere wet, dan per verwijzend artikel.
  const per = new Map();
  rs.forEach(r => { const m = kant === 'uit' ? r.naar : r.van; if (!per.has(m)) per.set(m, []); per.get(m).push(r); });
  const lb = id => id.replace(/^art-/, UI === 'nl' ? 'art. ' : 'Art. ').replace(/^annex-?/, UI === 'nl' ? 'bijlage ' : 'Annex ').trim();
  const pad = (m, sl) => m === hierMap() ? `#${sl}` : `../${m}/#${sl}`;
  return [...per].sort((a, b) => b[1].length - a[1].length).map(([m, x]) => {
    const w = wetten[m] || { afk: { en: m, nl: m } }, naam = (w.afk && w.afk[UI]) || w.titel;
    const art = new Map();
    x.forEach(r => {
      const k = r.vid + '/' + r.va; if (!art.has(k)) art.set(k, { r, doel: new Map(), def: false });
      const a = art.get(k); a.doel.set(r.na ? `${r.nid}/art-${r.na}` : r.nid, r.na); if (r.soort === 'definitie') a.def = true;
    });
    const regels = [...art.values()].map(({ r, doel, def }) => {
      const ds = [...doel].filter(([, na]) => na).length ? [...doel].filter(([, na]) => na) : [...doel];   // "hele wet" alleen zonder artikel
      const naar = ds.map(([sl, na]) => `<a href="${pad(r.naar, sl)}">${na ? (UI === 'nl' ? 'art. ' : 'Art. ') + esc(na) : esc(v.wet)}</a>`).join(', ');
      const van = `<a href="${pad(r.van, r.vid + '/' + r.va)}">${kant === 'in' ? esc(naam) + ' ' : ''}${esc(lb(r.va))}</a>`;
      return `<div class="vwr">${van}<span aria-hidden="true">→</span><span>${kant === 'uit' ? esc(naam) + ' ' : ''}${naar}${def ? `<b class="vwdef">${UI === 'nl' ? 'begrip' : 'term'}</b>` : ''}</span></div>`;
    }).join('');
    return `<details style="--k:var(${KLV[w.kleur] || '--act'})"><summary><i></i><b>${esc(naam)}</b><small>${x.length}×</small></summary>${regels}</details>`;
  }).join('');
}
function toonVerbonden(knop) {
  const k = 'verbonden', v = VW[UI];
  if (RL.paneel.sleutel === k) { closePanel(); return; }
  const h = W.handelingen.find(x => x.id === knop.dataset.h);
  openPanel(v.titel, h ? kortVan(h) : '', `<p class="tln">…</p>`, k);
  knop.classList.add('aan'); knop.setAttribute('aria-expanded', 'true');
  laadVerbanden().then(d => {
    if (RL.paneel.sleutel !== k) return;
    const m = hierMap(), wetten = Object.fromEntries(d.wetten.map(w => [w.map, w]));
    const uit = d.verwijzingen.filter(r => r.hoofd && r.van === m), inn = d.verwijzingen.filter(r => r.hoofd && r.naar === m && r.van !== m);
    $('#pbody').innerHTML = !uit.length && !inn.length ? `<p class="tln">${esc(v.geen)}</p>` : `<div class="vw"><p class="tln">${esc(v.uitleg)}</p>`
      + (uit.length ? `<h4>${esc(h ? kortVan(h) : '')} ${esc(v.uit)} · ${uit.length}</h4>${vwLijst(uit, 'uit', wetten, v)}` : '')
      + (inn.length ? `<h4>${esc(v.in)} · ${inn.length}</h4>${vwLijst(inn, 'in', wetten, v)}` : '')
      + `<p class="vwalle"><a href="../verbanden/">${esc(v.alle)} →</a></p></div>`;
  }).catch(() => { VBD = null; if (RL.paneel.sleutel === k) $('#pbody').innerHTML = `<p class="tln">${esc(v.fout)}</p>`; });
}
// ---------- vaste balk met knoppen onder de kop, zoals op de eIDAS-pagina (bouw/gedeeld/gedeeld.css) ----------
function balkHtml(h) {
  const chip = (id, aan, tekst, titel, extra) => `<label class="chip"${titel ? ` title="${esc(titel)}"` : ''}${extra || ''}><input type="checkbox" id="${id}"${aan ? ' checked' : ''}>${tekst}</label>`;
  const heeftDefs = h.begrippen && h.begrippen.length, eigen = h.eigen && h.eigen.length;
  const links = [], rechts = [];
  if (h.gewijzigd) {
    const nl = UI === 'nl';
    links.push(RL.wijzMenu.html(nl ? 'Wijzigingen' : 'Amendments', nl ? 'alleen gewijzigd' : 'amended only', [
      { id: 'optMark', aan: MARK, streep: true, tekst: nl ? 'Gewijzigde tekst markeren' : 'Mark amended text', uitleg: nl ? 'Streep in de kantlijn en een label met de wijziging' : 'Bar in the margin and a label with the amendment' },
      { id: 'optWijz', aan: WIJZ, tekst: nl ? 'Geschrapte tekst tonen' : 'Show deleted text', uitleg: nl ? 'Oude tekst doorgehaald bij het artikel' : 'Old text struck through at the article' },
      { id: 'optAlleen', aan: ALLEEN, filter: true, tekst: nl ? 'Alleen gewijzigde artikelen' : 'Amended articles only', uitleg: nl ? 'Verbergt artikelen zonder wijziging' : 'Hides articles without an amendment' },
    ]));
  }
  if (heeftDefs) links.push(chip('optDefs', DEFS, esc(s('kDefs')), s('tDefs')));
  if (eigen) rechts.push(chip('optOff', OFF, esc(s('kOff')), s('eigenOff').replace('{w}', eigenNamen(h).replace(/<[^>]+>/g, ''))));
  rechts.push(chip('optHits', HITS, esc(s('kHits')), s('tHits'), ' id="hitsChip" hidden'));
  // verbonden wetten: opent het zijpaneel voor de hele leesversie (niet in de werkset)
  const hoofd = W.handelingen.find(x => x.hoofd) || h;
  const vw = openbaar() ? `<button type="button" class="vwknop" data-h="${hoofd.id}" title="${esc(VW[UI].uitleg)}"><span aria-hidden="true">⇄</span>${esc(VW[UI].knop)}</button>` : '';
  const es = (h.normen || []).length ? `<button type="button" class="vwknop esk" data-k="e:${h.id}" title="${esc(ES[UI].tip)}" aria-expanded="false">${esc(ES[UI].knop)} <b>${h.normen.length}</b></button>` : '';
  return `<div class="filterbar" id="filterbar" role="toolbar" aria-label="${esc(s('balk'))}">${links.join('')}${links.length && rechts.length > 1 ? '<span class="fsep" aria-hidden="true"></span>' : ''}${rechts.join('')}${es || vw ? '<span class="fsep" aria-hidden="true"></span>' : ''}${es}${vw}<span class="count" id="count" aria-live="polite"></span></div>`;
}
// opbouwbalk: een vak per hoofdstuk (of titel, als er genoeg zijn), een streepje per artikel; een klik gaat erheen
function sbarHtml(h) {
  const ind = indeling(h); if (!ind.length) return '';
  const niveaus = [...new Set(ind.map(k => k.niveau))].sort((a, b) => a - b);
  let niv = niveaus[0];
  if (ind.filter(k => k.niveau === niv).length < 3 && niveaus.length > 1) niv = niveaus[1];   // één of twee groepen: een niveau dieper
  const groep = {};
  ind.filter(k => k.niveau === niv).forEach((k, i) => (k.items && k.items.length ? k.items : k.direct).forEach(id => { if (!(id in groep)) groep[id] = i; }));
  const ks = ind.filter(k => k.niveau === niv);
  const reeks = [];
  h.eenheden.forEach(u0 => {
    const u = zichtbaar(u0); if (!u || u.weg) return;
    const g = u.id in groep ? groep[u.id] : (u.annex ? 'B' : 'X');
    const laatst = reeks[reeks.length - 1];
    if (laatst && laatst.g === g) laatst.us.push(u); else reeks.push({ g, us: [u] });
  });
  if (reeks.length < 2) return '';
  const mark = MARK && h.gewijzigd, t = TEKST === 'nl' ? 'nl' : 'en';
  const lab = u => u.tekst ? S[t].tekst : `${u.annex ? S[t].annex : S[t].art} ${numT(u, t, h)}`;
  let top = '', cells = '';
  reeks.forEach(r => {
    const n = r.us.length, k = typeof r.g === 'number' ? ks[r.g] : null;
    const nr = k ? String(k.label || '').replace(/^\S+\s+/, '') : (r.g === 'B' ? (t === 'nl' ? 'Bijl.' : 'Annex') : '·');
    const naam = k ? (zin(kopTitel(k)) || kopLabel(k.label)) : (r.g === 'B' ? (t === 'nl' ? 'Bijlagen' : 'Annexes') : '');
    const meta = `${n} ${n === 1 ? s('artikel1') : s('artikelen')}`;
    const tip = `${k ? kopLabel(k.label) + (naam ? ' · ' + naam : '') : naam} · ${lab(r.us[0])}${n > 1 ? ' – ' + numT(r.us[n - 1], t, h) : ''} · ${meta}`;
    top += `<a tabindex="-1" class="sbseg${n < 3 ? ' xs' : n < 10 ? ' sm' : ''}" style="flex:${n}" href="#${h.id}/${r.us[0].id}" title="${esc(tip)}"><b>${esc(nr)}</b><span>${esc(naam)}</span><small>${esc(meta)}</small></a>`;
    cells += `<span class="sbg" style="flex:${n}">${r.us.map(u => `<a tabindex="-1" class="sbc${mark && /^[IRC]$/.test(u.st || '') ? ' ' + u.st : ''}" href="#${h.id}/${u.id}" title="${esc(lab(u) + (L(u.titel, t) ? ' · ' + zin(L(u.titel, t)) : ''))}"></a>`).join('')}</span>`;
  });
  // een overzicht voor het oog: de inhoudsopgave heeft dezelfde links in een bruikbare maat (WCAG 2.5.8), dus niet in de Tab-volgorde en niet voor schermlezers
  return `<div class="sbar" aria-hidden="true"><div class="sbtop">${top}</div><div class="sbcells">${cells}</div></div>`;
}
// ruimte boven een artikel bij springen: kopbalk plus de vaste balk met knoppen (zoals syncPad op de eIDAS-pagina)
function zetPad() { const b = $('.bar'), f = $('#filterbar'); document.documentElement.style.scrollPaddingTop = ((b ? b.offsetHeight : 52) + (f && f.offsetParent ? f.offsetHeight : 0) + 16) + 'px'; }
window.addEventListener('resize', () => zetPad());
// filters: alleen gewijzigd en alleen artikelen met treffer; koppen zonder zichtbare artikelen gaan mee weg
function pasFilters() {
  const main = $('#main'), nav = $('#toc'); if (!main || !HUIDIG) return;
  const q = ZK.q, alleen = ALLEEN && HUIDIG.gewijzigd, opHits = HITS && !!q;
  const hc = $('#hitsChip'); if (hc) hc.hidden = !q;
  let zicht = 0, nArt = 0;
  const arts = [...main.querySelectorAll('article.u')];
  if (nav) nav.querySelectorAll('a.ua.hit').forEach(a => a.classList.remove('hit'));
  arts.forEach(a => {
    const hit = !!(q && a.querySelector('mark.zk'));
    let ok = true;
    if (alleen && !/^[IRC]$/.test(a.dataset.st || '')) ok = false;
    if (opHits && !hit) ok = false;
    a.classList.toggle('verborgen', !ok);
    if (ok) { zicht++; if (hit) nArt++; }
    const l = nav && nav.querySelector(`a.ua[href="#${CSS.escape(a.id)}"]`);
    if (l) { l.classList.toggle('hide', !ok); if (ok && hit) { l.classList.add('hit'); for (let g = l.closest('.tg'); g; g = g.parentElement.closest('.tg')) g.classList.remove('closed'); } }
  });
  // koppen: verborgen als tot de volgende kop van hetzelfde of hoger niveau geen zichtbaar artikel staat
  const rang = el => el.matches('h2.hst') ? 0 : el.matches('h3.sct') ? +((el.className.match(/\bn(\d)/) || [0, 1])[1]) : el.matches('.duo-kop') ? rang(el.firstElementChild) : -1;
  const kids = [...main.querySelector('.col').children];
  kids.forEach((el, i) => {
    const r = rang(el); if (r < 0) return;
    let any = false;
    for (let j = i + 1; j < kids.length; j++) {
      const x = kids[j], rx = rang(x);
      if (rx >= 0 && rx <= r) break;
      if (x.matches('article.u') && !x.classList.contains('verborgen')) { any = true; break; }
    }
    el.classList.toggle('verborgen', !any);
  });
  if (nav) nav.querySelectorAll('.tg').forEach(g => {
    const v = g.querySelectorAll('a.ua:not(.hide)').length; g.classList.toggle('hide', !v);
    const c = g.querySelector(':scope > .tgh .tgc'); if (c) { if (!c.dataset.n) c.dataset.n = c.textContent; c.textContent = (alleen || opHits) ? v : c.dataset.n; }
  });
  if (q) ZK.treffers = ZK.treffers.filter(m => !m.closest('.verborgen'));
  const filt = alleen || opHits, n = ZK.treffers.length, c = $('#count');
  if (c && q && !n && !filt) {
    // geen treffers: zeg of het woord wel in de andere taal staat, anders waar er is gezocht
    const at = TEKST === 'nl' ? 'en' : 'nl', x = anderTreffers(q, at), nl = UI === 'nl';
    c.innerHTML = `<b>0 ${s('treffers')}</b> · ` + (x ? `<button type="button" class="andertaal" data-t="${at}">${x} ${nl ? `in de ${at === 'nl' ? 'Nederlandse' : 'Engelse'} tekst` : `in the ${at === 'nl' ? 'Dutch' : 'English'} text`}</button>`
      : esc(W.handelingen.length > 1 ? (nl ? `gezocht in ${kortVan(HUIDIG)}, niet in de andere handelingen` : `searched ${kortVan(HUIDIG)}, not the other acts`) : (nl ? 'probeer een ander of korter woord' : 'try another or shorter word')));
  } else if (c) c.innerHTML = q ? `<b>${n} ${n === 1 ? s('treffer') : s('treffers')}</b> · ${nArt} ${nArt === 1 ? s('artikel1') : s('artikelen')}${filt ? ` · ${zicht} ${s('van')} ${arts.length}` : ''}`
    : filt ? `${zicht} ${s('van')} ${arts.length}` : '';
  tel();
}

// ---------- eigen consolidatie: wijzigingen die het Publicatiebureau nog niet heeft verwerkt ----------
function kopTitel(k) { return OFF && k.oud ? k.oud : k.titel; }
function eigenNamen(h) {
  const n = (h.eigen || []).map(x => esc(L(x.naam, UI)));
  return n.length > 1 ? n.slice(0, -1).join(', ') + ` ${s('en_')} ` + n[n.length - 1] : (n[0] || '');
}
function eigenHtml(h) {
  if (!h.eigen || !h.eigen.length) return '';
  return `<div class="let eigen">${s('eigen').replace('{w}', eigenNamen(h))}</div>`;
}
// toepassingsdatum van een eigen wijziging bij een artikel (met uitzonderingen per artikel)
function eigenDatum(h, kort, u) {
  const x = (h.eigen || []).find(e => e.kort === kort); if (!x || !x.toepassing) return '';
  const tp = x.toepassing, uz = (tp.uitz || []).find(z => (z.arts || []).includes(String(u.num)));
  if (uz && u.nieuw) return `${s('vanaf')} ${datumTekst(uz.datum)}`;
  return `${s('vanaf')} ${datumTekst(tp.datum)}` + (uz ? `, ${s('deels')} ${datumTekst(uz.datum)}` : '');
}
// in de officiële weergave: het artikel zoals in de officiële consolidatie (of niet, als het nieuw is)
function zichtbaar(u) {
  if (!OFF || !HUIDIG || !(HUIDIG.eigen || []).length) return u;
  if (u.nieuw) return null;
  if (!u.off) return u;
  const gew = [...(u.off.en || []), ...(u.off.nl || [])].some(p => (p.b || []).some(b => b.some(x => x.s === 'R' || x.s === 'I')));
  return Object.assign({}, u, { titel: u.off.titel, en: u.off.en, nl: u.off.nl, st: gew ? 'R' : 'B', opdr: null });
}
// de getoonde versie gaat pas later in (ophalen.py kiest de nieuwste); de melding verdwijnt vanzelf op de dag zelf
function laterHtml(h) {
  const n = new Date(), nu = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-${String(n.getDate()).padStart(2, '0')}`;
  return h.geldt_vanaf > nu ? `<div class="let later">${esc(s('later').replace('{d}', datum(h.geldt_vanaf, UI)))}</div>` : '';
}
function ontbreektHtml(h) {
  if (!h.ontbreekt || !h.ontbreekt.length) return '';
  const links = h.ontbreekt.map(o => {
    const doel = PER_CELEX[o.celex], naam = esc(L(o.naam, UI));
    return doel ? `<a href="#${doel.id}">${naam}</a>` : `<a class="ext" href="https://eur-lex.europa.eu/legal-content/${UI === 'nl' ? 'NL' : 'EN'}/TXT/?uri=CELEX:${o.celex}" target="_blank" rel="noopener">${naam}</a>`;
  }).join(', ');
  return `<div class="let">${esc(s('ontbreekt'))} ${links}.</div>`;
}
function begrHtml(h) {
  const t = TEKST === 'nl' || ALLEEN_NL ? 'nl' : 'en';
  const n = h.begrippen.filter(b => b.taal === t).length;
  return n ? `<details class="ow begr" id="${h.id}/begrippen"><summary>${esc(S[t].begr)} (${n})</summary><div class="begrin"></div></details>` : '';
}
// de tekst van een definitie: een eigen alinea (k 'd'), of een punt binnen een lid (d.p, zoals EHDS art. 2)
function defSegs(h, d, t) {
  const u = h.eenheden.find(x => x.id === d.id);
  if (d.si == null) { const p = u && (u[t] || []).find(x => x.k === 'd' && x.n === d.n && x.lid === d.lid); return p ? p.b.flat() : null; }
  const p = u && (u[t] || [])[d.pi];
  const segs = p ? p.b.flat() : [];
  if (!segs[d.si]) return null;
  const diep = segs[d.si].d || 0, uit = [segs[d.si]];
  for (let j = d.si + 1; j < segs.length && (segs[j].d || 0) > diep; j++) uit.push(segs[j]);
  return uit;
}
function defTekst(h, d, t) {
  const segs = defSegs(h, d, t);
  return segs ? segs.map(sg => (sg.l && !(d.si != null && sg === segs[0]) ? (sg.w || STREEP.test(sg.l) ? `${sg.l} ` : `(${sg.l}) `) : '') + (sg.t || '')).join(' ').replace(/[^]*([^]*)/g, '$1').replace(/\s*\{(fn|noot):[^}]*\}/g, '') : '';   // zonder nootcodes
}
// adres en vindplaats van een definitie
function defAnker(h, d) { return d.si != null ? (d.n ? `${h.id}/${d.id}-${d.n}` : `${h.id}/${d.id}`) : `${h.id}/${d.id}${d.lid ? `-${d.lid}` : ''}-def-${d.n}`; }
function defWaar(h, d, t, u) {
  const nl = t === 'nl', bijl = u && u.annex;
  const art = bijl ? (nl ? 'Bijlage' : 'Annex') + (u.num && !/^annex$/i.test(u.num) ? ` ${u.num}` : '') : `${nl ? 'Artikel' : 'Article'} ${u ? numT(u, nl ? 'nl' : 'en', h) : ''}`;
  if (d.si != null) return nl ? `${art}${d.n ? `, lid ${d.n}` : ''}${d.p ? `, punt ${d.p}` : ''}` : `${art}${d.n ? `(${d.n})` : ''}${d.p ? `, point (${d.p})` : ''}`;
  return `${art}${d.n ? (h.bwb ? `${d.lid ? `, lid ${d.lid}` : ''}, onderdeel ${d.n}` : nl ? `, punt ${d.n}` : `, point (${d.n})`) : ''}`;
}
function vulBegr(h, el) {
  const t = TEKST === 'nl' || ALLEEN_NL ? 'nl' : 'en';
  const lijst = h.begrippen.filter(b => b.taal === t).slice().sort((a, b) => a.term.localeCompare(b.term, t));
  el.innerHTML = lijst.map(b => {
    const u = h.eenheden.find(x => x.id === b.id);
    let tekst = defTekst(h, b, t); tekst = tekst.length > 260 ? tekst.slice(0, 260).replace(/\s\S*$/, '') + '…' : tekst;
    return `<div class="rij" lang="${t}"><b><a href="#${defAnker(h, b)}">${esc(b.term)}</a></b><div>${esc(tekst)}</div></div>`;
  }).join('');
}
// overwegingen van een wijzigingsbesluit (h.owWijz, zie naar_lezer.py): eigen blok, eigen nummering en eigen ankers (rct-2024-1183-15)
const owPref = w => w ? w.replace('/', '-') + '-' : '';
const owFmt = (o, h, t) => fmt(o[t], h, t, { x: (o.x || {})[t], m: (o.m || {})[t] });   // de tekst van een overweging met haar links en begrippen
const owLijst = (h, w) => w ? ((h.owWijz || []).find(x => x.kort === w) || { overwegingen: [] }).overwegingen : h.overwegingen;
function owHtml(h) {
  if (!h.overwegingen.length) return '';
  const lt = TEKST === 'both' ? UI : TEKST, wz = h.owWijz || [];   // namen van de besluiten: bij EN+NL in de taal van de knoppen
  const eigen = `<details class="ow" id="${h.id}/recitals" data-w=""><summary>${esc(wz.length ? `${s('owVan')} ${L(h.naam, lt)}` : s('recitals'))} (${h.overwegingen.length})</summary><div class="owin"></div></details>`;
  return eigen + wz.map(w => `<details class="ow" id="${h.id}/recitals-${owPref(w.kort).slice(0, -1)}" data-w="${esc(w.kort)}"><summary>${esc(s('owWijzKop'))} ${esc(L(w.naam, lt))} (${w.overwegingen.length})</summary><div class="owin"></div></details>`).join('');
}
// een blok overwegingen vullen als het opengaat (alle blokken: hoofdtekst en wijzigingsbesluiten)
function vulOwBlok(h, d) { if (!d || d.dataset.vol) return; vulOw(h, $('.owin', d), d.dataset.w || ''); d.dataset.vol = 1; }
function vulOw(h, el, w) {
  const t = TEKST, pref = owPref(w);
  const noot = w ? `<p class="tln">${esc(S[UI].owWijzNote.replace(/\{n\}/g, '15').replace('{x}', L(h.naam, t === 'both' ? UI : t)))}</p>` : '';
  el.innerHTML = noot + owLijst(h, w).map(o => {
    const tekst = t === 'both' ? `<div class="kol twee"><span lang="en">${owFmt(o, h, 'en')}</span><span lang="nl">${owFmt(o, h, 'nl')}</span></div>` : `<span lang="${t === 'nl' && o.nl ? 'nl' : 'en'}">${owFmt(o, h, t === 'nl' && o.nl ? 'nl' : 'en')}</span>`;
    return `<div class="rij" id="${h.id}/rct-${pref}${o.n}"><b>(${esc(o.n)})</b><div>${tekst}${owLinks(h, o.n, null, t === 'nl' ? 'nl' : 'en', S[UI].owBij, w)}</div></div>`;
  }).join('');
}
function render(h) {
  if (CITE) CITE.verberg();
  HUIDIG = h; tabs(); toc(h);
  const ind = indeling(h), top = topNiveau(ind);
  const kopVoor = {}, indNl = h.indeling.nl || [];
  const kopLg = TEKST === 'nl' && indNl.length === (h.indeling.en || []).length ? 'nl' : 'en';   // zoals indeling()
  ind.forEach((k, i) => {
    const eerste = k.items[0] || k.direct[0]; if (!eerste) return;
    const kopEen = (x, lg) => x.niveau === top
      ? `<h2 class="hst" lang="${lg}"><span class="k">${esc(x.label)}</span><span class="v">${esc(zin(kopTitel(x)))}</span></h2>`
      : `<h3 class="sct n${Math.min(x.niveau - top, 3)}" lang="${lg}">${esc(x.label)}<span>${esc(zin(kopTitel(x)))}</span></h3>`;
    const kn = TEKST === 'both' && indNl.length === ind.length ? indNl[i] : null;
    kopVoor[eerste] = (kopVoor[eerste] || '') + (TEKST === 'both' ? `<div class="duo-kop">${kopEen(k, 'en')}${kn ? kopEen(kn, 'nl') : '<div></div>'}</div>` : kopEen(k, kopLg));
  });
  let html = kopHtml(h) + ingangHtml(h) + owHtml(h) + begrHtml(h);
  h.eenheden.forEach(u => { html += (kopVoor[u.id] || '') + eenheidHtml(u, h); });
  html += `<footer class="voet"><p>${esc(W.voet ? L(W.voet, UI) : s('foot'))}</p><p>${esc(s('checked'))} ${datum(W.opgehaald, UI)}.</p></footer>`;
  $('#main').innerHTML = `<div class="col">${html}</div>`;
  document.body.classList.toggle('lang-both', TEKST === 'both');
  document.querySelectorAll('details.ow:not(.begr)').forEach(ow => ow.addEventListener('toggle', () => { if (ow.open) vulOwBlok(h, ow); }));
  const bg = $('details.begr'); if (bg) bg.addEventListener('toggle', () => { if (bg.open && !bg.dataset.vol) { vulBegr(h, $('.begrin', bg)); bg.dataset.vol = 1; } });
  const om = $('#optMark'); if (om) om.addEventListener('change', () => { MARK = om.checked; try { localStorage.setItem('markering', MARK ? '1' : '0'); } catch (e) {} herteken(); });
  const oo = $('#optOff'); if (oo) oo.addEventListener('change', () => { OFF = oo.checked; try { localStorage.setItem('officieel', OFF ? '1' : '0'); } catch (e) {} herteken(); });
  const ow2 = $('#optWijz'); if (ow2) ow2.addEventListener('change', () => { WIJZ = ow2.checked; try { localStorage.setItem('wijzigingen', WIJZ ? '1' : '0'); } catch (e) {} herteken(); });
  const od = $('#optDefs'); if (od) od.addEventListener('change', () => { DEFS = od.checked; try { localStorage.setItem('eidas-defs', DEFS ? '1' : '0'); } catch (e) {} document.body.classList.toggle('nodefs', !DEFS); if (!DEFS) DEFPOP.verberg(); });
  const oa = $('#optAlleen'); if (oa) oa.addEventListener('change', () => { const plek = RL.plekHouden(); ALLEEN = oa.checked; pasFilters(); plek(); });
  const oh = $('#optHits'); if (oh) oh.addEventListener('change', () => { HITS = oh.checked; if (ZK.q) zoek(ZK.q, false); else pasFilters(); });
  { const el = document.getElementById(decodeURIComponent(location.hash.slice(1))); const art = el && el.closest('article.u'); if (art) tocActief(art.id); }
  // na de eerste weergave: tocVolgen meet de filterbalk en zou anders midden in de opbouw een volledige layout afdwingen
  requestAnimationFrame(() => setTimeout(tocVolgen, 0));
  zetPad();
  markeerPanelKnop();
  (window.requestIdleCallback || (f => setTimeout(f, 50)))(() => verwijsKnoppen(h));
  // een tabel die breder is dan de kolom scrollt opzij: met het toetsenbord bereikbaar maken (WCAG 2.1.1), dan schuiven de pijltjes hem
  // het label noemt het artikel en een volgnummer: elke regio een eigen naam, ook bij EN+NL (twee kolommen)
  (window.requestIdleCallback || (f => setTimeout(f, 50)))(() => { const tel = new Map(); document.querySelectorAll('#main .tbl').forEach(t => {
    if (t.scrollWidth <= t.clientWidth + 1) return;
    const art = t.closest('article.u'), k = (tel.get(art) || 0) + 1; tel.set(art, k);
    const waar = art ? ((art.querySelector('.anum a.self, .anum span') || {}).textContent || '').trim() : '';
    t.tabIndex = 0; t.setAttribute('role', 'region');
    t.setAttribute('aria-label', (UI === 'nl' ? `Tabel ${k}` : `Table ${k}`) + (waar ? (UI === 'nl' ? ` in ${waar}` : ` in ${waar}`) : '') + (UI === 'nl' ? ', schuift opzij' : ', scrolls sideways'));
  }); });
  if ($('#ga').value.trim().length >= 3) zoek($('#ga').value.trim(), false); else pasFilters();
  document.title = `${kortVan(h)} · ${L(W.titel, UI) || kortVan(h)} · Readable Law`;
}

// platte tekst van een segment, voor het fragment in het paneel
const plat = t => String(t || '').replace(/\uE000[^\uE001]*\uE001([^\uE002]*)\uE002/g, '$1').replace(AFB, ' ').replace(/\s*\{(fn|noot):[^}]*\}/g, '').replace(/\s+/g, ' ').trim();
function kaal(t) {
  const z = plat(t);
  return z.length > 240 ? z.slice(0, 240).replace(/\s\S*$/, '') + '…' : z;
}
// ---------- verwezen vanuit: welke artikelen verwijzen naar dit artikel (ook vanuit de andere handelingen) ----------
let VERW = null;
function verwijsIndex() {
  if (VERW) return VERW;
  VERW = {};
  W.handelingen.forEach(a => {
    const t = a.bwb ? 'nl' : 'en';
    a.eenheden.forEach(u => (u[t] || []).forEach(p => (p.b || []).forEach(bl => bl.forEach(sg => {
      const doelen = a.bwb ? Array.from(String(sg.t).matchAll(/\uE000([^\uE001]*)\uE001/g), m => m[1]) : (sg.x || []).map(x => x[2]);
      for (const m of doelen.map(d => /^#([^/]+)\/(.+)$/.exec(d)).filter(Boolean)) {
        const doel = ACTS[m[1]]; if (!doel) continue;
        let uid = m[2];
        if (!doel.eenheden.some(x => x.id === uid)) uid = uid.replace(/-[^-]+$/, '');
        if (!doel.eenheden.some(x => x.id === uid) || (doel === a && uid === u.id)) continue;
        const k = `${doel.id}/${uid}`;
        const m2 = VERW[k] || (VERW[k] = new Map()), bron = `${a.id}/${u.id}`;
        if (!m2.has(bron)) m2.set(bron, kaal(sg.t));
      }
    }))));
  });
  return VERW;
}
function verwijsKnoppen(h) {
  if (HUIDIG !== h) return;
  const idx = verwijsIndex();
  document.querySelectorAll('#main article.u').forEach(art => {
    const set = idx[art.id]; const ab = art.querySelector('.abtns');
    if (!set || !ab || ab.querySelector('.verw')) return;
    const b = document.createElement('button'); b.type = 'button'; b.className = 'abtn verw';
    b.dataset.k = art.id; b.innerHTML = `${esc(S[UI].verw)} <b>${set.size}</b>`;
    ab.appendChild(b);
  });
  markeerPanelKnop();
}
// ---------- toelichtingen (alleen Nederlandse regelgeving): los bestand, pas geladen bij de eerste klik ----------
let TOEL = null;
function laadToel() {
  if (!TOEL) TOEL = fetch(W.toel).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  return TOEL;
}
const MND = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december'];
function datumTekst(d) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(d || ''); if (!m) return '';
  return UI === 'nl' ? `${+m[3]} ${MND[+m[2] - 1]} ${m[1]}` : new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
}
function toelHtml(T, lijst) {
  const s = S[UI]; let h = `<p class="tln">${esc(s.toelUitleg)}</p>`;
  for (let i = 0; i < lijst.length;) {
    const d = lijst[i].d, doc = T.docs[d] || {};
    h += `<section class="tld"><div class="tlh"><b>${esc(doc.soort || '')}</b><span class="cite">${esc(doc.cite || d)}${doc.datum ? ' · ' + esc(datumTekst(doc.datum)) : ''}</span></div>${doc.titel ? `<div class="tlti">${esc(doc.titel)}</div>` : ''}`;
    for (; i < lijst.length && lijst[i].d === d; i++) {
      const t = lijst[i];
      if (!t.f) { h += `<p class="tlgeen">${esc(s.toelGeen)}</p>`; continue; }
      h += `<div class="tlk2"><span class="via">${esc(s.via[t.v] || t.v)}</span>${esc(t.k)}</div><div class="tlt" lang="nl">${T.frag[t.f] || ''}</div>`;
    }
    h += `<a class="tllees" href="${esc(doc.url || '#')}" target="_blank" rel="noopener">${esc(s.toelLees)} ↗</a></section>`;
  }
  return h;
}
// zijpaneel rechts: RL.paneel in bouw/gedeeld/gedeeld.js (openen, sluiten, kruisje, Escape)
const openPanel = (kop, titel, body, k) => RL.paneel.open(kop, titel, body, k);
const closePanel = () => RL.paneel.sluit();
RL.paneel.naSluiten(() => document.querySelectorAll('.abtns button.aan, button.vwknop.aan').forEach(b => { b.classList.remove('aan'); b.setAttribute('aria-expanded', 'false'); }));
function markeerPanelKnop() {
  const PANK = RL.paneel.sleutel; if (!PANK || PANK === 'hulp') return;
  const v = PANK.startsWith('v:'), b = document.querySelector(/^[oue]:/.test(PANK) ? `button.${{ o: 'owk', u: 'uhk', e: 'esk' }[PANK[0]]}[data-k="${CSS.escape(PANK)}"]` : `button.${v ? 'verw' : 'tlk'}[data-k="${CSS.escape(v ? PANK.slice(2) : PANK)}"]`);
  if (b) { b.classList.add('aan'); b.setAttribute('aria-expanded', 'true'); }
}
function toonToel(knop) {
  const k = knop.dataset.k;
  if (RL.paneel.sleutel === k) { closePanel(); return; }
  closePanel();
  const [hid, uid] = k.split('/'), act = ACTS[hid], u = act.eenheden.find(x => x.id === uid);
  const lt = act.bwb || TEKST === 'nl' ? 'nl' : 'en', titel = L(u.titel, lt);
  openPanel(S[UI].toel, `${u.annex ? S[lt].annex : S[lt].art} ${numT(u, lt, act)}${titel ? ' · ' + zin(titel) : ''}`, `<p class="tln">…</p>`, k);
  markeerPanelKnop();
  laadToel().then(T => {
    if (RL.paneel.sleutel !== k) return;
    const p = $('#pbody');
    p.innerHTML = toelHtml(T, ((T.per[hid] || {})[uid]) || []);
    p.querySelectorAll('.tlt').forEach(t => {               // lange passages ingeklapt
      if (t.scrollHeight > 340) {
        t.classList.add('clip');
        const b = document.createElement('button'); b.type = 'button'; b.className = 'tlmeer'; b.textContent = S[UI].meer;
        t.after(b);
      }
    });
  }).catch(() => { TOEL = null; if (RL.paneel.sleutel === k) $('#pbody').innerHTML = `<p class="tln">${esc(S[UI].toelFout)}</p>`; });
}
// overwegingen bij een artikel (koppeling uit bouw/overwegingen/, zie naar_lezer.py)
const owAantal = u => (u.ow || []).length + Object.values(u.owb || {}).reduce((n, x) => n + x.length, 0);
const owKnop = (u, h) => owAantal(u) ? `<button type="button" class="abtn owk" data-k="o:${h.id}/${u.id}" aria-expanded="false">${esc(S[UI].recitals)} <b>${owAantal(u)}</b></button>` : '';
function owPer(h, w) {
  const k = '_owPer' + (w || '');
  if (!h[k]) { h[k] = {}; h.eenheden.forEach(u => ((w ? (u.owb || {})[w] : u.ow) || []).forEach(n => (h[k][n] = h[k][n] || []).push(u))); }
  return h[k];
}
const owLab = (u, t, h) => u.tekst ? S[t].tekst : `${u.annex ? S[t].annex : S[t].art} ${esc(numT(u, t, h))}`;
function owLinks(h, n, zelf, t, woord, w) {
  const us = (owPer(h, w)[n] || []).filter(u => u !== zelf);
  return us.length ? `<div class="owa">${esc(woord)} ${us.map(u => `<a href="#${h.id}/${u.id}">${owLab(u, t, h)}</a>`).join(', ')}</div>` : '';
}
function toonOw(knop) {
  const k = knop.dataset.k;
  if (RL.paneel.sleutel === k) { closePanel(); return; }
  closePanel();
  const [hid, uid] = k.slice(2).split('/'), h = ACTS[hid], u = h.eenheden.find(x => x.id === uid);
  const lt = TEKST === 'nl' ? 'nl' : 'en', titel = L(u.titel, lt);
  const tekst = o => TEKST === 'both' ? `<p lang="en">${owFmt(o, h, 'en')}</p>${o.nl ? `<p class="owsec" lang="nl">${owFmt(o, h, 'nl')}</p>` : ''}` : `<p lang="${lt === 'nl' && o.nl ? 'nl' : 'en'}">${owFmt(o, h, lt === 'nl' && o.nl ? 'nl' : 'en')}</p>`;
  // per besluit een groep, nooit door elkaar (overweging 15 van het wijzigingsbesluit is een andere dan overweging 15 van de hoofdtekst);
  // groepkoppen alleen als de leesversie overwegingen van een wijzigingsbesluit heeft. Een gewijzigd of ingevoegd artikel: de wijziging eerst
  const rijen = (w, ns) => { const per = {}; owLijst(h, w).forEach(o => { per[o.n] = o; });
    return ns.filter(n => per[n]).map(n => `<div class="owr"><a class="own" href="#${h.id}/rct-${owPref(w)}${esc(n)}">(${esc(n)})</a>${tekst(per[n])}${owLinks(h, n, u, lt, S[UI].owOok, w)}</div>`).join(''); };
  const wz = (h.owWijz || []).filter(w => (u.owb || {})[w.kort]).sort((a, b) => b.celex.localeCompare(a.celex));
  const nt = TEKST === 'both' ? UI : lt, kop = (woord, naam, n) => `<div class="rgrp">${esc(woord)} · ${esc(naam)} · ${n}</div>`;
  let groepen = wz.map(w => kop(S[UI].owBijW, L(w.naam, nt), u.owb[w.kort].length) + rijen(w.kort, u.owb[w.kort]));
  if (u.ow) { const g = (h.owWijz ? kop(S[UI].owOrig, L(h.naam, nt), u.ow.length) : '') + rijen('', u.ow); if (/^[IRC]$/.test(u.st || '')) groepen.push(g); else groepen.unshift(g); }
  const b = `<p class="tln">${esc(S[UI].owNote)}</p>` + groepen.join('');
  openPanel(S[UI].recitals, `${owLab(u, lt, h)}${titel ? ' · ' + zin(titel) : ''}`, b, k);
  markeerPanelKnop();
}
// uitvoeringshandelingen bij een artikel: de handelingen die het in hun aanhef als grondslag noemen (uh en grond uit lezer/grondslagen.py)
const uhKnop = (u, h) => (u.uh || []).length ? `<button type="button" class="abtn uhk" data-k="u:${h.id}/${u.id}" aria-expanded="false">${esc(HW[UI].uitv)} <b>${u.uh.length}</b></button>` : '';
function toonUh(knop) {
  const k = knop.dataset.k;
  if (RL.paneel.sleutel === k) { closePanel(); return; }
  closePanel();
  const [hid, uid] = k.slice(2).split('/'), h = ACTS[hid], u = h.eenheden.find(x => x.id === uid);
  const lt = TEKST === 'nl' ? 'nl' : 'en', titel = L(u.titel, lt);
  // de grondslag letterlijk, in de taal van de tekst; bij EN+NL beide
  const grond = a => (TEKST === 'both' ? ['en', 'nl'] : [lt]).map(t => `<div class="rfs" lang="${t}">${esc(S[t].uhGrond)} ${esc(a.grond[hid][t])}</div>`).join('');
  const naam = a => { const n = L(a.naam, UI); return /\d\/\d/.test(n) ? n : `${n} ${a.kort}`; };   // zonder nummer in de bron: "Uitvoeringsbesluit" (2019/419 NL)
  const rij = a => `<div class="rf"><div class="rfh"><a href="#${esc(a.id)}">${esc(naam(a))} ${esc(L(a.datum, UI))}</a><span class="rft">${esc(onderwerpVan(a))}</span></div>${grond(a)}</div>`;
  const b = `<p class="tln">${esc(S[UI].uhNote)}</p>` + naarSoort(u.uh.map(id => ACTS[id])).map(([g, l]) => `<div class="rgrp">${esc(HW[UI].g[g])} · ${l.length}</div>${l.map(rij).join('')}`).join('');
  openPanel(HW[UI].uitv, `${owLab(u, lt, h)}${titel ? ' · ' + zin(titel) : ''}`, b, k);
  markeerPanelKnop();
}
// Normen (h.normen en W.normen, uit lezer/etsi_normen.py): per handeling in de balk en per artikel of bijlage; hetzelfde paneel, per organisatie
const ES = {
  en: { knop: 'Standards', tip: 'Standards named in the text of this act',
        uitleg: 'Numbers and versions are read from the text automatically. A title or link is shown only if it has been checked with the organisation itself. How a standard applies, and with which adaptations, is in the text. If the law names several versions, they are side by side: this site does not choose. For an ISO standard without a year, the link goes to a recent edition, which is not necessarily the edition the law means.',
        geen: 'no version number', geenJaar: 'no year', alle: 'all versions on etsi.org', op: 'on', uitgave: j => `${j} edition`, noot: 'in a footnote that this reading version does not show', alleen: { en: 'only in the English text', nl: 'only in the Dutch text' },
        elders: 'Also in other acts', hier: 'Other version in this act', anders: 'other version', n: 'acts', ook: 'also',
        g: { etsi: 'ETSI', iso: 'ISO and IEC', cen: 'CEN and CENELEC', ietf: 'IETF', itu: 'ITU', nist: 'NIST', openid: 'OpenID Foundation', w3c: 'W3C', acm: 'ECCG and ENISA', codes: 'Codes for countries, currencies, languages, dates and legal entities (ISO)' },
        bron: ['Contains information from ', 'ISO Open Data', ', which is made available under the ', 'ODC Attribution License (ODC-By 1.0)', '.'] },
  nl: { knop: 'Normen', tip: 'Normen die in de tekst van deze handeling staan',
        uitleg: 'Nummers en versies zijn automatisch uit de tekst gelezen. Een titel of link staat er alleen als die bij de organisatie zelf is nagekeken. Hoe een norm geldt en met welke aanpassingen, staat in de tekst. Noemt de wet meer versies, dan staan ze naast elkaar: de site kiest niet. Bij een ISO-norm zonder jaartal gaat de link naar een recente uitgave, en dat hoeft niet de uitgave te zijn die de wet bedoelt.',
        geen: 'zonder versienummer', geenJaar: 'zonder jaartal', alle: 'alle versies op etsi.org', op: 'op', uitgave: j => `uitgave ${j}`, noot: 'in een voetnoot die deze leesversie niet toont', alleen: { en: 'alleen in de Engelse tekst', nl: 'alleen in de Nederlandse tekst' },
        elders: 'Ook in andere handelingen', hier: 'Andere versie in deze handeling', anders: 'andere versie', n: 'handelingen', ook: 'ook',
        g: { etsi: 'ETSI', iso: 'ISO en IEC', cen: 'CEN en CENELEC', ietf: 'IETF', itu: 'ITU', nist: 'NIST', openid: 'OpenID Foundation', w3c: 'W3C', acm: 'ECCG en Enisa', codes: 'Codes voor landen, valuta, talen, datums en rechtspersonen (ISO)' },
        bron: ['Bevat informatie uit ', 'ISO Open Data', ', beschikbaar onder de ', 'ODC Attribution License (ODC-By 1.0)', '.'] },
};
const ESWEB = { iso: 'iso.org', codes: 'iso.org', ietf: 'rfc-editor.org', itu: 'itu.int', nist: 'csrc.nist.gov', openid: 'openid.net', acm: 'enisa.europa.eu' };
const extern = (url, tekst) => `<a class="ext" href="${esc(url)}" target="_blank" rel="noopener">${esc(tekst)}</a>`;
// de bron van titels en links van ISO, zoals de licentie vraagt
const isoBron = t => { const [a, b, c, d, e] = ES[t].bron; return `${esc(a)}${extern('https://www.iso.org/open-data.html', b)}${esc(c)}${extern('https://opendatacommons.org/licenses/by/1-0/', d)}${esc(e)}`; };
// de normen van een eenheid (uid) of van de hele handeling: [{ n, v: [{ v, p }] }]
const esVan = (h, uid) => !uid ? h.normen || [] : (h.normen || []).map(x => ({ ...x, v: x.v.map(v => ({ v: v.v, p: v.p.filter(p => p.u === uid) })).filter(v => v.p.length) })).filter(x => x.v.length);
const esKnop = (u, h) => { const n = esVan(h, u.id).length; return n ? `<button type="button" class="abtn esk" data-k="e:${h.id}/${u.id}" aria-expanded="false">${esc(ES[UI].knop)} <b>${n}</b></button>` : ''; };
function esPlekNaam(h, uid) {   // "Bijlage I", "Artikel 3", "Overweging 15 (2024/1183)"
  const m = /^rct-(?:(\d{4})-(\d+)-)?(.+)$/.exec(uid);
  if (m) return `${UI === 'nl' ? 'Overweging' : 'Recital'} ${m[3]}${m[1] ? ` (${m[1]}/${m[2]})` : ''}`;
  const u = h.eenheden.find(x => x.id === uid);
  return u.tekst ? S[UI].tekst : `${u.annex ? S[UI].annex : S[UI].art} ${numT(u, UI, h)}`.trim();
}
// een vindplaats: de klik springt naar de vermelding zelf (ESDOEL, zie ga)
const esLink = (h, n, v, p, tekst) => `<a href="#${esc(h.id)}/${esc(p.u)}" data-es="${esc([h.id, n, v, p.u, p.noot || 0].join('|'))}">${esc(tekst)}</a>`;
function esPlek(h, n, v, p) {
  const k = Math.max(...Object.values(p.k)), t = Object.keys(p.k), bij = [p.delen ? p.delen[UI] || Object.values(p.delen)[0] : '', p.noot ? ES[UI].noot : '', t.length === 1 && !ALLEEN_NL ? ES[UI].alleen[t[0]] : ''].filter(Boolean).join(', ');
  return `<span class="esp">${esLink(h, n, v, p, esPlekNaam(h, p.u))}${k > 1 ? ` <small>${k}×</small>` : ''}${bij ? ` <small>(${esc(bij)})</small>` : ''}</span>`;
}
// "V1.2.1" alleen bij ETSI; een RFC, een aanbeveling van de ITU en een reeks normen hebben geen versie
const esVersie = (x, v) => v ? (x.g === 'etsi' ? `V${v}` : v) : /^(ietf|itu)$/.test(x.g) || / reeks$/.test(x.n) ? '' : /^(iso|cen|nist|codes)$/.test(x.g) ? ES[UI].geenJaar : ES[UI].geen;
// de naam zoals in de tekst, in de taal van de interface: bij een eenheid die van daar, bij een handeling de eerste, en dan de andere
function esNamen(uid, x) {
  const basis = (x.naam || {})[UI] || x.n, l = x.v.flatMap(v => v.p.map(p => (p.naam || {})[UI] || basis));
  return [...new Set(uid ? l : [basis, ...l])];
}
function esNorm(h, uid, x) {
  const w = (W.normen || {})[x.n] || { v: {} }, mijn = new Set(x.v.map(v => v.v).filter(Boolean)), titel = t => t ? `<div class="est" lang="en">${esc(t)}</div>` : '';
  // een titel voor alle versies samen als die gelijk is, anders per versie; zonder versie de titel van de nieuwste
  const titels = new Set([...mijn].map(v => (w.v[v] || {}).titel || '')), een = titels.size < 2;
  const [naam, ...ook] = esNamen(uid, x), los = esVersie(x, ''), alle = x.g === 'etsi' ? ES[UI].alle : `${ES[UI].op} ${ESWEB[x.g]}${w.jaar ? `: ${ES[UI].uitgave(w.jaar)}` : ''}`;
  const rijen = x.v.map(v => {
    const e = v.v ? w.v[v.v] || {} : w;
    const kop = v.v ? (e.url ? extern(e.url, esVersie(x, v.v)) : esc(esVersie(x, v.v))) : [esc(los) + (w.jaar ? ' ·' : ''), e.url ? `<small${los && !w.jaar ? '' : ' class="kaal"'}>${extern(e.url, alle)}</small>` : ''].filter(Boolean).join(' ');
    return `<div class="esv" data-v="${esc(v.v)}">${kop ? `<span class="esn${v.v ? '' : ' los'}">${kop}</span>` : ''}<span class="esps">${v.p.map(p => esPlek(h, x.n, v.v, p)).join(', ')}</span>${v.v && !een ? titel(e.titel) : ''}</div>`;
  }).join('');
  // bij een artikel: een andere versie elders in deze handeling
  const heel = uid ? h.normen.find(y => y.n === x.n).v.filter(v => v.v && !mijn.has(v.v)) : [];
  const hier = heel.length ? `<div class="eso"><b>${esc(ES[UI].hier)}:</b> ${heel.map(v => `<span class="esg"><span class="esw">${esc(esVersie(x, v.v))}</span> ${v.p.map(p => esPlek(h, x.n, v.v, p)).join(', ')}</span>`).join(' ')}</div>` : '';
  // andere handelingen, per versie; een andere versie eerst en altijd uitgeklapt. Zonder versienummer alleen als die handeling er nergens een noemt
  const per = new Map();
  W.handelingen.forEach(a => { if (a === h) return; const y = (a.normen || []).find(z => z.n === x.n); if (!y) return;
    const vs = y.v.filter(v => v.v); (vs.length ? vs : y.v).forEach(v => { if (!per.has(v.v)) per.set(v.v, []); per.get(v.v).push(esLink(a, x.n, v.v, v.p[0], kortVan(a))); }); });
  const af = v => v && mijn.size && !mijn.has(v), orde = [...per].sort((a, b) => (af(b[0]) ? 1 : 0) - (af(a[0]) ? 1 : 0) || (a[0] ? 0 : 1) - (b[0] ? 0 : 1) || a[0].localeCompare(b[0], 'en', { numeric: true }));
  const elders = orde.length ? `<div class="eso"><b>${esc(ES[UI].elders)}</b>${orde.map(([v, l]) => {
    const kop = `${esVersie(x, v) ? `<span class="esw${v ? '' : ' los'}">${esc(esVersie(x, v))}</span>` : ''}${af(v) ? ` <span class="esa">${esc(ES[UI].anders)}</span>` : ''}`;
    return l.length > 6 && !af(v) ? `<details class="esg"><summary>${kop ? kop + ' · ' : ''}${l.length} ${esc(ES[UI].n)}</summary>${l.join(', ')}</details>` : `<div class="esg">${kop} ${l.join(', ')}</div>`; }).join('')}</div>` : '';
  return `<div class="rf es" data-n="${esc(x.n)}"><h4>${esc(naam)}${ook.length ? ` <small>${esc(ES[UI].ook)} ${ook.map(esc).join(', ')}</small>` : ''}</h4>${een ? titel([...titels][0] || (mijn.size ? '' : w.titel)) : ''}${rijen}${hier}${elders}</div>`;
}
// per organisatie een kop, in de volgorde van de gegevens; staat er een titel of link van ISO, dan de bron eronder
function esGroepen(h, uid) {
  const l = esVan(h, uid);
  return [...new Set(l.map(x => x.g))].map(g => {
    const hier = l.filter(x => x.g === g), blok = hier.map(x => esNorm(h, uid, x)).join('');
    return `<div class="rgrp" data-g="${g}">${esc(ES[UI].g[g])} · ${hier.length}</div>${blok}${blok.includes('href="https://www.iso.org/') ? `<p class="esbron">${isoBron(UI)}</p>` : ''}`;
  }).join('');
}
function toonEs(knop) {
  const k = knop.dataset.k;
  if (RL.paneel.sleutel === k) { closePanel(); return; }
  closePanel();
  const [hid, uid] = k.slice(2).split('/'), h = ACTS[hid], u = uid && h.eenheden.find(x => x.id === uid);
  const titel = u ? L(u.titel, UI) : '';
  openPanel(ES[UI].knop, u ? `${esPlekNaam(h, uid)}${titel ? ' · ' + zin(titel) : ''}` : kortVan(h), `<p class="tln">${esc(ES[UI].uitleg)}</p>${esGroepen(h, uid)}`, k);
  markeerPanelKnop();
}
// de plek van een vermelding in de getoonde tekst: het voorkomen z+1 van de letterlijke tekst r, als Range; null als dat niet te vinden is
let ESDOEL = null;
function esZoek(el, p, t) {
  if (!p.r || !p.r[t]) return null;
  const vlak = x => x.replace(/\s+/g, ' '), r = vlak(p.r[t]);
  const vakken = el.matches('article.u') ? [...el.querySelectorAll(`h3.at[lang="${t}"], .txt[lang="${t}"]`)] : [...el.querySelectorAll(`span[lang="${t}"]`)];
  let s = '', blok = null; const plek = [];   // per teken van s: [tekstknoop, plaats]
  vakken.forEach(vak => {
    const w = document.createTreeWalker(vak, NodeFilter.SHOW_TEXT, { acceptNode: n => n.parentElement.closest('.pn,.lb,.noot,.weg,.door,del,button') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
    while (w.nextNode()) {
      const n = w.currentNode, b = n.parentElement.closest('p,td,th,h3') || vak;
      if (b !== blok) { blok = b; s += '\n'; plek.push(null); }
      for (let i = 0; i < n.data.length; i++) { const c = /\s/.test(n.data[i]) ? ' ' : n.data[i]; if (c === ' ' && s.endsWith(' ')) continue; s += c; plek.push([n, i]); }
    }
  });
  let i = -1;
  for (let j = 0; j <= ((p.z || {})[t] || 0); j++) { i = s.indexOf(r, i < 0 ? 0 : i + r.length); if (i < 0) return null; }
  const van = plek[i], tot = plek[i + r.length - 1], g = document.createRange();
  g.setStart(van[0], van[1]); g.setEnd(tot[0], tot[1] + 1);
  return g;
}
const esMerk = gs => { if (window.CSS && CSS.highlights && window.Highlight) { if (gs.length) CSS.highlights.set('es', new Highlight(...gs)); else CSS.highlights.delete('es'); } };
// naar de vermelding ESDOEL in doel (een artikel, bijlage of overweging); false als de tekst er niet zo staat
function naarVermelding(doel) {
  const p = ESDOEL; ESDOEL = null; esMerk([]);
  if (!p || p.u !== doel.id.slice(doel.id.indexOf('/') + 1)) return false;
  for (let d = doel.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
  // EN+NL: beide kolommen gemarkeerd; het Engels staat links, en dus niet achter het paneel
  const gs = (TEKST === 'nl' ? ['nl', 'en'] : TEKST === 'en' ? ['en'] : ['en', 'nl']).map(t => esZoek(doel, p, t)).filter(Boolean), g = gs[0];
  if (!g) { doel.scrollIntoView({ block: 'start' }); return false; }
  const q = g.startContainer.parentElement.closest('p,td,th,h3,.rij');
  // een brede tabel schuift opzij binnen haar eigen vak: ook daarin de vermelding in beeld
  gs.forEach(x => { for (let e = x.startContainer.parentElement; e && e !== document.body; e = e.parentElement) if (e.scrollWidth > e.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(e).overflowX)) { const b = x.getBoundingClientRect(), v = e.getBoundingClientRect(); if (b.left < v.left || b.right > v.right) e.scrollLeft += b.left - v.left - (e.clientWidth - b.width) / 2; } });
  naarMidden(g); esMerk(gs);
  if (q) { q.classList.remove('flits'); void q.offsetWidth; q.classList.add('flits'); }
  return true;
}
function gaVermelding(a) {
  const [hid, n, v, u, noot] = a.dataset.es.split('|'), x = ((ACTS[hid] || {}).normen || []).find(y => y.n === n), w = x && x.v.find(y => y.v === v);
  ESDOEL = (w && w.p.find(p => p.u === u && String(p.noot || 0) === noot)) || null;
  RL.plekLos();   // het paneel houdt bij openen en sluiten de leesplek nog even vast; staat het adres er al, dan maakt geen hashchange dat los
  const hs = a.getAttribute('href'); if (decodeURIComponent(location.hash) === hs) ga(hs); else location.hash = hs;
}
function toonVerw(knop) {
  const k = knop.dataset.k, pk = 'v:' + k;
  if (RL.paneel.sleutel === pk) { closePanel(); return; }
  closePanel();
  const m = verwijsIndex()[k]; if (!m) return;
  const [hid, uid] = k.split('/'), doel = ACTS[hid], du = doel.eenheden.find(x => x.id === uid);
  const lt = doel.bwb || TEKST === 'nl' ? 'nl' : 'en';
  const lab = (a, u) => `${u.annex ? S[lt].annex : S[lt].art} ${numT(u, lt, a)}`;
  const groep = {}; [...m.keys()].forEach(bron => { const a = bron.split('/')[0]; (groep[a] || (groep[a] = [])).push(bron); });
  const volg = [doel.id, ...W.handelingen.map(a => a.id).filter(id => id !== doel.id)].filter(id => groep[id]);
  let b = `<p class="note">${esc(S[UI].verwUitleg)}</p>`;
  volg.forEach(aid => {
    const a = ACTS[aid];
    b += `<div class="rgrp">${esc(a === doel ? (a.bwb ? S[UI].hierR : S[UI].hierH) : kortVan(a))} · ${groep[aid].length}</div>`;
    groep[aid].forEach(bron => {
      const u = a.eenheden.find(x => x.id === bron.split('/')[1]), ti = L(u.titel, lt);
      b += `<div class="rf"><div class="rfh"><a href="#${bron}">${esc(lab(a, u))}</a>${ti ? `<span class="rft">${esc(zin(ti))}</span>` : ''}</div>${m.get(bron) ? `<div class="rfs">${esc(m.get(bron))}</div>` : ''}</div>`;
    });
  });
  const ti = L(du.titel, lt);
  openPanel(S[UI].verw, `${lab(doel, du)}${ti ? ' · ' + zin(ti) : ''}`, b, pk);
  markeerPanelKnop();
}
// ---------- zoeken in de tekst ----------
const ZK = { treffers: [], i: -1, q: '' };
function wisZoek() {
  document.querySelectorAll('#main mark.zk').forEach(m => m.replaceWith(document.createTextNode(m.textContent)));
  $('#main').normalize(); ZK.treffers = []; ZK.i = -1; ZK.q = ''; pasFilters();
}
// De zoekopdracht als patroon. Staat er een normnummer in ("119 472-2", "TS 119612"), dan tellen verschillen in witruimte, punt en
// streepje in dat nummer niet: ook "119 472 -2", "319.401" en "3191 22" (tikfout in 2024/2979). Anders letterlijk.
const letterlijk = q => q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const NORMNR = /(^|[^\d.,/-])(\d{3})[\s.]?(\d{3})(?![\d/]|[.,]\d)((?:\s?[-\u2010-\u2015\u2212]\s?\d{1,2}(?!\d))*)/;
function zoekRe(q) {
  const m = NORMNR.exec(q);
  if (!m) return new RegExp(letterlijk(q), 'gi');
  const [a, b] = [m[2], m[3]], voor = m.index + m[1].length, rand = x => letterlijk(x).replace(/\s+/g, '\\s+');
  const deel = (m[4].match(/\d+/g) || []).map(d => `\\s?[-\\u2010-\\u2015\\u2212]\\s?${d}`).join('');
  return new RegExp(`${rand(q.slice(0, voor))}(?:${a}[\\s.]?${b}|${a}${b[0]}\\s${b.slice(1)})${deel}${rand(q.slice(m.index + m[0].length))}`, 'gi');
}
// Is de hele zoekopdracht het nummer van een norm die in deze leesversie staat, dan telt elke schrijfwijze: "ISO 27001" vindt ook "EN ISO/IEC 27001:2022",
// "17065/2012" ook "17065:2012", "RFC 7515" ook "IETF 7515". Met een jaartal alleen dat jaartal, met een deel alleen dat deel. ETSI: zie NORMNR.
const STR = '[-\\u2010-\\u2015\\u2212]', NORMVRAAG = [
  [/^(?:(?:cen\s+)?en[\s-]*)?(?:iso|iec)(?:[\s/:-]*(?:iec|ieee|ts|tr|pas|en))*[\s-]*(?:norm\s*)?(\d{3,5})/i, ['ISO']],
  [/^(?:(?:cen|cenelec|clc)[\s/-]*)*(?:en|ts|tr)[\s-]*(4\d\d[\s.]?\d{3}|\d{5})/i, ['EN', 'CEN/TS', 'CEN/TR', 'ISO']],
  [/^(?:ietf[\s-]*)?rfc[\s-]*(\d{3,5})$/i, ['RFC']], [/^ietf\s*(\d{3,5})$/i, ['RFC']],
  [/^(?:nist\s+)?fips[\s-]*(?:pub[\s-]*)?(\d{3})/i, ['FIPS']],
  [/^itu[\s-]*(?:t[\s-]*)?([a-z]\.?\s?\d{1,4}(?:\.\d+)?)$/i, ['ITU-T']],
  [/^(\d{4,5}|4\d\d[\s.]?\d{3})(?=(?:-\d{1,2})?\s?[:;/]\s?(?:19|20)\d\d$)/, ['ISO', 'EN', 'CEN/TS', 'CEN/TR']],      // "17065:2012": alleen met een jaartal, anders letterlijk
];
// wat er in de tekst voor het nummer staat, per soort; [1] is leeg bij een los tweede nummer ("ISO/IEC 15408 and 18045")
const NORMVOOR = {
  ISO: '((?:\\bEN[\\s-]+)?\\b(?:ISO|IEC)(?:[/:](?:IEC|IEEE|TS|TR|PAS))*(?:\\s+(?:TS|TR|EN))?(?:[\\s-]norm(?:en)?|\\s+standards?)?[\\s-]+)?',
  EN: '((?:\\b(?:CEN|CENELEC)\\s+)?\\bEN[\\s-]+)?', TS: '((?:\\b(?:CEN|CLC|CENELEC)/)*\\bT[SR]\\s+)?',
  RFC: '((?:\\bIETF\\s+)?\\bRFC[\\s-]?|\\([‘\'“"„]?RFC[’\'”"]?\\)\\s+|\\bIETF\\s+)', FIPS: '(\\bFIPS[\\s-]+(?:PUB[\\s-]+)?)',
  'ITU-T': '(\\bITU-T\\s+(?:(?:Recommendation|Rec\\.?|Aanbeveling)\\s+)?)',
};
const NORMERVOOR = { ISO: /\b(?:ISO|IEC)\b[^.,;()]{1,40}\d\s+(?:and|en|or|of)\s+$/, EN: /\bEN[\s-]+4\d\d\s?\d{3}[^.,;()]{0,12}\s(?:and|en|or|of)\s+$/ };
function normRe(q) {
  for (const [re, soorten] of NORMVRAAG) {
    const m = re.exec(q); if (!m) continue;
    const r = /^(?:\s?[-\u2010-\u2015\u2212]\s?(\d{1,2})(?!\d))?(?:\s?[:;/]\s?((?:19|20)\d\d)|\s?\(((?:19|20)\d\d)\))?(?:[\s-](?:series|reeks))?$/i.exec(q.slice(m[0].length)); if (!r) continue;
    const jaar = r[2] || r[3], nr = m[1].toUpperCase().replace(soorten[0] === 'ITU-T' ? /[\s.]/ : /\D/g, ''), kaal = n => n.replace(/^\S+ /, '').replace(soorten[0] === 'ITU-T' ? '.' : / reeks$/, '');
    const er = Object.keys(W.normen || {}).filter(n => W.normen[n].g !== 'etsi' && soorten.includes(n.split(' ')[0]) && (kaal(n) === nr + (r[1] ? '-' + r[1] : '') || !r[1] && kaal(n).startsWith(nr + '-')));
    const per = [...new Set(er.map(n => n.split(' ')[0].replace(/^CEN\/T.$/, 'TS')))]; if (!per.length) continue;
    const cijfers = per[0] === 'ITU-T' ? nr[0] + '\\.' + letterlijk(nr.slice(1)) : nr.length === 6 ? `${nr.slice(0, 3)}\\s?${nr.slice(3)}` : nr;
    // na het nummer geen cijfer of letter; alleen bij FIPS staat er soms een letter tegenaan ("FIPS-140-2level 3")
    const na = (r[1] ? `\\s?${STR}\\s?${r[1]}` : '') + (per[0] === 'FIPS' ? `(?!\\d)${jaar ? `\\s?\\(${jaar}\\)` : ''}` : `${jaar ? `(?:\\s?:\\s?|[;/])${jaar}` : ''}(?![A-Za-z\\d])`);
    return per.map(p => [new RegExp(NORMVOOR[p] + cijfers + na, 'g'), NORMERVOOR[p]]);
  }
  return null;
}
// de plaatsen [begin, eind] van de treffers in een tekst
function zoeker(q) {
  const normen = normRe(q), re = normen || zoekRe(q);
  if (!normen) return t => [...t.matchAll(re)].map(m => [m.index, m.index + m[0].length]);
  return t => normen.flatMap(([r, ervoor]) => [...t.matchAll(r)].filter(m => m[1] || ervoor && !/[\w-]/.test(t[m.index - 1] || '') && ervoor.test(t.slice(Math.max(0, m.index - 80), m.index)))
    .map(m => [m.index, m.index + m[0].length])).sort((a, b) => a[0] - b[0]);
}
// treffers in de taal die nu niet in beeld is, geteld in de gegevens (dus zonder die tekst op te bouwen)
function anderTreffers(q, t) {
  if (TEKST === 'both' || ALLEEN_NL || HUIDIG.bwb) return 0;
  const vind = zoeker(q), tel1 = x => vind(plat(x)).length;
  let n = 0;
  HUIDIG.eenheden.forEach(u => { if (u.weg) return; n += tel1((u.titel || {})[t]); (u[t] || []).forEach(p => (p.b || []).flat().forEach(sg => { n += sg.tabel ? sg.tabel.flat(2).reduce((k, c) => k + (typeof c === 'string' ? tel1(c) : 0), 0) : tel1(sg.t); })); });
  HUIDIG.overwegingen.concat(...(HUIDIG.owWijz || []).map(w => w.overwegingen)).forEach(o => { n += tel1(o[t]); });
  return n;
}
function tel() { const el = $('#zkTel'); if (el) el.textContent = ZK.q ? (ZK.treffers.length ? `${ZK.i + 1}/${ZK.treffers.length}` : S[UI].geen) : ''; }
function zoek(q, spring) {
  wisZoek(); if (q.length < 3) return;
  document.querySelectorAll('details.ow:not(.begr)').forEach(ow => vulOwBlok(HUIDIG, ow));
  const vind = zoeker(q);
  const w = document.createTreeWalker($('#main'), NodeFilter.SHOW_TEXT, { acceptNode: n => n.parentElement.closest('.pop,button,summary,.sbar') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  const knopen = []; while (w.nextNode()) { const p = vind(w.currentNode.data); if (p.length) knopen.push([w.currentNode, p]); }
  knopen.forEach(([n, plekken]) => {
    const frag = document.createDocumentFragment(); let laatst = 0;
    plekken.forEach(([a, b]) => { frag.append(n.data.slice(laatst, a)); const mk = document.createElement('mark'); mk.className = 'zk'; mk.textContent = n.data.slice(a, b); frag.append(mk); ZK.treffers.push(mk); laatst = b; });
    frag.append(n.data.slice(laatst)); n.replaceWith(frag);
  });
  ZK.q = q; ZK.i = -1; pasFilters(); if (spring !== false) volgende(1);
}
function volgende(r) {
  if (!ZK.treffers.length) return;
  if (ZK.i >= 0) ZK.treffers[ZK.i].classList.remove('nu');
  ZK.i = (ZK.i + r + ZK.treffers.length) % ZK.treffers.length;
  const mk = ZK.treffers[ZK.i]; mk.classList.add('nu');
  for (let d = mk.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
  naarMidden(mk); tel();
}
// midden in het zichtbare deel onder de kopbalk (en onder het zoekveld op de telefoon)
function naarMidden(el) {
  const zk = document.body.classList.contains('zoek-open') ? $('#zoekbalk').getBoundingClientRect().bottom : RL.barOnder();
  const r = el.getBoundingClientRect();
  window.scrollTo(0, Math.max(0, scrollY + r.top - zk - (innerHeight - zk - r.height) / 2));
}

// ---------- navigatie ----------
// een link naar een bepaling die hier niet (meer) staat: zeg dat bovenaan in plaats van stil naar het begin te gaan
function nietGevonden(h, anker) {
  const a = /^(art|annex|rct)-([0-9a-z]+)/i.exec(anker), nl = UI === 'nl'; document.querySelectorAll('.nietgev').forEach(x => x.remove());
  const wat = a ? `${{ art: nl ? 'Artikel' : 'Article', annex: nl ? 'Bijlage' : 'Annex', rct: nl ? 'Overweging' : 'Recital' }[a[1].toLowerCase()]} ${a[2]}` : (nl ? 'De bepaling uit de link' : 'The provision in the link');
  const p = document.createElement('p'); p.className = 'let nietgev'; p.setAttribute('role', 'status');
  p.textContent = nl ? `${wat} staat niet in deze tekst van de ${kortVan(h)}. Zoek het artikel in de inhoudsopgave of met het zoekveld.` : `${wat} is not in this text of the ${kortVan(h)}. Find the article in the contents or with the search box.`;
  const b = $('#main .hkop .bron'); if (b) b.after(p);
}
function ga(hash, schuif) {
  const m = /^#?([^/]+)(?:\/(.+))?$/.exec(decodeURIComponent(hash || ''));
  const h = (m && ACTS[m[1]]) || HUIDIG || W.handelingen[0];
  if (h !== HUIDIG) render(h);
  if (m && m[2]) {
    let doel = document.getElementById(`${h.id}/${m[2]}`);
    if (!doel && /^rct-/.test(m[2])) {   // rct-15 in het eerste blok, rct-2024-1183-15 in het blok van het wijzigingsbesluit
      const w = (/^rct-(\d{4})-(\d+)-/.exec(m[2]) || []).slice(1).join('/');
      const ow = [...document.querySelectorAll('details.ow:not(.begr)')].find(d => (d.dataset.w || '') === w);
      if (ow) { ow.open = true; vulOwBlok(h, ow); doel = document.getElementById(`${h.id}/${m[2]}`); }
    }
    if (!doel) doel = document.getElementById(`${h.id}/${m[2].replace(/-[^-]+$/, '')}`);
    if (doel) {
      for (let d = doel.parentElement.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;   // een overweging in een dichtgeklapt blok
      const art = doel.closest('article.u') || doel;
      tocActief(art.id);
      if (schuif !== false) doel.scrollIntoView({ block: 'start' });
      if (naarVermelding(doel)) return void document.body.classList.remove('toc-open');
      // een letter uit het zoekveld (6(1)(f)): dat onderdeel in het midden en even gemarkeerd
      if (PUNT) { const l = [...doel.querySelectorAll('.lb')].find(x => x.textContent.trim().toLowerCase() === `(${PUNT})`); PUNT = null; if (l) { const q = l.closest('p') || l; naarMidden(q); q.classList.remove('flits'); void q.offsetWidth; q.classList.add('flits'); return void document.body.classList.remove('toc-open'); } }
      art.classList.remove('flits'); void art.offsetWidth; art.classList.add('flits');
    } else if (schuif !== false) { nietGevonden(h, m[2]); window.scrollTo(0, 0); }
  } else if (schuif !== false) window.scrollTo(0, 0);
  document.body.classList.remove('toc-open');
}
window.addEventListener('hashchange', () => ga(location.hash));
function sluitToc(focus) { document.body.classList.remove('toc-open'); $('#tocBtn').setAttribute('aria-expanded', 'false'); if (focus) $('#tocBtn').focus({ preventScroll: true }); }
document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('toc-open')) sluitToc($('#toc').contains(document.activeElement)); });
document.addEventListener('click', e => {
  const ek = e.target.closest('button.esk');
  if (ek) { toonEs(ek); return; }
  const vk0 = e.target.closest('button.vwknop');
  if (vk0) { toonVerbonden(vk0); return; }
  const hk = e.target.closest('#hknop,#hmob');
  if (hk) { if (HMENU) sluitHmenu(); else toonHmenu(hk); return; }
  if (HMENU) { const a = e.target.closest('.hmenu a'); if (a && RL.toets) HK_FOCUS = true; if (a || !e.target.closest('.hmenu')) sluitHmenu(); if (a) return; if (e.target.closest('.hmenu')) return; }
  const tab = e.target.closest('#acts button');
  if (tab) { location.hash = tab.dataset.h; return; }
  const tl = e.target.closest('#talen button');
  if (tl) { if (window.innerWidth <= 720) { zetTekst(RL.volgendeTaal(TEKST)); } else zetTekst(tl.dataset.t); return; }
  const pa = e.target.closest('#pbody a');
  if (pa && window.innerWidth <= 720) closePanel();
  const ea = e.target.closest('a[data-es]');
  if (ea && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) { e.preventDefault(); gaVermelding(ea); return; }
  // staat het adres er al, dan komt er geen hashchange: zelf de vastgehouden leesplek loslaten en springen (ook naar een dichte overweging)
  if (pa && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) { const hs = pa.getAttribute('href') || ''; if (hs.length > 1 && hs[0] === '#' && decodeURIComponent(location.hash) === decodeURIComponent(hs)) { e.preventDefault(); RL.plekLos(); ga(hs); } }
  const an = e.target.closest('button.andertaal');
  if (an) { zetTekst(an.dataset.t); RL.plekLos(); volgende(1); return; }
  const tk = e.target.closest('button.tlk');
  if (tk) { toonToel(tk); return; }
  const ok = e.target.closest('button.owk');
  if (ok) { toonOw(ok); return; }
  const uk = e.target.closest('button.uhk');
  if (uk) { toonUh(uk); return; }
  const tm = e.target.closest('button.tlmeer');
  if (tm) { const t = tm.previousElementSibling; const open = t.classList.toggle('clip'); tm.textContent = open ? S[UI].meer : S[UI].minder; return; }
  const vk = e.target.closest('button.verw');
  if (vk) { toonVerw(vk); return; }
  const tgh = e.target.closest('#toc .tgh');
  if (tgh) { const g = tgh.parentElement; g.classList.toggle('closed'); TOC_AUTO.delete(g); if (g.classList.contains('closed') && g.classList.contains('has-on')) TOC_DICHT.add(g); else TOC_DICHT.delete(g); return; }
  const tt = e.target.closest('#toc .toctools button');
  if (tt) { document.querySelectorAll('#toc .tg').forEach(g => g.classList.toggle('closed', tt.dataset.tt === 'dicht')); TOC_AUTO = new Set(); TOC_DICHT = new Set(); return; }
  if (e.target.closest('#helpBtn')) { if (RL.paneel.sleutel === 'hulp') closePanel(); else { closePanel(); openPanel(S[UI].hulpKop, S[UI].hulpTitel, hulpHtml(), 'hulp'); } return; }
  if (e.target.closest('#tocBtn')) { const open = document.body.classList.toggle('toc-open'); $('#tocBtn').setAttribute('aria-expanded', open); if (open && RL.toets) { const a = $('#toc a.ua.on') || $('#toc a, #toc button'); if (a) a.focus({ preventScroll: true }); } return; }
  // de lade met de inhoudsopgave (onder 1000 px): een tik ernaast sluit hem
  if (document.body.classList.contains('toc-open') && !e.target.closest('#toc')) sluitToc();
});
// opnieuw opbouwen op dezelfde leesplek: dezelfde bepaling blijft op dezelfde hoogte (niet dezelfde scrollhoogte, want EN, NL en
// EN+NL zijn niet even lang); overwegingen en begrippen die open stonden, blijven open
function herteken() {
  const open = [...document.querySelectorAll('#main details[open][id]')].map(d => d.id), plek = RL.plekHouden(), h = HUIDIG;
  const f = document.activeElement, fid = f && f.id && f.closest('#filterbar') ? f.id : null;   // de balk wordt opnieuw opgebouwd: de focus blijft op hetzelfde vinkje
  HUIDIG = null; render(h); RL.wijzMenu.herstel();
  if (fid) { const n = document.getElementById(fid); if (n) n.focus({ preventScroll: true }); }
  open.forEach(id => { const d = document.getElementById(id); if (!d) return;
    if (!d.classList.contains('begr')) { if (d.classList.contains('ow')) vulOwBlok(h, d); }   // elk blok zijn eigen overwegingen: van de wet of van een wijzigingsbesluit
    else if (!d.dataset.vol) { vulBegr(h, $('.begrin', d)); d.dataset.vol = 1; } d.open = true; });
  plek();
}
function zetTekst(t) {
  TEKST = t; RL.bewaarTekstTaal(t);
  if (t !== 'both' && t !== UI && !ALLEEN_NL) { UI = t; try { localStorage.setItem('taal', t); } catch (e) {} zetUI(); }
  document.querySelectorAll('#talen button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === t));
  herteken();
}
let ZKT = null;
$('#ga').addEventListener('input', e => { clearTimeout(ZKT); const v = e.target.value.trim(); ZKT = setTimeout(() => { tocZoek(v); (v.length >= 3 && !artikelDoel(v) ? zoek(v, false) : wisZoek()); }, 250); });
// artikelen in de inhoudsopgave die passen bij wat in het zoekveld staat: op nummer of op een woord uit de titel (zoals op de eIDAS-pagina)
function tocZoek(v) {
  const nav = $('#toc'); if (!nav) return;
  nav.querySelectorAll('a.ua.match, a.ua.exact, a.uk.match').forEach(a => a.classList.remove('match', 'exact'));
  const doel = v ? artikelDoel(v) : null, q = v.toLowerCase();
  const ms = doel ? [...nav.querySelectorAll(`a.ua[href="#${CSS.escape(HUIDIG.id + '/' + doel)}"]`)]
    : q.length >= 3 ? [...nav.querySelectorAll('a.ua, a.uk')].filter(a => { const t = a.querySelector('.t'); return t && t.textContent.toLowerCase().includes(q); }) : [];
  ms.forEach(a => { a.classList.add(doel ? 'exact' : 'match'); for (let g = a.closest('.tg'); g; g = g.parentElement.closest('.tg')) g.classList.remove('closed'); });
  const a = ms[0]; if (a && nav.offsetParent) nav.scrollTop = a.offsetTop - nav.clientHeight / 3;
}
RL.sneltoets(() => { const i = $('#ga'); return i && i.offsetParent ? i : null; });
// "6", "art. 6", "6(1)(f)", "artikel 6, lid 1, onder f", "4(10)", "bijlage II", "recital 47", "overweging 47"
// -> { art: eenheid in de inhoudsopgave, id: anker, punt: letter binnen het lid }
let PUNT = null;
function plekDoel(v) {
  const ov = /^(?:overweging|ov\.?|recital|rec\.?)\s*\(?(\d+[a-z]?)\)?$/i.exec(v.trim());
  if (ov) return HUIDIG.overwegingen.some(o => String(o.n) === ov[1]) ? { art: null, id: `rct-${ov[1]}` } : null;
  // "overweging 15 van 2024/1183", "recital 15 of Regulation (EU) 2024/1183": een overweging van een wijzigingsbesluit
  const ovw = /^(?:overweging|ov\.?|recital|rec\.?)\s*\(?(\d+[a-z]?)\)?,?\s*(?:van|of)?\s*(?:(?:verordening|regulation|richtlijn|directive)\s*)?(?:\(EU\)\s*)?(\d{4}\/\d+)$/i.exec(v.trim());
  if (ovw) { const w = (HUIDIG.owWijz || []).find(x => x.kort === ovw[2]); return w && w.overwegingen.some(o => String(o.n) === ovw[1]) ? { art: null, id: `rct-${owPref(w.kort)}${ovw[1]}` } : null; }
  const k = latNaarLetter(v.replace(/^(art(ikel|icle)?\.?|annex|bijlage)\s*/i, '').trim());
  const m = /^([0-9]+[a-z]{0,3}|[IVXL]+[A-Z]?)(?:\s*,?\s*(?:(?:lid|para(?:graph)?\.?|punt|point)\s*|\()(\d+[a-z]{0,3})\)?)?(?:\s*,?\s*(?:(?:onderdeel|onder|sub|punt|point)\s*\(?|\()([a-z]{1,4})\)?)?$/i.exec(k);
  if (!m) return null;
  const u = [`art-${m[1].toLowerCase()}`, `annex-${m[1].toUpperCase()}`].map(id => HUIDIG.eenheden.find(x => x.id === id && !x.weg)).find(Boolean);
  if (!u) return null;
  const p = m[2] && [...(u.en || []), ...(u.nl || [])].find(x => x.k !== 'x' && String(x.n || '').toLowerCase() === m[2].toLowerCase());
  return { art: u.id, id: p ? `${u.id}-${p.k === 'd' ? 'def-' : ''}${p.n}` : u.id, punt: m[3] ? m[3].toLowerCase() : null };
}
const artikelDoel = v => { const d = plekDoel(v); return d && (d.art || d.id); };
// zoeken op de telefoon: het vergrootglas opent het zoekveld onder de kopbalk; Sluiten of Escape wist en sluit
function zoekBalk(open) {
  document.body.classList.toggle('zoek-open', open);
  $('#zkBtn').setAttribute('aria-expanded', open);
  if (open) { document.documentElement.style.setProperty('--zk-top', RL.barOnder() + 'px'); $('#ga').focus(); }
}
function sluitZoekBalk() {
  const i = $('#ga'); i.value = ''; wisZoek(); tocZoek('');
  if (document.body.classList.contains('zoek-open')) { zoekBalk(false); $('#zkBtn').focus({ preventScroll: true }); }
}
$('#zkBtn').addEventListener('click', () => { if (document.body.classList.contains('zoek-open')) sluitZoekBalk(); else zoekBalk(true); });
$('#zkSluit').addEventListener('click', sluitZoekBalk);
$('#ga').addEventListener('keydown', e => {
  if (e.key === 'Escape') { const open = document.body.classList.contains('zoek-open'); if (open) sluitZoekBalk(); else { e.target.value = ''; wisZoek(); tocZoek(''); e.target.blur(); } e.stopPropagation(); return; }
  if (e.key !== 'Enter') return;
  const v = e.target.value.trim(); if (!v) return;
  const d = plekDoel(v);
  if (d) { PUNT = d.punt || null; const hs = `#${HUIDIG.id}/${d.id}`; if (decodeURIComponent(location.hash) === hs) ga(hs); else location.hash = hs; e.target.value = ''; wisZoek(); tocZoek(''); return; }
  if (ZK.q === v && ZK.treffers.length) volgende(e.shiftKey ? -1 : 1); else zoek(v);
});

// ---------- hulp: knop (?) in de kopbalk, zoals op de eIDAS-pagina ----------
function hulpHtml() {
  const nl = UI === 'nl', H = W.handelingen;
  const li = (k, t) => `<li><b>${k}.</b> ${t}</li>`;
  // Nederlandse regelingen (Handelsregister) hebben geen overwegingen: de hulp noemt ze alleen als ze er zijn
  const ow = H.some(h => h.overwegingen.length), bwb = HUIDIG && HUIDIG.bwb;
  const uh = H.some(h => h.eenheden.some(e => (e.uh || []).length));   // artikelen met een knop "Uitvoeringshandelingen"
  const es = H.some(h => (h.normen || []).length);   // handelingen die een norm noemen
  const iso = H.some(h => (h.normen || []).some(x => x.g === 'iso' || x.g === 'codes'));
  const erbij = [ow ? (nl ? 'overwegingen' : 'recitals') : W.toel ? (nl ? 'de toelichting' : 'the explanatory notes') : '', uh ? (nl ? 'uitvoeringshandelingen' : 'implementing acts') : '', es ? (nl ? 'normen' : 'standards') : ''].filter(Boolean).join(', ');
  const r = [], snel = [
    nl ? li('Een bepaling vinden', `Druk op <kbd>/</kbd> of tik op het zoekveld en typ een artikel, zoals 6 of ${HUIDIG && HUIDIG.bwb ? '18 lid 1' : '6 lid 1 onder f'}, of een woord. Enter gaat erheen.`) : li('Find a provision', `Press <kbd>/</kbd> or tap the search box and type an article, such as 6 or ${bwb ? '18(1)' : '6(1)(f)'}${ow ? ', a recital (recital 47)' : ''}, or a word. Press Enter to go there.`),
    nl ? li('De context bekijken', `De knoppen rechts boven een artikel openen ernaast wat erbij hoort, zoals ${erbij ? erbij + ' of ' : ''}verwijzingen. Een begrip met een stippellijn toont zijn definitie.`) : li('See the context', `The buttons at the top right of an article open what belongs to it alongside, such as ${erbij ? erbij + ' or ' : ''}references. A term with a dotted underline shows its definition.`),
    nl ? li('Citeren', 'Klik op het aanhalingsteken onder het nummer van een lid en kopieer de vindplaats, met of zonder tekst.') : li('Cite', 'Click the quotation mark below a paragraph number and copy the reference, with or without the text.'),
  ];
  // Wat automatisch is gecontroleerd en wat een inschatting is. Elke zin is waar voor deze pagina: test_tekst.py vergelijkt de artikelen, behalve een eigen
  // consolidatie, Nederlandse wetgeving en Nederlandse bronnen zonder artikelnummers (nl_ongelezen, naar_lezer.py); test_links.py en test_definities.py lezen alles.
  const eigen = H.some(h => h.eigen && h.eigen.length), nlDeels = H.some(h => h.nl_ongelezen);
  const controle = H.some(h => h.bwb) ? [
    li('Automatisch gecontroleerd', 'Bij elke bouw van de site: elke link in de tekst, op dezelfde wet en hetzelfde artikel als in de officiële bron; elk begrip met een stippellijn, op de definitie die daar geldt. Bij twijfel staat er geen stippellijn. De tekst zelf wordt niet woord voor woord vergeleken.'),
    ...(W.toel ? [li('Een inschatting', 'Welke toelichting bij een artikel hoort. Dat leidt een script af uit artikelnummers en koppen, en het is niet officieel.')] : []),
    li('Een controle kan iets missen', 'De officiële tekst geldt.'),
  ] : [
    nl ? li('Automatisch gecontroleerd', `Bij elke bouw van de site: de tekst van de artikelen, woord voor woord tegen de officiële bron${nlDeels ? ' (de Nederlandse tekst voor een deel)' : ''}${eigen ? ', behalve onze eigen consolidatie' : ''}; elke link in de tekst, op de juiste wet en het juiste artikel (buiten deze site opent meestal de hele wet); elk begrip met een stippellijn, op de definitie die daar geldt${uh ? '; elke uitvoeringshandeling bij een artikel, op de grondslag in haar aanhef' : ''}${es ? '; elke norm, op nummer, versie en vindplaats in de officiële bron, in beide talen' : ''}. Bij twijfel staat er geen link${uh ? ', uitvoeringshandeling' : ''} of stippellijn.`)
      : li('Checked automatically', `Every time the site is built: the text of the articles, word for word against the official source${nlDeels ? ' (the Dutch text in part)' : ''}${eigen ? ', except our own consolidation' : ''}; every link in the text, for the right act and the right article (outside this site, usually the whole act opens); every term with a dotted underline, for the definition that applies there${uh ? '; every implementing act shown with an article, against the legal basis in its preamble' : ''}${es ? '; every standard, for its number, version and place in the official source, in both languages' : ''}. If in doubt, there is no link${uh ? ', implementing act' : ''} or underline.`),
    ...(H.some(h => h.eenheden.some(e => e.ow)) ? [nl ? li('Een inschatting', 'Welke overwegingen bij een artikel horen. Dat is met hulp van AI bepaald en niet officieel.') : li('An estimate', 'Which recitals belong to an article. This was worked out with the help of AI and is not official.')] : []),
    nl ? li('Een controle kan iets missen', 'De officiële tekst geldt.') : li('A check can miss something', 'The official text prevails.'),
  ];
  if (H.length > 1) r.push(nl ? li('Handelingen', 'De knoppen bovenin wisselen tussen de handelingen van deze leesversie. Zijn er meer uitvoeringshandelingen, dan staan die in een menu, ingedeeld naar soort, met een kort onderwerp en (vanaf elf) een zoekveld. Op een telefoon staat alles achter één knop met de naam en het aantal andere handelingen.') : li('Acts', 'The buttons at the top switch between the acts in this reading version. If there are several implementing acts, they are in a menu, grouped by type, with a short subject and (from eleven) a search field. On a phone they are behind one button with the name and the number of other acts.'));
  if (!ALLEEN_NL) r.push(nl ? li('Taal', 'Met EN, NL en EN+NL kies je de taal van de wettekst. EN+NL zet beide talen naast elkaar, elk lid op dezelfde hoogte. De keuze geldt voor alle leesversies op de site.') : li('Language', 'EN, NL and EN+NL choose the language of the legal text. EN+NL puts both side by side, each paragraph at the same height. The choice applies to every reading version on the site.'));
  r.push(nl ? li('Citeren', HUIDIG && HUIDIG.bwb ? 'Klik op het aanhalingsteken onder het nummer van een lid of onderdeel. Je kiest de korte notatie (art. 18 lid 1 onderdeel a Hrw) of de officiële (artikel 18, eerste lid, onderdeel a, van de Handelsregisterwet 2007), eventueel een onderdeel, en of de tekst erbij moet.' : 'Klik op het aanhalingsteken onder het nummer van een lid of definitie. Je kiest de korte, de officiële Nederlandse of de Engelse notatie, eventueel een onderdeel, en of de tekst erbij moet.')
    : li('Citing', 'Click the quotation mark below the number of a paragraph or definition. Choose the short or official Dutch notation' + (HUIDIG && HUIDIG.bwb ? '' : ' or the English one') + ', optionally a point, and whether to include the text.'));
  r.push(nl ? li('Zoeken', 'Het zoekveld zoekt in de tekst van het open tabblad en telt de treffers. Enter gaat naar de volgende treffer, Shift+Enter naar de vorige, Esc wist. Artikelen met een treffer of met het woord in de titel krijgen een rand in de inhoudsopgave. Staat het woord alleen in de andere taal, dan zegt de knoppenbalk dat. Met de knop "Alleen artikelen met treffer" verdwijnen de andere artikelen. Met <kbd>/</kbd> sta je direct in het zoekveld. Op een smal scherm opent het vergrootglas bovenin het zoekveld.') : li('Search', 'The search box searches the text of the open tab and counts the hits. Enter goes to the next hit, Shift+Enter to the previous one, Esc clears. Articles with a hit, or with the word in their title, get a border in the contents. If the word occurs only in the other language, the button bar says so. "Only articles with a hit" hides the other articles. Press <kbd>/</kbd> to jump to the search box. On a narrow screen the magnifier at the top opens the search box.'));
  r.push(nl ? li('Naar een artikel', `Typ een artikel (${bwb ? '18 lid 1' : '13a, 6 lid 1 onder f'})${ow ? ', een overweging (overweging 47) of een bijlage (bijlage II)' : ''} in het zoekveld en druk op Enter.`) : li('Go to an article', `Type an article (${bwb ? '18(1)' : '13a, 6(1)(f)'})${ow ? ', a recital (recital 47) or an annex (Annex II)' : ''} in the search box and press Enter.`));
  r.push(nl ? li('Knoppenbalk', 'De balk onder de kop blijft staan tijdens het lezen. Een knop met een vinkje staat aan. "Definities" zet de onderstreping van begrippen aan of uit. Daarboven staat de opbouw van de handeling: een vak per hoofdstuk en een streepje per artikel; een klik gaat erheen.') : li('Button bar', 'The bar below the heading stays in place while you read. A button with a tick is on. "Definitions" turns the underlining of defined terms on or off. Above it is the structure of the act: a box per chapter and a stripe per article; click to go there.'));
  r.push(nl ? li('Inhoudsopgave', 'Klik op een hoofdstuk of afdeling om die in of uit te klappen, of gebruik Alles dicht en Alles open. Op een smal scherm opent de knop linksboven de inhoudsopgave; Escape of een tik ernaast sluit hem.') : li('Contents', 'Click a chapter or section to fold it in or out, or use Collapse all and Expand all. On a narrow screen the button at the top left opens the contents; Escape or a tap outside closes them.'));
  if (H.some(h => h.begrippen && h.begrippen.length)) r.push(nl ? li('Begrippen', 'Een gedefinieerd begrip heeft een stippellijn, de eerste keer in elk lid. Wijs het aan (op een telefoon: tik erop, met het toetsenbord: Enter) voor de definitie. De lijst van alle begrippen staat boven de tekst.') : li('Definitions', 'A defined term has a dotted underline the first time it appears in a paragraph. Point at it (on a phone: tap it; with the keyboard: press Enter) to see the definition. The list of all definitions is above the text.'));
  r.push(nl ? li('Verwezen vanuit', 'De knop bij een artikel toont rechts waar de tekst naar dat artikel verwijst, ook vanuit de andere handelingen.') : li('Referred to from', 'The button at an article shows on the right where the text refers to that article, also from the other acts.'));
  if (uh) r.push(nl ? li('Uitvoeringshandelingen', 'De knop bij een artikel toont rechts de handelingen in deze leesversie die dat artikel in hun aanhef als grondslag noemen, met de grondslag letterlijk uit de aanhef. Een klik op de naam opent de handeling.') : li('Implementing acts', 'The button at an article shows on the right the acts in this reading version that name that article as a legal basis in their preamble, with the legal basis quoted from the preamble. Click the name to open the act.'));
  if (es) r.push(nl ? li('Normen', `De knop in de balk toont rechts alle normen die de open handeling noemt, per organisatie; de knop bij een artikel of bijlage alleen die van dat deel. Per versie zie je waar hij staat, en welke andere handelingen dezelfde norm noemen. Een klik op een vindplaats gaat naar de vermelding, een link opent de norm bij de organisatie zelf. Zoeken op een normnummer let niet op de schrijfwijze: ISO 27001 vindt ook ISO/IEC 27001:2022, en 119 472-2 ook 119 472 -2.${iso ? ' ' + isoBron('nl') : ''}`)
    : li('Standards', `The button in the bar shows on the right every standard named in the open act, by organisation; the button at an article or annex shows only those in that part. For each version you see where it is named, and which other acts name the same standard. Click a place to go to the mention, or a link to open the standard at the organisation itself. Searching for a standard number ignores the way it is written: ISO 27001 also finds ISO/IEC 27001:2022, and 119 472-2 also finds 119 472 -2.${iso ? ' ' + isoBron('en') : ''}`));
  if (W.toel) r.push(li(nl ? 'Toelichting' : 'Explanatory notes', nl ? 'De knop bij een artikel toont rechts de passages uit de toelichting bij dat artikel, nieuwste eerst, met een link naar officielebekendmakingen.nl.' : 'The button at an article shows on the right the passages from the explanatory notes on that article, newest first, with a link to officielebekendmakingen.nl.'));
  if (H.some(h => h.gewijzigd)) r.push(nl ? li('Wijzigingen', 'De knop "Wijzigingen" opent drie vinkjes. "Gewijzigde tekst markeren" zet een streep bij ingevoegde (doorgetrokken, groenblauw), gewijzigde (gestreept, oranje) en gerectificeerde (gestippeld, paars) tekst; het label boven het artikel zegt welke wijziging het is. "Geschrapte tekst tonen" laat de oude tekst zien, doorgehaald. "Alleen gewijzigde artikelen" toont alleen ingevoegde en gewijzigde artikelen.') : li('Amendments', 'The "Amendments" button opens three tick boxes. "Mark amended text" puts a bar next to inserted (solid, teal), amended (dashed, orange) and corrected (dotted, purple) text; the label above the article names the amendment. "Show deleted text" shows the old text, struck through. "Amended articles only" shows only inserted and amended articles.'));
  if (H.some(h => h.eigen && h.eigen.length)) r.push(nl ? li('Eigen consolidatie', 'Een blauwe melding zegt welke wijzigingen deze leesversie zelf heeft verwerkt. Dat is geen officiële tekst. Met de knop "Alleen officiële tekst" zie je alleen de officiële consolidatie.') : li('Own consolidation', 'A blue notice says which amendments this reading version has incorporated itself. That is not an official text. The "Official text only" button shows the official consolidated version only.'));
  r.push(nl ? li('Toetsenbord', 'De eerste Tab gaat naar "Naar de tekst". Een paneel, menu of popup dat je met het toetsenbord opent, krijgt de focus. In een menu werken de pijltjes; Escape sluit en zet je terug op de knop.') : li('Keyboard', 'The first Tab goes to "Skip to the text". A panel, menu or popup opened with the keyboard receives focus. Arrow keys move through a menu; Escape closes it and returns you to the button.'));
  r.push(nl ? li('Andere wetgeving', 'De naam van de wet in de kopbalk opent een menu met alle leesversies van de site.') : li('Other legislation', 'The name of the law in the top bar opens a menu with every reading version on the site.'));
  return `<ul class="helpl">${snel.join('')}</ul><ul class="helpl helpc">${controle.join('')}</ul><details class="helpm"><summary>${nl ? 'Alle functies' : 'All features'}</summary><ul class="helpl">${r.join('')}</ul></details>` + RL.feedbackHulp();
}

// ---------- begrip tonen ----------
// definitie bij aanwijzen met de muis (op een aanraakscherm bij tikken): RL.definities in bouw/gedeeld/gedeeld.js
function termHtml(el) {
  const h = ACTS[el.dataset.h], t = el.dataset.t, d = h.begrippen[+el.dataset.i];
  if (!d) return '';
  const u = h.eenheden.find(x => x.id === d.id);
  let tekst = defTekst(h, d, t);
  if (tekst.length > 700) tekst = tekst.slice(0, 700) + '…';
  const waar = defWaar(h, d, t, u);
  const p = tekst.indexOf(d.term), e = p + d.term.length;     // het begrip vet, als het tussen aanhalingstekens staat
  const dd = !tekst ? `<b>${esc(d.term)}</b>` : p > 0 && /[‘„“”"']/.test(tekst[p - 1]) ? `${esc(tekst.slice(0, p))}<b>${esc(d.term)}</b>${esc(tekst.slice(e))}` : esc(tekst);
  return `<div class="dk"><span>${esc(S[UI].defHier)} ${esc(kortVan(h))}</span><span style="color:var(--faint);font-weight:500">${t.toUpperCase()}</span></div><div class="dd" lang="${t}">${dd}</div>${elders(h, d, t)}<div class="dsrc"><a href="#${defAnker(h, d)}">${esc(waar)} →</a></div>`;
}
// ---------- begrip elders: overgenomen uit een andere wet, of ook elders gedefinieerd (site/begrippen.json, bouw/begrippen.py) ----------
// Alleen in openbare leesversies en alleen voor definities in de hoofdtekst. begrippen.json laadt bij de eerste popup;
// daarna tekent de open popup zich opnieuw.
const BW = {
  en: { van: 'Taken from', verw: 'Refers to', ook: 'Also defined in', meer: n => `+${n} more`, kaart: 'Compare on the terms map' },
  nl: { van: 'Overgenomen uit', verw: 'Verwijst naar', ook: 'Ook gedefinieerd in', meer: n => `+${n} meer`, kaart: 'Vergelijk op de begrippenkaart' },
};
let BGR = null;   // null: niet geladen; 'laden'; of {idx, wetten}
function laadBegrippen() {
  if (BGR || !openbaar()) return;
  BGR = 'laden';
  fetch('../begrippen.json').then(r => { if (!r.ok) throw 0; return r.json(); }).then(j => {
    const idx = {}, wetten = Object.fromEntries((j.wetten || []).map(w => [w.m, w]));
    j.begrippen.forEach(g => g.defs.forEach(x => { idx[x.m + '|' + x.a] = { g, x }; }));
    BGR = { idx, wetten };
    if (DEFPOP.voor) DEFPOP.toon(DEFPOP.voor);
  }).catch(() => { BGR = { idx: {}, wetten: {} }; });
}
function elders(h, d, t) {
  if (!BGR) laadBegrippen();
  if (!BGR || BGR === 'laden' || !h.hoofd) return '';
  const hier = hierMap(), r = BGR.idx[hier + '|' + defAnker(h, d)];
  if (!r) return '';
  const nl = UI === 'nl', W = BW[UI];
  const naam = m => { const w = BGR.wetten[m]; return w ? (w.afk[UI] || w.afk.en) : m; };
  const pad = (m, a) => m === hier ? `#${a}` : `../${m}/#${a}`;
  const regels = [];
  const v = r.x.van;
  if (v) {
    const plek = v.na ? (nl ? ` art. ${v.na}${v.p ? `, punt ${v.p}` : ''}` : ` Art. ${v.na}${v.p ? `, point (${v.p})` : ''}`) : '';
    const bron = v.m ? naam(v.m) : (nl ? v.h.replace(/^Regulation /, 'Verordening ').replace(/^Directive /, 'Richtlijn ').replace(/^Decision /, 'Besluit ').replace(/ No /, ' nr. ') : v.h);
    const tekst = esc(bron + plek);
    regels.push(`<div><span>${esc(v.s ? W.verw : W.van)}</span> ${v.m && v.a ? `<a href="${pad(v.m, v.a)}">${tekst}</a>` : tekst}</div>`);
  }
  // andere wetten met hetzelfde begrip (eigen definities eerst, de bron van een overname niet nog eens)
  const ander = [...new Map(r.g.defs.filter(x => x.m !== hier && !(v && v.m === x.m)).map(x => [x.m, x])).values()];
  if (ander.length) {
    const max = 5, links = ander.slice(0, max).map(x => `<a href="${pad(x.m, x.a)}">${esc(naam(x.m))}</a>`).join(', ');
    regels.push(`<div><span>${esc(W.ook)}</span> ${links}${ander.length > max ? ` ${esc(W.meer(ander.length - max))}` : ''}</div>`);
  }
  if (!regels.length) return '';
  const sl = encodeURIComponent(r.g.en.toLowerCase().replace(/\s+/g, '-'));
  return `<div class="del">${regels.join('')}<a class="delk" href="../begrippen/#${sl}">${esc(W.kaart)} →</a></div>`;
}
const DEFPOP = RL.definities({ kies: '.term', vul: termHtml, aan: () => DEFS, boven: () => { const f = $('#filterbar'); return f && f.offsetParent ? Math.max(RL.barOnder(), f.getBoundingClientRect().bottom) : RL.barOnder(); } });
document.body.classList.toggle('nodefs', !DEFS);

// ---------- citeren ----------
// EU-wetgeving zoals op de eIDAS-pagina: kort (NL), officieel (NL), Engels.
// Nederlandse wetgeving: kort ("art. 18 lid 1 onderdeel a Hrw", zoals de generator van de Leidraad voor juridische auteurs 2025) en officieel volgens de Aanwijzingen voor de regelgeving
// ("artikel 18, eerste lid, onderdeel a, van de Handelsregisterwet 2007"); geen Engelse notatie, want er is geen officiële Engelse titel.
// In de korte notatie staat de korte naam alleen als die gangbaar is (één woord, zoals Hrw of AMLR); anders de citeertitel.
const CW = {
  en: { titel: 'Cite', notatie: 'Format', onderdeel: 'Point', tekst: 'Text', alleen: 'Reference only', met: 'With text', geenTekst: 'No text in this language',
        kopieer: 'Copy', ok: 'Copied', mislukt: 'Copying failed, select the text above', knop: 'Cite this provision',
        kortNl: 'Short (NL)', offNl: 'Official (NL)', kort: 'Short', off: 'Official', heelLid: 'whole paragraph', heelPunt: 'whole point', heelArt: 'whole article', lid: 'para.', punt: 'point', ond: 'point' },
  nl: { titel: 'Citeren', notatie: 'Notatie', onderdeel: 'Onderdeel', tekst: 'Tekst', alleen: 'Alleen vindplaats', met: 'Met tekst', geenTekst: 'Geen tekst in deze taal',
        kopieer: 'Kopiëren', ok: 'Gekopieerd', mislukt: 'Kopiëren lukte niet, selecteer de tekst hierboven', knop: 'Citeer deze bepaling',
        kortNl: 'Kort (NL)', offNl: 'Officieel (NL)', kort: 'Kort', off: 'Officieel', heelLid: 'heel lid', heelPunt: 'heel punt', heelArt: 'heel artikel', lid: 'lid', punt: 'punt', ond: 'onderdeel' }
};
const RANG = ['', 'eerste', 'tweede', 'derde', 'vierde', 'vijfde', 'zesde', 'zevende', 'achtste', 'negende', 'tiende', 'elfde', 'twaalfde', 'dertiende',
  'veertiende', 'vijftiende', 'zestiende', 'zeventiende', 'achttiende', 'negentiende', 'twintigste'];
const lidVoluit = n => /^\d+$/.test(n) && RANG[+n] ? RANG[+n] + ' lid' : 'lid ' + n;   // ingevoegd lid (2a): "lid 2a"
const platCite = t => String(t || '').replace(/[^]*([^]*)/g, '$1').replace(/[-]/g, '').replace(/\s*\{fn:[^}]*\}/g, '').replace(/\s*\{noot:\d+\}/g, '').replace(AFB, ' ');
// tekst van een lid of van één onderdeel daarin; stijl van de letters: (a) Engels, a) EU in het Nederlands, a. Nederlandse wetgeving
function citeTekst(P, pt, stijl) {
  if (!P || !P.b) return '';
  let aan = !pt, d0 = 0; const regels = [];
  P.b.flat().forEach(sg => {
    if (pt) {
      if (!aan && sg.l === pt && sg.d === 1) { aan = true; d0 = sg.d; }
      else if (aan && sg.l && sg.d <= d0 && sg.l !== pt) aan = false;
      else if (aan && !sg.l && (sg.d || 0) < d0) aan = false;
    }
    if (!aan) return;
    const lab = sg.l ? (sg.w || STREEP.test(sg.l) ? sg.l + ' ' : stijl === 'en' ? '(' + sg.l + ') ' : stijl === 'bwb' ? sg.l + '. ' : sg.l + ') ') : '';
    regels.push('  '.repeat(Math.max(0, (sg.d || 0) - (pt ? 1 : 0))) + lab + platCite(sg.t));
  });
  return regels.join('\n');
}
// het lid waarin een definitie staat: het eerste lid boven de definities
function lidVanDef(arr, j) {
  for (let k = j - 1; k >= 0; k--) { const q = arr[k]; if (q && q.k !== 'd' && q.k !== 'x') return q.n || ''; }
  return '';
}
function citeCtx(b) {
  const h = W.handelingen.find(x => x.id === b.dataset.ch); if (!h) return null;
  const u0 = h.eenheden.find(x => x.id === b.dataset.cu), u = u0 && zichtbaar(u0); if (!u) return null;
  const taal = b.dataset.ct, i = +b.dataset.ci, p = (u[taal] || [])[i]; if (!p) return null;
  const w = CW[UI], def = p.k === 'd', bwb = !!h.bwb, num = u.num || '', numNl = numT(u, 'nl', h);
  const P = f => bwb ? p : ((f === 'en' ? u.en : u.nl) || [])[i] || null;
  const nrs = f => { const q = P(f) || p, arr = (bwb ? u[taal] : f === 'en' ? u.en : u.nl) || []; return { n: q.n || '', lid: def ? lidVanDef(arr, i) : (q.n || '') }; };
  const onderdelen = []; (p.b || []).flat().forEach(sg => { if (sg.l && !sg.w && sg.d === 1 && !STREEP.test(sg.l)) onderdelen.push(sg.l); });
  const nlNaam = L(h.naam, 'nl'), enNaam = L(h.naam, 'en');
  const gangbaar = /^[A-Z][A-Za-z]*\d*$/.test(h.kort || '');
  const bijl = (woord, sep) => woord + (num ? sep + num : '');
  let str;
  if (bwb) {
    const kortNaam = gangbaar ? h.kort : nlNaam, lidw = /besluit/i.test(nlNaam) ? 'het ' : 'de ';
    str = (f, pt) => {
      const { n, lid } = nrs(f), od = def ? n : pt, sub = def ? pt : '';
      if (f === 'off') {
        const d = [u.annex ? bijl('bijlage', ' ') : 'artikel ' + num];
        if (lid) d.push(lidVoluit(lid));
        if (od) d.push('onderdeel ' + od + (sub ? ', onder ' + sub : ''));
        return d.join(', ') + (d.length > 1 ? ', ' : ' ') + (u.annex ? 'bij ' : 'van ') + lidw + nlNaam;
      }
      return (u.annex ? bijl('bijlage', ' ') : 'art. ' + num) + (lid ? ' lid ' + lid : '') + (od ? ' onderdeel ' + od : '') + (sub ? ', onder ' + sub : '') + ' ' + kortNaam;
    };
  } else {
    const kortNaam = /^\d/.test(h.kort || '') ? nlNaam.replace(/\s*\((?:EU|EG|EEG|Euratom)\)/, '').replace(/^./, c => c.toLowerCase()) : kortVan(h, 'nl');
    str = (f, pt) => {
      const { n, lid } = nrs(f);
      if (f === 'en') {
        if (u.annex) return (n ? `point ${n}${pt ? '(' + pt + ')' : ''} of ` : (pt ? `point (${pt}) of ` : '')) + bijl('Annex', ' ') + ' to ' + enNaam;
        let r = `Article ${num}` + (lid ? `(${lid})` : '');
        if (def) r += `, point (${n})${pt ? '(' + pt + ')' : ''},`; else if (pt) r += `, point (${pt}),`;
        return r + ' of ' + enNaam;
      }
      if (f === 'off') {
        if (u.annex) { const x = (n ? `, punt ${n}` : '') + (pt ? `, punt ${pt})` : ''); return bijl('bijlage', ' ') + x + (x ? ', bij ' : ' bij ') + nlNaam; }
        const x = (lid ? `, lid ${lid}` : '') + (def ? `, punt ${n}` : '') + (pt ? `, punt ${pt})` : '');
        return `artikel ${numNl}` + x + (x ? ', van ' : ' van ') + nlNaam;
      }
      if (u.annex) return bijl('bijlage', ' ') + (n ? ` punt ${n}` : '') + (pt ? ` onder ${pt}` : '') + ' ' + kortNaam;
      return `artikel ${numNl}` + (lid ? ` lid ${lid}` : '') + (def ? ` punt ${n}` : '') + (pt ? ` onder ${pt}` : '') + ' ' + kortNaam;
    };
  }
  const kop = `${kortVan(h)} · ${u.annex ? S[UI].annex : S[UI].art} ${numT(u, UI, h)}` + (p.n ? `, ${def ? (bwb ? w.ond : w.punt) : w.lid} ${p.n}` : '');
  return {
    kop, onderdelen, str,
    heel: def ? w.heelPunt : p.n ? w.heelLid : w.heelArt,
    notaties: bwb ? [['kort', w.kort], ['off', w.off]] : [['kort', w.kortNl], ['off', w.offNl], ['en', 'English']],
    ptLabel: bwb ? (f, x) => x : null,
    heeftTekst: f => !!(P(f) && P(f).b),
    txt: (f, pt) => citeTekst(P(f), pt, bwb ? 'bwb' : f === 'en' ? 'en' : 'nl')
  };
}
CITE = RL.citeer({ ctx: citeCtx, woorden: () => CW[UI], boven: () => { const f = $('#filterbar'); return f && f.offsetParent ? Math.max(RL.barOnder(), f.getBoundingClientRect().bottom) : RL.barOnder(); }, voorOpenen: () => DEFPOP.verberg() });

// ---------- start ----------
// alles buiten de tekst dat de taal van de knoppen volgt; opnieuw bij een andere taalkeuze
function zetUI() {
document.documentElement.lang = UI;
$('#ga').placeholder = s('zoek');
$('#toc').setAttribute('aria-label', s('contents'));
{ const nl = UI === 'nl', zet = (sel, en, n) => { const e = $(sel); if (e) e.setAttribute('aria-label', nl ? n : en); };
  zet('#ga', 'Search or go to article', 'Zoeken of naar een artikel'); zet('#tocBtn', 'Contents', 'Inhoud');
  zet('#acts', 'Acts', 'Handelingen'); zet('#talen', 'Language of the text', 'Taal van de tekst'); zet('#zkBtn', 'Search', 'Zoeken');
  $('#zkSluit').textContent = nl ? 'Sluiten' : 'Close'; }
$('#themeBtn').setAttribute('aria-label', UI === 'nl' ? 'Licht of donker' : 'Light or dark');
{ const hb = $('#helpBtn'); if (hb) { hb.setAttribute('aria-label', S[UI].hulpTitel); hb.title = S[UI].hulpTitel; } }
{ const hb = $('.homebtn'); if (hb) { const t = UI === 'nl' ? 'Readable Law: alle wetgeving' : 'Readable Law: all legislation'; hb.title = t; hb.setAttribute('aria-label', t); } }
{ const wk = $('#wissel'); if (wk && L(W.titel, UI)) wk.querySelector('b').textContent = L(W.titel, UI); if (wk) wk.title = UI === 'nl' ? 'Andere wetgeving' : 'Other legislation'; } $('#pclose').setAttribute('aria-label', UI === 'nl' ? 'Sluiten' : 'Close');
}
zetUI();
if (ALLEEN_NL) { const tl = $('#talen'); if (tl) tl.hidden = true; }
document.querySelectorAll('#talen button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === TEKST));
ga(location.hash || '#' + W.handelingen[0].id, !!location.hash);
})();
