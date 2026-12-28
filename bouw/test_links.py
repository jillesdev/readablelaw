#!/usr/bin/env python3
"""Linktest: gaat elke link in de wettekst naar de juiste wet en het juiste artikel?

Gebruik: python3 bouw/test_links.py [MAP ...] [--json PAD] [--ophalen] [--stand | --bijhouden]
         (zonder MAP: alle leesversies; nodig: pip install playwright, zie test_browser.py)

De test leest de links zoals de lezer ze op het scherm krijgt (Chromium, via Playwright) en leest daarna zelf de zin: welke wet en
welk artikel zijn bedoeld? Die herkenning staat hieronder en is geschreven vanuit de taal van EU-wetgeving. Ze deelt geen code met de
bouwstraat of de lezer, zodat een denkfout daar niet ook hier zit. Per link is de uitkomst:
  goed     de link gaat naar het document dat de zin noemt, en naar het artikel (en lid) met dat nummer;
           bestaat dat artikel op de site niet meer (vervallen), dan naar het begin van die wet;
  fout     de link gaat ergens anders heen, of het doel bestaat niet;
  onzeker  uit de zin is niet eenduidig vast te stellen wat is bedoeld. Zo'n link hoort er niet te staan.
Fout en onzeker zijn allebei een FOUT: de site gaat niet online.

Waar:
  - de lezer: elke a.xr in artikelen, bijlagen en overwegingen (ook van wijzigingsbesluiten), Engels en Nederlands, en waar het
    vinkje bestaat ook met alleen de officiele tekst;
  - Nederlandse wetgeving: elke link staat zo in de bron (intref/extref in het Basiswettenbestand);
  - de uitgebreide eIDAS-pagina: elke a.xref in de verordening en de uitvoeringshandelingen (geconsolideerd en oorspronkelijk), en het
    paneel 'Verwezen vanuit'.
Het paneel wordt in beide richtingen vergeleken: elk citaat klopt, en elke link in de tekst naar een ander artikel staat erin.
Ook gemeld, geen fout: verwijzingen zonder link, leden waar Engels en Nederlands een ander doel hebben (LET OP), en links naar het hele
artikel waar het lid los achter de linktekst staat (LET OP).

bouw/links_stand.json: per handeling en taal het aantal links en het aantal zekere verwijzingen met een bestaand doel zonder link, en
per pagina een kenmerk van de tekst. Zo valt op dat links verdwijnen. Bij dezelfde tekst mag er geen link af; is de tekst veranderd, dan
geldt een marge (vergelijk_stand). Na een bedoelde verandering: --stand legt de nieuwe aantallen vast, ook als het er minder zijn.
--bijhouden doet dat alleen als de test geen enkele fout heeft; zo draait de workflow hem.

bouw/celex_bekend.json: de CELEX-nummers die in de teksten voorkomen, met hun ELI volgens het Publicatiebureau (Cellar); null als het
document niet bestaat. De test zelf werkt zonder internet. --ophalen zoekt de nummers na die nog ontbreken (celex_nazoeken.py).
"""
import functools, hashlib, http.server, json, os, re, sys, threading, time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import celex_nazoeken

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")
BEKEND = os.path.join(HIER, "celex_bekend.json")

# ================================================================ herkenning
# Geschreven vanuit de taal van EU-wetgeving, los van de code die de links maakt.

LATIJN = ["bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies", "undecies", "duodecies",
          "terdecies", "quaterdecies", "quindecies", "sexdecies", "septdecies", "octodecies", "novodecies", "vicies", "unvicies",
          "duovicies", "tervicies", "quatervicies"]
LAT = "|".join(sorted(LATIJN, key=len, reverse=True))

def zonder_latijn(n):
    """'5 bis' -> '5a'; '45 terdecies' -> '45l'."""
    m = re.fullmatch(rf"(\d+)\s*({LAT})", n.strip(), re.I)
    return m.group(1) + chr(97 + LATIJN.index(m.group(2).lower())) if m else n.strip().replace(" ", "")

# ---------------------------------------------------------------- een genoemde handeling
VERDRAGSLETTERS = r"EU, Euratom|EC, Euratom|EG, Euratom|EU|EC|EEC|ECSC|Euratom|EG|EEG|EGKS|CFSP|GBVB|JHA|JBZ"
NUMMER = rf"(?:\((?P<vl>{VERDRAGSLETTERS})\)\s*)?(?P<no>(?:No|Nos|nr\.|nrs\.|Nr\.)\s*)?(?P<a>\d{{1,4}})/(?P<b>\d{{1,4}})(?!\d|/\d)(?:/(?P<nl>{VERDRAGSLETTERS})\b)?"
NUM_RE = re.compile(NUMMER)
SOORT_EN = r"(?P<bij>(?:(?:Commission|Council|European Parliament and Council|Framework|Implementing|Delegated)\s+)*)(?P<s>Regulation|Directive|Decision|Recommendation|Joint Action|Common Position)(?P<mv>s)?"
SOORT_NL = (r"(?P<bij>(?:(?:Gedelegeerde|Uitvoerings)\s?)?)(?P<s>[Vv]erordening|[Rr]ichtlijn|[Bb]esluit|[Kk]aderbesluit|[Aa]anbeveling|[Bb]eschikking|[Gg]emeenschappelijk optreden)"
            r"(?P<mv>en)?")
TUSSEN_SOORT = {"en": r"(?:\s+of the (?:Commission|Council|European Parliament and of the Council))?(?:\s+|(?=\())", "nl": r"(?:\s+van (?:de Commissie|de Raad|het Europees Parlement en de Raad))?(?:\s+|(?=\())"}
HANDELING = {"en": re.compile(rf"\b{SOORT_EN}{TUSSEN_SOORT['en']}{NUMMER}"), "nl": re.compile(rf"\b{SOORT_NL}{TUSSEN_SOORT['nl']}{NUMMER}")}
SOORTLETTER = {"regulation": "R", "verordening": "R", "directive": "L", "richtlijn": "L", "decision": "D", "besluit": "D", "beschikking": "D",
               "recommendation": "H", "aanbeveling": "H", "kaderbesluit": "F", "joint action": "E", "gemeenschappelijk optreden": "E", "common position": "E"}

def jaartal(x):
    return len(x) == 4 and 1950 <= int(x) <= 2049

def celex(soort, bij, vl, no, a, b, achter):
    """CELEX-nummer uit de manier waarop het Publicatieblad nummert, of None als de volgorde niet zeker is.
    Verordeningen: tot 2015 'nr. NUMMER/JAAR', daarna '(EU) JAAR/NUMMER'. Richtlijnen: altijd JAAR/NUMMER. Besluiten: met 'nr.'
    NUMMER/JAAR, zonder 'nr.' JAAR/NUMMER."""
    letter = SOORTLETTER[soort.lower()]
    if "framework" in bij.lower() and letter == "D":
        letter = "F"
    if letter == "R":
        jaar_eerst = not no and jaartal(a) and int(a) >= 2015
    elif letter == "D":
        jaar_eerst = not no
    else:
        jaar_eerst = True
        if no and jaartal(b) and not jaartal(a):
            jaar_eerst = False
    jaar, nr = (a, b) if jaar_eerst else (b, a)
    if not (jaartal(jaar) or len(jaar) == 2) and jaartal(nr):   # '(EU) No 2015/2365', 'Besluit 1313/2013/EU': maar een van de twee is een jaar
        jaar, nr = nr, jaar
    if len(jaar) == 2:
        jaar = "19" + jaar
    if not jaartal(jaar):
        return None
    return f"3{jaar}{letter}{int(nr):04d}"

SOORTEN = {"R": "verordening", "L": "richtlijn", "D": "besluit", "F": "kaderbesluit", "H": "aanbeveling", "E": "optreden"}

class Genoemd:
    """Een genoemde handeling in de tekst: plaats, document en het soortwoord waarmee 'that Regulation' ernaar terugwijst."""
    __slots__ = ("b", "e", "doc", "soort", "bij", "eigen")
    def __init__(s, b, e, doc, soort, bij="", eigen=True):
        s.b, s.e, s.doc, s.soort, s.bij, s.eigen = b, e, doc, soort, bij, eigen

def soortwoord(w):
    w = w.lower()
    return SOORTEN.get(SOORTLETTER.get(w), w)

def bijwoord(b):
    b = b.lower()
    return "gedelegeerd" if re.search("delegated|gedelegeerd", b) else "uitvoering" if re.search("implementing|uitvoering", b) else ""

# woorden die in een kop met alleen hoofdletters weer gewone letters krijgen: "REFERRED TO IN ARTICLE 9(5) OF REGULATION (EU) No 910/2014"
KOP_GROOT = {"article", "articles", "annex", "annexes", "regulation", "directive", "decision", "implementing", "delegated", "commission", "council",
             "european", "parliament", "verordening", "richtlijn", "besluit", "uitvoeringsverordening", "uitvoeringsbesluit", "gedelegeerde", "raad", "commissie",
             "treaty", "charter", "convention", "protocol", "agreement", "union", "handvest", "verdrag", "unie"}
KOP_KLEIN = {"of", "to", "the", "this", "that", "in", "and", "or", "point", "points", "paragraph", "paragraphs", "referred", "artikel", "artikelen", "bijlage", "bijlagen",
             "lid", "leden", "punt", "punten", "onder", "van", "bij", "de", "het", "deze", "dit", "die", "dat", "en", "bedoeld", "nr"}

def gewone_letters(t):
    """Een kop in hoofdletters zo schrijven dat de herkenning hem leest; even lang, dus de plaatsen blijven kloppen."""
    los = re.findall(r"[^\W\d_]{3,}", t)
    if not los or sum(w.isupper() for w in los) < 0.7 * len(los):
        return t
    return re.sub(r"[A-Z]{2,}", lambda m: m.group(0).capitalize() if m.group(0).lower() in KOP_GROOT else m.group(0).lower() if m.group(0).lower() in KOP_KLEIN or len(m.group(0)) > 6 else m.group(0), t)

def handelingen(t, taal):
    """Alle met nummer genoemde handelingen, ook de tweede en derde in een opsomming ('Regulations (EU) No 1093/2010, (EU) No 1094/2010 and ...')."""
    uit, eind = [], -1
    for m in HANDELING[taal].finditer(t):
        if m.start() < eind:
            continue
        g = m.groupdict()
        uit.append(Genoemd(m.start(), m.end(), celex(g["s"], g["bij"], g["vl"], g["no"], g["a"], g["b"], g["nl"]), soortwoord(g["s"]), bijwoord(g["bij"])))
        p = eind = m.end()
        while True:   # vervolg van een opsomming zonder soortwoord
            v = re.compile(r"\s*(?:\(\d{1,3}\)\s*)?(?:,\s*(?:and\s+|or\s+|en\s+|of\s+)?|\s(?:and|or|en|of|to|tot)\s+)" + NUMMER).match(t, p)
            if not v or not (g["mv"] or v.group("vl") or v.group("nl")):
                break
            k = v.start("vl") - 1 if v.group("vl") else v.start("no") if v.group("no") else v.start("a")
            uit.append(Genoemd(k, v.end(), celex(g["s"], g["bij"], v.group("vl") or g["vl"], v.group("no") if v.group("vl") or v.group("no") else g["no"], v.group("a"), v.group("b"), v.group("nl")),
                               soortwoord(g["s"]), bijwoord(g["bij"]), False))
            p = eind = v.end()
    return uit

# ---------------------------------------------------------------- waar "of ..." / "van ..." naar wijst
VERDRAG = {
    "en": [(r"(?:the )?(?:Treaty on the Functioning of the European Union|TFEU)\b", "VWEU"), (r"(?:the )?(?:Treaty on European Union|TEU)\b", "VEU"),
           (r"(?:the )?(?:EU )?Charter\b", "Handvest"), (r"the Treat(?:y|ies)\b", "Verdrag")],
    "nl": [(r"(?:het )?(?:Verdrag betreffende de werking van de Europese Unie|VWEU)\b", "VWEU"), (r"(?:het )?(?:Verdrag betreffende de Europese Unie|VEU)\b", "VEU"),
           (r"(?:het |dat )?(?:EU-)?[Hh]andvest\b", "Handvest"), (r"(?:het|de) (?:EG-)?[Vv]erdrag(?:en)?\b", "Verdrag")]}
VERDRAG = {t: [(re.compile(p), d) for p, d in l] for t, l in VERDRAG.items()}
SW = {"en": r"(?:[Rr]egulation|[Dd]irective|[Dd]ecision|[Rr]ecommendation|Framework Decision)", "nl": r"(?:[Vv]erordening|[Rr]ichtlijn|[Bb]esluit|[Kk]aderbesluit|[Aa]anbeveling|[Bb]eschikking)"}
BW = {"en": r"(?:(?:Commission |Council )?(?:Implementing |Delegated )?)", "nl": r"(?:(?:[Gg]edelegeerde |[Uu]itvoerings)?)"}
DEZE = {"en": re.compile(rf"(?:this|the present) {BW['en']}{SW['en']}\b"), "nl": re.compile(rf"(?:deze|dit|(?:de |het |deze |dit )?onderhavige?) {BW['nl']}{SW['nl']}\b")}
DIE = {"en": re.compile(rf"(?:that(?: same| latter)?|the (?:said|same|aforementioned|latter)|said) (?P<bij>{BW['en']})(?P<s>{SW['en']})\b"),
       "nl": re.compile(rf"(?:die(?: laatste)?|dat(?: laatste)?|diezelfde|datzelfde|genoemde?|bedoelde?|(?:de|het) (?:genoemde|voornoemde|bovengenoemde)|voornoemde?|dezelfde|hetzelfde|(?:de |het )?laatstgenoemde?|deze laatste) (?P<bij>{BW['nl']})(?P<s>{SW['nl']})\b")}
DE_ = {"en": re.compile(rf"the (?P<bij>{BW['en']})(?P<s>{SW['en']})\b"), "nl": re.compile(rf"(?:de|het) (?P<bij>{BW['nl']})(?P<s>{SW['nl']})\b")}
MEER = {"en": re.compile(rf"(?:those|these|both) {BW['en']}{SW['en']}s\b"), "nl": re.compile(rf"(?:die|deze|beide) {BW['nl']}{SW['nl']}en\b")}
BIJLAGE_VAN = {"en": re.compile(r"(?P<w>that |the |this |its )?(?:Annex(?:es)?|Appendix|Schedule|Part|Section|Chapter|Title)(?: [IVXL]+[a-z]?\b| [A-Z\d]\b)?"),
               "nl": re.compile(r"(?P<w>die |de |deze |dat |het |dit )?(?:[Bb]ijlagen?|[Aa]anhangsel|[Dd]eel|[Aa]fdeling|[Hh]oofdstuk|[Tt]itel|[Bb]oek)(?: [IVXL]+\b| [A-Z\d]\b)?")}
# andere juridische teksten: nationale wetten, verdragen, reglementen. Een hoofdletter of een van deze woorden vlak na "of the"
ANDERS = {"en": re.compile(r"(?:(?:the|that|this|its|his|their|a|an|each|any|both) )?(?:Trade and |(?!of |in |to |for |by |with |under |and |or |shall |may |on |as |pursuant |accordance |referred |the |which |that |is |are )[\w’'-]+ ){0,6}?(?:Acts?|Laws?|law|Code|Constitution|Convention|Conventions|Protocol|Agreement|Statutes?|Rules|Regulations|Regulation|Directive|Decree|Order|Ordinance|"
                           r"Charter|Treaty|Privacy Shield|APPI\w*|PIPA|CPPA|Principles|Decision|Guidelines|Guideline|Resolution|Standard|Clauses|Procedure|Notification|Memorandum|Arrangement|GDPR|Opinion|LPPD|Bill|Declaration|Recommendation|Covenant|Accord|Framework Decision|Framework)\b"),
          "nl": re.compile(r"(?:(?:de|het|een|die|dat|deze|dit|elk|elke) )?(?:Handels- en |(?!van |in |op |tot |voor |door |met |onder |en |of |de |het |die |dat |bij |aan |is |zijn |worden |wordt )[\w’'-]+ ){0,6}?(?:\w*[Ww]et|\w*[Ww]etten|\w*-wet|[Ww]etboek|[Gg]rondwet|\w*[Vv]erdrag|\w*[Oo]vereenkomst|\w*[Bb]eschikking|[Pp]rotocol|[Ss]tatuut|[Ss]tatuten|[Rr]eglement\w*|\w*[Dd]ecreet|\w*[Bb]esluit|"
                           r"[Hh]andvest|\w*[Vv]erordening\w*|[Rr]ichtlijn|APPI\w*|PIPA|CPPA|[Bb]eginselen|[Rr]ichtsnoer\w*|[Rr]esolutie|[Nn]orm|[Cc]lausules|[Kk]ennisgeving|[Mm]emorandum|[Rr]egeling|[Kk]aderwet|AVG|[Bb]esluiten|[Vv]erklaring|[Aa]anbeveling|[Cc]ode|[Gg]rondbeginselen|[Bb]epalingen|WvK|BW)\b")}
RESP = r"(?:\s*,?\s*(?:respectively|respectievelijk|onderscheidenlijk)\b)?"
HAAKJES = r"(?:\s*\([^()]{1,110}\))?"
KOPPEL = {"en": re.compile(RESP + HAAKJES + r"[\s,]*\b(?:of|in|to|under|from|set out in|laid down in|contained in|as laid down in)\s+(?:each of\s+)?"),
          "nl": re.compile(RESP + HAAKJES + r"[\s,]*\b(?:van|in|bij|uit|bij en|zoals vastgesteld in|als bedoeld in)\s+(?:elk van\s+)?")}
GEEN_KOPPEL_NL = re.compile(r"[\s,]*van (?:overeenkomstige |rechtstreekse )?(?:toepassing|kracht|belang)\b")
DAARVAN = {"en": re.compile(r"[\s,]*\b(?:thereof|thereto)\b"), "nl": re.compile(r"(?!\s+(?:of|en) delen)[\s,]*\b(?:daarvan|ervan|daarbij|erbij)\b")}
# "Article 114 TFEU", "Article 8 ECHR", "Article 5 PIPA": een afkorting of naam direct achter het artikel. Gewone woorden met een hoofdletter
# (Member States, Commission) vallen af, want daar begint een nieuwe zin of bijzin.
AFK = re.compile(r"\s+(?:the )?(?P<n>[A-Z][A-Za-z]*[A-Z]\w*(?:[ -](?:Act|wet|Enforcement Decree|Decree)\b)?|(?:[A-Z][\w-]+ ){1,5}(?:Act|Decree|Code|Law)\b)")
AFK_GEWOON = {"LID", "OF", "AND", "TO", "THE", "EN", "VAN", "BEDOELDE", "CONCERNING", "SEPTIES", "REFERRED", "BIS", "ESCB", "ESRB", "EDPB", "EDPS", "EEA", "EER", "EFTA", "CEN", "NIST", "SME", "SMEs", "SMP", "API", "EU", "EUR", "ENISA", "ESMA", "EBA", "EIOPA", "ICT", "AI", "CSIRT", "CSIRTs", "AMLA", "BEREC", "DNS", "ECB", "ESAs", "FIU", "FIUs", "MiFID"}

def wijst_naar(t, p, taal, bijlage=False):
    """Wat staat er achter het artikel? (soort, waarde, einde) of None als er niets achter staat.
    soort: 'doc' (Genoemd), 'eigen', 'die' (terugwijzing), 'daarvan', 'verdrag', 'bijlage', 'de', 'meer', 'anders'."""
    m = DAARVAN[taal].match(t, p)
    if m:
        return ("daarvan", None, m.end())
    if taal == "nl" and GEEN_KOPPEL_NL.match(t, p):
        return None
    m = AFK.match(t, p + (1 if taal == "nl" and t[p:p + 1] == "," else 0))
    if m and m.group("n") not in AFK_GEWOON:
        n = m.group("n")
        return ("verdrag", {"TFEU": "VWEU", "TEU": "VEU"}.get(n, n), m.end()) if n in ("TFEU", "TEU", "VWEU", "VEU") else ("anders", n, m.end())
    h = HANDELING[taal].match(t, p + (re.match(r"\s*\(?", t[p:]).end()))
    if h:   # "Article 6 Regulation (EU) ...": zetfout zonder "of"
        return ("doc", handelingen(t[h.start():], taal)[0].doc, h.end())
    m = KOPPEL[taal].match(t, p)
    if not m:
        return None
    q, vz = m.end(), m.group(0).strip(" ,")
    d = re.compile(r"(?:and|en)(?:\s+(?:in|of|van))?\s+(?:[Aa]nnex|[Bb]ijlage|[Aa]rticle|[Aa]rtikel)").match(t, q)
    if d:   # "artikel 45 septies van en bijlage VII bij Verordening ...": het document staat achter de volgende verwijzing
        return ("keten", None, m.end())
    return na_koppel(t, q, taal, "of" if bijlage and vz in ("to", "bij") else vz)

def na_koppel(t, q, taal, vz="of"):
    h = re.compile(r"(?:the |de |het )?").match(t, q)
    m = HANDELING[taal].match(t, h.end())
    if m:
        g = handelingen(t[m.start():], taal)[0]
        vervolg = re.compile(r"\s*(?:\(\d+\)\s*)?(?:,|and|or|en|of)\s*" + NUMMER).match(t, m.end())
        return ("meer" if m.group("mv") and vervolg else "doc", g.doc, m.end())
    m = DEZE[taal].match(t, q)
    if m:
        return ("eigen", None, m.end())
    m = DIE[taal].match(t, q)
    if m:
        return ("die", (soortwoord(m.group("s")), bijwoord(m.group("bij"))), m.end())
    m = MEER[taal].match(t, q)
    if m:
        return ("meer", None, m.end())
    for rx, d in VERDRAG[taal]:
        m = rx.match(t, q)
        if m:
            return ("verdrag", d, m.end())
    m = BIJLAGE_VAN[taal].match(t, q)
    if m:
        return ("bijlage", m.group(0), m.end())
    m = DE_[taal].match(t, q)
    if m and not re.match(r"\s+(?:on|of|van|inzake|betreffende|No|nr)\b", t[m.end():]):
        return ("de", (soortwoord(m.group("s")), bijwoord(m.group("bij"))), m.end())
    m = re.compile(r"(?:the |de |het )?([A-Z][A-Za-z]*[A-Z]{2,}\w*)\b").match(t, q)
    if m and m.group(1) not in AFK_GEWOON:
        return ("anders", m.group(1), m.end())
    m = re.compile(r"(?:the |de |het )?" + NUMMER).match(t, q)
    if m and m.group("vl"):   # "Article 8(1) of (EU) 2022/2555": het soortwoord ontbreekt
        return ("zondersoort", None, m.end())
    if vz.split(" ")[-1] in ("of", "van", "in", "under", "uit"):
        m = ANDERS[taal].match(t, q)
        if m and not re.search(r"[.;:]", m.group(0)):
            if vz.split(" ")[-1] in ("of", "van") or re.search(r"[A-Z]", m.group(0)[3:]):
                return ("anders", m.group(0), m.end())
    return None

# ---------------------------------------------------------------- artikelen in de tekst
ART_WOORD = {"en": re.compile(r"\b(?P<w>[Aa]rticle|ARTICLE|Art\.)(?P<mv>s|S)?\s+(?=\d)"), "nl": re.compile(r"\b(?P<w>[Aa]rtikel|ARTIKEL|[Aa]rt\.)(?P<mv>en|EN)?\s+(?=\d)")}
NUMM = {"en": re.compile(r"(?P<n>\d+[a-z]{0,2})(?![\w/])(?P<l>(?:\s?\(\w{1,5}\))*)"),
        "nl": re.compile(rf"(?P<n>\d+(?:[a-z]{{1,2}}\b|\s?(?:{LAT})\b)?)(?![\w/])(?P<l>(?:\s?\(\w{{1,5}}\))*)")}
VOEG = re.compile(r"(?:[\s,]|\band/or\b|\ben/of\b|\band\b|\bor\b|\bto\b|\ben\b|\bof\b|\btot en met\b|\btot\b|\bas well as\b|\balsmede\b|\bjuncto\b|\bevenals\b|\brespectively\b|\brespectievelijk\b|\bonderscheidenlijk\b|\bbut not\b|\bmaar niet\b|\bin conjunction with\b|\bread in conjunction with\b|\bet seq\b\.?|\ben (?:verder|volgende)\b|\be\.v\.|[–-])+")
DETAILWOORD = {"en": re.compile(r"(?:(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|last|introductory|and|or|to|,)\s+)*(?P<w>paragraphs?|points?|subparagraphs?|sub-paragraphs?|indents?|sentences?|letters?|items?|parts?|part|wording|phrase|introductory (?:part|wording|phrase)|alternatives?|clause)\b"),
               "nl": re.compile(r"(?:(?:eerste|tweede|derde|vierde|vijfde|zesde|zevende|achtste|laatste|inleidende|aanhef|en|of|tot en met|,)\s+)*(?P<w>leden|lid|punten|punt|onder|onderdeel|onderdelen|alinea['’]s|alinea|streepjes?|zin|zinnen|letters?|aanhef en|aanhef|inleidende (?:formule|zin)|sub)(?![\w-])")}
LABEL = {"en": re.compile(r"\(\w{1,5}\)(?:\(\w{1,5}\))*"), "nl": re.compile(rf"(?:\(?(?:[a-z]{{1,4}}|\d{{1,3}}[a-z]?)(?:\s(?:{LAT}))?\)|\(\w{{1,5}}\))+")}
KAAL = {"en": re.compile(r"\d+[a-z]?\b"), "nl": re.compile(rf"\d+(?:[a-z]\b|\s(?:{LAT})\b)?\b")}

ZIJDELINGS = r"(?:in some Member States|in sommige lidstaten|where applicable|where appropriate|where relevant|if applicable|as applicable|indien van toepassing|in voorkomend geval|waar passend|indien nodig|where necessary)"
ONDERBREKING = re.compile(rf",?\s*(?:and|or|en|of),?\s+{ZIJDELINGS},?\s*(?=(?:points?|paragraphs?|punt|punten|lid|leden|onder)\b)")

class Artikel:
    __slots__ = ("b", "e", "n", "lid", "groep", "sleutel")
    def __init__(s, b, e, n, lid):
        s.b, s.e, s.n, s.lid = b, e, n, lid

# "Article 6(2), in conjunction with point 4 of Section A of Annex I": dat punt hoort bij de bijlage, niet bij het artikel
BIJLAGEDEEL = re.compile(r"(?:the |de |het )?(?:points?|punten|punt|paragraphs?)\s+\S+\s+(?:of|in|van)\s+(?:the |de |het )?(?:(?:Section|Part|[Aa]fdeling|[Dd]eel)\s+[A-Z\d]+\s+(?:of|van|to|bij)\s+)?(?:[Aa]nnex|[Bb]ijlage)\b")

def ter_is_voorzetsel(t, m):
    """'artikel 10 ter waarborging van' is geen artikel 10 ter."""
    return bool(re.search(r"\ster$", m.group("n")) and re.match(r"\s+(?:\w+ing(?:en)?|zake|plaatse|hoogte|inzage|attentie|gelegenheid|compensatie|controle|beschikking|goedkeuring|wille)\b", t[m.end():]))

def groepen(t, taal):
    """De artikelen per woord 'Article(s)': [{artikelen, begin, einde, samen}]; samen = met 'and', 'or' of een komma vast aan de vorige groep."""
    uit, eind = [], -1
    for k in ART_WOORD[taal].finditer(t):
        if k.start() < eind:
            continue
        p, arts, modus = k.end(), [], "art"
        while True:
            m = NUMM[taal].match(t, p)
            if m and modus == "art":
                e, n = m.end(), m.group("n")
                if taal == "nl" and ter_is_voorzetsel(t, m):
                    n = n[:-4]; e = m.start() + len(n)
                a = Artikel(p, e, zonder_latijn(n) if taal == "nl" else n, None)
                haak = re.findall(r"\((\w{1,5})\)", m.group("l") if e == m.end() else "")
                a.lid = haak[0] if haak else None
                arts.append(a); p = e
                if re.match(r"[-:]\d", t[p:]):   # "Article 37-2" (Koreaans, Japans), "artikel 2:9": geen EU-artikel
                    a.n += re.match(r"[-:]\d+", t[p:]).group(0); p += re.match(r"[-:]\d+", t[p:]).end()
                    a.e = p
                continue
            # onderdelen van het laatste artikel
            u = ONDERBREKING.match(t, p)
            if u:
                p = u.end()
            q = p
            v = VOEG.match(t, q)
            if v:
                q = v.end()
            if v and BIJLAGEDEEL.match(t, q):
                break
            d = DETAILWOORD[taal].match(t, q)
            if d:
                modus = "lid" if re.match(r"paragraph|lid|leden|points?$|punt|onder|sub-?paragraph|letter|item", d.group("w")) else modus
                if arts and arts[-1].lid is None and d.group("w") in ("paragraph", "paragraphs", "lid", "leden"):
                    x = re.compile(rf"\s+(\d+(?:[a-z]\b|\s(?:{LAT})\b)?)").match(t, d.end())
                    if x:
                        arts[-1].lid = zonder_latijn(x.group(1))
                p = d.end(); laatste = d.group("w")
                # nummers direct achter "paragraph 1", "lid 1", "punten 1 en 2" horen bij dit onderdeel
                continue
            if modus == "lid":
                x = re.compile(r"\s*").match(t, p); r = v.end() if v else x.end()
                l = LABEL[taal].match(t, r)
                if l:
                    p = l.end(); continue
                g = KAAL[taal].match(t, r)
                if g and not re.match(r"\s*(?:days|months|years|dagen|maanden|jaar)\b", t[g.end():]):
                    # "Articles 5, paragraph 1, 6 and 7": na een meervoud en een komma is een los getal weer een artikel als het hoger is
                    # dan het vorige artikel en er al een nummer bij het onderdeel stond; dat is zo zeldzaam dat het onderdeel wint
                    p = g.end(); 
                    h = re.compile(r"(?:\s?\(\w{1,5}\))+").match(t, p)
                    if h: p = h.end()
                    continue
                if taal == "nl":
                    los = re.compile(r"(?:[a-z]|i{1,3}|iv|vi{0,3}|ix)(?![\w)’'])").match(t, r)
                    if los and v is not None and re.search(r"[a-z]\b", t[r:los.end()]):
                        p = los.end(); continue
                break
            l = LABEL[taal].match(t, q)
            if l and v:
                p = l.end(); continue
            m = NUMM[taal].match(t, q)
            # "Article 68, 76 or 78", "Article 6 and 9 of ...": na een enkelvoud alleen als er na het getal weer een verwijswoord of leesteken komt
            if m and v and (k.group("mv") or re.match(r"\s*(?:[,.;:)]|$|(?:and|or|en|of|van|in|shall|may|is|are|bedoeld|genoemd|vastge|to|tot|TFEU|TEU|VWEU|VEU)\b)", t[m.end():])):
                if re.match(r"\s*(?:days|months|years|dagen|maanden|jaar|January|February|March|April|May|June|July|August|September|October|November|December)\b", t[m.end():]):
                    break
                p = q; continue
            break
        uit.append({"arts": arts, "b": k.start(), "e": p, "soort": "art"}); eind = p
    for k in BIJL_WOORD[taal].finditer(t):
        if not any(g["b"] <= k.start() < g["e"] for g in uit):
            arts = []
            for x in re.finditer(rf"\b([IVXL]+)(?:([a-z])\b|\s({LAT})\b)?(?![\w])", k.group("l")):
                n = x.group(1) + (x.group(2) or (chr(97 + LATIJN.index(x.group(3))) if x.group(3) else ""))
                arts.append(Artikel(k.start("l") + x.start(), k.start("l") + x.end(), n, None))
            uit.append({"arts": arts, "b": k.start(), "e": k.end(), "soort": "bijlage"})
    uit.sort(key=lambda g: g["b"])
    for g, h in zip(uit, uit[1:]):
        h["samen"] = bool(SAMEN.fullmatch(t[g["e"]:h["b"]]))
    return uit

BIJL_LIJST = rf"(?P<l>[IVXL]+(?:[a-z]\b|\s(?:{LAT})\b)?(?:(?:\s*,\s*(?:and |or |en |of )?|\s(?:and|or|to|en|of|tot en met)\s|[-–])[IVXL]+(?:[a-z]\b|\s(?:{LAT})\b)?(?!\w))*)(?!\w)"
BIJL_DETAIL = (r"(?:\s*,?\s*(?:(?:and|or|to|en|of|tot en met)\s+)?(?:(?:the |de |het )?(?:first|second|third|introductory|eerste|tweede|derde)\s)?"
               r"(?:Sections?|Parts?|Chapters?|Tables?|points?|paragraphs?|items?|columns?|rows?|[Aa]fdeling(?:en)?|[Dd]eel|[Dd]elen|[Hh]oofdstuk(?:ken)?|[Tt]abel(?:len)?|punten|punt|onderdeel|kolom|rij|lid|leden|indent|streepje|alinea|subparagraph|sentence)\b"
               r"(?:\s+(?:\(?[A-Z]\b\)?|\(?\d+(?:\.\d+)*[a-z]?\b\)?|\(?[a-z]{1,3}\)|[IVX]+\b)(?:\.\d+)*(?:\([a-z\d]{1,4}\))*(?:\s*(?:,|and|or|to|en|of|tot en met|\s)\s*(?:\(?[A-Z]\b\)?|\(?\d+(?:\.\d+)*[a-z]?\b\)?|\(?[a-z]{1,3}\)|[IVX]+\b)(?:\([a-z\d]{1,4}\))*)*)?)*")
BIJL_WOORD = {"en": re.compile(r"\b(?P<w>[Aa]nnex(?:es)?|ANNEX(?:ES)?)\s+" + BIJL_LIJST + BIJL_DETAIL), "nl": re.compile(r"\b(?P<w>[Bb]ijlagen?|BIJLAGEN?)\s+" + BIJL_LIJST + BIJL_DETAIL)}
SAMEN = re.compile(r"(?:[\s,]|and/or|en/of|and|or|en|of|as well as|alsmede|juncto|evenals|(?:read )?in conjunction with|in samenhang (?:gelezen )?met|to|tot en met|de|the|respectively|onderscheidenlijk|respectievelijk|" + ZIJDELINGS + r"|in|van|with|met|(?:points?|punten|punt|paragraphs?)\s+\S+\s+(?:of|in|van)\s+(?=(?:the |de |het )?(?:Section|Part|[Aa]fdeling|[Dd]eel|[Aa]nnex|[Bb]ijlage)\b)|(?:Section|Part|[Aa]fdeling|[Dd]eel)\s+[A-Z\d]+\s+(?:of|van|to|bij)\s+(?=(?:the |de |het )?(?:[Aa]nnex|[Bb]ijlage)\b))*")
# "Articles 8, 11 to 17 and Part V, Titles 1, 2 and 3 of Regulation ...": een deel of hoofdstuk als staart van dezelfde opsomming
STAART = re.compile(SAMEN.pattern + r"(?:[Pp]arts?|[Tt]itles?|[Cc]hapters?|[Ss]ections?|[Rr]ecitals?|[Dd]eel|[Dd]elen|[Tt]itels?|[Hh]oofdstuk(?:ken)?|[Aa]fdeling(?:en)?|[Oo]verweging(?:en)?)\s+(?:[IVXL]+[a-z]?|\d+|[A-Z])\b(?:(?:\s*,\s*(?:and |or |en |of )?|\s(?:and|or|to|en|of|tot en met)\s)(?:[IVXL]+[a-z]?|\d+|[A-Z])\b)*")

# ================================================================ van zin naar document
# Een regel is een alinea, een punt of een cel op het scherm. Per verwijzing in een regel: welk document en welk artikel?

ZEKER_ANDERS = "ander document: "

class Verw:
    """Een verwijzing in de tekst: plaats, soort (art, bijlage, handeling), nummer, lid en het document dat is bedoeld.
    doc: CELEX-nummer, 'VWEU'/'VEU'/'Handvest'/'Verdrag', 'ander document: ...' of None (niet zeker, zie reden).
    niet: het document dat het zeker niet is, ook als niet vaststaat welk ander document wel."""
    __slots__ = ("b", "e", "nb", "soort", "n", "lid", "doc", "reden", "hoe", "niet")
    def __init__(s, b, e, nb, soort, n, lid, doc, reden="", hoe="", niet=None):
        s.b, s.e, s.nb, s.soort, s.n, s.lid, s.doc, s.reden, s.hoe, s.niet = b, e, nb, soort, n, lid, doc, reden, hoe, niet

IN_TITEL = re.compile(r"(?:amending|repealing|supplementing|replacing|correcting|wijziging van|intrekking van|aanvulling van|vervanging van|rectificatie van|implementing|uitvoering van)\s+(?:the |de )?(?:(?:Commission|Council)\s+)?$", re.I)
VERDRAG_LOS = {"en": re.compile(r"\bTreaty on the Functioning of the European Union\b|\bTFEU\b|\bTreaty on European Union\b|\bTEU\b|\b(?:the |EU )?Charter(?: of Fundamental Rights)?(?: of the European Union)?(?:\s*\([^)]*Charter[^)]*\))?|\bthe Treaty\b"),
               "nl": re.compile(r"\bVerdrag betreffende de werking van de Europese Unie\b|\bVWEU\b|\bVerdrag betreffende de Europese Unie\b|\bVEU\b|\b(?:het )?Handvest(?: van de grondrechten)?(?: van de Europese Unie)?(?:\s*\([^)]*[Hh]andvest[^)]*\))?|\bhet Verdrag\b")}

VERDRAG_VERDER = {"en": re.compile(r"\b(?:European |United Nations |UN |[A-Z]\w+ )?Convention\b(?: (?:for|on|of|against)\b[^,;.:()]{0,120})?"), "nl": re.compile(r"\b(?:Europees |VN-)?[Vv]erdrag (?:tot|inzake|van|tegen)\b(?! de werking| betreffende)[^,;.:()]{0,120}|\bEVRM\b")}

# "amending Regulations ... and (EC) No 216/2008 of the European Parliament and of the Council and Council Regulation (EEC) No 3922/91"
TITEL_VERDER = re.compile(r"(?: of the European Parliament and of the Council| of the Council| van het Europees Parlement en de Raad| van de (?:Raad|Commissie))?,?\s+(?:and|en)\s+(?:van\s+)?(?:de\s+)?")

def genoemd(t, taal):
    """Alle genoemde handelingen en verdragen, met een vlag voor wat alleen in de titel van een ander staat ('amending Regulation ...')."""
    uit = []
    vorige_titel = False
    for g in handelingen(t, taal):
        voor = t[max(0, g.b - 60):g.b]
        titel = bool(IN_TITEL.search(voor)) or (vorige_titel and bool(re.search(r"(?:,|\band|\ben)\s+$", voor)) and (g.b - uit[-1][0].e < 12 or bool(TITEL_VERDER.fullmatch(t[uit[-1][0].e:g.b]))))
        uit.append((g, titel)); vorige_titel = titel
    for m in VERDRAG_VERDER[taal].finditer(t):
        uit.append((Genoemd(m.start(), m.end(), ZEKER_ANDERS + m.group(0)[:40], "verdrag"), False))
    for m in VERDRAG_LOS[taal].finditer(t):
        w = m.group(0)
        d = "Handvest" if re.search("Charter|Handvest", w) else "VWEU" if re.search("Functioning|werking|TFEU|VWEU", w) else "VEU" if re.search(r"TEU|VEU|Union|Unie", w) else "Verdrag"
        uit.append((Genoemd(m.start(), m.end(), d, "verdrag"), False))
    uit.sort(key=lambda x: x[0].b)
    return uit

ZIN_EIND = re.compile(r"(?<=[a-z0-9)’”])[.;]\s+(?=[A-Z‘“„(])")

def terugwijzing(regels, i, pos, taal, soort, bij):
    """Waar 'that Regulation', 'die verordening' of 'thereof' naar wijst: de laatst genoemde handeling van die soort. Staan er in
    dezelfde zin twee verschillende, dan is het niet zeker. Geeft (doc, reden)."""
    for j in range(i, max(-1, i - 60), -1):
        t = regels[j]["t"] if j < i else regels[j]["t"][:pos]
        k = [(g, ti) for g, ti in genoemd(t, taal) if soort is None or g.soort == soort]
        if soort is not None:
            zelfde = [x for x in k if x[0].bij == bij]
            k = zelfde or ([] if bij else k)
        if not k:
            if soort is None and j < i:
                return None, "thereof zonder document in de zin"
            continue
        los = [x for x in k if not x[1]] or k
        laatste = los[-1][0]
        if laatste.doc is None:
            return None, "nummer van de handeling niet eenduidig"
        zin = max([0] + [m.end() for m in ZIN_EIND.finditer(t) if m.end() <= laatste.b])
        in_zin = {g.doc for g, _ in los if g.b >= zin}
        if len(in_zin) > 1 and soort is not None:
            return None, "die verordening kan op meer dan een handeling slaan"
        return laatste.doc, ""
    return None, "geen eerder genoemde handeling van die soort"

# een bepaling die een andere wet wijzigt: daarin gaan artikelen zonder naam over de gewijzigde wet
WIJZIG_ZIN = {"en": re.compile(r"\b(?:is|are|shall be)\s+(?:hereby\s+)?(?:amended|replaced|deleted|inserted|added|corrected|modified)\b"),
              "nl": re.compile(r"\b(?:wordt|worden)\b.{0,160}?\b(?:gewijzigd|vervangen|geschrapt|ingevoegd|toegevoegd|gerectificeerd)\b|\bals volgt gewijzigd\b|\b(?:vervalt|vervallen|komt te vervallen)\b")}
WIJZIG_TITEL = {"en": re.compile(r"\b(?:Amendments?|Corrections?)\s+(?:to|of)\b", re.I), "nl": re.compile(r"\b(?:Wijziging(?:en)?|Rectificatie)\s+(?:van|in|op)\b", re.I)}
OPEN = "‘“„"
CITAAT_DICHT = re.compile(r"[’”]\s*[;.,]?\s*(?:and|en)?\s*$")

class Handeling:
    """Wat de test weet van de handeling waarin de tekst staat."""
    def __init__(s, celex, eenheden, adequaat=False, wijzigt=False):
        s.celex, s.eenheden, s.adequaat, s.wijzigt = celex, eenheden, adequaat, wijzigt
        s.wijzigt_wet = []   # bij een zuiver wijzigingsbesluit: de wetten die het volgens de titel wijzigt

# wat er voor de naam van de gewijzigde wet mag staan: "In", "Article 5 of", "The Annex to"
WIJZIG_VOOR = re.compile(r"\W*(?:(?:In|To|Aan|Bij|The|De|Het|the|de)\s+)*(?:(?:[Pp]oints?|[Pp]unt(?:en)?|[Ss]ections?|[Aa]fdeling|[Pp]art|[Dd]eel|[Tt]itle|[Tt]itel)\s+\S+\s+(?:of|in|van)\s+(?:the |de |het )?)?(?:(?:Articles?|Annex(?:es)?|Artikel(?:en)?|artikel(?:en)?|Bijlagen?|bijlagen?|title|titel)\b[^.;:]{0,80}\s(?:of|to|van|bij)\s+)?(?:the |de )?")

def gewijzigde_wet(regels, taal, titel):
    """Per regel het document waarover een wijzigingsbepaling gaat, of None. Geldt vanaf de regel die het zegt tot het volgende lid
    (bij een titel als 'Amendment to Directive ...' voor het hele artikel) of tot een andere wet wordt genoemd."""
    basis = None
    if titel and WIJZIG_TITEL[taal].search(titel):
        h = handelingen(titel, taal)
        basis = h[0].doc if len({g.doc for g in h}) == 1 else None
    uit, nu, lid, citaat = [], basis, None, False
    for r in regels:
        if citaat:   # de nieuwe tekst loopt door tot het aanhalingsteken sluit, ook over genummerde leden
            uit.append(nu); citaat = not CITAAT_DICHT.search(r["t"])
            continue
        if r["lid"] and r["lid"] != lid and not r["t"].lstrip()[:1] in OPEN:
            lid = r["lid"]; nu = basis
        t = r["t"]
        hier = nu
        if t.lstrip()[:1] not in OPEN:
            h = [g for g, ti in genoemd(t[:400], taal) if not ti and g.soort != "verdrag"][:1]
            if h and WIJZIG_VOOR.fullmatch(t[:h[0].b]):
                m = WIJZIG_ZIN[taal].search(t, h[0].b)
                if m and m.start() - h[0].e < 200 and not ZIN_EIND.search(t[h[0].e:m.start()]):
                    hier = h[0].doc
                    if t.rstrip().endswith(":"):
                        nu = hier
        elif nu:
            citaat = not CITAAT_DICHT.search(t)
        uit.append(hier)
    return uit

VOOROP = {"en": re.compile(r"(?:\s*\(\d+\))?(?:\s+of the European Parliament and of the Council)?(?:\s*\(\d+\)|\s*\([‘“][^)]*\))?\s*(?:[,(–-]\s*)?(?:and\s+)?(?:(?:more )?(?:in particular|notably|specifically|namely|especially|including)|under|see|,|\()?\s*(?:the\s+)?(?:[a-z ]{0,30}\s(?:in|of|to|under)\s+)?$"),
          "nl": re.compile(r"(?:\s*\(\d+\))?(?:\s+van het Europees Parlement en de Raad)?(?:\s*\(\d+\)|\s*\([“„][^)]*\))?\s*(?:[,(–-]\s*)?(?:en\s+)?(?:met name|in het bijzonder|meer bepaald|inzonderheid|namelijk|waaronder|,|\()?\s*(?:de\s+)?$")}
ZIJN = {"en": re.compile(r"\b(?:[Ii]ts|[Tt]heir)\s+$"), "nl": re.compile(r"\b(?:(?:in|van|met|op|bij) zijn|[Hh]aar|[Hh]un)\s+$")}
EN_BIJLAGE_DAARBIJ = re.compile(r"\s+(?:and|en)\s+(?:(?:the|its|de|zijn|haar)\s+)?(?:[Aa]nnex(?:es)?|[Bb]ijlagen?)\s+(?:thereto|thereof|daarbij|daarvan|erbij|ervan)\b")
VOOROP_WOORD = re.compile(r"in particular|notably|specifically|namely|especially|including|met name|in het bijzonder|meer bepaald|inzonderheid|namelijk|waaronder|\($|,\s*$")

# "General Comment No 2(2014) – Article 9: Accessibility": het artikel staat in de titel van een ander stuk
TITEL_NUMMER = re.compile(r"\b(?:No|nr\.?|Nr\.?)\s*\d+\s*\(\d{4}\)\s*[–—,:-]\s*$")
NIET_EIGEN = {"artikel van meer dan een andere handeling tegelijk", "die verordening kan op meer dan een andere handeling slaan", "punt in een lijst na meer dan een andere wet",
              "wijzigingsbesluit: artikel of bijlage van een van de gewijzigde wetten"}
BIJLAGE_WIJZIG = {"en": re.compile(r"\W*(?:(?:in|to) )?(?:the )?$|\b(?:inserted|added) as (?:the )?(?:new )?$", re.I), "nl": re.compile(r"\W*(?:(?:in|aan) )?(?:de )?$|\b(?:ingevoegd|toegevoegd) als (?:de )?(?:nieuwe )?$", re.I)}

def verwijzingen_in(regels, taal, act, plaats, titel, bestaat):
    """Alle verwijzingen in de regels van een artikel, bijlage of overweging. bestaat(celex, soort, nummer, lid) -> True, False of None (onbekend)."""
    uit = []
    regels = [{**r, "t": gewone_letters(r["t"])} for r in regels]
    wijz = gewijzigde_wet(regels, taal, titel) if plaats != "overweging" else [None] * len(regels)
    eigen_artikelen = plaats == "bijlage" and any(not r["tabel"] and re.match(r"\s*(?:Article|Artikel|ARTICLE|ARTIKEL)\s+\d+\s*(?:$|[.:\n])", r["t"]) for r in regels)
    citaat = False
    hele_taal = taal
    for i, r in enumerate(regels):
        t = r["t"]
        taal = taal_van(t, hele_taal)
        if wijz[i] and t.lstrip()[:1] in OPEN:
            citaat = True
        in_citaat = citaat
        if citaat and CITAAT_DICHT.search(t):
            citaat = False
        verw = []
        alleen_eigen = plaats == "artikel" and not wijz[i] and not any(x_.doc != act.celex and x_.soort != "verdrag" for r_ in regels if r_["lid"] == r["lid"] for x_, _ in genoemd(r_["t"], taal))
        gs = groepen(t, taal)
        qs = [wijst_naar(t, g["e"], taal, g["soort"] == "bijlage") for g in gs]
        for x, g in enumerate(gs):
            doc, reden, hoe = None, "", ""
            q = qs[x]
            if q is None and g["soort"] == "bijlage" and re.match(r"\s*,?\s*(?:thereto|daarbij|erbij)\b", t[g["e"]:]):
                q = ("daarvan", None, g["e"])
            elif q is None and g["soort"] == "art" and EN_BIJLAGE_DAARBIJ.match(t, g["e"]):
                q = ("daarvan", None, g["e"])   # "Artikel 5 en de bijlage daarbij blijven van toepassing"
            if q and q[0] != "keten":
                doc, reden, hoe = duid(q, regels, i, g["e"], taal, act, wijz[i] if in_citaat or t.lstrip()[:1] in OPEN else None, plaats)
            else:
                # zelf geen document genoemd: staat het achter een volgende verwijzing in dezelfde opsomming?
                y = x + 1
                verplicht = q is not None
                while y < len(gs) and gs[y]["samen"] and (qs[y] is None or qs[y][0] == "keten"):
                    y += 1
                kd = None
                if y < len(gs) and gs[y]["samen"]:
                    kd, kr, kh = duid(qs[y], regels, i, gs[y]["e"], taal, act, wijz[i] if in_citaat else None, plaats)
                    # "Article 6(4) and Article 9(2) of Regulation (EU) 2016/679": het document achter de laatste geldt voor de hele opsomming
                    doc, reden, hoe = kd, kr, "keten " + kh
                elif y == x + 1:
                    p = g["e"]
                    while (st := STAART.match(t, p)) and st.end() > p:
                        p = st.end()
                    if p > g["e"]:
                        q2 = wijst_naar(t, p, taal)
                        if q2 and q2[0] in ("doc", "eigen", "die", "verdrag", "daarvan", "anders"):
                            doc, reden, hoe = duid(q2, regels, i, p, taal, act, wijz[i] if in_citaat else None, plaats)
                            hoe = "keten " + hoe
                if not hoe:
                    lijst = lijst_van(regels, i, g["b"], taal, act) if g["soort"] == "art" else None
                    voor = genoemd(t[:g["b"]], taal)
                    vm = None
                    if voor and voor[-1][0].doc != act.celex:
                        tussen = t[voor[-1][0].e:g["b"]]
                        if VOOROP[taal].fullmatch(tussen) and VOOROP_WOORD.search(tussen.rstrip()):
                            vm = voor[-1][0]
                    zijn = ZIJN[taal].search(t[:g["b"]])
                    ander = [x_ for x_, ti in voor if x_.doc != act.celex and x_.soort != "verdrag"]
                    if g["soort"] == "art" and TITEL_NUMMER.search(t[:g["b"]]):
                        doc, hoe = ZEKER_ANDERS + "stuk met een eigen nummer", "titel"
                    elif zijn and act.adequaat and plaats != "artikel":
                        doc, hoe = ZEKER_ANDERS + "buitenlands recht", "adequaatheid"
                    elif zijn and not wijz[i]:
                        zin = max([0] + [m.end() for m in ZIN_EIND.finditer(t) if m.end() <= g["b"]])
                        if zijn.group(0)[0].isupper():   # "Decision 2009/766/EC is hereby repealed. Its Article 5 ...": de vorige zin
                            zin = max([0] + [m.end() for m in ZIN_EIND.finditer(t) if m.end() < zin])
                            voor = voor + [(Genoemd(m.start(), m.end(), act.celex, "eigen"), False) for m in DEZE[taal].finditer(t, zin, g["b"])]
                        docs = {x_.doc for x_, ti in voor if x_.b >= zin and not ti}
                        doc, hoe = (docs.pop() if len(docs) == 1 else None), "zijn"
                        reden = "" if doc else "'its Article' zonder zeker document"
                    elif vm is not None and re.search(r"in particular|notably|specifically|namely|especially|including|met name|in het bijzonder|meer bepaald|inzonderheid|namelijk|waaronder|\(\s*$", t[vm.e:g["b"]]):
                        doc, hoe = vm.doc, "voorop"
                    elif wijz[i] and g["soort"] == "bijlage" and not in_citaat and BIJLAGE_WIJZIG[taal].search(t[:g["b"]]) and (WIJZIG_ZIN[taal].search(t) or t.rstrip().endswith(":") or re.search(r"(?:inserted|added|ingevoegd|toegevoegd) (?:as|als)", t)):
                        doc, hoe = wijz[i], "wijziging"   # "Annex V is deleted": de bijlage van de gewijzigde wet
                    elif wijz[i] and g["soort"] == "bijlage" and not in_citaat:
                        doc, reden, hoe = None, "bijlage zonder naam in een wijzigingsbepaling", "wijziging"
                    elif wijz[i]:
                        doc, hoe = wijz[i], "wijziging"
                    elif voor and re.fullmatch(r"\s*(?:\(\d+\)\s*)?,?\s*", t[voor[-1][0].e:g["b"]]) and voor[-1][0].doc != act.celex:
                        # "Directive 2003/4/EC, Article 7": waarschijnlijk van die richtlijn, maar het kan ook een opsomming zijn
                        eigen = all(bestaat(act.celex, "art" if g["soort"] == "art" else "bijlage", a.n, a.lid) for a in g["arts"])
                        doc, hoe = (None if eigen else voor[-1][0].doc), "direct erachter"
                        reden = "" if doc else "artikel direct achter een andere wet"
                    elif r["tabel"] and re.match(r"\s*(?:Article|Artikel|Annex|Bijlage)", t, re.I):
                        doc, reden, hoe = None, "losse vermelding in een tabel", "tabel"
                    elif act.adequaat and plaats != "artikel":
                        doc, hoe = ZEKER_ANDERS + "buitenlands recht", "adequaatheid"
                    elif lijst is not None:
                        doc, hoe = lijst
                        reden = "" if doc else "punt in een lijst na meer dan een andere wet"
                    elif eigen_artikelen and g["soort"] == "art":
                        doc, hoe = ZEKER_ANDERS + "artikel van de bijlage", "bijlage met artikelen"
                    elif act.wijzigt_wet and plaats in ("bijlage", "overweging"):
                        # overweging of bijlage van een zuiver wijzigingsbesluit: de nieuwe tekst hoort bij de gewijzigde wet
                        doc, hoe = (act.wijzigt_wet[0] if len(act.wijzigt_wet) == 1 else None), "wijziging"
                        reden = "" if doc else "wijzigingsbesluit: artikel of bijlage van een van de gewijzigde wetten"
                    elif plaats == "wijzigingsoverweging":
                        # Noemt de overweging alleen de gewijzigde wet, dan gaat een artikel zonder naam daarover; het wijzigingsbesluit
                        # zelf heet er altijd "this Regulation".
                        genoemde = {x_.doc for r_ in regels for x_, ti in genoemd(r_["t"], taal) if not ti and x_.soort != "verdrag"}
                        if act.wijzigt and genoemde == {act.wijzigt} and all(bestaat(act.wijzigt, "art" if g["soort"] == "art" else "bijlage", a.n, a.lid) for a in g["arts"]):
                            doc, reden, hoe = act.wijzigt, "", "gewijzigde wet"
                        else:
                            doc, reden, hoe = None, "overweging van een wijzigingsbesluit: artikel zonder naam", "kaal"
                    elif plaats == "overweging" and g["soort"] == "art" and (ander or re.match(r"\s*:\s+[A-Z]", t[g["e"]:])):
                        # in een overweging heet een eigen artikel meestal "Article 5 of this Regulation"; na een andere wet is een kaal artikel niet zeker
                        doc, reden, hoe = None, "artikel zonder naam in een overweging die ook een andere wet noemt", "kaal"
                    else:
                        doc, hoe = act.celex, "kaal"
                        if ander:
                            hoe = "kaal na andere wet"
                        if x and gs[x]["samen"] and qs[x - 1] and qs[x - 1][0] in ("doc", "die", "verdrag", "anders", "bijlage", "de", "meer"):
                            hoe = "kaal na ander document"
            for k, a in enumerate(g["arts"]):
                d, re_, ho = doc, reden, hoe
                if "-" in a.n or ":" in a.n:
                    if d == act.celex:
                        d, ho = ZEKER_ANDERS + "artikelnummer " + a.n, "buitenlands nummer"
                soort = "art" if g["soort"] == "art" else "bijlage"
                if ho.startswith("kaal") and d == act.celex:
                    b = bestaat(act.celex, soort, a.n, a.lid)
                    if b is False:
                        zonder_lid = alleen_eigen and a.lid and bestaat(act.celex, soort, a.n, None)
                        d, re_ = None, ("lid bestaat niet (meer): " if zonder_lid else "") + "deze wet heeft geen " + ("artikel " if soort == "art" else "bijlage ") + a.n + (f"({a.lid})" if a.lid else "")
                verw.append(Verw(g["b"] if k == 0 else a.b, a.e, a.b, soort, a.n, a.lid, d, re_, ho, act.celex if d is None and re_ in NIET_EIGEN else None))
        for g in handelingen(t, taal):
            verw.append(Verw(g.b, g.e, g.b, "handeling", None, None, g.doc, "" if g.doc else "nummer van de handeling niet eenduidig", "genoemd"))
        uit.append(verw)
    # Een nummer dat deze wet niet heeft, vlak na hetzelfde nummer met de naam van een wet erbij: een formulier dat eerst "Article 7(a)(i),
    # (ii) or (iii) of Regulation (EU) No 910/2014" schrijft en in de vakjes eronder alleen "Article 7(a)(i)".
    for i, l in enumerate(uit):
        for v in l:
            if v.doc is None and v.reden.startswith(("deze wet heeft geen", "losse vermelding")):
                eerder = {x.doc for k in uit[max(0, i - 5):i] for x in k if x.soort == v.soort and x.n == v.n and x.doc and x.hoe == "genoemd"}
                if len(eerder) == 1:
                    v.doc, v.reden, v.hoe = eerder.pop(), "", "eerder genoemd"
    # Noemt dit stuk ook kale artikelen met een nummer dat deze wet niet heeft (een bijlage bij een uitvoeringshandeling die over de
    # artikelen van de wet zelf gaat), dan is ook een nummer dat toevallig wel bestaat niet zeker.
    hoogste = max([int(re.match(r"art-(\d+)", u).group(1)) for u in act.eenheden if re.match(r"art-\d", u)] or [0])
    if plaats != "artikel" and any(v.soort == "art" and v.doc is None and v.reden.startswith("deze wet heeft geen") and int(re.match(r"\d+", v.n).group(0)) > hoogste for l in uit for v in l):
        for l in uit:
            for v in l:
                if v.soort == "art" and v.hoe.startswith("kaal") and v.doc == act.celex:
                    v.doc, v.reden = None, "andere artikelen zonder naam in dit stuk bestaan niet in deze wet"
    return uit

def taal_van(t, taal):
    """Een Engelse zin in de Nederlandse tekst (vaste tekst in een technische bijlage) lezen als Engels, en andersom."""
    en, nl = len(re.findall(r"\b(?:the|of the|and|shall|in accordance)\b", t)), len(re.findall(r"\b(?:de|het|een|van|en|wordt)\b", t))
    if taal == "nl" and (en >= 3 and en > 2 * nl or not nl and re.search(r"\b[Tt]he\b", t)):
        return "en"
    if taal == "en" and (nl >= 3 and nl > 2 * en or nl >= 2 and not en):
        return "nl"
    return taal

def lijst_van(regels, i, b, taal, act):
    """'(a) Article 15 (right to erasure);' onder 'the following provisions of Regulation (EU) 2018/1725:': het document uit de aanhef.
    Geeft (doc, 'lijst') of None als het geen punt in zo'n lijst is."""
    r = regels[i]
    if not re.fullmatch(r"\W*(?:the |de |het )?(?:(?:first|second|third|fourth) (?:sub)?paragraph of |points? \([a-z]+\) of |the .{0,40}? of )?", r["t"][:b]) or not (r["d"] or r["lb"]):
        return None
    for j in range(i - 1, -1, -1):
        v = regels[j]
        if v["d"] < r["d"] or (not v["lb"] and r["lb"]):
            if not v["t"].rstrip().endswith(":"):
                return None
            named = [g for g, ti in genoemd(v["t"], taal) if not ti]
            if named and re.search(r"(?:following|volgende) (?:provisions|articles|bepalingen|artikelen) (?:of|van) (?:the |de )?$", v["t"][:named[-1].b], re.I):
                return named[-1].doc, "lijst"   # "the following provisions of Directive 2001/86/EC:"
            docs = {g.doc for g in named if g.doc != act.celex}
            if not docs or DEZE[taal].search(v["t"]) and not re.search(r"follow|volgende", v["t"]):
                return None
            return (docs.pop() if len(docs) == 1 else None, "lijst")
    return None

def duid(q, regels, i, pos, taal, act, geciteerd, plaats):
    """Van 'waar wijst het naar' naar een document: (doc, reden, hoe)."""
    s, w = q[0], q[1]
    if s == "doc":
        return w, "" if w else "nummer van de handeling niet eenduidig", "genoemd"
    if s == "eigen":
        return (geciteerd or act.celex), "", "eigen"
    if s == "verdrag":
        return w, "", "verdrag"
    if s == "anders":
        return ZEKER_ANDERS + w, "", "anders"
    if s == "meer":
        h = {g.doc for g in handelingen(regels[i]["t"][pos:pos + 200], taal)[:2]}
        ander = (len(h) > 1 or re.match(r"\W*(?:of|to|van|bij) (?:those|die) ", regels[i]["t"][pos:])) and act.celex not in h and not DEZE[taal].match(regels[i]["t"][pos:].lstrip(" ofvan"))
        return None, f"artikel van meer dan een {'andere ' if ander else ''}handeling tegelijk", "meer"
    if s == "zondersoort":
        return None, "nummer zonder soort handeling", s
    if s == "bijlage":
        p = q[2]
        m = KOPPEL[taal].match(regels[i]["t"], p) or re.compile(r"\s+to\s+").match(regels[i]["t"], p)
        if m:
            q2 = na_koppel(regels[i]["t"], m.end(), taal)
            if q2 and q2[0] not in ("bijlage", "eigen"):
                return duid(q2, regels, i, m.start(), taal, act, geciteerd, plaats)
        if plaats == "artikel" and re.match(r"(?:this|deze|dit) (?:Chapter|Section|Title|hoofdstuk|afdeling|titel)\b", w.strip()):
            return (geciteerd or act.celex), "", "eigen"   # "Artikel 36 van dit hoofdstuk"
        return ZEKER_ANDERS + "artikel van " + w.strip(), "", "bijlage"
    if s in ("die", "daarvan", "de"):
        soort, bij = w if w else (None, "")
        t = regels[i]["t"][:pos]
        if s == "daarvan" and not re.search(r"(?:thereof|thereto|daarvan|ervan|daarbij|erbij)", t[-9:]):
            t = regels[i]["t"][:q[2]]
        zin = max([0] + [m.end() for m in ZIN_EIND.finditer(t)])
        if s == "daarvan" and act.adequaat and plaats != "artikel":
            return ZEKER_ANDERS + "buitenlands recht", "", "adequaatheid"
        if s == "daarvan" and not genoemd(t[zin:], taal) and (DEZE[taal].search(t[zin:]) or re.search(r"\b(?:This|this|Deze|deze|Dit|dit) (?:Section|Chapter|Title|Part|afdeling|hoofdstuk|titel|deel)\b", t[zin:])):
            return act.celex, "", "eigen"   # "does not comply with this Directive, in particular Articles 21 and 23 thereof"
        if s == "daarvan":   # "a service falling within the scope of this Regulation, in particular in relation to Articles 4 and 5 thereof": het dichtstbij genoemde
            deze = [m.end() for m in DEZE[taal].finditer(t, zin)]
            if deze and deze[-1] > max([g.e for g, _ in genoemd(t, taal)] + [0]):
                return (geciteerd or act.celex), "", "eigen"
        d, reden = terugwijzing(regels, i, pos, taal, soort, bij)
        if reden == "die verordening kan op meer dan een handeling slaan" and act.celex not in {g.doc for g, _ in genoemd(t[zin:], taal)} and not DEZE[taal].search(t[zin:]):
            reden = "die verordening kan op meer dan een andere handeling slaan"
        if s == "de" and d is not None and (d == act.celex or re.match(r"\s+(?:[A-Z]|Europese)", regels[i]["t"][q[2]:])):
            d = None   # "de Verordening Europese digitale identiteit": een roepnaam
        if d is None and s == "de":
            reden = "'the Regulation' zonder nummer"
        return d, reden, s
    return None, "niet herkend", s

# ================================================================ de links op het scherm

class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

# Per regel op het scherm (alinea, punt, cel): de tekst, de links met hun plaats in die tekst, en waar de regel staat.
REGELS_JS = r"""(o) => {
  const BLOK = 'p,li,td,th,div,table,ul,ol,h1,h2,h3,h4,h5,h6,article,details,section,dl,dd,dt,blockquote,pre';
  const uit = [], geteld = new Set();
  const taalVan = el => { const n = el.closest('.nl,.en,[lang]'); return !n ? '' : n.classList.contains('nl') ? 'nl' : n.classList.contains('en') ? 'en' : (n.getAttribute('lang') || '').slice(0, 2); };
  document.querySelectorAll(o.wortel).forEach(w => {
    let kop = '';
    [w, ...w.querySelectorAll(BLOK)].forEach(el => {
      if (/^H[1-6]$/.test(el.tagName) && el.id) kop = el.id;
      if (el.querySelector(BLOK) || el.closest(o.weg)) return;
      let t = '', lb = ''; const links = [];
      const loop = n => {
        if (n.nodeType === 3) { t += n.nodeValue; return; }
        if (n.nodeType !== 1 || n.matches(o.over)) return;
        if (n.matches('.lb')) { lb = n.textContent; return; }
        if (n.tagName === 'BR') { t += '\n'; return; }
        const b = t.length;
        n.childNodes.forEach(loop);
        // data-act: op de uitgebreide eIDAS-pagina opent zo'n link het detailpaneel van die handeling
        if (n.matches(o.link)) { links.push([b, t.length, n.dataset.act ? '#act/' + n.dataset.act : n.getAttribute('href') || '']); geteld.add(n); }
      };
      el.childNodes.forEach(loop);
      if (!t.trim()) return;
      const art = el.closest('article'), rij = el.closest('.rij'), par = el.closest('.par'), pt = el.closest('.pt');
      const pl = pt && pt.querySelector(':scope > .pl'); if (pl) lb = pl.textContent;
      const d = /(?:^| )d(\d)/.exec((pt || el).className || '');
      uit.push({u: art ? art.id : rij ? rij.id : kop, lid: par ? (par.querySelector('.pn') || {textContent: ''}).textContent.replace(/[\s.()]/g, '') : '',
        d: d ? +d[1] : 0, lb: lb.replace(/[()\s.]/g, ''), taal: taalVan(el), tabel: !!el.closest('table'), slot: !!el.closest('.dtail'), t: t.replace(/\u00a0/g, ' '), links});
    });
  });
  const over = [];
  document.querySelectorAll(o.wortel).forEach(w => w.querySelectorAll(o.link).forEach(a => { if (!geteld.has(a) && !a.closest(o.weg)) over.push(a.outerHTML.slice(0, 160)); }));
  return {regels: uit, over};
}"""
LEZER = {"wortel": "#main article.u, #main details.ow:not(.begr) .rij span[lang]", "weg": ".abtns,.opdr,.anum", "over": "sup.noot,button,.pn", "link": "a.xr"}
# .vd is de vergelijking met de oude tekst, .oldblk en .gone de oude tekst zelf: geen geldende wettekst
E_WEG = ".abtns,.anum,.anum2,.at,.uitv-wrap,.opennote,.dlhint,.delnote,.oldblk,.gonearts,.gone,.diffhint,.langtag,.ol,.pn,.amsum,.amrow,.chap,.secth"
EIDAS = {"wortel": "#text", "weg": E_WEG, "over": "sup,button,.vd", "link": "a.xref:not(.etsi)"}
EIDAS_DOC = {"wortel": "#docbody", "weg": E_WEG + ",details.preface,.structnote,.note,.dlang", "over": "sup,button,.vd", "link": "a.xref:not(.etsi)"}

def lees_pagina(map_):
    """Alle regels van een pagina, per handeling, taal en stand. Draait in een eigen proces met een eigen browser."""
    from playwright.sync_api import sync_playwright
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Stil, directory=SITE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    delen = []   # (handeling, taal, stand, regels, links buiten een regel)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="chrome")   # lokaal: de geinstalleerde Chrome
        page = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-GB").new_page()
        page.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda r: r.abort())
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/{map_}/", wait_until="load")
        def voeg(h, stand, r, taal=None):
            for t in ((taal,) if taal else ("en", "nl")):
                delen.append((h, t, stand, [x for x in r["regels"] if x["taal"] == t]))
            los = [x for x in r["regels"] if x["links"] and x["taal"] not in ("en", "nl")]
            delen.append((h, "", stand, r["over"] + [x["t"][:120] for x in los]))
        if page.locator("script#wet").count():
            d = json.loads(page.locator("script#wet").text_content())
            for h in d["handelingen"]:
                if not h["eenheden"]:
                    continue
                page.evaluate("h => { location.hash = '#' + h; }", h["id"])
                page.wait_for_function("h => { const a = document.querySelector('article.u'); return a && a.id.startsWith(h + '/'); }", arg=h["id"], timeout=30000)
                standen = [""] + (["officieel"] if page.locator("#optOff").count() else [])
                for stand in standen:
                    if stand:
                        page.evaluate("() => document.getElementById('optOff').click()")
                    for t in ("en", "nl"):
                        if not page.locator(f"button[data-t='{t}']").count():
                            continue
                        page.evaluate("t => document.querySelector(`button[data-t='${t}']`).click()", t)
                        # openklappen vult een blok overwegingen; wachten tot elk blok gevuld is
                        page.evaluate("""() => { document.querySelectorAll('details.ow:not(.begr)').forEach(d => { d.open = true; }); }""")
                        page.wait_for_function("() => [...document.querySelectorAll('details.ow:not(.begr)')].every(d => d.querySelector('.rij'))", timeout=30000)
                        voeg(h["id"], stand, page.evaluate(REGELS_JS, LEZER), t)
                if len(standen) > 1:
                    page.evaluate("() => document.getElementById('optOff').click()")
        elif page.locator("script#struct").count():   # de uitgebreide eIDAS-pagina
            voeg("reg", "", page.evaluate(REGELS_JS, EIDAS))
            ids = page.evaluate("() => { const d = JSON.parse(document.getElementById('docs').textContent).docs; return Object.keys(d).filter(k => d[k].kind === 'cir'); }")
            gehad = set()   # de artikelen staan bij elke taalkeuze in beide talen op de pagina: een keer lezen
            for taal in ("en", "nl"):   # aanhef en bijlagen staan alleen in de gekozen taal op de pagina
                page.evaluate("t => { const b = [...document.querySelectorAll('.langsw button, #talen button')].find(b => Object.values(b.dataset).includes(t)); b.click(); }", taal)
                nu = set()
                for did in ids:
                    page.evaluate("h => { location.hash = '#doc/' + h; }", did)
                    page.wait_for_function("nr => { const a = document.querySelector('.dmeta a[data-act]'); return a && a.dataset.act === nr; }", arg=did[4:].replace("-", "/"), timeout=30000)
                    standen = ["", "oorspronkelijk"] if page.locator("#optCons").count() else [""]
                    for stand in standen:
                        if stand:
                            page.evaluate("() => document.getElementById('optCons').click()")
                        x = page.evaluate(REGELS_JS, EIDAS_DOC)
                        x["regels"] = [r for r in x["regels"] if (did, stand, r["taal"], r["u"]) not in gehad]
                        voeg(did, stand, x)
                        nu = nu | {(did, stand, r["taal"], r["u"]) for r in x["regels"]}
                    if len(standen) > 1:
                        page.evaluate("() => document.getElementById('optCons').click()")
                gehad |= nu
        browser.close()
    srv.shutdown()
    return map_, delen

# ================================================================ wat er op de site staat

def blok(html, id_):
    m = re.search(rf'<script id="{id_}"[^>]*>(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else None

def leden(u):
    """De nummers van leden, definities en punten van een artikel, uit de gegevens."""
    uit = set()
    for taal in ("en", "nl"):
        for p in u.get(taal) or []:
            if p.get("n"):
                uit.add(zonder_latijn(str(p["n"])))
            for b in p.get("b") or []:
                uit |= {zonder_latijn(str(x["l"])) for x in b if x.get("l")}
    return uit

class Wereld:
    """Alle handelingen op de site: welke artikelen en leden bestaan, en welke pagina bij welk CELEX-nummer hoort."""
    def __init__(s, mappen):
        s.per_pagina, s.per_celex, s.html, s.wet = {}, {}, {}, {}
        for m in mappen:
            pad = os.path.join(SITE, m, "index.html")
            if not os.path.exists(pad):
                continue
            html = open(pad, encoding="utf-8").read()
            d = blok(html, "wet")
            if not d:
                if '<script id="struct"' in html:
                    s.eidas_html = html
                continue
            for h in d["handelingen"]:
                adequaat = bool(re.search(r"adequate (?:protection|level)|adequacy", str((h.get("titel") or {}).get("en"))))
                a = Handeling(h["celex"], {u["id"]: leden(u) for u in h["eenheden"] if not u.get("weg")}, adequaat, h["wijzigt"])
                ti = re.match(r"(?:on )?amending\s+(.*?)(?=\s+(?:pursuant|as regards|adopting|to |concerning)|$)", str((h.get("titel") or {}).get("en")))
                a.wijzigt_wet = sorted({g.doc for g in handelingen(ti.group(1), "en") if g.doc}) if ti else []
                a.ongenummerd = {u["id"]: len(u.get("en") or u.get("nl") or []) for u in h["eenheden"]}
                a.h, a.map, a.titels = h, m, {u["id"]: u.get("titel") or {} for u in h["eenheden"]}
                s.per_pagina[m, h["id"]] = a
                if h["celex"] not in s.per_celex or h["hoofd"]:
                    s.per_celex[h["celex"]] = a
        s.eidas_ids, s.eidas_acts = set(), {}
        html = getattr(s, "eidas_html", None)
        if html:
            D, ST, CO, DO = blok(html, "data"), blok(html, "struct"), blok(html, "cons"), blok(html, "docs")["docs"]
            for x in D["acts"]:
                jaar, nr = x["nr"].split("/")
                s.eidas_acts[x["nr"]] = f"3{jaar}{'D' if 'besluit' in x['type'] else 'R'}{int(nr):04d}"
            for u in D["units"]:
                s.eidas_ids |= {u["id"]} | {p["id"] for p in u["paras"] if p.get("id")}
            for bron in (ST, CO):
                for did, x in bron.items():
                    for it in (x.get("en") or []):
                        if it.get("id"):
                            s.eidas_ids.add(it["id"])
            s.eidas_docs = {k for k, v in DO.items() if v.get("kind") == "cir"}

    def ankers(s, map_, href, d, taal):
        """De leden waar een link naar dit artikel op uit kan komen. De lezer linkt alleen op de eigen pagina en in het Engels naar een lid;
        de Nederlandse nummering kan verschillen en daar gaat de link bewust naar het artikel."""
        if not d.eenheid or not href.startswith("#") or href.startswith("#doc/") or taal != "en":
            return ()
        if map_ == "eidas":
            return {zonder_latijn(re.sub(r"^def-", "", i[len(d.eenheid) + 1:])) for i in s.eidas_ids if i.startswith(d.eenheid + "-")}
        a = s.per_pagina.get((map_, href[1:].split("/")[0]))
        u = next((u for u in a.h["eenheden"] if u["id"] == d.eenheid), None) if a else None
        return {str(p["n"]) for p in u.get("en") or [] if p.get("n") and p.get("k") != "x"} if u else ()

    def zeker_doel(s, v, bekend):
        """Staat vast waar deze verwijzing over gaat, en bestaat het doel?"""
        if not v.doc or v.doc.startswith(ZEKER_ANDERS):
            return False
        if v.doc in VERDRAG_CELEX:
            return v.soort == "art" and any(re.fullmatch(VERDRAG_CELEX[v.doc] + v.n.zfill(3), c) for c in bekend)
        if v.soort != "handeling" and v.doc in s.per_celex:
            return bool(s.bestaat(v.doc, v.soort, v.n, None))
        return v.doc in s.per_celex or bekend.get(v.doc) is not None

    def bestaat(s, celex, soort, n, lid):
        a = s.per_celex.get(celex)
        if not a:
            return None
        u = ("art-" if soort == "art" else "annex-") + n
        if u not in a.eenheden:
            return False
        if not lid or soort != "art" or lid in a.eenheden[u] or not a.eenheden[u]:
            return True
        # een artikel waarvan de leden geen nummer hebben ("Article 113(3)"): tel ze
        return lid.isdigit() and not any(x.isdigit() for x in a.eenheden[u]) and int(lid) <= a.ongenummerd.get(u, 0)

ELI = re.compile(r"^https?://eur-lex\.europa\.eu/eli/([a-z_]+)/(\d+)/(\d+)(?:/\d{4}-\d{2}-\d{2})?(?:/oj)?(?:/[a-z]{3})?/?$")
EUR = re.compile(r"^https?://eur-lex\.europa\.eu/legal-content/(EN|NL)/(?:TXT|ALL|AUTO)/\?uri=CELEX(?::|%3A)(\d{5}[A-Z]{1,2}\d{4}|1\d{4}[A-Z](?:/TXT|\d{3})?)$")

class Doel:
    __slots__ = ("celex", "eenheid", "lid", "fout")
    def __init__(s, celex=None, eenheid=None, lid=None, fout=""):
        s.celex, s.eenheid, s.lid, s.fout = celex, eenheid, lid, fout

def doel_van(href, map_, w, bekend, taal):
    """Waar een link heen gaat: CELEX-nummer, artikel en lid. fout = het adres of het doel bestaat niet."""
    m = ELI.match(href)
    if m:
        eli = "/".join(m.groups())
        c = w.per_eli.get(eli)
        return Doel(c) if c else Doel(fout=f"ELI-adres {eli} bestaat niet volgens Cellar")
    m = EUR.match(href)
    if m:
        c = m.group(2)
        if m.group(1).lower() != taal:
            return Doel(c, fout=f"EUR-Lex in een andere taal ({m.group(1)})")
        if c[0] == "3" and not bekend.get(c, None) is not None:
            return Doel(c, fout=f"CELEX {c} bestaat niet volgens Cellar")
        return Doel(c)
    if map_ == "eidas":
        if href.startswith("#act/"):
            c = w.eidas_acts.get(href[5:])
            return Doel(c, fout="" if c else f"{href} is geen handeling op de pagina")
        if href.startswith("#doc/"):
            d = href[5:].split("/")
            if d[0] not in w.eidas_docs or (len(d) > 1 and d[1] not in w.eidas_ids):
                return Doel(fout=f"{href} bestaat niet op de pagina")
            h = w.per_pagina.get(("eidas-regulation", d[0][4:]))
            return Doel(h.celex if h else None, d[1][len(d[0]) + 1:] if len(d) > 1 else None, fout="" if h else "handeling onbekend")
        if href.startswith("#"):
            x = href[1:]
            if x not in w.eidas_ids:
                return Doel("32014R0910", fout=f"{href} bestaat niet op de pagina")
            m = re.match(r"((?:art|annex)-[0-9a-zA-Z]+)(?:-(?:def-)?(.+))?$", x)
            return Doel("32014R0910", m.group(1), zonder_latijn(m.group(2)) if m.group(2) else None)
    m = re.match(r"^\.\./([^/#]+)/(?:index\.html)?(?:#((?:art|annex)-.+))?$", href)
    if m and m.group(1) == "eidas":   # van een andere leesversie naar de uitgebreide eIDAS-pagina
        return doel_van("#" + m.group(2), "eidas", w, bekend, taal) if m.group(2) else Doel("32014R0910")
    if m and not m.group(2):
        h = next((a for (p, _), a in w.per_pagina.items() if p == m.group(1) and a.h["hoofd"]), None)
        return Doel(h.celex) if h else Doel(fout=f"{href} bestaat niet op de site")
    m = re.match(r"^(?:\.\./([^/#]+)/)?(?:index\.html)?#([^/]+)(?:/(.+))?$", href)
    if not m:
        return Doel(fout=f"onbekend soort adres: {href}")
    h = w.per_pagina.get((m.group(1) or map_, m.group(2)))
    if not h:
        return Doel(fout=f"{href} bestaat niet op de site")
    if not m.group(3):
        return Doel(h.celex)
    x = m.group(3)
    if x in h.eenheden:
        return Doel(h.celex, x)
    k = next((u for u in sorted(h.eenheden, key=len, reverse=True) if x.startswith(u + "-")), None)
    if not k:
        return Doel(h.celex, x, fout=f"{x} bestaat niet in {h.celex}")
    lid = zonder_latijn(re.sub(r"^def-", "", x[len(k) + 1:]))
    return Doel(h.celex, k, lid, "" if lid in h.eenheden[k] else f"{k} heeft geen lid of punt {lid}")

VERDRAG_CELEX = {"VWEU": r"1\d{4}E", "VEU": r"1\d{4}M", "Handvest": r"1\d{4}P", "Verdrag": r"1\d{4}[EMCA]"}

def oordeel(v, doel, bekend, ankers=()):
    """goed, fout of onzeker, met de reden en de soort fout. v: de verwijzing volgens de zin (None: niet herkend). ankers: de leden van
    het doelartikel waar deze link naartoe kan."""
    if v is None:
        return "onzeker", "linktekst is geen herkende verwijzing", "niet herkend"
    if v.niet and doel.celex == v.niet:
        return "fout", v.reden, "andere wet"
    if v.doc is None:
        return "onzeker", v.reden, "onzeker"
    if v.doc.startswith(ZEKER_ANDERS):
        return "fout", f"gaat over een {v.doc}", "andere tekst (nationaal recht, bijlage, reglement)"
    if v.doc in VERDRAG_CELEX:
        if doel.celex and re.match(VERDRAG_CELEX[v.doc], doel.celex):
            nr = doel.celex[6:] if len(doel.celex) == 9 else None
            if v.soort == "art" and (nr is None or nr != v.n.zfill(3)):
                return "fout", f"artikel {v.n} linkt naar " + (f"artikel {int(nr)}" if nr else "het hele verdrag"), "ander artikel"
            return "goed", "", ""
        return "fout", f"gaat over {v.doc}", "verdrag of Handvest"
    wet = v.doc
    if wet in bekend and bekend[wet] is None:
        # Schrijffout in de wet: "Verordening (EU) 2018/1972" is een richtlijn. Sinds 2015 is het nummer per jaar uniek, dus het document staat vast.
        zelfde = [c for c in (wet[:5] + x + wet[6:] for x in "RLD") if wet[1:5] >= "2015" and bekend.get(c) is not None]
        if len(zelfde) == 1:
            wet = zelfde[0]
        elif doel.fout:
            return "fout", doel.fout, "adres of doel bestaat niet"
    if v.doc not in bekend:
        return "onzeker", f"{v.doc} staat niet in celex_bekend.json: draai met --ophalen", "celex onbekend"
    if bekend[wet] is None:
        return "onzeker", f"{v.doc} bestaat niet volgens Cellar (schrijffout in de wet?)", "celex bestaat niet"
    if doel.fout and doel.celex in (None, wet):
        return "fout", doel.fout, "lid of punt bestaat niet" if "geen lid" in doel.fout and doel.eenheid == ("art-" if v.soort == "art" else "annex-") + str(v.n) else "adres of doel bestaat niet"
    if doel.celex != wet:
        soort = "naam van een wet linkt naar een andere wet" if v.soort == "handeling" else "andere wet"
        return "fout", f"gaat over {wet}, link gaat naar {doel.celex}", soort
    if v.soort == "handeling":
        return ("goed", "", "") if not doel.eenheid else ("fout", f"link op de hele wet gaat naar {doel.eenheid}", "ander artikel")
    if doel.eenheid:
        if doel.eenheid != ("art-" if v.soort == "art" else "annex-") + v.n:
            return "fout", f"{v.soort} {v.n} linkt naar {doel.eenheid}", "ander artikel"
        if doel.lid and doel.lid != v.lid:
            return "fout", f"lid {v.lid} linkt naar lid {doel.lid}", "ander artikel"
        if not doel.lid and v.lid and v.lid in ankers:
            return "fout", f"lid {v.lid} staat op de pagina, maar de link gaat naar het hele artikel", "lid niet gelinkt"
    return "goed", "", ""

# ================================================================ alles samen

def eenheden_van(delen, map_, w):
    """De regels per artikel, bijlage of overweging, met de handeling waarin ze staan."""
    for hid, taal, stand, regels in delen:
        if not taal:
            continue
        eidas = map_ == "eidas"
        a = w.per_pagina.get(("eidas-regulation", "eidas" if hid == "reg" else hid[4:]) if eidas else (map_, hid))
        per, nu, vorige = {}, None, None
        for r in regels:
            u = r["u"]
            if eidas and hid != "reg":
                if "Rechtsgrondslag:" in r["t"]:   # eigen toelichting van de site boven de aanhef
                    continue
                u = u[len(hid) + 1:] if u.startswith(hid + "-") else u
                if not re.match(r"(?:art|annex)\b", u):   # aanhef: elke overweging apart
                    m = re.match(r"\s*\((\d+)\)\s", r["t"])
                    if u != vorige:
                        nu = "aanhef"; vorige = u
                    if m:
                        nu = "rct-" + m.group(1)
                    u = nu
                else:
                    vorige = r["u"]
            else:
                u = u.split("/")[-1]
            per.setdefault(u, []).append(r)
        for u, rs in per.items():
            act, plaats = a, "bijlage" if u.startswith("annex") else "overweging" if re.match("rct|aanhef", u) else "artikel"
            m = re.match(r"rct-(\d{4})-(\d+)-", u)
            if m:   # overweging van een wijzigingsbesluit
                x = next(x for x in a.h.get("owWijz") or [] if x["kort"] == f"{m.group(1)}/{m.group(2)}")
                act, plaats = Handeling(handelingen(x["naam"]["en"], "en")[0].doc, {}, wijzigt=a.celex), "wijzigingsoverweging"
            titel = (a.titels.get(re.sub(r"^(annex)-([ivx]+)", lambda m: m.group(1) + "-" + m.group(2).upper(), u)) or {}).get(taal) if a else None
            yield hid, taal, stand, u, act, plaats, titel, rs

def taalvergelijk(per_eenheid, bestaat):
    """Tweede ronde: de andere taal van hetzelfde artikel. Noemt die bij hetzelfde nummer wel een document en deze taal niet, dan telt
    dat document. Zo verraadt 'Article 2(1) thereof' een Nederlands 'artikel 2, lid 1' dat niet over de eigen wet gaat."""
    for sleutel, talen in per_eenheid.items():
        if len(talen) < 2:
            continue
        zeker, twijfel = {}, {}
        for t, (act, verw) in talen.items():
            twijfel[t] = {(v.soort, v.n) for l in verw for v in l if v.soort != "handeling" and v.doc is None and not v.reden.startswith(("deze wet", "lid bestaat", "'the Regulation'", "thereof zonder"))}
            z = defaultdict(set); kaal = defaultdict(int)
            for l in verw:
                for v in l:
                    if v.soort == "handeling" or not v.doc:
                        continue
                    if v.hoe.startswith("kaal") or v.hoe in ("wijziging", "adequaatheid"):
                        kaal[v.soort, v.n] += 1
                    z[v.soort, v.n].add((v.doc, v.hoe.startswith("kaal")))
            zeker[t] = z
        # een vervallen lid ("Article 27(4)"): noemen beide talen hetzelfde artikel en lid van de eigen wet, dan is het die wet
        weg = [{(v.soort, v.n, v.lid) for l in verw for v in l if v.reden.startswith("lid bestaat niet")} for act, verw in talen.values()]
        for act, verw in talen.values():
            for l in verw:
                for v in l:
                    if (v.soort, v.n, v.lid) in weg[0] & weg[-1] and v.reden.startswith("lid bestaat niet"):
                        v.doc, v.hoe, v.reden = act.celex, "vervallen lid", ""
        for t, (act, verw) in talen.items():
            ander = zeker["nl" if t == "en" else "en"]
            for l in verw:
                for v in l:
                    if v.soort == "handeling":
                        continue
                    o = ander.get((v.soort, v.n))
                    if not o:
                        # de andere taal noemt hetzelfde artikel, maar laat zien dat het niet zeker van de eigen wet is
                        if v.hoe.startswith("kaal") and v.doc == act.celex and (v.soort, v.n) in twijfel["nl" if t == "en" else "en"]:
                            v.doc, v.reden = None, "in de andere taal is niet zeker van welke wet dit artikel is"
                        continue
                    docs = {d for d, k in o}
                    if v.hoe == "wijziging":
                        continue
                    genoemd_ = {d for d, k in o if not k}
                    if v.hoe.startswith("kaal") and v.doc == act.celex and v.doc not in docs and len(genoemd_) == 1:
                        v.doc, v.hoe = next(iter(genoemd_)), "andere taal"
                    elif v.doc is None and docs == {act.celex} and v.reden in ("'the Regulation' zonder nummer", "thereof zonder document in de zin"):
                        v.doc, v.hoe, v.reden = act.celex, "andere taal", ""
                    elif v.doc is None and len(docs) == 1 and len(genoemd_) == 1 and not v.reden.startswith("artikel van meer"):
                        v.doc, v.hoe, v.reden = next(iter(genoemd_)), "andere taal", ""

def zin_om(t, b, e):
    """De zin waarin de link staat."""
    grenzen = [0] + [m.end() for m in ZIN_EIND.finditer(t)] + [len(t)]
    i = max(g for g in grenzen if g <= b)
    j = min(g for g in grenzen if g >= e)
    return t[i:j].strip().replace("\n", " "), b - i

def hoort_bij(verw, b, e, t):
    """De verwijzing waar een linktekst over gaat: het eerste artikel of de eerste bijlage erin, anders de genoemde handeling."""
    raak = [v for v in verw if v.nb < e and v.e > b]
    if not raak and re.fullmatch(r"\d+", t[b:e]):   # "artikel 12, lid 2 tot en met 9": dat is een lid, geen artikel
        voor = [v for v in verw if v.soort == "art" and v.e <= b and re.fullmatch(r"\s*(?:tot en met|t/m|to|and|en|,|–|-|\()\s*\(?", t[v.e:b])]
        if voor:
            v = voor[-1]
            return Verw(v.b, e, v.nb, "art", v.n, t[b:e], v.doc, v.reden, v.hoe)
    art = [v for v in raak if v.soort != "handeling" and v.nb >= b - 1]
    if art:
        return min(art, key=lambda v: v.nb)
    return min((v for v in raak if v.soort == "handeling"), key=lambda v: abs(v.b - b), default=None)

VOORZETSEL = re.compile(r"(?:pursuant to|defined in|gedefinieerd in|omschreven in|under|referred to in|in accordance with|provided for in|laid down in|set out in|within the meaning of|op grond van|krachtens|overeenkomstig|uit hoofde van|in de zin van|bedoeld in)(?: de| het| the)?\s*$")

VOORZETSEL_LOS = re.compile(r"\b(?:in|under|by|to|bij|krachtens)(?: de| het| the)?\s*$")

SAMEN_LOS = re.compile(r"(?:,? (?:lid|leden|punten?|onder|points?)\s[^,;.]{1,12})*[\s,]*(?:(?:and|en|or|of)\s+)?(?:(?:the|de)\s+)?")

def groep_eind(l, v, t):
    """Einde van de rij artikelen waar v bij hoort: 'Article 8(3), Article 9 and Article 10'."""
    e = v.e
    for x in l:
        if x.soort == "art" and x.b >= e and SAMEN_LOS.fullmatch(t[e:x.b]):
            e = x.e
    return e

# "services listed in Annex III and referred to in Article 7 of Regulation (EU) 2018/1724", "de in bijlage III vermelde diensten, waarnaar in
# artikel 7 van Verordening (EU) 2018/1724 wordt verwezen": twee aanduidingen van hetzelfde, de tweede met een andere wet
NAAST = {"en": re.compile(r"[^;.:]{0,40}?,? (?:and|or) (?:as )?(?:further )?(?:referred to|listed|set out|laid down|defined|specified|described|provided for|mentioned|covered) (?:in|by|under)(?: the)?\s*$"),
         "nl": re.compile(r"[^;.:]{0,110}?(?:,? waarnaar in|,? waarvan sprake is in|,? (?:en|of) (?:als )?(?:bedoeld|genoemd|vermeld|opgenomen|omschreven|vastgelegd) in|,? (?:en|of) (?:die )?(?:in|bij))(?: de| het)?\s*$")}

def zelfde_opsomming(alles):
    """Derde ronde, over de hele handeling. Een artikel zonder naam is toch niet zeker van de eigen wet als er verderop in de zin een
    andere wet staat, en
      - die wet elders in dezelfde handeling bij precies dit artikel en lid wordt genoemd; of
      - het om een opsomming met steeds hetzelfde voorzetsel gaat: 'notifications pursuant to Article 3, of requests pursuant to
        Article 8(3), and of submissions pursuant to Articles 14 and 15 of Regulation (EU) 2022/1925'."""
    elders = defaultdict(set)
    for hid, taal, act, rs, verw in alles:
        for l in verw:
            for v in l:
                if v.soort == "art" and v.lid and v.doc and v.doc != act.celex and re.match(r"3\d{4}", v.doc):
                    elders[hid, taal, v.n, v.lid].add(v.doc)
    for hid, taal, act, rs, verw in alles:
        for r, l in zip(rs, verw):
            t = r["t"]
            vorige = None
            for v in l:
                if v.soort != "handeling" and v.doc == act.celex and v.hoe.startswith("kaal") and VOORZETSEL_LOS.search(t[:v.b]):
                    volgt = next((x for x in l if x.soort != "handeling" and x.b >= groep_eind(l, v, t) and not SAMEN_LOS.fullmatch(t[v.e:x.b])), None)
                    if volgt and volgt.doc and volgt.doc != act.celex and re.match(r"3\d{4}", volgt.doc) and NAAST[taal].fullmatch(t[groep_eind(l, v, t):volgt.b]):
                        v.doc, v.reden = None, "staat naast een aanduiding met een andere wet"
                        continue
                if v.soort != "art" or v.doc != act.celex or not v.hoe.startswith("kaal"):
                    vorige = None
                    continue
                if vorige and SAMEN_LOS.fullmatch(t[vorige.e:v.b]):   # "Article 8(3), Article 9 and Article 10"
                    v.doc, v.reden, vorige = None, vorige.reden, v
                    continue
                vorige = None
                eind = min([m.start() for m in ZIN_EIND.finditer(t) if m.start() >= v.e] + [len(t)])
                later = [x for x in l if x.soort == "art" and v.e < x.b < eind and x.doc and x.doc != act.celex and re.match(r"3\d{4}", x.doc)]
                # ook "Article 3(2), point (b), but not point (c) of Regulation (EU) 2022/1925"
                dichtbij = [x for x in l if x.soort == "handeling" and v.e < x.b < eind and x.b - v.e < 60]
                if any(x.doc in elders[hid, taal, v.n, v.lid] for x in later + dichtbij):
                    v.doc, v.reden = None, "hetzelfde artikel en lid hoort elders in dit stuk bij een andere wet"
                    vorige = v
                    continue
                vz = VOORZETSEL.search(t[:v.b])
                # "corruption as defined in Article 4(2) and misappropriation as defined in Article 4(3) of that Directive": ook als niet vaststaat welke
                later += [x for x in l if x.soort == "art" and v.e < x.b < eind and x.doc is None and x.niet == act.celex]
                for x in later:
                    vz2 = VOORZETSEL.search(t[:x.b])
                    if vz and vz2 and vz.group(0).split()[0] == vz2.group(0).split()[0] and re.match(r"(?:, (?:and |en )?(?:of|van) | (?:and|en) (?!\d|Article|artikel))", t[groep_eind(l, v, t):x.b]) and not re.search(r"\b(?:shall|may|should|is|are|kan|kunnen|moet|moeten|zijn|wordt|worden|stelt|stellen)\b|;", t[v.e:x.b]):
                        v.doc, v.reden, vorige = None, "opsomming die op een andere wet eindigt", v
                        break

def controleer_pagina(map_, delen, w, bekend):
    """Beoordeelt alle links van een pagina. Geeft (links, zonder link, tegenstrijdig, los)."""
    links, zonder, los, mist, lid_los = [], Counter(), [], Counter(), []
    per = defaultdict(dict); alles = []
    for hid, taal, stand, x in delen:
        if not taal:
            los += [f"{hid} {stand}: {y}" for y in x]
    for hid, taal, stand, u, act, plaats, titel, rs in eenheden_van(delen, map_, w):
        verw = verwijzingen_in(rs, taal, act, plaats, titel, w.bestaat)
        per[hid, stand, u][taal] = (act, verw)
        alles.append((hid, taal, stand, u, act, plaats, rs, verw))
    taalvergelijk(per, w.bestaat)
    zelfde_opsomming([(hid, taal, act, rs, verw) for hid, taal, stand, u, act, plaats, rs, verw in alles])
    gezien, per_lid = {}, defaultdict(lambda: defaultdict(set))
    for hid, taal, stand, u, act, plaats, rs, verw in alles:
        for r, vs in zip(rs, verw):
            t, bezet = r["t"], []
            mist[hid, stand, taal] += sum(1 for v in vs if not any(v.b < e and v.e > b for b, e, _ in r["links"]) and w.zeker_doel(v, bekend))
            k = (hid, u, taal, t, tuple(map(tuple, r["links"])))
            if gezien.setdefault(k, stand) != stand:   # dezelfde regel met dezelfde links in een andere stand (officiele of oorspronkelijke tekst)
                continue
            for b, e, href in r["links"]:
                v = hoort_bij(vs, b, e, t)
                d = doel_van(href, map_, w, bekend, taal)
                ankers = w.ankers(map_, href, d, taal)
                uit, reden, soort = oordeel(v, d, bekend, ankers if v and v.lid and re.search(rf"\(\s*{re.escape(v.lid)}\s*\)", t[b:e]) else ())
                if uit == "goed" and not d.lid and v.lid and v.lid in ankers and v.soort == "art" and soort == "" and t[e:e + 1] != ")":
                    lid_los.append(f"{hid} {u}{' lid ' + r['lid'] if r['lid'] else ''}: {re.sub(r'\s+', ' ', t[b:e + 24])}")
                # een artikel of bijlage die op de site staat: de link moet daar uitkomen en niet aan het begin van die wet. Bestaat het artikel daar niet (vervallen), dan is het begin goed.
                if uit == "goed" and v.soort != "handeling" and not d.eenheid and not re.match(r"https?:", href) and w.bestaat(d.celex, v.soort, v.n, None):
                    uit, reden, soort = "fout", f"{v.soort} {v.n} staat op de site, maar de link opent alleen het begin van die wet", "artikel niet gelinkt"
                if uit == "goed" and (MIDDENIN.match(t[e - 1:e + 1]) or b and MIDDENIN.match(t[b - 1:b + 1]) or t[b:e].count("(") > t[b:e].count(")")
                                      or v.soort == "handeling" and b >= v.b and re.search(r"\d", t[e:v.e])
                                      or taal == "en" and d.lid and t.startswith(f"({v.lid})", e)):   # "Article 21" met een link naar lid 2: "(2)" valt erbuiten
                    uit, reden, soort = "fout", "de linktekst begint of eindigt midden in de verwijzing", "linktekst afgebroken"
                zin, pos = zin_om(t, b, e)
                links.append({"pagina": map_, "handeling": hid, "plaats": u + (f" lid {r['lid']}" if r["lid"] else "") + (f" punt {r['lb']}" if r["lb"] else ""),
                              "soort_plaats": plaats, "stand": stand, "taal": taal, "zin": zin, "positie": pos, "linktekst": t[b:e], "href": href,
                              "verwacht": None if v is None else {"document": v.doc, "soort": v.soort, "nummer": v.n, "lid": v.lid, "herkend": v.hoe},
                              "oordeel": uit, "reden": reden, "soort_fout": soort})
                bezet.append((b, e))
                if v is not None and v.soort != "handeling" and d.celex:
                    per_lid[hid, u, r["lid"], v.soort, v.n][taal].add(d.celex)
            for v in vs:
                if any(v.b < e and v.e > b for b, e in bezet):
                    continue
                if v.doc is None:
                    zonder["niet zeker"] += 1
                elif v.doc.startswith(ZEKER_ANDERS) or v.doc in VERDRAG_CELEX:
                    zonder["ander document zonder CELEX (nationaal recht, verdrag, bijlage)"] += 1
                elif v.doc == act.celex:
                    if v.soort != "handeling":
                        zonder["eigen " + ("artikel" if v.soort == "art" else "bijlage")] += 1
                else:
                    zonder[{"art": "artikel", "bijlage": "bijlage", "handeling": "naam"}[v.soort] + " van een andere handeling"] += 1
    # hetzelfde artikelnummer in hetzelfde lid, met in het Engels een andere wet als doel dan in het Nederlands
    tegen = [(k, sorted(x["en"]), sorted(x["nl"])) for k, x in per_lid.items() if x["en"] and x["nl"] and not x["en"] & x["nl"]]
    return links, zonder, tegen, los, mist, lid_los

def controleer_paneel(w, delen, bekend):
    """Het paneel 'Verwezen vanuit' op de uitgebreide eIDAS-pagina: elk citaat staat in de bron, en het vetgedrukte artikel is het
    artikel van eIDAS waar het paneel bij hoort."""
    refs = blok(w.eidas_html, "extra")["refs"]
    teksten = defaultdict(list)   # (bron, taal) -> [(regel zonder spaties, plaatsen, verwijzingen)]
    per = defaultdict(dict); alles = []
    for hid, taal, stand, u, act, plaats, titel, rs in eenheden_van(delen, "eidas", w):
        verw = verwijzingen_in(rs, taal, act, plaats, titel, w.bestaat)
        per[hid, stand, u][taal] = (act, verw)
        alles.append((hid, taal, u, rs, verw))
    taalvergelijk(per, w.bestaat)
    for hid, taal, u, rs, verw in alles:
        for r, vs in zip(rs, verw):
            plek = [i for i, c in enumerate(r["t"]) if not c.isspace()]
            teksten[hid, taal].append((u, "".join(r["t"][i] for i in plek), plek, vs, r["t"]))
    kaal = lambda x: re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", x).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    uit = []
    for taal, per_doel in refs.items():
        for eenheid, lijst in per_doel.items():
            for x in lijst:
                m = re.search(r"<b>(.*?)</b>", x["s"])
                voor, kern, na = (kaal(x["s"][:m.start()]).lstrip("…")[-60:], kaal(m.group(1)), kaal(x["s"][m.end():]).rstrip("…")[:40]) if m else ("", "", "")
                bron = "reg" if x["k"] == "r" else x["src"]
                gevonden, plekken = None, 0
                at = x.get("at") or ""
                # het citaat kan over meer regels lopen: zoek eerst in elke regel met veel tekst ervoor en erna, dan met steeds minder
                for v_, n_ in ((60, 40), (60, 0), (12, 12), (0, 40), (0, 12), (12, 0), (6, 1)):
                    for u, t, plek, vs, heel in teksten[bron, taal]:
                        if x["k"] == "r" and u != x["src"]:
                            continue
                        if x["k"] == "d" and at.startswith(bron + "-art") and u != at[len(bron) + 1:] and not at[len(bron) + 1:].startswith(u + "-"):
                            continue
                        p = t.find(voor[-v_:] + kern + na[:n_]) if v_ else t.find(kern + na[:n_])
                        if p >= 0 and kern:
                            b = p + (len(voor[-v_:]) if v_ else 0)
                            gevonden, plekken = hoort_bij(vs, plek[b], plek[b + len(kern) - 1] + 1, heel) or gevonden, plekken + 1
                        if gevonden:
                            break
                    if gevonden:
                        break
                tgt = x["tgt"]
                if tgt not in w.eidas_ids:
                    d = Doel("32014R0910", fout=f"{tgt} bestaat niet op de pagina")
                else:
                    mm = re.match(r"((?:art|annex)-[0-9a-zA-Z]+)(?:-(?:def-)?(.+))?$", tgt)
                    d = Doel("32014R0910", mm.group(1), zonder_latijn(mm.group(2)) if mm.group(2) else None)
                    if mm.group(1) != eenheid:
                        d.fout, d.celex = f"{tgt} staat bij {eenheid}", None
                if not plekken:
                    o = ("onzeker", "citaat staat niet in de tekst van de bron", "citaat niet gevonden")
                else:
                    o = oordeel(gevonden, d, bekend)
                uit.append({"pagina": "eidas", "handeling": x["src"], "plaats": at, "soort_plaats": "paneel", "stand": "", "taal": taal, "zin": kaalspatie(x["s"]),
                            "positie": len(kaalspatie(x["s"][:m.start()])) if m else 0, "linktekst": re.sub(r"<[^>]+>", "", m.group(1)) if m else "", "href": "#" + tgt,
                            "verwacht": None if gevonden is None else {"document": gevonden.doc, "soort": gevonden.soort, "nummer": gevonden.n, "lid": gevonden.lid, "herkend": gevonden.hoe},
                            "oordeel": o[0], "reden": o[1], "soort_fout": o[2]})
    # andersom: elke link in de geldende tekst naar een ander artikel van eIDAS hoort precies een keer in het paneel van dat artikel
    deel = lambda i: re.match(r"(?:art|annex)-[0-9a-zA-Z]+", i).group(0)
    tekst, paneel = Counter(), Counter((taal, x["k"], x["src"], x["tgt"]) for taal, per_doel in refs.items() for l in per_doel.values() for x in l)
    for hid, taal, stand, u, act, plaats, titel, rs in eenheden_van(delen, "eidas", w):
        if stand:
            continue
        for r in rs:
            if r["slot"]:   # ondertekening en voetnoten onder het laatste artikel: die neemt het paneel niet op
                continue
            for b, e, href in r["links"]:
                if re.match(r"#(?:art|annex)-", href) and href[1:] in w.eidas_ids and not (hid == "reg" and deel(href[1:]) == deel(u)):
                    tekst[(taal, "r", deel(u), href[1:]) if hid == "reg" else (taal, "d", hid, href[1:])] += 1
    verschil = [(k, tekst[k], paneel[k]) for k in sorted(set(tekst) | set(paneel)) if tekst[k] != paneel[k]]
    return uit, verschil

MIDDENIN = re.compile(r"\d\d|[^\W\d_]{2}")   # "2016/679en" is een zetfout in de bron, geen afgebroken link

def kaalspatie(x):
    return re.sub(r"<[^>]+>", "", x)

def controleer_bwb(map_, delen, w):
    """Nederlandse wetgeving: elke link staat in hetzelfde artikel in de bron, met dezelfde tekst en hetzelfde doel."""
    from lxml import etree
    bron = os.path.join(HIER, "alle-" + map_)
    mist = Counter()
    per_id = {a.celex: (hid, a) for (m, hid), a in w.per_pagina.items() if m == map_}
    uit = []
    def doc_van(x):
        m = re.search(r"(BWB[RV]\d{7})(?:.*?[&;]artikel=([^&]+))?", x)
        return (m.group(1), m.group(2)) if m else (x, None)
    for hid, taal, stand, regels in delen:
        a = w.per_pagina[map_, hid]
        xml = sorted(f for f in os.listdir(bron) if f.startswith(a.celex) and f.endswith(".xml")) if os.path.isdir(bron) else []
        if not taal:
            continue
        verw = defaultdict(list)
        for f in xml[-1:]:
            for art in etree.parse(os.path.join(bron, f)).iter("artikel"):
                nr = re.sub(r"^Artikel\s+", "", art.get("label") or "").strip()
                for r in art.iter("intref", "extref"):
                    verw[nr].append((re.sub(r"\s+", " ", "".join(r.itertext())).strip(), doc_van(r.get("doc") or "")))
        mist[hid, stand, taal] += max(0, sum(map(len, verw.values())) - sum(len(r["links"]) for r in regels))
        for r in regels:
            for b, e, href in r["links"]:
                u = r["u"].split("/")[-1]; nr = u[4:] if u.startswith("art-") else u
                m = re.match(r"#([^/]+)(?:/art-(.+))?$", href)
                ec = EUR.match(href) or ELI.match(href)
                doel = (w.per_pagina[map_, m.group(1)].celex, m.group(2)) if m and (map_, m.group(1)) in w.per_pagina else (ec.group(2), None) if ec and ec.re is EUR else doc_van(href)
                tekst = re.sub(r"\s+", " ", r["t"][b:e]).strip()
                kan = [d for x, d in verw.get(nr, []) if x == tekst] or [d for x, d in verw.get(nr, []) if x.replace(" ", "") == tekst.replace(" ", "")]
                if not kan:
                    o = ("onzeker", "geen verwijzing met deze tekst in dit artikel in de bron", "niet in de bron")
                elif doel not in kan and not (doel[1] is None and doel[0] in {d for d, _ in kan} and not m):
                    o = ("fout", f"bron: {kan[0]}, link: {doel}", "ander doel dan de bron")
                elif m and m.group(2) and "art-" + m.group(2) not in w.per_pagina[map_, m.group(1)].eenheden:
                    o = ("fout", f"{href} bestaat niet op de pagina", "adres of doel bestaat niet")
                else:
                    o = ("goed", "", "")
                zin, pos = zin_om(r["t"], b, e)
                uit.append({"pagina": map_, "handeling": hid, "plaats": u, "soort_plaats": "artikel", "stand": stand, "taal": taal, "zin": zin, "positie": pos,
                            "linktekst": r["t"][b:e], "href": href, "verwacht": {"document": kan[0][0], "soort": "bron", "nummer": kan[0][1], "lid": None, "herkend": "bron"} if kan else None,
                            "oordeel": o[0], "reden": o[1], "soort_fout": o[2]})
    return uit, mist

# ================================================================ de stand: verdwijnen er geen links?

STAND = os.path.join(HIER, "links_stand.json")

def nieuwe_stand(map_, delen, mist):
    """{'pagina handeling taal': [links, zekere verwijzingen zonder link], 'pagina taal': kenmerk van de tekst}. De officiele of
    oorspronkelijke tekst van een handeling telt apart ('handeling:officieel')."""
    uit, tekst = {}, defaultdict(list)
    for hid, taal, stand, regels in delen:
        if taal and regels:
            k = uit.setdefault(f"{map_} {hid}{':' + stand if stand else ''} {taal}", [0, mist[hid, stand, taal]])
            k[0] += sum(len(r["links"]) for r in regels)
            tekst[taal] += [f"{hid} {stand} {re.sub(r'\s+', ' ', r['t'])}" for r in regels]
    uit.update({f"{map_} {taal}": hashlib.sha1("\n".join(sorted(l)).encode()).hexdigest()[:12] for taal, l in tekst.items() if l})
    return {k: v for k, v in uit.items() if v != [0, 0]}

def vergelijk_stand(oud, nu):
    """Fouten ten opzichte van de vastgelegde stand. Is de tekst van de pagina gelijk, dan mag er geen link af. Is de tekst veranderd, dan
    mogen er zoveel verwijzingen zonder link bij als er verwijzingen bij kwamen of af gingen, plus een marge van 3 of 3%."""
    uit = []
    for k, v in nu.items():
        if not isinstance(v, list) or k not in oud:
            continue
        pagina, _, taal = k.split(" ")
        (l0, z0), (l1, z1) = oud[k], v
        marge = max(3, round(0.03 * (l0 + z0)))
        if nu.get(f"{pagina} {taal}") == oud.get(f"{pagina} {taal}") and l1 < l0:
            uit.append(f"{k}: {l1} links, dat waren er {l0} bij dezelfde tekst")
        elif l1 < l0 - max(0, l0 + z0 - l1 - z1) - marge or z1 > z0 + abs(l1 + z1 - l0 - z0) + marge:
            uit.append(f"{k}: {l1} links en {z1} zekere verwijzingen zonder link, dat waren er {l0} en {z0}")
    return uit

# ================================================================ Cellar

def alle_celex(paginas, w):
    """Elk CELEX-nummer dat in de teksten wordt genoemd."""
    uit = {a.celex for a in w.per_celex.values() if re.match(r"3\d{4}[A-Z]", a.celex)}
    for map_, delen in paginas:
        for hid, taal, stand, regels in delen:
            if taal:
                for r in regels:
                    uit |= {g.doc for g in handelingen(gewone_letters(r["t"]), taal) if g.doc}
                    uit |= {m.group(2) for m in (EUR.match(l[2]) for l in r["links"]) if m and m.group(2)[0] == "3"}
    return uit

# ================================================================ verslag

def main():
    args = sys.argv[1:]
    pad = args.pop(args.index("--json") + 1) if "--json" in args else None
    vast, bijhouden = "--stand" in args, "--bijhouden" in args
    ophalen, args = "--ophalen" in args, [a for a in args if not a.startswith("-")]
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    werkset = {l["map"] for l in cfg["leesversies"] if l.get("onderdeel") == "werkset"}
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
    w = Wereld(dict.fromkeys(alle))
    mappen.sort(key=lambda m: -os.path.getsize(os.path.join(SITE, m, "index.html")) * (3 if m == "eidas" else 1))   # de zwaarste eerst
    with ProcessPoolExecutor(max(1, min(6, os.cpu_count() or 2, len(mappen) or 1))) as pool:
        paginas = list(pool.map(lees_pagina, mappen))
    t1 = time.time()
    bekend = json.load(open(BEKEND, encoding="utf-8")) if os.path.exists(BEKEND) else {}
    nieuw = sorted(alle_celex(paginas, w) - set(bekend))
    if ophalen and nieuw:
        celex_nazoeken.vul_aan(nieuw)
        bekend = celex_nazoeken.lees()
    elif nieuw:
        print(f"LET OP test_links: {len(nieuw)} CELEX-nummers staan niet in celex_bekend.json (draai met --ophalen): {' '.join(nieuw[:8])}")
    w.per_eli = {e: c for c, e in bekend.items() if e}
    links, zonder, tegen, stand, lid_los = [], Counter(), [], {}, []
    for map_, delen in paginas:
        if any(a.h.get("bwb") for (m, _), a in w.per_pagina.items() if m == map_):
            l, mist = controleer_bwb(map_, delen, w)
            links += l; stand.update(nieuwe_stand(map_, delen, mist))
            continue
        l, z, tg, los, mist, ll = controleer_pagina(map_, delen, w, bekend)
        lid_los += ll
        stand.update(nieuwe_stand(map_, delen, mist))
        for x in los[:5]:
            fout(f"{map_}: link buiten een regel, niet gecontroleerd: {x}")
        if map_ == "eidas":
            lp, verschil = controleer_paneel(w, delen, bekend)
            l += lp
            if verschil:
                fout(f"paneel 'Verwezen vanuit': {len(verschil)} verschillen met de links in de tekst, bijvoorbeeld")
                for (taal, k, src, tgt), n, m in verschil[:6]:
                    print(f"     {src} ({taal}) linkt {n} keer naar {tgt}, het paneel noemt {m}")
        links += l; zonder += z; tegen += [(map_, *x) for x in tg]
        # zelfcontrole: een pagina zonder links betekent dat de test niets meer ziet
        for taal in ("en", "nl"):
            n = sum(1 for x in l if x["taal"] == taal)
            if n < 10:
                fout(f"{map_} {taal}: maar {n} links gevonden; de controle zelf werkt niet meer")
    if not args and len(links) < 20000:
        fout(f"maar {len(links)} links gevonden op de hele site; de controle zelf werkt niet meer")
    oud = {}
    if os.path.exists(STAND):
        with open(STAND, encoding="utf-8") as f:
            oud = json.load(f)
    minder = vergelijk_stand(oud, stand)
    if minder and vast:
        print(f"  links_stand.json: {len(minder)} keer minder links, nu vastgelegd:"); print("".join(f"     {x}\n" for x in minder), end="")
    elif minder:
        fout(f"verdwenen links: {len(minder)} keer (is dat bedoeld, leg de stand dan vast met --stand)")
        for x in minder[:12]:
            print(f"     {x}")
    if pad:
        with open(pad, "w", encoding="utf-8") as f:
            json.dump(links, f, ensure_ascii=False, indent=0)
    def groep(x):
        return "paneel Verwezen vanuit" if x["soort_plaats"] == "paneel" else "eIDAS uitgebreid" if x["pagina"] == "eidas" else "werkset" if x["pagina"] in werkset else "lezer openbaar"
    per = defaultdict(list)
    for x in links:
        if x["oordeel"] != "goed":
            per[x["oordeel"], x["soort_fout"]].append(x)
    for (o, soort), xs in sorted(per.items(), key=lambda y: -len(y[1])):
        fout(f"{o}: {soort}: {len(xs)} links, bijvoorbeeld")
        for x in xs[:: max(1, len(xs) // 4)][:4]:
            print(f"     {x['pagina']} {x['handeling']} {x['plaats']} ({x['taal']}): \"{x['zin'][max(0, x['positie'] - 60):x['positie'] + 110]}\" -> {x['href']} ({x['reden']})")
    if lid_los:
        print(f"LET OP test_links: {len(lid_los)} keer staat het lid buiten de linktekst (\"Article 3, paragraph 5\") en gaat de link naar het hele artikel: " + "; ".join(lid_los[:: max(1, len(lid_los) // 4)][:4]))
    if tegen:
        c = Counter(x[0] for x in tegen)
        print(f"LET OP test_links: {len(tegen)} keer gaat hetzelfde artikelnummer in hetzelfde lid in het Engels naar een andere wet dan in het Nederlands: "
              + ", ".join(f"{m} {n}" for m, n in c.most_common(8)))
        for m, k, en, nl in tegen[:: max(1, len(tegen) // 5)][:5]:
            print(f"     {m} {k[0]} {k[1]}{' lid ' + k[2] if k[2] else ''}: {'artikel' if k[3] == 'art' else 'bijlage'} {k[4]} gaat in het Engels naar {', '.join(en)}, in het Nederlands naar {', '.join(nl)}")
    print("  verwijzingen zonder link: " + ", ".join(f"{k} {n}" for k, n in zonder.most_common()))
    tel = defaultdict(Counter)
    for x in links:
        tel[groep(x), x["taal"]][x["oordeel"]] += 1
    for (g, t), c in sorted(tel.items()):
        print(f"  {g:24} {t}: {sum(c.values()):6} links, goed {c['goed']}, fout {c['fout']}, onzeker {c['onzeker']}")
    schrijven = vast or bijhouden and not fouten
    if schrijven:
        nieuw = {**{k: v for k, v in oud.items() if args and k.split(" ")[0] not in mappen}, **stand}
        if nieuw != oud:
            with open(STAND, "w", encoding="utf-8") as f:
                f.write("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(nieuw[k])}" for k in sorted(nieuw)) + "\n}\n")
            print(f"  links_stand.json bijgewerkt ({len(nieuw)} regels)")
    elif not minder and (n := sum(oud.get(k) != v for k, v in stand.items())):
        print(f"  links_stand.json loopt achter bij {n} regels (geen fout); bijwerken met --bijhouden")
    c = Counter(x["oordeel"] for x in links)
    print(f"test_links: {len(links)} links op {len(mappen)} pagina's: goed {c['goed']}, fout {c['fout']}, onzeker {c['onzeker']} ({t1 - t0:.0f} s lezen, {time.time() - t1:.0f} s beoordelen)")
    return 1 if fouten else 0

if __name__ == "__main__":
    sys.exit(main())
