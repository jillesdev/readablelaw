#!/usr/bin/env python3
"""Browsertest: laadt elke pagina van de gebouwde site in een echte browser (Chromium, via Playwright).

Gebruik: python3 bouw/test_browser.py [MAP ...] [--deel K/N] [--telling PAD]
         (zonder MAP: alle pagina's; nodig: pip install playwright, en lokaal Chrome of `python -m playwright install chromium`)
  --deel K/N     alleen de pagina's van dat deel (verdeling.py). De workflow draait alle delen tegelijk. Controles over de hele site ("er
                 is genoeg gezocht en gesprongen") kan een deel niet doen: test_verdeling.py doet ze daarna over de tellingen samen.
  --telling PAD  schrijft op welke pagina's zijn geladen en hoeveel er is gecontroleerd (JSON)

Per pagina, op desktop (1280 px, licht) en telefoon (390 px, donker):
  - geen JavaScript-fout en geen foutmelding in de console;
  - de pagina is niet breder dan het scherm (een tabel die binnen haar eigen kader scrolt, mag);
  - in de lezer, per handeling en in het Engels, het Nederlands en EN+NL: alle eenheden uit het gegevensblok staan
    als artikel op het scherm, en elk woord van de tekst in de gegevens staat ook in de getoonde tekst (de opmaak in
    lezer.js verliest niets). Samen met test_tekst.py (bron -> gegevens) dekt dit bron -> scherm;
  - de inhoudsopgave linkt alleen naar artikelen die bestaan, en elke tussenkop van een bijlage daarin naar een kop in de tekst;
  - de link naar EUR-Lex opent de versie die de pagina toont (geconsolideerd of oorspronkelijk), in het Engels en het
    Nederlands, en op de uitgebreide eIDAS-pagina ook met het vinkje Geconsolideerd uit;
  - gaat de getoonde versie pas later in, dan staat dat met de datum boven de tekst, en anders niet;
  - "artikel 2 van de bijlage bij Aanbeveling 2003/361/EG" linkt naar die aanbeveling op EUR-Lex, in de taal van de tekst, en
    nooit naar artikel 2 van de wet op de pagina; bij "die aanbeveling" of "die bijlage" staat er geen link;
  - een opengeklapt blok "Overwegingen bij de wijziging door ..." toont in het Engels, het Nederlands en EN+NL de overwegingen van
    dat wijzigingsbesluit, ook na het wisselen van taal, en niet die van de wet zelf;
  - nergens staat een ruwe nootcode ({fn:29}, {noot:1}) in beeld: ook niet in de opengeklapte begrippenlijst, de popup van elk begrip en,
    op de uitgebreide eIDAS-pagina, elk tabblad, elke handeling en het paneel met overwegingen;
  - het hulppaneel zegt wat automatisch is gecontroleerd en wat een inschatting is, zichtbaar zonder uitklappen: in de lezer in de taal
    van de interface, op de uitgebreide eIDAS-pagina in het Nederlands en het Engels. Wat er staat, past bij de pagina;
  - bij elk artikel dat een uitvoeringshandeling in haar aanhef als grondslag noemt, staat de knop "Uitvoeringshandelingen" met het
    juiste aantal, en bij geen ander artikel; bij het artikel met de meeste handelingen toont het paneel precies die handelingen met
    hun grondslag, in de taal van de tekst, en opent de link de handeling;
  - normen: de knop per handeling en per artikel of bijlage staat er met het juiste aantal, en nergens anders; het paneel toont in het
    Engels, het Nederlands en EN+NL per organisatie de namen, versies, titels, adressen en vindplaatsen uit de gegevens, en bij ISO de bron
    van de titels; elke vindplaats springt naar die vermelding in beeld, ook als het adres al op dat artikel of die bijlage stond; zoeken op
    een nummer vindt elke andere schrijfwijze ("119 472 -2", "ISO27001", "17065/2012", "IETF 7515"), evenveel als in de gegevens geteld;
  - gewoon zoeken vindt elke plaats: de drie woorden die het vaakst voorkomen (en "ETSI") geven in de hoofdtekst evenveel treffers als er op
    de pagina staan, in het Engels en het Nederlands;
  - een link in het zijpaneel ("Verwezen vanuit", "Overwegingen", "Ook bij") springt ook als het adres al op die plek staat, op desktop en
    telefoon, in de lezer en op de uitgebreide eIDAS-pagina;
  - begrippenkaart en verbandenpagina: elke link naar een leesversie wijst naar een eenheid die bestaat.
Verzoeken naar andere hosts (de bezoekersteller) worden geblokkeerd. Elke fout is een FOUT; de site gaat niet online.
"""
import functools, http.server, json, os, re, sys, threading, time
from collections import Counter
import verdeling

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")
FOUTEN = []
SCHERMEN = [("desktop", {"width": 1280, "height": 800}, "light"), ("telefoon", {"width": 390, "height": 844}, "dark")]

def fout(waar, wat):
    FOUTEN.append(f"FOUT {waar}: {wat}")
    print(FOUTEN[-1], flush=True)

class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

def server():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Stil, directory=SITE))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}"

# te brede elementen: rechterrand buiten het scherm, niet binnen een eigen scrollkader
BREEDTE_JS = """() => {
  const w = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth <= w + 1) return null;
  const scrollt = el => { for (let p = el.parentElement; p; p = p.parentElement) {
      const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') return true; } return false; };
  const te = [...document.querySelectorAll('body *')].filter(el => { const r = el.getBoundingClientRect();
      return r.width && r.right > w + 1 && !scrollt(el); }).slice(0, 3)
      .map(el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '')
           + ' (' + Math.round(el.getBoundingClientRect().right) + ' px): ' + (el.textContent || '').trim().slice(0, 50));
  return {breed: document.documentElement.scrollWidth, scherm: w, te};
}"""

# getoonde tekst tegen het gegevensblok, voor de handeling die nu op het scherm staat
TEKST_JS = r"""(taal) => {
  const d = JSON.parse(document.getElementById('wet').textContent);
  const arts = [...document.querySelectorAll('article.u')];
  if (!arts.length) return {fout: 'geen artikelen op het scherm'};
  const hid = arts[0].id.split('/')[0];
  const h = d.handelingen.find(x => x.id === hid);
  if (!h) return {fout: 'handeling ' + hid + ' niet in de gegevens'};
  // weg: voetnoottekens, afbeeldingen, en bij een link (Basiswettenbestand) het doel tussen \ue000 en \ue001
  const woorden = s => (s || '').replace(/\{(fn|noot):[^}]*\}/g, ' ').replace(/\ue010[^\ue011]*\ue011/g, ' ')
      .replace(/\ue000[^\ue001]*\ue001/g, ' ')
      .toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
  // de lezer tekent artikelen buiten beeld pas als ze in beeld komen (content-visibility:auto in lezer.css); innerText per
  // artikel is dan leeg. De DOM is dezelfde, dus voor het lezen hier alles tekenen.
  if (!document.getElementById('tt-cv')) { const st = document.createElement('style'); st.id = 'tt-cv'; st.textContent = 'article.u{content-visibility:visible!important}'; document.head.append(st); }
  // een voetnootcijfer staat tegen het woord ervoor ("Council1"): spatie ervoor, alleen voor het lezen
  document.querySelectorAll('article.u sup').forEach(s => { if (!s.dataset.tt) { s.dataset.tt = 1; s.before(' '); s.after(' '); } });
  const getoond = new Map(arts.map(a => [a.id.slice(hid.length + 1), a]));
  const uit = {hid, eenheden: h.eenheden.length, getoond: arts.length, ontbreekt: [], mist: [], labels: []};
  for (const u of h.eenheden) {
    if (u.weg) continue;   // geschrapt: geen tekst, de lezer toont het alleen in de inhoudsopgave
    const a = getoond.get(u.id);
    if (!a) { uit.ontbreekt.push(u.id); continue; }
    const scherm = new Counter(woorden(a.innerText));
    const talen = taal === 'ennl' ? ['en', 'nl'] : [taal];
    for (const t of talen) {
      if (!(u[t] || []).length) continue;
      const nodig = new Counter([]);
      for (const p of u[t]) for (const b of p.b || []) for (const sg of b) {
        if (sg.del) continue;
        nodig.add(woorden(sg.tabel ? sg.tabel.map(r => r.join(' ')).join(' ') : sg.t));
      }
      const mist = [];
      for (const [w, n] of nodig.m) if ((scherm.m.get(w) || 0) < (talen.length > 1 ? 1 : n)) mist.push(w);
      if (mist.length) uit.mist.push(u.id + ' (' + t + '): ' + mist.slice(0, 12).join(' '));
    }
  }
  // een label dat in de smalle kolom voor puntnummers over meer regels breekt ("(res|ide|nt_|add|ress)"); alleen als het langer is dan een hele regel mag dat
  // of een opsommingsteken tussen haakjes ("(—)")
  for (const e of document.querySelectorAll('article.u .lb')) {
    if (/^\([^\p{L}\p{N}]*\)$/u.test(e.textContent)) { uit.labels.push(e.textContent); continue; }
    if (e.textContent.length < 4) continue;
    const r = new Range(); r.selectNodeContents(e);
    if (new Set([...r.getClientRects()].map(q => Math.round(q.top))).size > 1 && e.offsetWidth < e.parentElement.offsetWidth * .6) uit.labels.push(e.textContent);
  }
  return uit;
  function Counter(ws) { const m = new Map(); const c = {m, add(l) { for (const w of l) m.set(w, (m.get(w) || 0) + 1); }}; c.add(ws); return c; }
}"""

def kies_taal(page, taal):
    """Taalknop (data-t: en, nl, both), via JavaScript. Op de telefoon schakelt een klik door naar de volgende taal
    (en, nl, both), dus klikken tot de gevraagde knop ingedrukt is."""
    t = "both" if taal == "ennl" else taal
    for _ in range(4):
        if page.evaluate("t => document.querySelector(`button[data-t='${t}']`).getAttribute('aria-pressed') === 'true'", t):
            break
        page.evaluate("t => document.querySelector(`button[data-t='${t}']`).click()", t)
        page.wait_for_timeout(100)
    else:
        fout(page.url, f"taal {taal} niet te kiezen")

NL_NUM_JS = r"""() => {
  const LAT = ['bis','ter','quater','quinquies','sexies','septies','octies','nonies','decies','undecies','duodecies','terdecies','quaterdecies','quindecies','sexdecies','septdecies','octodecies','novodecies','vicies','unvicies','duovicies','tervicies','quatervicies'];
  const uit = [];
  document.querySelectorAll('.anum[lang="nl"] a.self').forEach(a => { if (/^Artikel \d+[a-z]$/.test(a.textContent.trim())) uit.push(`Engels nummer in de Nederlandse kop: ${a.textContent.trim()}`); });
  document.querySelectorAll('[lang="nl"] a.xr[href^="#"]').forEach(a => {
    const m = /^artikel (\d+) ([a-z]+)$/i.exec(a.textContent.trim()); if (!m || !LAT.includes(m[2].toLowerCase())) return;
    const doel = 'art-' + m[1] + String.fromCharCode(97 + LAT.indexOf(m[2].toLowerCase()));
    if (!a.getAttribute('href').endsWith('/' + doel)) uit.push(`${a.textContent.trim()} linkt naar ${a.getAttribute('href')}`);
  });
  return uit;
}"""

# "artikel 2, lid 3, van de bijlage bij Aanbeveling 2003/361/EG": het artikel hoort bij het andere document. Zoekt in de getoonde
# tekst (artikelen en overwegingen), los van de herkenning in lezer.js, en geeft per plek het verwachte en het gevonden doel.
BIJLAGE_JS = r"""() => {
  document.querySelectorAll('details.ow').forEach(d => { d.open = true; });
  return new Promise(klaar => setTimeout(() => {
    const uit = {n: 0, mis: []};
    // tussen het artikel en de bijlage alleen leden, punten en nummers: geen ander artikel, geen einde van de zin
    const ZIN = {en: /\bArticles? \d+[a-z]?(?:\(\d+[a-z]?\))?(?=((?:(?!Article|Annex|\. |;)[^\n]){0,60}?) of (that Annex\b|the Annex to (?!this\b)(?:(?:Commission |Council )?Recommendation (?:\((?:EU|EC)\) )?(\d{4})\/(\d+))?))/g,
                 nl: /\bartikel(?:en)? \d+(?: [a-z]+(?:ies|bis|ter|quater))?(?=((?:(?!artikel|bijlage|\. |;)[^\n]){0,60}?) van (die bijlage\b|de bijlage bij (?!deze\b|dit\b)(?:Aanbeveling (?:\((?:EU|EG)\) )?(\d{4})\/(\d+))?))/gi};
    document.querySelectorAll('article.u p, article.u span[lang], details.ow [lang]').forEach(p => {
      if (p.querySelector('p, [lang]') || p.closest('.begr')) return;   // de begrippenlijst toont platte tekst, zonder links
      const taal = p.closest('[lang]').lang, zin = ZIN[taal]; if (!zin) return;
      const tekst = p.textContent; if (!/Annex|bijlage/i.test(tekst)) return;
      const links = [...p.querySelectorAll('a.xr')].map(a => { const r = document.createRange(); r.setStart(p, 0); r.setEndBefore(a); return [r.toString().length, a.getAttribute('href')]; });
      for (const m of tekst.matchAll(zin)) {
        uit.n++;
        const l = links.find(x => x[0] === m.index), is = l ? l[1] : null;
        const goed = m[3] ? `https://eur-lex.europa.eu/legal-content/${taal.toUpperCase()}/TXT/?uri=CELEX:3${m[3]}H${m[4].padStart(4, '0')}` : null;
        if (is !== goed) uit.mis.push(`"${tekst.slice(m.index, m.index + 70)}" (${taal}) linkt naar ${is}, verwacht ${goed || 'geen link'}`);
      }
    });
    klaar(uit);
  }, 50));
}"""
BIJLAGEN = Counter()   # gecontroleerde plekken per pagina

# de overwegingen van elk blok zoals ze op het scherm staan: {id van het blok: {id van de overweging: {taal: tekst}}}
OW_JS = """() => Object.fromEntries([...document.querySelectorAll('details.ow:not(.begr)')].map(d => [d.id, {open: d.open,
  rijen: Object.fromEntries([...d.querySelectorAll('.rij[id]')].map(r => [r.id, Object.fromEntries([...r.querySelectorAll('span[lang]')].map(s => [s.lang, s.textContent]))]))}]))"""

def overwegingen_per_blok(page, waar, h):
    """Klap alle blokken met overwegingen open en wissel van taal: elk blok houdt zijn eigen overwegingen (herteken() in lezer.js)."""
    kaal = lambda t: re.sub(r"[\W_]+", "", re.sub(r"\{(?:fn|noot):[^}]*\}", "", t))
    blokken = {f"{h['id']}/recitals": ("", h["overwegingen"])}
    for w in h["owWijz"]:
        pref = w["kort"].replace("/", "-") + "-"
        blokken[f"{h['id']}/recitals-{pref[:-1]}"] = (pref, w["overwegingen"])
    kies_taal(page, "en")
    page.evaluate("() => document.querySelectorAll('details.ow:not(.begr)').forEach(d => { d.open = true; })")
    page.wait_for_timeout(200)
    for taal in ("en", "nl", "ennl", "en"):
        kies_taal(page, taal)
        page.wait_for_timeout(200)
        er = page.evaluate(OW_JS)
        for bid, (pref, lijst) in blokken.items():
            b = er.get(bid) or {"open": False, "rijen": {}}
            if not b["open"] or list(b["rijen"]) != [f"{h['id']}/rct-{pref}{o['n']}" for o in lijst]:
                fout(f"{waar} {taal}", f"blok {bid}: {len(b['rijen'])} overwegingen ({' '.join(list(b['rijen'])[:2])}), verwacht {len(lijst)} van {pref[:-1] or 'de wet zelf'}"); continue
            for o in lijst:
                rij = b["rijen"][f"{h['id']}/rct-{pref}{o['n']}"]
                for t in (("en", "nl") if taal == "ennl" else (taal,)):
                    if o.get(t) and not kaal(rij.get(t, "")).startswith(kaal(o[t])[:80]):
                        fout(f"{waar} {taal}", f"blok {bid}, overweging {o['n']}: '{rij.get(t, '')[:60]}' is niet de tekst uit de gegevens"); break

# ruwe nootcodes in de tekst van de pagina, ook in delen die pas in beeld komen; popup: ook in de popup van elk begrip
CODES_JS = r"""(popup) => {
  const uit = new Set(), CODE = /\{(?:fn|noot):/;
  const lees = (el, waar) => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) if (CODE.test(n.data) && !n.parentElement.closest('script,style,template')) uit.add(waar + '"' + n.data.slice(Math.max(0, n.data.search(CODE) - 50), n.data.search(CODE) + 20).trim() + '"'); };
  lees(document.body, '');
  if (popup) {
    const gehad = new Set();
    document.querySelectorAll('.term, .dft').forEach(el => {
      const k = JSON.stringify(Object.entries(el.dataset).sort()); if (gehad.has(k)) return; gehad.add(k);
      el.click(); const p = document.getElementById('defpop'); if (p && p.classList.contains('show')) lees(p, 'popup: '); document.body.click();
    });
  }
  return [...uit];
}"""

def codes(page, waar, popup=False):
    for c in page.evaluate(CODES_JS, popup)[:5]:
        fout(waar, f"ruwe nootcode in beeld: {c}")

def begrippenlijst(page, waar, h, taal):
    """De begrippenlijst boven de tekst opengeklapt: elk begrip staat erin, zonder nootcodes."""
    t = "nl" if h.get("bwb") else taal
    n = sum(b["taal"] == t for b in h.get("begrippen") or [])
    if not n:
        return
    page.evaluate("() => { const d = document.querySelector('details.begr'); if (d) d.open = true; }")
    try:
        page.wait_for_function("n => document.querySelectorAll('details.begr .rij').length === n", arg=n, timeout=5000)
    except Exception:
        fout(waar, f"begrippenlijst toont {page.locator('details.begr .rij').count()} begrippen, verwacht {n}")

def eidas_codes(page, waar):
    """Uitgebreide eIDAS-pagina: elk tabblad, elke handeling en het paneel met overwegingen zonder nootcodes, in beide talen."""
    for v in page.evaluate("() => [...document.querySelectorAll('section.view')].map(s => s.id.slice(2)).filter(v => v !== 'doc' && v !== 'text')"):
        page.evaluate("v => { location.hash = '#view/' + v; }", v)
        page.wait_for_function("v => !document.getElementById('v-' + v).hidden", arg=v, timeout=15000)
        page.evaluate("() => document.querySelectorAll('section.view:not([hidden]) details').forEach(d => { d.open = true; })")
        page.wait_for_timeout(100)
        codes(page, f"{waar} tabblad {v}")
        if v == "gloss":
            vindplaatsen = page.evaluate("() => [...new Set([...document.querySelectorAll('.gsrc a')].map(a => a.getAttribute('href')))]")
    for did in page.evaluate("() => { const d = JSON.parse(document.getElementById('docs').textContent).docs; return Object.keys(d).filter(k => d[k].kind === 'cir'); }"):
        page.evaluate("h => { location.hash = '#doc/' + h; }", did)
        page.wait_for_function("nr => { const a = document.querySelector('.dmeta a[data-act]'); return a && a.dataset.act === nr; }", arg=did[4:].replace("-", "/"), timeout=15000)
        codes(page, f"{waar} {did}", True)
        # tabblad Begrippen: elke vindplaats in deze handeling staat op de pagina (2015/1502 en 2025/2531, 28 december 2026)
        for h in [h for h in vindplaatsen if h.startswith(f"#doc/{did}/")]:
            if not page.evaluate("i => !!document.getElementById(i)", h.split("/", 2)[2]):
                fout(waar, f"tabblad Begrippen: vindplaats {h} bestaat niet")
    page.evaluate("() => { location.hash = '#art-3'; }")
    page.wait_for_function("() => !document.getElementById('v-text').hidden", timeout=15000)
    codes(page, f"{waar} tekst", True)
    for h in [h for h in vindplaatsen if not h.startswith("#doc/")]:
        if not page.evaluate("i => !!document.getElementById(i)", h[1:]):
            fout(waar, f"tabblad Begrippen: vindplaats {h} bestaat niet")
    for c in page.evaluate("""() => [...new Set([...document.querySelectorAll('#v-text [data-rec]')].map(b => b.dataset.rec))].filter(id => {
          document.querySelector(`#v-text [data-rec="${id}"]`).click(); return /\\{(fn|noot):/.test(document.getElementById('pbody').textContent); })"""):
        fout(waar, f"ruwe nootcode in het paneel met overwegingen bij {c}")

# de punten in het hulppaneel die zonder uitklappen in beeld staan, met hun taal
HULP_JS = """() => { const b = document.getElementById('helpBtn'); if (!document.body.classList.contains('panel-open')) b.click();
  const uit = [...document.querySelectorAll('#pbody .helpl li')].filter(li => !li.closest('details') && li.getClientRects().length)
    .map(li => [(li.closest('[lang]') || {}).lang || '', li.querySelector('b').textContent, li.textContent]);
  const na = [...document.querySelectorAll('#pbody > *')].map(e => e.className); const alles = document.getElementById('pbody').textContent; document.querySelector('.panel .x').click(); return {uit, na, alles}; }"""
HULP = {"nl": ("Automatisch gecontroleerd.", "Een inschatting.", "Een controle kan iets missen."),
        "en": ("Checked automatically.", "An estimate.", "A check can miss something.")}

def hulpblok(page, waar, talen, d=None):
    """Wat is gecontroleerd en wat een inschatting is: na de drie taken, voor Alle functies, in de juiste taal, passend bij de pagina."""
    h = page.evaluate(HULP_JS)
    punten = [x[1] for x in h["uit"]]
    if punten[3:] != [k for t in talen for k in HULP[t]] or h["na"].index("helpm") < h["na"].index("helpl helpc"):
        fout(waar, f"hulppaneel toont {punten}, verwacht drie taken en dan {[k for t in talen for k in HULP[t]]}"); return
    if d is None:
        for x, t in zip(h["uit"][3:], [t for t in talen for _ in HULP[t]]):
            if x[0] != t:
                fout(waar, f"hulp '{x[1]}' heeft taal {x[0]}, verwacht {t}")
        return
    tekst, t = h["uit"][3][2], talen[0]
    hs = d["handelingen"]
    # de woord-voor-woordvergelijking van test_tekst.py: niet voor Nederlandse wetgeving, een eigen consolidatie en Nederlandse bronnen zonder artikelnummers
    for klopt, zin in ((not any(x.get("bwb") for x in hs), {"nl": "de tekst van de artikelen, woord voor woord", "en": "the text of the articles, word for word"}[t]),
                       (any(u.get("uh") for x in hs for u in x["eenheden"]), {"nl": "op de grondslag in haar aanhef", "en": "against the legal basis in its preamble"}[t]),
                       (any(x.get("normen") for x in hs), {"nl": "elke norm, op nummer, versie en vindplaats", "en": "every standard, for its number, version and place"}[t]),
                       (any(x.get("eigen") for x in hs), {"nl": "behalve onze eigen consolidatie", "en": "except our own consolidation"}[t]),
                       (any(x.get("nl_ongelezen") for x in hs), {"nl": "(de Nederlandse tekst voor een deel)", "en": "(the Dutch text in part)"}[t])):
        if (zin in tekst) != klopt:
            fout(waar, f"hulp: '{zin}' {'ontbreekt' if klopt else 'hoort hier niet'}")
    if (ISOBRON[t] in h["alles"]) != any(x["g"] in ("iso", "codes") for y in hs for x in y.get("normen") or []):
        fout(waar, "hulp: de bron van titels van ISO ontbreekt of hoort hier niet")

def eurlex_lezer(page, waar, h, taal):
    """De bronlink boven een handeling: naar de getoonde versie, in de taal van de interface."""
    a = page.evaluate("() => [...document.querySelectorAll('.hkop .bron a')].map(a => [a.getAttribute('href'), a.textContent.trim()])")
    if h.get("bwb"):
        goed, naam = h["link"], "Openen op wetten.overheid.nl"   # Nederlandse wetgeving: de interface is altijd Nederlands
    else:
        goed = f"https://eur-lex.europa.eu/legal-content/{taal.upper()}/TXT/?uri=CELEX:{h.get('tekst') or h['celex']}"
        # onze eigen consolidatie staat niet op EUR-Lex: de link zegt dat hij naar de laatste officiële versie gaat
        naam = ({"en": "Open the latest official version on EUR-Lex", "nl": "Laatste officiële versie openen op EUR-Lex"} if h.get("eigen")
                else {"en": "Open on EUR-Lex", "nl": "Openen op EUR-Lex"})[taal]
    if a != [[goed, naam]]:
        fout(waar, f"bronlink is {a}, verwacht {goed} ({naam})")

def later(page, waar, h, taal):
    """Een versie die pas later ingaat, heeft boven de tekst een melding met die datum; een versie die al geldt niet."""
    m = page.evaluate("() => [...document.querySelectorAll('.hkop .let.later')].map(a => a.textContent)")
    v = h.get("geldt_vanaf") or ""
    goed = []
    if v > time.strftime("%Y-%m-%d"):
        j, mnd, dag = v.split("-")
        namen = {"en": "January February March April May June July August September October November December",
                 "nl": "januari februari maart april mei juni juli augustus september oktober november december"}[taal].split()
        d = f"{int(dag)} {namen[int(mnd) - 1]} {j}"
        goed = [{"en": f"This version applies from {d}. The text that applies now may differ.",
                 "nl": f"Deze versie is van toepassing vanaf {d}. De tekst die nu geldt, kan anders zijn."}[taal]]
    if m != goed:
        fout(waar, f"melding over een latere versie is {m}, verwacht {goed}")

def eurlex_eidas(page, waar):
    """Uitgebreide eIDAS-pagina: de bronregel van elke handeling noemt de getoonde versie. De links boven de tekst, in de
    bronregel en in het detailpaneel gaan daarheen; zonder het vinkje Geconsolideerd naar de oorspronkelijke tekst."""
    ids = page.evaluate("() => { const d = JSON.parse(document.getElementById('docs').textContent).docs; return Object.keys(d).filter(k => d[k].kind === 'cir'); }")
    n = 0
    for did in ids:
        page.evaluate("h => { location.hash = '#doc/' + h; }", did)
        try:
            page.wait_for_function("nr => { const a = document.querySelector('.dmeta a[data-act]'); return a && a.dataset.act === nr; }", arg=did[4:].replace("-", "/"), timeout=15000)
        except Exception:
            fout(f"{waar} {did}", "handeling opent niet"); continue
        for aan in ((True, False) if page.locator("#optCons").count() else (None,)):
            if aan is not None and page.evaluate("() => document.getElementById('optCons').checked") != aan:
                page.evaluate("() => document.getElementById('optCons').click()")
            r = page.evaluate("""() => {
              const bron = document.querySelector('#docbody details.preface');
              document.querySelector('.dmeta a[data-act]').click();
              return {tekst: bron.textContent, bron: bron.querySelector('a').getAttribute('href'),
                      kop: document.querySelector('.dmeta a[href*="eur-lex"]').getAttribute('href'),
                      paneel: [...document.querySelectorAll('a.btnlink')].filter(a => /EUR-Lex/.test(a.textContent)).map(a => a.getAttribute('href'))}; }""")
            cons = re.search(r"geconsolideerde versie (0\w+-\d{8})", r["tekst"])
            celex = re.search(r"CELEX (3\w+)", r["tekst"]).group(1)
            basis = "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:"
            if r["bron"] != basis + (cons.group(1) if cons else celex):
                fout(f"{waar} {did}", f"link in de bronregel is {r['bron']}")
            if cons and aan is not False:
                goed = basis + cons.group(1)
            else:
                soort = "dec_impl" if celex[5] == "D" else "reg_impl"
                goed = f"https://eur-lex.europa.eu/eli/{soort}/{celex[1:5]}/{int(celex[6:])}/oj/nld"
            if r["kop"] != goed or r["paneel"] != [goed]:
                fout(f"{waar} {did} geconsolideerd={aan}", f"EUR-Lex-link is {r['kop']} en {r['paneel']}, verwacht {goed}")
            n += 1
        if page.locator("#optCons").count():
            page.evaluate("() => document.getElementById('optCons').click()")   # weer aan
    if n < 30:
        fout(waar, f"maar {n} EUR-Lex-links gecontroleerd")

def uitvoeringshandelingen(page, waar, d, h, taal):
    """De knop bij elk artikel met het juiste aantal; bij een artikel (dat met de meeste handelingen) het paneel, en de link naar de laatste handeling."""
    uh = {f"{h['id']}/{u['id']}": u["uh"] for u in h["eenheden"] if u.get("uh")}
    if not uh:
        return
    er = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('article.u')].filter(a => a.querySelector('.abtns .uhk')).map(a => [a.id, a.querySelector('.uhk').textContent.trim()]))")
    woord = {"en": "Implementing acts", "nl": "Uitvoeringshandelingen"}
    ui = taal if taal != "ennl" else page.evaluate("() => document.documentElement.lang")
    goed = {a: f"{woord[ui]} {len(x)}" for a, x in uh.items()}
    if er != goed:
        fout(waar, f"knop {woord[ui]}: {[(a, er.get(a), goed.get(a)) for a in sorted(er.keys() | goed.keys()) if er.get(a) != goed.get(a)][:4]} (artikel, op de pagina, verwacht)"); return
    a = max(uh, key=lambda x: len(uh[x]))
    r = page.evaluate("""a => { const b = document.getElementById(a).querySelector('.uhk'); b.click();
      return {zicht: b.getClientRects().length > 0, open: document.body.classList.contains('panel-open') && b.getAttribute('aria-expanded') === 'true',
        rijen: [...document.querySelectorAll('#pbody .rf')].map(x => [x.querySelector('a').getAttribute('href').slice(1), x.querySelector('a').textContent, [...x.querySelectorAll('.rfs')].map(y => [y.lang, y.textContent])])}; }""", a)
    per = {x["id"]: x for x in d["handelingen"]}
    kop = {"en": "Legal basis according to the preamble: ", "nl": "Grondslag volgens de aanhef: "}
    verwacht = {i: [[t, kop[t] + per[i]["grond"][h["id"]][t]] for t in (("en", "nl") if taal == "ennl" else (taal,))] for i in uh[a]}
    if not r["zicht"] or not r["open"] or len(r["rijen"]) != len(verwacht) or {i: g for i, _, g in r["rijen"]} != verwacht:
        fout(waar, f"paneel bij {a} (zichtbaar {r['zicht']}, open {r['open']}) toont {r['rijen'][:3]}, verwacht {list(verwacht.items())[:3]}"); return
    for i, naam, _ in r["rijen"]:   # de naam noemt het nummer, ook als dat in de titel van de bron ontbreekt (2019/419 NL)
        jaar, nr = per[i]["celex"][1:5], str(int(per[i]["celex"][6:]))
        if not re.search(rf"\b(?:{jaar}/{nr}|{nr}/{jaar})\b", naam):
            fout(waar, f"paneel bij {a}: '{naam}' noemt het nummer van {i} niet")
    page.keyboard.press("Escape")
    if page.evaluate("a => document.body.classList.contains('panel-open') || document.getElementById(a).querySelector('.uhk').getAttribute('aria-expanded') !== 'false'", a):
        fout(waar, f"Escape sluit het paneel bij {a} niet")
    page.evaluate("a => { document.getElementById(a).querySelector('.uhk').click(); [...document.querySelectorAll('#pbody .rf a')].pop().click(); }", a)
    for doel in (r["rijen"][-1][0], h["id"]):   # de handeling, en terug naar de wet
        if doel == h["id"]:
            page.evaluate("h => { location.hash = '#' + h; }", doel)
        try:
            page.wait_for_function("h => { const a = document.querySelector('article.u'); return a && a.id.startsWith(h + '/'); }", arg=doel, timeout=15000)
        except Exception:
            fout(waar, f"de link in het paneel bij {a} opent {doel} niet")
    if page.evaluate("() => { const x = document.querySelector('.panel .x'); if (document.body.classList.contains('panel-open')) x.click(); return document.body.classList.contains('panel-open'); }"):
        fout(waar, "het paneel sluit niet met het kruisje")
    UITVOERING[waar.split()[0]] += 1

UITVOERING = Counter()   # gecontroleerde panelen per pagina

ES_JS = """() => ({balk: [...document.querySelectorAll('#filterbar .esk')].map(b => b.textContent.trim()), alle: document.querySelectorAll('.esk').length,
  eenheden: Object.fromEntries([...document.querySelectorAll('article.u')].filter(a => a.querySelector('.abtns .esk')).map(a => [a.id, a.querySelector('.abtns .esk').textContent.trim()]))})"""
# het paneel na een klik op een knop: per norm de kop, de titels, per versie het adres en de vindplaatsen, en de versies elders
ES_PANEEL_JS = """k => { const b = document.querySelector(`.esk[data-k="${CSS.escape(k)}"]`); b.click();
  const links = (el, q) => [...el.querySelectorAll(q)].map(a => a.getAttribute('href').slice(1));
  return {open: document.body.classList.contains('panel-open') && b.getAttribute('aria-expanded') === 'true',
    groepen: [...document.querySelectorAll('#pbody .rgrp')].map(g => { const in_ = []; let e = g.nextElementSibling; for (; e && e.matches('.es'); e = e.nextElementSibling) in_.push(e.dataset.n);
      return [g.dataset.g, g.textContent, in_, e && e.matches('.esbron') ? [e.textContent, ...[...e.querySelectorAll('a')].map(a => a.getAttribute('href'))] : null]; }),
    normen: [...document.querySelectorAll('#pbody .es')].map(x => ({n: x.dataset.n, naam: x.querySelector('h4').textContent, titels: [...x.querySelectorAll('.est')].map(t => t.lang + ':' + t.textContent),
      v: [...x.querySelectorAll('.esv')].map(v => { const a = v.querySelector('a.ext'); return [v.dataset.v, (v.querySelector('.esn') || {textContent: ''}).textContent.trim(), a ? a.getAttribute('href') + ' ' + a.target + ' ' + a.rel : '', links(v, '.esps a'), v.querySelector('.esps').textContent]; }),
      elders: [...x.querySelectorAll('.eso .esg')].flatMap(g => [...g.querySelectorAll('a')].map(a => [(g.querySelector('.esw') || {textContent: ''}).textContent, a.getAttribute('href').slice(1), a.getClientRects().length > 0]))}))}; }"""
# een klik op de zoveelste vindplaats, en na het wachten (ms): de gemarkeerde tekst (CSS-highlight es), wat erna staat en of hij in beeld is
ES_SPRONG_JS = """async ([i, wacht]) => { document.querySelectorAll('#pbody .esv .esps a')[i].click(); await new Promise(r => setTimeout(r, wacht));
  const hl = CSS.highlights.get('es'); if (!hl) return null;
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  return [...hl].map((g, j) => { const b = g.getBoundingClientRect(), na = document.createRange(), blok = g.endContainer.parentElement.closest('p,td,th,h3,span[lang]'); na.setStart(g.endContainer, g.endOffset); na.setEndAfter(blok.lastChild);
    return {t: g.toString(), na: na.toString().slice(0, 30), plek: (g.startContainer.parentElement.closest('article.u,.rij') || {}).id, taal: g.startContainer.parentElement.closest('[lang]').lang,
      zicht: j > 0 || b.height > 0 && b.top >= 50 && b.bottom <= innerHeight && document.elementFromPoint(Math.max(b.left, 0) + 2, b.top + 3) !== null}; }); }"""
NORMEN = Counter()   # gecontroleerde knoppen, panelen, vindplaatsen en zoekopdrachten
# de organisaties in de vaste volgorde: de kop in het paneel, wat er zonder versie staat en de link zonder versie
ORG = {"etsi": ("ETSI", "ETSI"), "iso": ("ISO and IEC", "ISO en IEC"), "cen": ("CEN and CENELEC", "CEN en CENELEC"), "ietf": ("IETF", "IETF"), "itu": ("ITU", "ITU"), "nist": ("NIST", "NIST"),
       "openid": ("OpenID Foundation", "OpenID Foundation"), "w3c": ("W3C", "W3C"), "acm": ("ECCG and ENISA", "ECCG en Enisa"),
       "codes": ("Codes for countries, currencies, languages, dates and legal entities (ISO)", "Codes voor landen, valuta, talen, datums en rechtspersonen (ISO)")}
ZONDER = {**dict.fromkeys(("etsi", "openid", "acm", "w3c"), ("no version number", "zonder versienummer")), **dict.fromkeys(("iso", "cen", "nist", "codes"), ("no year", "zonder jaartal")), "ietf": ("", ""), "itu": ("", "")}
WEB = {"etsi": ("all versions on etsi.org", "alle versies op etsi.org"), **{g: (f"on {w}", f"op {w}") for g, w in (("iso", "iso.org"), ("codes", "iso.org"), ("ietf", "rfc-editor.org"), ("itu", "itu.int"),
       ("nist", "csrc.nist.gov"), ("openid", "openid.net"), ("acm", "enisa.europa.eu"))}}
ISOBRON = {"en": "Contains information from ISO Open Data, which is made available under the ODC Attribution License (ODC-By 1.0).", "nl": "Bevat informatie uit ISO Open Data, beschikbaar onder de ODC Attribution License (ODC-By 1.0)."}

def normen(page, waar, d, h, taal, scherm):
    """De knoppen "Normen" (per handeling en per eenheid, met het juiste aantal, en nergens anders), het paneel tegen de gegevens, elke
    vindplaats springt naar de vermelding zelf, en zoeken op een normnummer let niet op de schrijfwijze."""
    ui = taal if taal != "ennl" else page.evaluate("() => document.documentElement.lang")
    nl = ui == "nl"
    knop = {"en": "Standards", "nl": "Normen"}[ui]
    lijst = h.get("normen") or []
    per = {}                               # eenheid -> nummers, zonder overwegingen (die hebben geen knop)
    for x in lijst:
        for v in x["v"]:
            for q in v["p"]:
                if not q["u"].startswith("rct-"):
                    per.setdefault(f"{h['id']}/{q['u']}", set()).add(x["n"])
    r = page.evaluate(ES_JS)
    goed = {"balk": [f"{knop} {len(lijst)}"] if lijst else [], "alle": bool(lijst) + len(per), "eenheden": {a: f"{knop} {len(n)}" for a, n in per.items()}}
    if r != goed:
        fout(waar, f"knoppen {knop}: {r}, verwacht {goed}"); return
    if not lijst:
        return
    def label(x, v):
        return (f"V{v}" if x["g"] == "etsi" else v) if v else "" if x["n"].endswith(" reeks") else ZONDER[x["g"]][nl]
    def naam(x, q=None):
        return (q or {}).get("naam", {}).get(ui) or x.get("naam", {}).get(ui) or x["n"]
    top = max(per, key=lambda a: len(per[a]), default=None)
    los = lambda t: " ".join(t.split())
    def springt(i, x, v, q, wacht=0, geval=""):
        """Vindplaats i van het open paneel springt naar de juiste vermelding, en die is (ook na het wachten) in beeld."""
        g, n = page.evaluate(ES_SPRONG_JS, [i, wacht]), x["n"]
        NORMEN["vindplaatsen"] += 1
        if q.get("noot"):
            if g is not None or page.evaluate("() => location.hash.slice(1)") != f"{h['id']}/{q['u']}":
                fout(waar, f"{n} {v} in een voetnoot: de link gaat niet gewoon naar {q['u']}")
            return
        talen = [t for t in (("en", "nl") if taal == "ennl" else (taal,)) if t in q["r"]]
        if g is None or [x["taal"] for x in g] != talen or any(los(x["t"]) != los(q["r"][x["taal"]]) or x["plek"] != f"{h['id']}/{q['u']}" or not x["zicht"] for x in g):
            fout(waar, f"vindplaats van {n} {v or 'zonder versie'} in {q['u']}{geval} springt naar {g}, verwacht {q['r']}")
        elif not v and any(re.match(r"\s*,?\s*\(?(?:v|version |versie )\.?\s?\d+\.\d+\.\d+", x["na"], re.I) or re.match(r"-\d", x["na"].strip()) or re.match(r"\s?[:;/(]\s?(?:19|20)\d\d(?!\d)", x["na"]) for x in g):
            fout(waar, f"vindplaats van {n} zonder versie in {q['u']}{geval} springt naar een vermelding met een versie: {g}")
    for eenheid in [None] + ([top.split("/", 1)[1]] if top else []):
        mijn = [(x, [(v, [q for q in v["p"] if eenheid in (None, q["u"])]) for v in x["v"]]) for x in lijst]
        mijn = [(x, [(v, p) for v, p in vs if p]) for x, vs in mijn]
        mijn = [(x, vs) for x, vs in mijn if vs]
        r = page.evaluate(ES_PANEEL_JS, f"e:{h['id']}" + (f"/{eenheid}" if eenheid else ""))
        NORMEN["panelen"] += 1
        if not r["open"] or [x["n"] for x in r["normen"]] != [x["n"] for x, _ in mijn]:
            fout(waar, f"paneel {knop} {eenheid or 'handeling'}: open {r['open']}, normen {[x['n'] for x in r['normen']][:6]}, verwacht {[x['n'] for x, _ in mijn][:6]}"); return
        groepen = []
        for g in ORG:
            hier = [x["n"] for x, _ in mijn if x["g"] == g]
            iso = g in ("iso", "codes") and any(y["titels"] or any("//www.iso.org/" in v[2] for v in y["v"]) for y in r["normen"] if y["n"] in hier)
            if hier:
                groepen.append([g, f"{ORG[g][nl]} · {len(hier)}", hier, [ISOBRON[ui], "https://www.iso.org/open-data.html", "https://opendatacommons.org/licenses/by/1-0/"] if iso else None])
        if r["groepen"] != groepen:
            fout(waar, f"paneel {knop} {eenheid or 'handeling'}: groepen {r['groepen']}, verwacht {groepen}")
        for op, (x, vs) in zip(r["normen"], mijn):
            b = d["normen"][x["n"]]
            url = lambda v: (b["v"][v] if v else b).get("url")
            def kop(v):
                web = WEB.get(x["g"], ("", ""))[nl]
                if x["g"] in ("iso", "codes"):     # altijd met de uitgave waar de link heen gaat
                    web = f"· {web}: " + (f"uitgave {b.get('jaar')}" if nl else f"{b.get('jaar')} edition")
                return label(x, v) if v or not url("") else f"{label(x, '')} {web}".strip()
            rijen = [[v["v"], kop(v["v"]), f"{url(v['v'])} _blank noopener" if url(v["v"]) else "", [f"{h['id']}/{q['u']}" for q in p]] for v, p in vs]
            versies = {v["v"] for v, _ in vs if v["v"]}
            titels = [b["v"][v["v"]].get("titel") for v, _ in vs if v["v"]] or [b.get("titel")]
            titels = [f"en:{t}" for t in (titels if len(set(titels)) > 1 else titels[:1]) if t]
            if [v[:4] for v in op["v"]] != rijen or op["titels"] != titels:
                fout(waar, f"paneel {eenheid or 'handeling'}, {x['n']}: {op['v']} {op['titels']}, verwacht {rijen} {titels}")
            namen = list(dict.fromkeys(([] if eenheid else [naam(x)]) + [naam(x, q) for _, p in vs for q in p]))
            if op["naam"] != namen[0] + (f" {'ook' if nl else 'also'} {', '.join(namen[1:])}" if namen[1:] else "") or op["naam"].endswith(" reeks"):
                fout(waar, f"paneel {eenheid or 'handeling'}, {x['n']}: heet '{op['naam']}', verwacht {namen}")
            for v, (_, p) in zip(op["v"], vs):
                noot = {"en": "in a footnote that this reading version does not show", "nl": "in een voetnoot die deze leesversie niet toont"}[ui]
                if v[4].count(noot) != sum(bool(q.get("noot")) for q in p) or any(v[4].count(q["delen"][ui]) != sum(z.get("delen") == q["delen"] for z in p) for q in p if q.get("delen")):
                    fout(waar, f"paneel, {x['n']}: melding over de voetnoot of de delen klopt niet: {v[4]}")
            # andere handelingen, en bij een eenheid een andere versie elders in deze handeling; een andere versie staat er zonder uitklappen
            elders = [(label(x, v["v"]), f"{h['id']}/{q['u']}") for v in x["v"] if eenheid and v["v"] and v["v"] not in versies for q in v["p"]]
            for a in d["handelingen"]:
                y = next((y for y in a.get("normen") or [] if y["n"] == x["n"]), None) if a is not h else None
                for v in y["v"] if y else ():
                    if v["v"] or not any(w["v"] for w in y["v"]):
                        elders.append((label(x, v["v"]), f"{a['id']}/{v['p'][0]['u']}"))
            if sorted(tuple(e[:2]) for e in op["elders"]) != sorted(elders):
                fout(waar, f"paneel {eenheid or 'handeling'}, {x['n']}: elders {op['elders'][:5]}, verwacht {sorted(elders)[:5]}")
            if versies and any(v not in {label(x, w) for w in versies | {""}} and not zicht for v, _, zicht in op["elders"]):
                fout(waar, f"paneel, {x['n']}: een andere versie staat niet zonder uitklappen in beeld")
        # elke vindplaats van dit paneel (telefoon: alleen de eerste met tekst, want daar sluit het paneel). Bij andere organisaties dan ETSI
        # alle in EN+NL, waar beide talen tegelijk worden gemarkeerd; in het Engels en het Nederlands apart de eerste van elke norm
        plekken = [(x, v["v"], q, nr) for x, vs in mijn for nr, (v, q) in enumerate((v, q) for v, p in vs for q in p)]
        doen = [] if eenheid else [(i, y) for i, y in enumerate(plekken) if y[0]["g"] == "etsi" or taal == "ennl" or not y[3]] if scherm == "desktop" else [next((i, y) for i, y in enumerate(plekken) if not y[2].get("noot"))]
        for i, (x, v, q, _) in doen:
            springt(i, x, v, q)
        dicht = scherm == "telefoon" and doen
        if page.evaluate("() => document.body.classList.contains('panel-open')") == bool(dicht):
            fout(waar, f"paneel {knop}: na een vindplaats {'nog open op de telefoon' if dicht else 'niet meer open'}")
        if not dicht:
            page.keyboard.press("Escape")
        if page.evaluate("() => document.body.classList.contains('panel-open') || !!document.querySelector('.esk[aria-expanded=true]')"):
            fout(waar, f"paneel {knop} sluit niet")
    # Het adres staat al op de eenheid (dan komt er geen hashchange): de laatste vindplaats en daarna de eerste, meteen na het openen. Het
    # paneel houdt bij openen en sluiten 400 ms de leesplek vast; na 600 ms moet de vermelding er nog staan. Desktop: alleen in het Engels.
    if top and (scherm == "telefoon" or taal == "en"):
        uid = top.split("/", 1)[1]
        hier = [(i, y) for i, y in enumerate((x, v["v"], q) for x in lijst for v in x["v"] for q in v["p"] if q["u"] == uid) if not y[2].get("noot")]
        page.evaluate("async a => { location.hash = '#'; await new Promise(r => setTimeout(r, 50)); location.hash = '#' + a; await new Promise(r => setTimeout(r, 150)); }", top)
        for nr, (i, y) in enumerate([hier[-1], hier[0]] if len(hier) > 1 else hier):
            if nr == 0 or scherm == "telefoon":
                page.evaluate(ES_PANEEL_JS, f"e:{top}")
            springt(i, *y, wacht=600, geval=" (adres stond er al op)")
            NORMEN["sprongen op hetzelfde adres"] += 1
        page.keyboard.press("Escape")
    if scherm == "desktop" and taal != "ennl":
        norm_zoeken(page, waar, h, taal)

def teksten_van(h, taal):
    """Alle teksten van een handeling op de pagina, in een taal."""
    uit = [o.get(taal) or "" for l in [h["overwegingen"]] + [w["overwegingen"] for w in h.get("owWijz") or []] for o in l]
    for u in h["eenheden"]:
        if not u.get("weg"):
            uit.append((u.get("titel") or {}).get(taal) or "")
            for p in u.get(taal) or []:
                for sg in (s for b in p.get("b") or [] for s in b):
                    uit += [c or "" for rij in sg["tabel"] for c in rij] if sg.get("tabel") else [sg.get("t") or ""]
    return uit

def zoek_op(page, vraag):
    """Zoekt via het zoekveld. Geeft [de treffers buiten de begrippenlijst (die herhaalt tekst), de telling, het adres, het zoekveld, alle treffers] en het adres van daarvoor."""
    page.evaluate("() => { location.hash = location.hash.split('/')[0]; }")
    voor = page.evaluate("() => location.hash")
    page.evaluate("v => { const i = document.getElementById('ga'); i.value = v; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); }", vraag)
    r = page.evaluate("() => [[...document.querySelectorAll('mark.zk')].filter(m => !m.closest('details.begr')).map(m => m.textContent), document.getElementById('count').textContent, location.hash, document.getElementById('ga').value, document.querySelectorAll('mark.zk').length]")
    NORMEN["zoekopdrachten"] += 1
    return r, voor

HOORT = {"iso": {"ISO", "IEC"}, "codes": {"ISO", "IEC"}, "cen": {"EN", "TS", "TR"}, "ietf": {"RFC", "IETF"}, "itu": {"ITU"}, "nist": {"FIPS"}}
NAAST = {"EN", "TS", "TR", "PAS", "PUB", "T", "CEN", "CENELEC", "norm", "normen", "standard", "standards"}

def tel_norm(teksten, g, nr):
    """Hoe vaak staat dit nummer er als norm van deze groep? Van het nummer naar voren gelezen, woord voor woord: eerst de woorden die in een
    naam kunnen staan, dan een woord van de organisatie. Na "and" of "en" mag er eerst nog een ander nummer staan ("ISO/IEC 15408 and 18045")."""
    n = 0
    for t in teksten:
        t = re.sub(r"https?://\S+", " ", re.sub(r"[\u2010-\u2015\u2212]", "-", t))
        t = re.sub(r"\b(4\d\d) (\d{3})\b", r"\1\2", t) if g == "cen" else t
        i = -1
        while (i := t.find(nr, i + 1)) >= 0:
            na, voor = t[i + len(nr):i + len(nr) + 1], t[:i]
            if na.isdigit() or na.isalpha() and g != "nist" or voor[-1:].isalnum() or voor[-1:] in "_." and voor:
                continue
            woorden = re.findall(r"[A-Za-z]+|\d[\d:-]*|[.;,]", voor[-70:])[::-1]
            if woorden and woorden[0] in ("and", "en", "or", "of"):
                woorden = woorden[3 if [w.lower() for w in woorden[2:3]] == ["part"] else 1:]      # "EN 419 211 Part 5 and 419 211 Part 6"
                if not woorden or not woorden[0][0].isdigit():
                    continue
                woorden = woorden[1:]
            while woorden and woorden[0] in NAAST - HOORT[g]:
                woorden = woorden[1:]
            n += bool(woorden) and woorden[0] in HOORT[g]
    return n

def norm_zoeken(page, waar, h, taal):
    """Zoek per organisatie op twee normen in andere schrijfwijzen: evenveel treffers als hier geteld, en elke treffer is dat nummer. Bij ETSI: etsi_zoeken."""
    teksten = teksten_van(h, taal)
    etsi = [x for x in h["normen"] if x["g"] == "etsi" and any(taal in q.get("r", {}) for v in x["v"] for q in v["p"])]
    if etsi:
        etsi_zoeken(page, waar, etsi, teksten, taal)
    for g in dict.fromkeys(x["g"] for x in h["normen"] if x["g"] != "etsi"):
        kan = [(x, [q["r"][taal] for v in x["v"] for q in v["p"] if taal in q.get("r", {})]) for x in h["normen"] if x["g"] == g]
        kan = sorted(([x, r] for x, r in kan if r), key=lambda y: all(y[0]["n"].replace(" reeks", "") in r for r in y[1]))      # eerst wat er anders staat dan "n"
        for x, _ in kan[:2]:
            soort, nr = (x["n"].replace(" reeks", "").split(" ", 1) + [""])[:2]
            jaar = next((v["v"] for v in x["v"] if v["v"] and any(taal in q.get("r", {}) for q in v["p"])), "")
            zes = f"{nr[:3]} {nr[3:]}" if re.match(r"\d{6}", nr) else nr
            vragen = {"iso": [f"ISO {nr}", f"iso-iec {nr}", f"ISO{nr}", f"EN ISO/IEC {nr}", f"ISO/IEC EN {nr}"], "codes": [f"ISO {nr}", f"ISO {nr}".replace("-", "\u2013"), f"iso{nr}"],
                      "cen": [f"{soort} {nr}", f"{soort} {zes}", f"{soort.split('/')[-1]}{nr}"], "ietf": [f"RFC {nr}", f"RFC{nr}", f"IETF RFC {nr}", f"IETF {nr}"],
                      "itu": [f"ITU-T {nr}", f"itu {nr.replace('.', '')}"], "nist": [f"FIPS {nr}", f"FIPS PUB {nr}", f"fips-{nr}"]}.get(g)
            if vragen:
                n = tel_norm(teksten, g, nr)
                gevraagd = [(q, n, re.sub(r"\W", "", nr)) for q in vragen]
                if jaar and g in ("iso", "codes", "cen"):
                    m = sum(q["k"].get(taal, 0) for v in x["v"] if v["v"] == jaar for q in v["p"] if not q.get("noot"))
                    gevraagd += [(f"{nr}{teken}{jaar}", m, re.sub(r"\W", "", nr) + jaar) for teken in ":/"]
            else:
                gevraagd = [(q, sum(" ".join(t.split()).lower().count(x["n"].lower()) for t in teksten), x["n"].replace(" ", "")) for q in (x["n"], x["n"].lower())]
            for vraag, n, moet in gevraagd:
                r, voor = zoek_op(page, vraag)
                zonder = [re.sub(r"\W", "", m) for m in r[0]]
                if len(r[0]) != n or n < 1 or not r[1].startswith(f"{r[4]} ") or r[2] != voor or r[3] != vraag or not all(m.endswith(moet) for m in zonder):
                    fout(waar, f"zoeken op '{vraag}' geeft {len(r[0])} treffers ({r[1]!r}, {r[2]}), verwacht {n} keer {x['n']}: {sorted(set(r[0]))[:4]}")
                if any(m != vraag for m in r[0]):
                    NORMEN["andere schrijfwijze"] += 1
                    NORMEN[f"andere schrijfwijze bij {g}"] += 1
    page.evaluate("() => { const i = document.getElementById('ga'); i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); }")

def etsi_zoeken(page, waar, etsi, teksten, taal):
    """Zoek op een nummer dat in deze handeling in een andere schrijfwijze staat ("119 472 -2"): evenveel treffers als hier in de gegevens geteld."""
    def tel(nr):
        """Vermeldingen zonder regexp op de schrijfwijze: de cijfers en streepjes van het nummer op een rij, met hoogstens een ander teken ertussen."""
        doel, n, letterlijk = nr.replace(" ", ""), 0, sum(t.count(nr) for t in teksten)
        for t in teksten:
            t = re.sub(r"\{(?:fn|noot):[^}]*\}", "", t).replace("\u2011", "-").replace("\u2013", "-")
            i = 0
            while i < len(t):
                j, k = i, 0
                while k < len(doel) and j < len(t):
                    if t[j] == doel[k]:
                        j, k = j + 1, k + 1
                    elif 0 < k and (t[j].isspace() or t[j] == ".") and t[j - 1] != "." and not t[j - 1].isspace() and (k in (3, 4, 6) or not doel[k - 1].isdigit()):
                        j += 1
                    else:
                        break
                if k == len(doel):
                    n, i = n + 1, j
                else:
                    i += 1
        return n, letterlijk
    anders = {}
    for x in etsi:
        nr = x["n"].split(" ", 1)[1]
        for v in x["v"]:
            for q in v["p"]:
                if taal in q.get("r", {}) and nr not in q["r"][taal]:
                    anders[nr] = x["n"]
    for nr, naam in sorted(anders.items())[:6] or [(etsi[0]["n"].split(" ", 1)[1], etsi[0]["n"])]:
        n, letterlijk = tel(nr)
        for vraag in (nr, nr.replace(" ", "")):
            r, voor = zoek_op(page, vraag)
            if len(r[0]) != n or n < 1 or not r[1].startswith(f"{r[4]} ") or r[2] != voor or r[3] != vraag or any(re.sub(r"\D", "", m) != re.sub(r"\D", "", nr) for m in r[0]):
                fout(waar, f"zoeken op '{vraag}' geeft {len(r[0])} treffers ({r[1]!r}, {r[2]}), in de gegevens staan er {n} (letterlijk {letterlijk}): {r[0][:4]}")
            if nr in anders and n > letterlijk:
                NORMEN["andere schrijfwijze"] += 1

ZOEKEN, SPRONG = Counter(), Counter()   # gecontroleerde zoekopdrachten per pagina, en sprongen per soort link

# een zoekopdracht via het zoekveld; daarna, zonder de markeringen, zelf geteld per stuk tekst dat de lezer doorzoekt
ZOEK_JS = """() => { const veld = document.getElementById('ga'), toets = k => veld.dispatchEvent(new KeyboardEvent('keydown', {key: k, bubbles: true}));
  const stukken = () => { const uit = [], w = document.createTreeWalker(document.getElementById('main'), 4); while (w.nextNode()) if (!w.currentNode.parentElement.closest('.pop,button,summary,.sbar')) uit.push(w.currentNode.data.toLowerCase()); return uit; };
  const per = new Map(); stukken().forEach(t => (t.match(/[a-z]{5,}/g) || []).forEach(x => per.set(x, (per.get(x) || 0) + 1)));
  return [...[...per].sort((a, b) => b[1] - a[1]).slice(0, 3).map(x => x[0]), 'ETSI'].map(q => { veld.value = q; toets('Enter');
    const n = document.querySelectorAll('mark.zk').length; toets('Escape');
    return [q, n, stukken().reduce((k, t) => k + t.split(q.toLowerCase()).length - 1, 0)]; }); }"""

def zoeken(page, waar):
    for q, n, telling in page.evaluate(ZOEK_JS):
        ZOEKEN[waar.split()[0]] += bool(telling)
        if n != telling:
            fout(waar, f"zoeken op '{q}' geeft {n} treffers, op de pagina staan er {telling}")

# knop -> paneel -> link, terwijl het adres al op het doel van die link staat; 700 ms later moet het doel in beeld zijn
SPRONG_JS = """async ([knop, link, max, begin]) => { const wacht = ms => new Promise(r => setTimeout(r, ms)), uit = [];
  for (const k of [...document.querySelectorAll(knop)].filter(x => x.getClientRects().length)) {
    if (uit.length >= max) break;
    const zoek = () => [...document.querySelectorAll('#pbody ' + link)].find(a => a.getClientRects().length && a.getAttribute('href').startsWith(begin) && a.getAttribute('href').length > 1);
    k.scrollIntoView({block: 'center'}); k.click(); let a = zoek();
    if (!a) { document.getElementById('pclose').click(); continue; }
    const h = decodeURIComponent(a.getAttribute('href')); document.getElementById('pclose').click();
    location.hash = h; await wacht(150);
    const k2 = document.contains(k) ? k : null; if (!k2 || !k2.getClientRects().length) continue;
    document.querySelectorAll('main details').forEach(d => { if (!d.contains(k2)) d.open = false; });
    k2.scrollIntoView({block: 'center'}); k2.click(); a = zoek(); if (!a || decodeURIComponent(a.getAttribute('href')) !== h) { uit.push([h, 'de link is er niet meer']); continue; }
    a.click(); await wacht(700);
    const el = document.getElementById(h.slice(1)), r = el && el.getBoundingClientRect();
    uit.push([h, !el ? 'het doel bestaat niet' : r.height > 0 && r.top >= 0 && r.top < innerHeight - 20 ? '' : `het doel staat op ${Math.round(r.top)} px, hoogte ${Math.round(r.height)}`]);
    if (document.body.classList.contains('panel-open')) document.getElementById('pclose').click();
  }
  return uit; }"""

def sprongen(page, waar, soorten, max_=1, begin="#"):
    """begin: alleen links die zo beginnen, in de lezer die binnen dezelfde handeling."""
    for naam, knop, link in soorten:
        for h, mis in page.evaluate(SPRONG_JS, [knop, link, max_, begin]):
            SPRONG[naam] += 1
            if mis:
                fout(waar, f"link uit '{naam}' naar {h}, terwijl het adres daar al op staat: {mis}")

LEZER_SPRONG = [("Verwezen vanuit", "button.verw", ".rf a"), ("Overwegingen", "button.owk", "a.own"), ("Ook bij", "button.owk", ".owr a:not(.own)")]

def lezer_controle(page, waar, d, scherm):
    hids = [h["id"] for h in d["handelingen"]]
    # desktop: elke handeling in alle drie de talen; telefoon: hoofdtekst in alle talen (breedte), de rest in het Engels
    for i, hid in enumerate(hids):
        handeling = next(h for h in d["handelingen"] if h["id"] == hid)
        if not handeling["eenheden"]:
            if scherm == "desktop":
                print(f"LET OP test_browser: {waar} {hid}: handeling zonder artikelen of bijlagen, de pagina toont geen tekst", flush=True)
            continue
        page.evaluate("h => { location.hash = '#' + h; }", hid)
        try:
            page.wait_for_function("h => { const a = document.querySelector('article.u'); return a && a.id.startsWith(h + '/'); }", arg=hid, timeout=15000)
        except Exception:
            eerste = page.evaluate("() => (document.querySelector('article.u') || {}).id")
            fout(f"{waar} {hid} {scherm}", f"handeling opent niet via #{hid} (eerste artikel op het scherm: {eerste})")
            continue
        if scherm == "desktop" and handeling.get("owWijz"):
            overwegingen_per_blok(page, f"{waar} {hid}", handeling)
        talen = ("en", "nl", "ennl") if scherm == "desktop" or i == 0 else ("en",)
        for taal in talen:
            kies_taal(page, taal)
            if scherm == "desktop" and taal != "ennl":
                eurlex_lezer(page, f"{waar} {hid} {taal}", next(h for h in d["handelingen"] if h["id"] == hid), taal)
                later(page, f"{waar} {hid} {taal}", handeling, taal)
            if scherm == "desktop" and taal != "ennl":
                begrippenlijst(page, f"{waar} {hid} {taal}", handeling, taal)
                codes(page, f"{waar} {hid} {taal}", True)
                if i == 0:
                    hulpblok(page, f"{waar} {taal}", ("nl",) if handeling.get("bwb") else (taal,), d)
            for _ in range(15):   # het opnieuw tekenen kan even duren (telefoon, grote handeling)
                r = page.evaluate(TEKST_JS, taal)
                if r.get("fout") or not (r["mist"] or r["ontbreekt"]):
                    break
                page.wait_for_timeout(200)
            if r.get("fout"):
                fout(f"{waar} {hid} {scherm} {taal}", r["fout"]); continue
            if r["ontbreekt"]:
                fout(f"{waar} {hid} {scherm} {taal}", f"{len(r['ontbreekt'])} eenheden niet op het scherm: {' '.join(r['ontbreekt'][:8])}")
            for m in r["mist"][:5]:
                fout(f"{waar} {hid} {scherm} {taal}", f"woorden uit de gegevens niet op het scherm: {m}")
            if r["labels"]:
                fout(f"{waar} {hid} {scherm} {taal}", f"{len(r['labels'])} labels breken af in de smalle kolom, of zijn een opsommingsteken tussen haakjes: {' '.join(r['labels'][:5])}")
            # Nederlandse nummers van ingevoegde EU-artikelen: "Artikel 5 bis", niet "Artikel 5a"; "artikel 45 terdecies" linkt naar 45l, niet naar 45b ("45 ter")
            if taal != "en" and not next(h for h in d["handelingen"] if h["id"] == hid).get("bwb"):
                nr = page.evaluate(NL_NUM_JS)
                for m in nr[:3]:
                    fout(f"{waar} {hid} {scherm} {taal}", m)
            if scherm == "desktop" and taal != "ennl":
                bl = page.evaluate(BIJLAGE_JS)
                BIJLAGEN[waar] += bl["n"]
                for m in bl["mis"]:
                    fout(f"{waar} {hid} {taal}", f"artikel uit de bijlage van een ander document: {m}")
            # tussenkoppen van een bijlage in de inhoudsopgave: elk wijst naar een kop in de getoonde tekst
            kd = page.evaluate("() => [...document.querySelectorAll('#toc a.uk')].map(a => decodeURIComponent(a.getAttribute('href').slice(1))).filter(id => !document.getElementById(id))")
            if kd:
                fout(f"{waar} {hid} {scherm} {taal}", f"{len(kd)} tussenkoppen in de inhoudsopgave zonder anker in de tekst: {' '.join(kd[:6])}")
            if scherm == "telefoon":
                begrippenlijst(page, f"{waar} {hid} {scherm} {taal}", handeling, taal)   # ook met de lijst open past de pagina
                b = page.evaluate(BREEDTE_JS)
                if b:
                    fout(f"{waar} {hid} {scherm} {taal}", f"pagina {b['breed']} px breed op een scherm van {b['scherm']} px: {'; '.join(b['te'])}")
            uitvoeringshandelingen(page, f"{waar} {hid} {scherm} {taal}", d, handeling, taal)
            normen(page, f"{waar} {hid} {scherm} {taal}", d, handeling, taal, scherm)
            if i == 0 and scherm == "desktop" and taal != "ennl":
                zoeken(page, f"{waar} {hid} {taal}")
        kies_taal(page, "en")
    # inhoudsopgave, en wat er verder op de pagina staat, zoals het laatst geopende zijpaneel: elke link naar een artikel of overweging van
    # deze pagina bestaat in de gegevens
    ids = {f"{h['id']}/{u['id']}" for h in d["handelingen"] for u in h["eenheden"]} | set(hids)
    ids |= {f"{h['id']}/rct-{o['n']}" for h in d["handelingen"] for o in h["overwegingen"]}
    ids |= {f"{h['id']}/rct-{w['kort'].replace('/', '-')}-{o['n']}" for h in d["handelingen"] for w in h.get("owWijz") or [] for o in w["overwegingen"]}
    dood = sorted({h for h in page.eval_on_selector_all("a[href^='#']", "as => as.map(a => a.getAttribute('href').slice(1).replace(/\\/$/, ''))")   # '#h/' is de hele handeling
                   if h and "/" in h and h not in ids and not any(h.startswith(i + "-") for i in ids)})
    if dood:
        fout(f"{waar} {scherm}", f"{len(dood)} links zonder artikel of overweging: {' '.join(dood[:6])}")
    # als laatste, want het laat een ander adres en een ander paneel achter
    if next(h for h in d["handelingen"] if h["id"] == hids[0])["eenheden"]:
        page.evaluate("h => { location.hash = '#' + h; }", hids[0])
        page.wait_for_function("h => { const a = document.querySelector('article.u'); return a && a.id.startsWith(h + '/'); }", arg=hids[0], timeout=15000)
        # de lezer zet de knoppen "Verwezen vanuit" pas neer als de browser niets te doen heeft; zonder wachten sloeg de test die sprong soms stil over
        try:
            page.wait_for_function("() => document.querySelector('button.verw')", timeout=5000)
        except Exception:
            print(f"LET OP test_browser: {waar} {hids[0]} {scherm}: geen knop 'Verwezen vanuit', die sprong is niet gecontroleerd", flush=True)
        sprongen(page, f"{waar} {hids[0]} {scherm}", LEZER_SPRONG, begin=f"#{hids[0]}/")

def gegevens_ids(map_):
    pad = os.path.join(SITE, map_, "index.html")
    if not os.path.exists(pad):
        return None
    m = re.search(r'<script id="wet" type="application/json">(.*?)</script>', open(pad, encoding="utf-8").read(), re.S)
    if not m:
        return None
    d = json.loads(m.group(1))
    return {f"{h['id']}/{u['id']}" for h in d["handelingen"] for u in h["eenheden"]} | {h["id"] for h in d["handelingen"]}

def bestaat(doel, ids):
    """Een anker is een eenheid of een deel ervan (lid, definitie: '<eenheid>-1', '<eenheid>-def-3')."""
    return doel in ids or any(doel.startswith(i + "-") for i in ids if "/" in i)

def links_naar_leesversies(page, waar):
    """Links op de begrippenkaart en de verbandenpagina naar ../<map>/#<handeling>/<eenheid>: het doel bestaat."""
    hrefs = page.eval_on_selector_all("a[href^='../']", "as => as.map(a => a.getAttribute('href'))")
    cache, dood = {}, []
    for h in sorted(set(hrefs)):
        m = re.match(r"\.\./([^/#]+)/(?:index\.html)?(?:#(.*))?$", h)
        if not m:
            continue
        if m.group(1) not in cache:
            cache[m.group(1)] = gegevens_ids(m.group(1))
        ids = cache[m.group(1)]
        if not os.path.exists(os.path.join(SITE, m.group(1), "index.html")):
            dood.append(h)
        elif ids is not None and m.group(2) and not bestaat(m.group(2), ids):
            dood.append(h)
    if dood:
        fout(waar, f"{len(dood)} van {len(set(hrefs))} links wijzen naar een artikel dat niet bestaat: {' '.join(dood[:6])}")
    return len(set(hrefs))

def telling(geladen):
    """Wat er is gecontroleerd, als gewone gegevens: tellingen van een paar delen kunnen worden opgeteld (test_verdeling.py)."""
    return {"geladen": geladen, "bijlagen": dict(BIJLAGEN), "uitvoering": dict(UITVOERING), "zoeken": dict(ZOEKEN), "sprong": dict(SPRONG), "normen": dict(NORMEN), "fouten": len(FOUTEN)}

def zelfcontrole(paginas, t):
    """Is er genoeg gecontroleerd? paginas: de namen waarover de telling t gaat. Geeft de fouten, en print de aantallen."""
    uit = []
    if "nis2" in paginas and not t["bijlagen"].get("nis2"):
        uit.append(("nis2", "geen enkel artikel uit de bijlage bij Aanbeveling 2003/361 gevonden: de controle zelf werkt niet meer"))
    print(f"  artikelen uit de bijlage van een ander document: {sum(t['bijlagen'].values())} plekken gecontroleerd")
    print(f"  uitvoeringshandelingen bij het artikel: {sum(t['uitvoering'].values())} keer het paneel gecontroleerd op {len(t['uitvoering'])} pagina's")
    mist = [g for g in ("iso", "cen", "ietf", "nist", "codes") if not t["normen"].get(f"andere schrijfwijze bij {g}")]
    if "eidas-regulation" in paginas and (mist or not t["normen"].get("andere schrijfwijze")):
        uit.append(("eidas-regulation", f"geen enkel normnummer in een andere schrijfwijze gezocht ({', '.join(mist) or 'nergens'}): de controle zelf werkt niet meer"))
    if len(paginas) > 30 and not (sum(t["zoeken"].values()) > 100 and len(t["sprong"]) == 4):
        uit.append(("zoeken en springen", f"te weinig gecontroleerd ({sum(t['zoeken'].values())} zoekopdrachten, {t['sprong']}): de controle zelf werkt niet meer"))
    print(f"  gewoon zoeken: {sum(t['zoeken'].values())} zoekopdrachten; sprong op hetzelfde adres: " + (", ".join(f"{n} uit '{k}'" for k, n in t["sprong"].items()) or "geen"))
    print("  normen: " + (", ".join(f"{n} {k}" for k, n in t["normen"].items()) or "geen") + " gecontroleerd", flush=True)
    return uit

def main():
    from playwright.sync_api import sync_playwright
    args = sys.argv[1:]
    schrijf = args.pop(args.index("--telling") + 1) if "--telling" in args else None
    deel = args.pop(args.index("--deel") + 1) if "--deel" in args else None
    args = [a for a in args if not a.startswith("-")]
    paginas = verdeling.paginas()
    for a in args:
        if a not in [p[0] for p in paginas]:
            fout(a, "geen pagina van de site")
    if deel:
        k, n = map(int, deel.split("/"))
        if not 1 <= k <= n:
            sys.exit(f"Fout: deel {deel} bestaat niet")
        args = verdeling.delen(n)[k - 1]
    if args or deel:
        paginas = [p for p in paginas if p[0] in args]
    srv, basis = server()
    n, geladen, t0 = 0, [], time.time()
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="chrome")   # lokaal: de geïnstalleerde Chrome
        for naam, pad in paginas:
            if not os.path.exists(os.path.join(SITE, pad, "index.html")):
                fout(naam, "pagina niet gebouwd"); continue
            for scherm, maat, schema in SCHERMEN:
                ctx = browser.new_context(viewport=maat, color_scheme=schema, locale="en-GB")
                ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda r: r.abort())
                page = ctx.new_page()
                meldingen = []
                page.on("pageerror", lambda e: meldingen.append(f"JavaScript-fout: {e}"))
                page.on("console", lambda m: m.type == "error" and "net::ERR_FAILED" not in m.text
                        and "Failed to load resource" not in m.text and meldingen.append(f"console: {m.text[:200]}"))
                page.goto(f"{basis}/{pad}", wait_until="load")
                page.wait_for_timeout(300)
                waar = f"{naam} {scherm}"
                is_lezer = page.locator("script#wet").count() > 0 and page.locator("article.u").count() > 0
                if is_lezer:
                    d = json.loads(page.locator("script#wet").text_content())
                    lezer_controle(page, naam, d, scherm)
                elif naam == "eidas" and scherm == "desktop":
                    hulpblok(page, waar, ("nl", "en"))
                    for t in ("en", "nl"):
                        page.evaluate("t => document.querySelector(`button[data-lang='${t}']`).click()", t)
                        eidas_codes(page, f"{waar} {t}")
                    eurlex_eidas(page, waar)
                if naam == "eidas":
                    sprongen(page, waar, [("Verwezen vanuit (eIDAS uitgebreid)", "[data-refs]", "a[href^='#']")], 3)
                elif naam in ("begrippen", "verbanden") and scherm == "desktop":
                    if naam == "begrippen":
                        page.locator("details").evaluate_all("ds => ds.forEach(d => d.open = true)")
                    links_naar_leesversies(page, waar)
                codes(page, waar)
                b = page.evaluate(BREEDTE_JS)
                if b and scherm == "telefoon":
                    fout(waar, f"pagina {b['breed']} px breed op een scherm van {b['scherm']} px: {'; '.join(b['te'])}")
                for m in dict.fromkeys(meldingen):
                    fout(waar, m)
                ctx.close()
                n += 1
                geladen.append([naam, scherm])
            print(f"  {naam}", flush=True)
        browser.close()
    srv.shutdown()
    t = telling(geladen)
    for waar, wat in zelfcontrole([p[0] for p in paginas], t):
        fout(waar, wat)
    if schrijf:
        with open(schrijf, "w", encoding="utf-8") as f:
            json.dump({**t, "fouten": len(FOUTEN), "deel": deel}, f, ensure_ascii=False)
    print(f"test_browser{' deel ' + deel if deel else ''}: {n} pagina's geladen (desktop en telefoon), {len(FOUTEN)} fout(en) ({time.time() - t0:.0f} s)")
    return 1 if FOUTEN else 0

if __name__ == "__main__":
    sys.exit(main())
