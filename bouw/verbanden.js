// Chorddiagram op de startpagina: verwijzingen tussen de wetten (gegevens uit bouw/verwijzingen.py, ingevoegd door site.py).
// Een boog per wet (lengte = verwijzend + genoemd), op volgorde van thema; een band per paar wetten (breedte = aantal).
// Aanwijzen of focus: alleen de verbanden van die wet en een regel tekst; klik: naar de wet. Smal scherm: een lijst.
(function () {
  const el = document.getElementById('verbanden-data'); if (!el) return;
  const D = JSON.parse(el.textContent), W = D.wetten;
  const vak = document.querySelector('.vb'), svg = vak.querySelector('svg'), info = vak.querySelector('.info');
  const KL = { groen: '--ins', paars: '--cor', rood: '--red', oranje: '--rep', blauw: '--act', geel: '--rec' };
  const kl = w => `var(${KL[w.k] || '--act'})`;
  const isNl = () => document.documentElement.lang === 'nl';
  const naam = w => `<tspan class="en">${w.en}</tspan><tspan class="nl">${w.nl}</tspan>`;
  const inN = W.map(() => 0), uitN = W.map(() => 0);
  D.paren.forEach(([a, b, n]) => { uitN[a] += n; inN[b] += n; });

  // ---- de ring ----
  const B = 1080, H = 760, cx = B / 2, cy = H / 2, R = 270, dik = 14;
  svg.setAttribute('viewBox', `0 0 ${B} ${H}`);
  const tot = W.map((w, i) => Math.max(inN[i] + uitN[i], 3)), som = tot.reduce((a, b) => a + b, 0);
  const gat = 0.012, tgat = 0.05, nth = new Set(W.map(w => w.t)).size;
  const ruimte = 2 * Math.PI - gat * W.length - tgat * nth;
  let a = -Math.PI / 2, vorig = null; const A = [];
  W.forEach((w, i) => { if (w.t !== vorig) { a += tgat; vorig = w.t; } const l = tot[i] / som * ruimte; A.push({ a0: a, a1: a + l, pos: a }); a += l + gat; });
  const pt = (r, t) => [cx + r * Math.cos(t), cy + r * Math.sin(t)];
  const boog = (r1, r2, t0, t1) => {
    const [x1, y1] = pt(r2, t0), [x2, y2] = pt(r2, t1), [x3, y3] = pt(r1, t1), [x4, y4] = pt(r1, t0), g = t1 - t0 > Math.PI ? 1 : 0;
    return `M${x1},${y1}A${r2},${r2} 0 ${g} 1 ${x2},${y2}L${x3},${y3}A${r1},${r1} 0 ${g} 0 ${x4},${y4}Z`;
  };
  // per wet eerst de uitgaande, dan de inkomende stukken, grootste eerst
  const P = D.paren.map(([v, n2, n]) => ({ v, n2, n })).sort((x, y) => y.n - x.n);
  W.forEach((w, i) => {
    const s = (A[i].a1 - A[i].a0) / tot[i];
    P.filter(p => p.v === i).forEach(p => { p.s0 = A[i].pos; p.s1 = A[i].pos += p.n * s; });
    P.filter(p => p.n2 === i).forEach(p => { p.t0 = A[i].pos; p.t1 = A[i].pos += p.n * s; });
  });
  let s = '';
  P.slice().reverse().forEach(p => {
    const r = R - 2, [a1, b1] = pt(r, p.s0), [a2, b2] = pt(r, p.s1), [c1, d1] = pt(r, p.t0), [c2, d2] = pt(r, p.t1);
    s += `<path class="band" data-v="${p.v}" data-n="${p.n2}" d="M${a1},${b1}A${r},${r} 0 0 1 ${a2},${b2}Q${cx},${cy} ${c1},${d1}A${r},${r} 0 0 1 ${c2},${d2}Q${cx},${cy} ${a1},${b1}Z" style="fill:${kl(W[p.v])}"/>`;
  });
  W.forEach((w, i) => {
    const m = (A[i].a0 + A[i].a1) / 2, [x, y] = pt(R + dik + 10, m), deg = m * 180 / Math.PI, links = Math.cos(m) < 0;
    s += `<a class="wet" data-i="${i}" href="${w.m}/"><path d="${boog(R, R + dik, A[i].a0, A[i].a1)}" style="fill:${kl(w)}"/>`
       + `<text transform="translate(${x},${y}) rotate(${links ? deg + 180 : deg})" text-anchor="${links ? 'end' : 'start'}" dy=".35em">${naam(w)}</text></a>`;
  });
  svg.innerHTML = s;

  // ---- aanwijzen ----
  function toon(i) {
    svg.querySelectorAll('.aan').forEach(e => e.classList.remove('aan'));
    if (i == null) { vak.classList.remove('dim'); info.innerHTML = '&nbsp;'; return; }
    vak.classList.add('dim');
    const buren = new Set([i]);
    svg.querySelectorAll(`.band[data-v="${i}"], .band[data-n="${i}"]`).forEach(e => { e.classList.add('aan'); buren.add(+e.dataset.v); buren.add(+e.dataset.n); });
    buren.forEach(j => svg.querySelector(`.wet[data-i="${j}"]`).classList.add('aan'));
    const w = W[i], nu = P.filter(p => p.v === i).length, ni = P.filter(p => p.n2 === i).length, nl = isNl();
    const uit = nu ? (nl ? `verwijst ${uitN[i]}× naar ${nu} ${nu === 1 ? 'andere wet' : 'andere wetten'}` : `refers ${uitN[i]}× to ${nu} other ${nu === 1 ? 'law' : 'laws'}`)
                   : (nl ? 'verwijst niet naar andere wetten op deze site' : 'does not refer to other laws on this site');
    const inn = ni ? (nl ? `wordt ${inN[i]}× genoemd door ${ni} ${ni === 1 ? 'wet' : 'wetten'}` : `is cited ${inN[i]}× by ${ni} ${ni === 1 ? 'law' : 'laws'}`)
                   : (nl ? 'wordt niet genoemd door andere wetten op deze site' : 'is not cited by other laws on this site');
    info.textContent = `${nl ? w.nl : w.en}: ${uit}, ${inn}.`;
  }
  svg.querySelectorAll('.wet').forEach(e => {
    e.addEventListener('mouseenter', () => toon(+e.dataset.i));
    e.addEventListener('focus', () => toon(+e.dataset.i));
    e.addEventListener('blur', () => toon(null));
  });
  svg.querySelectorAll('.band').forEach(e => e.addEventListener('mouseenter', () => toon(+e.dataset.v)));
  svg.addEventListener('mouseleave', () => toon(null));
  info.innerHTML = '&nbsp;';

  // ---- smal scherm: de meest genoemde wetten als lijst ----
  const top = W.map((w, i) => i).filter(i => inN[i]).sort((x, y) => inN[y] - inN[x]).slice(0, 8), max = inN[top[0]] || 1;
  vak.querySelector('.vb-lijst').innerHTML = top.map(i => `<a href="${W[i].m}/"><span>${naam(W[i]).replace(/tspan/g, 'span')}</span>`
    + `<i style="width:${Math.max(4, inN[i] / max * 100)}%;background:${kl(W[i])}"></i><small>${inN[i]}</small></a>`).join('');
})();
