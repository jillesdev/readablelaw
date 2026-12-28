#!/usr/bin/env python3
"""Definitietest: is elk woord met een stippellijn echt het begrip waarvan de popup de definitie toont?

Gebruik: python3 bouw/test_definities.py [MAP ...] [--json PAD] [--site MAP]
         (zonder MAP: alle leesversies; --site: een andere gebouwde site dan site/; nodig: pip install playwright, zie test_browser.py)

De test leest de gemarkeerde woorden zoals de lezer ze op het scherm krijgt (Chromium, via Playwright), opent van elk begrip de popup, en
oordeelt daarna uit de zin. Hij deelt geen code met de bouwstraat of de lezer: de definities herkent hij zelf in de tekst op de pagina en
zoekt hij terug in de opgehaalde bron (bouw/alle*/), en de regels hieronder zijn geschreven vanuit de taal van wetgeving. Per markering:
  goed     het woord is het begrip, en de popup toont de definitie die hier geldt;
  fout     de definitie geldt hier niet, de popup klopt niet, of het woord betekent hier iets anders;
  onzeker  uit de zin blijkt niet dat het woord het begrip is. Zo'n markering hoort er niet te staan.
Fout en onzeker zijn allebei een FOUT: de site gaat niet online.

Waar de test naar kijkt, in deze volgorde:
  1. popup: de term en de tekst staan zo op de vindplaats die de popup noemt, en in de bron; de link in de popup bestaat;
  2. bereik: een definitie "for the purposes of this Chapter" geldt alleen daar, en gaat daar voor een algemene definitie;
  3. plaats: niet in de eigen definitie, in een link, tussen aanhalingstekens, in een artikel dat een andere wet wijzigt, in de titel van een
     andere handeling, een norm of een document ("Council Conclusions on ..."), in de naam van een orgaan ("Europese Raad voor halfgeleiders"),
     na "non-", in een zin die zegt wat een andere wet of een verdrag regelt, of met "as defined in", "within the meaning of" of "under" een
     andere handeling kort erachter; ook niet als de definitie het woord alleen uitbreidt ("wordt mede verstaan onder"),
     als de zin de definitie uitsluit ("nationally defined trust services", "the commonly established concept of"), als een instantie haar
     positie van een andere wet heeft ("notified bodies which have been notified under"), of in een lange naam zonder nummer ("netwerk van kenniscentra voor");
  4. langer begrip: het woord is geen deel van een langer begrip dat ergens op de site is gedefinieerd, of van een vaste uitdrukking;
  5. naam: een hoofdletter die het begrip niet heeft, is de naam van iets anders;
  6. andere taal: staat bij een begrip van een woord in de andere taal van hetzelfde lid het begrip niet, dan is het woord iets anders;
  7. zinsbouw: in het Engels bij elk begrip geen zelfstandig naamwoord erachter ("web browser engine"); bij gewone woorden ook geen werkwoord
     ("to access") en geen ander woord dat er een samenstelling van maakt ("medical product"). Enkele alledaagse woorden (ALLEEN: "risk" in de
     AI-verordening, "user" in eIDAS) zijn alleen goed in een omgeving die het begrip zeker maakt. Productbegrippen ("manufacturer",
     "conformity assessment") in de AI-verordening en de CRA zijn alleen goed als de zin zelf over een AI-systeem of een product met digitale
     elementen gaat.
     Of het woord erna een zelfstandig naamwoord is, blijkt uit hoe alle teksten op de site dat woord gebruiken;
  8. vaste gevallen: plaatsen waar eerder een onjuiste markering stond (test_definities_vast.json, met de reden). Staat de tekst er niet meer,
     dan is dat een LET OP en geen fout.
"""
import functools, glob, html as H, http.server, json, os, re, sys, threading, time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")

# ================================================================ wat er op het scherm staat

class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

# Per regel op het scherm: de tekst, de links en de gemarkeerde woorden met hun plaats, en waar de regel staat.
REGELS_JS = r"""(o) => {
  const BLOK = 'p,li,td,th,div,table,ul,ol,h1,h2,h3,h4,h5,h6,article,details,section,dl,dd,dt,blockquote,pre';
  const uit = [], geteld = new Set(), popup = {};
  const taalVan = el => { const n = el.closest('.nl,.en,[lang]'); return !n ? '' : n.classList.contains('nl') ? 'nl' : n.classList.contains('en') ? 'en' : (n.getAttribute('lang') || '').slice(0, 2); };
  document.querySelectorAll(o.wortel).forEach(w => {
    let kop = '';
    [w, ...w.querySelectorAll(BLOK)].forEach(el => {
      if (/^H[1-6]$/.test(el.tagName) && el.id) kop = el.id;
      if (el.querySelector(BLOK) || el.closest(o.weg)) return;
      let t = '', lb = ''; const links = [], marks = [];
      const loop = n => {
        if (n.nodeType === 3) { t += n.nodeValue; return; }
        if (n.nodeType !== 1 || n.matches(o.over)) return;
        if (n.matches('.lb')) { lb = n.textContent; return; }
        if (n.tagName === 'BR') { t += '\n'; return; }
        const b = t.length;
        n.childNodes.forEach(loop);
        if (n.matches('a')) links.push([b, t.length]);
        if (n.matches(o.mark)) {
          const k = JSON.stringify(Object.entries(n.dataset).sort());
          marks.push([b, t.length, k]); geteld.add(n);
          if (!popup[k]) {     // de popup zoals de lezer hem ziet
            n.click();
            const p = document.getElementById('defpop'), dd = p && p.classList.contains('show') && p.querySelector('.dd'), a = p && p.querySelector('.dsrc a'), b = dd && dd.querySelector('b');
            const doel = a ? a.getAttribute('href').replace(/^#(doc\/[^/]+\/)?/, '') : '';
            popup[k] = {tekst: dd ? dd.textContent : '', term: b ? b.textContent : '', waar: a ? a.textContent : '', doel, bestaat: !!doel && !!document.getElementById(doel)};
            document.body.click();
          }
        }
      };
      el.childNodes.forEach(loop);
      if (!t.trim()) return;
      const art = el.closest('article'), rij = el.closest('.rij'), par = el.closest('.par'), pt = el.closest('.pt');
      const pl = pt && pt.querySelector(':scope > .pl'); if (pl) lb = pl.textContent;
      const d = /(?:^| )d(\d)/.exec((pt || el).className || '');
      uit.push({u: art ? art.id : rij ? rij.id : kop, lid: par ? (par.querySelector('.pn') || {textContent: ''}).textContent.replace(/[\s.()]/g, '') : '', d: d ? +d[1] : 0, lb: lb.replace(/[()\s.]/g, ''),
        taal: taalVan(el), def: !!(par && par.matches('.d,.def')), kop: /^H[1-6]$/.test(el.tagName) || el.matches('.kop'), t: t.replace(/\u00a0/g, ' '), links, marks});
    });
  });
  const over = [];
  document.querySelectorAll(o.wortel).forEach(w => w.querySelectorAll(o.mark).forEach(a => { if (!geteld.has(a)) over.push(a.outerHTML.slice(0, 160)); }));
  return {regels: uit, over, popup};
}"""
LEZER = {"wortel": "#main article.u, #main details.ow:not(.begr) .rij span[lang]", "weg": ".abtns,.opdr,.anum", "over": "sup.noot,button,.pn", "mark": ".term"}
# .vd is de vergelijking met de oude tekst, .oldblk en .gone de oude tekst zelf: daar hoort geen markering
E_WEG = ".abtns,.anum,.anum2,.at,.uitv-wrap,.opennote,.dlhint,.delnote,.oldblk,.gonearts,.gone,.diffhint,.langtag,.ol,.pn,.amsum,.amrow,.chap,.secth"
EIDAS = {"wortel": "#text", "weg": E_WEG, "over": "sup,button,.vd", "mark": ".dft"}
EIDAS_DOC = {"wortel": "#docbody", "weg": E_WEG + ",details.preface,.structnote,.note,.dlang", "over": "sup,button,.vd", "mark": ".dft"}

def lees_pagina(opdracht):
    """Alle regels van een pagina, per handeling, taal en stand. Draait in een eigen proces met een eigen browser."""
    site, map_ = opdracht
    from playwright.sync_api import sync_playwright
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Stil, directory=site))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    delen, koppen = [], {}   # (handeling, taal, stand, regels, markeringen buiten een regel, popups)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="chrome")   # lokaal: de geinstalleerde Chrome
        page = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-GB").new_page()
        page.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda r: r.abort())
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/{map_}/", wait_until="load")
        def voeg(h, stand, r, talen=("en", "nl")):
            for t in talen:
                delen.append((h, t, stand, [x for x in r["regels"] if x["taal"] == t], [], r["popup"]))
            delen.append((h, "", stand, [], r["over"] + [x["t"][:120] for x in r["regels"] if x["marks"] and x["taal"] not in ("en", "nl")], {}))     # regels in de andere taal komen in de ronde van die taal
        if page.locator("script#wet").count():
            d = json.loads(page.locator("script#wet").text_content())
            for h in d["handelingen"]:
                koppen[h["id"]] = {"indeling": h["indeling"], "celex": h["celex"], "hoofd": h["hoofd"], "bwb": bool(h.get("bwb"))}
                if not h["eenheden"]:
                    continue
                page.evaluate("h => { location.hash = '#' + h; }", h["id"])
                page.wait_for_function("h => { const a = document.querySelector('article.u'); return a && a.id.startsWith(h + '/'); }", arg=h["id"], timeout=30000)
                standen = [""] + (["officieel"] if page.locator("#optOff").count() else [])
                for stand in standen:
                    if stand:
                        page.evaluate("() => document.getElementById('optOff').click()")
                    for t in ("nl",) if h.get("bwb") else ("en", "nl"):
                        if page.locator(f"button[data-t='{t}']").count():
                            page.evaluate("t => document.querySelector(`button[data-t='${t}']`).click()", t)
                        elif not h.get("bwb"):
                            continue
                        page.evaluate("() => { document.querySelectorAll('details.ow:not(.begr)').forEach(d => { d.open = true; }); }")
                        page.wait_for_function("() => [...document.querySelectorAll('details.ow:not(.begr)')].every(d => d.querySelector('.rij'))", timeout=30000)
                        voeg(h["id"], stand, page.evaluate(REGELS_JS, LEZER), (t,))
                if len(standen) > 1:
                    page.evaluate("() => document.getElementById('optOff').click()")
        elif page.locator("script#struct").count():   # de uitgebreide eIDAS-pagina
            koppen["reg"] = {"indeling": {}, "celex": "32014R0910", "hoofd": True, "bwb": False}
            voeg("reg", "", page.evaluate(REGELS_JS, EIDAS))
            ids = page.evaluate("() => { const d = JSON.parse(document.getElementById('docs').textContent).docs; return Object.keys(d).filter(k => d[k].kind === 'cir'); }")
            for taal in ("en", "nl"):   # aanhef en bijlagen staan alleen in de gekozen taal op de pagina
                page.evaluate("t => { const b = [...document.querySelectorAll('.langsw button, #talen button')].find(b => Object.values(b.dataset).includes(t)); b.click(); }", taal)
                for did in ids:
                    koppen[did] = {"indeling": {}, "celex": did[4:], "hoofd": False, "bwb": False}
                    page.evaluate("h => { location.hash = '#doc/' + h; }", did)
                    page.wait_for_function("nr => { const a = document.querySelector('.dmeta a[data-act]'); return a && a.dataset.act === nr; }", arg=did[4:].replace("-", "/"), timeout=30000)
                    standen = ["", "oorspronkelijk"] if page.locator("#optCons").count() else [""]
                    for stand in standen:
                        if stand:
                            page.evaluate("() => document.getElementById('optCons').click()")
                        r = page.evaluate(REGELS_JS, EIDAS_DOC)
                        voeg(did, stand, r, (taal,))
                    if len(standen) > 1:
                        page.evaluate("() => document.getElementById('optCons').click()")
        browser.close()
    srv.shutdown()
    return map_, delen, koppen

# ================================================================ definities, zelf herkend in de tekst

DEF_BEGIN = {"en": re.compile(r"^\s*(?:\(?[0-9]{1,3}[a-z]?[.)]\s*|\([a-z]{1,3}\)\s*)?(?:the definition of )?(?:(?:‘|(?=[a-z][^‘’“]{3,60}’ means))(?P<a>.{2,220}?)’|“(?P<b>[^”]{2,220})”)(?=\s*(?:\([^)]{1,30}\)\s*)?(?:of the data subject |of a (?:controller|legal person) |as regards |, [‘“]|,? (?:and|or) [‘“]|means?\b|shall mean|, hereinafter|laid down|has the|have the|refers?\b|is\b|are\b|includes\b|, (?:in|for|as|with)\b|:))"),
             "nl": re.compile(r"^\s*(?:\(?[0-9]{1,3}[a-z]?[.)]\s*|\(?[a-z]{1,3}\)\s*)?(?:de definitie van )?(?:(?P<b>[a-z][\w-]+) of (?=[„“][^„“”]+”:))?[„“”\"](?P<a>[^”“\"]{1,220})[”“\"](?=\s*(?:\([^)]{1,30}\)\s*)?(?::|hierna|, |zoals|of [„“]|en [„“]|\s|$))")}
BWB_DEF = re.compile(r"^(?P<a>[^:]{2,60}):\s")
AANHEF = {"en": re.compile(r"\bfor the purposes? of (this|the present) (?P<w>\w+)", re.I), "nl": re.compile(r"\b(?:voor de toepassing van|in) (dit|deze) (?P<w>\w+)", re.I)}
HEEL = {"regulation", "directive", "decision", "implementing", "delegated", "verordening", "richtlijn", "besluit", "uitvoeringsverordening", "uitvoeringsbesluit", "wet", "voorziening"}
KOPNIVEAU = {"chapter": 2, "hoofdstuk": 2, "section": 3, "afdeling": 3, "title": 1, "titel": 1, "part": 0, "deel": 0}

def gelijk(x):
    """Tekst om te vergelijken: alleen letters en cijfers."""
    return re.sub(r"[\W_]+", "", x).lower()

class Definitie:
    __slots__ = ("term", "u", "lid", "lb", "tekst", "kop", "plek", "bereik", "aanhef")

def kaal_u(hid, u):
    u = u.split("/")[-1]
    return u[len(hid) + 1:] if u.startswith(hid + "-") else u

def definities_van(hid, taal, regels, kop):
    """De definities van een handeling, met de regels waarin ze staan en de eenheden waarvoor ze gelden (None: overal)."""
    uit, aanhef, vorige_u = [], None, None
    for i, r in enumerate(regels):
        u = kaal_u(hid, r["u"])
        if u != vorige_u:
            aanhef, vorige_u = None, u
        m = None if r["def"] or aanhef and DEF_BEGIN[taal].match(r["t"]) else AANHEF[taal].search(r["t"])
        if m and re.search(r"defini|verstaan|:\s*$", r["t"]):
            aanhef = m.group("w").lower()
        elif not aanhef and re.search(r"\bdefinities\b.*van toepassing|\bdefinitions\b.*(?:shall )?apply|gebruikt:", r["t"]):
            aanhef = "regulation"
        if not (r["def"] or aanhef):
            continue
        b = BWB_DEF.match(r["t"]) if kop["bwb"] and r["def"] else DEF_BEGIN[taal].match(r["t"])
        if not b:
            continue
        d = Definitie()
        d.term = re.sub(r"\s+", " ", b.groupdict().get("b") or b.group("a")).strip()
        d.kop = r["t"]
        d.u, d.lid, d.lb = u, r["lid"], r["lb"]
        eind = i + 1
        while eind < len(regels) and regels[eind]["u"] == r["u"] and (r["def"] and regels[eind]["lid"] == r["lid"] or not r["def"] and regels[eind]["d"] > r["d"]):
            eind += 1
        d.plek = range(i, eind)
        d.aanhef = next((x["t"] for x in reversed(regels[:i]) if x["u"] == r["u"] and not x["def"] and not x["kop"]), "")
        d.tekst = " ".join(x["t"] for x in regels[i:eind])
        d.bereik = None
        if aanhef in KOPNIVEAU:
            k = [k for k in (kop["indeling"].get(taal) or []) if k["niveau"] == KOPNIVEAU[aanhef] and u in k["items"]]
            d.bereik = set(k[-1]["items"]) if k else {u}
        elif aanhef and aanhef not in HEEL:
            d.bereik = {u}
        uit.append(d)
        for x in re.findall(r"(?:, |,? and |,? or )[‘“]([^’”]{2,100})[’”](?=.{0,120}\bmeans?\b)", r["t"][b.end():b.end() + 200]) if taal == "en" else []:   # "'a', 'b' and 'c' mean"
            z = Definitie()
            z.term, z.u, z.lid, z.lb, z.tekst, z.kop, z.plek, z.bereik, z.aanhef = x, d.u, d.lid, d.lb, d.tekst, d.kop, d.plek, d.bereik, d.aanhef
            uit.append(z)
    return uit

def kaal_def(x):
    """De tekst van een definitie om te vergelijken: zonder nummer ervoor, labels van punten en noten."""
    return gelijk(re.sub(r"\(\s*\*?\d+\s*\)|(?<=\s)\(?[a-z]{1,4}\)(?=\s)|[—–]", " ", re.sub(r"^\s*\(?[0-9a-z]{1,4}[.)]\s*", "", x)))

def bronteksten(opdracht):
    """De opgehaalde bron van een leesversie als kale letters per taal, om een definitie in terug te zoeken."""
    map_, bouw = opdracht
    uit = {"en": [], "nl": []}
    pad = os.path.join(HIER, "alle" if map_ == "eidas" else f"alle-{bouw}")
    for f in sorted(glob.glob(os.path.join(pad, "*"))):
        taal = "en" if f.endswith("_eng.xhtml") else "nl" if f.endswith(("_nld.xhtml", ".xml")) else None
        if taal:
            t = open(f, encoding="utf-8").read()
            t = re.sub(r"<(script|style)\b.*?</\1>", "", t, flags=re.S)
            uit[taal].append(gelijk(re.sub(r"\(\s*\*?\d+\s*\)", "", re.sub(r"[►▼]\s*[A-Z]\d*|◄", "", H.unescape(re.sub(r"<[^>]+>", "", t))))))
    return map_, {t: "\n".join(x) for t, x in uit.items()}

# ================================================================ taal

FUNCTIE = {"en": set("""a an the any each every all both either neither no some such this that these those its their his her our your my another other same own which whose what
 of to for by with from in on at into onto between among amongst against under over through throughout via without within towards upon per as than about concerning regarding including across after before
 during since until till unlike beyond behind above below outside inside near and or but nor if when where whether while whereas because unless so once how then thus hence it they he she we who whom there here
 is are was were be been being am has have had having do does did done may might shall should can could will would must cannot not only also both even just still yet already always never often however therefore
 accordingly otherwise either itself themselves himself one two three four five more most less least many much few several etc up out off again further moreover e.g i.e""".split()),
 "nl": set("""de het een elk elke ieder iedere alle allen geen dit dat deze die zijn haar hun ons onze ander andere anderen dezelfde hetzelfde eigen welk welke wiens wier beide sommige enige enkele enig
 van aan voor met in op bij tot onder uit door om over naar tegen tussen via zonder binnen buiten per als dan inzake betreffende omtrent jegens tegenover namens volgens krachtens sinds tijdens na vanaf behalve rond langs wegens gedurende ten ter te
 tenzij waarbij waarin waarvan waarop waarvoor waarmee waaraan waardoor waarover waarnaar waaruit en of maar noch indien wanneer wat wie zodat omdat doordat zowel alsook evenals hetzij alsmede aangezien terwijl zoals dus mits hoe zolang
 zodra is was waren wordt worden werd werden heeft hebben had hadden kan kunnen mag mogen moet moeten zal zullen zou zouden niet ook alleen uitsluitend slechts er hij zij ze het men daar hier dan nog reeds al wel echter derhalve bijgevolg
 daarom eveneens tevens toch meer meest minder veel vele meeste twee drie vier een eerste tweede hiervan daarvan ervan daarop daarbij daartoe daardoor erop""".split())}
# bijvoeglijke woorden die van een begrip geen ander begrip maken: ze wijzen er een aan of zeggen hoeveel
WIJST = {"en": set("""new existing relevant different certain specific particular various individual respective potential possible prospective concerned given said additional future multiple numerous remaining aforementioned first second
 third last next single initial original current previous following necessary appropriate actual average affected competing final main whole entire""".split()),
 "nl": set("""nieuw nieuwe bestaand bestaande relevant relevante verschillende bepaald bepaalde specifiek specifieke bijzonder bijzondere meerdere diverse individuele respectieve potentiële mogelijke mogelijk betrokken desbetreffende dergelijke dergelijk
 zulke zulk soortgelijke voormelde genoemde bedoelde toekomstige overige aanvullende laatste oorspronkelijke voorgaande volgende noodzakelijke passende getroffen uiteindelijke gemiddelde""".split())}
WERKWOORD_VOOR = re.compile(r"(?:allow|enabl|requir|inform|provid|offer|giv|grant|protect|prevent|support|obtain|request|ensur|reach|notify|help|assist|us|mak|affect|designat|becom|exempt|exclud|seek|involv|cover|mean|regard|represent|identif|"
                            r"requir|oblig|prohibit|treat|target|engag|appoint|authoris|encourag|facilitat|concern|link|charg|refus|withdraw|constitut|express|receiv|process|select|accept|submit)(?:e|es|s|ed|ing|ies|ied|ying|y)?$")
BEELD = {"en": re.compile(r"\b(?:to|shall|may|should|can|could|will|would|must|not|who|they|we)\s+$"), "nl": None}

# gewone woorden: alleen het begrip als de zinsbouw dat toelaat. Alle andere begrippen van een woord zijn vaktaal van die wet.
GEWOON = {"en": set("""access call test control subject product service group project procedure standard document programme permission permit price care template division formation consent operator provider user data risk entity company
 component software hardware incident customer consumer enterprise undertaking trader supervisor representative recipient funds cash establishment evidence validation authentication accreditation attribute integration switching merger
 transaction node directory coordinator sponsor intermediary regulator chip advertisement turnover ranking rank withdrawal recall importer distributor manufacturer university template informant subsidiary securities workers flags
 processing interconnection functionality compatibility hardware consensus finality indoor outdoor back-end front-end misstatement granularity""".split()),
 "nl": set("""toegang test zorg dienst groep norm product project procedure model programma derde melding handtekening prijs bewijs kamer gegevens risico gebruiker aanbieder entiteit onderneming vennootschap document bestand concern klant
 consument operator exploitant oproep vergunning vestiging effecten contanten omzet zeggenschap reclame component software hardware ontvanger vertegenwoordiger betrokkene toestemming incident coördinator chip rechtspersoon commissaris
 oprichting splitsing fusie overstappen toelating geldmiddelen verwerking handelaar toezichthouder universiteit attribuut knooppunt gebruikerslijst tussenpersoon opdrachtgever transactie integratie rangschikking validering authenticatie
 accreditatie importeur distributeur fabrikant leverancier wet""".split())}

# vaste uitdrukkingen waarin een woord iets anders is dan het begrip, per woord; ⟦ ⟧ staat om het woord
UITDRUKKING = {"en": {
  "access": r"⟦access⟧ to (?!networks?|facilit|associated|physical|ducts|number|the network|electronic communications n)|internet ⟦|conditional ⟦|⟦access⟧ (?:services?|points?|networks?|numbers?)|free of charge ⟦|market ⟦|equivalent ⟦|(?:have|gain|obtain|grant\w*|give|unauthorised|public|free|open) ⟦(?!access⟧ (?:and|or) interconnection)",
  "call": r"⟦calls?⟧ (?:for|on|upon)\b", "test": r"stress ⟦|penetration ⟦|⟦tests?⟧ (?:results?|environment)", "control": r"merger ⟦|(?:internal|security|access|quality|border|under the|out of|parental|judicial|effective|market|risk) ⟦|⟦controls?⟧ (?:over (?:the|their|its|personal)? ?(?:data|personal|processing)|measures?|systems?)",
  "subject": r"⟦subject⟧(?: to| matter|-matter|s? of the proceedings)|data ⟦", "risk": r"⟦risks?⟧[- ](?:assess|manage|mitigat|analy|based|profile|appetite|toleran|level|categor|factor)|\bat ⟦|systemic ⟦|high ⟦|credit ⟦|financial ⟦",
  "group": r"(?:expert|working|cooperation|coordination|steering|target|age|user|vulnerable|social|minority|interest|advisory|consumer|cybersecurity certification|population) ⟦|⟦groups?⟧ of (?!undertakings|entities|companies)", "procedure": r"(?:examination|advisory|urgency|legislative|judicial|court|criminal|award|infringement|consultation|appeal|conformity assessment|testing|authorisation|internal|emergency|coordination|approval|notification|certification|selection|procurement|tender\w*|verification|application) ⟦|⟦procedures?⟧ (?:referred to|laid down|set out|provided for) in Article \d+(?:\(\d+\))? of|rules of ⟦|in accordance with the ⟦",
  "service": r"(?:trust|payment|media|society|information|cloud|computing|communications?|emergency|public|financial|transport|digital|online|platform|legal|civil|customer|postal|hosting|caching|conduit|intermediary|security|ICT|social|health|banking|internet|support|universal) ⟦|into ⟦|⟦services?⟧ (?:providers?|contracts?|levels?|agreements?)|supply of ⟦|free(?:dom)? (?:to provide|movement of) ⟦|goods (?:and|or) ⟦|⟦services?⟧ (?:and|or) goods|products? (?:and|or) ⟦|to provide ⟦",
  "data": r"personal ⟦|⟦data⟧ (?:protection|subjects?|controllers?|processors?|act|centres?|governance|economy|spaces?|sharing|strategy|breach\w*|retention|intermedia\w*)|biometric ⟦|health ⟦|statistical ⟦", "user": r"(?:end|business|wallet|professional|registered|road|spectrum) ⟦|⟦users?⟧[- ](?:interface|friendly|generated|account|centr\w+|experience|feedback|statistics)",
  "product": r"(?:medicinal|financial|insurance|investment|agricultural|media|software|ICT|by|end|waste|cultural) ⟦|⟦products?⟧ (?:liability|safety|legislation)|(?:goods|services?) (?:and|or) ⟦", "provider": r"(?:service|payment|network|media|insurance|platform|healthcare|access|content|cloud|hosting|search engine|marketplace|training|education\w*|trust) ⟦",
  "standard": r"(?:technical|regulatory|professional|quality|safety|accounting|ethical|minimum|high|highest|living|editorial|journalistic|protection|security|accessibility|social|labour|common) ⟦|⟦standards?⟧ (?:of (?!the European|a )|contractual|forms?|data protection|clauses?|procedures?|information|models?|terms|deviation|template)|(?:a|the|to a) (?:high )?⟦standards?⟧ of",
  "document": r"(?:travel|identity|identification|procurement|supporting|working|guidance|reference|procedural|technical|design|programming|planning|contractual|court|title) ⟦|⟦documents?⟧ (?:referred to in|accompanying)", "programme": r"(?:support|framework|funding|research|spending|training|work|Europe|union|compliance|audit|accessib\w+) ⟦|⟦programmes?⟧ (?:established|under|for|of)",
  "project": r"(?:research|pilot|infrastructure|investment|building|joint|funded|common interest) ⟦|⟦projects?⟧ (?:of common|funded|under)", "permission": r"(?:prior|planning|parental|without) ⟦", "permit": r"(?:data|building|residence|work|travel) ⟦", "price": r"(?:retail|wholesale|market|maximum|transfer|reference|cost|consumer|fair|reasonable) ⟦|⟦prices?⟧ (?:comparison|cap|control|squeeze|list|regulation)",
  "care": r"(?:due|duty of|reasonable|take|taking|taken|patient|child) ⟦|⟦care⟧ (?:should|must|shall) be taken", "consent": r"⟦consent⟧ (?:to (?:the )?(?:transfer|adoption|decision|appointment|merger|division)|of the (?:Member|Commission|Council|Parliament|competent|supervisory|court|operator|owner|holder))|(?:mutual|without the|parental) ⟦",
  "entity": r"(?:legal|public|audited|affected by|financial|critical|essential|important|administration|union|reporting|contracting|supervised|obliged|private) ⟦", "company": r"(?:limited liability|parent|holding|investment|management|insurance|subsidiary|acquiring|merging|recipient|private|public|liability|listed|single-member|associate\w*|EU|affiliated|new|trust or|group) ⟦",
  "recipient": r"⟦recipients?⟧ of (?:the |a |an )?(?:service|intermediary|union fund|fund|online|information society|digital|goods|payment|grant|support|public)", "representative": r"(?:legal|consumer|worker\w*|employee\w*|union|alternate|high|joint|permanent|appointed|authorised|user|elected|management) ⟦|⟦representatives?⟧ (?:of (?:the )?(?:Member States?|Commission|consumers?|workers|employees|national|competent|supervisory|civil|industry|data subjects)|actions?|bodies|sample|organisations?|associations?)",
  "establishment": r"⟦establishment⟧ (?:of (?:a|an|the|such|business|common|legal|their)|and (?:operation|functioning|management|maintenance|use))|main ⟦|freedom of ⟦|the ⟦establishment⟧ of|right of ⟦|place of ⟦|state of ⟦|coordinator of ⟦", "evidence": r"(?:scientific|audit|empirical|sufficient|documentary|best available|statistical|electronic|criminal|as) ⟦|⟦evidence⟧ (?:that (?!is\b|are\b|has\b|have\b|can\b|may\b|the user)|of (?!the|a )|based|providers?|requesters?|brokers?|types?)|no ⟦",
  "undertaking": r"(?:insurance|investment|public|parent|media|micro|affiliated|associated|group of|linked|partner|small|medium) ⟦", "enterprise": r"(?:partner|linked|medium-sized|small|micro|social|autonomous|public|media|large|leasing) ⟦|⟦enterprises?⟧ (?:network|agreement|register)", "component": r"(?:safety|software|hardware|key|essential|national|core|network|common|building|system|integral) ⟦",
  "operator": r"(?:economic|network|market|website|platform|human|telecom\w*|system|infrastructure|media|node|essential|tour|cable|transport|ferry|train|private|public|machine|crisis) ⟦|⟦operators?⟧ of (?:essential|critical|node|large|a (?:node|website|platform|critical|payment))", "incident": r"(?:security|ICT|ICT-related|payment|serious|major|significant|safety|cybersecurity|personal data|operational|near|large-scale\w*) ⟦|⟦incidents?⟧ (?:response|handling|report\w+|management|notification|review|classification)",
  "software": r"(?:open-source|surveillance|open source|spyware|application) ⟦|⟦software⟧ (?:components?|bill|products?|applications?|development|developers?|stewards?|tools?|updates?|engineer\w*|licen\w+)", "validation": r"⟦validation⟧ (?:data|dataset|testing|of (?:the )?(?:data|identity|AI|training|high))|training, ⟦|(?:testing|training) and ⟦", "template": r"(?:common|standard|reporting|notification|data|report) ⟦", "authentication": r"(?:multi-factor|two-factor|strong|customer|continuous|user|website|domain|mutual|message|dynamic|factor|cross-border) ⟦|⟦authentication⟧ (?:factors?|mechanisms?|means|level)",
  "division": r"(?:regional|territorial|administrative|internal|class|business|trial|appeal|clear|labour) ⟦|⟦divisions?⟧ of (?:tasks|labour|responsibilit|competence|power|work|role)", "merger": r"⟦mergers? ⟧?(?:control|regulation)", "supervisor": r"data protection ⟦|(?:non-financial|financial|AML|group|lead|consolidating|banking|prudential) ⟦", "funds": r"(?:investment|pension|union|structural|public|mutual|own|cohesion|hedge|budget\w*|EU|alternative|state|private|exchange-traded) ⟦|⟦funds?⟧ (?:managers?|legislation|transfers?)|of ⟦funds?⟧ (?:under|from the)",
  "transaction": r"(?:payment|commercial|financial|business|occasional|linked|securities) ⟦", "switching": r"(?:SIM|packet|number|provider|supplier) ⟦", "attribute": r"(?:key|healthcare|security|quality) ⟦", "accreditation": r"(?:national|scope) ⟦", "chip": r"(?:quantum|next-generation|AI) ⟦|⟦chips?⟧ (?:act|fund|joint)", "node": r"(?:technology|ledger|network|access) ⟦", "advertisement": r"(?:political|job|recruitment) ⟦",
  "customer": r"(?:roaming|retail|wholesale|electronic|bank\w*|payment|occasional|new|due) ⟦|⟦customers?⟧ (?:due|service|relation|account)", "consumer": r"⟦consumers?⟧ (?:protection|law|organisations?|associations?|rights|terminal|credit|contract|banking|products?|electronics|radio|goods|confidence|prices?)", "coordinator": r"(?:digital services?|services?|data protection|CVD|vulnerability|european|national|sandbox|project|data) ⟦",
  "intermediary": r"(?:insurance|crowdfunding|credit|financial|data|online|tied) ⟦|⟦intermediar(?:y|ies)⟧ (?:services?|platforms?)", "processing": r"⟦processing⟧ (?:of (?:payments?|applications?|requests?|complaints?|orders?|transactions?|claims?|notifications?)|power|capacity|time|fee|environments?)|(?:payment|remote data|order|natural language|parallel|pre-|post-) ⟦", "trader": r"(?:day|energy) ⟦", "sponsor": r"⟦sponsors?⟧ (?:of the (?:study|trial))",
  "formation": r"⟦formation⟧ of (?:the )?(?:contract|opinion|price|a (?:european|group))|(?:price|opinion|court|judicial) ⟦", "interconnection": r"⟦interconnections?⟧ (?:of (?:registers|national|business|central|central bank|bank|databases|systems)|between registers)|system of ⟦|register\w* ⟦", "withdrawal": r"⟦withdrawal⟧ (?:of (?:consent|the consent|authorisation|recognition|the (?:notification|designation|complaint)|a member|funds|cash)|from the (?:contract|agreement|union))|right of ⟦", "recall": r"⟦recall⟧ that",
  "turnover": r"(?:staff|personnel|employee) ⟦", "ranking": r"", "integration": r"(?:european|market|social|system|economic|vertical|horizontal|digital) ⟦", "workers": r"platform ⟦|⟦workers?⟧['’]? representatives", "directory": r"(?:data service|public|business) ⟦", "securities": r"data ⟦|(?:government|public) ⟦",
 }, "nl": {
  "zorg": r"⟦zorg(?:en)?⟧ (?:te dragen|ervoor|dat|draagt|dragen|voor|er)|(?:draagt?|dragen|gedragen)\b.{0,60}⟦|(?:toezicht|hulp) ⟦|(?:grote|zekere|nodige|gepaste|redelijke|passende|aanhoudende|zij|lidstaten|die|commissie|en|er|autoriteiten|moeten|zij|aanbieders) ⟦zorgen⟧|⟦zorgen⟧",
  "derde": r"⟦derde⟧ (?:land|landen|deel|lid|alinea|streepje|zin|punt|keer|jaar|aanbieder\w*|partij\w*|kwartaal|maand|fase|kalender\w*|pijler)|(?:twee|een|tweede|van de) ⟦derde⟧ (?:van|deel)|tweede en ⟦|eerste, tweede", "model": r"(?:gemeenschappelijk\w*|standaard\w*|volgens het|taal|bedrijfs\w*|AI\W?) ⟦|⟦model(?:len)?⟧ (?:voor algemene|dat|van de AI)",
  "programma": r"(?:het|van het) ⟦programma⟧ (?:digitaal|horizon|voor|europa)|(?:kader|werk|steun)\W?⟦|⟦programma⟧ (?:Digitaal|Horizon)", "bestand": r"⟦bestand⟧ (?:tegen|zijn tegen|is tegen|te zijn)", "wet": r"", "norm": r"(?:technische|regulerings|geharmoniseerde|hoge|sociale|ethische|professionele|minimum|strenge\w*|hoogste|internationale) ⟦|⟦norm(?:en)?⟧ (?:inzake|voor gegevens)",
  "bewijs": r"⟦bewijs⟧ (?:van naleving|dat|te leveren|leveren|voor (?:de|het|een))|(?:wetenschappelijk|leveren|levert|als|elektronisch|voldoende|geen) ⟦", "risico": r"(?:systeem\w*|hoog|hoge) ⟦|⟦risico⟧ lopen", "test": r"", "dienst": r"(?:vertrouwens|aanbestedende|bevoegde|in|openbare|publieke|onderwijs) ⟦|⟦dienst⟧ (?:van de informatiemaatschappij|van algemeen|voor (?:elektronisch|gemeenschappelijk|de informatie|het beheer))", "groep": r"(?:samenwerkings|deskundigen|kwetsbare|specifieke|bepaalde|maatschappelijke|europese|leeftijds|sociale) ⟦|⟦groep(?:en)?⟧ (?:van (?:personen|deskundigen|consumenten|gebruikers|natuurlijke)|voor|personen|natuurlijke)",
  "product": r"(?:genees|financiële|cryptografische|landbouw|verbonden|samengesteld) ⟦|diensten (?:en|of) ⟦|⟦product(?:en)?⟧ (?:en|of) diensten", "procedure": r"(?:onderzoeks|raadplegings|gerechtelijke|raadgevende|buitengerechtelijke|wetgevings|strafrechtelijke|administratieve|interne) ⟦|⟦procedures?⟧ (?:van artikel|bedoeld in artikel|voor (?:de|het) (?:conformiteits|beoord|sluit))|volgens de ⟦|overeenkomstig de ⟦",
  "toegang": r"⟦toegang⟧ (?:tot (?!netwerk|faciliteit|elektronischecomm|bijbehor|fysieke|kabelgoot)|krijg|heb|heeft|verkr)|(?:onbevoegde|vrije|openbare|gelijkwaardige|gemakkelijke) ⟦", "prijs": r"(?:kost|redelijke|consumenten|maximum) ⟦|⟦prijs⟧ (?:per|van)", "handtekening": r"(?:elektronische|gekwalificeerde|geavanceerde|digitale) ⟦", "melding": r"⟦meldingen?⟧ (?:van (?:een )?(?:inbreuk|incident)|aan)", "kamer": r"", "concern": r"", "overstappen": r"⟦overstappen⟧ (?:op|naar) (?:een )?(?:andere )?(?:vervo|elektr)",
  "gegevens": r"⟦gegevens⟧ (?:betreffende|over de (?!grens))|(?:persoonlijke|biometrische|genetische|statistische|onder) ⟦|bescherming van (?:de )?⟦", "vertegenwoordiger": r"(?:wettelijke|permanente|hoge|gezamenlijke) ⟦|⟦vertegenwoordigers?⟧ van (?:de )?(?:lidstaten|lidstaat|Commissie|consumenten|werknemers|toezicht|bevoegde|maatschappelijk|nationale|betrokkenen)", "ontvanger": r"⟦ontvangers?⟧ van (?:de |een )?(?:dienst|steun|digitale|financi)", "effecten": r"(?:nadelige|negatieve|positieve|schadelijke|grensoverschrijdende|de|mogelijke|gevolgen en) ⟦effecten⟧ (?:van|op|hebben|voor)",
  "component": r"(?:veiligheids|software|hardware|belangrijke|essentiële) ⟦", "incident": r"(?:ernstig\w*|significant\w*|grootschalig\w*|groot|beveiligings) ⟦", "onderneming": r"(?:kleine|middelgrote|media|midden|partner|verbonden) ⟦|kleine en middelgrote ⟦", "vestiging": r"vrijheid van ⟦|recht van ⟦|\bde ⟦vestiging⟧ van (?:een|de)", "toestemming": r"⟦toestemming⟧ van (?:de|het) (?:lidstaat|commissie|bevoegde|toezicht|rechter|autoriteit)|(?:voorafgaande|ouderlijke|schriftelijke) ⟦",
  "operator": r"", "document": r"(?:reis|identiteits|elektronisch|technische|bewijs) ⟦", "omzet": r"⟦omzet⟧ (?:in|om) ", "commissaris": r"(?:europees|europese) ⟦|⟦commissaris⟧ (?:voor|van de commissie)", "validering": r"(?:training|testen) en ⟦", "betrokkene": r"", "splitsing": r"", "contanten": r"", "oproep": r"⟦oproep(?:en)?⟧ (?:tot (?!stand)|voor|aan)", "rechtspersoon": r"(?:publiekrechtelijke|privaatrechtelijke|buitenlandse) ⟦|natuurlijke personen? (?:of|en) ⟦", "entiteit": r"(?:juridische|belangrijke|essentiële|kritieke|financiële|openbare|overheids|publieke) ⟦", "oprichting": r"⟦oprichting⟧ van (?!de vennootschap|een vennootschap|vennootschap|kapitaal)",
 }}

# gelezen in de zinnen zelf: hier heeft het woord een andere betekenis dan de definitie van juist die wet; "*" is elke wet
W = r"⟦[^⟧]*⟧"
ELDERS_BEDOELD = {"en": {
  ("*", "attribute"): rf"\badditional {W}|encoding of this {W}|a date in {W}|{W} as stored|{W} \w+_\w+",
  ("*", "risk"): rf"\brun\w* the {W}|{W} of (?!harm\b|the actual)|{W} (?:to implementation|and quality management)",
  ("ehds", "risk"): rf"(?:costs and|advantages,|\bcertain) {W}|{W} (?:for national|referred to in (?:paragraph 2|Article 68))",
  ("nis2", "representative"): rf"(?:Parliament and|composed of|cooperation of their) {W}", ("gdpr", "representative"): rf"(?:data subjects or their|respective|Commission shall designate a|experts and) {W}",
  ("chips-act", "coordinator"): rf"{W},? (?:who|serving)", ("2017-1132", "template"): rf"{W} for the digital", ("dma", "control"): W, ("dma", "consent"): rf"publishers do not provide their {W}|{W} of the (?:publisher|advertiser)",
  ("amlr", "establishment"): rf"{W}, residence", ("amlr", "funds"): rf"{W} under management", ("eidas", "product"): rf"surveillance of {W}", ("reg", "product"): rf"surveillance of {W}",
  ("free-flow-regulation", "processing"): rf"regard to the {W}", ("eaa", "service"): rf"{W} and works", ("eaa", "product"): rf"supplies \({W}",
  ("*", "terms and conditions"): rf"{W} for (?:the )?(?:imposi|application|adopt|grant|transfer)\w*", ("*", "validation"): rf"{W} of the (?:qualified )?status|for {W} and verification", ("dora", "vulnerability"): rf"(?:systemic|localised) {W}", ("*", "vulnerability"): rf"{W} of (?:\w+ ){{0,3}}(?:societ|econom|people|persons|children|consumers)|systemic {W}",
  ("ai-act", "provider"): rf"{W} of (?!(?:[\w-]+[\s-]+){{0,5}}(?:AI|systems?|models?)\b)|{W} of (?:a|the) products?\b", ("chips-act", "chip"): rf"{W} and system", ("chips-act", "front-end"): rf"{W} or back-end production", ("chips-act", "back-end"): rf"{W} production",
  ("sdg", "procedure"): rf"\brules and {W}|{W} or measures", ("free-flow-regulation", "data"): rf"types of {W}", ("ttpa", "service"): rf"{W} on offer", ("csa", "standard"): rf"{W} used by",
  ("eecc", "user"): rf"(?:new|existing|prospective|other|allowing|undertakings or) {W}|{W} to rely on a wider|information about {W}|spectrum", ("data-act", "user"): rf"(?:multiple|providers and|formats to which the) {W}|{W} (?:of those services|and providers)|{W}, consumers and",
  ("open-data-directive", "document"): rf"(?:\baccess to|receive all) {W}", ("dora", "group"): rf"(?:individuals|entities) and {W}", ("gdpr", "third party"): rf"(?:representatives of|vis-à-vis) {W}",
 }, "nl": {
  ("*", "attribuut"): rf"\baanvullende {W}|codering van {W}|een datum in {W}|waarde van (?:het|een) {W}|{W} (?:\w+_\w+|nationaliteit|organisatie)|{W} [„“]\w+_",
  ("*", "risico"): rf"\blopen het {W}|\bop (?:de )?{W} (?:gebaseerd|afgestemd)|{W} (?:van|dat|op (?!schade|feitelijke)|te \w+ dat|voor de uitvoering)\b",
  ("ehds", "risico"): rf"(?:kosten en|voordelen,|om bepaalde|lid 2,? bedoelde) {W}|{W} voor de nationale",
  ("nis2", "vertegenwoordiger"): rf"(?:Parlement en|bestaat uit(?: de)?|\bdat hun) {W}", ("gdpr", "vertegenwoordiger"): rf"(?:betrokkenen of hun|respectieve|Commissie wijst een|deskundigen en) {W}",
  ("chips-act", "coördinator"): rf"{W} (?:zou|benoemen)", ("2017-1132", "model"): rf"{W} voor de digitale", ("dma", "zeggenschap"): W, ("dma", "toestemming"): rf"uitgevers geen {W}|{W} van de (?:uitgever|adverteerder)",
  ("amlr", "vestiging"): rf"{W} (?:of woonst|weigeren)", ("amlr", "geldmiddelen"): rf"{W} onder hun beheer", ("eidas", "product"): rf"(?:toezicht op|beoordeling van) {W}", ("reg", "product"): rf"(?:toezicht op|beoordeling van) {W}",
  ("eecc", "gebruiker"): rf"(?:nieuwe|bestaande|potentiële|andere|aanbieders of|ondernemingen of|radiospectrumblokken aan) {W}", ("free-flow-regulation", "verwerking"): rf"verband met de {W}", ("eaa", "dienst"): rf"{W} en werken|{W} op basis van|{W} voor personenvervoer|{W} die openstaan", ("eaa", "product"): rf"leveringen \({W}",
  ("data-act", "gebruiker"): rf"(?:meerdere|aanbieders en) {W}|{W} (?:van die diensten|en aanbieders|kunnen worden geëxporteerd)",
  ("*", "algemene voorwaarden"): rf"{W} voor (?:het|de) \w+", ("*", "validering"): rf"{W} (?:mogelijk maken )?van de (?:gekwalificeerde )?status|voor {W} en verificatie", ("dora", "kwetsbaarheid"): rf"(?:systemische|gelokaliseerde|plaatselijke|lokale) {W}", ("*", "kwetsbaarheid"): rf"{W} van (?:[\w-]+ ){{0,4}}(?:samenleving|econom|mensen|personen|kinderen|consumenten)|systemische {W}",
  ("ai-act", "aanbieder"): rf"{W} van (?!(?:[\w-]+[\s-]+){{0,6}}(?:AI|\w*syste\w+|\w*modell?\w*)\b)|{W} van (?:een|het) product", ("chips-act", "front-end"): W, ("chips-act", "back-end"): W, ("chips-act", "chip"): rf"systemen op {W}", ("cra", "software"): rf"met inbegrip van {W}, waarin",
  ("sdg", "procedure"): rf"regels(?: en|,) {W}|{W} of maatregelen", ("ttpa", "dienst"): rf"{W} op aanvraag", ("nis2", "norm"): rf"{W} (?:voor|die zijn)",
  ("open-data-directive", "document"): rf"(?:\btoegang tot|Raad alle) {W}", ("dora", "groep"): rf"(?:individuen|entiteiten) en {W}|\bdat deze {W}", ("gdpr", "derde"): rf"(?:vertegenwoordigers van|tegenover) {W}", ("*", "de kamer"): rf"\bWet op {W}",
 }}

# alledaagse woorden die alleen in een vaste omgeving zeker het begrip van die wet zijn; staat die omgeving er niet, dan is het onzeker. "om" is de zin
# met ⟦ ⟧ om het woord
EID = {"en": r"wallet|electronic identification means|trust services?\b(?! provider\b.{0,80}URI)|attestation|identity matching|onboarding|person identification data|at the request of the ⟦|under the (?:sole )?control of the ⟦|authenticat",
       "nl": r"portemonnee|elektronische\w* identificatiemiddel|vertrouwensdienst|attestering|identiteitsmatching|onboarding|persoonsidentificatiegegevens|op verzoek van de ⟦|onder de (?:uitsluitende )?controle van de ⟦|authenti"}
NIET_EID = {"en": r"websites?\b|private key|URI\b|Uniform Resource|market operators|polic(?:y|ies)/rules|description about how|notices|cryptographic device:|browser|business partner|confidence and convenience", "nl": r"websites?\b|webbrowser|privésleutel|URI\b|marktdeelnemers|beleidslijnen/regels|beschrijving vinden|mededelingen|zakenpartner|vertrouwen en gemak"}
SCHADE = {"en": r"health|safety|fundamental rights|\bharm|injur|adverse", "nl": r"gezondheid|veiligheid|grondrechten|schade|\bletsel|nadelig"}
ALLEEN = {"en": {
  ("ai-act", "risk"): (SCHADE["en"], rf"present(?:s|ed|ing)? (?:a|such|the|certain|any|no|specific|serious)? ?(?:\w+ )?{W}|{W} involved|Article (?:79|82)\b|\bpos(?:e|es|ing|ed) (?:\w+ ){{0,3}}{W}|{W} (?:referred|concerned|other than)"),
  ("ehds", "risk"): (r"health|safety|patient", r"$^"), ("nis2", "risk"): (rf"incidents? and {W}|incidents? or {W}|exposure to {W}", r"$^"), ("cyber-solidarity-act", "risk"): (r"$^", r"$^"),
  ("eidas", "user"): (EID["en"], NIET_EID["en"]), ("reg", "user"): (EID["en"], NIET_EID["en"]), ("eudpr", "user"): (r"$^", r"$^"),
  ("eidas", "product"): (rf"{W} and trust services|trust services and {W}|(?:trustworthy )?systems and {W}", r"$^"), ("reg", "product"): (rf"{W} and trust services|trust services and {W}|(?:trustworthy )?systems and {W}", r"$^"),
 }, "nl": {
  ("ai-act", "risico"): (SCHADE["nl"], rf"{W}(?: (?:voor|op) [^.;]{{0,90}})? (?:vormt|vormen|inhoudt|inhouden|opleveren|oplevert|met zich)|artikel(?:en)? (?:79|82)\b|{W} (?:als )?bedoeld|andere {W}|{W} te beoordelen"),
  ("ehds", "risico"): (r"gezondheid|veiligheid|patiënt", r"$^"), ("nis2", "risico"): (rf"incidenten en {W}|incidenten of {W}|blootstelling aan {W}", r"$^"), ("cyber-solidarity-act", "risico"): (r"$^", r"$^"),
  ("eidas", "gebruiker"): (EID["nl"], NIET_EID["nl"]), ("reg", "gebruiker"): (EID["nl"], NIET_EID["nl"]), ("eudpr", "gebruiker"): (r"$^", r"$^"),
  ("eidas", "product"): (rf"{W} en vertrouwensdiensten|vertrouwensdiensten en {W}|systemen en {W}", r"$^"), ("reg", "product"): (rf"{W} en vertrouwensdiensten|vertrouwensdiensten en {W}|systemen en {W}", r"$^"),
 }}
# begrippen over een product op de markt: de AI-verordening en de verordening cyberweerbaarheid geven er een eigen betekenis aan, maar noemen ook de
# beoordeling en verkoop van medische hulpmiddelen, machines, luchtvaartuigen en andere producten onder eigen regels. Zeker is het woord alleen
# als de zin zelf het AI-systeem of AI-model (of het product met digitale elementen) noemt, en niet zegt dat het om iets anders gaat.
PRODUCTBEGRIP = {"en": {"conformity assessment", "placing on the market", "putting into service", "making available on the market", "manufacturer", "provider", "downstream provider", "importer", "distributor", "withdrawal", "recall"},
                 "nl": {"conformiteitsbeoordeling", "in de handel brengen", "in gebruik stellen", "op de markt aanbieden", "fabrikant", "aanbieder", "aanbieder verder in de ai-waardeketen", "importeur", "distributeur", "uit de handel nemen", "terugroepen"}}
EIGEN_PRODUCT = {"ai-act": re.compile(r"\bAI[- ](?:systems?|models?|systeem|systemen|model|modellen)\b"), "cra": re.compile(r"\bproducts? with digital elements|\bproduct(?:en)? met digitale elementen", re.I)}
# patronen op de zin met ⟦ ⟧ om het woord: een ander product, een beoordeling of verkoop onder andere wetgeving, en alleen bij AI: "dat product"
SECTOR = re.compile(rf"medical devices?|medische hulpmiddelen|{W} (?:of|van) (?:products? (?:or|falling|covered)|producten (?:of|die (?:binnen|onder))|medi|machin|aircraft|luchtvaart|vehicle|voertuig)", re.I)
ANDERE_REGELS = {
  "en": re.compile(rf"governance, {W}|\bMRAs?\b|mutual recognition|{W}[^.;,]{{0,40}} in (?:that|those) |{W} (?:based|as required|pursuant)[^.;]{{0,80}}\b(?:that|those) (?:Regulation|law|legal)|\bthat {W}|\bin a (?:broad|wide)\w* sense|{W}[^.;]{{0,30}}\baircraft", re.I),
  "nl": re.compile(rf"governance, {W}|wederzijdse erkenning|{W}[^.;,]{{0,40}} (?:waarin bij |in )(?:die|dat) |in die [^.;]{{0,80}}{W}|{W}[^.;]{{0,80}}\b(?:die|dat) (?:verordening|wetgeving|rechtshandeling)|\b(?:van|behoeve van) die {W}|in (?:ruime|brede) zin|productveiligheid|monitoring na het {W}|\beisen (?:inzake|betreffende|voor) {W}", re.I)}
DAT_PRODUCT = {
  "en": re.compile(rf"\bproducts? (?:that )?(?:includes?|incorporat\w+|embed\w+)\b|product,? (?:is |that is |which is )?(?:required to undergo|requires)|{W}[^.;]{{0,60}}\b(?:of|when) (?:that|the|one) products?\b", re.I),
  "nl": re.compile(rf"\bproduct(?:en)? (?:waarin|een AI-systeem)|dat product een {W}|{W}[^.;]{{0,60}}\b(?:van|wanneer) (?:dat|het|één) product\b", re.I)}

# een toezichthouder van de AVG is niet de toezichthouder van een andere wet
AVG = {"en": r"Regulation \(EU\) 2016/679|data subject|data protection|Regulation \(EU\) 2018/1725", "nl": r"Verordening \(EU\) 2016/679|betrokkene|gegevensbescherming|Verordening \(EU\) 2018/1725"}

ACT = {"en": r"(?:Regulations?|Directives?|Decisions?|Framework Decision|Recommendation|Convention|Treaty|Charter|TFEU|TEU|Protocol)", "nl": r"(?:[Vv]erordening(?:en)?|[Rr]ichtlijn(?:en)?|[Bb]esluit(?:en)?|[Kk]aderbesluit|[Aa]anbeveling|Verdrag|Handvest|VWEU|VEU|Protocol)"}
GENUMMERD = {t: re.compile(rf"\b(?:[Uu]itvoerings|[Gg]edelegeerde |[Kk]ader)?{a}\s(?:\([A-Z][A-Za-z, ]*\)\s*)?(?:No\.?\s|nr\.\s)?\d+/\d+(?:/[A-Z]+)?") for t, a in ACT.items()}
ANDERE = {"en": re.compile(rf"{GENUMMERD['en'].pattern}|\b(?:that|those|the same|the said) (?:\w+ )?{ACT['en']}\b|\b(?:TFEU|TEU|Treat(?:y|ies)|Charter|Convention)\b|\bnational (?:law|legislation)\b|\bMember State(?:s|'s|’s|s’)? law\b|\bUnion (?:law|legislation)\b"),
          "nl": re.compile(rf"{GENUMMERD['nl'].pattern}|\b(?:die|dat|dezelfde) (?:uitvoerings)?(?:verordening|richtlijn|besluit)\b|\b(?:VWEU|VEU|Verdrag(?:en)?|Handvest)\b|\bnationa(?:al|le) (?:recht|wetgeving)\b|\blidstatelijk\w* recht\b|\bUnierecht\b")}
DEZE_WET = {"en": re.compile(r"\bthis (?:\w+ )?(?:Regulation|Directive|Decision|Article|Chapter|Section|paragraph|Annex)\b"), "nl": re.compile(r"\b(?:deze|dit|de onderhavige) (?:uitvoerings)?(?:verordening|richtlijn|besluit|artikel|hoofdstuk|afdeling|lid|bijlage)\b", re.I)}
WIJST_WEG = {"en": re.compile(r"^,? ?(?:(?:as|which is|that is|who is|within the meaning) )?(?:defined|within the meaning|in the meaning|in the sense|referred to|designated|established|appointed|laid down|identified|set up|set out|under|pursuant to|regulated)(?: (?:in|by|under|of|pursuant to|in accordance with|for the purposes of))? "),
             "nl": re.compile(r"^,? ?(?:(?:als|zoals|die is|dat is|die zijn) )?(?:gedefinieerd|in de zin|bedoeld|aangewezen|opgericht|ingesteld|omschreven|vastgesteld|genoemd|uit hoofde|krachtens|op grond|geregeld|onder(?! (?:meer|andere|leiding|toezicht)\b))(?: (?:in|bij|van|krachtens|op grond van|uit hoofde van|overeenkomstig))? ")}
# de zin zegt zelf dat het woord hier iets anders is dan de definitie, of geeft er een andere omschrijving van: "nationally defined trust services of
# other types than those defined under Article 3(16)", "in a broad sense", "waarin een attribuut wordt beschreven als ..."
UITGESLOTEN = {"en": re.compile(r"\b(?:nationally|otherwise|differently) defined (?:[\w-]+ ){0,2}⟦|⟧[^.;:]{0,60}?\bthan (?:those|the ones|that|as) defined\b|⟧ in (?:a|the) (?:broad|wide|narrow|strict|general|usual)\w* (?:sense|meaning)|⟧ (?:is|are|was|were) (?:\w+ )?(?:described|defined|understood) as\b|\bminimum data set\b[^.;]{0,160}⟦attributes?⟧|\bcertificates?\b[^.;]{0,60}additional specific ⟦attributes?⟧|\b(?:commonly|generally|widely|usually) \w+ (?:concept|notion|definition|meaning|sense)s? of (?:an? |the )?⟦|\b(?:broader|wider|narrower|stricter) (?:[\w-]+ ){0,3}(?:concept|notion|definition)s? of ⟦", re.I),
               "nl": re.compile(r"\b(?:nationaal|anders) gedefinieerde? (?:[\w-]+ ){0,2}⟦|⟧[^.;:]{0,60}?\bdan (?:die|deze|dat|dewelke)\b[^.;:]{0,20}\b(?:gedefinieerd|vastgesteld|omschreven) in artikel 3\b|⟧ in (?:de |een )?(?:ruime|brede|enge|strikte|algemene|gebruikelijke)\w* (?:zin|betekenis)|⟧ (?:is|zijn|wordt|worden) (?:\w+ )?(?:beschreven|gedefinieerd|omschreven|opgevat) als\b|\bminimale (?:gegevens|pakket)\w*[^.;]{0,160}⟦attribu(?:ut|ten)⟧|\bcertificaten\b[^.;]{0,80}aanvullende specifieke ⟦attribu(?:ut|ten)⟧|\balgemeen \w+ (?:begrip|concept|definitie|betekenis) (?:van )?(?:een |de |het )?⟦|\b(?:ruimere|bredere|engere|striktere) (?:begrip|concept|definitie|opvatting)[^.;]{0,20} van ⟦", re.I)}
# een instantie of instelling die door of volgens een andere wet bestaat, is aangemeld of is vrijgesteld
INSTANTIE = re.compile(r"authorit(?:y|ies)|bod(?:y|ies)|institution|provider|undertaking|supervisor|organisation|entit(?:y|ies)|agenc|autoriteit|instantie|instelling|orga(?:an|nen)|toezichthouder|aanbieder|verlener|onderneming|organisatie|licha(?:am|men)", re.I)
STAAT_DAAR = {
  "en": [re.compile(r"^(?: \([^)]*\))?(?: (?:and|or) (?!for |with |the |an? )(?:[\w-]+ ){1,5}?| |, )(?:(?:which|that|who) )?(?:(?:is|are|was|were|has|have|been|already|duly) )*(?:established|notified|designated|appointed|competent|authorised|licensed|exempt|exempted|accredited|recognised|set up)\b(?:(?: to| as) [^.;:]{1,90}?)? (?:under|pursuant to|in accordance with) (?P<r>[^.;:]{1,130})")],
  "nl": [re.compile(r"^(?: \([^)]*\))?(?: (?:en|of) (?!voor |met |de |het |een )(?:[\w-]+ ){1,5}?| |, )(?:die|dat) (?:(?:reeds|al|is|zijn|wordt|worden) )*(?:opgericht|ingesteld|aangemeld|aangewezen|bevoegd|erkend|geaccrediteerd|vrijgesteld|benoemd) (?:(?:is|zijn|wordt|worden) )?(?:krachtens|uit hoofde van|overeenkomstig|op grond van|ingevolge|volgens|bij) (?P<r>(?:[^.;:]|(?<=nr)\.){1,200})"),
         re.compile(r"^(?: \([^)]*\))?(?: (?:en|of) (?!voor |met |de |het |een )(?:[\w-]+ ){1,5}?| |, )(?:die|dat) (?:(?:reeds|al) )*(?:krachtens|(?:uit )?hoofde van|overeenkomstig|op grond van|ingevolge|volgens) (?P<r>(?:(?! (?:als|wensen|kunnen|moeten|mogen|dienen) )[^.;:]|(?<=nr)\.){1,260}?) (?:(?:reeds|is|zijn|wordt|worden) )*(?:opgericht|ingesteld|aangemeld|aangewezen|bevoegd|erkend|geaccrediteerd|vrijgesteld|benoemd)\b")]}
SECTORWET = re.compile(r"harmonisation legislation|harmonisatiewetgeving")
# een zin die zegt wat het Verdrag of het Handvest regelt: "Under Article 169 TFEU, the Union is to contribute to the protection of consumers"
_V = {"en": r"Articles? \d+(?:\(\d+\))? (?:TFEU|TEU|of the (?:Treaty|Charter)\b[^.;,]{0,60}?)", "nl": r"[Aa]rtikel \d+(?:, lid \d+,?)? (?:VWEU|VEU|van het (?:Verdrag|Handvest)\b[^.;,]{0,60}?)"}
VERDRAGSREGEL = {"en": re.compile(rf"^(?:\(?\d+[.)] ?)?(?:Under|Pursuant to|According to|In accordance with) {_V['en']},|{_V['en']} (?:mandates|provides|requires|guarantees|lays|stipulates|states|recognises|obliges|entitles) "),
                 "nl": re.compile(rf"^(?:\(?\d+[.)] ?)?(?:Krachtens|Volgens|Op grond van|Uit hoofde van|Overeenkomstig|Ingevolge) {_V['nl']} |{_V['nl']} (?:machtigt|bepaalt|waarborgt|garandeert|vereist|verplicht|erkent|legt|voorziet|geeft|draagt|schrijft) ")}
AANBESTEDING = re.compile(r"\bprocurement|\bpublic contracts|\bcontracting (?:authorit|entit)|aanbested|overheidsopdracht", re.I)

# Plaatsen waar de tester een onjuiste markering vond: hier hoort dit begrip in dit lid geen stippellijn te hebben. "tekst" is het zinsdeel om het woord;
# staat dat niet meer in de wet, dan is het geval vervallen (LET OP).
VAST = json.load(open(os.path.join(HIER, "test_definities_vast.json"), encoding="utf-8"))
# "Verordening (EU) 2016/679 van het Europees Parlement en de Raad van 27 april 2016 betreffende ...", ook zonder instelling of datum
# "paragraph 1", "point (c) of Article 6(1)": een plaats in deze wet, tenzij er direct een andere handeling op volgt
INTERN = {"en": re.compile(r"(?:(?:points?|(?:sub)?paragraphs?|Articles?|Annex(?:es)?|Chapters?|Sections?|first|second|third|to|and|or|of|the|this|thereof|\(?[\dIVX]{1,4}[a-z]?\)?(?:\([\da-z]+\))*|\([a-z]{1,4}\))[ ,]+)+"),
          "nl": re.compile(r"(?:(?:punt(?:en)?|lid|leden|alinea|artikel(?:en)?|bijlagen?|hoofdstuk|afdeling|onder|eerste|tweede|derde|en|of|van|tot|met|het|de|\(?[\dIVX]{1,4}(?:[a-z]| bis| ter)?\)?|[a-z]{1,2}\))[ ,]+)+")}
TITEL = {"en": re.compile(rf"(?:{GENUMMERD['en'].pattern}|{ACT['en']} \(EU \d+/\d+)(?:\s*\([^()]*\)|\s*\bof (?:the )?(?:European Parliament|Council|Commission|European Central Bank)|\s*\band (?:of )?(?:the )?(?:Council|Commission)|\s*\bof \d{{1,2}} [A-Z][a-z]+ \d{{4}}|\s*,)*\s+(?:on|laying down|amending|concerning|establishing|implementing|supplementing|with regard to|as regards|regarding|repealing|relating to|setting up|providing for)\b(?=[^.;:]*$)"),
         "nl": re.compile(rf"(?:{GENUMMERD['nl'].pattern}|{ACT['nl']} \(EU \d+/\d+)(?:\s*\([^()]*\)|\s*\bvan (?:het Europees Parlement|de Raad|de Commissie|de Europese Centrale Bank)|\s*\ben (?:van )?(?:de Raad|de Commissie)|\s*\bvan \d{{1,2}} [a-z]+ \d{{4}}|\s*,)*\s+(?:betreffende|inzake|tot (?:wijziging|vaststelling|aanvulling|intrekking|instelling|oprichting|uitvoering)|met betrekking tot|houdende|wat betreft|over)\b(?=[^.;:]*$)")}

# de titel van een norm, een mededeling, een verklaring, een verdrag of een programma, of de naam van een orgaan: "ETSI EN 319 421 — Electronic
# Signatures ...", "Council Conclusions of 2 December 2020 on the ...", "de Europese Raad voor halfgeleiders". Het woord staat achter de treffer.
GEENZIN = {"en": r"\b(?:shall|should|must|may|is|are|was|were|has|have|applies|apply|lays|sets|requires?|aims?|provides?|stated|noted|stressed|called|recognised)\b",
           "nl": r"\b(?:moet|moeten|dient|dienen|is|zijn|geldt|gelden|wordt|worden|werd|werden|bevat|heeft|hebben|kan|kunnen|mag|mogen|stelt|voorziet|zal|zullen)\b"}
NORM = re.compile(r"\b(?:ETSI|ISO|IEC|CEN|CENELEC|EN|ITU-T|IETF|RFC|NIST|FIPS|W3C)\b(?:[ /-]+(?:ETSI|ISO|IEC|IEEE|CEN|CENELEC|EN|TS|TR|ES|SR|GR|GS|PAS|SP))*[ -]+(?:[A-Z]{1,3}[ .-]?)?\d(?:[\d./]|[ -]+\d)*(?::\d{4}(?:/\w+)?)?(?:,? [Vv]\.? ?\d[\d.]*)?(?:,? ?\(\d{4}(?:-\d{2})?\))?(?P<rest>.*)$", re.S)
NORMBEGIN = re.compile(r"\b(?:ETSI|ISO|IEC|CEN|CENELEC|EN|ITU-T|IETF|RFC|NIST|FIPS|W3C)\b(?=[ /-][^a-z]{0,24}\d)")
NORMTITEL = re.compile(r"\s*(?:[—–;:“\"]|- |\.\s+(?=[A-Z])|,\s*(?=[“\"‘A-Z]))")     # na het nummer een leesteken en dan de titel; "ISO/IEC 18013-5-RESP-02: The provider shall" is een eis
WERKW = re.compile(r"\b(?:shall|should|must|may|can|is|are|was|were|has|have|do|does|applies|apply|moet|moeten|dient|dienen|zijn|wordt|worden|kan|kunnen|mag|mogen|heeft|hebben|neemt|nemen|maakt|maken|gaat|gaan|staan|staat|voert|voldoet|ondersteunen|ondersteunt|verleent|verstrekt)\b")
DATUM = {"en": r"of \d{1,2} [A-Z][a-z]+ \d{4}", "nl": r"van \d{1,2} [a-z]+ \d{4}"}
DOCUMENT = {
  "en": re.compile(r"\b(?:Conclusions|Communications?|Declarations?|Conventions?|Treaty|Agreement|Protocol|Recommendations?|Resolution|Report|Strategy|Guidelines|Charter|Covenant|Memorandum|Toolbox|White Paper|Action Plan|Work Programme|Programme)\b"
                   r"(?:\s*\([^()]*\)|,? No\.? \d+|\s+(?:of|by|from) (?:the )?(?:European )?(?:Council|Commission|Parliament|Union|United Nations)|\s+and (?:of )?the (?:Council|Commission)|,?\s+" + DATUM["en"] + r"|,)*\s+(?:on|for|concerning|regarding|relating to|entitled|towards)\b"),
  "nl": re.compile(r"(?:\b(?:[Mm]ededeling|[Cc]onclusies|[Vv]erklaring|[Oo]vereenkomst|[Pp]rotocol|[Aa]anbeveling|[Rr]esolutie|[Vv]erslag|[Ss]trategie|[Rr]ichtsnoeren|[Aa]ctieplan|[Ww]itboek|[Hh]andvest)\b"
                   r"(?:\s*\([^()]*\)|\s+van (?:de|het) (?:Europese )?(?:Raad|Commissie|Europees Parlement|Unie))*(?:,? nr\. ?\d+|,?\s+" + DATUM["nl"] + r"| \d{4}/\d+)|\b(?:[A-Z][\w-]*-)?[Vv]erdrag\b(?: van [A-Z]\w+)?|\bEU-strategie\b|\bprogramma [A-Z„“]\S*)(?:\s*\([^()]*\)|\s+van (?:de|het) (?:Raad|Commissie|Unie)|,)*\s+(?:betreffende|inzake|over|voor|tot|met betrekking tot|getiteld|op het gebied van)\b")}
ORGAAN = {
  "en": re.compile(r"\b(?:Board|Committee|Agency|Authority|Centre|Office|Group|Forum|Council|Network|Undertaking|Fund|Initiative|Platform|Institute|Supervisor)\s+for\s+(?:the )?(?:(?!and\b|or\b)[\w-]+ ){0,2}$"),
  "nl": re.compile(r"\b(?:Raad|Comité|Agentschap|Autoriteit|Bureau|Centrum|\w*[Kk]enniscentrum|\w*competentiecentrum|agentschap|Groep|Netwerk|Toezichthouder|Onderneming|Fonds|Instituut|Forum|Platform|Initiatief|Coalitie)(?: van de (?:Europese )?(?:Unie|EU))?\s+(?:voor|inzake|op het gebied van)\s+(?:de |het )?(?:(?!en\b|of\b|als\b)[\w-]+ ){0,2}$")}
# hetzelfde zonder hoofdletter, met een lange naam of voor een netwerk of beoordeling: "de groep voor de bescherming van personen in verband met de
# verwerking van persoonsgegevens", "a European network of competence centres in semiconductors", "the EU coordinated risk assessment of the ..."
LANGE_NAAM = {
  "en": re.compile(r"\b(?:(?:Group|[Gg]roup of [\w-]+ (?:authorities|regulators|bodies)|[Ww]orking [Pp]arty|[Ww]orking [Gg]roup) for|[Cc]ommittee (?:for|on)(?! the purpose)|[Nn]etworks? of (?:[\w-]+ ){0,2}(?:centres|authorities|bodies|hubs|agencies|teams) (?:in|for|on|of)|[Cc]oordinated (?:[\w-]+ )?risk assessment of the|(?:Policy|Security)(?: and [\w-]+)? [Rr]equirements for)\s"),
  "nl": re.compile(r"\b(?:(?:[Gg]roep|[Ww]erkgroep|[Cc]omité)(?: van [\w-]+ (?:instanties|autoriteiten|organen|toezichthouders))? (?:voor|inzake|op het gebied van)|[Nn]etwerk van (?:[\w-]+ ){0,2}[\w-]*(?:centra|autoriteiten|organen|hubs|instanties|teams) (?:in|voor|op het gebied van|inzake)|[Gg]ecoördineerde (?:[\w-]+ )?(?:EU-)?[\w-]*risicobeoordeling van|Beleids- en beveiligingseisen voor)\s")}
NAAM_UIT = {"en": r"[.;:()‘“”]|, (?!system|and\b)|\b(?:which|that|who|to|a|an|as|established|set up|in accordance|under|pursuant|with)\b", "nl": r"[.;:()„“”]|, (?!systeem|en\b)|\b(?:die|dat|een|ingesteld|opgericht|zoals|als|overeenkomstig|krachtens|om|onder|te)\b"}
def naam_van_iets(t, b, e, taal):
    """Staat het woord in de naam of titel van een norm, een document of een orgaan?"""
    voor, na = t[:b], t[e:]
    if re.match(r"\s+(?:and|en) (?:\w+ )?(?:trust )?(?:\w*[Ii]nfrastructu\w+)(?:\s*\(ESI\))?", na):
        return "de titel van een ETSI-norm"
    m = None
    for m in NORMBEGIN.finditer(voor):
        pass
    m = m and NORM.match(voor, m.start())
    if m and NORMTITEL.match(m.group("rest")) and not WERKW.search(m.group("rest")) and "\n" not in m.group("rest"):
        return "de titel van een norm"
    m = None
    for m in DOCUMENT[taal].finditer(voor):
        pass
    if m and not re.search(GEENZIN[taal] + r"|[;:,\n]|\.\s", voor[m.end():]):
        return "de titel van een document"
    if ORGAAN[taal].search(voor) and not re.search(GEENZIN[taal], ORGAAN[taal].search(voor).group(0)):
        return "de naam van een orgaan"
    for m in LANGE_NAAM[taal].finditer(voor):
        if not re.search(GEENZIN[taal] + "|" + NAAM_UIT[taal], voor[m.end():]):
            return "de naam van een orgaan, een netwerk of een document"
    return None

# een artikel dat een andere wet wijzigt: alles daarin is nieuwe tekst voor die wet, ook zonder aanhalingstekens
WIJZIGT = {"en": re.compile(rf"^\s*(?:\(?\w{{1,4}}[.)]\s*)?(?:Amendments? (?:of|to) (?:the )?.*?{GENUMMERD['en'].pattern}|(?:Annex(?:es)? .{{0,60}}|Article .{{0,60}}|The (?:Annex|Title) .{{0,60}})?{GENUMMERD['en'].pattern}[^.;]{{0,300}}?\b(?:is|are|shall be) (?:hereby )?amended\b|In (?:Article|Annex|the)\b[^.;:]{{0,160}}{GENUMMERD['en'].pattern}[^.;]{{0,300}}?\b(?:is|are) (?:hereby )?(?:added|inserted|replaced|amended|deleted)\b)"),
           "nl": re.compile(rf"^\s*(?:\(?\w{{1,4}}[.)]\s*)?(?:Wijziging(?:en)? (?:van|in|op) .*?{GENUMMERD['nl'].pattern}|(?:(?:De )?[Bb]ijlagen? .{{0,60}}|Artikel .{{0,60}})?{GENUMMERD['nl'].pattern}[^.;]{{0,300}}?\b(?:wordt|worden) (?:hierbij )?(?:als volgt |overeenkomstig [^.;]{{0,60}})?gewijzigd\b|(?:In|Aan) (?:artikel|bijlage|de|het)\b[^.;:]{{0,160}}{GENUMMERD['nl'].pattern}[^.;]{{0,300}}?\b(?:wordt|worden)\b[^.;]{{0,120}}\b(?:toegevoegd|ingevoegd|vervangen|gewijzigd|geschrapt)\b)")}

# een zin die zegt wat een andere wet regelt: de woorden zijn dan die van die wet
STAART = {"en": r"(?:\s*\([^()]*\)|\s+of (?:the )?(?:European Parliament|Council|Commission)|\s+and (?:of )?(?:the )?Council|\s+of \d{1,2} [A-Z][a-z]+ \d{4}|\s+and (?:Regulation|Directive|Decision) (?:\([A-Z, ]+\) )?(?:No )?[\d/]+(?:/[A-Z]+)?)*",
          "nl": r"(?:\s*\([^()]*\)|\s+van (?:het Europees Parlement|de Raad|de Commissie)|\s+en (?:van )?de Raad|\s+van \d{1,2} [a-z]+ \d{4}|\s+en (?:Verordening|Richtlijn|Besluit) (?:\([A-Z, ]+\) )?(?:nr\. )?[\d/]+(?:/[A-Z]+)?)*"}
REGELT = {"en": re.compile(rf"(?P<a>{GENUMMERD['en'].pattern}){STAART['en']}(?:,? (?:which|that))?(?: (?:also|already|therefore|currently|only|further|expressly|in particular))* (?:sets?|contains?|requires?|provides?|lays?|regulates?|establishe[sd]|covers?|defines?|harmonise[sd]|obliges?|stipulates?|states?|prohibits?|governs?|grants?|foresees?|introduce[sd]|created?s?|provided|required|laid|safeguards|ensures?|imposes?|applies|aims?|entitles?|describes?|specifies|allows?|offers?) "),
          "nl": re.compile(rf"(?P<a>{GENUMMERD['nl'].pattern}){STAART['nl']}(?:,? (?:die|dat|waarin|waarbij))?(?: (?:ook|reeds|al|daarom|thans|tevens|uitdrukkelijk))* (?:bevat|bevatten|stelt|stellen|voorziet|voorzien|regelt|verplicht|bepaalt|schrijft|legt|voert|verleent|garandeert|harmoniseert|vereist|geeft|verbiedt|vormt|beoogt|omvat|strekt|waarborgt|beschrijft|biedt|staat|heeft tot doel)\b")}
ONDER = {"en": re.compile(rf"^(?:Under|In) (?:Article \S+ of )?(?P<a>{GENUMMERD['en'].pattern}){STAART['en']},? "),
         "nl": re.compile(rf"^(?:In|Bij|Krachtens|Op grond van|Uit hoofde van) (?:artikel [^.;]{{1,20}} van )?(?P<a>{GENUMMERD['nl'].pattern}){STAART['nl']},? ")}
VERDRAG = {"en": re.compile(r"(?:^|\b(?:Under|According to|In) the )(?:The )?(?:UN CRPD|(?:United Nations |UN )?Convention on [^.;,]{3,90}?) (?:requires?|defines?|provides?|describes?|recogni\w+|lays|states?|includes?)\b"),
           "nl": re.compile(r"\b(?:Volgens|Bij|In|Krachtens) het (?:VN-VRPH|VN-[Vv]erdrag|Verdrag (?:van de Verenigde Naties )?inzake)|^(?:Het )?VN-VRPH (?:verplicht|bepaalt|omschrijft|vereist)")}
BETEKENT = {"en": re.compile(r"\b(?:should|shall) (?:be understood to )?mean\b"), "nl": re.compile(r"\b(?:moet|dient)\b[^.;]{0,250}\bverstaan\b|\bverstaan (?:moet )?worden\b")}
# vlak na het woord wordt een begrip van een andere wet aangehaald: "funds of their client as defined in point (25) of Article 4 of Directive ..."
NABIJ = {"en": re.compile(r"^(?:\s*\([^)]*\))?(?:\s+(?:of|from|and|or)\s+(?:[\w’'()‘-]+\s+){1,7}?|\s+)(?:as (?:defined|referred to) in|(?:with)?in the (?:meaning|sense) of|defined in) "),
         "nl": re.compile(r"^(?:\s*\([^)]*\))?(?:\s+(?:van|en|of)\s+(?:[\w’'()„”-]+\s+){1,7}?|\s+)(?:(?:als|zoals) (?:gedefinieerd|omschreven|bedoeld) in|in de zin van|gedefinieerd (?:in|volgens)) ")}
BWB_ELDERS = re.compile(r"^(?: [\w-]+){0,3} (?:op grond van|bedoeld in|als bedoeld in|ingevolge|krachtens) (?:de )?artikel(?:en)? [^.;]{1,40}? van (?:de|het) (?P<w>(?:Wet|Algemene|Burgerlijk|Wetboek|Sanctiewet|Kaderwet|Rijkswet)[^,.;]{0,60}|[A-Z]\w*wet\b)")

OPDRACHT = {"en": re.compile(r"\b(?:is|are) (?:hereby )?(?:amended|replaced|inserted|added)\b"), "nl": re.compile(r"\b(?:wordt|worden) (?:als volgt )?(?:gewijzigd|vervangen|ingevoegd|toegevoegd)\b")}

def meervoud(w, taal):
    """De mogelijke andere getalsvormen van een woord, ruim genomen."""
    l = w.lower(); uit = {l}
    if taal == "en":
        uit |= {l + "s", l + "es", re.sub(r"y$", "ies", l), re.sub(r"ies$", "y", l), re.sub(r"s$", "", l), re.sub(r"es$", "", l)}
    else:
        uit |= {l + "s", l + "en", l + "n", l + "'s", re.sub(r"s$", "", l), re.sub(r"en$", "", l), re.sub(r"n$", "", l), re.sub(r"'s$", "", l), re.sub(r"heid$", "heden", l), re.sub(r"um$", "a", l), re.sub(r"ief$", "iva", l), re.sub(r"a$", "um", l)}
        def dicht(x):    # persoon -> person, stelsel -> stelsell, bedrijf -> bedrijv
            y = {re.sub(r"([aeou])\1([^aeiou])$", r"\1\2", x), x + x[-1:], re.sub(r"f$", "v", x), re.sub(r"s$", "z", x)}
            return {a for b in y for a in (b, re.sub(r"([aeou])\1([^aeiou])$", r"\1\2", b))}
        uit |= {x + "en" for x in dicht(l)}
        if l.endswith("en"):
            s = l[:-2]
            uit |= {re.sub(r"([^aeiou])\1$", r"\1", s), re.sub(r"([^aeiou])([aeou])([^aeiou])$", r"\1\2\2\3", s), re.sub(r"v$", "f", s), re.sub(r"z$", "s", s), re.sub(r"([aeou])v$", r"\1\1f", s)}
    return uit

# een andere getalsvorm die een ander woord is, of (Nederlands) alleen het eerste deel van een samenstelling met een streepje
ANDER_WOORD = {"en": {("funds", "fund"), ("securities", "security"), ("workers", "worker"), ("software", "softwares"), ("access", "accesses"), ("care", "cares")},
               "nl": {("effecten", "effect"), ("effecten", "effects"), ("zorg", "zorgen"), ("zorg", "zorgs"), ("testen", "test"), ("test", "testen"), ("toegang", "toegangs"), ("toegang", "toegangen"), ("verwerking", "verwerkings"),
                      ("witwassen", "witwas"), ("groep", "groeps"), ("incident", "incidents"), ("interoperabiliteit", "interoperabiliteits"), ("cyberbeveiliging", "cyberbeveiligings"), ("overstappen", "overstap"), ("overstappen", "overstaps"),
                      ("contanten", "contant"), ("derde", "derd")}}

def verbogen(w):
    """Een Nederlands bijvoeglijk naamwoord met en zonder -e: gekwalificeerd, openbaar/openbare, actief/actieve."""
    l = w.lower()
    kaal = re.sub(r"v$", "f", l[:-1]) if l.endswith("e") else l
    kaal = re.sub(r"([^aeiou])([aeou])([^aeiou])$", r"\1\2\2\3", kaal) if l.endswith("e") else kaal
    met = re.sub(r"([aeou])\1([^aeiou])$", r"\1\2", re.sub(r"(ie|[aeou]{2})f$", r"\1v", l)) + "e"
    return {l, kaal, met, l + "e", l[:-1] if l.endswith("e") else l}

def zelfde_begrip(term, woord, taal):
    """Is het gemarkeerde woord het begrip, of het enkelvoud of meervoud ervan? Alleen het hoofdwoord (en in het Engels ook het woord achter
    een voorzetsel) mag van getal verschillen, in het Nederlands ook een bijvoeglijk naamwoord met of zonder -e (openbaar lichaam, openbare
    lichamen). Staat het eerste woord tussen aanhalingstekens, dan tellen die niet mee ("‘real-time’ remote ...")."""
    woord = re.sub(r"^[‘“„]([^‘’“”„]+)[’”](?=\s)", r"\1", woord)
    a, b = (re.sub(r"\s+", " ", x.replace("’", "'")).strip().lower() for x in (term, woord))
    A, B = a.split(" "), b.split(" ")
    if a == b:
        return True
    if len(A) != len(B):
        return False
    hoofd = {len(A) - 1} | {i - 1 for i, x in enumerate(A) if x in ("of", "for", "on", "in", "with", "to", "by", "from", "performing", "providing", "having", "exempted", "concerned", "over", "van", "voor", "in", "op", "met", "tot", "aan", "bij", "die", "dat") and i}
    for i, (x, y) in enumerate(zip(A, B)):
        if x == y:
            continue
        if (x, y) in ANDER_WOORD[taal]:
            return False
        if i in hoofd and (y in meervoud(x, taal) or x in meervoud(y, taal)):
            continue
        if taal == "nl" and len(A) > 1 and (i < len(A) - 1 and y in verbogen(x) or x + "e" == y or y + "e" == x or y in meervoud(x, taal) and y.endswith("e")):
            continue
        return False
    return True

class Woordsoort:
    """Hoe vaak een woord in alle teksten achter een lidwoord staat en zelf door een voegwoord, voorzetsel of leesteken wordt gevolgd: dan is het
    een zelfstandig naamwoord."""
    def __init__(s, teksten):
        s.naam, s.alle, s.werk = Counter(), Counter(), Counter()
        for taal, t in teksten:
            if taal != "en":
                continue
            ws = re.findall(r"[\w’'-]+|[^\w\s]", t.lower())
            for a, b, c in zip(ws, ws[1:], ws[2:]):
                s.alle[b] += 1
                s.werk[b] += a in ("to", "shall", "may", "should", "must", "will", "would", "can", "could", "not", "which", "that", "who", "it", "they")
                if a in ("a", "an", "the", "any", "each", "its", "their", "such", "this", "of", "and", "or", "other") and (c in FUNCTIE["en"] or not c[0].isalnum()):
                    s.naam[b] += 1
    def naamwoord(s, w):
        w = w.lower()
        if w in FUNCTIE["en"] or w in ("thereof", "whereby", "wherein", "wherever", "insofar", "except", "despite", "along", "regardless", "vis-à-vis", "instead", "consistent", "whatever", "necessary", "available", "subject", "made", "requires", "complies", "whenever", "responsible", "able") or re.search(r"ly$", w) or w.isdigit():
            return False
        if re.search(r"ed$", w) and w not in ("need", "feed", "seed", "speed", "breed"):      # "the catalogue sealed by"
            return False
        if re.search(r"(?:wn|ught|ing)$", w) and s.naam[w] < 0.35 * max(1, s.alle[w]):
            return False
        if not s.werk[w] and not re.search(r"(?:ed|wn|ught|ing|able|ible|al|ive|ous|ful|ic|ant|ent|ary)$", w):
            return True                                                   # nooit als werkwoord gebruikt: "web browser engine"
        return s.alle[w] < 5 or s.naam[w] > 0.12 * s.alle[w]

# een werkwoord dat er als een meervoud uitziet: "the user requests", "a provider offers"
WERKWOORD_S = set("""requests offers uses controls processes provides makes takes meets needs intends relies holds places sells supplies acts considers complies fulfils demonstrates carries becomes determines infringes engages requires receives belongs applies
 relates ensures exercises informs enters obtains submits fails wishes chooses decides agrees knows gives directs allows believes identifies notifies operates remains results contains has does plans seeks finds sets keeps participates benefits exposes collects
 accesses switches withdraws lodges enjoys lacks bears represents owns develops puts grants refuses pays shows opposes proves performs falls forms issues qualifies""".split())

WERKWOORD_M = {w[:-1] for w in WERKWOORD_S} | {"have", "do", "engage"}      # "undertakings exercise"

class Wereld:
    """Alles wat over de hele site bekend is: de definities per handeling, alle begrippen van alle wetten, en de woordsoorten."""
    def __init__(s, paginas, bronnen):
        s.defs, s.kop, s.bron = {}, {}, bronnen
        alle = {"en": set(), "nl": set()}
        teksten = {}
        for map_, delen, koppen in paginas:
            for hid, taal, stand, regels, over, popup in delen:
                if not taal:
                    continue
                s.kop[map_, hid] = koppen[hid]
                ds = definities_van(hid, taal, regels, koppen[hid])
                s.defs[map_, hid, taal, stand] = ds
                alle[taal] |= {re.sub(r"^(?:de|het|een) ", "", d.term) for d in ds}
                if map_ != "eidas":
                    for r in regels:
                        teksten[taal, r["t"]] = 1
        s.alle = alle
        s.soort = Woordsoort(teksten)
        s.lang = {}
        for taal in alle:      # per woord de langere begrippen waar het in zit
            per = defaultdict(set)
            for x in alle[taal] | {x for x in LANGER[taal]}:
                ws = x.lower().replace("’", "'").split(" ")
                if len(ws) > 1:
                    for w in ws:
                        for v in meervoud(w, taal):
                            per[v].add(x)
            s.lang[taal] = per

    def eigen_nummer(s, map_, hid, x):
        """Is het genoemde nummer dat van deze handeling zelf, of (bij een uitvoeringshandeling) van de verordening waar ze bij hoort?"""
        nrs = set()
        m = re.search(r"(20\d\d)-(\d+)$", hid)
        if m:                                            # "cir-2025-1568": de uitvoeringshandeling noemt zichzelf
            nrs.add(f"{m[1]}/{m[2]}")
        for h in {hid} | {h for m, h in s.kop if m == map_ and s.kop[m, h]["hoofd"]}:
            c = re.match(r"3(\d{4})[A-Z](\d{4})$", s.kop[map_, h]["celex"] or "")
            if c:
                nrs |= {f"{c.group(1)}/{int(c.group(2))}", f"{int(c.group(2))}/{c.group(1)}"}
        m = re.search(r"\d+/\d+", x)
        return bool(m) and m.group(0) in nrs

# langere begrippen die (hier) niet zijn gedefinieerd, maar wel een eigen betekenis hebben
LANGER = {"en": ["special category of personal data", "data protection officer", "data protection impact assessment", "service provider", "third party", "joint controller", "standard contractual clauses", "competition authority", "lead supervisory authority", "security service", "cloud service", "online service",
                 "payment service provider", "payment service", "electronic signature", "electronic seal", "limited liability company", "internal control", "human resources", "payment institution", "access control", "financial product", "medical device", "public service", "civil service", "legal entity", "legal person", "electronic health record exchange format"],
          "nl": ["functionaris voor gegevensbescherming", "derde partij", "derde land", "gezamenlijke verwerkingsverantwoordelijke", "leidende toezichthoudende autoriteit", "naamloze vennootschap", "besloten vennootschap"]}

# een langer begrip dat het kortere alleen nader bepaalt: "the lead supervisory authority" is een toezichthoudende autoriteit
NADER = {"en": re.compile(r"^(?:qualified|advanced|certified|very large|significant|major|national|lead|joint|professional|cross-border|special categor\w+ of|provision of|providers? of|users of|active recipients? of|recipients? of|withdrawal of|recall of|performance of|supply of)\b"),
         "nl": re.compile(r"^(?:gekwalificeerde?|geavanceerde?|zeer gro(?:ot|te)|significante?|ernstige?|nationale?|leidende|gezamenlijke|professionele|grensoverschrijdende|bijzondere categorie\w* van|aanbieders? van|gebruikers? van|afnemers? van|terugroepen van|prestaties van)\b")}

# ================================================================ het oordeel

def zin_om(t, b, e):
    grens = [0] + [m.end() for m in re.finditer(r"(?<!\bNo)(?<!\bnr)(?<!\bArt)(?<!\bart)[.;](?=\s)|\n", t)] + [len(t)]
    i, j = max(g for g in grens if g <= b), min(g for g in grens if g >= e)
    return t[i:j].strip().replace("\n", " "), b - i - (len(t[i:j]) - len(t[i:j].lstrip()))

def citaten(regels):
    """Per regel de stukken tussen aanhalingstekens; nieuwe tekst in een wijzigingsopdracht loopt over regels door."""
    uit, open_, vorige, opdracht = [], False, None, False
    for r in regels:
        t, taal = r["t"], r["taal"]
        if (r["u"], r["lid"]) != vorige:
            open_, vorige = False, (r["u"], r["lid"])
            opdracht = False
        opdracht = opdracht or bool(OPDRACHT[taal].search(t))
        plek = [m.span() for m in re.finditer(r"‘(?:[^‘’\n]|’(?=\w)){1,300}’(?!\w)|[“„][^“”„\n]{1,400}”|\"[^\"\n]{1,400}\"", t)]
        plek += [(m.end(), re.compile(r"[’”\"](?!\w)|$").search(t, m.end()).start()) for m in re.finditer(r"\b(?:entitled|titled|called|getiteld|genaamd) [‘“„\"]", t)]
        if opdracht:
            b0 = 0 if open_ else None
            for m in re.finditer(r"[‘“„]|[’”](?!\w)", t):
                if m.group(0) in "‘“„":
                    b0 = m.start() if b0 is None else b0
                elif b0 is not None:
                    plek.append((b0, m.end())); b0 = None
            if b0 is not None:
                plek.append((b0, len(t)))
            open_ = b0 is not None
        uit.append(plek)
    return uit

def term_re(term, taal, los=False):
    """los: ook met aanhalingstekens in het begrip ("‘real-time’ remote ..."), met elke verbuiging, en achter "non-"."""
    ws = re.sub(r"^[‘“„]|[’”]$", "", term).replace("’", "'").split(" ")
    vorm = lambda i, w: meervoud(w, taal) | (verbogen(w) if los and taal == "nl" and i < len(ws) - 1 else set())
    los_ = r"[‘’“”„'\"]*"
    return re.compile((r"(?<![\w-])" + (r"(?:\w+-)?" + los_ if los else "")) + (los_ + r"\s+" + los_ if los else r"\s+").join("(?:" + "|".join(sorted((re.escape(v).replace("'", "['’]") for v in vorm(i, w) if len(v) > 1), key=len, reverse=True)) + ")" for i, w in enumerate(ws)) + r"(?![\w-])", re.I)
term_re = functools.lru_cache(None)(term_re)

def oordeel(w, map_, hid, taal, r, b, e, pop, defs, i, cit, anders, wijzigt, lid):
    """goed, fout of onzeker, met de reden en de soort. defs: de definities die op deze plek horen; anders: de tekst van hetzelfde lid in de andere taal
    (of None) en de definities daar; wijzigt: dit artikel wijzigt een andere wet; lid: de tekst van het hele lid."""
    t, woord = r["t"], r["t"][b:e]
    u = kaal_u(hid, r["u"])
    # 1. de popup
    if not pop["tekst"]:
        return "fout", "de popup is leeg", "popup"
    kop = w.kop[map_, hid]
    bwb = kop["bwb"]
    m = DEF_BEGIN[taal].match(pop["tekst"])
    term = pop["term"] or (re.sub(r"\s+", " ", m.groupdict().get("b") or m.group("a")) if m else pop["tekst"].split(":")[0])
    kand = [d for d, van in defs if gelijk(d.term) == gelijk(term)]
    kand.sort(key=lambda d: not re.search(rf"(?<![\w-]){re.escape(d.u)}(?![\w])", pop["doel"]))     # bij gelijke tekst: de plek die de popup noemt
    if not kand:
        langer = [d for d, van in defs if gelijk(d.tekst)[:60] == gelijk(pop["tekst"])[:60] or term and gelijk(d.term).startswith(gelijk(term))]
        return "fout", f"'{term}' is hier geen gedefinieerd begrip" + (f"; de definitie gaat over '{langer[0].term}'" if langer else ""), "begrip verkeerd uitgelezen"
    pt = kaal_def(pop["tekst"].rstrip("…"))
    d = next((d for d in kand if kaal_def(d.tekst).startswith(pt[:400]) or pt.startswith(kaal_def(d.tekst)[:400])), None)
    if d is None:
        return "fout", "de popup toont een andere tekst dan de definitie in de wet", "popup"
    if not pop["bestaat"]:
        return "fout", f"de link in de popup ({pop['doel']}) bestaat niet", "popup: plek"
    if d.lid and d.lb == "" and not re.search(rf"(?<!\w){re.escape(d.lid)}(?!\w)", re.sub(r"(\d) ([a-z]+)", r"\1\2", pop["waar"])):
        return "fout", f"de popup noemt {pop['waar']}, de definitie staat bij {d.u} {d.lid}", "popup: plek"
    if not zelfde_begrip(d.term, woord, taal):
        return "fout", f"'{woord}' is geen vorm van '{d.term}'", "andere vorm"
    if re.search(r"\bmede verstaan\b|\bshall also (?:mean|be understood)\b", d.aanhef + " " + d.tekst):
        return "onzeker", "de definitie breidt het woord alleen uit ('mede verstaan'): de popup zegt niet wat het verder betekent", "alleen een uitbreiding"
    # 2. bereik
    if d.bereik is not None and u not in d.bereik:
        ander = [x for x in kand if x.bereik is not None and u in x.bereik]
        return "fout", f"de definitie geldt alleen in {min(d.bereik)} tot en met {max(d.bereik)}" + ("; hier geldt een andere definitie van hetzelfde begrip" if ander else ""), "bereik"
    lokaal = [x for x in kand if x.bereik is not None and u in x.bereik and x is not d]
    if d.bereik is None and lokaal:
        return "fout", f"hier geldt de definitie in {lokaal[0].u}", "bereik"
    dubbel = [x for x in kand if x is not d and x.u == d.u and x.bereik == d.bereik]
    if dubbel:
        return "onzeker", f"'{d.term}' is in deze wet twee keer gedefinieerd", "dubbel gedefinieerd"
    # 3. plaats
    if any(d is x and i in d.plek for x, van in defs if van == hid):
        return "fout", "het woord staat in zijn eigen definitie", "eigen definitie"
    if any(b < y and e > x for x, y in r["links"]):
        return "fout", "de markering loopt door een link", "in een link"
    if any(x <= b and e <= y for x, y in cit):
        return "fout", "tussen aanhalingstekens: een citaat, een naam of nieuwe tekst voor een andere wet", "citaat"
    if wijzigt:
        return "fout", "in een artikel dat een andere wet wijzigt: nieuwe tekst voor die wet", "citaat"
    if re.search(r"(?:\w|\b(?:non|niet))-$", t[:b]):
        return "fout", f"het woord is het tweede deel van '{re.search(r'[^ ]*$', t[:b]).group(0)}{woord}'", "deel van een ander woord"
    naam = naam_van_iets(t, b, e, taal)
    if naam:
        return "fout", f"in {naam}", "titel of naam"
    m = TITEL[taal].search(t[:b])
    if m and not re.search(r"\b(?:shall|should|must|may|is|are|was|has|have|applies|apply|provides?|lays|requires?|moet|moeten|dient|dienen|is|zijn|geldt|gelden|wordt|worden|voorziet|bevat|heeft|kan|kunnen|mag|mogen)\b", t[m.end():b]):
        return "fout", "in de titel van een andere handeling", "titel van een andere handeling"
    na, voor = t[e:], t[:b]
    m = WIJST_WEG[taal].match(na)
    if m:
        rest = re.split(r"[;:]|(?<!\bnr)(?<!\bNo)\.\s|,(?! (?:point|lid|punt|onder|first|second|eerste))", na[m.end():m.end() + 160])[0]
        a, z, intern = ANDERE[taal].search(rest), DEZE_WET[taal].search(rest), INTERN[taal].match(rest)
        if a and intern and re.search(r"\d|[IVX]", intern.group(0)) and a.start() > intern.end():
            a = None
        # een definitie die zelf naar die andere wet verwijst, geeft het woord dezelfde betekenis
        if a and w.eigen_nummer(map_, hid, a.group(0)):       # de wet noemt zichzelf bij het nummer
            a = None
        if a and not (z and z.start() < a.start()) and not (GENUMMERD[taal].match(a.group(0)) and a.group(0) in d.tekst):
            return "fout", f"het woord volgt een andere wet: '{(m.group(0) + rest)[:70].strip()}'", "volgt een andere wet"
    m = NABIJ[taal].match(na)
    if m:
        rest = re.split(r"[;:]|(?<!\bnr)(?<!\bNo)\.\s", na[m.end():m.end() + 160])[0]
        a, z = ANDERE[taal].search(rest), DEZE_WET[taal].search(rest)
        if a and not re.search(GEENZIN[taal], m.group(0)) and not (z and z.start() < a.start()) and not w.eigen_nummer(map_, hid, a.group(0)) and a.group(0) not in d.tekst and not (INTERN[taal].match(rest) and a.start() > INTERN[taal].match(rest).end()):
            return "onzeker", f"vlak erna staat een definitie van een andere wet: '{(m.group(0) + rest)[:90].strip()}'", "volgt een andere wet"
        n = not re.search(r"referred to|bedoeld", m.group(0)) and re.match(r"(?:Article|artikel) (\d+\w*)", rest)
        if n and d.term.lower() in GEWOON[taal] and not a and not d.u.startswith("art-" + n.group(1)):
            return "onzeker", f"het woord heeft hier de betekenis van artikel {n.group(1)}", "volgt een ander artikel"
    m = bwb and BWB_ELDERS.match(na)
    if m and not re.search(r"^ (?:kan|moet|mag|is|wordt|stelt|zijn|kunnen|moeten)\b", m.group(0)):
        return "fout", f"het woord volgt een andere wet: '{m.group('w')[:60]}'", "volgt een andere wet"
    zin = re.split(r"(?<!\bNo)(?<!\bnr)[.;]\s", voor)[-1]
    for p in (REGELT[taal], ONDER[taal]):
        for m in p.finditer(zin.lstrip()):
            if not w.eigen_nummer(map_, hid, m.group("a")) and m.group("a") not in d.tekst:
                return "onzeker", f"de zin zegt wat een andere wet regelt: '{m.group(0)[:90].strip()}'", "beschrijft een andere wet"
    m = VERDRAG[taal].search(zin)
    if m:
        return "onzeker", f"de zin zegt wat een verdrag regelt: '{m.group(0)[:90].strip()}'", "beschrijft een andere wet"
    zin2 = zin_om(t, b, e)[0]
    if BETEKENT[taal].search(zin2):
        return "onzeker", "de zin geeft zelf een definitie", "eigen definitie"
    if taal == "en" and re.match(r"[ -](?:related|based) (?!to\b|on\b|with\b)", na):
        return "onzeker", f"'{woord}{na[:20]}' is een samenstelling", "samenstelling"
    m = taal == "en" and re.match(r" (\w+) and (\w+) (\w+)", na)       # "semiconductor supply and value chains"
    if m and any(term_re(woord + " " + m.group(i) + " " + m.group(3), taal).fullmatch(x) for i in (1, 2) for x in w.alle[taal]):
        return "fout", f"deel van een onderbroken langer begrip: '{woord}{m.group(0)}'", "deel van een langer begrip"
    if taal == "nl" and re.match(r" s [a-z]", na):
        return "onzeker", f"tekstfout in de bron: '{woord}{na[:25]}' is een woord", "deel van een ander woord"
    # de zin sluit de definitie zelf uit, of gebruikt het woord ook in de betekenis van een andere wet
    zm = zin_om(t, b, e)
    zm = zm[0][:zm[1]] + "⟦" + woord + "⟧" + zm[0][zm[1] + len(woord):]
    m = UITGESLOTEN[taal].search(zm)
    if m:
        return "fout", f"de zin gebruikt het woord anders dan de definitie: '{m.group(0)[:90]}'", "de zin sluit de definitie uit"
    for x in term_re(d.term, taal).finditer("" if u.startswith("annex") else lid):       # "additional specific attributes. Those attributes ..."
        z = zin_om(lid, x.start(), x.end())
        m = UITGESLOTEN[taal].search(z[0][:z[1]] + "⟦" + x.group(0) + "⟧" + z[0][z[1] + len(x.group(0)):])
        if m:
            return "onzeker", f"elders in dit lid is hetzelfde woord anders dan de definitie: '{m.group(0)[:90]}'", "de zin sluit de definitie uit"
    for x in term_re(d.term, taal).finditer(t):
        m = x.start() != b and re.match(r"(?:\s*\([^)]*\))?,? (?:as defined in|(?:with)?in the (?:meaning|sense) of|(?:als |zoals )?(?:gedefinieerd|omschreven) in|in de zin van) ", t[x.end():])
        rest = m and re.split(r"[;:]|(?<!\bnr)(?<!\bNo)\.\s", t[x.end() + m.end():x.end() + m.end() + 100])[0]
        a = m and ANDERE[taal].search(rest)
        if a and not (DEZE_WET[taal].search(rest) and DEZE_WET[taal].search(rest).start() < a.start()) and not w.eigen_nummer(map_, hid, a.group(0)) and a.group(0) not in d.tekst:
            return "onzeker", f"elders in deze alinea volgt hetzelfde woord een andere wet: '{(x.group(0) + m.group(0) + rest)[:80]}'", "volgt een andere wet"
    if INSTANTIE.search(woord):
        langere = [term_re(y.term, taal) for y, van in defs if len(y.term) > len(d.term) and y.term.lower().startswith(d.term.lower())]
        for x in term_re(d.term, taal).finditer(lid):
            if any(y.match(lid, x.start()) for y in langere):       # "payment institution exempted pursuant to ...": zelf een begrip
                continue
            for q in STAAT_DAAR[taal]:
                m = q.match(lid[x.end():x.end() + 450].replace("\n", " ; "))
                if not m:
                    continue
                ander = [y.start() for y in SECTORWET.finditer(m.group("r"))]
                for y in ANDERE[taal].finditer(m.group("r")):
                    vorige = [y] if re.search(r"\d+/\d+", y.group(0)) else list(GENUMMERD[taal].finditer(lid[:x.end() + m.start("r") + y.start()]))
                    if not re.search(r"\b[Ll]aw|\blegislation|recht|wetgeving", y.group(0)) and not (vorige and w.eigen_nummer(map_, hid, vorige[-1].group(0))):
                        ander.append(y.start())
                z = DEZE_WET[taal].search(m.group("r"))
                hier = re.match(r" (?:referred to in|designated (?:pursuant to|under)|bedoeld in|als bedoeld in) (?:this|deze|dit) ", na)      # het woord zelf noemt deze wet
                if ander and min(ander) < (z.start() if z else 999) and not hier:
                    return "onzeker", f"{'' if lid[x.end():].startswith(na[:60]) else 'elders in dit lid: '}een instantie van een andere wet: '{(x.group(0) + m.group(0))[:110]}'", "volgt een andere wet"
    m = VERDRAGSREGEL[taal].search(zin.lstrip())
    if m:
        return "onzeker", f"de zin zegt wat een verdrag regelt: '{m.group(0)[:90].strip()}'", "beschrijft een andere wet"
    if d.term.lower() in ("technical specification", "technische specificatie") and AANBESTEDING.search(lid):
        return "onzeker", "de technische specificaties in aanbestedingsstukken", "andere betekenis"
    if d.term.lower() == "service provider":
        m = re.search(r"([a-z][\w-]+) $", voor)
        if m and w.soort.naamwoord(m.group(1)) and m.group(1) not in WIJST["en"] and not WERKWOORD_VOOR.match(m.group(1)):
            return "onzeker", f"'{m.group(1)} {woord}' is een ander soort aanbieder", "deel van een langer begrip"
    # 4. langer begrip
    eigen = {gelijk(x.term) for x, van in defs}
    for x in w.lang[taal].get(woord.lower().split()[-1], set()) | w.lang[taal].get(woord.lower().split()[0], set()):
        if len(x.split()) <= len(d.term.split()):
            continue
        for m in term_re(x, taal, True).finditer(t):
            if m.start() <= b and m.end() >= e and m.end() - m.start() > e - b:
                if re.match(r"(?:non|niet)-", m.group(0), re.I) and NADER[taal].match(x.lower()):
                    continue                                                  # "non-qualified trust service provider" is een trust service provider
                if gelijk(x) in eigen:
                    y = next(y for y, van in defs if gelijk(y.term) == gelijk(x))
                    if y.bereik is None or u in y.bereik:
                        return "fout", f"deel van het langere begrip '{x}'", "deel van een langer begrip"
                kern = m.group(0)[b - m.start() + (e - b):].strip()       # wat er na het woord nog bij het langere begrip hoort
                if NADER[taal].match(x.lower()) and not kern:
                    continue
                if " " in d.term and not kern:
                    continue                                              # "public electronic communications network": nog steeds dat netwerk
                return "fout", f"deel van '{x}', een ander begrip dat hier niet is gedefinieerd", "deel van een langer begrip"
    # 5. een naam
    begin = not voor.strip() or bool(re.search(r"(?:[.;:!?(]|[‘’“”„—–]|^\s*\(?\w{1,3}[.)])\s*$", voor))
    tw, ww = d.term.split(" "), re.split(r"\s+", woord)
    for n, (x, y) in enumerate(zip(tw, ww)):
        if x[:1].islower() and y[:1].isupper() and not (n == 0 and begin) or len(x) > 1 and x.isupper() != y.isupper() and not (x.isupper() and y[:-1].isupper()) or x[:1].isupper() and y[:1].islower() and not (n == 0 and x[1:].islower() and len(tw) > 1):
            return "onzeker", f"'{woord}' is anders geschreven dan het begrip '{d.term}': een naam?", "naam"
    # 6. de andere taal
    een = " " not in d.term
    laag = d.term.lower()
    if een and anders is not None:
        tekst2, regel2, defs2 = anders
        zus = [x for x, van in defs2 if x.u == d.u and x.lid == d.lid and x.lb == d.lb]
        if zus:
            if not any(term_re(x.term, "nl" if taal == "en" else "en", True).search(tekst2) for x in zus):
                return "fout", f"in de andere taal staat hier niet '{zus[0].term}'", "ander woord in de andere taal"
            if laag in GEWOON[taal] and regel2 is not None and not any(term_re(x.term, "nl" if taal == "en" else "en").search(regel2) for x in zus):
                return "onzeker", f"in de andere taal staat in dit onderdeel niet '{zus[0].term}'", "ander woord in de andere taal"
    # 7. zinsbouw
    om = voor[-150:] + "⟦" + woord + "⟧" + na[:150]
    for v in {laag, woord.lower()}:
        p = UITDRUKKING[taal].get(v)
        if p and re.search(p.replace(f"⟦{laag}⟧", f"⟦{re.escape(woord)}⟧"), om, re.I):
            m = re.search(p.replace(f"⟦{laag}⟧", f"⟦{re.escape(woord)}⟧"), om, re.I)
            return "fout", f"vaste uitdrukking of ander begrip: '{m.group(0)}'", "andere betekenis"
    for wet in ("*", hid):
        p = ELDERS_BEDOELD[taal].get((wet, laag))
        m = p and re.search(p, om, re.I)
        if m:
            return "fout", f"hier niet het begrip van deze wet: '{m.group(0)}'", "andere betekenis"
        m = p and wet != "*" and p != W and not u.startswith("annex") and re.search(p.replace(W, rf"\b{re.escape(woord)}(?!\w)"), lid, re.I)
        if m:
            return "onzeker", f"in dit lid betekent hetzelfde woord iets anders: '{m.group(0)}'", "andere betekenis in dit lid"
    zinnetje = zin_om(t, b, e)
    zinnetje = zinnetje[0][:zinnetje[1]] + "⟦" + woord + "⟧" + zinnetje[0][zinnetje[1] + len(woord):]
    if hid in EIGEN_PRODUCT and laag in PRODUCTBEGRIP[taal]:
        if not EIGEN_PRODUCT[hid].search(zinnetje):
            return "onzeker", "de zin zegt niet dat het om het product van deze wet gaat (een AI-systeem, een product met digitale elementen)", "ander product"
        handeling = re.search(r"conform|market|service|withdraw|recall|brengen|stellen|aanbieden|nemen|roepen", laag)
        m = SECTOR.search(zinnetje) or handeling and (ANDERE_REGELS[taal].search(zinnetje) or hid == "ai-act" and DAT_PRODUCT[taal].search(zinnetje))
        if m:
            return "onzeker", f"de zin gaat over een ander product of over andere wetgeving: '{m.group(0)[:90]}'", "ander product"
        if hid == "cra" and "conform" in laag and re.search(r"\bAI[- ]|2024/1689", zinnetje):
            return "onzeker", "de zin gaat over de beoordeling volgens de AI-verordening", "ander product"
    for wet in dict.fromkeys((hid, map_)):
        eis = ALLEEN[taal].get((wet, laag))
        if eis and (not re.search(eis[0], zinnetje, re.I) or re.search(eis[1], zinnetje, re.I)):
            return "onzeker", f"'{woord}' is in deze wet alleen in een vaste omgeving zeker het begrip", "alledaags woord"
    if laag in ("supervisory authority", "toezichthoudende autoriteit") and not re.search(AVG[taal], d.tekst) and hid not in ("gdpr", "led", "eudpr", "2020-655") and re.search(AVG[taal], lid):
        return "onzeker", "de alinea gaat over gegevensbescherming: het kan de toezichthouder van de AVG zijn", "toezichthouder van de AVG"
    if bwb and laag.startswith("onze minister") and re.match(r" (?:van|voor) [A-Z]", na):
        return "fout", f"een met name genoemde minister: '{woord}{na[:40]}'", "andere minister"
    if taal == "en":
        nw = re.match(r" ([A-Za-z][\w’'-]*)", na)
        nw = nw and nw.group(1).lower()
        if nw and not (nw in WERKWOORD_S and not woord.lower().endswith("s")) and not (woord.lower().endswith("s") and nw in WERKWOORD_M) and w.soort.naamwoord(nw):
            return "onzeker", f"'{woord} {nw}' is een samenstelling: een ander begrip", "samenstelling"
    if laag in GEWOON[taal]:
        vw = re.search(r"([\w’'-]+)\s*$", voor); nw = re.match(r"\s*([\w’'-]+)", na)
        vw = "" if begin or not vw or re.search(r"[^\w\s’'-]\s*$", voor) else vw.group(1).lower(); nw = nw.group(1).lower() if nw and re.match(r"\s", na) else ""
        if taal == "en" and vw in ("to", "shall", "may", "should", "can", "could", "will", "would", "must", "not", "who", "they", "we") and woord.lower() in ("access", "process", "control", "test", "document", "group", "permit", "price", "fund", "subject", "call", "recall", "project", "care", "sponsor", "risk", "rank", "flag", "template", "transact", "service") and nw not in ("of", "is", "shall", "may", "and", "or", ""):
            return "fout", "werkwoord", "werkwoord"
        if taal == "en" and nw in ("a", "an", "the", "any", "its", "their", "his", "this", "such", "all") and laag in ("access", "process", "control", "test", "document", "group", "permit", "price", "risk", "rank", "flag", "project", "care", "sponsor", "chip", "fund", "consent", "service") and not re.match(r"\s*the \w+ of which", na):
            return "fout", "werkwoord met een lijdend voorwerp", "werkwoord"
        if vw and vw not in FUNCTIE[taal] and vw not in WIJST[taal] and not vw.isdigit() and not (taal == "en" and WERKWOORD_VOOR.match(vw)) and not (taal == "nl" and re.search(r"(?:t|en)$", vw) and not vw.endswith("ste")):
            return "onzeker", f"'{vw} {woord}' kan iets anders zijn dan '{d.term}'", "ander woord ervoor"
        if nw and taal == "en" and not (nw in WERKWOORD_S and not woord.lower().endswith("s")) and not (woord.lower().endswith("s") and nw in WERKWOORD_M) and w.soort.naamwoord(nw):
            return "onzeker", f"'{woord} {nw}' is een samenstelling", "samenstelling"
    return "goed", "", ""

def vaste_gevallen(paginas):
    """De vaste gevallen waarvan de tekst nog bestaat, als sleutels, en de gevallen waarvan de tekst weg is. Een pagina die niet is gelezen, telt niet mee."""
    wit = lambda s: re.sub(r"\s+", " ", s)
    teksten = defaultdict(str)
    for map_, delen, koppen in paginas:
        for hid, taal, stand, regels, *_ in delen:
            for r in regels if taal else ():
                teksten[map_, hid, kaal_u(hid, r["u"]) + (f" lid {r['lid']}" if r["lid"] else ""), taal] += " " + r["t"]
    gelezen, geldig, vervallen = {p[0] for p in paginas}, set(), []
    for x in VAST:
        if x["pagina"] in gelezen:
            if wit(x["tekst"]) in wit(teksten[x["pagina"], x["handeling"], x["plaats"], x["taal"]]):
                geldig.add((x["pagina"], x["handeling"], x["plaats"], x["taal"], x["begrip"].lower()))
            else:
                vervallen.append(x)
    return geldig, vervallen

def beoordeel(paginas, w, werk):
    """Alle markeringen van alle pagina's."""
    uit, fouten = [], []
    vast, vervallen = vaste_gevallen(paginas)
    for x in vervallen:
        print(f"LET OP test_definities: vast geval vervallen, de tekst staat er niet meer: {x['pagina']} {x['handeling']} {x['plaats']} ({x['taal']}): \"{x['tekst']}\"", flush=True)
    for map_, delen, koppen in paginas:
        per = {(hid, taal, stand): regels for hid, taal, stand, regels, over, popup in delen if taal}
        gezien = set()
        for hid, taal, stand, regels, over, popup in delen:
            if not taal:
                fouten += [f"{map_} {hid} {stand}: markering buiten de lopende tekst: {x}" for x in over[:3]]
                continue
            def defs_van(tl):
                eigen = [(d, hid) for d in w.defs.get((map_, hid, tl, stand)) or []]
                if map_ == "eidas" and hid != "reg":     # een uitvoeringshandeling: eigen definities eerst, dan die van de verordening
                    al = {gelijk(d.term) for d, _ in eigen}
                    eigen += [(d, "reg") for d in w.defs.get((map_, "reg", tl, "")) or [] if gelijk(d.term) not in al]
                return eigen
            defs, ander = defs_van(taal), "nl" if taal == "en" else "en"
            defs2 = defs_van(ander)
            sleutel = lambda r: (kaal_u(hid, r["u"]), r["lid"], (re.match(r"\s*\((\d+)\)\s", r["t"]) or [None, ""])[1] if map_ == "eidas" and hid != "reg" and not kaal_u(hid, r["u"]).startswith(("art", "annex")) else "")
            lid1, lid2 = defaultdict(list), defaultdict(list)
            for i, r in enumerate(regels):
                if not r["kop"]:
                    lid1[sleutel(r)].append(i)
            for r in per.get((hid, ander, stand)) or []:
                if r["kop"]:
                    continue
                lid2[sleutel(r)].append(r["t"])
            cits = citaten(regels)
            wijz = {kaal_u(hid, r["u"]) for r in regels for m in [WIJZIGT[taal].search(r["t"])] if m and not w.eigen_nummer(map_, hid, re.search(GENUMMERD[taal].pattern, m.group(0)).group(0))}
            in_lid = defaultdict(set)
            for i, r in enumerate(regels):
                if not r["marks"]:
                    continue
                k = sleutel(r)
                r2 = lid2.get(k)
                anders = None
                if r2:
                    j = lid1[k].index(i) if i in lid1[k] else 0
                    anders = ("\n".join(r2), r2[j] if len(r2) == len(lid1[k]) else None, defs2)
                for b, e, key in r["marks"]:
                    if (hid, k, taal, r["t"], b) in gezien:     # dezelfde regel in een andere stand
                        continue
                    gezien.add((hid, k, taal, r["t"], b))
                    pop = popup[key]
                    o, reden, soort = oordeel(w, map_, hid, taal, r, b, e, pop, defs, i, cits[i], anders, kaal_u(hid, r["u"]) in wijz and not k[2] and not k[0].startswith("rct"), "\n".join(regels[j]["t"] for j in lid1[k]))
                    if o == "goed" and (key, stand) in in_lid[k] and map_ != "eidas":
                        o, reden, soort = "fout", "hetzelfde begrip is in dit lid al gemarkeerd", "dubbel in een lid"
                    if (map_, hid, k[0] + (f" lid {k[1]}" if k[1] else ""), taal, pop["term"].lower()) in vast:
                        o, reden, soort = "fout", "een vast geval uit test_definities_vast.json: hier hoort geen markering", "vast geval"
                    in_lid[k].add((key, stand))
                    zin, pos = zin_om(r["t"], b, e)
                    uit.append({"pagina": map_, "handeling": hid, "plaats": kaal_u(hid, r["u"]) + (f" lid {r['lid']}" if r["lid"] else "") + (f" punt {r['lb']}" if r["lb"] else ""), "stand": stand, "taal": taal,
                                "zin": zin, "positie": pos, "woord": r["t"][b:e], "begrip": pop["term"] or pop["tekst"].split(":")[0].strip(), "definitieplek": pop["waar"].rstrip(" →"), "oordeel": o, "reden": reden, "soort_fout": soort})
    return uit, fouten

def controleer_definities(w, bouw):
    """Staat elke definitie die de test op de pagina herkent ook in de opgehaalde bron?"""
    mis, n = [], 0
    for (map_, hid, taal, stand), ds in w.defs.items():
        bron = w.bron.get(map_, {}).get(taal)
        for d in ds:
            n += 1
            if not bron:
                mis.append(f"{map_}: geen opgehaalde bron ({taal})"); break
            k = gelijk(re.sub(r"\(\s*\*?\d+\s*\)", "", re.sub(r"^\s*\(?[0-9a-z]{1,4}[.)]\s*", "", d.kop)))[:50]
            if k not in bron:
                mis.append(f"{map_} {hid} {d.u} ({taal}): definitie van '{d.term}' staat niet zo in de bron")
    return mis, n

# ================================================================ verslag

def main():
    global SITE
    args = sys.argv[1:]
    pad = args.pop(args.index("--json") + 1) if "--json" in args else None
    if "--site" in args:
        SITE = os.path.abspath(args.pop(args.index("--site") + 1))
    args = [a for a in args if not a.startswith("-")]
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    bouw = {l["map"]: l.get("bouw", l["map"]) for l in cfg["leesversies"]}
    alle = [l["map"] for l in cfg["leesversies"]] + (["eidas"] if os.path.exists(os.path.join(SITE, "eidas", "index.html")) else [])
    mappen = [m for m in dict.fromkeys(alle) if not args or m in args]
    fouten = []
    def fout(x):
        fouten.append(x); print("FOUT " + x, flush=True)
    for m in args:
        if m not in alle:
            fout(f"{m}: geen leesversie")
    for m in list(mappen):
        if not os.path.exists(os.path.join(SITE, m, "index.html")):
            fout(f"{m}: pagina niet gebouwd"); mappen.remove(m)
    t0 = time.time()
    mappen.sort(key=lambda m: -os.path.getsize(os.path.join(SITE, m, "index.html")) * (3 if m == "eidas" else 1))   # de zwaarste eerst
    with ProcessPoolExecutor(max(1, min(int(os.environ.get("BROWSERS", 6)), os.cpu_count() or 2, len(mappen) or 1))) as pool:
        bronnen = pool.map(bronteksten, [(m, bouw.get(m, m)) for m in mappen])
        paginas = list(pool.map(lees_pagina, [(SITE, m) for m in mappen]))
        bronnen = dict(bronnen)
    t1 = time.time()
    w = Wereld(paginas, bronnen)
    marks, los = beoordeel(paginas, w, bouw)
    for x in los[:10]:
        fout(x)
    mis, n_defs = controleer_definities(w, bouw)
    for x in mis[:10]:
        fout(x)
    # zelfcontrole: ziet de test nog wat er te zien is?
    per_pagina = Counter((x["pagina"], x["taal"]) for x in marks)
    for map_, delen, koppen in paginas:
        for taal in {t for h, t, st, regels, *_ in delen if t and regels}:
            nd = sum(len(ds) for (m, h, t, st), ds in w.defs.items() if m == map_ and t == taal and not st)
            if nd < 5:
                fout(f"{map_} {taal}: maar {nd} definities herkend; de controle zelf werkt niet meer")
            if per_pagina[map_, taal] < 20:
                fout(f"{map_} {taal}: maar {per_pagina[map_, taal]} markeringen gevonden; de controle zelf of de markering werkt niet meer")
    if not args and (len(marks) < 15000 or n_defs < 2000):
        fout(f"maar {len(marks)} markeringen en {n_defs} definities op de hele site; de controle zelf werkt niet meer")
    if pad:
        with open(pad, "w", encoding="utf-8") as f:
            json.dump(marks, f, ensure_ascii=False, indent=0)
    per = defaultdict(list)
    for x in marks:
        if x["oordeel"] != "goed":
            per[x["oordeel"], x["soort_fout"]].append(x)
    for (o, soort), xs in sorted(per.items(), key=lambda y: -len(y[1])):
        fout(f"{o}: {soort}: {len(xs)} markeringen, bijvoorbeeld")
        for x in xs[:: max(1, len(xs) // 4)][:4]:
            z, p = x["zin"], x["positie"]
            print(f"     {x['pagina']} {x['handeling']} {x['plaats']} ({x['taal']}): \"{z[max(0, p - 60):p]}[{x['woord']}]{z[p + len(x['woord']):p + len(x['woord']) + 60]}\" ({x['reden']})")
    tel = defaultdict(Counter)
    for x in marks:
        tel["eIDAS uitgebreid" if x["pagina"] == "eidas" else "lezer", x["taal"]][x["oordeel"]] += 1
    for (g, t), c in sorted(tel.items()):
        print(f"  {g:18} {t}: {sum(c.values()):6} markeringen, goed {c['goed']}, fout {c['fout']}, onzeker {c['onzeker']}")
    c = Counter(x["oordeel"] for x in marks)
    print(f"test_definities: {len(marks)} markeringen op {len(mappen)} pagina's, {n_defs} definities: goed {c['goed']}, fout {c['fout']}, onzeker {c['onzeker']} ({t1 - t0:.0f} s lezen, {time.time() - t1:.0f} s beoordelen)")
    return 1 if fouten else 0

if __name__ == "__main__":
    sys.exit(main())
