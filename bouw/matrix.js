// Matrix op site/verbanden/: rijen = wet die verwijst, kolommen = wet die genoemd wordt (gegevens uit bouw/verwijzingen.py,
// alleen vanuit de hoofdteksten, ingevoegd door site.py). Klik op een cel: de artikelen eronder. Smal scherm: een lijst per wet.
(function () {
  const D = JSON.parse(document.getElementById('matrix-data').textContent), W = D.wetten;
  const KL = { groen: '--ins', paars: '--cor', rood: '--red', oranje: '--rep', blauw: '--act', geel: '--rec' };
  const kl = w => `var(${KL[w.k] || '--act'})`;
  const isNl = () => document.documentElement.lang === 'nl';
  const nm = w => `<span class="en">${w.en}</span><span class="nl">${w.nl}</span>`;
  const I = Object.fromEntries(W.map((w, i) => [w.m, i]));
  const N = W.map(() => W.map(() => []));
  D.rijen.forEach(r => { if (r.van in I && r.naar in I) N[I[r.van]][I[r.naar]].push(r); });
  const max = Math.max(1, ...N.flat().map(x => x.length));

  // ---- de matrix ----
  let h = '<thead><tr><th class="hoek"></th>' + W.map((w, j) => `<th scope="col" class="kol${j && W[j - 1].t !== w.t ? ' nt' : ''}" style="--k:${kl(w)}"><div><i></i>${nm(w)}</div></th>`).join('') + '</tr></thead><tbody>';
  W.forEach((w, i) => {
    h += `<tr class="${i && W[i - 1].t !== w.t ? 'nt' : ''}"><th scope="row" style="--k:${kl(w)}"><a href="../${w.m}/">${nm(w)}</a><i></i></th>`;
    W.forEach((x, j) => {
      const n = N[i][j].length, nt = j && W[j - 1].t !== x.t ? ' nt' : '';
      if (i === j) { h += `<td class="zelf${nt}"></td>`; return; }
      if (!n) { h += `<td class="leeg${nt}"></td>`; return; }
      const f = Math.sqrt(n / max);
      h += `<td class="vol${nt}" data-i="${i}" data-j="${j}" tabindex="0" style="--bg:color-mix(in srgb,${kl(w)} ${Math.round(14 + 86 * f)}%,transparent);${f > .55 ? 'color:var(--paper)' : ''}" aria-label="${w.en} → ${x.en}: ${n}">${n}</td>`;
    });
    h += '</tr>';
  });
  const tabel = document.getElementById('mx');
  tabel.innerHTML = h + '</tbody>';

  // ---- de artikelen bij een cel ----
  const lbl = (id, nl) => id.replace(/^art-/, nl ? 'art. ' : 'Art. ').replace(/^annex-?/, nl ? 'bijlage ' : 'Annex ').trim();
  function detail(i, j) {
    const a = W[i], b = W[j], rs = N[i][j], nl = isNl();
    tabel.querySelectorAll('.kies').forEach(x => x.classList.remove('kies'));
    const td = tabel.querySelector(`td[data-i="${i}"][data-j="${j}"]`); if (td) td.classList.add('kies');
    // per artikel van de verwijzende wet: de genoemde artikelen samen
    const per = new Map();
    rs.forEach(r => {
      const k = r.vid + '/' + r.va;
      if (!per.has(k)) per.set(k, { r, doel: new Map(), def: false });
      const p = per.get(k), sl = r.na ? r.nid + '/art-' + r.na : r.nid;
      p.doel.set(sl, r.na); if (r.soort === 'definitie') p.def = true;
    });
    const regels = [...per.values()].map(({ r, doel, def }) => {
      const ds = [...doel].filter(([, na]) => na).length ? [...doel].filter(([, na]) => na) : [...doel];   // "de wet" alleen als er geen artikel staat
      const naar = (nl ? b.nl : b.en) + ' ' + ds.map(([sl, na]) => `<a href="../${b.m}/#${sl}">${na ? (nl ? 'art. ' : 'Art. ') + na : (nl ? '(hele wet)' : '(whole act)')}</a>`).join(', ');
      return `<div class="r"><a href="../${a.m}/#${r.vid}/${r.va}">${r.vh} ${lbl(r.va, nl)}</a><span aria-hidden="true">→</span><span class="naar">${naar}${def ? `<b class="def">${nl ? 'begrip' : 'term'}</b>` : ''}</span></div>`;
    }).join('');
    document.getElementById('mxd').innerHTML = `<h2>${nl ? a.nl : a.en} → ${nl ? b.nl : b.en}</h2>`
      + `<p>${nl ? `${rs.length} verwijzingen in ${per.size} ${per.size === 1 ? 'artikel' : 'artikelen'}` : `${rs.length} references in ${per.size} ${per.size === 1 ? 'article' : 'articles'}`}</p>${regels}`;
  }
  tabel.addEventListener('click', e => { const td = e.target.closest('td.vol'); if (td) { detail(+td.dataset.i, +td.dataset.j); document.getElementById('mxd').scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } });
  tabel.addEventListener('keydown', e => { const td = e.target.closest('td.vol'); if (td && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); detail(+td.dataset.i, +td.dataset.j); } });
  // rij en kolom oplichten
  tabel.addEventListener('mouseover', e => {
    const td = e.target.closest('td'); tabel.querySelectorAll('.hl').forEach(x => x.classList.remove('hl'));
    if (!td) return; const tr = td.parentElement, j = [...tr.children].indexOf(td);
    tr.classList.add('hl'); tabel.querySelectorAll(`tr > :nth-child(${j + 1})`).forEach(x => x.classList.add('hl'));
  });
  tabel.addEventListener('mouseleave', () => tabel.querySelectorAll('.hl').forEach(x => x.classList.remove('hl')));
  // de grootste cel als begin
  let bi = 0, bj = 1; N.forEach((r, i) => r.forEach((x, j) => { if (x.length > N[bi][bj].length) { bi = i; bj = j; } }));
  // pas na het script van de pagina (dat de taal zet) de eerste cel tonen
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => detail(bi, bj)); else detail(bi, bj);
  document.querySelectorAll('.taal button').forEach(b => b.addEventListener('click', () => setTimeout(() => { const k = tabel.querySelector('.kies'); if (k) detail(+k.dataset.i, +k.dataset.j); })));

  // ---- smal scherm: per wet de wetten die hij noemt ----
  document.getElementById('mxl').innerHTML = W.map((w, i) => {
    const naar = W.map((x, j) => [j, N[i][j].length]).filter(([, n]) => n).sort((p, q) => q[1] - p[1]);
    if (!naar.length) return '';
    return `<details style="--k:${kl(w)}"><summary><i></i>${nm(w)}<small>${naar.reduce((s, [, n]) => s + n, 0)}</small></summary>`
      + naar.map(([j, n]) => `<button type="button" data-i="${i}" data-j="${j}"><span>→ ${nm(W[j])}</span><small>${n}</small></button>`).join('') + '</details>';
  }).join('');
  document.getElementById('mxl').addEventListener('click', e => { const b = e.target.closest('button[data-i]'); if (b) { detail(+b.dataset.i, +b.dataset.j); document.getElementById('mxd').scrollIntoView({ behavior: 'smooth' }); } });
})();
