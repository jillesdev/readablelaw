#!/usr/bin/env python3
"""Normen: klopt elk nummer, elke versie, elke naam en elke vindplaats met de bron, en ontbreekt er geen?

Gebruik: python3 bouw/test_etsi.py [MAP ...] [--site MAP] [--links] [--iso BESTAND]   (zonder MAP: elke openbare leesversie, dus met
         "thema" in site.json; --site: een andere gebouwde site; --links: vraag elk adres echt op, behalve bij iso.org; --iso: vergelijk titel,
         jaartal en adres van ISO met het open bestand van ISO, iso_deliverables_metadata in jsonl)
De pagina (het gegevensblok in site/<map>/index.html) tegen het Publicatieblad (bouw/alle-<naam>/), in het Engels en het
Nederlands. Los van lezer/etsi_normen.py: de bron wordt hier met lxml gelezen (artikelen en bijlagen met de lezing van
test_tekst.py) en elk getal wordt van binnen naar buiten bekeken: eerst het getal, dan wat ervoor en erachter staat. ETSI: normen();
ISO, CEN en CENELEC, RFC, ITU, FIPS, OpenID, de Agreed Cryptographic Mechanisms en de codes: andere(). Beide krijgen bij elke run eerst
vaste schrijfwijzen voorgelegd (GEVALLEN).
  - pagina -> bron en bron -> pagina: per eenheid en taal dezelfde normen en versies, en even vaak;
  - groep en naam: de naam is die uit de tekst van die taal; heet een norm in de ene taal anders dan in de andere (EN 17065 en
    EN ISO/IEC 17065), dan staat hij er een keer;
  - de getoonde tekst van een vermelding staat op die plek in de eenheid en is die norm in die versie;
  - een norm in een voetnoot die de lezer niet toont, staat als zodanig ("noot") bij de eenheid waar naar die noot wordt verwezen, en
    andersom; die eenheid wordt gevonden met de woorden voor de verwijzing;
  - titel en adres komen uit etsi_bekend.json, en een adres is van de organisatie van de groep en wijst naar het nummer dat ernaast staat;
  - bij een adres van ISO zonder jaartal in de wet staat het jaartal van de gelinkte uitgave;
  - een adres naar een norm in de tekst zelf noemt een norm die daar ook staat (ETSI);
  - de werkset heeft geen normen.
Een verschil is een FOUT (de site gaat niet online). LET OP: iets wat op een norm lijkt maar niet te plaatsen is, een norm in de bron
die niet bij een eenheid of voetnoot te plaatsen is, en een norm of versie in maar een taal.
"""
import json, os, re, sys, time, urllib.request
from collections import Counter, namedtuple
from concurrent.futures import ThreadPoolExecutor
from lxml import etree
import test_tekst

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
TALEN = {"en": "eng", "nl": "nld"}
FOUTEN = []

def fout(wat):
    FOUTEN.append(wat)
    print(f"FOUT {wat}")

def letop(wat):
    print(f"LET OP test_etsi: {wat}")

# ---------- normen in een tekst ----------
SOORTEN = {"EN", "TS", "TR", "ES", "EG", "SR", "GS", "GR"}
ZES = re.compile(r"(?<!\d)(?<!\d[.,/ ])(?:(\d{3})[ .]?(\d{3})|(\d{4}) (\d{2}))(?!\d)(?![.,/ ]\d{3}(?!\d))")
DEEL = re.compile(r" ?[-\u2010-\u2013\u2212](\d{1,2})(?!\d|\.\d)")
DRIE = re.compile(r"(?<!\d)(?<!\d\.)(\d+\.\d+\.\d+)(?![\d]|\.\d)")
ADRES = re.compile(r"https?://\S+")
STREEP = re.compile(r" [\u2013\u2014] ")

def plat(t):
    return " ".join(re.sub("\ue010[^\ue011]*\ue011", " ", t).split())

def versie_na(t, kop):
    """De versie die bij het nummer hoort waarvan t het vervolg is, of "". Eerst de eerste drie getallen met punten, dan de vraag
    of de woorden ertussen alleen 'versie' zeggen. kop: het nummer staat vooraan in een noot of alinea."""
    d = DRIE.search(t)
    if not d:
        return ""
    tussen = t[:d.start()].strip().lower()
    if not (re.search(r"(?:^|[ (,])v\.?$|(?:^|[ (])versi(?:on|e)$", tussen) or tussen == "is" and re.match(r" \([a-z]+ \d{4}\)", t[d.end():].lower())):
        return ""
    if kop and STREEP.match(t) and re.search(r", v$", tussen) and not ZES.search(t[:d.start()]):
        return d.group(1)                  # "EN 319 421 – titel, V1.3.1"
    woorden = re.sub(r"^[(,]\s*", "", tussen)
    return d.group(1) if len(woorden) <= 50 and not re.search(r"[\d.,;:()\[\]{}\u2018\u2019\u201c-\u201e]", re.sub(r"v\.$", "v", woorden)) else ""

def normen(t):
    """([(nummer, versie)], [getallen die niet te plaatsen zijn]) in een tekst."""
    t = ADRES.sub(" ", plat(t))
    uit, los, vorig = [], [], None         # vorig: (soort, einde) van de norm ervoor
    for g in ZES.finditer(t):
        voor = t[:g.start()].rstrip()
        cijfers = "".join(x for x in g.groups() if x)
        w = re.search(r"([\w/]+)$", voor)
        w = w.group(1) if w else ""
        etsi = re.search(r"\bETSI [\w ]+$", voor[-30:]) and not re.search(r"\d", voor[voor.rfind("ETSI"):])
        soort = "EG" if etsi and voor.endswith("Europese Gemeenschap") else w if w in SOORTEN else None
        if not soort and not g.group(3) and vorig and re.fullmatch(r",? ?(?:and|en|or|of)? ?", t[vorig[1]:g.start()]):
            soort, etsi = vorig[0], True   # "EN 301 511 en 301 908-18"
        eigen = {"E": {"EN": "3", "ES": "2", "EG": "2"}, "T": {"TS": "1", "TR": "1"}}.get((soort or "-")[0], {}).get(soort)
        if soort and cijfers[0] != "4" and (etsi or cijfers[0] == eigen) and (etsi or not g.group(3)):
            n, i = f"{soort} {cijfers[:3]} {cijfers[3:]}", g.end()
            while (d := DEEL.match(t, i)):
                n, i = f"{n}-{d.group(1)}", d.end()
            kop = re.fullmatch(r"(?:.*[^\w\s])?\s*(?:\(?\s*\d+\s*\)|\{noot:\d+\})?\s*(?:ETSI )?" + soort, voor) is not None
            uit.append((n, versie_na(t[i:], kop)))
            vorig = (soort, i)
        elif g.group(3) or w.split("/")[-1] in ("EN", "TS") and cijfers.startswith("419"):
            continue                       # "2016 12" of een norm van CEN
        elif re.search(r"\bRGB: [\d ]*$|\b\d{4}[A-Z][a-z]$", t[:g.start()]):
            continue                       # een kleur of een Koreaans zaaknummer ("2012Da105482")
        elif re.search(r"(?:^|\D)419 ?211|EUR|€", t[max(0, g.start() - 8):g.end() + 4]) or cijfers.endswith("000") and cijfers != "116000" or cijfers.startswith("116"):
            continue                       # CEN, een bedrag of aantal, een telefoonnummer (116 000)
        else:
            los.append(t[max(0, g.start() - 25):g.end() + 15])
    for m in re.finditer(r"\bETSI (?:[A-Z]{2,4} ){1,3}\d", t):
        if not re.match(r"ETSI (?:EN|TS|TR|ES|EG|SR|GS|GR) \d{3,4}[ .]?\d{2,3}", t[m.start():]):
            los.append(t[m.start():m.start() + 40])
    return uit, los

def adressen_in(t):
    """De normen in adressen naar etsi.org: ".../en_31913201v010301p.pdf" -> ("EN 319 132-1", "1.3.1")."""
    for s, c, delen, v in re.findall(r"/([a-z]{2})_(\d{6})((?:\d\d)*)v(\d{6})p\.pdf", t):
        yield (f"{s.upper()} {c[:3]} {c[3:]}" + "".join(f"-{int(x)}" for x in re.findall("..", delen)), ".".join(str(int(x)) for x in re.findall("..", v)))

# ---------- normen van andere organisaties ----------
# begin en eind: de plek in de tekst; naam: zoals hij in die tekst heet; delen: "parts 1 to 5" direct achter het nummer
Norm = namedtuple("Norm", "n v naam begin eind delen", defaults=("",))
CODES = {"3166", "4217", "8601", "639", "8859", "17442"}
JAAR = r"(?:19|20)\d\d"
STR = "[-\u2010-\u2013\u2212]"
GETAL = re.compile(r"(?<!\d)(?<!\d[.,])(?:419[ .]?\d{3}|\d{3,5})(?!\d)")
VOOR = re.compile(rf"(?<![\w/_\u2010-\u2013-])((?:(?:EN|CEN|CENELEC|CLC|ISO|IEC|TS|TR)(?: ?[/:] ?|\.| |{STR}))+)$")
VOOR_RFC = re.compile(r"(?<![\w-])(?:(?:IETF )?(?:\([\u2018\u201c'\"])?RFCs?(?:[\u2019\u201d'\"]\))?[ -]?|IETF )$")
VOOR_FIPS = re.compile(rf"(?<![\w-])FIPS(?:[ -]PUB)?(?: |{STR})?$")
ITU = re.compile(r"(?<![\w-])ITU-[TR] [A-Z]\.\d+(?:\.\d+)*")
EIS = re.compile(rf"(?:[-_ ]\d{{1,2}})?[-_](?!ALPHA)(?:[A-Z]{{2,}}[-_])+\d")          # "ISO/IEC 18013-5-REQ-04": het nummer van een eis
OPENID = re.compile(r"\bOpenID (?:for Verifiable (?:Credential Issuance|Presentations)|Connect (?:Core|Discovery|Dynamic Client Registration)|Federation)\b(?:,? (?:v|version |versie )?(\d\.\d)(?![\d.]*\d))?")
ACM = re.compile(r"\bAgreed Cryptographic Mechanisms\b(?:,? \(?(?:version|versie|v) ?(\d+(?:\.\d+)*))?")
# iets met een organisatie en een getal; wat hiervan niet als norm is herkend en geen bekende niet-norm is, komt in het verslag
LIJKT = re.compile(r"(?<![\w-])(?<!ETSI )(?:(?:ISO|IEC|IEEE|CEN|CENELEC|CWA|RFC|IETF|FIPS|ITU(?:-[TR])?|NIST|ANSI|OASIS|DIN|NEN|PKCS|3GPP|GSMA)[ /:.\u2010-\u2013-]{1,3}(?:[A-Z]{1,4}[ .-]{1,2})?|EN[ -]|Processing Standards )\d{3,}(?!\d*/)")
GEEN = re.compile(r"NIST P-\d|EN[ -]\d{3}[ .]?\d{3}")                               # een kromme; EN met zes cijfers bekijkt normen()

def groep(n):
    """De groep van een norm, uit zijn sleutel."""
    soort, _, nr = n.partition(" ")
    if soort == "ISO":
        return "codes" if re.match(r"\d+", nr).group() in CODES else "iso"
    return {"RFC": "ietf", "ITU-T": "itu", "ITU-R": "itu", "FIPS": "nist", "OpenID": "openid", "Agreed": "acm", "CEN/TS": "cen", "CEN/TR": "cen"}.get(
        soort) or ("cen" if re.fullmatch(r"EN (?:\d{5}|419\d{3})(?:-\d+)*", n) else "etsi")

def andere(t, taal):
    """([Norm], [wat op een norm lijkt maar niet is herkend]) in een tekst, zonder ETSI. De plekken gelden voor " ".join(t.split())."""
    t = ADRES.sub(lambda m: "\ue000" * len(m.group()), " ".join(t.split()))
    uit, geen, vorig = [], [], None        # vorig: (soort, voorvoegsel, einde) van de norm ervoor
    for g in GETAL.finditer(t):
        voor, na, cijfers = t[max(0, g.start() - 40):g.start()], t[g.end():], re.sub(r"\D", "", g.group())
        m, begin = VOOR.search(voor), g.start()
        delen = set(re.findall(r"[A-Z]+", m.group(1))) if m else set()
        kop = m.group(1).strip() if m else ""
        if delen & {"ISO", "IEC"}:
            soort = "iso"
        elif m and ("EN" in delen or delen & {"TS", "TR"}):
            soort = "cen"
        elif m := VOOR_RFC.search(voor):
            soort = "rfc"
        elif m := VOOR_FIPS.search(voor):
            soort = "fips"
        elif vorig and vorig[0] in ("iso", "rfc") and re.fullmatch(r"(?:, | (?:and|en|or|of|&) |, (?:and|or) )", t[vorig[2]:g.start()]) and len(cijfers) >= 4:
            soort, kop = vorig[:2]         # "ISO/IEC 15408 and 18045"
        elif cijfers.startswith("419") and len(cijfers) == 6 and any(x.n.startswith(f"EN {cijfers}") for x in uit):
            soort, delen = "cen", {"EN"}   # "EN 419 211 Part 5 and 419 211 Part 6" (2016/650, overweging 7)
        else:
            continue
        if m:
            begin -= len(m.group())
        eis = EIS.match(na)
        if eis:                            # ook "ISO/IEC 18013-ADD-API-01"
            geen.append((begin, g.end() + eis.end()))
            continue
        if re.match(r"_|[.,]\d", na) or re.fullmatch(JAAR, cijfers) and not re.match(rf"{STR}\d{{1,2}}(?!\d)| ?:", na):
            continue
        eind, v, reeks, bij = g.end(), "", False, ""
        if soort == "rfc":
            if len(cijfers) > 5 or re.match(rf"{STR}\d", na):
                continue
            n = naam = f"RFC {cijfers}"
        elif soort == "fips":
            d = re.match(rf"{STR}(\d)(?!\d)", na)
            n = naam = f"FIPS {cijfers}" + (f"-{d.group(1)}" if d else "")
            eind += d.end() if d else 0
            j = re.match(rf" ?\(({JAAR})\)", t[eind:])
            v, eind = (j.group(1), eind + j.end()) if j else ("", eind)
        else:
            if soort == "cen" and not (len(cijfers) == 5 and ("EN" in delen or "CEN" in delen) or cijfers.startswith("419") and len(cijfers) == 6):
                continue
            if soort == "iso" and len(cijfers) > 5:
                continue
            d = re.match(rf"{STR}(\d{{1,2}})(?!\d|\.\d)", na)
            nr = cijfers + (f"-{d.group(1)}" if d else "")
            eind += d.end() if d else 0
            j = re.match(rf"(?: ?: ?|[;/])({JAAR})(?!\d)", t[eind:])
            v, eind = (j.group(1), eind + j.end()) if j else ("", eind)
            if soort == "cen":
                n = naam = f"EN {nr}" if "EN" in delen else f"CEN/{'TS' if 'TS' in delen else 'TR'} {nr}"
            else:
                r = re.match(r"[ -](?:series|reeks)\b", t[eind:])
                eind += r.end() if r else 0
                reeks = r or re.search(r"reeks $", t[:begin]) or re.match(r" and the [A-Z/ ]+\d+ series\b", t[eind:])
                n = f"ISO {nr}" + (" reeks" if reeks else "")
                kop = re.sub(r"^((?:CEN )?EN)-", r"\1 ", re.sub(r"\bISO ?[:/] ?IEC\b", "ISO/IEC", kop)).rstrip("-\u2010\u2011\u2012\u2013\u2212.: ")
                naam = f"{kop} {nr}" + (("-reeks" if taal == "nl" else " series") if reeks else "")
                b = re.match(r" \(((?:parts|delen|part|deel) \d[\w ,]*)\)", t[eind:])
                bij = b.group(1) if b else ""
        uit.append(Norm(n, v, naam, begin, eind, bij))
        vorig = (soort, kop, eind)
    for m in ITU.finditer(t):
        uit.append(Norm(m.group(), "", m.group(), *m.span()))
    for r in (OPENID, ACM):
        for m in r.finditer(t):
            naam = m.group() if not m.group(1) else re.sub(r",? \(?(?:v|version|versie)? ?[\d.]+$", "", m.group())
            uit.append(Norm(naam, m.group(1) or "", naam, *m.span()))
    uit.sort(key=lambda x: x.begin)
    los = [t[max(0, m.start() - 15):m.end() + 15] for m in LIJKT.finditer(t) if not GEEN.match(t, m.start())
           and not any(a < m.end() and m.start() < b for a, b in geen + [(x.begin, x.eind) for x in uit])]
    return uit, los

def alle(t, taal):
    """([Norm], [niet te plaatsen]) in een tekst: ETSI en de andere organisaties. De versies en getallen van ETSI: zie normen()."""
    e, los = normen(t)
    a, los_a = andere(plat(t), taal)
    return [Norm(n, v, n, -1, -1) for n, v in e] + a, los + los_a

def telling(ns):
    return Counter((x.n, x.v) for x in ns)

def een_norm(per):
    """Dezelfde norm die op dezelfde plek in de andere taal anders heet, krijgt een sleutel. per: {taal: [Norm]}, de lijsten veranderen.
    "EN 17065" waar de andere taal "EN ISO/IEC 17065" heeft; "ISO/IEC 27000" waar de andere taal van de reeks spreekt."""
    for t, a in (("en", "nl"), ("nl", "en")):
        hier, daar = telling(per[t]), telling(per[a])
        for i, x in enumerate(per[t]):
            if (x.n, x.v) in daar:
                continue
            ander = "ISO " + x.n[3:] if re.fullmatch(r"EN \d{5}(?:-\d+)?", x.n) else x.n + " reeks" if re.fullmatch(r"ISO \d+", x.n) and not x.v else None
            if ander and daar[ander, x.v] == hier[ander, x.v] + hier[x.n, x.v]:
                per[t][i] = x._replace(n=ander)

# schrijfwijzen die in de wetten voorkomen, met wat ze zijn: (taal, tekst, [(sleutel, versie, naam)])
GEVALLEN = [
    ("en", "accordance with EN-ISO/IEC 17065/2012 and", [("ISO 17065", "2012", "EN ISO/IEC 17065")]),
    ("nl", "normen ISO/IEC 15408 en 18045. In", [("ISO 15408", "", "ISO/IEC 15408"), ("ISO 18045", "", "ISO/IEC 18045")]),
    ("en", "devices: (1) EN 419211-2:2013 — Part 2", [("EN 419211-2", "2013", "EN 419211-2")]),
    ("en", "EN 419 211 Part 5 and 419 211 Part 6 give", [("EN 419211", "", "EN 419211")] * 2),
    ("en", "[6] ISO/IEC 15408:2022 (parts 1 to 5): x", [("ISO 15408", "2022", "ISO/IEC 15408")]),
    ("en", "the ISO 3166\u20131 alpha\u20132 code", [("ISO 3166-1", "", "ISO 3166-1")]),
    ("nl", "code ISO 3166 \u2013 Alfa 2 (EL", [("ISO 3166", "", "ISO 3166")]),
    ("en", "Notation; — IETF 7515 for JSON; (\u2018RFC\u2019) 9162 Certificate", [("RFC 7515", "", "RFC 7515"), ("RFC 9162", "", "RFC 9162")]),
    ("en", "(c) FIPS-140-2level 3 to; FIPS PUB 140-3 (2019) x", [("FIPS 140-2", "", "FIPS 140-2"), ("FIPS 140-3", "2019", "FIPS 140-3")]),
    ("nl", "c) ISO:IEC 18045:2008; ISO/IEC EN 17065;2012; TS 419261 ", [("ISO 18045", "2008", "ISO/IEC 18045"), ("ISO 17065", "2012", "ISO/IEC EN 17065"),
                                                                   ("CEN/TS 419261", "", "CEN/TS 419261")]),
    ("nl", "de normenreeks ISO/IEC 20000 en CEN EN 17640; de ISO 17442-norm", [("ISO 20000 reeks", "", "ISO/IEC 20000-reeks"), ("EN 17640", "", "EN 17640"),
                                                                          ("ISO 17442", "", "ISO 17442")]),
    ("en", "ITU-T X.509 | ISO/IEC 9594-8: x; OpenID for Verifiable Credential Issuance v1.0 (2)",
     [("ITU-T X.509", "", "ITU-T X.509"), ("ISO 9594-8", "", "ISO/IEC 9594-8"), ("OpenID for Verifiable Credential Issuance", "1.0", "OpenID for Verifiable Credential Issuance")]),
    ("en", "ISO/IEC 18013-5-REQ-04: x; ISO/IEC 18013-ADD-API-01; ISO/IEC_18013_5_REQ-02; ISO/IEC mdoc; Part 1. ISO, 2009. NIST P-256; E.164; X.509; "
           "OpenID4VP; EN 319 401; draft-ietf-oauth-status-list-20; clauses 8.2 and 8.3; https://x.eu/ISO 9001x", []),
    ("nl", "VAN VERORDENINGEN 2016/679 EN 2018/1725; LEDEN 1 EN 2; TR100 Een; ISO/IEC-normen", []),
]
def controleer_herkenning():
    for taal, t, moet in GEVALLEN:
        kreeg, los = andere(t, taal)
        if [(x.n, x.v, x.naam) for x in kreeg] != moet or los:
            fout(f"de herkenning in deze test zelf: '{t}' geeft {[(x.n, x.v, x.naam) for x in kreeg]}, niet te plaatsen {los}")
    # in de ene taal "EN 17065:2012", in de andere "EN ISO/IEC 17065:2012": een norm. Met een ander jaartal niet.
    for jaar, sleutel in (("2012", "ISO 17065"), ("2013", "EN 17065")):
        per = {"en": andere("in EN ISO/IEC 17065:2012 and", "en")[0], "nl": andere(f"in EN 17065:{jaar} en", "nl")[0]}
        een_norm(per)
        if [x.n for x in per["nl"]] != [sleutel] or per["nl"][0].naam != "EN 17065":
            fout(f"een_norm() in deze test zelf: {per}")

# ---------- bron ----------
BLOK = {"p", "div", "td", "th", "tr", "li", "br", "table"}
def alles(el):
    """Alle tekst onder een element, met een spatie na elk blok."""
    uit = []
    for ev, e in etree.iterwalk(el, events=("start", "end")):
        if ev == "start":
            uit.append(e.text or "" if isinstance(e.tag, str) else "")
        else:
            uit.append((" " if e.tag in BLOK else "") + ((e.tail or "") if e is not el else ""))
    return "".join(uit)

_BOOM = {}
def boom(pad):
    if pad not in _BOOM:
        _BOOM[pad] = etree.parse(pad, etree.HTMLParser(encoding="utf-8")).getroot() if pad and os.path.exists(pad) else None
    return _BOOM[pad]

def overwegingen(pad):
    b = boom(pad)
    return {} if b is None else {e.get("id")[4:]: alles(e) for e in b.iter("div") if re.fullmatch(r"rct_\d+", e.get("id") or "")}

def noten_met_norm(pad, taal, alleen_ow=False):
    """[(normen in de voetnoot, tekst van de voetnoot, woorden voor de verwijzing)] voor elke voetnoot die een norm noemt."""
    b = boom(pad)
    uit = []
    for p in b.iter("p") if b is not None else ():
        if (p.get("class") or "") not in ("footnote", "oj-note", "note"):
            continue
        a = next((x for x in p.iter("a") if x.get("id") and (x.get("href") or "").startswith("#")), None)
        ref = next((x for x in b.iter("a") if a is not None and x.get("id") == a.get("href")[1:]), None)
        ns = alle(alles(p), taal)[0]
        if ref is None or not ns:
            continue
        ow = any(re.fullmatch(r"rct_\d+", x.get("id") or "") for x in ref.iterancestors())
        if alleen_ow != ow:
            continue
        blok = next(x for x in ref.iterancestors() if x.tag in BLOK)
        voor = []
        for ev, e in etree.iterwalk(blok, events=("start", "end")):
            if e is ref:
                break
            nummer = any(x.tag == "a" and (x.get("href") or "").startswith("#") for x in [e, *e.iterancestors()])   # een eerdere noot in dezelfde alinea
            voor.append((e.text or "") if ev == "start" and not nummer else (e.tail or "") if ev == "end" and (not nummer or e.tag == "a") else "")
        uit.append((ns, kaal(re.sub(r"^\s*\(?\s*\d+\s*\)?", "", alles(p))), kaal("".join(voor))[-40:]))
    return uit

def kaal(t):
    return re.sub(r"[\W_]+", "", re.sub(r"\{(?:fn|noot):[^}]*\}", "", t)).lower()

# ---------- pagina ----------
def delen(u, taal):
    """De teksten van een eenheid op de pagina."""
    yield (u.get("titel") or {}).get(taal) or ""
    for p in u.get(taal) or []:
        if p.get("k") != "x":
            for blok in p.get("b", []):
                for s in blok:
                    if s.get("tabel"):
                        for rij in s["tabel"]:
                            yield from (c or "" for c in rij)
                    else:
                        yield s.get("t") or ""

def eenheden(h):
    """anker -> (eenheid of None, {taal: teksten op de pagina})."""
    uit = {}
    for voor, rij in [("rct-", h["overwegingen"])] + [(f"rct-{w['kort'].replace('/', '-')}-", w["overwegingen"]) for w in h.get("owWijz") or []]:
        for o in rij:
            uit[voor + str(o["n"])] = (None, {t: [o.get(t) or ""] for t in TALEN})
    for u in h["eenheden"]:
        if not u.get("weg"):
            uit[u["id"]] = (u, {t: list(delen(u, t)) for t in TALEN})
    return uit

def genoemd(h, waar):
    """anker -> taal -> Counter van (nummer, versie) volgens de pagina, en hetzelfde voor de niet-getoonde voetnoten; meldt een dubbele regel."""
    uit, noten = {}, {}
    for x in h.get("normen") or []:
        for v in x["v"]:
            for p in v["p"]:
                for t, k in p["k"].items():
                    c = (noten if p.get("noot") else uit).setdefault(p["u"], {}).setdefault(t, Counter())
                    if (x["n"], v["v"]) in c or k < 1:
                        fout(f"{waar} {p['u']} {t}: {x['n']} {v['v']} staat er dubbel of met aantal {k}")
                    c[x["n"], v["v"]] = k
                if not p.get("noot") and not p.get("r"):
                    fout(f"{waar} {p['u']}: {x['n']} {v['v']}: geen tekst van de vermelding, en niet gemerkt als voetnoot die de lezer niet toont")
                elif set(p["k"]) != set(p["k"] if p.get("noot") else p["r"]) or set(p.get("z") or {}) - set(p["k"]):
                    fout(f"{waar} {p['u']}: {x['n']} {v['v']}: aantal en tekst noemen niet dezelfde talen")
    return uit, noten

def noem(c):
    return ", ".join(f"{n} {(v if re.fullmatch(JAAR, v) else 'V' + v) if v else 'zonder versie'}{f' ({k} keer)' if k > 1 else ''}" for (n, v), k in sorted(c.items()))

def groep_van_los(x):
    """Een los getal van zes cijfers komt uit normen() (ETSI), de rest uit andere()."""
    return "etsi" if ZES.search(x) and not LIJKT.search(x) or "ETSI" in x else ""

def controleer_namen(waar, h, in_bron, verborgen):
    """Groep, naam en delen. De naam van een handeling is de eerste in die taal; heet de norm bij een eenheid anders, dan staat dat daarbij."""
    eerste = {}                            # (taal, sleutel) -> naam
    for per in [*in_bron.values(), *verborgen.values()]:
        for t in TALEN:
            for x in per.get(t, []):
                eerste.setdefault((t, x.n), x.naam)
    for x in h.get("normen") or []:
        n = x["n"]
        if x.get("g") != groep(n):
            fout(f"{waar}: {n} staat in de groep '{x.get('g')}', moet zijn '{groep(n)}'")
        for t in TALEN:
            naam = (x.get("naam") or {}).get(t) or n
            if naam != eerste.get((t, n), naam):
                fout(f"{waar} {t}: {n} heet op de pagina '{naam}', in de bron '{eerste[t, n]}'")
            for v in x["v"]:
                for p in v["p"]:
                    if t not in p["k"]:
                        continue
                    rij = [y for y in (verborgen if p.get("noot") else in_bron).get(p["u"], {}).get(t, []) if (y.n, y.v) == (n, v["v"])]
                    hier, delen = (p.get("naam") or {}).get(t) or naam, (p.get("delen") or {}).get(t) or ""
                    if rij and hier != rij[0].naam:
                        fout(f"{waar} {p['u']} {t}: {n} heet op de pagina '{hier}', in de bron '{rij[0].naam}'")
                    if rij and delen != next((y.delen for y in rij if y.delen), ""):
                        fout(f"{waar} {p['u']} {t}: {n} {v['v']}: delen '{delen}', in de bron '{next((y.delen for y in rij if y.delen), '')}'")

def controleer_vermeldingen(waar, h, er, in_bron):
    """De letterlijke tekst van een vermelding (niet ETSI): staat hij op die plek in de eenheid, en is hij precies die norm."""
    gelezen = {}                           # (anker, taal) -> (tekst, [(begin, eind, sleutel, versie)])
    def lees(a, t):
        if (a, t) not in gelezen:
            regels, plekken, tot = [], [], 0
            for x in er[a][1][t]:
                x = " ".join(test_tekst.AFB.sub(lambda m: "\ue000" * len(m.group()), x).split())
                plekken += [(tot + y.begin, tot + y.eind, y.n, y.v) for y in andere(x, t)[0]]
                regels.append(x)
                tot += len(x) + 1
            gelezen[a, t] = "\n".join(regels), plekken
        return gelezen[a, t]
    for x in h.get("normen") or []:
        for v in x["v"] if groep(x["n"]) != "etsi" else []:
            for p in v["p"]:
                for t, r in (p.get("r") or {}).items():
                    if p["u"] not in er:
                        continue
                    s, plekken = lees(p["u"], t)
                    r, i = " ".join(r.split()), -1
                    for _ in range((p.get("z") or {}).get(t, 0) + 1):
                        i = s.find(r, 0 if i < 0 else i + len(r))
                        if i < 0:
                            break
                    hier = [(n, w) for b, e, n, w in plekken if i >= 0 and (b, e) == (i, i + len(r))]
                    # heet hij in de andere taal anders, dan heeft een_norm() de sleutel al gelijk gemaakt
                    zelfde = {n for n, w in hier if w == v["v"] and (n == x["n"] or (n, w) not in telling(in_bron[p["u"]][t])
                                                                     and re.search(r"\d+(?:-\d+)?", n).group() == re.search(r"\d+(?:-\d+)?", x["n"]).group())}
                    if not zelfde:
                        fout(f"{waar} {p['u']} {t}: de tekst '{r}' staat daar niet als {x['n']} {v['v'] or 'zonder versie'} (gevonden: {hier})")

def controleer(map_, d, bron):
    reg = json.load(open(os.path.join(bron, "register.json"), encoding="utf-8"))
    recs = {r["celex"]: r for r in [reg["hoofdtekst"]] + reg["handelingen"]}
    tel = Counter()
    def pad(best, t):
        return os.path.join(bron, os.path.basename((best or {}).get(TALEN[t]) or "-"))
    for h in d["handelingen"]:
        rec, waar = recs[h["celex"]], f"{map_} {h['celex']}"
        (op, op_noot), er = genoemd(h, waar), eenheden(h)
        for a in (set(op) | set(op_noot)) - set(er):
            fout(f"{waar}: vindplaats '{a}' bestaat niet op de pagina")
        tel["handelingen"] += bool(op or op_noot)
        bronnen = {}                       # taal -> (bestand, bron-id -> tekst)
        for t in TALEN:
            tekst = os.path.join(bron, f"{h.get('tekst') or h['celex']}_{TALEN[t]}.xhtml")
            tekst = tekst if os.path.exists(tekst) else pad(rec.get("bestanden"), t)
            stuk = dict(test_tekst.bron(tekst) or {})
            enige = [a for a in stuk if a.startswith("annex")]
            if len(enige) == 1:
                stuk["annex"] = stuk[enige[0]]     # de enige bijlage: anx_1 in de bron, "annex" op de pagina
            stuk.update({f"rct-{n}": x for n, x in overwegingen(pad(rec.get("origineel") or rec.get("bestanden"), t)).items()})
            for w in h.get("owWijz") or []:
                stuk.update({f"rct-{w['kort'].replace('/', '-')}-{n}": x for n, x in overwegingen(os.path.join(bron, f"{w['celex']}_{TALEN[t]}.xhtml")).items()})
            bronnen[t] = tekst, stuk
        in_bron, gemeld = {}, {}          # in_bron: anker -> taal -> [Norm]
        geplaatst, van_pagina = {t: Counter() for t in TALEN}, {t: Counter() for t in TALEN}
        for a, (u, teksten) in er.items():
            in_bron[a] = {}
            for t in TALEN:
                stuk = bronnen[t][1]
                eigen = u and (u.get("off") or u.get("nieuw"))
                if a in stuk and not eigen:
                    b, los = alle(stuk[a], t)
                    los = [("bron", x) for x in los]
                else:                      # eigen consolidatie of niet in de bron te vinden: dan de tekst van de pagina
                    b, los = [], []
                    for x in teksten[t]:
                        nb, nl = alle(x, t)
                        b += nb
                        los += [("pagina", y) for y in nl]
                    if b:
                        letop(f"{waar} {a} {t}: niet met de bron vergeleken maar met de tekst van de pagina: {noem(telling(b))}")
                    if not eigen:
                        van_pagina[t] += telling(b)
                in_bron[a][t] = b
                geplaatst[t] += telling(b)
                for soort, x in los:
                    if groep_van_los(x) == "etsi":
                        letop(f"{waar} {a} {t}: getal niet te plaatsen ({soort}): {x}")
                    else:
                        gemeld.setdefault(a, []).append(x)
            een_norm(in_bron[a])
            for t in TALEN:
                toont, b = op.get(a, {}).get(t, Counter()), telling(in_bron[a][t])
                if toont - b:
                    fout(f"{waar} {a} {t}: staat op de pagina, niet zo in de bron: {noem(toont - b)}")
                if b - toont:
                    fout(f"{waar} {a} {t}: staat in de bron, niet op de pagina: {noem(b - toont)}")
                for n, v in set(adressen_in(" ".join(teksten[t]))) - set(toont):
                    letop(f"{waar} {a} {t}: een adres in de tekst noemt {n} V{v}, de tekst zelf niet")
                for (n, v), k in toont.items():
                    tel[t, groep(n)] += k
        for a, x in gemeld.items():
            letop(f"{waar} {a}: lijkt op een norm, niet herkend en niet getoond: {' | '.join(x[:2])}{f' (en {len(x) - 2} meer)' if len(x) > 2 else ''}")
        # voetnoten die de lezer niet toont: van de getoonde tekst, en van de overwegingen in het Publicatieblad
        verborgen, tekst_van = {}, {t: {a: kaal(" ".join(x[1][t])) for a, x in er.items()} for t in TALEN}
        for t in TALEN:
            for ns, noot, voor in noten_met_norm(bronnen[t][0], t) + noten_met_norm(pad(rec.get("origineel") or rec.get("bestanden"), t), t, True):
                bij = [a for a, x in tekst_van[t].items() if voor and voor in x]
                if any(noot[:60] in tekst_van[t][a] for a in bij):
                    continue               # de noot staat op de pagina: al geteld als tekst
                if len(bij) != 1:
                    letop(f"{waar} {t}: voetnoot met {noem(telling(ns))} hoort niet zeker bij een eenheid ({len(bij)} mogelijk)")
                    continue
                verborgen.setdefault(bij[0], {x: [] for x in TALEN})[t] += ns
                geplaatst[t] += telling(ns)
        for x in verborgen.values():
            een_norm(x)
        for a in set(verborgen) | set(op_noot):
            for t in TALEN:
                b, toont = telling(verborgen.get(a, {}).get(t, [])), op_noot.get(a, {}).get(t, Counter())
                if b != toont:
                    fout(f"{waar} {a} {t}: normen in een niet-getoonde voetnoot: in de bron {noem(b) or 'geen'}, op de pagina {noem(toont) or 'geen'}")
                for (n, v), k in toont.items():
                    tel["voetnoot " + t, groep(n)] += k
        for t in TALEN:
            if boom(bronnen[t][0]) is not None:
                ns, los = alle(alles(boom(bronnen[t][0])), t)
                kern = lambda x: LIJKT.search(x).group()
                gezien = {kern(x) for y in gemeld.values() for x in y if LIJKT.search(x)}
                los = [x for x in los if LIJKT.search(x) and kern(x) not in gezien]
                if los:
                    letop(f"{waar} {t}: lijkt op een norm, niet herkend, buiten de tekst die de pagina toont (slot, of een voetnoot): {' | '.join(los[:3])}")
                rest = telling(ns) - geplaatst[t]
                nergens = van_pagina[t] - (telling(ns) - (geplaatst[t] - van_pagina[t]))
                if nergens:
                    fout(f"{waar} {t}: staat op de pagina, nergens (meer) in de bron: {noem(nergens)}")
                if rest:
                    letop(f"{waar} {t}: in de bron, maar niet in de tekst die de pagina toont (slot, of een voetnoot): {noem(rest)}")
        for a, x in in_bron.items():
            for n, v in sorted(set(telling(x["en"])) ^ set(telling(x["nl"]))):
                letop(f"{waar} {a}: alleen in het {'Engels' if (n, v) in telling(x['en']) else 'Nederlands'}: {noem({(n, v): 1})}")
        controleer_namen(waar, h, in_bron, verborgen)
        controleer_vermeldingen(waar, h, er, in_bron)
        # de letterlijke tekst: staat hij daar, en is het die norm
        for x in h.get("normen") or []:
            for v in x["v"] if groep(x["n"]) == "etsi" else []:
                for p in v["p"]:
                    for t, r in (p.get("r") or {}).items():
                        r = " ".join(r.split())       # witruimte telt als een spatie, zoals in de lezer
                        s = "\n".join(re.sub(r"\s+", " ", x) for x in er[p["u"]][1][t]) if p["u"] in er else ""
                        i = -1
                        for _ in range((p.get("z") or {}).get(t, 0) + 1):
                            i = s.find(r, 0 if i < 0 else i + len(r))
                            if i < 0:
                                break
                        regel = s[s.rfind("\n", 0, max(i, 0)) + 1:]
                        regel = regel[:len(regel) if "\n" not in regel else None]
                        na = s[i:i + len(r) + 60] if i >= 0 else ""
                        soort = x["n"].split()[0]
                        gevonden = normen(na if na.startswith(("ETSI", soort)) else f"ETSI {soort} {na}")[0][:1]
                        if i < 0 or gevonden[:1] and gevonden[0][0] != x["n"] or not gevonden or gevonden[0][1] != v["v"] and not STREEP.search(r):
                            fout(f"{waar} {p['u']} {t}: de tekst '{r}' staat daar niet als {x['n']} {v['v'] or 'zonder versie'} (gevonden: {gevonden})")
    return tel

# ---------- titel en adres ----------
def goed_adres(n, v):
    """Het patroon waaraan een adres van deze norm voldoet: van de organisatie van de groep, en met dit nummer. None: geen adres."""
    g, nr = groep(n), n.split()[-1]
    if g == "etsi":
        cijfers = "".join(re.findall(r"\d{3}", n.split("-")[0])) + "".join(f"{int(y):02d}" for y in n.split("-")[1:])
        soort, p = n.split()[0].lower(), [f"{int(y):02d}" for y in v.split(".")] if v else []
        return rf"https://www\.etsi\.org/deliver/etsi_{soort}/\d{{6}}_\d{{6}}/{cijfers}/" + (rf"{'.'.join(p)}_60/{soort}_{cijfers}v{''.join(p)}p\.pdf" if v else "")
    if g in ("iso", "codes"):              # het nummer van de pagina zegt niets over de norm: zie controleer_iso
        return None if nr == "reeks" else r"https://www\.iso\.org/standard/\d+\.html"
    if g == "openid":
        return rf"https://openid\.net/specs/openid-[a-z0-9-]*{'-'.join(n.lower().split()[-2:])}-{v.replace('.', '_')}\.html" if v else None
    return {"ietf": rf"https://www\.rfc-editor\.org/info/rfc{nr}", "itu": rf"https://www\.itu\.int/rec/{n[4]}-REC-{re.escape(nr)}",
            "nist": rf"https://csrc\.nist\.gov/pubs/fips/{nr}/final", "acm": r"https://[a-z.]*\benisa\.europa\.eu/\S+"}.get(g)

def controleer_adressen(map_, d, bekend):
    """Titel, adres en jaar van elke norm in het blok; geeft {adres: {(nummer, versie, titel, jaar van de uitgave)}}."""
    nodig = {}
    for h in d["handelingen"]:
        for x in h.get("normen") or []:
            nodig.setdefault(x["n"], set()).update(v["v"] for v in x["v"] if v["v"])
    blok, urls = d.get("normen") or {}, {}
    if {n: set(x["v"]) for n, x in blok.items()} != nodig:
        fout(f"{map_}: het blok met titels en adressen noemt niet dezelfde nummers en versies als de handelingen")
    for n, x in blok.items():
        b, g = bekend.get(n) or {}, groep(n)
        if x.get("g") != g:
            fout(f"{map_}: {n} staat in het blok met titels in de groep '{x.get('g')}', moet zijn '{g}'")
        if n not in bekend and g != "cen" and not n.endswith(" reeks"):
            letop(f"{map_}: {n} staat niet in etsi_bekend.json: bouw met --ophalen")
        for v, rij, moet in [("", x, b)] + [(v, y, (b.get("v") or {}).get(v) or {}) for v, y in x["v"].items()]:
            for k in ("titel", "url"):
                if rij.get(k) != (moet.get(k) or None):
                    fout(f"{map_}: {k} van {n} {v} is '{rij.get(k)}', in etsi_bekend.json staat '{moet.get(k)}'")
            if g == "acm" and rij.get("titel") or g != "acm" and bool(rij.get("titel")) != bool(rij.get("url")):
                fout(f"{map_}: {n} {v}: een titel zonder adres, of andersom")
            if rij.get("url"):
                urls.setdefault(rij["url"], set()).add((n, v, rij.get("titel"), v or x.get("jaar") or ""))
                goed = goed_adres(n, v)
                if not goed or not re.fullmatch(goed, rij["url"]):
                    fout(f"{map_}: het adres van {n} {v or 'zonder versie'} wijst naar iets anders: {rij['url']}")
        # "op iso.org: uitgave 2012": elk adres van ISO zonder jaartal heeft het jaar van die uitgave, en een ander adres nooit. Staat er in
        # etsi_bekend.json een uitgave met hetzelfde adres of hetzelfde jaar, dan horen die twee bij elkaar
        jaar = x.get("jaar")
        if jaar != b.get("jaar"):
            fout(f"{map_}: bij {n} staat het jaar {jaar}, in etsi_bekend.json staat {b.get('jaar')}")
        if bool(jaar) != bool(g in ("iso", "codes") and x.get("url")) or jaar and not re.fullmatch(r"(?:19|20)\d\d", jaar):
            fout(f"{map_}: bij {n} staat het jaar {jaar}, met het adres {x.get('url')}")
        for v, y in (b.get("v") or {}).items() if jaar else ():
            if y and y.get("url") and (y["url"] == x["url"]) != (v == jaar):
                fout(f"{map_}: bij {n} staat het jaar {jaar} met het adres {x['url']}, maar uitgave {v} heeft het adres {y['url']}")
    return urls

def controleer_iso(urls, pad):
    """Zonder bestand: een pagina van ISO hoort bij een norm, en het deel in de titel is dat van het nummer. Met het open bestand van ISO:
    het nummer van de pagina is die norm in die uitgave, met die titel; zonder jaartal in de wet een uitgave die nu geldt, en het
    jaartal dat erbij staat is dat van die uitgave."""
    iso = {}
    if pad:
        with open(pad, encoding="utf-8") as f:
            ids = {re.search(r"\d+", u.rsplit("/", 1)[1]).group() for u in urls if "iso.org" in u}
            for regel in f:
                m = re.match(r'\{"id": ?(\d+),', regel)
                if m and m.group(1) in ids:
                    iso[m.group(1)] = json.loads(regel)
    for u, normen_ in sorted(urls.items()):
        if "iso.org" not in u:
            continue
        nummers = {n for n, *_ in normen_}
        if len(nummers) > 1:
            fout(f"{u} staat bij meer normen: {', '.join(sorted(nummers))}")
        r = iso.get(re.search(r"\d+", u.rsplit("/", 1)[1]).group())
        for n, v, titel, jaar in sorted(normen_, key=str):
            deel = re.search(r"\bPart (\d+)\b", titel or "")
            if deel and n.split("-")[1:] != [deel.group(1)]:
                fout(f"{n} {v}: de titel is van deel {deel.group(1)}: {titel}")
            if not pad:
                continue
            ref = [(x.n, x.v) for x in andere(r["reference"], "en")[0]] if r else []
            if not ref or ref[0] != (n, jaar):
                fout(f"{n} {v or f'zonder jaartal, met uitgave {jaar}'}: {u} is volgens ISO {r['reference'] if r else 'onbekend'}")
            elif " ".join((r["title"]["en"] or "").split()) != " ".join((titel or "").split()):
                fout(f"{n} {v}: de titel is '{titel}', bij ISO '{r['title']['en']}'")
            elif not v and not 6000 <= (r["currentStage"] or 0) < 9599:
                fout(f"{n}: het adres zonder jaartal is een uitgave die niet (meer) geldt: {r['reference']}")
    return len(iso)

def vraag_op(url):
    """None als de organisatie het adres geeft, anders de reden. Van een PDF alleen het begin."""
    reden = ""
    for wacht in (0, 3, 10):
        time.sleep(wacht)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib", "Range": "bytes=0-99"}), timeout=30) as a:
                begin = a.read(100)
                if not url.endswith(".pdf") or begin.startswith(b"%PDF"):
                    return None
                reden = "geen PDF"
        except OSError as e:
            reden = str(e)
    return reden

def main():
    args, site = sys.argv[1:], os.path.join(HOOFD, "site")
    if "--site" in args:
        i = args.index("--site")
        site = args[i + 1]
        del args[i:i + 2]
    iso = None
    if "--iso" in args:
        i = args.index("--iso")
        iso = args[i + 1]
        del args[i:i + 2]
    links = "--links" in args
    args = [a for a in args if a != "--links"]
    t0, tel, urls, nummers = time.time(), Counter(), {}, {}
    controleer_herkenning()
    bekend = json.load(open(os.path.join(HIER, "etsi_bekend.json"), encoding="utf-8"))
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    lijst = [l for l in cfg["leesversies"] if l.get("thema")]
    for a in set(args) - {l["map"] for l in lijst}:
        fout(f"{a}: geen openbare leesversie (met \"thema\" in site.json)")
    def gegevens(map_):
        pad = os.path.join(site, map_, "index.html")
        return test_tekst.gegevens(pad) if os.path.exists(pad) else None
    for l in cfg["leesversies"]:
        if l.get("thema") or args:
            continue
        d = gegevens(l["map"])             # de werkset: geen normen (eIDAS heeft een eigen tabblad en geen gegevensblok)
        if d and (d.get("normen") or any(h.get("normen") for h in d["handelingen"])):
            fout(f"{l['map']}: normen op een pagina van de werkset")
    lijst = [l for l in lijst if not args or l["map"] in args]
    for l in lijst:
        d = gegevens(l["map"])
        if not d:
            fout(f"{l['map']}: pagina niet gebouwd")
            continue
        tel += controleer(l["map"], d, os.path.join(HIER, f"alle-{l.get('bouw', l['map'])}"))
        for u, x in controleer_adressen(l["map"], d, bekend).items():
            urls.setdefault(u, set()).update(x)
        for n in d.get("normen") or {}:
            nummers.setdefault(groep(n), set()).add(n)
    if not args and (len(nummers.get("etsi", ())) < 30 or sum(map(len, nummers.values())) < 100):
        fout(f"maar {sum(map(len, nummers.values()))} normen op de hele site, {len(nummers.get('etsi', ()))} van ETSI; de controle zelf of de herkenning werkt niet meer")
    n_iso = controleer_iso(urls, iso)
    if iso:
        print(f"test_etsi: {n_iso} adressen van ISO vergeleken met het bestand van ISO")
    if links:
        vraag = sorted(u for u in urls if "://www.iso.org/" not in u)
        with ThreadPoolExecutor(4) as p:
            for u, reden in zip(vraag, p.map(vraag_op, vraag)):
                if reden:
                    fout(f"{u} is niet op te vragen: {reden}")
        print(f"test_etsi: {len(vraag)} adressen opgevraagd; {len(urls) - len(vraag)} van iso.org niet, want die site weigert scripts (zie --iso)")
    print("test_etsi: normen en vermeldingen per groep (Engels / Nederlands, met niet-getoonde voetnoten): " + ", ".join(
        f"{g} {len(x)} ({' / '.join(str(tel[t, g] + tel['voetnoot ' + t, g]) for t in TALEN)})" for g, x in sorted(nummers.items())))
    som = lambda k: sum(x for sleutel, x in tel.items() if sleutel[0] == k)
    print(f"test_etsi: {sum(map(len, nummers.values()))} normen in {tel['handelingen']} handelingen van {len(lijst)} wetten, {som('en')} vermeldingen in het Engels en {som('nl')} in het "
          f"Nederlands vergeleken met de bron, {som('voetnoot en')} en {som('voetnoot nl')} in een niet-getoonde voetnoot, {len(FOUTEN)} fout(en) ({time.time() - t0:.0f} s)")
    return 1 if FOUTEN else 0

if __name__ == "__main__":
    sys.exit(main())
