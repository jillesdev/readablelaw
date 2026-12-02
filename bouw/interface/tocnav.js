/* Inhoudsopgave: ingeklapt met kruimelpad. Gedeeld door de eIDAS 2-leesversie en de leesversie
   Vennootschapsrichtlijn (beide build.py's zetten dit bestand voor app.js).
   Werkt op de opbouw #toc > .tg[data-g] > (.tgh + .tgb) met artikellinks a[data-u]; de pagina zet
   zelf de klasse 'on' op de link van het artikel in beeld en roept daarna TOCNAV.apply() aan.
   - Standaard is alles ingeklapt. Open zijn alleen de groepen rond het artikel in beeld en de groepen
     die de lezer zelf openklikt. Dicht klikken van een groep rond het artikel in beeld houdt die dicht
     tot je een ander deel leest.
   - Bovenin staat een kruimelpad met titel, hoofdstuk en afdeling van het artikel in beeld.
   - Een groep met één artikel en geen ondergroepen wordt een gewone regel die naar dat artikel gaat.
   - Latijnse toevoegingen in de Nederlandse nummers worden afgekort (duodecies -> duo), voluit bij aanwijzen.
   - Bij een groep staat hoeveel artikelen erin zijn ingevoegd (groen) en gewijzigd (oranje).
   - De nummerkolom is precies zo breed als het breedste nummer in de gekozen taal, gemeten in de browser
     zelf (CSS-variabele --tocn). Lettertypen tekenen per browser iets anders, dus een vaste maat past niet overal. */
const TOCNAV = (() => {
  const LAT = {bis: 'bis', ter: 'ter', quater: 'qua', quinquies: 'qui', sexies: 'sex', septies: 'sep', octies: 'oct', nonies: 'non', decies: 'dec',
    undecies: 'und', duodecies: 'duo', terdecies: 'terd', quaterdecies: 'quad', quindecies: 'quid', sexdecies: 'sexd', septdecies: 'sepd',
    octodecies: 'octd', novodecies: 'novd', vicies: 'vic', unvicies: 'unv', duovicies: 'duov', tervicies: 'terv', quatervicies: 'quav'};
  const open = new Set(), shut = new Set();
  let lastKey = null;
  const toc = () => document.getElementById('toc');
  const groups = () => [...toc().querySelectorAll('.tg[data-g]')];
  const keyOf = g => g.dataset.g;
  function ancestors(el) { const out = []; let g = el ? el.closest('.tg') : null; while (g) { out.push(g); g = g.parentElement.closest('.tg'); } return out; }
  const capWord = w => /^-?[IVXLC]+[A-Za-z]?$/.test(w) || /^\d/.test(w) ? w : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  function label(g, lang) {
    const sp = g.querySelector(':scope > .tgh .tgt .' + lang) || g.querySelector(':scope > .tgh .tgt');
    if (!sp) return {k: '', t: ''};
    const tt = sp.getAttribute('title') || '';
    const b = sp.querySelector('b');
    let txt = sp.textContent.trim(), k = '';
    if (tt) { k = tt.trim().split(/\s+/).map(capWord).join(' '); txt = b ? txt.slice(b.textContent.length).trim() : txt; }
    else if (/ · /.test(txt)) { const p = txt.split(' · '); k = p[0]; txt = p.slice(1).join(' · '); }
    else { k = txt; txt = ''; }
    return {k, t: txt};
  }
  function init(t) {
    // kruimelpad
    if (!t.querySelector('.tcrumb')) {
      const c = document.createElement('div'); c.className = 'tcrumb'; c.id = 'tcrumb'; c.setAttribute('aria-label', 'Waar je bent');
      const tools = t.querySelector('.toctools');
      if (tools) tools.after(c); else t.prepend(c);
      if (tools && !tools.querySelector('.tleg')) {
        tools.insertAdjacentHTML('afterbegin', '<span class="tleg" aria-hidden="true"><i class="I"></i>ingevoegd<i class="R"></i>gewijzigd</span>');
        tools.querySelectorAll('[data-tocall]').forEach(b => { b.textContent = b.dataset.tocall === 'open' ? 'Alles open' : 'Alles dicht'; });
      }
    }
    // groepen met één artikel
    groups().forEach(g => {
      const body = g.querySelector(':scope > .tgb'); if (!body) return;
      const kids = [...body.children];
      const one = kids.length === 1 && kids[0].matches('a[data-u]');
      g.classList.toggle('single', one);
      if (one) g.querySelector(':scope > .tgh').dataset.go = kids[0].getAttribute('href');
    });
    // afkortingen in de Nederlandse nummers
    t.querySelectorAll('a[data-u] .n .nl small, a[data-u] .n small').forEach(s => {
      const full = s.dataset.full || s.textContent.trim();
      const ab = LAT[full.replace(/\.$/, '')];
      if (!ab) return;
      s.dataset.full = full; s.textContent = ab;
      const n = s.closest('.nl') || s.parentElement; n.title = 'Artikel ' + n.textContent.replace(ab, full).replace(/\s+/g, ' ').trim();
    });
    counts();
    t.dataset.tn = '1';
  }
  function counts() {
    groups().forEach(g => {
      const h = g.querySelector(':scope > .tgh'); if (!h) return;
      let m = h.querySelector('.tgm'); if (!m) { m = document.createElement('span'); m.className = 'tgm'; const c = h.querySelector('.tgc'); if (c) c.before(m); else h.append(m); }
      const vis = ':not(.hide)';
      const nI = g.querySelectorAll(`a[data-u]${vis} .dot.I`).length, nR = g.querySelectorAll(`a[data-u]${vis} .dot.R, a[data-u]${vis} .dot.W`).length;
      m.innerHTML = (nI ? `<i class="I" title="${nI} ingevoegd">${nI}</i>` : '') + (nR ? `<i class="R" title="${nR} gewijzigd">${nR}</i>` : '');
    });
  }
  function crumb(act) {
    const c = document.getElementById('tcrumb'); if (!c) return;
    const anc = ancestors(act).reverse();
    if (!anc.length) { c.innerHTML = ''; c.hidden = true; return; }
    c.hidden = false;
    const q = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
    const part = g => {
      const en = label(g, 'en'), nl = label(g, 'nl');
      return `<button type="button" data-cg="${q(g.dataset.g)}" title="${q(nl.k + (nl.t ? ' · ' + nl.t : ''))}"><span class="en">${q(en.k)}</span><span class="nl">${q(nl.k)}</span></button>`;
    };
    const lg = anc[anc.length - 1], en = label(lg, 'en'), nl = label(lg, 'nl');
    c.innerHTML = '<div class="tck">' + anc.map(part).join('<span class="sep" aria-hidden="true">›</span>') + '</div>' +
      (en.t || nl.t ? `<div class="tct"><span class="en">${q(en.t)}</span><span class="nl">${q(nl.t)}</span></div>` : '');
  }
  function apply() {
    const t = toc(); if (!t) return;
    if (!t.querySelector('.tcrumb')) init(t);
    const act = t.querySelector('a[data-u].on');
    const anc = new Set(ancestors(act));
    const key = act ? act.dataset.u : null;
    if (key !== lastKey) { [...shut].forEach(k => { if (![...anc].some(g => keyOf(g) === k)) shut.delete(k); }); lastKey = key; }
    groups().forEach(g => {
      const k = keyOf(g);
      const isOpen = g.classList.contains('single') ? false : (open.has(k) || (anc.has(g) && !shut.has(k)));
      g.classList.toggle('closed', !isOpen);
      g.classList.toggle('has-on', anc.has(g));
      const h = g.querySelector(':scope > .tgh'); if (h) h.setAttribute('aria-expanded', isOpen);
    });
    counts();
    crumb(act);
    fitNum();
    if (act && act.offsetParent) {
      const r = act.getBoundingClientRect(), tr = t.getBoundingClientRect(), cr = (document.getElementById('tcrumb') || {offsetHeight: 0}).offsetHeight;
      if (r.top < tr.top + cr + 20 || r.bottom > tr.bottom - 20) t.scrollTop += r.top - tr.top - tr.height / 3;
    }
  }
  // nummerkolom op maat: meet elk nummer buiten beeld en zet de breedte van het breedste in --tocn
  let fitKey = null;
  function fitNum(force) {
    const t = toc(); if (!t) return;
    const key = document.body.className.match(/lang-\w+/g) + '|' + (document.fonts ? document.fonts.status : '');
    if (!force && key === fitKey) return;
    fitKey = key;
    const m = document.createElement('a'); m.className = 'tocmeasure'; m.setAttribute('aria-hidden', 'true');
    m.style.cssText = 'position:absolute;visibility:hidden;left:-9999px;top:0;display:block;white-space:nowrap';
    const sp = document.createElement('span'); sp.className = 'n'; m.appendChild(sp); t.appendChild(m);
    let max = 0; const seen = new Set();
    t.querySelectorAll('a[data-u] .n').forEach(n => {
      const h = n.innerHTML; if (seen.has(h)) return; seen.add(h);
      sp.innerHTML = h; max = Math.max(max, sp.getBoundingClientRect().width);
    });
    m.remove();
    if (max > 0) t.style.setProperty('--tocn', Math.ceil(max + 2) + 'px');
  }
  new MutationObserver(() => fitNum()).observe(document.body, {attributes: true, attributeFilter: ['class']});
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => fitNum(true));
  function click(e) {
    const t = toc(); if (!t || !t.contains(e.target)) return false;
    const cg = e.target.closest('[data-cg]');
    if (cg) {
      const g = groups().find(x => x.dataset.g === cg.dataset.cg); if (!g) return true;
      open.add(g.dataset.g); shut.delete(g.dataset.g); apply();
      const h = g.querySelector(':scope > .tgh'), cr = document.getElementById('tcrumb');
      t.scrollTop += h.getBoundingClientRect().top - t.getBoundingClientRect().top - (cr ? cr.offsetHeight : 0) - 6;
      return true;
    }
    const all = e.target.closest('[data-tocall]');
    if (all) {
      if (all.dataset.tocall === 'open') { groups().forEach(g => open.add(keyOf(g))); shut.clear(); }
      else { open.clear(); groups().forEach(g => shut.add(keyOf(g))); }
      apply(); return true;
    }
    const h = e.target.closest('.tgh');
    if (h) {
      if (h.dataset.go) { location.hash = h.dataset.go.slice(1); return true; }
      const g = h.parentElement, k = keyOf(g), isOpen = !g.classList.contains('closed');
      if (e.altKey) { // alt-klik: alleen deze open
        open.clear(); groups().forEach(x => shut.add(keyOf(x))); ancestors(g).forEach(x => { open.add(keyOf(x)); shut.delete(keyOf(x)); });
      } else if (isOpen) { open.delete(k); shut.add(k); }
      else { open.add(k); shut.delete(k); }
      apply(); return true;
    }
    return false;
  }
  document.addEventListener('click', e => { if (click(e)) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  return {apply, counts, fitNum};
})();
