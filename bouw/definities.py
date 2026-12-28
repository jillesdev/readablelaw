#!/usr/bin/env python3
"""Bepaalt bij het bouwen welke woorden in de wettekst een gedefinieerd begrip zijn (stippellijn met definitiepopup).

Gebruikt door lezer/lezer_definities.py (algemene lezer) en definities_eidas.py (de eIDAS-pagina). De tekst blijft
ongewijzigd: een markering is een begin en eind in de tekst met het begrip. Uitgangspunt: bij twijfel geen markering.

Een woord krijgt alleen een markering als alles hieronder klopt:
- bereik: de definitie geldt op deze plek ("for the purposes of this Chapter"); binnen dat bereik wint de lokale definitie;
- langste begrip: het woord is geen deel van een langer begrip, ook niet van een begrip dat hier niet is gedefinieerd
  ("service provider", "personal data breach"; lijst "langer" in definities.json);
- schrijfwijze: "Digital Service" of "Data Protection Board" is een naam, geen begrip;
- plaats: niet in een link, een kop, aangehaalde tekst, de eigen definitie, of kort voor "as defined in" of "within the meaning
  of" met een andere wet; ook niet in de titel van een andere handeling, een norm, een mededeling, een verdrag of een programma,
  in de naam van een orgaan ("Europese Raad voor halfgeleiders"), in een artikel dat een andere wet wijzigt (wijzigt_andere_wet)
  en in een zin die zegt wat een andere wet regelt ("Directive 2003/98/EC established ...");
- zinsbouw: in het Engels geen zelfstandig naamwoord erachter ("web browser engine", "conformity assessment procedure"): na het
  begrip mag alleen een woord uit "erna" komen, of een voltooid deelwoord of bijwoord; niet na "non-";
- een begrip van een woord: ook in de andere taal staat op deze plek dat begrip ("zorgen" is geen "care"). Een gewoon woord
  (alles wat niet als vakwoord in definities.json staat) heeft bovendien alleen gewone woorden naast zich: "the user of"
  wel, "end-user", "user interface" en "to access" niet;
- de regels per begrip in definities.json, elk met de reden: "nooit", "alleen" (vaste uitdrukkingen) of "niet";
- de productbegrippen van de AI-verordening en de verordening cyberweerbaarheid ("provider", "conformity assessment", "placing on the market"):
  alleen als de zin zelf het AI-systeem of AI-model of het product met digitale elementen noemt, en niet over andere producten gaat;
- de zin sluit de definitie niet zelf uit ("nationally defined trust services", "in a broad sense"), en het woord volgt nergens in het lid
  een andere wet ("within the meaning of that Directive").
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
BUIGT = re.compile(r"(?:[^e]d|erd|isch|ief|eel|aal|iek|ig|lijk|aar|oot|oog|loos|air|ent|ant)$")      # bijvoeglijk naamwoord met -e: "gekwalificeerd certificaat", "gekwalificeerde certificaten"

def _buig(w):
    """Bijvoeglijk naamwoord met -e: openbaar -> openbare, actief -> actieve."""
    if not BUIGT.search(w):
        return {w}
    if w.endswith("ief"):
        return {w[:-1] + "ve"}
    return {(re.sub(r"([aeou])\1([^aeiou])$", r"\1\2", w[:-1] + "z" if w.endswith("loos") else w)) + "e"}

def _kaal(w):
    """En zonder -e: openbare -> openbaar, actieve -> actief, elektronische -> elektronisch."""
    if not re.search(r"[^e]e$", w):
        return {w}
    k = re.sub(r"iev$", "ief", w[:-1])
    lang = re.sub(r"([^aeou])([aeou])([^aeiou])$", r"\1\2\2\3", k) if not re.search(r"(?:er|el|en|ig|isch)$", k) else k
    return {k, lang, re.sub(r"uel$", "ueel", k)}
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
    if taal == "nl" and h > 0:
        bn = [i for i in range(h) if re.fullmatch(r"[a-zà-ÿ-]+", ws[i]) and not VOORZETSEL["nl"].match(ws[i]) and ws[i] not in ("de", "het", "een", "en", "of", "zeer")]
        for v in list(uit):
            for buig in (_buig, _kaal):       # alle bijvoeglijke woorden samen: "geavanceerd elektronisch zegel", "geavanceerde elektronische zegels"
                rij = [v.split(" ")]
                for i in bn:
                    rij = [x[:i] + [y] + x[i + 1:] for x in rij for y in buig(x[i])]
                uit |= {" ".join(x) for x in rij}
            if h - 1 in bn:                   # alleen het laatste: "elektronisch identificatiemiddel"
                x = v.split(" ")
                uit |= {" ".join(x[:h - 1] + [y] + x[h:]) for y in _buig(x[h - 1]) | _kaal(x[h - 1])}
    return frozenset(uit)

# ---------- wat er om het woord heen staat ----------
def _woorden(naam, taal):
    return frozenset(w for rij in REGELS[naam][taal] for w in rij.split())
ERVOOR = {t: _woorden("ervoor", t) for t in TALEN}
ERNA_MEERVOUD = _woorden("erna_meervoud", "en")     # "undertakings use", maar niet "data use"
ERNA = {"en": _woorden("erna", "en"), "nl": None}      # in het Nederlands is een samenstelling een woord
WERKWOORD = _woorden("ook_werkwoord", "en")            # "to access", "to control": geen zelfstandig naamwoord
VAKWOORD = {t: _woorden("vakwoorden", t) for t in TALEN}
NAAMWOORD_VRIJ = _woorden("erna_begrip", "en")      # na een begrip van meer woorden of een vakwoord ook deze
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

NAAMFOUT = re.compile(r"\b(?:Regulation|Directive|Decision|Verordening|Richtlijn|Besluit) \((?:EU|EC|EG) \d+/\d+")      # AI-verordening, bijlage X: "Verordening (EU 2024/1358 van ..."

def _titels(p, taal):
    """Van de naam van een handeling tot het eind van haar titel: de voetnoot, of het eind van de zin. Zonder vaststeller of datum
    ("Regulation (EU) 2016/679 on ...") tot het eerste werkwoord."""
    for m in [*links.NAAM[taal].finditer(p.t), *NAAMFOUT.finditer(p.t)]:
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

# de titel van een norm: na het nummer een streepje, dubbele punt, punt of aanhalingsteken, tot het eind van het stuk
NORMNR = re.compile(r"\b(?:ETSI|ISO|IEC|CEN|CENELEC|ITU-T|IETF|RFC|NIST|FIPS|W3C|EN)(?=[ /-])[A-Z /-]{0,20}[ -]\d[\d ./:-]*\d(?:[ ,]*[Vv]\.? ?\d[\d.]*)?(?:[ ,]*\(\d{4}(?:-\d\d)?\))?")
NORMSCHEIDING = re.compile(r"\s*(?:[—–;:.,“\"‘]|- )\s*(?=[\w“„\"‘(])")
ESI = re.compile(r"\b(?:Electronic [Ss]ignatures?|[Ee]lektronische handtekeningen) (?:and|en) (?:\w+[ -])?(?:[Tt]rust )?\w*[Ii]nfrastru\w+", re.I)
# de naam van een mededeling, verklaring, verdrag, strategie of programma, tot het eerste leesteken of werkwoord
STUKNAAM = {"en": re.compile(r"\b(?:Conclusions?|Communications?|Declarations?|Conventions?|Treaty|Agreement|Protocol|Recommendations?|Resolution|Report|Strategy|Guidelines|Charter|Covenant|Toolbox|Programme|Action Plan|White Paper)\b[^.;:]{0,110}?\s(?:on|for|concerning|regarding|relating to|entitled|towards)\s"),
            "nl": re.compile(r"\b(?:(?:[Mm]ededeling|[Cc]onclusies|[Vv]erklaring|[Oo]vereenkomst|[Pp]rotocol|[Aa]anbeveling|[Rr]esolutie|[Vv]erslag|[Ss]trategie|[Rr]ichtsnoeren|[Aa]ctieplan|[Ww]itboek|[Hh]andvest)\b(?=[^.;:]{0,60}(?:\bnr\.|\d{4}|\bvan de (?:Raad|Commissie|Unie)))[^;:]{0,110}?|(?:[A-Z][\w-]*-)?[Vv]erdrag\b[^.;:]{0,60}?|EU-strategie\b[^.;:]{0,30}?|[Pp]rogramma [A-Z„“][^.;:]{0,40}?)\s(?:betreffende|inzake|over|voor|tot|getiteld|met betrekking tot|op het gebied van)\s")}
# de naam van een orgaan: "Europese Raad voor halfgeleiders", "European Union Agency for Cybersecurity"
ORGAAN = {"en": re.compile(r"\b(?:Board|Committee|Agency|Authority|Centre|Office|Group|Forum|Council|Network|Undertaking|Fund|Initiative|Platform|Institute|Supervisor) (?:for|on) (?:the )?[\w-]+(?: (?!and |or |of |to |in |shall |is )[\w-]+){0,2}"),
          "nl": re.compile(r"\b(?:Raad|Comité|Agentschap|agentschap|Autoriteit|Bureau|Centrum|\w*[Cc]entrum|Groep|Netwerk|Toezichthouder|Onderneming|Fonds|Instituut|Forum|Platform|Initiatief|Coalitie)(?: van de (?:Europese )?(?:Unie|EU))? (?:voor|inzake|op het gebied van) (?:de |het )?[\w-]+(?: (?!en |of |van |als |is |in |op )[\w-]+){0,2}")}
# een lange naam, ook zonder hoofdletter: "de groep voor de bescherming van personen in verband met de verwerking van persoonsgegevens", "a European
# network of competence centres in semiconductors", "the EU coordinated risk assessment of the cybersecurity of 5G networks", een ETSI-titel zonder nummer
LANGENAAM = {"en": re.compile(r"\b(?:Group for|[Gg]roup of [\w-]+ (?:authorities|regulators|bodies) (?:for|on)|[Ww]orking (?:[Pp]arty|[Gg]roup) (?:for|on)|[Cc]ommittee (?:for|on)(?! the purpose)|[Nn]etwork of (?:[\w-]+ ){0,3}(?:in|for|on)|[Cc]oordinated (?:[\w-]+ )?risk assessment of|Policy (?:and [\w-]+ )?[Rr]equirements for|Security [Rr]equirements for)\s"),
             "nl": re.compile(r"\b(?:(?:[Gg]roep|[Ww]erkgroep|[Cc]omité)(?: van \w+ \w+)? (?:voor|inzake|op het gebied van)|[Nn]etwerk van (?:[\w-]+ ){1,3}(?:in|voor|op het gebied van|inzake)|[Gg]ecoördineerde (?:[\w-]+ )?[\w-]*risicobeoordeling van|(?:Beleids- en b|B)eveiligingseisen voor)\s")}
NAAMEIND = {"en": re.compile(r"[.;:(]|, (?!system|and\b)|\b(?:which|that|who|a|an|established|in accordance|under|pursuant)\b"), "nl": re.compile(r"[.;:(]|, (?!systeem|en\b)|\b(?:die (?:is|zijn|werd|bij|wordt|de)|dat (?:is|bij|de)|een|ingesteld|opgericht|zoals|overeenkomstig|krachtens)\b")}
# de zin zegt zelf dat het woord hier iets anders is: "nationally defined trust services of other types than those defined under Article 3(16)",
# "conformity assessment in a broad sense", "waarin een attribuut wordt beschreven als ..."
ANDERS = {"en": re.compile(r"(?i)\b(?:nationally|otherwise|differently) defined (?:[\w-]+ )?⟦|⟧[^.;:]{0,60}\bthan (?:those|the ones|that) defined\b|⟧ in (?:a|the) (?:broad|wide|narrow|strict|general|usual)\w* (?:sense|meaning)|⟧ (?:is|are) (?:described|defined|understood) as\b"
                          r"|\b(?:commonly|generally|widely) (?:established|accepted|recognised|known|used) (?:concept|notion|definition|meaning)s? of (?:an? )?⟦|\b(?:broader|wider|narrower) (?:[\w-]+ to the )?(?:concept|notion|definition)s? of ⟦"),
          "nl": re.compile(r"(?i)\b(?:nationaal|anders) gedefinieerde? (?:[\w-]+ )?⟦|⟧[^.;:]{0,60}\bdan (?:die|deze|dat) (?:welke )?(?:(?:zijn|is) )?(?:gedefinieerd|vastgesteld|omschreven) in artikel 3\b|⟧ in (?:de |een )?(?:ruime|brede|enge|strikte|algemene|gebruikelijke)\w* (?:zin|betekenis)|⟧ (?:is|zijn|wordt|worden) (?:beschreven|gedefinieerd|omschreven|opgevat) als\b"
                          r"|\balgemeen (?:erkende?|aanvaarde?|gangbare?|bekende?|gebruikelijke?) (?:begrip|concept|definitie|betekenis) (?:van )?(?:een )?⟦|\b(?:ruimere|bredere|engere) (?:begrip|concept|definitie)[^.;]{0,20} van ⟦")}
# een zin die zegt wat een andere wet regelt; daarna gelden de woorden van die wet
TUSSEN = {"en": r"(?:\s*\([^()]*\)|,? of (?:the )?(?:European Parliament|Council|Commission)| and (?:of )?(?:the )?Council| of \d{1,2} [A-Z][a-z]+ \d{4})*(?:,? (?:which|that))?(?: \w+ly| also| already| therefore)?",
          "nl": r"(?:\s*\([^()]*\)|,? van (?:het Europees Parlement|de Raad|de Commissie)| en (?:van )?de Raad| van \d{1,2} [a-z]+ \d{4})*(?:,? (?:die|dat|waarin|waarbij))?(?: ook| reeds| al| tevens)?"}
REGELT = {"en": re.compile(TUSSEN["en"] + r" (?:sets?|contain(?:s|ed)?|requires?|required|provide[sd]?|lays?|laid|regulate[sd]?|establishe[sd]|covers?|define[sd]?|harmonise[sd]|oblige[sd]?|stipulate[sd]?|state[sd]?|prohibit(?:s|ed)|govern(?:s|ed)?|grant(?:s|ed)?|foresees?|introduce[sd]|create[sd]|safeguards?|ensure[sd]?|impose[sd]?|appl(?:y|ies|ied)|aim(?:s|ed)?|entitle[sd]|describe[sd]?|specif(?:y|ies|ied)|allow(?:s|ed)?|offers?|recognise[sd]|addresse[sd]|includes?)\b"),
          "nl": re.compile(TUSSEN["nl"] + r" (?:bevat|bevatten|bevatte|stelt|stellen|voorziet|voorzien|voorzag|regelt|verplicht|bepaalt|bepaalde|schrijft|legt|voert|verleent|garandeert|harmoniseert|vereist|geeft|verbiedt|vormt|beoogt|omvat|strekt|waarborgt|beschrijft|biedt|staat|heeft|is van toepassing|wordt|is|zijn|werd|werden|worden|specificeert)\b")}
ONDER = {"en": re.compile(r"(?:Under|In|Pursuant to|According to|In accordance with|As defined in)(?: Article [^.;]{1,30}? of)? $"), "nl": re.compile(r"(?:In|Bij|Krachtens|Volgens|Op grond van|Uit hoofde van|Overeenkomstig)(?: artikel [^.;]{1,30}? van)?(?: het| de)? $")}
VERDRAG = re.compile(r"\b(?:UN[ -]CRPD|VN-VRPH|(?:United Nations |UN |VN-)?(?:Convention|Verdrag) (?:on|inzake|betreffende) the? ?[Rr](?:ights|echten)[^.;,]{0,60})")
BETEKENT = {"en": re.compile(r"\bshould (?:be understood to )?mean\b"), "nl": re.compile(r"\b(?:moet|moeten|moet\(en\)|dient|dienen) (?:onder [^.;]{1,200} )?(?:te )?(?:worden )?verstaan\b|\bonder [^.;]{1,120} (?:moet|dient) [^.;]{0,200}\bverstaan\b")}
# "Under Article 169 TFEU, the Union is to contribute to ...": een zin die zegt wat een verdrag of het Handvest regelt
VERDRAGSARTIKEL = re.compile(r"\b(?:Articles?|[Aa]rtikel(?:en)?) \d+(?:\(\d+\))?(?:, lid \d+,?)?(?: (?:TFEU|TEU|VWEU|VEU)\b| (?:of|van) (?:the|het) (?:Treaty|Charter|Verdrag|Handvest)\b[^.;,]{0,60}?(?:\s*\([^)]*\))?)(?=,|\s)")
VERDRAGREGEL = {"en": re.compile(r"(?:,? (?:which|that))? (?:mandates?|provides?|requires?|guarantees?|lays?|stipulates?|states?|recognises?|obliges?|entitles?)\b"),
                "nl": re.compile(r"(?:,? (?:die|dat|waarin))? (?:machtigt|bepaalt|waarborgt|garandeert|vereist|verplicht|erkent|legt|voorziet|geeft|draagt|schrijft)\b")}
VERDRAGBEGIN = {"en": re.compile(r"(?:Under|Pursuant to|According to|In accordance with) $"), "nl": re.compile(r"(?:Krachtens|Volgens|Op grond van|Uit hoofde van|Overeenkomstig|Ingevolge) $")}
ZINGRENS = re.compile(r"(?<!\bNo)(?<!\bnr)(?<!\bArt)(?<!\bart)[.;](?=\s)|\n")
WIJZIGING = {"en": re.compile(r"\s*Amendments? (?:of|to|in)\b"), "nl": re.compile(r"\s*Wijziging(?:en)? (?:van|in|op|aan)\b")}
GEWIJZIGD = {"en": re.compile(r"\b(?:is|are|shall be) (?:hereby )?(?:amended|replaced|inserted|added|deleted)\b"), "nl": re.compile(r"\b(?:wordt|worden)\b[^.;:]{0,120}\b(?:gewijzigd|vervangen|ingevoegd|toegevoegd|geschrapt)\b")}

def _nummers(naam):
    m = re.search(r"(\d+)/(\d+)", naam)
    return {f"{int(m[1])}/{int(m[2])}", f"{int(m[2])}/{int(m[1])}"} if m else set()

def zelf_nummers(*celex):
    """De nummers waarmee een wet zichzelf noemt, uit haar CELEX-nummers."""
    uit = set()
    for c in celex:
        m = re.match(r"\d(\d{4})[A-Z]+(\d+)", c or "")
        uit |= _nummers(f"{m[1]}/{m[2]}") if m else set()
    return uit

def wijzigt_andere_wet(titel, teksten, taal, zelf):
    """Wijzigt dit artikel (of deze bijlage) een andere wet? Dan is de tekst nieuwe tekst voor die wet, ook zonder aanhalingstekens.
    Kijkt naar de titel en naar het begin van elk stuk: 'Regulation (EU) 2021/694 is amended as follows'."""
    for t in [titel or ""] * bool(WIJZIGING[taal].match(titel or "")) + [x for x in teksten if GEWIJZIGD[taal].search(x[:600])]:
        eind = len(t) if t == titel else GEWIJZIGD[taal].search(t).start()
        for m in links.NAAM[taal].finditer(t[:eind]):
            if not _nummers(m.group(0)) & zelf and (t == titel or not re.search(r"[.;:]\s", re.sub(r"\b(?:nr|No|art|Art)\.", "", t[:m.start()]).lstrip()[4:])):
                return True
    return False

def _namen(p, taal, zelf):
    """De stukken die een naam zijn of over een andere wet gaan: (begin, eind)."""
    for m in ESI.finditer(p.t):
        yield m.span()
    for m in NORMNR.finditer(p.t):
        n = NORMSCHEIDING.match(p.t, m.end())
        rest = p.t[n.end():] if n else ""
        if n and not ("," in n.group(0) and rest[:1].islower()) and not WERKWOORDEN.search(rest):
            yield m.start(), len(p.t)
    for m in STUKNAAM[taal].finditer(p.t):
        eind = TITELEIND.search(p.t, m.end()).start()
        w = WERKWOORDEN.search(p.t, m.end(), eind)
        yield m.start(), w.start() if w else eind
    for m in ORGAAN[taal].finditer(p.t):
        yield m.span()
    for m in LANGENAAM[taal].finditer(p.t):
        eind = min(x.start() if x else len(p.t) for x in (NAAMEIND[taal].search(p.t, m.end()), WERKWOORDEN.search(p.t, m.end())))
        yield m.start(), eind
    for m in BETEKENT[taal].finditer(p.t):       # een zin die zelf een definitie geeft: "a large-scale incident should mean ..."
        yield max([x.end() for x in ZINGRENS.finditer(p.t, 0, m.start())] or [0]), len(p.t)
    for m in [*links.NAAM[taal].finditer(p.t), *VERDRAG.finditer(p.t)]:
        if _nummers(m.group(0)) & zelf:
            continue
        begin = max([x.end() for x in ZINGRENS.finditer(p.t, 0, m.start())] or [0])
        g = ZINGRENS.search(p.t, m.end())
        eind = g.start() if g else len(p.t)
        if REGELT[taal].match(p.t, m.end()) or ONDER[taal].match(re.sub(r"^\s*(?:\(?\d+[.)]\s*)?", "", p.t[begin:m.start()])):
            yield m.start(), eind

    for m in VERDRAGSARTIKEL.finditer(p.t):
        begin = max([x.end() for x in ZINGRENS.finditer(p.t, 0, m.start())] or [0])
        g = ZINGRENS.search(p.t, m.end())
        if VERDRAGREGEL[taal].match(p.t, m.end()) or VERDRAGBEGIN[taal].match(re.sub(r"^\s*(?:\(?\d+[.)]\s*)?", "", p.t[begin:m.start()])):
            yield m.start(), g.start() if g else len(p.t)

# "funds of their client as defined in Directive ...": het begrip staat er enkele woorden voor
VERDER = {"en": re.compile(r"(?:\s*\([^)]*\))? (?:of|from|and|or) (?:[\w’'()‘-]+ ){1,8}?(?:as (?:defined|referred to) in|(?:with)?in the (?:meaning|sense) of|defined in)\b"),
          "nl": re.compile(r"(?:\s*\([^)]*\))? (?:van|en|of) (?:[\w’'()„”-]+ ){1,8}?(?:(?:als |zoals )?(?:gedefinieerd|omschreven|bedoeld) (?:in|volgens)|in de zin van)\b")}

# "rechtspersoon met een overheidstaak als bedoeld in artikel 1 van de Wet ..."
NLWET = re.compile(r"(?: (?!en\b|of\b)[\w-]+){0,4},? (?:als |zoals )?(?:bedoeld in|op grond van|ingevolge|krachtens) (?:de )?artikel(?:en)? [^.;]{1,50}? van (?:de|het) (?:Wet |Algemene |Burgerlijk |Wetboek |Kaderwet |Rijkswet |[A-Z]\w*wet\b)")

def _elders(p, e, taal):
    """Volgt er vlak na het begrip 'as defined in' of 'pursuant to' met een andere wet?"""
    m = taal == "nl" and NLWET.match(p.t, e)
    if m and not WERKWOORDEN.search(m.group(0)):
        return True
    m = ELDERS[taal].match(p.t, e)
    if not m:
        m = VERDER[taal].match(p.t, e)
        m = m if m and not WERKWOORDEN.search(m.group(0)) else None
    if not m:
        return False
    zin = re.split(r"[;:]|(?<!\bnr)(?<!\bNo)\.\s", p.t[m.end():m.end() + 140])[0]
    # het eerste wat genoemd wordt telt: "referred to in Article 5 of this Regulation and in Directive ..." is deze wet
    eigen = re.search(r"\b(?:this|deze|dit) (?:[A-Z]\w+ )?(?:Regulation|Directive|Decision|verordening|richtlijn|besluit|Chapter|hoofdstuk|Article|artikel|paragraph|lid)\b", zin)
    ander = min([x.start() for x in [links.NAAM[taal].search(zin), DIE[taal].search(zin), re.search(r"\b(?:national|Union|nationaal|nationale|lidstatelijke?|Unie)(?:-? (?:and|or|en|of) \w+)?[- ]?(?:law|recht|wetgeving)\b|\b(?:VWEU|VEU|TFEU|TEU|Treaty|Verdrag|Convention)\b", zin)] if x] or [999])
    return ander < (eigen.start() if eigen else 999)

# een instelling of instantie die haar positie van een andere wet heeft: "supervisory authority already established under Regulation (EU) 2016/679",
# "notified bodies which are competent to ... under", "electronic money institutions and payment institutions exempted pursuant to"
MET = {"en": r"(?:\s*\([^)]*\))?(?: (?:and|or) (?!for |with |the |an? )(?:[\w-]+ ){0,4}?[\w-]+)?", "nl": r"(?:\s*\([^)]*\))?(?: (?:en|of) (?!voor |met |de |het |een )(?:[\w-]+ ){0,4}?[\w-]+)?"}
STATUS = {"en": r"(?:established|notified|designated|appointed|competent|authorised|licensed|exempt(?:ed)?|accredited|recognised|set up)",
          "nl": r"(?:opgericht|ingesteld|aangemeld|aangewezen|bevoegd|erkend|geaccrediteerd|vrijgesteld|benoemd)"}
VOLGENS = {"en": r"(?:under|pursuant to|in accordance with)", "nl": r"(?:krachtens|(?:uit )?hoofde van|overeenkomstig|op grond van|ingevolge|volgens|onder|bij)"}
STATUS_ELDERS = {"en": [re.compile(MET["en"] + r",?(?: (?:that|which|who))?(?: (?:is|are|was|were|has|have|been|already|duly))* " + STATUS["en"] + r"\b(?: to [^.;:]{1,80}?| as [^.;:,]{1,40}?)? " + VOLGENS["en"] + r"\b(?P<wet>[^.;:]{1,120})")],
                 "nl": [re.compile(MET["nl"] + r",? (?:die|dat)(?: (?:reeds|al|is|zijn|wordt|worden))* " + STATUS["nl"] + r"(?: (?:is|zijn|wordt|worden))? " + VOLGENS["nl"] + r"\b(?P<wet>(?:[^.;:]|(?<=\bnr)\.){1,200})"),
                        re.compile(MET["nl"] + r",? (?:die|dat)(?: (?:reeds|al|is|zijn))* " + VOLGENS["nl"] + r"\b(?P<wet>(?:(?!\b(?:als|wensen|kunnen|moeten|mogen|dienen)\b)[^.;:]|(?<=\bnr)\.){1,260}?) (?:(?:reeds|is|zijn|wordt|worden) )*" + STATUS["nl"] + r"\b")]}
INSTANTIE = re.compile(r"(?i)authorit|\bbod(?:y|ies)\b|institution|provider|undertaking|supervisor|organi[sz]ation|entit|agenc|\bfirm|autoriteit|instantie|instelling|orga(?:an|nen)\b|toezichthouder|aanbieder|verlener|onderneming|organisatie|lichaam|lichamen")
HARMONISATIE = re.compile(r"harmonisation legislation|harmonisatiewetgeving")

def _status_elders(p, b, e, taal, zelf):
    """Heeft de instantie of instelling haar positie van een andere wet?"""
    if not INSTANTIE.search(p.t[b:e]):
        return False
    for x in STATUS_ELDERS[taal]:
        m = x.match(p.t, e)
        if not m:
            continue
        wet, begin = m.group("wet"), m.start("wet")
        eigen = re.search(r"\b(?:this|deze|dit) (?:[A-Z]\w+ )?(?:Regulation|Directive|Decision|verordening|richtlijn|besluit|Chapter|hoofdstuk|Article|artikel|paragraph|lid)\b", wet)
        ander = [n.start() for n in links.NAAM[taal].finditer(wet) if not _nummers(n.group(0)) & zelf] + [n.start() for n in HARMONISATIE.finditer(wet)]
        for n in DIE[taal].finditer(wet):         # "die verordening" is de wet die het laatst is genoemd
            vorige = [x for x in links.NAAM[taal].finditer(p.t, 0, begin + n.start())]
            if not vorige or not _nummers(vorige[-1].group(0)) & zelf:
                ander.append(n.start())
        if ander and min(ander) < (eigen.start() if eigen else 999):
            return True
    return False

BETEKENIS = {"en": re.compile(r"(?:\s*\([^)]*\))?,? (?:as )?(?:defined in|(?:with)?in the (?:meaning|sense) of)\b"),
             "nl": re.compile(r"(?:\s*\([^)]*\))?,? (?:(?:als |zoals )?(?:gedefinieerd|omschreven) (?:in|bij)|in de zin van)\b")}

# "the supervisory authority referred to in this Directive"
DEZE = {"en": re.compile(r" (?:referred to in|designated (?:pursuant to|under)) this (?:Regulation|Directive|Decision)\b"), "nl": re.compile(r" (?:als )?bedoeld in (?:deze (?:verordening|richtlijn)|dit besluit)\b")}

@functools.lru_cache(None)
def _klein(term):
    return term.lower().replace("’", "'")

def _zonder_aanhaling(x):
    return re.sub(r"\s+", " ", re.sub(r"[‘“„]|[’”](?=\s)", "", x)) if x[:1] in "‘“„" else re.sub(r"\s+", " ", x)

class Lijst:
    """De begrippen die op een plek gelden. defs: [{"k": sleutel, "en": term, "nl": term, "wet": sleutel in definities.json, "geldt": bereik}]; de
    eerste wint als een vorm bij twee begrippen past. zelf: zie zelf_nummers."""
    def __init__(s, defs, zelf=()):
        s.zelf = set(zelf)             # de nummers waarmee de wet zichzelf noemt
        s.defs, s.per, s.re, s.streep, s.regels = defs, {}, {}, {}, {}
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
            # met het eerste woord tussen aanhalingstekens: "‘real-time’ remote biometric identification system"
            los = [r"[‘“„]" + re.escape(x.split(" ")[0]) + r"[’”]\s+" + re.escape(x.split(" ", 1)[1]).replace(r"\ ", r"\s+") for x in rij if " " in x]
            s.re[taal] = re.compile(r"(?<![\w'’-])(?=((?:" + "|".join(los + [re.escape(x).replace("'", "['’]").replace(r"\ ", r"\s+") for x in rij]) + r")(?![\w-])))", re.I) if any(v is not None for v in per.values()) else None
            s.streep[taal] = s.re[taal] and re.compile(r"(?<=\w-)(?=((?:" + "|".join(re.escape(x).replace(r"\ ", r"\s+") for x in rij if " " in x) + r")(?![\w-])))", re.I)
        # een gewoon woord: een woord, geen vakwoord, en in het Nederlands geen lange samenstelling ("vertrouwensdienst")
        s.gewoon = {t: [bool(d.get(t)) and " " not in d[t] and _klein(d[t]) not in VAKWOORD[t] and not (t == "nl" and len(d[t]) > 13 and _klein(d[t]) not in GEWOON_NL) and not s.regel(i, t).get("vakwoord") for i, d in enumerate(defs)] for t in TALEN}

    def regel(s, i, taal):
        if (i, taal) not in s.regels:
            d = s.defs[i]; r = {}
            groep = REGELS["productbegrippen"].get(d.get("wet"), {})
            lid = REGELS["begrippen"].get(d.get("wet"), {}).get(taal, {}).get(_klein(d[taal]), {}).get("niet", [])
            for wet in ("*", d.get("wet")):          # de regels van de wet komen bij die voor alle wetten
                x = REGELS["begrippen"].get(wet, {}).get(taal, {}).get(_klein(d[taal]), {})
                r = {**r, **x, "niet": r.get("niet", []) + x.get("niet", []), "lid": lid}
            for soort in ("rol", "handeling"):       # aanbieder, fabrikant; in de handel brengen, conformiteitsbeoordeling
                if _klein(d[taal]) in groep.get(soort, {}).get(taal, ()):
                    r = {**r, "zin": groep["zin"], "nietzin": groep["nietzin"][taal] + (groep["nietzin_handeling"][taal] if soort == "handeling" else [])}
            s.regels[i, taal] = {k: [re.compile(x) for x in v] if k in ("alleen", "niet", "lid", "nietlid", "zin", "nietzin") else v for k, v in r.items()}
        return s.regels[i, taal]

    def vindplaatsen(s, p, taal):
        """Elke plek in de tekst met een vorm van een begrip, het langste eerst: (begin, eind, nummer van het begrip)."""
        if s.re[taal] is None:
            return []
        uit, eind = [], 0
        for m in s.re[taal].finditer(p.t):      # op elke plek het langste begrip; wat daar binnen valt, telt niet
            if m.end(1) > eind:
                eind = m.end(1)
                uit.append((m.start(1), m.end(1), s.per[taal].get(_klein(_zonder_aanhaling(m.group(1))))))
        # "niet-openbare elektronischecommunicatienetwerken", "AI-systemen voor biometrische identificatie op afstand": achter een streepje toch een
        # langer begrip. "Niet-gekwalificeerde vertrouwensdienst" is wel een vertrouwensdienst.
        dicht = [m.span(1) for m in s.streep[taal].finditer(p.t) if not (re.search(r"(?i)\b(?:non|niet)-$", p.t[:m.start()]) and re.match(r"(?i)gekwali|quali", m.group(1)))] if s.streep[taal] else []
        uit = [x for x in uit if not any(b <= x[0] and x[1] <= e and e - b > x[1] - x[0] for b, e in dicht)]
        # "ernstig incident dat gevolgen heeft voor ...": overlappen er twee, dan het begrip van deze wet
        return [x for x in uit if x[2] is not None and not any(y[2] is not None and y is not x and y[0] < x[1] and x[0] < y[1] and y[1] - y[0] > x[1] - x[0] for y in uit)]

def _schrijfwijze(term, woord, begin):
    """Een hoofdletter die het begrip niet heeft, is een naam ("Digital Service Act"), behalve aan het begin van een zin. Andersom ook."""
    tw, ww = term.split(" "), _zonder_aanhaling(woord).split(" ")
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
    if taal == "nl" and re.match(r" s [a-z]", na):          # "nationale cyberbeveiliging s certificeringsautoriteiten": een fout in de bron
        return False
    if taal == "en":
        # "wallet-relying parties’ access certificates", "semiconductor supply and value chains": een langer begrip dat onderbroken is
        m = re.match(r"['’]s? (\w+(?: \w+)?)|\s+(\w+) and (\w+) (\w+)", na)
        rest = [] if not m else [m.group(1), m.group(1).split(" ")[0]] if m.group(1) else [m.group(2) + " " + m.group(4), m.group(3) + " " + m.group(4)]
        if any(_klein(x + " " + r) in lijst.per[taal] for x in vormen(woord, taal) for r in rest):
            return False
    if na[:1] == "/" or voor[-1:] == "/" or re.match(r"['’][a-z]{0,2}\w", na) and not re.match(r"['’]s\b", na):
        return False
    if _elders(p, e, taal):
        return False
    r = lijst.regel(i, taal)
    if r.get("nooit"):
        return False
    om = _om(p, b, e)
    if any(x.search(om) for x in r.get("niet", ())):
        return False
    if "alleen" in r and not any(x.search(om) for x in r["alleen"]):
        return False
    if ANDERS[taal].search(om):
        return False
    if "zin" in r or "nietzin" in r:
        zin = _zin(p, b, e)
        if "zin" in r and not any(x.search(zin) for x in r["zin"]) or any(x.search(zin) for x in r.get("nietzin", ())):
            return False
    if re.search(r"(?:\w|\b(?:non|niet))-$", voor):
        return False
    if taal == "en":       # "conformity assessment procedure", "web browser engine": een ander begrip
        x = re.match(r"\s+([A-Za-z][\w’'-]*)", na)
        x = x and x.group(1).lower()
        if x in ("related", "based") and not re.match(r"\s+\w+ (?:to|on|with)\b", na):       # "cybersecurity related tools"
            return False
        if x and x not in ERNA["en"] and (x in ("need", "speed", "feed") or not re.search(r"(?:[a-z]{2}ed|ly)$", x)) and x not in NAAMWOORD_VRIJ and not (x in ERNA_MEERVOUD and woord.lower().endswith("s")):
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

def _om(p, b, e):
    return p.t[max(0, b - 120):b] + "⟦" + p.t[b:e] + "⟧" + p.t[e:e + 120]

def _zin(p, b, e):
    """De hele zin, met haken om het woord."""
    x = max([m.end() for m in ZINGRENS.finditer(p.t, 0, b)] or [0])
    m = ZINGRENS.search(p.t, e)
    return p.t[x:b] + "⟦" + p.t[b:e] + "⟧" + p.t[e:m.start() if m else len(p.t)]

def _weg_in_lid(lijst, ps, gevonden, taal):
    """De begrippen die in dit lid ergens volgens een regel van deze wet iets anders betekenen, of waarvoor de tekst van het lid
    verraadt dat het om iets anders gaat ("nietlid"): dan is ook een andere keer in het lid niet zeker."""
    uit, alles = set(), None
    for p, rij in zip(ps, gevonden):
        for b, e, i in rij:
            r = lijst.regel(i, taal)
            if i not in uit and any(x.search(_om(p, b, e)) for x in (*r.get("lid", ()), ANDERS[taal])):
                uit.add(i)
            if r.get("nietlid"):
                alles = alles or "\n".join(x.t for x in ps)
                if any(x.search(alles) for x in r["nietlid"]):
                    uit.add(i)
    return uit

def _elders_in_lid(lijst, ps, gevonden, taal):
    """De begrippen die in dit lid ergens de betekenis van een andere wet krijgen, ook als deel van een langer begrip: "user within the meaning of
    that Directive ... requested by the user or by the subscriber". Een andere keer in het lid is dan niet zeker. Ook als een instantie haar positie
    van een andere wet heeft: "notified bodies which have been notified under ... provided that the compliance of those notified bodies ..."."""
    uit, hier = set(), {i for rij in gevonden for b, e, i in rij}
    for p, rij in zip(ps, gevonden):
        uit |= {i for b, e, i in rij if i not in uit and _status_elders(p, b, e, taal, lijst.zelf)}
    for p in ps:
        for m in BETEKENIS[taal].finditer(p.t):
            if _elders(p, m.start(), taal):
                voor = _klein(p.t[max(0, m.start() - 200):m.start()])
                uit |= {i for i in hier - uit if any(re.search(r"(?<![\w-])" + re.escape(_klein(x)) + "$", voor) for x in vormen(lijst.defs[i][taal], taal))}
    return uit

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
            plekken = lijst.vindplaatsen(p, taal)
            p.dicht += [m.span() for m in AANHALING.finditer(p.t) if not any(b == m.start() and m.end() < e for b, e, i in plekken)]
            p.dicht += list(_titels(p, taal)) + list(_namen(p, taal, lijst.zelf))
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
            rij.append(plekken)
        gevonden[taal] = rij
    for taal, ps in paar.items():
        uit[taal] = []
        ander = gevonden.get(ANDER[taal])
        gelijk = ander is not None and len(ander) == len(ps)
        weg = _weg_in_lid(lijst, ps, gevonden[taal], taal)
        elders = _elders_in_lid(lijst, ps, gevonden[taal], taal)
        for j, p in enumerate(ps):
            goed = []
            for b, e, i in gevonden[taal][j]:
                zelf = (eigen.get(taal) or {}).get(j) or ()
                if i in elders and not ((BETEKENIS[taal].match(p.t, e) or DEZE[taal].match(p.t, e)) and not _elders(p, e, taal)):
                    continue
                if i in weg or not _zeker(lijst, p, b, e, i, taal, zelf):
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
