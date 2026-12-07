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

// ---------- zijpaneel rechts ----------
const paneel = (() => {
  let sleutel = null; const naSluiten = [];
  const el = () => $('#panel');
  function open(kop, titel, body, k, titelHtml) {
    $('#pk').textContent = kop;
    if (titelHtml) $('#ptitle').innerHTML = titel; else $('#ptitle').textContent = titel;
    $('#pbody').innerHTML = body; $('#pbody').scrollTop = 0; sleutel = k == null ? null : k;
    el().style.top = barOnder() + 'px';
    document.body.classList.add('panel-open'); el().setAttribute('aria-hidden', 'false');
  }
  function sluit() {
    document.body.classList.remove('panel-open'); if (el()) el().setAttribute('aria-hidden', 'true'); sleutel = null;
    naSluiten.forEach(f => f());
  }
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('#pclose')) sluit(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('panel-open')) sluit(); });
  return { open, sluit, naSluiten: f => naSluiten.push(f), get sleutel() { return sleutel; }, isOpen: () => document.body.classList.contains('panel-open') };
})();

// ---------- definitie bij aanwijzen met de muis (op een aanraakscherm bij tikken) ----------
// kies: selector van een begrip; vul(el): html van de popup of leeg; aan(): staan definities aan;
// boven(): onderkant van wat bovenin vast staat (kopbalk, eventueel een vaste balk eronder).
function definities({ kies, vul, aan = () => true, boven = barOnder }) {
  const pop = document.createElement('div'); pop.className = 'defpop'; pop.id = 'defpop'; pop.setAttribute('role', 'tooltip'); document.body.appendChild(pop);
  let t = null, voor = null;
  const kanHover = matchMedia('(hover: hover)').matches;
  function toon(el) {
    const html = vul(el); if (!html) return;
    sluitMenu();
    pop.innerHTML = html;
    if (voor) voor.classList.remove('on');
    voor = el; el.classList.add('on');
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
    if (e.key === 'Escape') verberg();
    if (e.key === 'Enter' && aan() && e.target.matches && e.target.matches(kies)) toon(e.target);
  });
  window.addEventListener('scroll', () => { if (voor) verberg(); }, { passive: true });
  window.addEventListener('resize', () => { if (voor) verberg(); });
  return { toon, verberg, get voor() { return voor; } };
}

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
}
document.addEventListener('click', e => {
  const k = e.target.closest && e.target.closest('#wissel');
  if (k) { if (MENU) sluitMenu(); else toonMenu(k); return; }
  if (MENU && !e.target.closest('.rl-menu')) sluitMenu();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') sluitMenu(); });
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
const citeKnop = (attrs, titel) => `<button class="citeb" type="button" ${attrs} title="${esc(titel)}" aria-label="${esc(titel)}">${CITEER_ICOON}</button>`;
async function kopieer(s) {
  try { await navigator.clipboard.writeText(s); return true; } catch (e) {}
  try { const ta = document.createElement('textarea'); ta.value = s; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); const ok = document.execCommand('copy'); ta.remove(); return ok; } catch (e) { return false; }
}
function citeer({ ctx, woorden, boven = barOnder, voorOpenen = () => {} }) {
  const CS = { f: 'kort', tx: 0, pt: '' };
  try { Object.assign(CS, JSON.parse(localStorage.getItem('eidas-cite') || '{}')); } catch (e) {}
  CS.pt = '';
  const pop = document.createElement('div'); pop.className = 'citepop'; pop.id = 'citepop'; document.body.appendChild(pop);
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
    const fb = (k, l) => `<button type="button" data-cf="${k}" aria-pressed="${f === k}">${esc(l)}</button>`;
    const pl = C.ptLabel || ((g, x) => g === 'en' ? '(' + x + ')' : x + ')');
    pop.innerHTML = `<div class="ck"><span>${esc(w.titel)}</span><span style="font-weight:500">${esc(C.kop)}</span></div>
    <div class="crow"><span>${esc(w.notatie)}</span>${C.notaties.map(n => fb(n[0], n[1])).join('')}</div>
    ${C.onderdelen.length ? `<div class="crow"><span>${esc(w.onderdeel)}</span><select id="cpt"><option value="">${esc(C.heel)}</option>${C.onderdelen.map(x => `<option value="${esc(x)}"${CS.pt === x ? ' selected' : ''}>${esc(pl(f, x))}</option>`).join('')}</select></div>` : ''}
    <div class="crow"><span>${esc(w.tekst)}</span><button type="button" data-ct="0" aria-pressed="${!CS.tx}">${esc(w.alleen)}</button><button type="button" data-ct="1" aria-pressed="${!!CS.tx}"${heeft ? '' : ` disabled title="${esc(w.geenTekst)}"`}>${esc(w.met)}</button></div>
    <div class="cprev" id="cprev"></div>
    <div class="cact"><button type="button" id="ccopy">${esc(w.kopieer)}</button><span class="ok" id="cok"></span></div>`;
    pop.querySelector('#cprev').textContent = uit();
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
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && voor) verberg(); });
  window.addEventListener('scroll', () => { if (voor && voor.knop) { const r = voor.knop.getBoundingClientRect(); if (!voor.knop.isConnected || r.bottom < 0 || r.top > window.innerHeight) verberg(); else plaats(voor.knop); } }, { passive: true });
  return { verberg, get open() { return !!voor; } };
}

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

return { esc, SITE, barOnder, wisselThema, tekstTaal, bewaarTekstTaal, volgendeTaal, paneel, definities, sluitMenu, sneltoets, citeer, citeKnop, kopieer };
})();
