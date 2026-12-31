#!/usr/bin/env python3
"""Welke normen noemt een handeling, in welke versie en waar? Van ETSI (lees) en van de andere organisaties (lees_ander).

Alleen wat de tekst van de pagina letterlijk zegt: titel, segmenten en tabellen van een eenheid, en de overwegingen. Een
vermelding zonder versie blijft zonder versie, ook als elders wel een versie staat; verschillende versies staan naast elkaar.
Titel en adres komen van de organisatie zelf (etsi_nazoeken.py). bouw/test_etsi.py controleert dit met eigen code.

handeling["normen"] = [{"n": "EN 319 142-1", "g": "etsi", "v": [{"v": "1.2.1" of "", "p": [{"u": "annex-I" of "rct-3" (het anker op de pagina),
    "k": {"en": 2, "nl": 2} (aantal vermeldingen), "r": {"en": "ETSI EN 319 142 -1 V1.2.1", ...} (de eerste vermelding, letterlijk),
    "z": {"en": 1} (zo vaak staat die tekst al eerder in de eenheid, als deel van een andere vermelding; ontbreekt bij 0)}]}]}]
Een taal die de norm of de versie daar niet noemt, ontbreekt in "k" en "r". Witruimte telt bij "z" als een spatie.
Een norm in een voetnoot die de lezer niet toont ({fn:5}), staat apart: "noot": 1 bij het anker van de verwijzing, zonder "r" en "z".
"g" is de groep, in de volgorde van GROEPEN. Alleen bij ISO en IEC heet een norm niet overal gelijk: "n" is dan "ISO 17065", ongeacht wat er
voor het nummer staat, met de naam uit de tekst erbij waar die anders is:
    "naam": {"en": "EN ISO/IEC 17065", "nl": "ISO/IEC EN 17065"} bij de norm: de eerste naam in deze handeling, per taal, als die niet "n" is;
    "naam" bij een vindplaats: de naam daar, per taal, als die niet de naam van de norm is.
"delen": {"en": "parts 1 to 5", "nl": "delen 1 tot en met 5"} bij een vindplaats: zo staat het daar achter de versie.
"""
import re

SOORT = r"(?:EN|TS|TR|ES|EG|SR|GS|GR)"
# "319 142", "319.142", "319142" en de tikfout "3191 22" (2024/2979 EN); deel "-1", " -1", "-4-1"
NR = r"(\d{3}[\s.]?\d{3}|\d{4}\s\d\d)(?!\d)((?:\s?[-‐‑–−]\d{1,2}(?![\d.]*\d))*)"
# "Europese Gemeenschap": vertaalfout voor EG in de Nederlandse EECC
NORM = re.compile(rf"(?<![\w/])(ETSI\s+)?(?:({SOORT})|(?<=ETSI )Europese Gemeenschap)\s*{NR}")
VERDER = re.compile(rf"\s*(?:,|,?\s(?:and|en|or|of))\s+{NR}")      # "EN 301 511 en 301 908-18": de soort loopt door
VERSIE = r"(\d+\.\d+\.\d+)(?![\d.]*\d)"
ACHTER = [re.compile(r"\s*\((?:[Vv]\.?\s?|[Vv]ersi(?:on|e)\s+)" + VERSIE + r"\)"),                 # "(V2.3.1)"
          re.compile(r"\s*,?\s*(?:[Vv]\.?\s?|[Vv]ersi(?:on|e)\s+)" + VERSIE),
          re.compile(r"\s+is\s+" + VERSIE + r"(?=\s*\()"),                                    # "The version number of ... is 1.3.1 (July 2008)"
          re.compile(r"\s[^\d.,;:()\[\]{}‘’“”„]{1,45}?\bversi(?:on|e)\s+" + VERSIE)]              # "has been updated to version 2.4.1"
# een noot of alinea die met de norm begint, dan de titel en aan het eind de versie: "{noot:1}EN 319 421 – ... Time Stamps, V1.3.1."
NOOTSLOT = re.compile(r"\s[–—]\s(?:(?!\d{3}[\s.]?\d{3}).)*?, V" + VERSIE)
# zonder "ETSI" ervoor alleen in de reeksen van ETSI zelf: EN 419 xxx is van CEN
REEKS = {"EN": "3", "TS": "1", "TR": "1", "ES": "2", "EG": "2"}
WEB = re.compile(r"https?://\S+|\ue010[^\ue011]*\ue011")              # adressen en namen van afbeeldingen
GETAL = re.compile(r"(?<![\d.,/])\d{3}[\s.]?\d{3}(?![\d/])")

# ---------- andere organisaties ----------
GROEPEN = ["etsi", "iso", "cen", "ietf", "itu", "nist", "openid", "w3c", "acm", "codes"]
CODES = {"3166", "4217", "8601", "639", "8859", "17442"}      # landen, valuta, datum en tijd, talen, tekens en LEI: onderaan
# namen zonder nummer: alleen deze, volledig. W3C: geen vaste naam in de huidige teksten, dus geen groep
OPENID = ["OpenID for Verifiable Credential Issuance", "OpenID for Verifiable Presentations"]
ACM = "Agreed Cryptographic Mechanisms"
STREEP = r"[-‐‑–−]"
DL = rf"(?:\s?{STREEP}(\d{{1,2}})(?![\d.]*\d))?"                     # deel: "-1", "–1"
# "18013-5-REQ-04", "18013-ADD-API-01": het nummer van een eis. "3166-ALPHA-2" niet
EIS = re.compile(rf"(?:{STREEP}\d{{1,2}})?[-_](?!AL(?:PH|F)A)[A-Z]{{2,}}[-_]")
JAAR = re.compile(r"(?:\s?:\s?|[;/])((?:19|20)\d\d)(?!\d)")            # ":2022", ": 2022", ";2012" (2024/2981), "/2012" (AVG)
DELEN = re.compile(r"\s*\(((?:parts|delen)\s\d+\s(?:to|tot\sen\smet)\s\d+)\)")
ISO = re.compile(rf"(?<![\w/.-])((?:EN[\s-]+)?(?:ISO|IEC)(?:[/:](?:IEC|IEEE|TS|TR|PAS))*(?:\s+(?:TS|TR|EN))?)(?:[\s-]norm(?:en)?|\s+standards?)?[\s-]+(\d{{3,5}})(?!\d)")
ISODEEL = re.compile(DL)
ISOVERDER = re.compile(r"\s+(?:and|en|or|of)\s+(\d{4,5})(?!\d)")      # "ISO/IEC 15408 and 18045" (2024/3144)
ISOEINDE = re.compile(r"\s*(?:$|[.;:)\]](?!\d)|,(?!\d)|(?:and|en|or|of)\s)")
REEKS_NA = re.compile(r"\s+series\b|-reeks\b")
REEKS_VOOR = re.compile(r"\b(?:normenreeks|reeks|series)\s+$")
REEKS_VERDER = re.compile(r"\s+and\s+the\s+ISO(?:/IEC)?\s+\d+\s+series\b")   # "the ISO/IEC 27000 and the ISO/IEC 20000 series"
# EN van CEN en CENELEC: vijf cijfers, of zes die met 4 beginnen (EN 3xx xxx is van ETSI). "LEDEN 1 EN 20000": voegwoord
CEN = re.compile(rf"(?<![\w/.-])(?<!\d\s)(?:(?:CEN|CENELEC)[\s/]+)?(?:EN[\s-]+(4\d\d\s?\d{{3}}|\d{{5}})|(?:CEN|CLC|CENELEC)(?:/(?:CLC|CENELEC))?/(TS|TR)\s+(\d\d\d\s?\d{{3}}|\d{{5}})|(TS)\s+(419\s?\d{{3}}))(?![\d]|\s\d{{3}}(?!\d)){DL}")
CENVERDER = re.compile(rf"(?:\s+[Pp]art\s+\d+)?\s+(?:and|en|or|of)\s+(4\d\d\s?\d{{3}})(?!\d){DL}")   # "EN 419 211 Part 5 and 419 211 Part 6"
RFC = re.compile(r"(?<![\w/.-])(?:(?:IETF\s+)?RFC[\s-]?|\([‘'“\"„]?RFC[’'”\"]?\)\s+|IETF\s+(?!(?:19|20)\d\d\b))(\d{3,5})(?!\.?\d)")
ITU = re.compile(r"(?<![\w/.-])ITU-T\s+(?:(?:Recommendation|Rec\.?|Aanbeveling)\s+)?([A-Z])\.(\d{1,4}(?:\.\d+)?)(?!\d)")
FIPS = re.compile(rf"(?<![\w/.-])FIPS[\s-]+(?:PUB[\s-]+)?(\d{{3}})(?:{STREEP}(\d{{1,2}}))?(?!\d)(?:\s?\(((?:19|20)\d\d)\))?")   # "FIPS-140-2level 3" (2025/1569)
NAAM = re.compile("|".join(re.escape(x).replace(r"\ ", r"\s+") for x in OPENID) + r"|" + ACM.replace(" ", r"\s+"))
NAAMVERSIE = {"openid": re.compile(r"\s+[vV]?(\d+\.\d+)(?![\d.]*\d)"), "acm": re.compile(r"\s*[,(]?\s*(?:version|versie)\s+(\d+(?:\.\d+)*)")}
# een organisatie met een getal erachter dat niet is herkend: in het bouwverslag. Bekende niet-normen niet
TWIJFEL = re.compile(r"(?<![\w/-])(?:prEN|ISO|IEC|IEEE|CEN|CENELEC|CLC|CWA|IETF|RFC|FIPS|NIST|ITU|W3C|OpenID|EN(?=\s\d{4}))(?![a-z])[^.;,()\n]{0,14}?\d[\w-]*")
GEEN = re.compile(r"NIST\sP-\d|ISO/IEC(?:\s\d+(?:-\d+)?-|_)|\S*mdoc|OpenID4V")

def vlak(t):
    return re.sub(r"\s+", " ", t)

def wis(t, a, b):
    """t zonder de tekens a tot b, met alle andere tekens op hun plaats."""
    return t[:a] + "\ue000" * (b - a) + t[b:]

def lees_ander(t):
    """De normen van andere organisaties dan ETSI in een tekst (zonder de vermeldingen van ETSI) als [(nummer, versie of "", begin, eind,
    groep, naam zoals in de tekst, "parts 1 to 5" of "")], en wat op een norm lijkt maar niet zeker is."""
    t = WEB.sub(lambda m: "\ue000" * len(m.group()), t)
    uit = []
    def neem(n, v, a, b, g, naam=None, delen=""):
        nonlocal t
        uit.append((n, v, a, b, g, naam or n, delen))
        t = wis(t, a, b)
    i = 0
    while (m := ISO.search(t, i)):
        voor, nr, begin, i = m.group(1), m.group(2), m.start(), m.end()
        if EIS.match(t, i) or re.fullmatch(r"(?:19|20)\d\d", nr):
            continue
        voor = re.sub(r"\s+", " ", re.sub(r"^EN[\s-]+", "EN ", voor)).replace(":", "/")
        while nr:
            d = ISODEEL.match(t, i)
            deel, i = d.group(1), d.end()
            j = JAAR.match(t, i)
            v, i = (j.group(1), j.end()) if j else ("", i)
            nummer, dl, g = nr + (f"-{deel}" if deel else ""), "", "codes" if nr in CODES else "iso"
            if j and (d := DELEN.match(t, i)):
                dl = vlak(d.group(1))
            r = REEKS_NA.match(t, i)
            if not deel and not v and (r or REEKS_VOOR.search(t, 0, begin) or nr.endswith("000") and REEKS_VERDER.match(t, i)):
                i = r.end() if r else i
                neem(f"ISO {nr} reeks", "", begin, i, g, f"{voor} {nr} reeks")
            else:
                neem(f"ISO {nummer}", v, begin, i, g, f"{voor} {nummer}", dl)
            # alleen verder als het tweede getal een los nummer is: niet "ISO 3166 and 1500 euros"
            m, nr = ISOVERDER.match(t, i), None
            if m and not re.fullmatch(r"(?:19|20)\d\d", m.group(1)):
                d = ISODEEL.match(t, m.end())
                j = JAAR.match(t, d.end())
                if ISOEINDE.match(t, (j or d).end()):
                    nr, begin, i = m.group(1), m.start(1), m.end()
    for m in CEN.finditer(t):
        cijfers, soort = re.sub(r"\D", "", m.group(1) or m.group(3) or m.group(5)), "EN" if m.group(1) else "CEN/" + (m.group(2) or m.group(4))
        begin, eind, deel = m.start(), m.end(), m.group(6)
        while m:
            j = JAAR.match(t, eind)
            eind = j.end() if j else eind
            neem(f"{soort} {cijfers}" + (f"-{deel}" if deel else ""), j.group(1) if j else "", begin, eind, "cen")
            m = CENVERDER.match(t, eind) if len(cijfers) == 6 else None
            if m:
                cijfers, begin, eind, deel = re.sub(r"\D", "", m.group(1)), m.start(1), m.end(), m.group(2)
    for m in RFC.finditer(t):
        neem(f"RFC {m.group(1)}", "", m.start(), m.end(), "ietf")
    for m in ITU.finditer(t):
        neem(f"ITU-T {m.group(1)}.{m.group(2)}", "", m.start(), m.end(), "itu")
    for m in FIPS.finditer(t):
        neem(f"FIPS {m.group(1)}" + (f"-{m.group(2)}" if m.group(2) else ""), m.group(3) or "", m.start(), m.end(), "nist")
    for m in NAAM.finditer(t):
        n = vlak(m.group())
        g = "acm" if n == ACM else "openid"
        v = NAAMVERSIE[g].match(t, m.end())
        neem(n, v.group(1) if v else "", m.start(), v.end() if v else m.end(), g)
    return sorted(uit, key=lambda x: x[2]), [vlak(m.group()) for m in TWIJFEL.finditer(t) if not GEEN.match(m.group())]

def lees_alle(t):
    """Alle normen in een tekst, zoals lees_ander(), de getallen en nummers die geen norm van ETSI zijn (zie lees) en de twijfel."""
    etsi, rest = lees(t)
    for _, _, a, b in etsi:
        t = wis(t, a, b)
    ander, twijfel = lees_ander(t)
    rest = [(g, a) for g, a in rest if not any(x[2] <= a < x[3] for x in ander)]
    return sorted([(*x, "etsi", x[0], "") for x in etsi] + ander, key=lambda x: x[2]), rest, twijfel

def lees(t):
    """De vermeldingen in een tekst als [(nummer, versie of "", begin, eind)], en de getallen van dezelfde vorm die geen
    ETSI-norm zijn."""
    t = WEB.sub(lambda m: "\ue000" * len(m.group()), t)
    uit, rest, i = [], [], 0
    while (m := NORM.search(t, i)):
        soort, i = m.group(2) or "EG", m.end()
        cijfers = re.sub(r"\D", "", m.group(3))
        if cijfers[0] == "4" or not m.group(1) and REEKS.get(soort) != cijfers[0]:
            i = m.start(3)
            t = t[:i] + "\ue000" * len(m.group(3)) + t[i + len(m.group(3)):]
            rest.append((m.group(), m.start()))
            continue
        begin = m.start()
        while m:
            cijfers, deel = re.sub(r"\D", "", m.group(m.lastindex - 1)), re.findall(r"\d+", m.group(m.lastindex))
            n = f"{soort} {cijfers[:3]} {cijfers[3:]}" + "".join("-" + d for d in deel)
            v = next((x for x in (p.match(t, i) for p in ACHTER) if x), None)
            if not v and re.fullmatch(r"\s*(?:\{noot:\d+\}\s*)?", t[:begin]):
                v = NOOTSLOT.match(t, i)
            uit.append((n, v.group(1) if v else "", begin, v.end() if v else i))
            i = v.end() if v else i
            m = VERDER.match(t, i)
            if m:
                begin, i = m.start(1), m.end()
    for g in GETAL.finditer(t):
        if not any(a <= g.start() < b for _, _, a, b in uit):
            rest.append((g.group(), g.start()))
    return uit, rest

def stukken(titel, paras):
    """De teksten van een eenheid zoals de pagina ze toont, zonder geschrapte leden."""
    yield titel or ""
    for p in paras or []:
        if p.get("k") == "x":
            continue
        for sg in (s for blok in p.get("b", []) for s in blok):
            if sg.get("tabel"):
                yield from (c for rij in sg["tabel"] for c in rij if c)
            else:
                yield sg.get("t", "")

def plekken(h):
    """(anker, {taal: teksten}) van elke overweging en eenheid, in de volgorde van de pagina."""
    for wijz, ows in [("", h["overwegingen"])] + [(w["kort"].replace("/", "-") + "-", w["overwegingen"]) for w in h.get("owWijz", [])]:
        for o in ows:
            yield f"rct-{wijz}{o['n']}", {t: [o[t]] for t in ("en", "nl")}
    for e in h["eenheden"]:
        if not e.get("weg"):
            yield e["id"], {t: list(stukken(e["titel"].get(t), e[t])) for t in ("en", "nl")}

def voetnoten(s):
    """De voetnoten in de bron (soep) als [(nummer, tekst, anker van de overweging waar de verwijzing staat, of "")]."""
    uit = []
    for a in s.select("p.footnote a[id], p.oj-note a[id], p.note a[id]") if s else []:
        ref = s.find("a", href="#" + a["id"])
        if not ref or not re.fullmatch(r"\s*\(?\s*\d+\s*\)?\s*", a.get_text()):
            continue
        ow = ref.find_parent("div", id=re.compile(r"^rct_\d+$"))
        p = a.find_parent("p").get_text()
        uit.append((re.search(r"\d+", a.get_text()).group(), re.sub(r"^\s*\(?\s*\d+\s*\)?\s*", "", p), "rct-" + ow["id"][4:] if ow else ""))
    return uit

def verborgen(u, delen, noten, meldingen, waar):
    """De normen uit voetnoten waarnaar deze eenheid of overweging verwijst en die de lezer niet toont. noten: zie voetnoten().
    Het nummer van een voetnoot kan vaker voorkomen; noemt dan maar een deel een norm, dan is niet zeker welke het is: LET OP."""
    if u.startswith("rct-"):
        teksten = [t for _, t, a in noten if a == u]
    else:
        teksten = []
        for nr in dict.fromkeys(re.findall(r"\{fn:(\d+)\}", "\n".join(delen))):
            kan = [t for n, t, a in noten if n == nr and not a]
            if len(kan) > 1 and any(lees_alle(t)[0] for t in kan):
                meldingen.append(f"LET OP: {waar} {u}: voetnoot {nr} staat {len(kan)} keer in de bron, normen daaruit niet opgenomen")
            elif kan:
                teksten.append(kan[0])
    return [x for t in teksten for x in lees_alle(t)[0]]

def groep(n):
    """De groep van een nummer zoals het in de gegevens staat."""
    if n.startswith("ISO "):
        return "codes" if re.search(r"\d+", n).group() in CODES else "iso"
    if n in (ACM, *OPENID):
        return "acm" if n == ACM else "openid"
    if n.startswith(("CEN/", "CLC/")) or re.match(r"EN (?:\d{5}|4\d{5})(?!\d)", n):
        return "cen"
    return {"RFC": "ietf", "ITU-T": "itu", "FIPS": "nist"}.get(n.split(" ", 1)[0], "etsi")

def volgorde(n):
    """Per groep, daarbinnen op nummer; ETSI en CEN eerst op soort."""
    g, cijfers = groep(n), [int(x) for x in re.findall(r"\d+", n)]
    return GROEPEN.index(g), "" if g in ("iso", "codes") else re.split(r"\s?\d", n)[0], cijfers, n

def zelfde_norm(hier):
    """Heet een norm op dezelfde plek in de ene taal anders dan in de andere, dan is het er een: "EN 17065:2012" is dan ISO 17065, en
    "ISO/IEC 27000" naast "ISO/IEC 27000 series" is de reeks. hier: {taal: [vermelding, zie lees_ander]}."""
    uit = {t: [] for t in hier}
    for t, l in hier.items():
        ander = {x[:2] for a, y in hier.items() if a != t for x in y}
        for x in l:
            n = x[0]
            zo = "ISO " + n[3:] if n.startswith("EN ") and x[4] == "cen" else n + " reeks" if n.startswith("ISO ") and not x[1] else None
            if zo and (zo, x[1]) in ander and x[:2] not in ander:
                x = (zo, x[1], *x[2:4], groep(zo), *x[5:])
            uit[t].append(x)
    return uit

def zet_normen(handelingen, meldingen, noten):
    """Zet "normen" op elke handeling die een norm noemt. LET OP als een nummer of versie op een plek maar in een taal staat.
    noten: {celex: {taal: {"tekst": voetnoten van de getoonde tekst, "ow": die van de overwegingen}}}."""
    for h in handelingen:
        per, overig, namen, onzeker = {}, {}, {}, {}
        for u, tekst in plekken(h):
            hier, onder, gevonden, noot = {}, {}, {}, {}
            for t, delen in tekst.items():
                gevonden[t], begin = [], 0
                for d in delen:
                    er, rest, twijfel = lees_alle(d)
                    gevonden[t] += [(*x[:2], begin + x[2], begin + x[3], *x[4:]) for x in er]
                    for g, a in rest:
                        overig[vlak(d[max(0, a - 12):a + len(g)])] = g[0].isalpha()
                    for x in twijfel:
                        onzeker.setdefault(x, f"{u} {t}")
                    begin += len(d) + 1
                noot[t] = verborgen(u, delen, noten.get(h["celex"], {}).get(t, {}).get("ow" if u.startswith("rct-") else "tekst", []), meldingen, f"{h['celex']} {t}")
            for t, l in zelfde_norm(gevonden).items():
                plat = "\n".join(tekst[t])
                for n, v, a, b, g, naam, dl in l:
                    p = hier.setdefault((n, v), {"u": u, "k": {}, "r": {}, "z": {}})
                    p["k"][t] = p["k"].get(t, 0) + 1
                    if t not in p["r"]:
                        p["r"][t] = plat[a:b]
                        if (eerder := vlak(plat[:a]).count(vlak(plat[a:b]))):
                            p["z"][t] = eerder
                    if dl:
                        p.setdefault("delen", {}).setdefault(t, dl)
                    p.setdefault("naam", {}).setdefault(t, naam)
            for t, l in zelfde_norm(noot).items():
                for n, v, a, b, g, naam, dl in l:
                    p = onder.setdefault((n, v), {"u": u, "k": {}, "noot": 1})
                    p["k"][t] = p["k"].get(t, 0) + 1
                    p.setdefault("naam", {}).setdefault(t, naam)
            for (n, v), p in [*hier.items(), *onder.items()]:
                for t, ander in (("en", "nl"), ("nl", "en")):
                    if t not in p["k"]:
                        meldingen.append(f"LET OP: {h['celex']} {u}: alleen {'Engels' if ander == 'en' else 'Nederlands'} noemt {n} "
                                         f"{'versie ' + v if v else 'zonder versie'}: {p['r'][ander] if 'r' in p else '(voetnoot)'}")
                for t, naam in p["naam"].items():
                    p["naam"][t] = naam = re.sub(r" (\d+) reeks$", r" \1 series" if t == "en" else r" \1-reeks", naam)
                    namen.setdefault(n, {}).setdefault(t, naam)
                if not p.get("z", True):
                    del p["z"]
                per.setdefault(n, {}).setdefault(v, []).append(p)
        for n, x in namen.items():
            for p in (p for l in per[n].values() for p in l):
                p["naam"] = {t: y for t, y in p["naam"].items() if y != x[t]}
                if not p["naam"]:
                    del p["naam"]
            # een taal die de norm in deze handeling nergens noemt: de naam uit de andere taal
            namen[n] = {t: y for t in ("en", "nl") if (y := x.get(t) or next(iter(x.values()))) != n}
        if per:
            h["normen"] = [{"n": n, "g": groep(n), **({"naam": namen[n]} if namen[n] else {}),
                            "v": [{"v": v, "p": per[n][v]} for v in sorted(per[n], key=lambda v: (not v, [int(x) for x in v.split(".") if x]))]}
                           for n in sorted(per, key=volgorde)]
        # losse getallen (bedragen) alleen bij een handeling die ETSI-normen noemt
        overig = [x for x, soort in sorted(overig.items()) if soort or any(groep(n) == "etsi" for n in per)]
        if overig:
            meldingen.append(f"{h['celex']}: geen ETSI-norm: " + "; ".join(overig))
        if onzeker:
            meldingen.append(f"{h['celex']}: lijkt op een norm, niet getoond: " + "; ".join(f"{x} ({p})" for x, p in sorted(onzeker.items())))

def genoemd(w):
    """{nummer: de versies ("" = zonder versie)} in een leesversie."""
    uit = {}
    for h in w["handelingen"]:
        for x in h.get("normen", []):
            uit.setdefault(x["n"], set()).update(v["v"] for v in x["v"])
    return uit

def adressen(w, bekend):
    """Het blok "normen" van de pagina: groep, titel en adres per nummer en per versie, voor zover ze in etsi_bekend.json staan.
    Het adres zonder versie is bij ISO dat van een uitgave: "jaar" zegt welke, als etsi_bekend.json dat adres ook bij een jaartal heeft."""
    def rij(x):
        return {k: x[k] for k in ("titel", "url") if x.get(k)}
    uit = {}
    for n, versies in sorted(genoemd(w).items(), key=lambda x: volgorde(x[0])):
        b = bekend.get(n) or {}
        jaar = next((v for v, x in (b.get("v") or {}).items() if x and x["url"] and x["url"] == b.get("url")), None) if groep(n) in ("iso", "codes") else None
        uit[n] = {"g": groep(n), **rij(b), **({"jaar": jaar} if jaar else {}), "v": {v: rij((b.get("v") or {}).get(v) or {}) for v in sorted(versies - {""})}}
    return uit
