#!/usr/bin/env python3
"""Welke uitvoeringshandelingen noemen een artikel van de hoofdtekst in hun aanhef als grondslag?

Alleen wat de aanhef letterlijk zegt: de zinnen "Gezien ..." / "Having regard to ..." vóór de overwegingen.
Een zin telt voor de wet die hij aan het begin noemt, als die als hoofdtekst op de pagina staat; de artikelen
staan na "met name" / "in particular". Engels en Nederlands moeten dezelfde artikelen geven; bij twijfel geen
koppeling en een melding. bouw/test_uitvoeringshandelingen.py controleert dit met eigen code.
"""
import re

EINDE = re.compile(r"([Ww]hereas|[Oo]verwegende|HAS ADOPTED|HAVE ADOPTED|HEEFT|HEBBEN)\b")   # hier houdt de aanhef op; kleine letter: 2022/480
# soort handeling aan het begin van de zin; het Nederlandse "Gezien" ontbreekt soms in de bron (2026/2099)
BEGIN = {"en": re.compile(r"^Having regard to (?:Council )?(?:(?:Delegated|Implementing) )?(Regulation|Directive)\b"),
         "nl": re.compile(r"^(?:Gezien )?(?:de )?(?:(?:Gedelegeerde |Uitvoerings)?([Vv]erordening|[Rr]ichtlijn))\b")}
NAMELIJK = {"en": re.compile(r"\bin particular\b"), "nl": re.compile(r"\bmet name\b")}
LATIJN = {w: chr(ord("a") + i) for i, w in enumerate(
    "bis ter quater quinquies sexies septies octies nonies decies undecies duodecies terdecies quaterdecies quindecies sexdecies".split())}

def aanhef(s):
    """De alinea's van de aanhef als platte tekst, zonder voetnootverwijzingen. [] als het einde niet te vinden is."""
    if not s:
        return []
    uit = []
    for p in s.find_all("p"):
        for a in p.find_all("a", href=re.compile(r"^#(E\d|ntr)")):
            a.decompose()
        t = re.sub(r"\s+", " ", p.get_text()).strip()
        if EINDE.match(t):
            return uit
        uit.append(t)
    return []

def wet_van(z, hoofd):
    """De hoofdtekst die een zin als eerste noemt, of None."""
    nr = re.search(r"\d+/\d+", z)
    return next((c for c in hoofd if nr and nr.group() in (f"{c[1:5]}/{int(c[6:])}", f"{int(c[6:])}/{c[1:5]}")), None)

def grondslagen_in(zinnen, taal, hoofd):
    """{celex hoofdtekst: letterlijke grondslag} uit de zinnen van een aanhef. Een wet die zonder "met name" /
    "in particular" wordt genoemd, krijgt geen grondslag."""
    uit = {}
    for z in zinnen:
        m = BEGIN[taal].match(z)
        c = wet_van(z, hoofd) if m else None
        if not c or c[5] != ("L" if m.group(1).lower() in ("directive", "richtlijn") else "R"):
            continue
        plekken = list(NAMELIJK[taal].finditer(z))
        if not plekken:
            continue
        g = z[plekken[-1].end():].strip(" ,;.")
        g = re.sub(r",? thereof$", "", g).strip(" ,;.")
        uit[c] = f"{uit[c]}; {g}" if c in uit else g
    return uit

def artikelen(g, taal):
    """De artikelnummers in een grondslag ("artikel 45 septies, leden 6 en 7" -> ["45f"]), of None als de vorm niet
    zeker te lezen is (geen artikel vooraan, een reeks "tot en met" / "to")."""
    uit = []
    for deel in g.split("; "):
        if taal == "en":
            if not re.match(r"Articles?\b", deel) or re.search(r"\d[a-z]*(\([^()]*\))*\s+to\s+(Article\s+)?\d", deel):
                return None
            # "paragraph 2", "points 1 and 3": geen artikelen; een nummer met haakjes erachter is dat wel
            t = re.sub(r"\b(?:paragraphs?|points?|Annex(?:es)?)\s+\d+[a-z]?(?![\w(])(?:\s*(?:,|and|or)\s*\d+[a-z]?(?![\w(]|\s*\())*", " ", deel)
            while re.search(r"\([^()]*\)", t):
                t = re.sub(r"\([^()]*\)", " ", t)
            uit += re.findall(r"\b\d+[a-z]{0,3}\b", t)
            continue
        if not re.match(r"(de )?artikel(en)?\b", deel) or "tot en met" in deel:
            return None
        w = re.findall(r"\d+[a-z]*|[a-z]+|,", deel)
        soort, meer, i = "art", False, 0
        while i < len(w):
            x = w[i]
            if x in ("artikel", "artikelen"):
                soort, meer = "art", x == "artikelen"
            elif x in ("lid", "leden", "punt", "punten", "alinea", "zin", "bijlage"):
                soort = "deel"
            elif x[0].isdigit():
                achter = LATIJN.get(w[i + 1]) if i + 1 < len(w) else None
                nr = x + (achter or "")
                i += 1 if achter else 0
                # "de artikelen 15, lid 3, en 24, lid 6": na ", en" of vóór ", lid" begint weer een artikel
                if soort == "art" or meer and (w[max(i - 2 - bool(achter), 0):i - bool(achter)] == [",", "en"]
                                               or w[i + 1:i + 2] == [","] and w[i + 2:i + 3] in (["lid"], ["leden"])):
                    uit.append(nr); soort = "art"
            i += 1
    return list(dict.fromkeys(uit))

def koppel(handelingen, aanheffen, meldingen):
    """Zet op elke andere handeling "grond" (per hoofdtekst de letterlijke grondslag in beide talen) en op elk
    artikel van de hoofdtekst "uh" (de handelingen die het noemen, in de volgorde van de pagina).
    aanheffen: {celex: {"en": [...], "nl": [...]}}.
    LET OP als de aanhef niet te lezen is, of als er na "met name" bij de hoofdtekst geen artikel zeker te lezen is.
    Noemt de aanhef de hoofdtekst niet, of zonder artikel, dan is er geen koppeling en een gewone melding."""
    hoofd = {h["celex"]: h for h in handelingen if h["hoofd"]}
    for h in handelingen:
        if h["hoofd"]:
            continue
        g = {t: grondslagen_in(aanheffen[h["celex"]][t], t, hoofd) for t in ("en", "nl")}
        for t in ("en", "nl"):
            zinnen = aanheffen[h["celex"]][t]
            if not zinnen:
                meldingen.append(f"LET OP: {h['celex']}: aanhef niet te lezen ({t})")
            for z in zinnen:   # de hoofdtekst met een artikel, in een zin die BEGIN niet kent
                if NAMELIJK[t].search(z) and wet_van(z, hoofd) and wet_van(z, hoofd) not in g[t]:
                    meldingen.append(f"LET OP: {h['celex']}: grondslag niet herkend ({t}): {z[:120]}")
        grond = {}
        for c, wet in hoofd.items():
            tekst = {t: g[t].get(c) for t in ("en", "nl")}
            if not any(tekst.values()):
                continue
            art = {t: artikelen(tekst[t], t) if tekst[t] else [] for t in ("en", "nl")}
            for t in ("en", "nl"):
                if tekst[t] and not art[t]:
                    meldingen.append(f"LET OP: {h['celex']}: grondslag niet zeker te lezen ({t}): {tekst[t]}")
                    art[t] = []
            anders = sorted(set(art["en"]) ^ set(art["nl"]))
            if anders:
                meldingen.append(f"LET OP: {h['celex']}: Engels en Nederlands noemen niet dezelfde artikelen "
                                 f"({', '.join(anders)}): {tekst['en']} | {tekst['nl']}")
            per = {e["id"]: e for e in wet["eenheden"] if not e.get("weg")}
            for a in art["en"]:
                if a not in art["nl"]:
                    continue
                e = per.get("art-" + a)
                if not e:
                    meldingen.append(f"LET OP: {h['celex']}: artikel {a} van {c} staat niet op de pagina")
                    continue
                e.setdefault("uh", []).append(h["id"])
                grond[wet["id"]] = tekst
        if grond:
            h["grond"] = grond
        elif all(aanheffen[h["celex"]].values()) and not any(g.values()):
            meldingen.append(f"{h['celex']}: de aanhef noemt geen artikel van de hoofdtekst als grondslag")
