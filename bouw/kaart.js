// Begrippenkaart op site/begrippen/: welke wet neemt welk begrip over, en welke begrippen meer wetten elk zelf
// definiëren (gegevens uit bouw/begrippen.py, ingevoegd door site.py). Zoeken, filteren op soort en op bron.
(function () {
  const D = JSON.parse(document.getElementById('kaart-data').textContent), W = Object.fromEntries(D.wetten.map(w => [w.m, w]));
  const KL = { groen: '--ins', paars: '--cor', rood: '--red', oranje: '--rep', blauw: '--act', geel: '--rec' };
  const kl = m => `var(${KL[(W[m] || {}).k] || '--faint'})`;
  const esc = s => String(s || '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const twee = (en, nl) => `<span class="en">${en}</span><span class="nl">${nl}</span>`;
  const naam = m => twee(esc(W[m].en), esc(W[m].nl));
  // naam van een bron: de afkorting als de wet op de site staat, anders de handeling (kort: Verordening (EU) 2019/1020)
  const bronEn = v => v.m && W[v.m] ? esc(W[v.m].en) : esc(v.h);
  const bronNl = v => v.m && W[v.m] ? esc(W[v.m].nl) : esc(v.h.replace(/^Regulation /, 'Verordening ').replace(/^Directive /, 'Richtlijn ').replace(/^Decision /, 'Besluit ').replace(/ No /, ' nr. '));
  const bron = v => twee(bronEn(v), bronNl(v));
  const isNl = () => document.documentElement.lang === 'nl';
  const plek = v => v.na ? twee(`Art. ${esc(v.na)}${v.p ? `, point (${esc(v.p)})` : ''}`, `art. ${esc(v.na)}${v.p ? `, punt ${esc(v.p)}` : ''}`) : '';
  const G = D.begrippen.map((g, i) => {
    const eigen = g.defs.filter(x => !x.van), over = g.defs.filter(x => x.van);
    return { ...g, i, eigen, over, wetten: [...new Set(g.defs.map(x => x.m))], zoek: [g.en, g.nl, ...(g.ook || [])].join(' ').toLowerCase() };
  });
  const st = { q: '', soort: 'alle', bron: '' };

  // ---- bronnen: uit welke handelingen worden begrippen overgenomen ----
  const max = Math.max(1, ...D.bronnen.map(b => b.n));
  document.getElementById('kb').innerHTML = D.bronnen.slice(0, 12).map(b =>
    `<button type="button" data-c="${b.c}" style="--k:${b.m ? kl(b.m) : 'var(--faint)'}"><span class="kbn">${bron(b)}</span><span class="kbb"><i style="width:${Math.round(100 * b.n / max)}%"></i></span><small>${b.n}</small></button>`).join('')
    + (D.bronnen.length > 12 ? `<p class="kbr">${twee(`and ${D.bronnen.length - 12} other acts`, `en ${D.bronnen.length - 12} andere handelingen`)}</p>` : '');

  // ---- één begrip ----
  function rij(x) {
    const w = W[x.m], v = x.van;
    const waar = `<a class="kw" href="../${x.m}/#${esc(x.a)}" style="--k:${kl(x.m)}"><i></i><b>${naam(x.m)}</b> <small>${twee(esc(x.w), esc(x.wn))}</small></a>`;
    let hoe;
    if (!v) hoe = `<span class="ks eigen">${twee('own definition', 'eigen definitie')}</span>`;
    else {
      const doel = v.m && v.a ? `<a href="../${v.m}/#${esc(v.a)}">` : '<span>';
      const sluit = v.m && v.a ? '</a>' : '</span>';
      hoe = `<span class="ks over${v.s ? ' verw' : ''}">${v.s ? twee('refers to', 'verwijst naar') : twee('taken from', 'overgenomen uit')} ${doel}${bron(v)}${v.na ? ' ' + plek(v) : ''}${sluit}</span>`;
    }
    return `<div class="kr">${waar}${hoe}<p class="kt">${twee(esc(x.t), esc(x.tn || x.t))}</p></div>`;
  }
  function kaart(g) {
    const stip = g.wetten.map(m => `<i style="--k:${kl(m)}" title="${esc(W[m].en)}"></i>`).join('');
    const n = g.wetten.length, wn = twee(n === 1 ? '1 law' : `${n} laws`, n === 1 ? '1 wet' : `${n} wetten`);
    const tel = g.over.length ? `${wn} · ${twee(`${g.over.length} taken over`, `${g.over.length} overgenomen`)}` : `${wn} · ${twee('each its own', 'elk een eigen')}`;
    const ook = g.ook ? `<span class="kook en">also: ${g.ook.map(esc).join(', ')}</span>` : '';   // andere vorm (enkelvoud of meervoud), alleen in het Engels
    return `<details class="kg"><summary><span class="kn">${twee(esc(g.en), esc(g.nl || g.en))}${ook}</span><span class="kd">${stip}</span><small>${tel}</small></summary><div class="kin" data-i="${g.i}"></div></details>`;
  }

  // ---- lijst ----
  const L = document.getElementById('kl'), T = document.getElementById('kt');
  function toon() {
    const q = st.q.trim().toLowerCase();
    const sel = G.filter(g => (!q || g.zoek.includes(q) || g.wetten.some(m => (W[m].en + ' ' + W[m].nl).toLowerCase().includes(q)))
      && (st.soort === 'alle' || (st.soort === 'over' ? g.over.length : g.eigen.length > 1))
      && (!st.bron || g.over.some(x => x.van.c === st.bron)));
    const nl = isNl();
    sel.sort((a, b) => nl ? (a.nl || a.en).localeCompare(b.nl || b.en, 'nl') : a.en.localeCompare(b.en, 'en'));
    L.innerHTML = sel.map(kaart).join('') || `<p class="kleeg">${twee('No terms found.', 'Geen begrippen gevonden.')}</p>`;
    const bk = st.bron && D.bronnen.find(x => x.c === st.bron);
    T.innerHTML = twee(`${sel.length} of ${G.length} terms`, `${sel.length} van ${G.length} begrippen`)
      + (bk ? ` · <button type="button" class="kfx">${twee('from', 'uit')} ${bron(bk)} ✕</button>` : '');
    document.querySelectorAll('#kb button').forEach(b => b.classList.toggle('aan', b.dataset.c === st.bron));
  }
  L.addEventListener('toggle', e => {
    const d = e.target;
    if (d.open && !d.dataset.vol) { const box = d.querySelector('.kin'), g = G[+box.dataset.i]; box.innerHTML = g.eigen.concat(g.over).map(rij).join(''); d.dataset.vol = 1; }
  }, true);
  T.addEventListener('click', e => { if (e.target.closest('.kfx')) { st.bron = ''; toon(); } });
  document.getElementById('kq').addEventListener('input', e => { st.q = e.target.value; toon(); });
  document.querySelectorAll('#ks button').forEach(b => b.addEventListener('click', () => {
    st.soort = b.dataset.s; document.querySelectorAll('#ks button').forEach(x => x.setAttribute('aria-pressed', x === b)); toon();
  }));
  document.getElementById('kb').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    st.bron = st.bron === b.dataset.c ? '' : b.dataset.c; toon();
    if (st.bron) L.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  // andere taal: opnieuw sorteren
  // (de taalknop van de pagina zet html lang; het script daarvoor draait na dit script, dus eerst de taal van nu bepalen)
  let taal = (() => { try { return localStorage.getItem('taal') || ((navigator.language || '').toLowerCase().startsWith('nl') ? 'nl' : 'en'); } catch (e) { return 'en'; } })();
  document.documentElement.lang = taal;
  new MutationObserver(() => { if (document.documentElement.lang !== taal) { taal = document.documentElement.lang; toon(); } }).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  // een begrip in de URL (#personal-data) opent dat begrip
  const slug = x => x.toLowerCase().replace(/\s+/g, '-');
  const h = slug(decodeURIComponent(location.hash.slice(1)));
  toon();
  if (h) { const d = [...L.querySelectorAll('details.kg')].find(x => { const g = G[+x.querySelector('.kin').dataset.i]; return [g.en, ...(g.ook || [])].some(t => slug(t) === h); }); if (d) { d.open = true; d.scrollIntoView({ block: 'start' }); } }
})();
