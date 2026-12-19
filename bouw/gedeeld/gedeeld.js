// Gedeeld door de eIDAS-pagina (bouw/interface/) en de algemene lezer (bouw/lezer/):
// thema, taal van de wettekst, zijpaneel, definitiepopup, wisselmenu, citeervenster en sneltoets.
// De bouw zet dit script vóór het eigen script van de pagina. Wie hier iets verandert,
// bekijkt het resultaat op beide pagina's.
window.RL = (function () {
'use strict';
const $ = s => document.querySelector(s);
const root = document.documentElement;
const esc = t => String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const SITE = (() => { const el = document.getElementById('rl-site'); try { return el ? JSON.parse(el.textContent) : { leesversies: [] }; } catch (e) { return { leesversies: [] }; } })();
// het overzicht van het eigen onderdeel (startpagina of werkset): terugknop en merknaam in de kopbalk
const ALLE = SITE.alle || { href: '../', en: 'All legislation', nl: 'Alle wetgeving' };
const zetAlle = () => document.querySelectorAll('.homebtn, .brand > a').forEach(a => { a.href = ALLE.href; });
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', zetAlle); else zetAlle();
const barOnder = () => { const b = $('.bar'); return b ? Math.max(0, b.getBoundingClientRect().bottom) : 0; };

// ---------- toetsenbord: de focus gaat mee naar wat opengaat, en terug naar de knop ----------
// TOETS: de laatste bediening was het toetsenbord. Alleen dan verplaatst een paneel, menu of venster de focus;
// wie met de muis of de vinger werkt, merkt er niets van.
let TOETS = false;
document.addEventListener('keydown', e => { if (!e.metaKey && !e.ctrlKey) TOETS = true; }, true);
document.addEventListener('pointerdown', () => { TOETS = false; }, true);
const FOCUSBAAR = 'a[href],button:not([disabled]),input:not([type=hidden]):not([tabindex="-1"]),select:not([disabled]),textarea,summary,[tabindex="0"]';
const focusbaar = el => [...el.querySelectorAll(FOCUSBAAR)].filter(x => x.checkVisibility ? x.checkVisibility({ visibilityProperty: true }) : !!x.offsetParent);
// Een los venster (menu, popup) staat achteraan in de pagina. Tab na het laatste element of Shift+Tab vóór het eerste
// gaat daarom terug naar de knop die het opende; de browser gaat daarna gewoon verder vanaf die knop.
function tabRond(e, venster, knop, sluit) {
  if (e.key !== 'Tab' || !knop || !venster.contains(document.activeElement)) return false;
  const f = focusbaar(venster); if (!f.length) return false;
  if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); sluit(); knop.focus(); return true; }
  if (!e.shiftKey && document.activeElement === f[f.length - 1]) { sluit(); knop.focus(); return true; }
  return false;
}
// Menu (role="menu"): pijltjes, Home en End tussen de items, pijl omhoog vanaf het eerste item naar het zoekveld van het
// menu, Escape en Tab terug naar de knop. Ook voor het menu met handelingen in de lezer.
function menuToetsen(e, menu, knop, sluit) {
  const a = document.activeElement;
  if (!menu || !menu.contains(a)) return false;
  const items = [...menu.querySelectorAll('a')].filter(x => !x.closest('[hidden]'));
  const i = items.indexOf(a);
  let n = -1;
  if (e.key === 'ArrowDown') n = i < 0 ? 0 : Math.min(items.length - 1, i + 1);
  else if (e.key === 'ArrowUp' && i > 0) n = i - 1;
  else if (e.key === 'ArrowUp' && i === 0) { const z = menu.querySelector('input'); if (z) { e.preventDefault(); z.focus(); return true; } }
  else if (i >= 0 && e.key === 'Home') n = 0;
  else if (i >= 0 && e.key === 'End') n = items.length - 1;
  if (n >= 0 && items[n]) { e.preventDefault(); items[n].focus(); return true; }
  if (e.key === 'Escape') { e.preventDefault(); sluit(); if (knop) knop.focus(); return true; }
  if (e.key === 'Tab') { if (e.shiftKey) e.preventDefault(); sluit(); if (knop) knop.focus(); return true; }
  return false;
}

// ---------- thema: licht of donker, één keuze voor de hele site ----------
try { const t = localStorage.getItem('eidas-theme'); if (t) root.dataset.theme = t; } catch (e) {}
function wisselThema() {
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme = dark ? 'light' : 'dark';
  try { localStorage.setItem('eidas-theme', root.dataset.theme); } catch (e) {}
}
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('#themeBtn')) wisselThema(); });

// ---------- taal van de wettekst: één keuze voor de hele site ----------
// Vroeger had elke interface een eigen sleutel (eidas-lang, wettekst); die gelden nog als er nog niets is gekozen.
const TALEN = ['en', 'nl', 'both'];
function tekstTaal(standaard) {
  try {
    for (const k of ['rl-tekst', 'wettekst', 'eidas-lang']) { const t = localStorage.getItem(k); if (TALEN.includes(t)) return t; }
  } catch (e) {}
  return standaard;
}
function bewaarTekstTaal(t) { try { localStorage.setItem('rl-tekst', t); } catch (e) {} }
const volgendeTaal = t => TALEN[(TALEN.indexOf(t) + 1) % TALEN.length];

// ---------- leesplek vasthouden ----------
// plekHouden(bij) onthoudt wat nu in beeld staat en geeft een functie terug die dat na een wijziging in de opmaak op dezelfde
// hoogte zet: de knop waarop net is geklikt (bij), anders de eerste bepaling met een anker in beeld, anders de plek binnen de
// bepaling die het beeld vult. Artikelen buiten beeld hebben een geschatte hoogte (content-visibility) en het paneel schuift in
// 0,2 s open; daarom volgt de functie de plek nog even, tot de lezer zelf scrolt, typt of ergens op klikt.
let KLIK = null, VOLG = 0;
document.addEventListener('click', e => { KLIK = e.target.closest ? e.target.closest('button,a,label,[tabindex]') : null; }, true);
['wheel', 'touchstart', 'pointerdown', 'keydown', 'hashchange'].forEach(n => window.addEventListener(n, () => { VOLG++; }, { capture: true, passive: true }));
function plekHouden(bij) {
  const niets = () => {}; if (window.scrollY < 8) return niets;
  const fb = document.querySelector('.filterbar');
  const lijn = Math.max(barOnder(), fb && fb.offsetParent ? fb.getBoundingClientRect().bottom : 0), vh = window.innerHeight;
  let el = null, hoogte = 0, deel = 0;
  if (bij && bij.isConnected && bij.closest('article')) { const r = bij.getBoundingClientRect(); if (r.height && r.top >= 0 && r.bottom <= vh) { el = bij; hoogte = r.top; } }
  if (!el) {
    const blok = [...document.querySelectorAll('main article[id], main details[id]')].filter(a => { const r = a.getBoundingClientRect(); return r.height && r.bottom > lijn && r.top < vh; });
    const ids = blok.flatMap(a => [a, ...a.querySelectorAll('[id]')]).map(x => [x, x.getBoundingClientRect()]).filter(x => x[1].height);
    const eerste = ids.filter(([, r]) => r.top >= lijn - 2 && r.top < lijn + (vh - lijn) * .5).sort((a, b) => a[1].top - b[1].top)[0];
    const vol = eerste ? null : ids.filter(([, r]) => r.top < lijn && r.bottom > lijn).sort((a, b) => a[1].height - b[1].height)[0];
    if (eerste) { el = eerste[0]; hoogte = eerste[1].top; } else if (vol) { el = vol[0]; hoogte = lijn; deel = (lijn - vol[1].top) / vol[1].height; }
  }
  if (!el) return niets;
  const id = el.id;
  const zet = () => {
    const x = el.isConnected ? el : id && document.getElementById(id); if (!x) return;
    const r = x.getBoundingClientRect(); if (!r.height) return;
    const d = r.top + deel * r.height - hoogte; if (Math.abs(d) > 1) window.scrollTo({ top: window.scrollY + d, behavior: 'instant' });
  };
  return () => {
    const nu = ++VOLG, tot = performance.now() + 400;
    zet(); zet();
    const stap = () => { if (nu !== VOLG) return; zet(); if (performance.now() < tot) requestAnimationFrame(stap); };
    requestAnimationFrame(stap);
  };
}

// ---------- zijpaneel rechts ----------
const paneel = (() => {
  let sleutel = null, terug = null; const naSluiten = [];
  const el = () => $('#panel');
  // de knop die het paneel opende: daar gaat de focus heen na sluiten met het kruisje of Escape
  function open(kop, titel, body, k, titelHtml) {
    const a = document.activeElement;
    if (a && a !== document.body && !el().contains(a)) terug = a;
    $('#pk').textContent = kop;
    if (titelHtml) $('#ptitle').innerHTML = titel; else $('#ptitle').textContent = titel;
    $('#pbody').innerHTML = body; $('#pbody').scrollTop = 0; sleutel = k == null ? null : k;
    el().style.top = barOnder() + 'px';
    const plek = document.body.classList.contains('panel-open') ? null : plekHouden(KLIK);
    document.body.classList.add('panel-open'); if (plek) plek(); el().setAttribute('aria-hidden', 'false'); el().setAttribute('aria-labelledby', 'ptitle');
    // met het toetsenbord geopend: de focus naar de titel, zodat Tab verder gaat in het paneel
    if (TOETS) { const t = $('#ptitle'); t.tabIndex = -1; t.focus({ preventScroll: true }); }
  }
  // focusTerug: sluiten met het kruisje of Escape, dan gaat de focus terug naar de knop die het paneel opende
  function sluit(focusTerug) {
    const p = el(), binnen = p && p.contains(document.activeElement);
    const plek = document.body.classList.contains('panel-open') ? plekHouden() : null;
    document.body.classList.remove('panel-open'); if (plek) plek(); if (p) p.setAttribute('aria-hidden', 'true'); sleutel = null;
    naSluiten.forEach(f => f());
    if (focusTerug === true && terug && terug.isConnected) terug.focus({ preventScroll: true });
    else if (binnen) document.activeElement.blur();
    if (focusTerug === true || binnen) terug = null;
  }
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('#pclose')) sluit(true); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('panel-open')) sluit(true); });
  return { open, sluit, naSluiten: f => naSluiten.push(f), get sleutel() { return sleutel; }, isOpen: () => document.body.classList.contains('panel-open') };
})();

// ---------- definitie bij aanwijzen met de muis (op een aanraakscherm bij tikken) ----------
// kies: selector van een begrip; vul(el): html van de popup of leeg; aan(): staan definities aan;
// boven(): onderkant van wat bovenin vast staat (kopbalk, eventueel een vaste balk eronder).
function definities({ kies, vul, aan = () => true, boven = barOnder }) {
  // geen role="tooltip": de popup heeft links, en die moeten met Tab bereikbaar zijn
  const pop = document.createElement('div'); pop.className = 'defpop'; pop.id = 'defpop'; pop.setAttribute('role', 'dialog'); document.body.appendChild(pop);
  let t = null, voor = null;
  const kanHover = matchMedia('(hover: hover)').matches;
  function toon(el) {
    const html = vul(el); if (!html) return;
    sluitMenu();
    pop.innerHTML = html;
    if (voor) voor.classList.remove('on');
    voor = el; el.classList.add('on'); pop.setAttribute('aria-label', el.textContent.trim());
    pop.style.left = '0px'; pop.style.top = '0px'; pop.classList.add('show');
    const rs = el.getClientRects(), r = rs[0] || el.getBoundingClientRect(), rl = rs.length ? rs[rs.length - 1] : r;
    const pw = pop.offsetWidth, ph = pop.offsetHeight, vw = document.documentElement.clientWidth, vh = window.innerHeight;
    let top = rl.bottom + 8;
    if (top + ph > vh - 8 && r.top - ph - 8 > boven()) top = r.top - ph - 8;
    if (top + ph > vh - 8) top = Math.max(8, vh - ph - 8);
    pop.style.left = Math.min(Math.max(8, r.left - 12), vw - pw - 8) + 'px'; pop.style.top = top + 'px';
  }
  function verberg() { clearTimeout(t); pop.classList.remove('show'); if (voor) voor.classList.remove('on'); voor = null; }
  document.addEventListener('mouseover', e => {
    if (!aan() || !kanHover) return;
    const el = e.target.closest && e.target.closest(kies);
    if (el) { clearTimeout(t); if (voor !== el) t = setTimeout(() => toon(el), voor ? 60 : 160); return; }
    if (e.target.closest && e.target.closest('#defpop')) { clearTimeout(t); return; }
    if (voor || t) { clearTimeout(t); t = setTimeout(verberg, 260); }
  });
  document.addEventListener('click', e => {
    if (!aan()) return;
    const el = e.target.closest(kies);
    if (el && !e.target.closest('a')) { clearTimeout(t); if (voor === el && !kanHover) verberg(); else toon(el); return; }
    if (e.target.closest('#defpop a')) { verberg(); return; }
    if (!e.target.closest('#defpop')) verberg();
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { const v = voor, binnen = pop.contains(document.activeElement); verberg(); if (binnen && v) v.focus(); }
    if (e.key === 'Enter' && aan() && e.target.matches && e.target.matches(kies)) toon(e.target);
    // Tab vanaf het begrip terwijl de popup open is: naar de links in de popup; na de laatste link verder in de tekst
    if (e.key === 'Tab' && voor && pop.classList.contains('show')) {
      if (!e.shiftKey && e.target === voor) { const f = focusbaar(pop); if (f.length) { e.preventDefault(); f[0].focus(); } }
      else tabRond(e, pop, voor, verberg);
    }
  });
  // de focus gaat met het toetsenbord ergens anders heen: popup dicht
  document.addEventListener('focusin', e => { if (voor && TOETS && e.target !== voor && !pop.contains(e.target)) verberg(); });
  window.addEventListener('scroll', () => { if (voor) verberg(); }, { passive: true });
  window.addEventListener('resize', () => { if (voor) verberg(); });
  return { toon, verberg, get voor() { return voor; } };
}

// ---------- menu Wijzigingen in de knoppenbalk ----------
// Een knop die een lijstje gewone vinkjes opent. De vinkjes staan altijd in de pagina, dus de pagina zelf luistert gewoon naar hun
// change. Het menu blijft open na een keuze, ook als de lezer de balk daarbij opnieuw opbouwt (dan roept die wijzMenu.herstel aan).
const wijzMenu = (() => {
  let open = false;
  const el = () => $('.wmenu'), kn = () => $('.wmbtn');
  function plaats() {
    const m = el(), k = kn(); if (!m || !k || m.hidden) return;
    const r = k.getBoundingClientRect(), br = document.documentElement.clientWidth;
    m.style.left = Math.max(8, Math.min(r.left, br - m.offsetWidth - 8)) + 'px'; m.style.top = (r.bottom + 6) + 'px';
    m.style.maxHeight = Math.max(120, window.innerHeight - r.bottom - 18) + 'px';
  }
  function zet(aan) { open = aan; const m = el(), k = kn(); if (!m || !k) return; m.hidden = !aan; k.setAttribute('aria-expanded', String(aan)); plaats(); }
  document.addEventListener('click', e => {
    if (e.target.closest('.wmbtn')) { zet(!open); if (open && TOETS) { const i = el().querySelector('input'); if (i) i.focus({ preventScroll: true }); } }
    else if (open && !e.target.closest(".wijzm")) zet(false);
  });
  document.addEventListener('keydown', e => { if (open && e.key === 'Escape') { zet(false); const k = kn(); if (k) k.focus({ preventScroll: true }); e.stopPropagation(); } }, true);
  document.addEventListener('focusin', e => { if (open && !e.target.closest(".wijzm")) zet(false); });
  window.addEventListener('scroll', plaats, { passive: true }); window.addEventListener('resize', plaats);
  // rijen: [{ id, aan, tekst, uitleg, streep, filter }]; filter: beperkt de tekst, de knop zegt dat er dan bij (extra)
  const html = (knop, extra, rijen) => `<span class="wijzm"><button type="button" class="wmbtn" aria-expanded="false" aria-controls="wmenu">${esc(knop)}<span class="wmx">: ${esc(extra)}</span><svg class="wmp" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="m2 3.5 3 3 3-3"/></svg></button>`
    + `<span class="wmenu" id="wmenu" role="group" aria-label="${esc(knop)}" hidden>${rijen.map(r => `<label><input type="checkbox" id="${r.id}"${r.aan ? ' checked' : ''}${r.filter ? ' data-filter' : ''} aria-describedby="${r.id}-u"><span>${esc(r.tekst)}${r.streep ? '<span class="lgi" aria-hidden="true"><i class="I"></i><i class="R"></i></span>' : ''}</span><small id="${r.id}-u">${esc(r.uitleg)}</small></label>`).join('')}</span></span>`;
  return { html, herstel: () => { if (open) zet(true); }, sluit: () => zet(false) };
})();

// ---------- wisselmenu: de naam van de wet in de kopbalk opent alle leesversies ----------
let MENU = null;
function sluitMenu() { if (MENU) { MENU.remove(); MENU = null; const k = $('#wissel'); if (k) k.setAttribute('aria-expanded', 'false'); } }
function toonMenu(knop) {
  sluitMenu();
  const nl = (root.lang || '').startsWith('nl');
  MENU = document.createElement('div'); MENU.className = 'rl-menu'; MENU.setAttribute('role', 'menu');
  MENU.innerHTML = (SITE.leesversies || []).map(l => `<a role="menuitem" href="../${esc(l.map)}/"${l.hier ? ' aria-current="page"' : ''}><span class="dot k-${esc(l.kleur)}"></span><span>${esc(nl && l.titel_nl ? l.titel_nl : l.titel)}</span><small>${esc(l.label)}</small></a>`).join('')
    + `<a role="menuitem" class="alle" href="${esc(ALLE.href)}">${esc(nl ? ALLE.nl : ALLE.en)} →</a>`;
  document.body.appendChild(MENU);
  const r = knop.getBoundingClientRect();
  const x = Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - MENU.offsetWidth - 12);
  MENU.style.left = Math.max(8, x) + 'px'; MENU.style.top = (window.scrollY + r.bottom + 6) + 'px';
  knop.setAttribute('aria-expanded', 'true');
  if (TOETS) (MENU.querySelector('[aria-current]') || MENU.querySelector('a')).focus({ preventScroll: true });
}
document.addEventListener('click', e => {
  const k = e.target.closest && e.target.closest('#wissel');
  if (k) { if (MENU) sluitMenu(); else toonMenu(k); return; }
  if (MENU && !e.target.closest('.rl-menu')) sluitMenu();
});
document.addEventListener('keydown', e => { if (MENU && menuToetsen(e, MENU, $('#wissel'), sluitMenu)) return; if (e.key === 'Escape') sluitMenu(); });
window.addEventListener('resize', sluitMenu);

// ---------- vaste balk met knoppen: schaduw zodra hij onder de kopbalk vastzit ----------
window.addEventListener('scroll', () => {
  document.querySelectorAll('.filterbar').forEach(f => { if (f.offsetParent) f.classList.toggle('stuck', f.getBoundingClientRect().top <= barOnder() + 1); });
}, { passive: true });

// ---------- citeren: knop bij een lid of definitie, venster met notatie, onderdeel en tekst ----------
// Elke pagina maakt de vindplaats zelf; dit deel tekent het venster en kopieert.
// ctx(knop) geeft { kop, notaties: [[sleutel, label]], onderdelen: ['a', 'b'], heel, ptLabel(f, x),
//   heeftTekst(f), str(f, onderdeel), txt(f, onderdeel) }. woorden() geeft de teksten van het venster.
const CITEER_ICOON = '<svg width="13" height="13" viewBox="0 0 16 16" fill="currentColor"><path d="M3 4.5h4v4.2c0 2.3-1.2 3.6-3.4 4.1l-.5-1.2c1.2-.4 1.8-1.1 1.9-2.2H3V4.5Zm6 0h4v4.2c0 2.3-1.2 3.6-3.4 4.1l-.5-1.2c1.2-.4 1.8-1.1 1.9-2.2H9V4.5Z"/></svg>';
// Met feedback aan (site.json, "feedback") staat onder de citeerknop een vlag met dezelfde gegevens (zie feedback hieronder).
const citeKnop = (attrs, titel) => `<button class="citeb" type="button" ${attrs} title="${esc(titel)}" aria-label="${esc(titel)}">${CITEER_ICOON}</button>` + (FB ? vlagKnop(attrs) : '');
async function kopieer(s) {
  try { await navigator.clipboard.writeText(s); return true; } catch (e) {}
  try { const ta = document.createElement('textarea'); ta.value = s; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); const ok = document.execCommand('copy'); ta.remove(); return ok; } catch (e) { return false; }
}
function citeer({ ctx, woorden, boven = barOnder, voorOpenen = () => {} }) {
  VINDPLAATS = ctx;   // de feedbackvlag gebruikt dezelfde vindplaats
  const CS = { f: 'kort', tx: 0, pt: '' };
  try { Object.assign(CS, JSON.parse(localStorage.getItem('eidas-cite') || '{}')); } catch (e) {}
  CS.pt = '';
  const pop = document.createElement('div'); pop.className = 'citepop'; pop.id = 'citepop'; pop.setAttribute('role', 'dialog'); document.body.appendChild(pop);
  let voor = null;
  const bewaar = () => { try { localStorage.setItem('eidas-cite', JSON.stringify({ f: CS.f, tx: CS.tx })); } catch (e) {} };
  // een notatie die deze bepaling niet kent (Engels bij Nederlandse wetgeving): de eerste, zonder de keuze te overschrijven
  const vorm = C => C.notaties.some(n => n[0] === CS.f) ? CS.f : C.notaties[0][0];
  function uit() {
    const C = voor.ctx, f = vorm(C), c = C.str(f, CS.pt);
    if (!CS.tx) return c;
    const tx = C.txt(f, CS.pt);
    return tx ? `${c}:\n${tx}` : c;
  }
  function teken() {
    const C = voor.ctx, f = vorm(C), w = woorden(), heeft = C.heeftTekst(f);
    // het venster wordt opnieuw getekend: de focus blijft op dezelfde knop
    const a = document.activeElement, zelfde = a && pop.contains(a) ? (a.dataset.cf != null ? `[data-cf="${a.dataset.cf}"]` : a.dataset.ct != null ? `[data-ct="${a.dataset.ct}"]` : a.id ? '#' + a.id : null) : null;
    pop.setAttribute('aria-label', w.titel);
    const fb = (k, l) => `<button type="button" data-cf="${k}" aria-pressed="${f === k}">${esc(l)}</button>`;
    const pl = C.ptLabel || ((g, x) => g === 'en' ? '(' + x + ')' : x + ')');
    pop.innerHTML = `<div class="ck"><span>${esc(w.titel)}</span><span style="font-weight:500">${esc(C.kop)}</span></div>
    <div class="crow"><span>${esc(w.notatie)}</span>${C.notaties.map(n => fb(n[0], n[1])).join('')}</div>
    ${C.onderdelen.length ? `<div class="crow"><span>${esc(w.onderdeel)}</span><select id="cpt"><option value="">${esc(C.heel)}</option>${C.onderdelen.map(x => `<option value="${esc(x)}"${CS.pt === x ? ' selected' : ''}>${esc(pl(f, x))}</option>`).join('')}</select></div>` : ''}
    <div class="crow"><span>${esc(w.tekst)}</span><button type="button" data-ct="0" aria-pressed="${!CS.tx}">${esc(w.alleen)}</button><button type="button" data-ct="1" aria-pressed="${!!CS.tx}"${heeft ? '' : ` disabled title="${esc(w.geenTekst)}"`}>${esc(w.met)}</button></div>
    <div class="cprev" id="cprev"></div>
    <div class="cact"><button type="button" id="ccopy">${esc(w.kopieer)}</button><span class="ok" id="cok" role="status"></span></div>`;
    pop.querySelector('#cprev').textContent = uit();
    if (zelfde) { const n = pop.querySelector(zelfde); if (n) n.focus({ preventScroll: true }); }
  }
  function plaats(knop) {
    const r = knop.getBoundingClientRect(), pw = pop.offsetWidth, ph = pop.offsetHeight, vw = document.documentElement.clientWidth, vh = window.innerHeight;
    const left = Math.min(Math.max(8, r.left), vw - pw - 8); let top = r.bottom + 6;
    if (top + ph > vh - 8) top = Math.max(boven() + 6, r.top - ph - 6);
    pop.style.left = left + 'px'; pop.style.top = top + 'px';
  }
  function toon(knop) {
    if (voor && voor.knop) voor.knop.classList.remove('on');
    const C = ctx(knop); if (!C) return;
    voor = { knop, ctx: C }; CS.pt = ''; knop.classList.add('on');
    voorOpenen(); teken(); pop.classList.add('show'); plaats(knop);
    if (TOETS) { const b = pop.querySelector('[aria-pressed="true"]') || pop.querySelector('button'); if (b) b.focus({ preventScroll: true }); }
  }
  function verberg() { pop.classList.remove('show'); if (voor && voor.knop) voor.knop.classList.remove('on'); voor = null; }
  document.addEventListener('click', async e => {
    const b = e.target.closest && e.target.closest('.citeb');
    if (b) { e.preventDefault(); e.stopPropagation(); if (voor && voor.knop === b) verberg(); else toon(b); return; }
    if (!voor) return;
    if (!e.target.closest('#citepop')) { verberg(); return; }
    const cf = e.target.closest('[data-cf]'); if (cf) { CS.f = cf.dataset.cf; bewaar(); teken(); return; }
    const ct = e.target.closest('[data-ct]'); if (ct && !ct.disabled) { CS.tx = +ct.dataset.ct; bewaar(); teken(); return; }
    if (e.target.closest('#ccopy')) { const ok = await kopieer(uit()); const w = woorden(); pop.querySelector('#cok').textContent = ok ? w.ok : w.mislukt; }
  }, true);
  document.addEventListener('change', e => { if (e.target.id === 'cpt' && voor) { CS.pt = e.target.value; pop.querySelector('#cprev').textContent = uit(); } });
  document.addEventListener('keydown', e => {
    if (!voor) return;
    if (e.key === 'Escape') { const k = voor.knop, binnen = pop.contains(document.activeElement); verberg(); if (binnen && k) k.focus(); return; }
    tabRond(e, pop, voor.knop, verberg);
  });
  window.addEventListener('scroll', () => { if (voor && voor.knop) { const r = voor.knop.getBoundingClientRect(); if (!voor.knop.isConnected || r.bottom < 0 || r.top > window.innerHeight) verberg(); else plaats(voor.knop); } }, { passive: true });
  return { verberg, get open() { return !!voor; } };
}

// ---------- feedback: vlag per bepaling en knop in de kopbalk, formulier in het zijpaneel ----------
// Alleen als site.json een adres heeft ("feedback": {"url", "sleutel", "dienst"}). Het formulier stuurt JSON naar dat adres:
// Forminit (https://forminit.com/f/<id>, velden als "blocks"), Web3Forms ("sleutel" als access_key) of Formspree (losse velden). Meegestuurd: leesversie, bepaling, taal, pagina en
// wat de bezoeker invult; het e-mailadres alleen als de bezoeker het zelf invult.
const FB = SITE.feedback && SITE.feedback.url ? SITE.feedback : null;
let VINDPLAATS = null;
const VLAG = '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M3.5 14V2.5M3.5 3h8l-1.8 3 1.8 3h-8"/></svg>';
const BALLON = '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M2.5 3.5h11v7.5H7l-3 2.5V11H2.5z"/></svg>';
const isNl = () => (root.lang || '').startsWith('nl');
const FW = {
  en: { knop: 'Feedback', vlag: 'Report something about this provision', kop: 'Feedback', titel: 'What could be better?', titelVlag: 'Report something about this provision',
        over: 'About', inBeeld: 'in view', wat: 'What is it about?',
        soorten: [['tekst', 'Error in the text'], ['vertaling', 'Translation'], ['werking', 'Something does not work'], ['idee', 'Idea']],
        toel: 'Your message', mail: 'Email', optioneel: '(optional, only if you want a reply)', verstuur: 'Send', bezig: 'Sending…',
        priv: d => `Your message goes${d ? ' via ' + d : ''} to the maker of Readable Law, with the page, the provision and the language, and your email address only if you fill it in.${d ? ' ' + d + ' also records your IP address and the country and city it points to.' : ''}`,
        leeg: 'Please write a few words first.', wacht: 'Please wait a few seconds and try again.', fout: 'Sending failed. Please try again later.', bedankt: 'Thank you, your message has been sent.', nog: 'Send another message',
        hulp: 'Spotted something that is not right, or have an idea?', hulpKnop: 'Give feedback' },
  nl: { knop: 'Feedback', vlag: 'Meld iets over deze bepaling', kop: 'Feedback', titel: 'Wat kan beter?', titelVlag: 'Meld iets over deze bepaling',
        over: 'Over', inBeeld: 'in beeld', wat: 'Waar gaat het over?',
        soorten: [['tekst', 'Fout in de tekst'], ['vertaling', 'Vertaling'], ['werking', 'Werkt niet goed'], ['idee', 'Idee']],
        toel: 'Je bericht', mail: 'E-mail', optioneel: '(optioneel, alleen als je antwoord wilt)', verstuur: 'Versturen', bezig: 'Versturen…',
        priv: d => `Je bericht gaat${d ? ' via ' + d : ''} naar de maker van Readable Law, met de pagina, de bepaling en de taal, en je e-mailadres alleen als je het invult.${d ? ' ' + d + ' legt ook je IP-adres vast, en het land en de plaats die daarbij horen.' : ''}`,
        leeg: 'Schrijf eerst een paar woorden.', wacht: 'Wacht een paar seconden en probeer het opnieuw.', fout: 'Versturen lukte niet. Probeer het later opnieuw.', bedankt: 'Bedankt, je bericht is verstuurd.', nog: 'Nog een bericht sturen',
        hulp: 'Iets gezien dat niet klopt, of een idee?', hulpKnop: 'Geef feedback' }
};
const fw = () => FW[isNl() ? 'nl' : 'en'];
function vlagKnop(attrs) { const t = fw().vlag; return `<button class="fbflag" type="button" ${attrs} title="${esc(t)}" aria-label="${esc(t)}">${VLAG}</button>`; }
// de leesversie: titel uit het wisselmenu, anders de titel van de pagina
function wetNaam() {
  const l = (SITE.leesversies || []).find(x => x.hier);
  return l ? (isNl() && l.titel_nl ? l.titel_nl : l.titel) : document.title.split(' · ')[0];
}
// vindplaats en tekst van een knop met citeergegevens (citeerknop of vlag), in de eerste notatie van de pagina
function plekVan(knop) {
  if (!VINDPLAATS || !knop) return null;
  let C = null; try { C = VINDPLAATS(knop); } catch (e) {}
  if (!C) return null;
  // Engelse interface: de Engelse notatie als de bepaling die kent
  const f = (!isNl() && C.notaties.find(n => n[0] === 'en') || C.notaties[0])[0]; let tekst = '';
  try { tekst = C.heeftTekst(f) ? C.txt(f, '') : ''; } catch (e) {}
  return { plek: C.str(f, ''), kop: C.kop, tekst: tekst.replace(/\s+/g, ' ').trim() };
}
// de bepaling bovenin beeld: de eerste zichtbare citeerknop onder de kopbalk en de vaste knoppenbalk
function plekInBeeld() {
  const fb = document.querySelector('.filterbar');
  const top = Math.max(barOnder(), fb && fb.offsetParent ? fb.getBoundingClientRect().bottom : 0), vh = window.innerHeight;
  for (const b of document.querySelectorAll('.citeb')) {
    if (!b.offsetParent) continue;
    const r = b.getBoundingClientRect();
    if (r.top >= top && r.top < vh) return plekVan(b);
  }
  return null;
}
const FBS = { soort: '', bericht: '', email: '' };   // wat de bezoeker al typte, ook na sluiten van het paneel
let FBP = null;                                      // de bepaling waar het formulier nu over gaat
function fbForm(p, vlag) {
  const w = fw(), d = FB.dienst || '';
  const kort = t => t.length > 220 ? t.slice(0, 220).replace(/\s+\S*$/, '') + ' …' : t;
  const over = p ? `<label class="fbctx"><input type="checkbox" id="fbOver" checked><span><b>${esc(w.over)}: ${esc(p.plek)}</b>${vlag ? '' : `<small>${esc(w.inBeeld)}</small>`}${p.tekst && vlag ? `<q>${esc(kort(p.tekst))}</q>` : ''}</span></label>`
                 : `<div class="fbctx"><span><b>${esc(w.over)}: ${esc(wetNaam())}</b></span></div>`;
  return `<form class="fbf" id="fbf" novalidate>${over}
  <span class="fbl" id="fbWat">${esc(w.wat)}</span>
  <div class="fbsoort" role="group" aria-labelledby="fbWat">${w.soorten.map(([k, l]) => `<button type="button" data-fs="${k}" aria-pressed="${FBS.soort === k}">${esc(l)}</button>`).join('')}</div>
  <label class="fbl" for="fbTxt">${esc(w.toel)}</label>
  <textarea id="fbTxt" rows="5">${esc(FBS.bericht)}</textarea>
  <label class="fbl" for="fbMail">${esc(w.mail)} <span>${esc(w.optioneel)}</span></label>
  <input id="fbMail" type="email" autocomplete="email" value="${esc(FBS.email)}">
  <input class="fbhp" name="botcheck" id="fbHp" type="text" tabindex="-1" autocomplete="off" aria-hidden="true">
  <p class="fbpriv">${esc(w.priv(d))}</p>
  <div class="fbact"><button type="submit" id="fbSend">${esc(w.verstuur)}</button><span id="fbMsg" role="status"></span></div></form>`;
}
function openFeedback(p, vlag) {
  const w = fw();
  FBP = p; if (vlag && !FBS.soort) FBS.soort = 'tekst';
  paneel.open(w.kop, vlag ? w.titelVlag : w.titel, fbForm(p, vlag), 'feedback');
  const kb = $('#fbBtn'); if (kb) kb.classList.add('on');
}
paneel.naSluiten(() => { const kb = $('#fbBtn'); if (kb) kb.classList.remove('on'); document.querySelectorAll('.fbflag.on').forEach(b => b.classList.remove('on')); });
async function verstuur() {
  const w = fw(), msg = $('#fbMsg'), knop = $('#fbSend');
  FBS.bericht = $('#fbTxt').value; FBS.email = $('#fbMail').value.trim();
  if (FBS.bericht.trim().length < 3) { msg.textContent = w.leeg; $('#fbTxt').focus(); return; }
  if (FBS.email && !$('#fbMail').checkValidity()) { $('#fbMail').reportValidity(); return; }
  const over = FBP && $('#fbOver') && $('#fbOver').checked ? FBP : null;
  const soort = (w.soorten.find(s => s[0] === FBS.soort) || [, ''])[1];
  // verborgen veld ingevuld: een robot. Doen alsof het gelukt is, niets versturen.
  if ($('#fbHp').value) { $('#pbody').innerHTML = `<div class="fbklaar"><p>${esc(w.bedankt)}</p></div>`; return; }
  let data = {
    subject: `Readable Law · ${wetNaam()}${over ? ' · ' + over.plek : ''}${soort ? ' · ' + soort : ''}`,
    from_name: 'Readable Law',
    leesversie: wetNaam(), bepaling: over ? over.plek : '', tekst: over ? over.tekst.slice(0, 1500) : '',
    soort, bericht: FBS.bericht.trim(), email: FBS.email,
    taal: tekstTaal('en'), pagina: location.href
  };
  if (FB.sleutel) data.access_key = FB.sleutel;
  const forminit = /(^|\.)forminit\.com$/.test(new URL(FB.url).hostname);
  if (forminit) {
    // Forminit: een blok per veld, de afzender alleen met e-mailadres (https://forminit.com/docs/submit-form-api/)
    const blocks = ['leesversie', 'bepaling', 'soort', 'bericht', 'taal', 'pagina', 'tekst'].filter(k => data[k]).map(k => ({ type: 'text', name: k, value: data[k] }));
    if (FBS.email) blocks.unshift({ type: 'sender', properties: { email: FBS.email } });
    data = { blocks };
  }
  knop.disabled = true; knop.textContent = w.bezig; msg.textContent = '';
  let ok = false, fout = w.fout;
  try {
    const r = await fetch(FB.url, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(data) });
    let j = null; try { j = await r.json(); } catch (e) {}
    ok = r.ok && !(j && j.success === false);
    if (r.status === 429) fout = w.wacht;
  } catch (e) {}
  if (!$('#fbf')) return;   // paneel intussen gesloten of iets anders geopend
  if (ok) {
    FBS.bericht = ''; FBS.soort = '';
    $('#pbody').innerHTML = `<div class="fbklaar"><p>${esc(w.bedankt)}</p><button type="button" class="fbopen">${esc(w.nog)}</button></div>`;
  } else { knop.disabled = false; knop.textContent = w.verstuur; msg.textContent = fout; }
}
// knop in de kopbalk, vóór de hulpknop (op de telefoon staat hij in de hulp, zie feedbackHulp)
function zetKopKnop() {
  const h = $('#helpBtn'); if (!FB || !h || $('#fbBtn')) return;
  const b = document.createElement('button'); b.className = 'iconbtn'; b.id = 'fbBtn'; b.type = 'button';
  b.title = fw().knop; b.setAttribute('aria-label', fw().knop); b.innerHTML = BALLON; h.before(b);
}
if (FB) {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', zetKopKnop); else zetKopKnop();
  document.addEventListener('click', e => {
    const t = e.target.closest && e.target;
    if (!t) return;
    const v = t.closest('.fbflag');
    if (v) {
      e.preventDefault(); e.stopPropagation();
      if (paneel.sleutel === 'feedback' && v.classList.contains('on')) { paneel.sluit(); return; }
      document.querySelectorAll('.fbflag.on').forEach(b => b.classList.remove('on'));
      openFeedback(plekVan(v), true); v.classList.add('on'); return;
    }
    if (t.closest('#fbBtn')) { e.stopPropagation(); if (paneel.sleutel === 'feedback') paneel.sluit(); else openFeedback(plekInBeeld(), false); return; }
    if (t.closest('.fbopen')) { e.stopPropagation(); openFeedback(plekInBeeld(), false); return; }
    const s = t.closest('[data-fs]');
    if (s && t.closest('#fbf')) { FBS.soort = FBS.soort === s.dataset.fs ? '' : s.dataset.fs; document.querySelectorAll('#fbf [data-fs]').forEach(x => x.setAttribute('aria-pressed', x.dataset.fs === FBS.soort)); }
  }, true);
  document.addEventListener('submit', e => { if (e.target.id === 'fbf') { e.preventDefault(); verstuur(); } });
  document.addEventListener('input', e => { if (e.target.id === 'fbTxt') FBS.bericht = e.target.value; if (e.target.id === 'fbMail') FBS.email = e.target.value; });
}
// regel voor het hulppaneel van een pagina (leeg zonder feedback)
const feedbackHulp = () => FB ? `<p class="fbhulp">${esc(fw().hulp)} <button type="button" class="fbopen">${BALLON}${esc(fw().hulpKnop)}</button></p>` : '';

// ---------- link naar de tekst: het eerste waar Tab op komt, alleen zichtbaar met focus ----------
function zetSprong() {
  const main = document.querySelector('main'); if (!main || $('.rl-sprong')) return;
  if (!main.id) main.id = 'rl-tekst';
  const a = document.createElement('a'); a.className = 'rl-sprong'; a.href = '#' + main.id;
  a.textContent = isNl() ? 'Naar de tekst' : 'Skip to the text';
  a.addEventListener('click', e => { e.preventDefault(); main.tabIndex = -1; main.focus(); });
  document.body.prepend(a);
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', zetSprong); else zetSprong();

// ---------- sneltoets: / gaat naar het zoekveld ----------
// zoekveld(): het invoerveld dat de toets krijgt, of leeg als er nu geen is.
function sneltoets(zoekveld) {
  document.addEventListener('keydown', e => {
    if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey) return;
    const tg = e.target; if (tg && (tg.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(tg.tagName))) return;
    const inp = zoekveld(); if (!inp) return;
    e.preventDefault(); inp.focus(); inp.select();
  });
}

return { esc, SITE, wijzMenu, barOnder, plekHouden, plekLos: () => { VOLG++; }, get toets() { return TOETS; }, focusbaar, tabRond, menuToetsen, wisselThema, tekstTaal, bewaarTekstTaal, volgendeTaal, paneel, definities, sluitMenu, sneltoets, citeer, citeKnop, kopieer, feedbackHulp };
})();
