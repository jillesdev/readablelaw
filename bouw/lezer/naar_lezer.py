#!/usr/bin/env python3
"""Zet de gegevens van een leesversie om naar het gegevensblok van de algemene lezer.

Gebruik: python3 naar_lezer.py WETCONFIG.json ALLE GEGEVENS UIT.json

- WETCONFIG: bouw/wetten/<naam>.json (basis, hoofdtekst, ook, talen, plus titel, kort en ingangen).
- ALLE: de map met de opgehaalde teksten en register.json (ophalen.py).
- GEGEVENS: de map met de omgezette handelingen en index.json (bouwen.py).

De wettekst komt uit GEGEVENS. De indeling in hoofdstukken en afdelingen, de titel en de
overwegingen leest dit script rechtstreeks uit de XHTML van het Publicatieblad in ALLE, zodat
omzetten.py (dat ook eIDAS bedient) daarvoor niet hoeft te veranderen.
"""
import json, os, re, sys, warnings
from bs4 import BeautifulSoup
import etsi_normen, grondslagen
warnings.filterwarnings("ignore")

TAAL = {"en": "eng", "nl": "nld"}

def tekst(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).replace(" ,", ",").replace(" .", ".").strip() if el else ""

def soep(pad):
    return BeautifulSoup(open(pad, encoding="utf-8").read(), "lxml") if pad and os.path.exists(pad) else None

def naam_uit_kop(regel, taal):
    """'REGULATION (EU) 2024/1624 OF THE EUROPEAN PARLIAMENT ...' -> 'Regulation (EU) 2024/1624'."""
    regel = regel.replace("\xa0", " ")
    regel = re.split(r" OF THE | VAN HET | VAN DE ", regel)[0].strip()
    woorden = []
    for w in regel.split(" "):
        if re.fullmatch(r"\((EU|EG|EC|EEG|EEC|Euratom)\)|[\d/]+", w):
            woorden.append(w)
        elif taal == "en":
            woorden.append(w.capitalize())
        else:
            woorden.append(w.lower())
    uit = " ".join(woorden)
    return uit[:1].upper() + uit[1:]

def kop(s, taal):
    """Naam, datum en onderwerp uit de eerste regels van de tekst."""
    regels = [tekst(p) for p in s.find_all("p", class_="oj-doc-ti", limit=3)] if s else []
    naam = naam_uit_kop(regels[0], taal) if regels else ""
    datum = regels[1].replace("\xa0", " ") if len(regels) > 1 else ""
    onderwerp = regels[2] if len(regels) > 2 else ""
    return naam, datum, onderwerp

MARK = re.compile(r"[►▼]\s*[A-Z]\d*\s*|◄")
NIVEAU = [(r"^(PART|DEEL)\b", 0), (r"^(TITLE|TITEL)\b", 1), (r"^(CHAPTER|HOOFDSTUK)\b", 2),
          (r"^(SUB-?SECTION|ONDERAFDELING)\b", 4), (r"^(SECTION|AFDELING)\b", 3)]
KOPDIV = re.compile(r"^(cpt|tis|prt)_|\.(sct|cpt|tis)_")

def niveau(label):
    for pat, n in NIVEAU:
        if re.match(pat, label, re.I):
            return n
    return None

def schoon(el):
    return MARK.sub("", tekst(el)).replace("\xa0", " ").strip()

def indeling(s):
    """Koppen (deel, titel, hoofdstuk, afdeling) in volgorde, met hun artikelen. Werkt voor het
    Publicatieblad (oj-ti-section) en voor geconsolideerde teksten (title-division)."""
    if not s:
        return []
    koppen, stapel = [], []
    for el in s.find_all("p"):
        c = el.get("class") or []
        if "oj-ti-section-1" in c or "title-division-1" in c:
            houder = el.find_parent("div", id=True)
            if "oj-ti-section-1" in c and not (houder and KOPDIV.search(houder["id"])):
                continue   # kop in een citaat, bijvoorbeeld in een wijzigingsrichtlijn
            label = schoon(el); n = niveau(label)
            if n is None:
                continue
            kid = houder["id"] if houder and KOPDIV.search(houder["id"]) else f"k{len(koppen) + 1}"
            kop = {"id": kid, "niveau": n, "label": label, "titel": "", "direct": [], "items": []}
            while stapel and stapel[-1]["niveau"] >= n:
                stapel.pop()
            stapel.append(kop); koppen.append(kop)
        elif ("oj-ti-section-2" in c or "title-division-2" in c) and koppen and not koppen[-1]["titel"]:
            koppen[-1]["titel"] = schoon(el)
        elif "oj-ti-art" in c or "title-article-norm" in c:
            if "oj-ti-art" in c and not str(el.parent.get("id", "")).startswith("art_"):
                continue
            num = re.sub(r"^(Article|Artikel)\s*", "", schoon(el)).rstrip(".").strip()
            aid = "art-" + num
            if koppen:
                koppen[-1]["direct"].append(aid)
            for k in stapel:
                k["items"].append(aid)
    return koppen

STRUCT = {"title": "title", "titel": "title", "chapter": "chapter", "hoofdstuk": "chapter", "section": "section", "afdeling": "section", "part": "part", "deel": "part"}

def bij_indeling(koppen, eenheden, kopwijzigingen):
    """Eigen consolidatie in de indeling: nieuwe artikelen bij de kop van het artikel ervoor, en
    vervangen titels van titels, hoofdstukken en afdelingen (pad zoals 'title I, chapter II, section 2')."""
    if not koppen:
        return koppen
    bekend = {a for k in koppen for a in k["items"]}
    vorige = None
    for e in eenheden:
        if e.get("annex"):
            continue
        if e["id"] not in bekend and vorige:
            for k in koppen:
                if vorige in k["direct"]:
                    k["direct"].insert(k["direct"].index(vorige) + 1, e["id"])
                if vorige in k["items"]:
                    k["items"].insert(k["items"].index(vorige) + 1, e["id"])
            bekend.add(e["id"])
        vorige = e["id"]
    for w in kopwijzigingen:
        stapel, doel = [], None
        for k in koppen:
            soort = STRUCT.get(k["label"].split()[0].lower()) if k["label"] else None
            nr = k["label"].split()[-1].upper() if k["label"] else ""
            while stapel and stapel[-1]["niveau"] >= k["niveau"]:
                stapel.pop()
            stapel.append(k)
            pad = [(STRUCT.get(x["label"].split()[0].lower()), x["label"].split()[-1].upper()) for x in stapel]
            gezocht = [(STRUCT.get(a), b.upper()) for a, b in w["pad"]]
            if pad[-len(gezocht):] == gezocht:
                doel = k; break
        if doel:
            doel["oud"] = doel["titel"]; doel["titel"] = w["titel"]; doel["eigen"] = kort_celex(w["door"])
    return koppen

def naam_uit_celex(celex, taal):
    m = re.match(r"3(\d{4})([RLD])(\d{4})", celex)
    if not m:
        return celex
    soort = {"R": ("Regulation", "Verordening"), "L": ("Directive", "Richtlijn"), "D": ("Decision", "Besluit")}[m.group(2)]
    return f"{soort[0 if taal == 'en' else 1]} (EU) {m.group(1)}/{int(m.group(3))}"

def overwegingen(s):
    if not s:
        return {}
    uit = {}
    for d in s.find_all("div", id=re.compile(r"^rct_\d+$")):
        for a in d.find_all("a", href=re.compile(r"^#(E\d+|ntr\d+-)")):   # voetnootverwijzing '( 4 )'
            a.decompose()
        # de tekstcel is de laatste cel van de eerste rij; find_all("td") gaf bij een overweging met een
        # opsomming (geneste tabellen, EHDS overweging 105) alleen het laatste punt
        rij = d.find("tr")
        cellen = rij.find_all("td", recursive=False) if rij else []
        t = tekst(cellen[-1]) if cellen else tekst(d)
        uit[d["id"][4:]] = t
    return uit

# "‘term’ means", ook met een apostrof in het begrip ("‘workers’ representatives’ means"), met dubbele aanhalingstekens, na "the
# definition of" (EHDS-handelingen) en met een vergeten of verkeerd aanhalingsteken in de bron (Dataverordening punt 41, Chipsverordening punt 20)
TERM = {"en": re.compile(r"^(?:the definition of )?(?:‘([^‘]+?)’(?=\s+(?:\([^)]*\)\s+)?(?:means?|and|or|has|have|refers?|laid|in|of|as|for|is|are|shall|includes?)\b|\s*[,:(])|‘([^’]+)’|“([^”]+)”|([a-z][^‘’“”.;:]{3,60})’(?= means ))"),
        "nl": re.compile(r"^(?:de definitie van )?[“„”\"]([^”\"]+)[”\"]|^([a-z][\w-]+) of [“„][^“”„]+”(?=:)")}   # tweede vorm: AI-verordening art. 3, punt 67
DEFART = re.compile(r"^(Definitions?|Definities)$")   # artikel met definities, op de Engelse titel
DEFZIN = re.compile(r"following definitions (shall )?apply", re.I)
NRTEKST = re.compile(r"^\s*\(?([0-9]+[a-z]*|[a-z]{1,4})(?:\)|\.(?=\s))\s*")   # nummer in de tekst: "(1) ", "1) ", "1. ", "(a) "

def kort_celex(c):
    m = re.match(r"3(\d{4})[A-Z](\d{4})", c or "")
    return f"{m.group(1)}/{int(m.group(2))}" if m else (c or "")

NOOT = re.compile(r"^\( (\d+) \) ")

def tabelnoten(s):
    """Voetnoten onder een gegevenstabel (bijlage III, deel B, van 2017/1132): de platte tekst heeft
    '... {fn:1} ( 1 ) Under Article 16(2) ...', maar in de tabel staat de noot in een cel zonder nummer.
    Elke noot krijgt in die cel weer zijn nummer ({noot:1}) en de verwijzing {fn:1} in de cellen wordt
    {noot:1}. Alleen noten die in de platte tekst én in een cel te vinden zijn."""
    delen = re.split(r"\( (\d+) \) ", s.get("t", ""))
    if len(delen) < 3:
        return
    gevonden = set()
    for nr, tekst in zip(delen[1::2], delen[2::2]):
        begin = re.sub(r"\s+", " ", tekst).strip()[:40]
        if len(begin) < 12:
            continue
        for rij in s["tabel"]:
            for j, cel in enumerate(rij):
                plat = re.sub(r"\s+", " ", cel or "")
                if begin in plat and "{noot:%s}" % nr not in cel:
                    # het begin van de noot in de cel terugvinden, ook als er regeleinden in staan; alleen aan het begin
                    # van de cel of van een regel (NIS2 bijlage I: de titel van de richtlijn uit de noot staat ook midden
                    # in een cel, en kreeg daar het nummer)
                    m = re.search(r"(?:^|\n)[^\S\n]*(" + r"\s+".join(map(re.escape, begin.split(" "))) + ")", cel)
                    if m:
                        rij[j] = cel[:m.start(1)] + "{noot:%s} " % nr + cel[m.start(1):]
                        gevonden.add(nr)
                        break
            else:
                continue
            break
    if gevonden:
        for rij in s["tabel"]:
            for j, cel in enumerate(rij):
                rij[j] = re.sub(r"\{fn:(\d+)\}", lambda m: "{noot:%s}" % m.group(1) if m.group(1) in gevonden else m.group(0), cel or "")

def noten(ps):
    """Voetnoten die in de tekst zelf staan (bij tabellen in een bijlage: '( 3 ) Cardinality 0 ...'):
    de verwijzing {fn:3} en het begin van de noot worden {noot:3}, en de lezer toont daar een 3 in
    superscript. Een verwijzing naar een voetnoot die niet in de tekst staat, laat de lezer weg. Een
    noot waarvan de verwijzing in een tabelkop stond (die de lezer niet toont), krijgt alleen het nummer."""
    segs = [s for p in ps for b in p.get("b", []) for s in b]
    for s in segs:
        if s.get("tabel"):
            tabelnoten(s)
    nrs = {m.group(1) for s in segs for m in [NOOT.match(s.get("t", ""))] if m}
    if not nrs:
        return
    for s in segs:
        for k in ("t", "hd"):
            if k in s:
                s[k] = re.sub(r"\{fn:(\d+)\}", lambda m: "{noot:%s}" % m.group(1) if m.group(1) in nrs else m.group(0), s[k])
        m = NOOT.match(s.get("t", ""))
        if m and m.group(1) in nrs:
            s["t"] = "{noot:%s}" % m.group(1) + s["t"][m.end():]

def paras(eenheid):
    """Wat de lezer nodig heeft: soort, nummer en segmenten (tekst, niveau, label), plus bij een
    geconsolideerde tekst de herkomst (s: I ingevoegd, R gewijzigd, D geschrapt), de wijzigende
    handeling (door) en bij een gewijzigd segment de tekst met <ins> en <del> (hd)."""
    uit = []
    for p in eenheid.get("paras", []):
        if p.get("k") == "x":   # geschrapt lid: alleen zichtbaar als de lezer wijzigingen toont
            uit.append({"k": "x", "was": p.get("was"), "gone": p.get("gone", ""), "door": kort_celex(p.get("door"))})
            continue
        b = []
        for blok in p.get("b", []):
            rij = []
            for s in blok:
                seg = {k: v for k, v in (("t", s.get("t", "")), ("d", s.get("d", 0)), ("l", s.get("lnl") or s.get("l"))) if v not in (None, "", 0)}
                if s.get("tabel"):
                    seg["tabel"] = s["tabel"]   # gegevenstabel: rijen met celteksten
                    if s.get("spans"):
                        seg["spans"] = s["spans"]
                if s.get("kop"):
                    seg["kop"] = 1              # tussenkop in een bijlage
                if s.get("s") in ("I", "R", "D"):
                    seg["s"] = s["s"]; seg["door"] = kort_celex(s.get("door"))
                    if s.get("hd"):
                        seg["hd"] = s["hd"]
                elif s.get("s") == "C":                 # rectificatie (►C1 in de geconsolideerde tekst), zoals op de eIDAS-pagina
                    seg["s"] = "C"
                    if s.get("hd"):
                        seg["hd"] = s["hd"]
                rij.append(seg)
            b.append(rij)
        if not any(b):
            continue
        rec = {"b": b}
        if p.get("n"):
            rec["n"] = p["n"]
        if p.get("k") and p["k"] != "p":
            rec["k"] = p["k"]
        uit.append(rec)
    return uit

NUMMER = re.compile(r"[—–−•-]|\d+(?:\.\w+)*[°.]?|[^\W\d_]{1,2}|[ivxlc]+|[IVXLC]+|\d+[a-z]{1,2}|\w{1,6} [a-z]+")   # 1, 2.1, 5.a, a, aa, viii, 3bis, "b bis"

def woord_als_label(ps):
    """Een woord of code vooraan een rij in plaats van een puntnummer: ‘Act’ (2019/419 bijlage 1), resident_address (2026/1731
    bijlage I), AIP 0102 (AI-verordening bijlage XIV), [1]. Krijgt w=1: de lezer toont het zoals het in de bron staat, zonder
    haakjes en niet in de smalle kolom voor puntnummers. Staat er zo een in de rij, dan geldt het voor alle labels op dat niveau
    in hetzelfde blok ("sex" tussen de andere gegevens), niet voor de rest van het lid: een bijlage kan één lid zijn."""
    for blok in (b for p in ps for b in p.get("b", [])):
        segs = [s for s in blok if s.get("l")]
        diep = {s.get("d", 0) for s in segs if not NUMMER.fullmatch(str(s["l"]))}
        for s in segs:
            if s.get("d", 0) in diep and not re.fullmatch(r"[—–−•-]", str(s["l"])):
                s["w"] = 1
    return ps

def kop_als_punt(ps):
    """Een kop die de bron als genummerd punt geeft, in bijlagen in ETSI-stijl (2024/2982 bijlage II: "(2) 2.1 Normative
    references", daaronder de eisen): label alleen cijfers (1, 2.1, 4.2.13), korte tekst met een hoofdletter en zonder
    leesteken aan het eind, en het volgende segment staat dieper. Wordt een kop (zie tussenkoppen() in lezer.js); het
    label blijft staan. Alleen in de lezer: de eIDAS-pagina toont bij een kop geen label."""
    for p in ps:
        segs = [s for blok in p.get("b", []) for s in blok]
        for s, na in zip(segs, segs[1:]):
            t = str(s.get("t", "")).strip()
            if (not s.get("kop") and not s.get("tabel") and re.fullmatch(r"\d+(?:\.\d+)*", str(s.get("l") or ""))
                    and t and len(t) <= 100 and t[-1] not in ".;:," and t[0].isupper() and na.get("d", 0) > s.get("d", 0)):
                s["kop"] = 1
    return ps

# kort onderwerp uit de titel, voor het menu met uitvoeringshandelingen: het deel na "as regards", "wat betreft" enz.
ONDERWERP = {
    "en": [r"\bsupplementing .*? by (?:specifying|determining|laying down|establishing|setting out) (.*)$",
           r"\bsupplementing .*? (?:with regard to|as regards) (.*)$", r"\bas regards (.*)$", r"\bwith regard to (.*)$", r"\bconcerning (.*)$", r"\blaying down (.*)$", r"\bsetting out (.*)$",
           r"\bon (.*)$", r"\bestablishing (.*)$", r"\bspecifying (.*)$"],
    "nl": [r"\btot aanvulling van .*? (?:door|met) (?:de |het )?(?:vaststelling van|nadere bepaling van|nadere specificatie van) (.*)$",
           r"\btot aanvulling van .*? (?:wat betreft|met betrekking tot|inzake) (.*)$",
           r"\btot aanvulling van .*? met (?:technische reguleringsnormen (?:tot nadere bepaling van|tot specificatie van|voor|inzake|betreffende) )?(.*)$",
           r"\bwat betreft (.*)$", r"\bmet betrekking tot (.*)$", r"\binzake (.*)$", r"\bbetreffende (.*)$",
           r"\btot vaststelling van (.*)$", r"\bover (.*)$"],
}
ONDERWERP_STAART = re.compile(r",? (pursuant to|in accordance with|referred to in|under|provided for in|for the purposes of|of Regulation|of Directive|"
                              r"overeenkomstig|krachtens|bedoeld in|als bedoeld in|uit hoofde van|op grond van|van Verordening|van Richtlijn) .*$")

def onderwerp(titel, taal):
    """Een kort onderwerp uit een lange titel; een eigen onderwerp kan in de configuratie van de wet ("onderwerp")."""
    t = re.sub(r"\s+", " ", titel or "").strip()
    t = re.sub(r"\s*\((Text with EEA relevance|Voor de EER relevante tekst)\)\s*", "", t)
    for p in ONDERWERP[taal]:
        m = re.search(p, t)
        if m:
            s = ONDERWERP_STAART.sub("", m.group(1)).strip(" .,;")
            s = re.sub(r"^(regulatory|implementing) technical standards (?:specifying|to specify|on|for|setting out) ", "", s, flags=re.I)
            s = re.sub(r"^technische (?:regulerings|uitvoerings)normen (?:tot nadere bepaling van|voor|inzake|met betrekking tot) ", "", s, flags=re.I)
            s = re.sub(r"^(the|a|an|de|het|een) ", "", s, flags=re.I)
            if len(s) >= 8:
                return s[0].upper() + s[1:]
    return t

def begrippen_van(e, titel):
    """De gedefinieerde begrippen in een eenheid (e: met "id", "en" en "nl", zoals in het gegevensblok; titel: de
    Engelse titel). Herkent een definitie als eigen alinea (k "d") en, in een eenheid met de titel "Definitions" of
    met de zin "the following definitions (shall) apply", ook binnen een alinea of lid: als punt (EHDS art. 2:
    "a) „term”: ..."), met het nummer in de tekst (ECB-besluit 2026/1942: "(1) ‘processing’ ..."), of zonder nummer
    (bijlage bij 2015/1502). pi en si wijzen dan de plek aan: alinea en segment. Getest in test_omzetten.py."""
    uit = []
    defart = bool(DEFART.match(titel)) or any(DEFZIN.search(sg.get("t", "")) for p in e["en"] for blok in p.get("b", []) for sg in blok)
    for taal in ("en", "nl"):
        for pi, p in enumerate(e[taal]):
            if p.get("k") == "d" and p["b"] and p["b"][0]:
                m = TERM[taal].match(p["b"][0][0].get("t", ""))
                if m:
                    uit.append({"taal": taal, "term": next(x for x in m.groups() if x), "id": e["id"], "n": p.get("n")})
            elif defart and p.get("k") != "x":
                for si, sg in enumerate(x for blok in p.get("b", []) for x in blok):
                    t = sg.get("t", "")
                    mn = NRTEKST.match(t)
                    m = TERM[taal].match(t[mn.end():] if mn else t)
                    if m:
                        uit.append({"taal": taal, "term": next(x for x in m.groups() if x), "id": e["id"], "n": p.get("n"),
                                    "p": sg.get("l") or (mn.group(1) if mn else None), "pi": pi, "si": si})
    return uit

def main():
    cfg_pad, alle, gegevens, uitpad = sys.argv[1:5]
    met_normen = "--normen" in sys.argv     # een openbare wet (bouw_lezer.py)
    cfg = json.load(open(cfg_pad, encoding="utf-8"))
    register = json.load(open(os.path.join(alle, "register.json"), encoding="utf-8"))
    index = json.load(open(os.path.join(gegevens, "index.json"), encoding="utf-8"))
    kort = cfg.get("kort", {})
    volgorde = [cfg["hoofdtekst"]] + cfg.get("ook", [])
    recs = {r["celex"]: r for r in [register["hoofdtekst"]] + register["handelingen"]}
    items = sorted(index["handelingen"], key=lambda h: (volgorde.index(h["celex"]) if h["celex"] in volgorde else 99, h["celex"]))
    handelingen, meldingen, aanheffen, noten_bron = [], [], {}, {}
    for h in items:
        rec = recs.get(h["celex"], {})
        if rec.get("geldig") is False and h["celex"] not in volgorde:
            meldingen.append(f"{h['celex']}: niet meer geldig, niet opgenomen")
            continue
        d = json.load(open(os.path.join(gegevens, h["sleutel"] + ".json"), encoding="utf-8"))
        bestanden = rec.get("bestanden") or {}
        s = {t: soep(bestanden.get(TAAL[t])) for t in ("en", "nl")}
        # titel en overwegingen uit het Publicatieblad, ook als de tekst een consolidatie is
        orig = rec.get("origineel") or bestanden
        so = {t: soep(orig.get(TAAL[t])) for t in ("en", "nl")}
        naam, titel, datum = {}, {}, {}
        for t in ("en", "nl"):
            naam[t], datum[t], titel[t] = kop(so[t], t)
        if met_normen:
            noten_bron[h["celex"]] = {t: {"tekst": etsi_normen.voetnoten(s[t]), "ow": etsi_normen.voetnoten(so[t])} for t in ("en", "nl")}
        aanheffen[h["celex"]] = {t: grondslagen.aanhef(so[t]) for t in ("en", "nl")}
        jaar, nr = re.match(r"\d(\d{4})[A-Z](\d{4})", h["celex"]).groups()
        sleutel = (kort.get(h["celex"]) or f"{jaar}/{int(nr)}").lower().replace("/", "-").replace(" ", "-")
        en = {u["id"]: u for u in d["en"]["eenheden"]}
        nl = {u["id"]: u for u in d.get("nl", {}).get("eenheden", [])}
        eenheden, begrippen, mist = [], [], []
        for u in d["en"]["eenheden"]:
            v = nl.get(u["id"])
            if v is None:
                mist.append(u["id"])
            e = {"id": u["id"], "num": u.get("num", ""), "annex": bool(u.get("annex")), "st": u.get("st") or "B",
                 "titel": {"en": u.get("title", ""), "nl": (v or {}).get("title", "")},
                 "en": paras(u), "nl": paras(v) if v else []}
            if e["annex"]:
                for taal in ("en", "nl"):
                    kop_als_punt(woord_als_label(e[taal]))
            if u.get("tekst"):
                e["tekst"] = True   # een besluit zonder artikelen als één eenheid (2022/480)
            # alleen gerectificeerd (geen wijziging): eigen kleur, zoals op de eIDAS-pagina
            soorten = {sg.get("s") for taal in ("en", "nl") for p in e[taal] for blok in p.get("b", []) for sg in blok}
            if e["st"] == "R" and "C" in soorten and not soorten & {"I", "R", "D"}:
                e["st"] = "C"
            # eigen consolidatie: officiële tekst van een gewijzigd artikel, nieuw artikel, niet verwerkte opdrachten
            if u.get("off") or (v or {}).get("off"):
                uo, vo = u.get("off") or u, (v or {}).get("off") or (v or {})
                e["off"] = {"titel": {"en": uo.get("title", u.get("title", "")), "nl": vo.get("title", (v or {}).get("title", ""))},
                            "en": paras(uo), "nl": paras(vo) if vo else []}
            for x in (e, e.get("off") or {}):
                for taal in ("en", "nl"):
                    noten(x.get(taal) or [])
            if u.get("nieuw"):
                e["nieuw"] = kort_celex(u["nieuw"])
            opdr = {t: [{"door": kort_celex(o["door"]), "t": o["tekst"]} for o in (x or {}).get("opdrachten", [])] for t, x in (("en", u), ("nl", v))}
            if opdr["en"] or opdr["nl"]:
                e["opdr"] = opdr
            eenheden.append(e)
            begrippen += begrippen_van(e, u.get("title", ""))
        # geheel geschrapte artikelen op hun oude plaats, alleen zichtbaar als de lezer wijzigingen toont
        nl_weg = {g["id"]: g for g in d.get("nl", {}).get("geschrapt", [])}
        for g in d["en"].get("geschrapt", []):
            stub = {"id": g["id"], "num": g.get("num", ""), "annex": False, "weg": True, "st": "D",
                    "titel": {"en": g.get("title", ""), "nl": nl_weg.get(g["id"], {}).get("title", "")},
                    "door": [kort_celex(c) for c in g.get("door", [])], "en": [], "nl": []}
            plek = next((i for i, x in enumerate(eenheden) if x["id"] == g.get("na")), len(eenheden) - 1)
            eenheden.insert(plek + 1, stub)
        ow = {t: overwegingen(so[t]) for t in ("en", "nl")}
        # koppeling overwegingen-artikelen (bouw/overwegingen/<celex>.json): per eenheid de overwegingen die erbij horen
        kp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "overwegingen", h["celex"] + ".json")
        if os.path.exists(kp) and ow["en"]:
            per = {}
            for n, k in json.load(open(kp, encoding="utf-8"))["koppeling"].items():
                if n in ow["en"]:
                    for a in k["a"]:
                        per.setdefault(a, []).append(n)
            for e in eenheden:
                if per.get(e["id"]) and not e.get("weg"):
                    e["ow"] = sorted(per[e["id"]], key=lambda n: (int(re.sub(r"\D", "", n) or 0), n))
        # overwegingen van wijzigingsbesluiten (wijzigingsoverwegingen in de config): eigen nummering, apart van de
        # overwegingen van de hoofdtekst; koppeling met de artikelen van de geconsolideerde tekst in bouw/overwegingen/<celex>.json
        ow_wijz = []
        for c in (cfg.get("wijzigingsoverwegingen", []) if h["celex"] == cfg["hoofdtekst"] else []):
            sw = {t: soep(os.path.join(alle, f"{c}_{TAAL[t]}.xhtml")) for t in ("en", "nl")}
            oww = {t: overwegingen(sw[t]) for t in ("en", "nl")}
            if not oww["en"]:
                meldingen.append(f"LET OP: overwegingen van {c} niet gevonden in {alle}")
                continue
            kw = kort_celex(c)
            ow_wijz.append({"celex": c, "kort": kw, "naam": {t: naam_uit_celex(c, t) for t in ("en", "nl")},
                            "overwegingen": [{"n": n, "en": oww["en"].get(n, ""), "nl": oww["nl"].get(n, "")} for n in oww["en"]]})
            kpw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "overwegingen", c + ".json")
            perw = {}
            for n, k in (json.load(open(kpw, encoding="utf-8"))["koppeling"].items() if os.path.exists(kpw) else []):
                if n in oww["en"]:
                    for a in k["a"]:
                        perw.setdefault(a, []).append(n)
            for e in eenheden:
                if perw.get(e["id"]) and not e.get("weg"):
                    e.setdefault("owb", {})[kw] = sorted(perw[e["id"]], key=lambda n: (int(re.sub(r"\D", "", n) or 0), n))
        handelingen.append({
            "id": sleutel, "celex": h["celex"], "kort": kort.get(h["celex"]) or f"{jaar}/{int(nr)}",
            **({"kort_nl": cfg["kort_nl"][h["celex"]]} if h["celex"] in cfg.get("kort_nl", {}) else {}),
            "hoofd": h["celex"] in volgorde,
            "wijzigt": titel["en"].lower().startswith("amending"),
            "naam": naam, "titel": titel, "datum": datum,
            "onderwerp": {t: (cfg.get("onderwerp", {}).get(h["celex"]) or {}).get(t) or onderwerp(titel[t], t) for t in ("en", "nl")},
            "tekst": rec.get("tekst", h["celex"]), "geldt_vanaf": rec.get("geldt_vanaf"),
            "ontbreekt": [{"celex": c, "naam": {t: naam_uit_celex(c, t) for t in ("en", "nl")}} for c in (rec.get("ontbreekt") or [])
                          if c not in {x["celex"] for x in d.get("eigen", [])}],
            "eigen": [{"celex": x["celex"], "kort": kort_celex(x["celex"]), "naam": {t: naam_uit_celex(x["celex"], t) for t in ("en", "nl")},
                       "toepassing": x.get("toepassing"),
                       "toegepast": {t: x[t]["toegepast"] for t in ("en", "nl") if t in x},
                       "totaal": {t: x[t]["totaal"] for t in ("en", "nl") if t in x}} for x in d.get("eigen", [])],
            "indeling": {t: bij_indeling(indeling(s[t]), eenheden, d.get("koppen", {}).get(t, [])) for t in ("en", "nl")},
            "eenheden": eenheden, "begrippen": begrippen, "mist_nl": mist,
            # de Nederlandse bron heeft geen herkenbare artikelen (id art_1): test_tekst.py vergelijkt die artikelen niet, en de hulp zegt dat
            **({"nl_ongelezen": True} if s["nl"] and any(x["id"].startswith("art-") and x["nl"] for x in eenheden) and not s["nl"].find(id=re.compile(r"^art_")) else {}),
            "gewijzigd": any(x.get("st") in ("I", "R", "D", "C") for x in eenheden),
            "overwegingen": [{"n": n, "en": ow["en"].get(n, ""), "nl": ow["nl"].get(n, "")} for n in ow["en"]],
            **({"owWijz": ow_wijz} if ow_wijz else {}),
        })
        if mist:
            meldingen.append(f"{h['celex']}: geen Nederlandse tekst voor {', '.join(mist)}")
    grondslagen.koppel(handelingen, aanheffen, meldingen)
    if met_normen:
        etsi_normen.zet_normen(handelingen, meldingen, noten_bron)
    # ingangen: verwijzen naar een hoofdstuk, afdeling of hele handeling
    per_celex = {x["celex"]: x for x in handelingen}
    ingangen = []
    for ing in cfg.get("ingangen", []):
        delen = []
        for dl in ing["delen"]:
            x = per_celex.get(dl["celex"])
            if not x:
                meldingen.append(f"ingang: {dl['celex']} niet gevonden"); continue
            if "deel" in dl:
                ids = None
                for k in x["indeling"]["en"]:
                    if k["id"] == dl["deel"]:
                        ids = k["items"]
                if not ids:
                    meldingen.append(f"ingang: {dl['deel']} niet gevonden in {dl['celex']}"); continue
                delen.append({"h": x["id"], "deel": dl["deel"], "van": ids[0], "tot": ids[-1]})
            else:
                delen.append({"h": x["id"]})
        ingangen.append({"titel": ing["titel"], "uitleg": ing.get("uitleg", {}), "delen": delen})
    uit = {"titel": cfg.get("titel", {}), "opgehaald": register.get("opgehaald", ""),
           "handelingen": handelingen, "ingangen": ingangen}
    json.dump(uit, open(uitpad, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for m in meldingen:
        print("  melding:", m)
    print(f"Lezer: {len(handelingen)} handelingen, {sum(len(x['eenheden']) for x in handelingen)} eenheden, "
          f"{os.path.getsize(uitpad):,} bytes")

if __name__ == "__main__":
    main()
