#!/usr/bin/env python3
"""Bepaalt bij het bouwen welke woorden in de wettekst een gedefinieerd begrip zijn (stippellijn met definitiepopup).

Gebruikt door lezer/lezer_definities.py (algemene lezer) en definities_eidas.py (de eIDAS-pagina). De tekst blijft
ongewijzigd: een markering is een begin en eind in de tekst met het begrip. Uitgangspunt: bij twijfel geen markering.

Een woord krijgt alleen een markering als alles hieronder klopt:
- bereik: de definitie geldt op deze plek ("for the purposes of this Chapter"); binnen dat bereik wint de lokale definitie;
- langste begrip: het woord is geen deel van een langer begrip, ook niet van een begrip dat hier niet is gedefinieerd
  ("service provider", "personal data breach"; lijst "langer" in definities.json);
- schrijfwijze: "Digital Service" of "Data Protection Board" is een naam, geen begrip;
- plaats: niet in een link, een kop, de titel van een andere handeling, aangehaalde tekst (ook nieuwe tekst voor een andere
  wet), de eigen definitie, of vlak voor "as defined in" of "within the meaning of" met een andere wet;
- een begrip van een woord: ook in de andere taal staat op deze plek dat begrip ("zorgen" is geen "care"). Een gewoon woord
  (alles wat niet als vakwoord in definities.json staat) heeft bovendien alleen gewone woorden naast zich: "the user of"
  wel, "end-user", "user interface" en "to access" niet;
- de regels per begrip in definities.json, elk met de reden: "nooit", "alleen" (vaste uitdrukkingen) of "niet".
Getest in test_omzetten.py; test_definities.py controleert de gebouwde site met eigen regels. Zie de README, "Begrippen".
"""
import functools, json, os, re
import links

HIER = os.path.dirname(os.path.abspath(__file__))
REGELS = json.load(open(os.path.join(HIER, "definities.json"), encoding="utf-8"))
TALEN = ("en", "nl")
ANDER = {"en": "nl", "nl": "en"}

# ---------- enkelvoud en meervoud ----------
VOORZETSEL = {"en": re.compile(r"(?:of|for|to|with|in|on|by|under|from|at|that|which|who|having|operating|performing|providing|issued|exempted|concerned|initially)$"),
              "nl": re.compile(r"(?:van|voor|met|in|op|bij|tot|onder|uit|aan|om|over|die|dat|waarin)$")}
GEEN_VORM = {t: re.compile(p, re.I) for t, p in REGELS["geen_andere_vorm"].items()}
BUIGT = re.compile(r"(?:[^e]d|erd|isch|ief|eel|aal|iek)$")      # bijvoeglijk naamwoord met -e: "gekwalificeerd certificaat", "gekwalificeerde certificaten"
VASTE_VORM = REGELS["vaste_vormen"]      # begrip -> de andere vormen, waar de regels hieronder het fout zouden doen

def _woord(w, taal):
    l = w.lower()
    if l in VASTE_VORM[taal]:
        return set(VASTE_VORM[taal][l])
    if len(w) < 3 or GEEN_VORM[taal].search(l) or re.search(r"[^\w'’-]|[\d_]", w):
        return set()
    if w.isupper():
        return {w + "s"} if not l.endswith("s") else set()
    if taal == "en":
        if l.endswith("ies") and len(l) > 4:
            return {w[:-3] + "y"}
        if re.search(r"(?:ss|x|z|ch|sh)es$", l):
            return {w[:-2]}
        if re.search(r"[^su]s$", l) and not re.search(r"(?:is|ics)$", l):
            return {w[:-1]}
        if re.search(r"[^aeiou]y$", l):
            return {w[:-1] + "ies"}
        return {w + ("es" if re.search(r"(?:s|x|z|ch|sh)$", l) else "s")}
    if l.endswith("heid"):                                                            # kwetsbaarheid -> kwetsbaarheden
        return {w[:-4] + "heden"}
    if l.endswith("heden"):
        return {w[:-5] + "heid"}
    uit = set()
    if re.search(r"(?:er|(?<!e)el|(?<!e)em|en|ie|e)$", l):      # verwerker -> verwerkers, dienst -> diensten hieronder
        uit.add(w + "s")
        if l.endswith("e"):
            uit.add(w + "n")
        if re.search(r"(?:el|em)$", l):
            uit |= {w + "en", w + w[-1] + "en"}       # middel -> middelen
    elif re.search(r"[aiouy]$", l):
        uit.add(w + "'s")
    else:
        uit.add(w + "s"); uit.add(w + "en")
        stam = w[:-1] + "v" if re.search(r"[aeiou]f$", l) else w[:-1] + "z" if re.search(r"[aeiou]{2}s$", l) else w
        m = re.match(r"(.*[^aeiou])([aeiou])\2([^aeiou])$", stam, re.I)
        uit.add(m[1] + m[2] + m[3] + "en" if m else stam + "en")                  # lidstaat -> lidstaten
        if re.search(r"[^aeiou][aeiou][bdfgklmnprst]$", stam, re.I) and not re.search(r"(?:ig|ing|isch)$", l):
            uit.add(stam + stam[-1] + "en")                                          # net -> netten
    if re.search(r"[^s]s$", l) and not l.endswith("ens") and len(l) > 5:
        uit.add(w[:-1])                                                              # verwerkers -> verwerker
    if re.search(r"[^ei]en$", l) and len(w) > 6:
        stam = w[:-2]
        uit.add(stam)
        d = re.match(r"(.*)([^aeiou])\2$", stam, re.I)
        if d:
            uit = {d[1] + d[2]} | {x for x in uit if x != stam}                       # netten -> net
        v = re.match(r"(.*[^aeiou])([aeiou])([^aeiou])$", stam, re.I)
        if v and not (len(stam) > 3 and stam[-4].lower() in "aeiouy"):
            uit.add(v[1] + v[2] * 2 + v[3])                                         # lidstaten -> lidstaat
        if stam[-1] in "vz":
            uit.add(stam[:-1] + {"v": "f", "z": "s"}[stam[-1]])
    return uit - {w}

@functools.lru_cache(None)
def vormen(term, taal):
    """Het begrip met zijn enkelvoud of meervoud. Het hoofdwoord is het laatste woord voor het eerste voorzetsel."""
    ws = term.split(" ")
    k = next((i for i, w in enumerate(ws) if i and VOORZETSEL[taal].match(w.lower())), len(ws))
    h = k - 1
    uit = {term} | {" ".join(ws[:h] + [v] + ws[h + 1:]) for v in _woord(ws[h], taal)}
    if k < len(ws) - 1:       # "certificate for electronic signature": ook "certificates for electronic signatures"
        uit |= {" ".join(x.split(" ")[:-1] + [v]) for x in list(uit) for v in _woord(ws[-1], taal)}
    # "elektronisch identificatiemiddel", "elektronische identificatiemiddelen"
    if taal == "nl" and h > 0 and re.fullmatch(r"[a-zà-ÿ-]+", ws[h - 1]) and not VOORZETSEL["nl"].match(ws[h - 1]) and ws[h - 1] not in ("de", "het", "een", "en", "of"):
        bn = ws[h - 1]
        ander = bn[:-1] if re.search(r"[^e]e$", bn) else bn + "e" if BUIGT.search(bn) else None
        if ander:
            for v in list(uit):
                x = v.split(" "); x[h - 1] = ander; uit.add(" ".join(x))
                if ander == bn + "e":      # "geavanceerd elektronisch zegel", ook "geavanceerde elektronische zegel(s)"
                    uit.add(" ".join([w + "e" if BUIGT.search(w) else w for w in x[:h - 1]] + x[h - 1:]))
    return frozenset(uit)

# ---------- wat er om het woord heen staat ----------
def _woorden(naam, taal):
    return frozenset(w for rij in REGELS[naam][taal] for w in rij.split())
ERVOOR = {t: _woorden("ervoor", t) for t in TALEN}
ERNA_MEERVOUD = _woorden("erna_meervoud", "en")     # "undertakings use", maar niet "data use"
ERNA = {"en": _woorden("erna", "en"), "nl": None}      # in het Nederlands is een samenstelling een woord
WERKWOORD = _woorden("ook_werkwoord", "en")            # "to access", "to control": geen zelfstandig naamwoord
VAKWOORD = {t: _woorden("vakwoorden", t) for t in TALEN}
GEWOON_NL = _woorden("gewoon", "nl")
LANGER = {t: tuple(REGELS["langer"][t]) for t in TALEN}

ZINBEGIN = re.compile(r"(?:^|[.;:!?(\n‘“„—–]|^\s*\(?\w{1,4}\))\s*$")
VOORAF = re.compile(r"([\w’'-]+|[^\w\s])\s*$")
DAARNA = re.compile(r"\s*([\w’'-]+|[^\w\s])")

# een andere handeling met haar titel: "... of the European Parliament and of the Council of 27 April 2016 on the protection of ..."
VASTGESTELD = {"en": re.compile(r"(?:,? of (?:the )?(?:European Parliament(?:,)? and (?:of )?the Council|(?:European )?Council|(?:European )?Commission|European Central Bank))?(?:,? of \d{1,2} [A-Z][a-z]+ \d{4})?(?:\s*\(\d{1,2}\))?,? "
                                r"(?=(?:on|laying down|amending|concerning|establishing|implementing|supplementing|with regard to|as regards|regarding|relating to|repealing|setting (?:up|out)|creating|coordinating|introducing|providing) )"),
               "nl": re.compile(r"(?:,? van (?:het )?(?:Europees Parlement en (?:van )?de Raad|de (?:Europese )?(?:Raad|Commissie|Centrale Bank)))?(?:,? van \d{1,2} [a-z]+ \d{4})?(?:\s*\(\d{1,2}\))?,? "
                                r"(?=(?:betreffende|inzake|tot|met betrekking tot|over|houdende|ter|wat betreft|voor) )")}
# "Regulation (EU) 2016/679 on the processing of" is alleen een titel met de vaststeller of de datum ervoor, of een gerundium erachter
TITELEIND = re.compile(r"[;:]|\.(?:\s|$)|$")
MARKTEKEN = re.compile(r"\s*\{(?:fn|noot):[^}]*\}")
BWBLINK = re.compile("\ue000[^\ue001]*\ue001[^\ue002]*\ue002")
AANHALING = re.compile(r"‘[^‘’\n]{1,200}’(?!\w)|[“„][^“”„\n]{1,400}”|\"[^\"\n]{1,200}\"")
OPEN = {"en": re.compile(r"[‘“]"), "nl": re.compile(r"[“„]")}
OPDRACHT = {"en": re.compile(r"\b(?:is|are|shall be) (?:hereby )?(?:amended|replaced|inserted|added|deleted)\b|\bamended as follows\b"),
            "nl": re.compile(r"\b(?:wordt|worden) (?:als volgt )?(?:gewijzigd|vervangen|ingevoegd|toegevoegd|geschrapt)\b")}
ELDERS = {"en": re.compile(r"(?:,? (?:(?:that|which|who) (?:is|are|has been|have been) )?(?:as )?(?:defined|referred to|laid down|set out|specified|provided for|listed|mentioned|designated|established|appointed|identified|notified|covered|regulated|authorised|accredited|recognised|exempted)(?: as [\w -]{3,40}?)? (?:in|by|under|pursuant to|in accordance with|for the purposes of)|,? (?:within|in) the (?:meaning|sense) of|,? (?:under|pursuant to|falling (?:under|within)(?: the scope of)?))\b"),
          "nl": re.compile(r"(?:,? (?:als |zoals |in de zin )?(?:gedefinieerd|bedoeld|omschreven|vastgesteld|aangewezen|genoemd|vermeld|erkend|opgericht|ingesteld|geregeld|vrijgesteld)(?: als [\w -]{3,40}?)? (?:in|bij|krachtens|op grond van|overeenkomstig|uit hoofde van|onder|volgens)|,? in de zin van|,? (?:uit hoofde van|krachtens|op grond van|die onder))\b")}
DIE = {"en": re.compile(r"\b(?:that|those|the said) (?:Implementing |Delegated |Framework )?(?:Regulations?|Directives?|Decisions?)\b"),
       "nl": re.compile(r"\b(?:die|dat) (?:uitvoerings|gedelegeerde )?(?:verordening(?:en)?|richtlijn(?:en)?|besluit(?:en)?)\b")}

class Plat:
    """Een stuk tekst zonder noten en linktekens, met per teken de plaats in de oorspronkelijke tekst."""
    def __init__(s, t, bezet=()):
        s.bron, uit, plek, i, noten, dicht = t, [], [], 0, [], []
        weg = [(m.start(), m.end(), "noot") for m in MARKTEKEN.finditer(t)]
        for m in BWBLINK.finditer(t):
            k = t.index("\ue001", m.start())
            weg += [(m.start(), k + 1, ""), (m.end() - 1, m.end(), "")]
            dicht.append((m.start(), m.end()))
        n = 0
        for b, e, soort in sorted(weg):
            uit.append(t[i:b]); plek.extend(range(i, b)); n += b - i; i = e
            if soort:
                noten.append(n)
        uit.append(t[i:]); plek.extend(range(i, len(t) + 1))
        s.t, s.plek, s.noten = "".join(uit).replace("\xa0", " "), plek, noten
        s.dicht = []     # (begin, eind): hier komt geen markering
        for b, e in list(bezet) + dicht:
            pb = next((j for j, p in enumerate(plek) if p >= b), len(s.t))
            pe = next((j for j, p in enumerate(plek) if p >= e), len(s.t))
            s.dicht.append((pb, pe))

    def einde(s, e):
        """De plaats in de bron vlak na teken e - 1."""
        return s.plek[e - 1] + 1

WERKWOORDEN = re.compile(r"\b(?:shall|should|must|may|is|are|was|has|have|applies|apply|provides?|lays|requires?|moet|moeten|dient|dienen|zijn|geldt|gelden|wordt|worden|voorziet|bevat|heeft|kan|kunnen|mag|mogen)\b")

def _titels(p, taal):
    """Van de naam van een handeling tot het eind van haar titel: de voetnoot, of het eind van de zin. Zonder vaststeller of datum
    ("Regulation (EU) 2016/679 on ...") tot het eerste werkwoord."""
    for m in links.NAAM[taal].finditer(p.t):
        v = VASTGESTELD[taal].match(p.t, m.end())
        if not v:
            continue
        eind = TITELEIND.search(p.t, v.end()).start()
        noot = next((n for n in p.noten if n > v.end()), None)
        if noot is not None and noot < v.end() + 500:
            eind = min(eind, noot) if v.group(0).strip(" ,") else eind
        if not v.group(0).strip(" ,"):
            w = WERKWOORDEN.search(p.t, v.end(), eind)
            eind = w.start() if w else eind
        yield m.start(), eind

def _elders(p, e, taal):
    """Volgt er vlak na het begrip 'as defined in' of 'pursuant to' met een andere wet?"""
    m = ELDERS[taal].match(p.t, e)
    if not m:
        return False
    zin = re.split(r"[;:]|\.\s", p.t[m.end():m.end() + 140])[0]
    # het eerste wat genoemd wordt telt: "referred to in Article 5 of this Regulation and in Directive ..." is deze wet
    eigen = re.search(r"\b(?:this|deze|dit) (?:[A-Z]\w+ )?(?:Regulation|Directive|Decision|verordening|richtlijn|besluit|Chapter|hoofdstuk|Article|artikel|paragraph|lid)\b", zin)
    ander = min([x.start() for x in [links.NAAM[taal].search(zin), DIE[taal].search(zin), re.search(r"\b(?:national|Union|nationaal|nationale|lidstatelijke?|Unie)(?:-? (?:and|or|en|of) \w+)?[- ]?(?:law|recht|wetgeving)\b|\b(?:VWEU|TFEU|Treaty|Verdrag|Convention)\b", zin)] if x] or [999])
    return ander < (eigen.start() if eigen else 999)

@functools.lru_cache(None)
def _klein(term):
    return term.lower().replace("’", "'")

class Lijst:
    """De begrippen die op een plek gelden. defs: [{"k": sleutel, "en": term, "nl": term, "wet": sleutel in definities.json, "geldt": bereik}]; de
    eerste wint als een vorm bij twee begrippen past."""
    def __init__(s, defs):
        s.defs, s.per, s.re, s.regels = defs, {}, {}, {}
        dubbel = set()
        for taal in TALEN:
            per = {}
            for i, d in enumerate(defs):
                if d.get(taal) and len(d[taal]) > 3:
                    x = per.setdefault(_klein(d[taal]), i)
                    # twee keer gedefinieerd met hetzelfde bereik (een fout in de bron): niet te zeggen welke het is
                    if x is not None and x != i and (defs[x].get("geldt"), defs[x].get("bron")) == (d.get("geldt"), d.get("bron")):
                        per[_klein(d[taal])] = None; dubbel |= {(taal, x), (taal, i)}
            for i, d in enumerate(defs):         # een vorm die zelf is gedefinieerd, blijft bij dat begrip
                if d.get(taal) and len(d[taal]) > 3:
                    for v in vormen(d[taal], taal):
                        per.setdefault(_klein(v), None if (taal, i) in dubbel else i)
            for x in LANGER[taal]:               # langere uitdrukkingen die een ander begrip zijn: None
                for v in vormen(x, taal):
                    per.setdefault(_klein(v), None)
            s.per[taal] = per
            rij = sorted(per, key=len, reverse=True)
            s.re[taal] = re.compile(r"(?<![\w'’-])(?=((?:" + "|".join(re.escape(x).replace("'", "['’]").replace(r"\ ", r"\s+") for x in rij) + r")(?![\w-])))", re.I) if any(v is not None for v in per.values()) else None
        # een gewoon woord: een woord, geen vakwoord, en in het Nederlands geen lange samenstelling ("vertrouwensdienst")
        s.gewoon = {t: [bool(d.get(t)) and " " not in d[t] and _klein(d[t]) not in VAKWOORD[t] and not (t == "nl" and len(d[t]) > 13 and _klein(d[t]) not in GEWOON_NL) and not s.regel(i, t).get("vakwoord") for i, d in enumerate(defs)] for t in TALEN}

    def regel(s, i, taal):
        if (i, taal) not in s.regels:
            d = s.defs[i]; r = {}
            for wet in ("*", d.get("wet")):          # de regels van de wet komen bij die voor alle wetten
                x = REGELS["begrippen"].get(wet, {}).get(taal, {}).get(_klein(d[taal]), {})
                r = {**r, **x, "niet": r.get("niet", []) + x.get("niet", [])}
            s.regels[i, taal] = {k: [re.compile(x) for x in v] if k in ("alleen", "niet") else v for k, v in r.items()}
        return s.regels[i, taal]

    def vindplaatsen(s, p, taal):
        """Elke plek in de tekst met een vorm van een begrip, het langste eerst: (begin, eind, nummer van het begrip)."""
        if s.re[taal] is None:
            return []
        uit, eind = [], 0
        for m in s.re[taal].finditer(p.t):      # op elke plek het langste begrip; wat daar binnen valt, telt niet
            if m.end(1) > eind:
                eind = m.end(1)
                uit.append((m.start(1), m.end(1), s.per[taal].get(_klein(re.sub(r"\s+", " ", m.group(1))))))
        # "ernstig incident dat gevolgen heeft voor ...": overlappen er twee, dan het begrip van deze wet
        return [x for x in uit if x[2] is not None and not any(y[2] is not None and y is not x and y[0] < x[1] and x[0] < y[1] and y[1] - y[0] > x[1] - x[0] for y in uit)]

def _schrijfwijze(term, woord, begin):
    """Een hoofdletter die het begrip niet heeft, is een naam ("Digital Service Act"), behalve aan het begin van een zin. Andersom ook."""
    tw, ww = term.split(" "), re.split(r"\s+", woord)
    if len(tw) != len(ww):
        return False
    for n, (a, b) in enumerate(zip(tw, ww)):
        if a[:1].isupper() != b[:1].isupper() and not (n == 0 and (begin or len(tw) > 1 and a[:1].isupper() and not a[1:2].isupper())):
            return False
        if len(a) > 1 and len(b) > 1 and a[1:2].isupper() != b[1:2].isupper():
            return False
    return True

def _zeker(lijst, p, b, e, i, taal, eigen):
    """Is het woord op deze plek zeker dit begrip? Zonder de vergelijking met de andere taal."""
    if any(b < y and e > x for x, y in p.dicht) or i in eigen:
        return False
    d = lijst.defs[i]
    term, woord = d[taal], p.t[b:e]
    voor, na = p.t[:b], p.t[e:]
    if not _schrijfwijze(term, woord, bool(ZINBEGIN.search(voor))):
        return False
    if na[:1] == "/" or voor[-1:] == "/" or re.match(r"['’][a-z]{0,2}\w", na) and not re.match(r"['’]s\b", na):
        return False
    if _elders(p, e, taal):
        return False
    r = lijst.regel(i, taal)
    if r.get("nooit"):
        return False
    om = voor[-120:] + "⟦" + woord + "⟧" + na[:120]
    if any(x.search(om) for x in r.get("niet", ())):
        return False
    if "alleen" in r and not any(x.search(om) for x in r["alleen"]):
        return False
    if taal == "en" and re.match(r"\s+(?:providers?|holders?)\b", na):     # "qualified trust services provider", "trade secrets holder"
        return False
    if not lijst.gewoon[taal][i]:
        return True
    v, n = VOORAF.search(voor), DAARNA.match(na)
    v, n = v.group(1).lower() if v and not ZINBEGIN.search(voor) else "", n.group(1).lower() if n else ""
    if taal == "en":
        if woord.lower() in WERKWOORD and v in ("to", "not", "shall", "may", "should", "can", "could", "will", "would", "must", "who", "they", "we"):
            return False
        if (woord.lower() in WERKWOORD or woord.lower().rstrip("s") in WERKWOORD) and not re.match(r"\s*the \w+ of which", na) and n in ("a", "an", "the", "any", "its", "their", "his", "this", "these", "such", "all", "each"):
            return False         # "obligations that risk a significant increase"
        n = re.sub(r"^['’]s$", "", n)
    if v[-1:] in ("'", "’", "”", '"'):
        return False
    if v and v[-1:].isalnum() and v not in ERVOOR[taal] and not v.isdigit():
        return False
    return not (ERNA[taal] is not None and n and n[-1:].isalnum() and n not in ERNA[taal] and not (n in ERNA_MEERVOUD and woord.lower().endswith("s")))

def markeer(lijst, paar, eigen=None):
    """De zekere markeringen in een lid of overweging. paar: {"en": [Plat, ...], "nl": [Plat, ...]}, een per segment; een taal mag
    ontbreken. eigen: per taal en segment de begrippen die daar zelf worden gedefinieerd. Geeft {"en": [[(begin, eind, sleutel)],
    ...], "nl": ...} met plaatsen in de oorspronkelijke tekst; alle zekere plekken, niet alleen de eerste."""
    eigen = eigen or {}
    gevonden, uit = {}, {}
    for taal, ps in paar.items():
        citaat, rij = False, []
        opdracht = False
        for p in ps:
            p.dicht += [m.span() for m in AANHALING.finditer(p.t)] + list(_titels(p, taal))
            opdracht = opdracht or bool(OPDRACHT[taal].search(p.t))
            if opdracht:       # nieuwe tekst voor een andere wet: alles vanaf het aanhalingsteken tot het sluitteken
                b0 = 0 if citaat else None
                for m in re.finditer(r"[‘“„]|[’”](?!\w)", p.t):
                    if m.group(0) in "‘“„":
                        b0 = m.start() if b0 is None else b0
                    elif b0 is not None:
                        p.dicht.append((b0, m.end())); b0 = None
                if b0 is not None:
                    p.dicht.append((b0, len(p.t)))
                citaat = b0 is not None
            rij.append(lijst.vindplaatsen(p, taal))
        gevonden[taal] = rij
    for taal, ps in paar.items():
        uit[taal] = []
        ander = gevonden.get(ANDER[taal])
        gelijk = ander is not None and len(ander) == len(ps)
        for j, p in enumerate(ps):
            goed = []
            for b, e, i in gevonden[taal][j]:
                zelf = (eigen.get(taal) or {}).get(j) or ()
                if not _zeker(lijst, p, b, e, i, taal, zelf):
                    continue
                d, r = lijst.defs[i], lijst.regel(i, taal)
                if ander is not None and d.get(ANDER[taal]) and (" " not in d[taal] or r.get("paar")):
                    hier = sum(1 for x in gevonden[taal][j] if x[2] == i) if gelijk else sum(1 for s in gevonden[taal] for x in s if x[2] == i)
                    daar = sum(1 for x in ander[j] if x[2] == i) if gelijk else sum(1 for s in ander for x in s if x[2] == i)
                    if not daar or lijst.gewoon[taal][i] and hier > daar:
                        continue
                goed.append((p.plek[b], p.einde(e), d["k"]))
            uit[taal].append(goed)
    return uit

# ---------- bereik ----------
BEREIK = {"en": re.compile(r"\bfor the purposes? of this (Chapter|Section|Title|Part|Article|Annex|paragraph)\b", re.I),
          "nl": re.compile(r"\b(?:voor de toepassing van|in) (?:dit|deze) (hoofdstuk|afdeling|titel|deel|artikel|bijlage|lid)\b", re.I)}
NIVEAU = {"part": 0, "deel": 0, "title": 1, "titel": 1, "chapter": 2, "hoofdstuk": 2, "section": 3, "afdeling": 3}

def bereik(aanhef, taal, eenheid, indeling):
    """Waar gelden de definities die na deze aanhef staan? None: de hele handeling. Anders de eenheden waarvoor ze gelden; leeg als dat
    niet is vast te stellen (dan nergens een markering). indeling: de koppen uit naar_lezer.py."""
    m = BEREIK[taal].search(aanhef)
    if not m:
        return None
    w = m.group(1).lower()
    if w not in NIVEAU:
        return frozenset([eenheid]) if w not in ("paragraph", "lid") else frozenset()
    for k in indeling:
        if k["niveau"] == NIVEAU[w] and eenheid in k["items"]:
            return frozenset(k["items"])
    return frozenset()
