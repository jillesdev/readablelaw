#!/usr/bin/env python3
"""Zet op de eIDAS-pagina de gedefinieerde begrippen in de tekst: <span data-def="r12">trust service</span>.

De sleutel is de plaats in defs.json: r12 is begrip 12 van de verordening, e3 begrip 3 van de handeling zelf (per taal). app.js
maakt er de stippellijn met popup van. De herkenning is dezelfde als in de algemene lezer (definities.py). Per lid de eerste zekere
keer; niet in tabellen, koppen, links en de oude tekst van 2014. In een uitvoeringshandeling gaan de eigen begrippen voor; een
begrip van de verordening van een woord ("user") vervalt daar als de handeling zelf een soort daarvan definieert ("wallet user").
Wordt aangeroepen aan het eind van handelingen_naar_interface.py, na verwezen_vanuit.py. Leest en schrijft data.json, nl.json,
struct.json en cons.json in UITMAP; het ARF-tabblad (geen wettekst) markeert app.js zelf.
"""
import html, json, os, re
import definities
from definities import TALEN

TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*)>|&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);")
BLOK = {"p", "div", "li", "td", "th", "tr", "table", "thead", "tbody", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "br"}
NIET = {"td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "code", "pre", "del", "button"}     # hierin geen begrippen
NIETKLAS = re.compile(r'class="(?:[^"]* )?(?:pl|amsum|amrow|atitle|delnote|note)(?: [^"]*)?"')

class Stuk(definities.Plat):
    """Een alinea uit html als gewone tekst, met per teken het begin en eind in de html."""
    def __init__(s):
        s.t, s.plek, s.eind, s.noten, s.dicht = "", [], [], [], []
    def erbij(s, tekst, plek, eind):
        s.t += tekst; s.plek += plek; s.eind += eind
    def einde(s, e):
        return s.eind[e - 1]

def stukken(h):
    """De alinea's in een stuk html (leeg stuk html: geen)."""
    uit, nu, niet, link, sup, i = [], Stuk(), [], None, 0, 0
    open_ = []
    def tekst(a, b):
        if a < b and not sup and not niet:
            nu.erbij(h[a:b].replace("\xa0", " "), list(range(a, b)), list(range(a + 1, b + 1)))
    for m in TAG.finditer(h):
        tekst(i, m.start()); i = m.end()
        if m.group(2) is None:
            if not sup and not niet:
                k = html.unescape(m.group(0)).replace("\xa0", " ")
                nu.erbij(k, [m.start()] * len(k), [m.end()] * len(k))
            continue
        sluit, naam, attr = m.group(1), m.group(2).lower(), m.group(3)
        if naam in BLOK and not niet:
            if nu.t.strip():
                uit.append(nu)
            nu = Stuk()
        if naam in ("br", "img", "hr", "col") or attr.endswith("/"):
            continue
        if not sluit:
            open_.append(naam)
            if niet or naam in NIET or NIETKLAS.search(attr):
                niet.append(naam)
            elif naam == "sup":
                sup += 1; nu.noten.append(len(nu.t))
            elif naam == "a":
                link = len(nu.t)
        else:
            if niet:
                niet.pop()
            elif naam == "sup":
                sup = max(0, sup - 1)
            elif naam == "a" and link is not None:
                nu.dicht.append((link, len(nu.t))); link = None
    tekst(i, len(h))
    if nu.t.strip():
        uit.append(nu)
    return uit

def paren(en, nl, geldt=None, **vast):
    """De begrippen van een lijst uit defs.json, Engels en Nederlands bij elkaar op volgorde (die is in beide talen gelijk)."""
    uit = []
    for i in range(max(len(en), len(nl))):
        d = dict(vast, k=i, geldt=geldt)
        for t, l in (("en", en), ("nl", nl)):
            if i < len(l):
                d[t] = l[i]["t"]
        uit.append(d)
    return uit

BEGIN = re.compile(r"\s*(?:\(?\w{1,4}[.)]\s*)?[‘“„\"]([^’”\"]{2,220})[’”\"]")

EIDAS = definities.zelf_nummers("32014R0910", "32024R1183")

class Zetter:
    def __init__(s, eigen, reg, wet, soort, zelf=()):
        """eigen: paren van de handeling zelf; reg: die van de verordening (leeg op de pagina van de verordening zelf)."""
        def soortvan(r):     # het hoofdwoord van een eigen begrip is dit begrip van de verordening
            for d in eigen:
                for t in TALEN:
                    if r.get(t) and " " not in r[t] and d.get(t):
                        ws = d[t].lower().split(" ")
                        k = next((i for i, w in enumerate(ws) if i and definities.VOORZETSEL[t].match(w)), len(ws))
                        if ws[k - 1].endswith(r[t].lower()) and ws != [r[t].lower()]:
                            return True
            return False
        namen = {t: {d[t].lower() for d in eigen if d.get(t)} for t in TALEN}
        s.defs = [dict(d, k=(soort, d["k"]), bron=soort, wet=wet) for d in eigen]
        s.defs += [dict(r, k=("r", r["k"]), bron="r", wet="eidas") for r in reg if not soortvan(r) and not any(r.get(t) and r[t].lower() in namen[t] for t in TALEN)]
        s.lijst, s.n = definities.Lijst(s.defs, zelf), 0

    def zet(s, paar, eigen=None):
        """paar: {"en": [(houder, veld), ...], "nl": ...}, samen een lid. eigen: het nummer van het begrip dat hier wordt gedefinieerd
        (-1: geen), of None in een bijlage: elke alinea is daar een lid en de definities staan er tussen.
        Tellen de talen niet evenveel alinea's, dan alleen begrippen van meer woorden."""
        st = {t: [(h, v, x) for h, v in rij for x in stukken(h[v])] for t, rij in paar.items() if rij}
        if eigen is None and any(definities.wijzigt_andere_wet("", [x.t for h, v, x in rij], t, s.lijst.zelf) for t, rij in st.items()):
            return          # een bijlage met nieuwe tekst voor een andere handeling
        eig = {}
        for t, rij in st.items():
            nu, per = [], {}           # nu: de definities waar we in zitten, met hun diepte (2015/1502: "(2) ... (a) ...")
            for j, (h, v, x) in enumerate(rij):
                m = BEGIN.match(x.t)
                if eigen is None:
                    pt = re.search(r'class="pt d(\d)[^>]*>(?:<span class="pl">[^<]*</span>)?<div>[^<]*$', h[v][:x.plek[0]])
                    diep = int(pt.group(1)) if pt else 0
                    nu = [y for y in nu if y[0] < diep]
                    if m:
                        nu.append((diep, s.lijst.per[t].get(definities._klein(m.group(1)))))
                    per[j] = {y[1] for y in nu}
                else:
                    if m and not nu:
                        nu = [(0, s.lijst.per[t].get(definities._klein(m.group(1))))]
                    per[j] = {eigen} | {y[1] for y in nu}
            eig[t] = per
        r = definities.markeer(s.lijst, {t: [x for h, v, x in rij] for t, rij in st.items()}, eig)
        gelijk = len(st) == 2 and len(st["en"]) == len(st["nl"])
        for t, rij in st.items():
            gezien, per = set(), {}
            for (h, v, x), marks in zip(rij, r[t]):
                if eigen is None:
                    gezien = set()
                for b, e, k in marks:
                    d = next(d for d in s.defs if d["k"] == k)
                    if k in gezien or "<" in h[v][b:e] or not gelijk and " " not in d[t]:
                        continue
                    gezien.add(k)
                    per.setdefault((id(h), v), (h, v, []))[2].append((b, e, f"{k[0]}{k[1]}"))
            for h, v, ms in per.values():
                x = h[v]
                for b, e, k in sorted(ms, reverse=True):
                    x = f'{x[:b]}<span data-def="{k}">{x[b:e]}</span>{x[e:]}'
                h[v] = x; s.n += len(ms)

def overwegingen(h):
    """(nummer, begin, eind) van elke overweging in de aanhef van een uitvoeringshandeling."""
    return [(m.group(1), m.start(), m.end()) for m in re.finditer(r"<p>\s*(?:<strong>)?\((\d+)\)(?:</strong>)?\s.*?</p>", h, re.S)]

def lid(segs):
    return [(x, "h") for x in segs if not x.get("del") and x.get("h")]

def maak(bron, uit):
    def lees(naam, map_=uit):
        return json.load(open(os.path.join(map_, naam + ".json"), encoding="utf-8"))
    data, nl, S, C, D = lees("data"), lees("nl"), lees("struct"), lees("cons"), lees("defs", bron)
    reg = paren(D["reg"]["en"], D["reg"]["nl"])
    z = Zetter(reg, [], "eidas", "r", EIDAS)
    nummer = {x["id"]: i for i, x in enumerate(D["reg"]["en"])}
    for u in data["units"]:
        N = nl["cons"].get(u["id"]) or {"groups": [], "rows": []}
        for i, p in enumerate(u["paras"]):
            if p.get("k") == "x":
                continue
            g = N["groups"][N["rows"][i]] if N.get("ok") else N["groups"][i] if len(N["groups"]) == len(u["paras"]) else None
            z.zet({"en": lid([x for b in p["b"] for x in b]), "nl": lid(g["segs"]) if g else []}, nummer.get(p.get("id"), -1) if p.get("k") == "d" else -1)
        if not N.get("ok") and len(N["groups"]) != len(u["paras"]):
            for g in N["groups"]:
                z.zet({"nl": lid(g["segs"])}, -1)
    n = {"verordening": z.n, "handelingen": 0}
    for did in S:
        eigen = D["docs"].get(did) or {"en": [], "nl": []}
        wet = did[4:]
        zelf = EIDAS | definities._nummers(wet.replace("-", "/"))
        for blok in (S, C):
            if did not in blok:
                continue
            en, ned = blok[did]["en"], blok[did]["nl"]
            # "for the purposes of this Annex": de eigen begrippen alleen in de bijlagen
            alleen = any(x["k"] == "raw" and re.search(r"[Ff]or the purposes? of this Annex|toepassing van deze bijlage", x["h"]) for x in en + ned)
            eig = paren(eigen["en"], eigen["nl"])
            buiten, binnen = Zetter([] if alleen else eig, reg, wet, "e", zelf), Zetter(eig, reg, wet, "e", zelf)
            for a, b in zip(en, ned):
                bijlage = a["k"] == "raw" and re.search(r'id="[^"]*-annex', a["h"])
                w = binnen if bijlage else buiten
                if a["k"] == "raw":
                    ow = [[], []]
                    for j, x in enumerate((a, b)):
                        ow[j] = overwegingen(x["h"]) if not bijlage else []
                    if ow[0] and [o[0] for o in ow[0]] == [o[0] for o in ow[1]]:      # overwegingen: elk een eigen paar
                        delen = [[], []]
                        for j, x in enumerate((a, b)):
                            i = 0
                            for _, x0, x1 in ow[j]:
                                delen[j] += [{"h": x["h"][i:x0]}, {"h": x["h"][x0:x1]}]; i = x1
                            delen[j].append({"h": x["h"][i:]})
                        for i in range(1, len(delen[0]), 2):
                            w.zet({"en": [(delen[0][i], "h")], "nl": [(delen[1][i], "h")]}, -1)
                        for j, x in enumerate((a, b)):
                            x["h"] = "".join(o["h"] for o in delen[j])
                    elif bijlage:
                        w.zet({"en": [(a, "h")], "nl": [(b, "h")]})
                    continue
                if any(definities.wijzigt_andere_wet(x.get("title") or "", [re.sub("<[^>]+>", "", s["h"]) for q in x["paras"] for s in q["segs"] if s.get("h")], t, zelf) for t, x in (("en", a), ("nl", b))):
                    continue
                gelijk = len(a["paras"]) == len(b["paras"])
                for i in range(max(len(a["paras"]), len(b["paras"]))):
                    if gelijk:
                        w.zet({"en": lid(a["paras"][i]["segs"]), "nl": lid(b["paras"][i]["segs"])}, -1)
                    else:
                        for t, x in (("en", a), ("nl", b)):
                            if i < len(x["paras"]):
                                w.zet({t: lid(x["paras"][i]["segs"])}, -1)
            n["handelingen"] += buiten.n + binnen.n
    for naam, blok in (("data", data), ("nl", nl), ("struct", S), ("cons", C)):
        open(os.path.join(uit, naam + ".json"), "w", encoding="utf-8").write(json.dumps(blok, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    print(f"Begrippen gemarkeerd: {n['verordening']} in de verordening, {n['handelingen']} in de uitvoeringshandelingen")
