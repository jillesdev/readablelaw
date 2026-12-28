#!/usr/bin/env python3
"""Herkent de verwijzingen in de wettekst en bepaalt bij het bouwen waarheen ze gaan. Bij twijfel geen link.

Gebruikt door lezer/bouw_lezer.py (algemene lezer), naar_interface.py en handelingen_naar_interface.py (de eIDAS-
pagina) en verwijzingen.py (verbanden.json). De tekst blijft ongewijzigd: een link is een begin en eind in de tekst
met een doel.

- ontleed(tekst, taal): wat er in één stuk tekst staat, zonder context: genoemde handelingen, en verwijzingen naar
  artikelen en bijlagen met wat er direct achter staat ("van Verordening (EU) 2016/679", "van die richtlijn", "PIPA").
- verwijzingen(leden, taal, stuk): dezelfde verwijzingen met het document waar ze over gaan. Kijkt naar de hele
  bepaling: eerdere zinnen van het lid ("die verordening"), de aanhef van een opsomming, wijzigingsopdrachten.
- vergelijk(en, nl): spreken het Engels en het Nederlands van hetzelfde lid elkaar tegen over de wet, dan vervalt
  de verwijzing in beide talen.
- Adressen: het adres op EUR-Lex (het adres op de site: lezer/lezer_links.py en de twee eIDAS-scripts). Alleen met een CELEX-nummer dat volgens celex_bekend.json
  bestaat (nagekeken bij Cellar); een onbekend nummer geeft geen link en een melding.
Getest in test_omzetten.py. Zie de README, "Links in de tekst".
"""
import functools, json, os, re

HIER = os.path.dirname(os.path.abspath(__file__))

LAT = ["bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies", "undecies", "duodecies", "terdecies",
       "quaterdecies", "quindecies", "sexdecies", "septdecies", "octodecies", "novodecies", "vicies", "unvicies", "duovicies", "tervicies",
       "quatervicies"]
LETTER = {w: chr(97 + i) for i, w in enumerate(LAT)}
LATRE = "|".join(sorted(LAT, key=len, reverse=True))   # langste eerst: terdecies voor ter

# ---------- genoemde handelingen ----------
EURO = r"(?:EU|EC|EEC|EG|EEG|Euratom|ECSC|EGKS|JHA|JBZ|CFSP|GBVB)"
NUMMER = (rf"(?:\(\s*{EURO}(?:, {EURO})*\s*\)\s*(?P<no{{i}}>No\.? ?|[Nn]r\. ?)?(?P<a{{i}}>\d{{{{1,4}}}})/(?P<b{{i}}>\d{{{{1,4}}}})(?:/{EURO}\b)?"
          rf"|(?P<no2{{i}}>No\.? |nr\. )?(?P<c{{i}}>\d{{{{1,4}}}})/(?P<d{{i}}>\d{{{{1,4}}}})(?:/{EURO}\b(?:, {EURO}\b)*)?)(?!/?\d)")
SOORT = {"en": {"regulation": "R", "directive": "L", "decision": "D", "recommendation": "H"},
         "nl": {"verordening": "R", "richtlijn": "L", "besluit": "D", "beschikking": "D", "aanbeveling": "H"}}
WOORD = {"en": r"(?P<soort>[Rr]egulation|[Dd]irective|[Dd]ecision|[Rr]ecommendation)(?P<meer>s)?",
         "nl": r"(?P<soort>[Vv]erordening|[Rr]ichtlijn|[Bb]esluit|[Bb]eschikking|[Aa]anbeveling)(?P<meer>en)?"}
VOOR = {"en": r"(?:(?:European Parliament and Council|Commission|Council|ECB) )?(?:(?P<bij>[Ii]mplementing|[Dd]elegated|[Ff]ramework) )?",
        "nl": r"(?:(?P<bij>[Uu]itvoerings|[Gg]edelegeerde? |[Kk]ader))?"}
NAAM = {t: re.compile(r"(?<![A-Za-zÀ-ÿ])" + VOOR[t] + WOORD[t]
                      + (r"(?: of the (?:Commission|Council|European Parliament and of the Council))?" if t == "en" else r"(?: van (?:de|het) (?:Commissie|Raad))?")
                      + r"\s?" + NUMMER.format(i="")) for t in ("en", "nl")}
VOLGEND = re.compile(r"(?:,| and| or| en| of)+ (?:of |van )?" + NUMMER.format(i=""))   # nog een nummer na "Regulations (EU) 2016/679"
# een naam die een link krijgt: dezelfde vormen (en dezelfde linktekst) als altijd
NAAMLINK = {"en": re.compile(r"\b(?:Regulation|Directive|Decision) (?:\((?:EU|EC|EU, Euratom)\) (?:No )?\d{1,4}/\d{1,4}|\d{4}/\d{1,4}/(?:EU|EC|EEC)\b)"),
            "nl": re.compile(r"\b(?:Verordening|Richtlijn|Besluit) (?:\((?:EU|EG)\) (?:nr\. )?\d{1,4}/\d{1,4}|\d{4}/\d{1,4}/(?:EU|EG|EEG)\b)")}

def _jaar(x):
    return (len(x) == 4 and 1950 <= int(x) <= 2099) or (len(x) == 2 and int(x) >= 50)

def celex(letter, a, b, nr_eerst):
    """CELEX-nummer uit de twee getallen van een naam. Met 'No' of 'nr.' staat het nummer voor het jaar (765/2008, 2913/92),
    zonder staat het jaar vooraan (2016/679, 95/46). None als er geen jaar in te vinden is."""
    if nr_eerst:
        jaar, nr = (b, a) if _jaar(b) else (a, b)
    else:
        jaar, nr = (a, b) if _jaar(a) else (b, a)
    if not _jaar(jaar):
        return None
    return f"3{jaar if len(jaar) == 4 else '19' + jaar}{letter}{int(nr):04d}"

def _celex_uit(m, letter):
    a, b = (m["a"], m["b"]) if m["a"] else (m["c"], m["d"])
    return celex(letter, a, b, bool(m["no"] or m["no2"]))

def _letter(m, taal):
    if m["bij"] and m["bij"].lower() in ("framework", "kader"):
        return "F"
    return SOORT[taal][m["soort"].lower()]

# ---------- verdragen ----------
VERDRAG = {
    "en": [("12016P", r"(?:the )?Charter(?! of the United| for )(?: of Fundamental Rights(?: of the European Union)?)?"),
           ("12016E", r"(?:the )?(?:TFEU\b|Treaty on the Functioning of the European Union)"),
           ("12016M", r"(?:the )?(?:TEU\b|Treaty on European Union)")],
    "nl": [("12016P", r"(?:het )?Handvest(?! van de Verenigde)(?: van de grondrechten(?: van de Europese Unie)?)?"),
           ("12016E", r"(?:het )?(?:VWEU\b|Verdrag betreffende de [Ww]erking van de Europese Unie)"),
           ("12016M", r"(?:het )?(?:VEU\b|Verdrag betreffende de Europese Unie)")]}
VERDRAG = {t: [(c, re.compile(p)) for c, p in v] for t, v in VERDRAG.items()}
VERDRAG_LOS = {t: [(c, re.compile(r"(?<![\w-])" + p.pattern)) for c, p in v] for t, v in VERDRAG.items()}

# ---------- artikelen en bijlagen, met wat er in een verwijzing tussen kan staan ----------
KOP = {"en": re.compile(r"\b(?P<w>Articles?) (?P<n>\d+[a-z]{0,2}\b(?!/))(?P<lid>(?:\(\d+[a-z]?\))?)"),
       "nl": re.compile(rf"\b(?P<w>[Aa]rtikel(?:en)?|ARTIKEL(?:EN)?) (?P<n>\d+(?: ?(?:{LATRE})\b|[a-z]\b)?(?![\w/]))(?P<lid>(?:, lid \d+(?: ?(?:{LATRE})\b)?)?)")}
MEER = {"en": re.compile(r"(?:, | and | or )(?P<n>\d+[a-z]?\b(?!/))(?P<lid>(?:\(\d+[a-z]?\))?)"),
        "nl": re.compile(rf"(?:, | en | of )(?P<n>\d+(?: (?:{LATRE})\b)?(?![\w/)]))(?P<lid>(?:, lid \d+(?: (?:{LATRE})\b)?)?)")}
BIJLAGE = {"en": re.compile(r"\bAnnex (?P<n>[IVXL]+)\b"),
           "nl": re.compile(rf"\b(?:[Bb]ijlage|BIJLAGE) (?P<n>[IVXL]+\b(?: (?:{LATRE})\b)?)")}
RANG = {"en": r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last",
        "nl": r"eerste|tweede|derde|vierde|vijfde|zesde|zevende|achtste|negende|tiende|laatste"}
STAART = {
    "en": re.compile(r"(?:\s+|,|\(\w{1,5}\)|/(?=\()|\d+[a-z]{0,2}\b(?!/)|(?:sub-?)?paragraphs?\b|(?:sub-?)?points?\b|(?:" + RANG["en"] + r")\b|and\b|to(?= (?:\(|\d|Article|Annex))|or\b|as well as\b|"
                     r"respectively\b|in some Member States\b|but(?= not (?:point|paragraph))|not(?= (?:point|paragraph))|-(?=\()|(?:Parts?|Titles?|Chapters?|Sections?|Annex(?:es)?) (?:[IVXL]+|\d+)[a-z]?\b|sentences?\b|indents?\b|Articles?(?= \d)|of(?= Articles? \d)|(?:the )?introductory (?:part|wording|phrase|sentence)\b|the(?= (?:" + RANG["en"] + r")\b)|"
                     r"[ivx]+\b|[a-z](?=\)))*"),
    "nl": re.compile(rf"(?:\s+|,|\(\w{{1,5}}\)|/(?=\()|\b\w{{1,5}}\)|\d+[a-z]?\b(?!/)|(?:{LATRE})\b|leden\b|lid\b|(?:sub)?punten\b|(?:sub)?punt\b|onder\b|onderdelen\b|onderdeel\b|alinea[’']?s?\b|(?:{RANG['nl']})\b|"
                     r"en\b|tot(?= (?:en met |\d|punt|lid))|met(?= (?:\d|punt|lid|\w\)))|of(?! van)\b|alsmede\b|evenals\b|respectievelijk\b|in sommige lidstaten\b|maar(?= niet (?:punt|lid|onder))|niet(?= (?:punt|lid|onder))|(?:deel|delen|titels?|hoofdstuk(?:ken)?|afdeling(?:en)?|bijlagen?) (?:[IVXL]+|\d+)\b|streepjes?\b|zin\b|zinnen\b|(?:de )?aanhef\b|[Aa]rtikel(?:en)?(?= \d)|de(?= artikelen \d)|"
                     rf"van(?= (?:de )?artikel(?:en)? \d)|(?:de )?(?=(?:{RANG['nl']})\b)|[a-z](?=[,)]| en | van | tot | (?:{LATRE})\b)|[ivx]+\b)*")}
STAART_BIJLAGE = {
    "en": re.compile(r"(?:\s+|,|\(\w{1,5}\)|(?:[Ss]ections?|[Pp]arts?|[Cc]hapters?|[Tt]ables?|[Pp]oints?|paragraphs?|letters?)\b|\d+(?:\.\d+)*\b|Annex(?:es)?\b|[IVXL]+[a-z]?\b|[A-Z]\b|and\b|or\b|to(?= (?:\(|\d|[IVXL]+\b))|(?:" + RANG["en"] + r")\b|indents?\b|subparagraphs?\b)*"),
    "nl": re.compile(rf"(?:\s+|,|\(\w{{1,5}}\)|\b\w{{1,4}}\)|(?:deel|delen|afdeling|afdelingen|hoofdstuk|tabel|punt|punten|lid|leden|onder|rubriek)\b|\d+(?:\.\d+)*\b|bijlagen?\b|[IVXL]+\b|(?:{LATRE})\b|[A-Z]\b|en\b|of\b|tot en met\b|(?:{RANG['nl']})\b|streepje\b|alinea\b)*")}

# ---------- het document achter een verwijzing ----------
DIT = {"en": re.compile(r"(?:this|the present) (?:(?:Implementing|Delegated|Framework) )?(Regulation|Directive|Decision|Recommendation)\b"),
       "nl": re.compile(r"(?:deze|dit|de onderhavige|het onderhavige|onderhavige?) (?:uitvoerings|gedelegeerde )?(verordening|richtlijn|besluit|beschikking|aanbeveling)\b", re.I)}
DIE = {"en": re.compile(r"(?:that|the said|the same|the latter|the aforementioned|the abovementioned|the above-mentioned) (?:(Implementing|Delegated|Framework) )?([Rr]egulation|[Dd]irective|[Dd]ecision|[Rr]ecommendation)\b"),
       "nl": re.compile(r"(?:die|dat|(?:de |het )?(?:genoemde?|voornoemde?|bovengenoemde?|bovenvermelde?|laatstgenoemde?|eerdergenoemde?)|dezelfde|hetzelfde|laatstbedoelde?) (uitvoerings|gedelegeerde )?(verordening|richtlijn|besluit|beschikking|aanbeveling)\b", re.I)}
DAARVAN = {"en": re.compile(r"[\s,]*thereof\b"), "nl": re.compile(r"[\s,]*(?:daarvan|ervan)\b")}
DELEN = re.compile(r"\b(?:and|or|en|of) (?:any |een )?(?:parts?|delen|deel)\Z")    # "Annex VII or parts thereof": de delen van de bijlage zelf
BIJLAGE_DAARBIJ = re.compile(r"\s*(?:de |het )?(?:bijlagen?|aanhangsel) (?:daarbij|daarvan|ervan|erbij)\b")    # "Artikel 5 en de bijlage daarbij"
VZ = {"en": re.compile(r"\s*(?:\([a-z][^()]{4,120}\)\s*)?(of|in)\s+"), "nl": re.compile(r"\s*(?:\([a-z][^()]{4,120}\)\s*)?(van)\s+")}
VZ_BIJLAGE = {"en": re.compile(r"\s*(of|in|to)\s+"), "nl": re.compile(r"\s*(van|bij)\s+")}
VAN_BIJLAGE = {"en": re.compile(r"(?:the )?(?:Annex(?:es)?(?: [IVXL]+[a-z]?\b)?|Appendix) (?:to|of) "),
               "nl": re.compile(rf"(?:de )?bijlagen?(?: [IVXL]+\b(?: (?:{LATRE})\b)?)? (?:bij|van) ", re.I)}
# een indeling of instelling na het voorzetsel: dan hoort er geen document achter
GEEN_DOC = {"en": re.compile(r"(?:the |a |an |each |any |such |its |their )?(?:Member States?|Union|Commission|Council\b(?! Reg| Dir| Dec| Fra| Rec)|European Parliament|European Union|Board|Agency|Authority|ENISA|Office|Court|Chapters?|Titles?|Sections?)\b"),
            "nl": re.compile(r"(?:de |het |een |elke |zijn |haar |hun )?(?:lidstat?en?|Unie|Commissie|Raad|Europees Parlement|Europese Unie|Agentschap|Autoriteit|Enisa|Hof)\b")}
DOCWOORD = {"en": re.compile(r"(?:the |this |that |these |those |its |their )?(?:[\w’-]+ ){0,3}?(?:[Aa]nnex(?:es)?|[Aa]ppendix|[Aa]greement|[Cc]onvention|[Ss]tatutes?|[Ll]aw|Laws|[Aa]ct|Acts|[Cc]ode|Rules|[Pp]rotocol|[Tt]reat(?:y|ies)|[Pp]rinciples|[Cc]harter|[Cc]onstitution|[Dd]ecree|[Cc]lauses?|[Rr]egulations?|[Dd]irectives?|[Dd]ecision|[Rr]ecommendation|[Oo]rder|[Oo]rdinance|[Cc]onditions of [Ee]mployment|[Gg]uidelines|[Ss]chedule)\b"),
            "nl": re.compile(r"(?:de |het |deze |dit |die |dat |zijn |hun )?(?:[\w’-]+ ){0,3}?(?:\w*(?:bijlagen?|aanhangsel|overeenkomst|verdrag(?:en)?|statuten|statuut|wet|wetboek|grondwet|decreet|reglement|protocol|beginselen|handvest|verordening(?:en)?|richtlijn(?:en)?|richtsnoeren|beschikking|besluit|aanbeveling|voorschriften|gedragscode|regeling|code|act|law))\b(?! in kennis)", re.I)}
ANDERWOORD = {"en": re.compile(r"\s*(?:(?:[A-Z][\w-]*[A-Z][\w-]*|(?:[A-Z][\w’-]+ (?:(?:and|of|on|for|the|to) )*){1,8}(?:Act|Code|Law|Decree|Rules|Constitution|Regulation|Ordinance|Order))\b|(?:Act|Law|Code|Decree|Rules|Regulation|Directive|Decision)\b|§)"),
              "nl": re.compile(r"\s*(?:[A-Z][\w-]*[A-Z][\w-]*\b|(?:Wet|Grondwet|Wetboek|Decreet|Reglement)\b|[\w-]+-(?:wet|uitvoeringsdecreet)\b)")}
# afkortingen met hoofdletters die geen document zijn ("overeenkomstig artikel 8 ICT-…")
GEEN_AFK = re.compile(r"\s*(?:EU|BEREC|ADCO|EBA|ESMA|EIOPA|ICT|ENISA|CSIRT|EER|EEA|AI|EUDI|ID|IT|ECB|ESA|ETA|QTSP|TSP|PID|EUCC|CE|SME|kmo|EDPB|EDPS|EBDI|EHDS|EDIB|ERGA|API|URL|DORA|CVD|NCCS|NCA|CCB|TLPT)\b")

EN_VERDER = {"en": re.compile(r"\b(?:and|or)\Z"), "nl": re.compile(r"\b(?:en|of)\Z")}

def _doc(t, pos, taal, bijlage=False):
    """Wat er op pos over het document staat: ('kaal',), ('dit', letter), ('die', letter, bijwoord), ('celex', nummer),
    ('meer',) bij meer dan een document tegelijk, ('verdrag', '12016P'), ('ander',) of ('daarvan',)."""
    if t[pos - 1:pos] in (",", " "):
        pos = len(t[:pos].rstrip(" ,"))
    m = DAARVAN[taal].match(t, pos)
    if m:
        return ("kaal",) if DELEN.search(t, 0, pos) else ("daarvan",)
    if taal == "nl" and EN_VERDER[taal].search(t, 0, pos) and BIJLAGE_DAARBIJ.match(t, pos):
        return ("daarvan",)
    if bijlage and re.compile(r"\s*(?:thereto|daarbij)\b").match(t, pos):
        return ("daarvan",)
    if EN_VERDER[taal].search(t, 0, pos):    # "pursuant to Article 72(2), and of ...": wat volgt, hoort niet bij het artikel
        return ("kaal",)
    m = re.compile(r"[\s,]*").match(t, pos)
    na = m.end()
    v = (VZ_BIJLAGE if bijlage else VZ)[taal].match(t, na)
    if not v:
        if not bijlage:             # "Article 2 to this Regulation"
            d = re.compile(r"(?:to|bij)\s+").match(t, na)
            d = d and DIT[taal].match(t, d.end())
            if d:
                return ("dit", SOORT[taal][d.group(1).lower()])
        # zonder voorzetsel: "Article 8(3) Directive (EU) 2022/2555", "artikel 114 VWEU", "Article 8 CPPA", "Article 12-2"
        if re.compile(r"-\d").match(t, pos) or (na == pos and re.compile(r"[-§]\w").match(t, pos)):
            return ("ander",)
        n = NAAM[taal].match(t, na)
        if n and na > pos:          # met een komma ertussen ("..., Regulation (EU) 2016/679 shall apply") is het niet zeker
            return _genoemd(t, n, taal) if "," not in t[pos:na] else ("ander",)
        for c, p in VERDRAG[taal]:
            if p.match(t, na) and na > pos:
                return ("verdrag", c)
        if ANDERWOORD[taal].match(t, pos) and not GEEN_AFK.match(t, pos) and not GEEN_DOC[taal].match(t, na):
            return ("ander",)
        return ("kaal",)
    p = v.end()
    vz = v.group(1)
    b = VAN_BIJLAGE[taal].match(t, p)
    if b:
        d = _na_vz(t, b.end(), taal, vz)
        # "Article 3(4) of the Annex to that Recommendation": alleen een bijlage van een met nummer genoemde handeling is zeker
        return d if d[0] == "celex" else ("ander",)
    d = _na_vz(t, p, taal, vz)
    return ("kaal",) if vz == "in" and d[0] not in ("celex", "dit", "verdrag") else d

def _genoemd(t, n, taal):
    if n["meer"] or not _celex_uit(n, "R"):
        return ("meer",) if n["meer"] else ("ander",)
    # "Richtlijn (EU) 2016/680 en van Verordening ...": het artikel hoort bij twee handelingen
    na = t[n.end():n.end() + 90]
    if re.match(r"/(?:Regulation|Directive|Decision|Verordening|Richtlijn|Besluit)", na):
        return ("meer",)
    if re.match(r"(?: van het Europees Parlement en de Raad| of the European Parliament and of the Council)? (?:and|or) of (?:Commission |Council |Implementing |Delegated )*(?:Regulation|Directive|Decision)\b" if taal == "en"
                else r"(?: van het Europees Parlement en de Raad)? (?:en|of) van (?:Uitvoerings|Gedelegeerde )?(?:Verordening|Richtlijn|Besluit)", na, re.I):
        return ("meer",)
    return ("celex", _celex_uit(n, _letter(n, taal)))

def _na_vz(t, p, taal, vz):
    m = DIT[taal].match(t, p)
    if m:
        return ("dit", SOORT[taal][m.group(1).lower()])
    m = DIE[taal].match(t, p)
    if m and not re.compile(rf"\s?\({EURO}\)").match(t, m.end()):   # "of that Regulation (EU) No 910/2014" noemt het nummer
        return ("die", SOORT[taal][m.group(2).lower()], (m.group(1) or "").strip().lower())
    lw = re.compile(r"(?:the |that |de |het |die |dat )?").match(t, p).end()
    n = NAAM[taal].match(t, lw)
    if n:
        return _genoemd(t, n, taal)
    for c, pat in VERDRAG[taal]:
        if pat.match(t, p):
            return ("verdrag", c)
    if re.compile(r"(?:this|that|the same|the|dit|dat|het) (?:Article|Chapter|Title|Section|paragraph|artikel|hoofdstuk|lid)\b", re.I).match(t, p):
        return ("kaal",)
    if GEEN_DOC[taal].match(t, p):
        return ("kaal",)
    if DOCWOORD[taal].match(t, p):
        return ("ander",)
    if re.compile(r"(?:the |de |het )?[A-Z]").match(t, p):
        return ("ander",)
    return ("kaal",)

# ---------- één stuk tekst ----------
FN = re.compile(r"\s*\{(?:fn|noot):[^}]*\}")

def plat(t):
    """De tekst zonder voetnootmarkeringen, met per teken de plaats in de oorspronkelijke tekst."""
    uit, plek, i = [], [], 0
    for m in FN.finditer(t):
        uit.append(t[i:m.start()]); plek.extend(range(i, m.start())); i = m.end()
    uit.append(t[i:]); plek.extend(range(i, len(t) + 1))
    return "".join(uit).replace("\xa0", " "), plek

def nummer(n, taal):
    """'5 bis' of '126bis' -> '5a', '126a'; 'I bis' -> 'Ia'."""
    m = re.fullmatch(rf"(\d+|[IVXL]+) ?({LATRE}|[a-z]{{1,2}})?", n)
    return m.group(1) + (LETTER.get(m.group(2), m.group(2)) if m.group(2) else "") if m else n

def _lid(x, taal):
    x = re.sub(r"^\(|\)$|^, lid ", "", x or "")
    return nummer(x, taal) if x else None

class Ref:
    """Een verwijzing: soort 'art', 'bijlage' of 'naam'; b en e in de tekst; nr en lid; doc (zie _doc) en later celex.
    aan: staat in aangehaalde nieuwe tekst voor een andere wet. hoofd: het eerste nummer na 'Article(s)'. In de lezer is de linktekst '[Article 5(1)]' (wb tot e, zonder lid in het
    Nederlands), op de eIDAS-pagina elk nummer apart (b tot e)."""
    __slots__ = ("soort", "wb", "b", "en", "e", "nr", "lid", "doc", "celex", "hoofd", "keten", "bron", "aan")
    def __init__(self, **k):
        for x in self.__slots__:
            setattr(self, x, k.get(x))
    def __repr__(self):
        return f"Ref({self.soort} {self.nr}{'(' + self.lid + ')' if self.lid else ''} {self.doc} -> {self.celex})"

@functools.lru_cache(maxsize=4096)
def _namen(t, taal):
    """Alle genoemde handelingen: (begin, eind, CELEX, letter, bijwoord). Bij 'Regulations (EU) A en (EU) B' elk nummer apart."""
    uit = []
    for m in NAAM[taal].finditer(t):
        letter = _letter(m, taal); bij = (m["bij"] or "").strip().lower()
        c = _celex_uit(m, letter)
        uit.append((m.start(), m.end(), c, letter, bij))
        if m["meer"]:
            p = m.end()
            while True:
                v = VOLGEND.match(t, p)
                if not v:
                    break
                uit.append((v.start(), v.end(), _celex_uit(v, letter), letter, bij)); p = v.end()
    for c, p in VERDRAG_LOS[taal]:
        uit += [(m.start(), m.end(), c, "V", "") for m in p.finditer(t)]
    return sorted(uit)

# een kop in hoofdletters ("BEDOELD IN ARTIKEL 47, LID 5, VAN VERORDENING (EU) ..."): dezelfde woorden, gewoon geschreven
HOOFDLETTERS = re.compile(r"\b(?:ARTIKEL(?:EN)?|LID|LEDEN|PUNT(?:EN)?|VAN|DE|HET|DEZE|DIT|DIE|EN|OF|BIJ|BEDOELDE?|BETREFFENDE|VERORDENING(?:EN)?|RICHTLIJN(?:EN)?|BESLUIT(?:EN)?|" + LATRE.upper() + r")\b")

def genoemde(t, taal="en"):
    """De genoemde handelingen die een link kunnen krijgen: (begin, eind, CELEX), op volgorde. Voor begrippen.py."""
    return [(r.wb, r.e, r.doc[1]) for r in ontleed(plat(t)[0], taal) if r.soort == "naam"]

def ontleed(t, taal):
    """Alle verwijzingen in de platte tekst t, op volgorde, met het document zoals het er direct achter staat."""
    if taal == "nl" and "ARTIKEL" in t:
        t = HOOFDLETTERS.sub(lambda m: m.group().capitalize() if m.group()[:3] in ("VER", "RIC", "BES") else m.group().lower(), t)
    refs, tot, keten, doc = [], -1, 0, None
    for m in KOP[taal].finditer(t):
        if m.start() >= tot:      # nieuwe reeks: "Article 5, Article 7(2) and Articles 8 and 9 of ..."
            eind = STAART[taal].match(t, m.end()).end()
            tot = eind; keten += 1; doc = _doc(t, eind, taal)
        basis = dict(soort="art", doc=doc, keten=keten)
        refs.append(Ref(wb=m.start(), b=m.start("n"), en=m.end("n"), e=m.end(), nr=nummer(m["n"], taal), lid=_lid(m["lid"], taal), hoofd=True, **basis))
        p = m.end()
        while True:
            v = MEER[taal].match(t, p)
            if not v:
                break
            refs.append(Ref(wb=v.start("n"), b=v.start("n"), en=v.end("n"), e=v.end(), nr=nummer(v["n"], taal), lid=_lid(v["lid"], taal), hoofd=False, **basis))
            p = v.end()
    tot, doc = -1, None
    for m in BIJLAGE[taal].finditer(t):
        if m.start() >= tot:
            tot = STAART_BIJLAGE[taal].match(t, m.end()).end(); keten += 1; doc = _doc(t, tot, taal, bijlage=True)
        refs.append(Ref(soort="bijlage", wb=m.start(), b=m.start(), en=m.end(), e=m.end(), nr=nummer(m["n"], taal), doc=doc, hoofd=True, keten=keten))
    for m in NAAMLINK[taal].finditer(t):
        n = next((x for x in _namen(t, taal) if x[0] <= m.start() and x[1] >= m.end()), None)
        if n and n[2]:
            refs.append(Ref(soort="naam", wb=m.start(), b=m.start(), en=m.end(), e=m.end(), doc=("celex", n[2]), hoofd=True))
    refs.sort(key=lambda r: r.b)
    return refs

# ---------- de context: waar gaat "die verordening" of een artikel zonder naam over? ----------
# een wijzigingsopdracht begint met de gewijzigde wet, of met een onderdeel daarvan: "In Article 8 of Directive 2014/90/EU, the
# following paragraph is added"; ergens anders in een zin zegt "wordt gewijzigd" daar niets over
OPDRACHTBEGIN = {
    "en": re.compile(r"[\W\d]*(?:(?:In|To|At|The|of|and|or|Annex(?:es)?|Articles?|(?:sub)?points?|(?:sub)?paragraphs?|Sections?|Parts?|Chapters?|Titles?|title|introductory|wording|tables?|entr(?:y|ies)|rows?|columns?|[IVXL]+[a-z]?|\(?\w{1,4}\)?|"
                     + RANG["en"] + r")\b(?:[\s,()]|\.(?=\d))*)*", re.I),      # "Point V.1 of Annex V to ..."
    "nl": re.compile(rf"[\W\d]*(?:(?:In|Aan|Op|Bij|De|Het|van|en|of|bijlagen?|artikel(?:en)?|leden|lid|(?:sub)?punt(?:en)?|onder|alinea[’']?s?|afdeling(?:en)?|deel|delen|hoofdstuk(?:ken)?|titels?|aanhef|tabel(?:len)?|vermelding(?:en)?|rij(?:en)?|kolom(?:men)?|{LATRE}|[IVXL]+|\(?\w{{1,4}}\)?|"
                     + RANG["nl"] + r")\b(?:[\s,()]|\.(?=\d))*)*", re.I)}
GEWIJZIGD = {
    "en": re.compile(r"\b(?:is|are|shall be) (?:hereby )?(?:amended|corrected|replaced|deleted)\b|\bthe following\b[^.;:]{0,90}\b(?:is|are|shall be) (?:added|inserted)\b"),
    "nl": re.compile(r"\bword(?:t|en)\b(?:[^.;]{0,160}\b)?(?:gewijzigd|gerectificeerd|ingevoegd|toegevoegd|vervangen|geschrapt)\b|\bkom(?:t|en) (?:als volgt )?te luiden\b")}
# "Decision 2009/766/EC is hereby repealed. Its Article 5 ...": de volgende zin gaat over die wet
VERVALLEN = {"en": re.compile(r"\b(?:is|are|shall be) (?:hereby )?(?:repealed|amended|corrected|replaced|deleted)\b"),
             "nl": re.compile(r"\bword(?:t|en)\b[^.;]{0,160}\b(?:ingetrokken|gewijzigd|gerectificeerd|vervangen|geschrapt)\b")}
# "shall be construed as references to this Directive and shall be read in accordance with the correlation table in Annex XIII"
CONCORDANTIE = {"en": re.compile(r"\bcorrelation tables? (?:(?:set out|laid down|contained|provided) )?in $"),
                "nl": re.compile(r"\bconcordantietabel(?:len)? (?:(?:zoals )?(?:opgenomen|vermeld|vastgesteld) )?in (?:de )?$")}
# in een uitvoeringshandeling: "the services listed in Annex III and referred to in Article 7 of Regulation (EU) 2018/1724", "de in bijlage
# III vermelde diensten, waarnaar in artikel 7 van Verordening (EU) 2018/1724 wordt verwezen"; wiens bijlage III is niet zeker
SAMEN = {"en": re.compile(r"[^.;]{0,60}\b(?:and|or) (?:(?:as|which (?:is|are)|that (?:is|are)) )?(?:referred to|listed|set out|laid down|specified|provided for|defined|mentioned|covered|described) (?:in|by|under) (?:the )?"),
         "nl": re.compile(r"[^.;]{0,120}(?:\bwaarnaar in|\b(?:en|of) (?:(?:als|zoals) )?(?:bedoeld|genoemd|vermeld|vastgesteld|opgenomen|omschreven|bepaald) in|(?:de|len|nen|gen|ven|ten) (?:en|of) in) (?:de )?")}

WIJZIGTITEL = {"en": re.compile(r"\bAmendments? (?:to|of)\b|\bCorrections? to\b"), "nl": re.compile(r"\b(?:Wijziging(?:en)?|Rectificaties?) (?:van|in)\b")}
# een punt in een opsomming dat met de verwijzing begint: "(d) Article 77 (Record retention)"
LIJSTBEGIN = {"en": re.compile(r"[\W\d]*(?:(?:the|of|in|and|or|(?:sub)?points?|(?:sub)?paragraphs?|sentences?|indents?|\(?\w{1,5}\)|" + RANG["en"] + r")\b[\s,()]*)*", re.I),
              "nl": re.compile(r"[\W\d]*(?:(?:de|het|van|in|en|of|leden|lid|(?:sub)?punt(?:en)?|onder|alinea|zinnen|zin|streepje|\(?\w{1,5}\)|" + RANG["nl"] + r")\b[\s,()]*)*", re.I)}
MET_NAME = {"en": re.compile(r"(?: of the European Parliament and of the Council)?,? (?:and )?(?:in particular|notably|especially|more specifically|specifically|namely)(?:,)?(?: in relation)?(?: (?:in|under|by|on|with|to|of|pursuant to))?(?: the)?\s*$"),
            "nl": re.compile(r"(?: van het Europees Parlement en de Raad)?,? (?:en )?(?:met name|in het bijzonder|meer bepaald|meer in het bijzonder|namelijk)(?: met betrekking tot| (?:in|op|van|aan|uit|met|bij|krachtens))?(?: de)?\s*$")}
# begin (groep 1) en eind van aangehaalde nieuwe tekst; een ’ midden in een woord of zin is een apostrof
CITAAT = {"en": re.compile(r"(‘)|’(?=\s*[;.,:]?\s*$|[;.]\s)"), "nl": re.compile(r"([“„])|”(?=\s*[;.,:]?\s*$|[;.]\s)")}
ZINEIND = re.compile(r"(?<!\bNo)(?<!\bnr)(?<!\bArt)(?<!\bart)[.](?=\s+[A-ZÀ-Þ‘“„(])|\n")

WIJZIGEND = {"en": re.compile(r"\b(?:amending|repealing)\b"), "nl": re.compile(r"\b(?:tot (?:wijziging|intrekking)|houdende)\b")}
ANDER_IN_OVERWEGING = {"en": re.compile(r"\b(?:Convention|Treaty|Charter|Protocol|Agreement|General Comment)\b"), "nl": re.compile(r"\b(?:Verdrag|Handvest|Protocol|Overeenkomst|overeenkomst|VWEU|VEU|algemene opmerking)\b", re.I)}

def _zinbegin(t, pos):
    b = 0
    for m in ZINEIND.finditer(t):   # niet tot pos zoeken: een zin die met de verwijzing begint, telt ook
        if m.end() > pos:
            break
        b = m.end()
    return b

# "thereof" kan ook over deze wet gaan ("falling within the scope of this Regulation, in particular Articles 4 and 5 thereof") of
# over een document zonder nummer ("the United Nations Convention ..., in particular Articles 9 and 21 thereof")
DEZE = {"en": re.compile(r"\b[Tt]his (?:(?:Implementing|Delegated) )?(?:Regulation|Directive|Decision|Section|Chapter|Title)\b"),
        "nl": re.compile(r"\b(?:(?:[Dd]eze|onderhavige) (?:uitvoerings|gedelegeerde )?(?:verordening|richtlijn|afdeling|titel)|(?:[Dd]it|onderhavige?) (?:uitvoerings)?(?:besluit|hoofdstuk))\b")}
ZONDERNR = {"en": re.compile(r"\b(?:Convention|Agreement|Protocol|Statutes?|Treaty(?! on)|Constitution|Regulations?|Directives?|Decisions?)\b(?! \(|(?: No)? \d)"),
            "nl": re.compile(r"\b(?:Verdrag(?! betreffende)|Overeenkomst|EER-overeenkomst|[Pp]rotocol|[Ss]tatuten|Statuut|Conventie)\b")}

def _daarvan(t, pos, taal, eigen, voor):
    """Het document van "thereof": het laatste dat in dezelfde zin is genoemd. Niet bij een titel met "amending ... and
    repealing ...", want dan is het juist het eerste, en niet als het te ver terug staat om zeker te zijn."""
    zin = _zinbegin(t, pos)
    c = [(x[0], x[1], x[2]) for x in _namen(t, taal) if x[0] >= zin and x[1] <= pos]
    if len({x[2] for x in c}) > 1 and WIJZIGEND[taal].search(t, c[0][0], pos):
        return None
    c += [(m.start(), m.end(), eigen) for m in DEZE[taal].finditer(t, zin, pos)]
    c += [(m.start(), m.end(), _die(t, m.start(), taal, SOORT[taal][m.group(2).lower()], "", voor)) for m in DIE[taal].finditer(t, zin, pos)]
    c += [(m.start(), m.end(), None) for m in ZONDERNR[taal].finditer(t, zin, pos) if not any(b <= m.start() < e for b, e, _ in c)]
    if not c:
        return _vervallen(t, zin, taal)
    b, e, d = max(c)
    return d if pos - e < 120 or len({x[2] for x in c}) == 1 else None

def _vervallen(t, zin, taal):
    """De wet die in de zin hiervoor wordt ingetrokken of gewijzigd, als dat de enige is die daar staat."""
    if not zin:
        return None
    b = _zinbegin(t, zin - 1)
    c = [x for x in _namen(t, taal) if b <= x[0] and x[1] <= zin]
    ok = c and OPDRACHTBEGIN[taal].fullmatch(t, b, c[0][0]) and VERVALLEN[taal].search(t, c[0][1], zin)
    return _een(x[2] for x in c) if ok else None

def _die(t, pos, taal, letter, bij, voor):
    """Het document van "that Regulation": het enige van die soort in de zin, of anders in de laatste zin die er een noemt."""
    def c(tekst, b, e):
        return {x[2] for x in _namen(tekst, taal) if x[3] == letter and (not bij or x[4].startswith(bij[:6])) and b <= x[0] and x[1] <= e}
    alles, eind = voor + t, len(voor) + pos
    while eind > 0:
        b = _zinbegin(alles, eind)
        k = c(alles, b, eind)
        if k:
            return _een(k)
        eind = b - 1 if b else 0
    return None

def _een(xs):
    xs = {x for x in xs if x}
    return next(iter(xs)) if len(xs) == 1 else None

def verwijzingen(leden, taal, stuk):
    """leden: per lid een lijst van (tekst, diepte). Geeft per lid, per tekst de lijst Ref, met celex ingevuld als het document
    zeker is: een CELEX-nummer (van de eigen wet of een andere) of '12016P' enz. voor een verdrag; None bij twijfel.
    stuk: {"celex": eigen wet, "soort": 'art'|'bijlage'|'overweging', "wijzigt": wijzigingsbesluit (een artikel
           zonder naam gaat daar meestal over de gewijzigde wet), "titel": titel van de eenheid, "heeft": functie (nr, lid) -> True, False of None (artikel, maar geen genummerde leden),
           "hoofd": False bij een uitvoeringshandeling,
           "bijlage_eigen": False als de bijlagen over een andere regeling gaan (adequaatheidsbesluit)}"""
    eigen = stuk["celex"]
    uit = []
    wijz = None                     # de wet die in deze bepaling wordt gewijzigd: CELEX, of '?' als dat niet zeker is
    titel, _ = plat(stuk.get("titel") or "")
    if WIJZIGTITEL[taal].search(titel) and _namen(titel, taal):   # "Amendments to Regulation (EU) No 910/2014", niet "Changes to notifications"
        wijz = _een(x[2] for x in _namen(titel, taal)) or "?"
    alle = [[plat(t) for t, _ in lid] for lid in leden]
    citaat = False                  # staat de tekst tussen aanhalingstekens (nieuwe tekst van de gewijzigde wet)?
    genoemd = {x[2] for lid in alle for t, _ in lid for x in _namen(t, taal)} - {eigen}
    for li, lid in enumerate(leden):
        voor, stapel, rij = "", [], []
        for si, (_, diepte) in enumerate(lid):
            t, plek = alle[li][si]
            while stapel and stapel[-1][0] >= diepte:
                stapel.pop()
            namen = _namen(t, taal)
            if namen and stuk["soort"] != "overweging" and namen[0][3] != "V" and OPDRACHTBEGIN[taal].fullmatch(t, 0, namen[0][0]) and GEWIJZIGD[taal].search(t, namen[0][1]):
                wijz = namen[0][2] or "?"
            refs = ontleed(t, taal)
            if wijz:
                grens = [(m.start(), m.group(1) is not None) for m in CITAAT[taal].finditer(t)]
                for r in refs:
                    r.aan = next((o for p, o in reversed(grens) if p < r.b), citaat)
                citaat = grens[-1][1] if grens else citaat
            eerste = refs[0].wb if refs else 0
            lijst = next((s[1] for s in reversed(stapel) if s[1]), None)
            for r in refs:
                r.celex, r.bron = _bepaal(r, t, voor, namen, taal, stuk, eigen, wijz, lijst, genoemd, eerste)
            for i, r in enumerate(refs):
                if r.bron == "kaal" and r.celex and not stuk.get("hoofd", True):
                    x = next((x for x in refs[i + 1:] if x.keten != r.keten and x.soort != "naam"), None)
                    if x and x.doc[0] == "celex" and x.celex != eigen and SAMEN[taal].fullmatch(t, r.e, x.wb):
                        r.celex, r.bron = None, "samen"
            for r in refs:
                r.keten = ((li, si, _zinbegin(t, r.wb)), r.keten)
                r.wb, r.b, r.en, r.e = plek[r.wb], plek[r.b], plek[r.en - 1] + 1, plek[r.e - 1] + 1
            rij.append(refs)
            kopdoc = None
            if re.search(r"[:—–]\s*$", t) and namen:
                # aanhef van een opsomming: "the following provisions of Regulation (EU) 2024/1624:"
                x = namen[-1]
                if re.fullmatch(r"(?: (?:of the European Parliament and of the Council|van het Europees Parlement en de Raad))?(?: \([^)]*\))?(?: (?:vastgestelde|bedoelde|neergelegde|opgenomen|genoemde)[^,.;]{0,60})?\s*[:—–]\s*", t[x[1]:]):
                    volgende = re.search(r"\bfollowing\b[^,.;]{0,40}\b(?:of|in) (?:the )?$" if taal == "en" else r"\bvolgende\b[^,.;]{0,40}\b(?:van|uit) (?:de )?$", t[:x[0]])
                    kopdoc = x[2] if volgende or len({y[2] for y in namen}) == 1 else "?"
            stapel.append((diepte, kopdoc))
            voor += t + "\n"
        uit.append(rij)
    if not stuk.get("hoofd", True):
        _kaal_in_uitvoering([r for rij in uit for refs in rij for r in refs if r.soort == "art"], stuk, eigen)
    return uit

def _kaal_in_uitvoering(refs, stuk, eigen):
    """Een uitvoeringshandeling noemt een artikel van haar basiswet soms zonder naam. Twijfel dus als hetzelfde artikel in deze
    bepaling ook met een andere wet erbij staat, of als er in een bijlage artikelen zonder naam staan die deze handeling niet heeft."""
    kaal = [r for r in refs if r.bron == "kaal"]
    # "pursuant to Article 3, of reasoned requests pursuant to Article 8(3) and of notifications pursuant to Articles 14 and 15 of
    # Regulation (EU) 2022/1925": de wet staat pas achter het laatste artikel van de zin
    for zin in {r.keten[0] for r in kaal}:
        rij = [r for r in refs if r.keten[0] == zin]
        slot = next((i for i, r in enumerate(rij) if r.celex and r.celex != eigen), None)
        if slot and all(r.bron == "kaal" for r in rij[:slot]):
            for r in rij[:slot]:
                r.celex = None
    elders = {(r.nr, r.lid) for r in refs if r.celex and r.celex != eigen}
    weg = stuk["soort"] == "bijlage" and any(r.celex is None for r in kaal)
    for r in kaal:
        if weg or (r.nr, r.lid) in elders:
            r.celex = None

def _bepaal(r, t, voor, namen, taal, stuk, eigen, wijz, lijst, genoemd, eerste):
    d = r.doc
    if d[0] in ("celex", "verdrag"):
        return d[1], "genoemd"
    if d[0] in ("meer", "ander"):
        return None, d[0]
    if d[0] == "dit":
        if wijz and r.aan:          # in de nieuwe tekst van een andere wet is "this Regulation" die andere wet
            return (wijz if wijz[5:6] == d[1] else None), "wijziging"
        if stuk["wijzigt"] and stuk["soort"] == "bijlage":      # de bijlage van een wijzigingsbesluit is meestal nieuwe tekst voor de gewijzigde wet
            return None, "wijziging"
        return (eigen if eigen[5:6] == d[1] and not (stuk["soort"] == "bijlage" and not stuk.get("bijlage_eigen", True)) else None), "dit"
    if d[0] == "daarvan" or (d[0] == "kaal" and taal == "en" and re.search(r"\b[Ii]ts $", t[:r.wb])):
        return _daarvan(t, r.wb, taal, eigen, voor), "daarvan"
    if d[0] == "die":
        return _die(t, r.wb, taal, d[1], d[2], voor), "die"
    # kaal: geen document achter het artikel
    zin = _zinbegin(t, r.wb)
    if r.soort == "bijlage" and not r.aan and CONCORDANTIE[taal].search(t, zin, r.wb) and DEZE[taal].search(t, zin, r.wb):
        return eigen, "dit"
    if _vervallen(t, zin, taal) or (taal == "en" and re.search(r"\b[Tt]heir $", t[:r.wb])):
        return None, "vervallen"
    if stuk["wijzigt"]:
        return None, "kaal"
    vlak = [x for x in namen if x[1] <= r.wb]
    if vlak and MET_NAME[taal].fullmatch(t[vlak[-1][1]:r.wb]):
        return vlak[-1][2], "met name"
    if vlak and wijz and re.search(r":\s*$", t[:eerste]):
        # "Regulation (EU) 2016/679 of ... on ... and repealing Directive 95/46/EC: Article 56, ..."
        w = WIJZIGEND[taal].search(t)
        return _een(x[2] for x in vlak if not w or x[0] < w.start()), "met name"
    if wijz:
        return (None if wijz == "?" or r.soort == "bijlage" or any(x[0] >= zin and x[2] != wijz for x in vlak) else wijz), "wijziging"
    if lijst and LIJSTBEGIN[taal].fullmatch(t, 0, eerste):
        return (None if lijst == "?" else lijst), "lijst"
    if stuk["soort"] == "bijlage" and not stuk.get("bijlage_eigen", True):
        return None, "kaal"
    if r.soort == "art":
        punt = re.compile(r"\(([a-z])\)").match(t, r.e) if taal == "en" and not r.lid else None
        if stuk["heeft"](r.nr, r.lid or (punt and punt[1])) is False:
            return None, "kaal"
    if stuk["soort"] == "overweging" and (genoemd or ANDER_IN_OVERWEGING[taal].search(t)):
        return None, "kaal"
    return eigen, "kaal"

def vergelijk(en, nl, eigen, bestaat=lambda c: True):
    """en en nl: de Refs van hetzelfde lid. In beide talen geen link als hetzelfde nummer in de ene taal naar een andere wet gaat
    dan in de andere. En een artikel zonder naam is niet zeker van deze wet als de andere taal daar een ander document bij noemt
    ("artikel 2, lid 1," naast "Article 2(1) thereof"). Een nummer dat niet bestaat telt niet mee: dat is een vertaalfout
    ("Verordening (EU) 2018/1972" in plaats van de richtlijn). Geeft het aantal nummers."""
    n = 0
    def per(refs):
        uit = {}
        for r in refs:
            if r.soort != "naam":
                uit.setdefault((r.soort, r.nr), []).append(r)
        return uit
    for r in en + nl:
        if r.celex and r.celex != eigen and len(r.celex) == 10 and r.soort != "naam" and not bestaat(r.celex):
            r.celex = None; r.bron = "bestaat niet"
    a, b = per(en), per(nl)
    for k in a.keys() & b.keys():
        ca, cb = ({r.celex for r in x if r.celex} for x in (a[k], b[k]))
        if ca and cb and not ca & cb:
            # "of this Regulation" zegt het zelf; "die verordening" of "daarvan" in de andere taal is afgeleid en verliest
            zeker = [{r.bron for r in x if r.celex} for x in (a[k], b[k])]
            for x, dit, ander in ((a[k], *zeker), (b[k], *reversed(zeker))):
                if not (dit == {"dit"} and not ander & {"dit", "genoemd"}):
                    for r in x:
                        r.celex = None; r.bron = "talen"
            n += 1
            continue
        for x, y in ((a[k], b[k]), (b[k], a[k])):
            if all(r.celex != eigen and r.bron not in ("kaal", "bestaat niet") for r in x):
                for r in y:
                    if r.bron == "kaal" and r.celex == eigen:
                        r.celex = None; r.bron = "talen"; n += 1
    return n

def met_links(t, plekken, f):
    """De html van tekst t: plekken is een lijst (begin, eind, openingstag), f zet een stuk tekst om naar html."""
    uit, i = [], 0
    for b, e, tag in sorted(plekken):
        if b >= i:
            uit += [f(t[i:b]), tag, f(t[b:e]), "</a>"]; i = e
    return "".join(uit) + f(t[i:])

# ---------- adressen ----------
BEKEND = os.path.join(HIER, "celex_bekend.json")

class Adressen:
    """Adressen op EUR-Lex, alleen voor CELEX-nummers die volgens celex_bekend.json bestaan. mist: nummers die nog niet zijn
    nagekeken; bouw_lezer.py zoekt ze na het ophalen na (celex_nazoeken.py)."""
    def __init__(self, bekend=None):
        self.bekend = json.load(open(BEKEND, encoding="utf-8")) if bekend is None else bekend
        self.mist = set()
    def bestaat(self, nr):
        if nr not in self.bekend:
            self.mist.add(nr)
        return self.bekend.get(nr) is not None      # "" is een bestaande handeling zonder ELI
    def eurlex(self, r, taal):
        c = r.celex
        if len(c) == 6:             # verdrag of Handvest: het artikel zelf (12016P011)
            m = re.fullmatch(r"\d+", r.nr or "")
            if not m or r.soort != "art":
                return None
            c += f"{int(r.nr):03d}"
        return f"https://eur-lex.europa.eu/legal-content/{taal.upper()}/TXT/?uri=CELEX:{c}" if self.bestaat(c) else None
    def melding(self):
        return ([f"LET OP: geen link naar {len(self.mist)} CELEX-nummer(s) die nog niet zijn nagekeken (bouw_alles.py --ophalen): "
                 + ", ".join(sorted(self.mist))] if self.mist else [])
