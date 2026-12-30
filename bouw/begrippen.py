#!/usr/bin/env python3
"""Begrippenkaart: welke wet neemt welk begrip over van een andere wet, en welke begrippen meer wetten elk zelf definiëren.

Gebruik: python3 bouw/begrippen.py   (na de leesversies, vóór site.py; site.py roept het aan)
Leest de begrippen uit site/<map>/index.html van de openbare leesversies van de algemene lezer (alleen de hoofdtekst,
de lijst "begrippen" die naar_lezer.begrippen_van maakt) en schrijft site/begrippen.json:
  {"wetten": [{m, afk, kleur}] (voor de definitiepopup in de lezer),
   "begrippen": [{"en", "nl", "ook", "defs": [{m, a, w, wn, t, tn, van}]}],   ook = andere vormen (enkelvoud of meervoud)   m = map van de wet, a = anker op die pagina,
                                                                       w/wn = vindplaats (en/nl), t/tn = definitie (ingekort),
                                                                       van = overgenomen uit: {h (handeling zoals in de tekst),
                                                                       c (CELEX), m (map, als de wet op de site staat), na, p, a,
                                                                       s "v" bij "referred to in"}
   "bronnen": [{h, c, m, n}]}                                          per bron: hoeveel definities ernaar verwijzen
Een definitie is overgenomen als de tekst zegt dat het begrip de betekenis heeft uit een andere handeling ("as defined
in", "within the meaning of", "has the meaning given", "referred to in"), met de naam van die handeling erbij. Op de
kaart staan alleen begrippen die in meer dan één wet voorkomen of die zijn overgenomen. Alleen de Engelse tekst bepaalt
wat overgenomen is; de Nederlandse term en tekst komen mee voor de weergave.
"""
import json, os, re
from collections import Counter, defaultdict

import links
from links import FN
from verwijzingen import gegevens, HOOFD, SITE

OVERNAME = re.compile(r"\b(as defined in|within the meaning of|has the (?:same )?meaning (?:given|assigned|set out|attributed)[^.;]{0,20}? (?:in|by)|have the (?:same )?meaning (?:given|assigned|set out)[^.;]{0,20}? (?:in|by)|as referred to in|referred to in|defined in)\b")
ARTIKEL = re.compile(r"\bArticles? (\d+[a-z]?)")
PUNT = re.compile(r"\bpoints? \(?(\d+[a-z]?|[a-z]{1,3})\)?")
KAAL = re.compile(r"[-]")       # merktekens voor links en afbeeldingen uit de bouwstraat

def kort(t, n=320):
    t = re.sub(r"\s+", " ", KAAL.sub("", FN.sub("", t or ""))).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

def segs(u, b, taal):
    """Zelfde als defSegs in lezer.js: een eigen alinea (k 'd'), of een punt binnen een lid met de punten eronder."""
    ps = u.get(taal) or []
    if b.get("si") is None:
        p = next((x for x in ps if x.get("k") == "d" and x.get("n") == b.get("n")), None)
        return [s for blok in p["b"] for s in blok] if p else []
    if b["pi"] >= len(ps):
        return []
    alle = [s for blok in ps[b["pi"]].get("b", []) for s in blok]
    if b["si"] >= len(alle):
        return []
    diep, uit = alle[b["si"]].get("d", 0), [alle[b["si"]]]
    for s in alle[b["si"] + 1:]:
        if s.get("d", 0) <= diep:
            break
        uit.append(s)
    return uit

def tekst(u, b, taal):
    ss = segs(u, b, taal)
    lab = lambda l: l if re.fullmatch(r"[—–−•-]", l) else f"({l})"   # een opsommingsteken krijgt geen haakjes (zoals STREEP in lezer.js)
    return " ".join((lab(s["l"]) + " " if s.get("l") and not (b.get("si") is not None and s is ss[0]) else "") + s.get("t", "") for s in ss)

def anker(h, b):
    if b.get("si") is not None:
        return f"{h['id']}/{b['id']}-{b['n']}" if b.get("n") else f"{h['id']}/{b['id']}"
    return f"{h['id']}/{b['id']}-def-{b['n']}"

def waar(u, b, nl):
    bijl = u.get("annex")
    num = u.get("num", "")
    art = ((("Bijlage" if nl else "Annex") + (f" {num}" if num and not re.match(r"^annex$", num, re.I) else "")) if bijl
           else f"{'Artikel' if nl else 'Article'} {num}")
    if b.get("si") is not None:
        if nl:
            return art + (f", lid {b['n']}" if b.get("n") else "") + (f", punt {b['p']}" if b.get("p") else "")
        return art + (f"({b['n']})" if b.get("n") else "") + (f", point ({b['p']})" if b.get("p") else "")
    return art + ((f", punt {b['n']}" if nl else f", point ({b['n']})") if b.get("n") else "")

# enkelvoud en meervoud samen: elk woord terug naar het enkelvoud ("bodies" -> "body", "services" -> "service").
# Woorden die op -ss, -us, -is of -ics eindigen en een paar vaste woorden blijven staan.
BLIJFT = {"means", "series", "species", "data", "goods", "news", "premises", "is", "has", "was", "as", "its", "this"}
def enkelvoud(w):
    if w in BLIJFT or len(w) < 4 or re.search(r"(ss|us|is|ics)$", w):
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if re.search(r"(ches|shes|xes|sses)$", w):
        return w[:-2]
    if w.endswith("s"):
        return w[:-1]
    return w

def sleutel(term):
    t = re.sub(r"\s+", " ", term.replace("’", "'").strip(" '‘’\"“”„")).lower()
    return " ".join(enkelvoud(w) for w in t.split(" "))

def weergave(xs):
    """De term die de kaart toont: de vorm die de meeste wetten gebruiken; bij gelijkspel het enkelvoud (de kortste)."""
    n = Counter(x["en"] for x in xs)
    return sorted(n, key=lambda t: (-n[t], len(t), t))[0]

def overname(t):
    """De handeling waaruit de definitie het begrip overneemt, of None. Alleen als de naam van de handeling kort na
    de overnamezin staat (binnen 160 tekens), zodat 'as defined in Article 3 of this Regulation' niet meetelt."""
    t = FN.sub("", t)
    for m in OVERNAME.finditer(t):
        na = t[m.end():m.end() + 160]
        b, e, nummer = next(iter(links.genoemde(na)), (None, None, None))
        if nummer is None or re.search(r"\bthis (Regulation|Directive|Decision)\b", na[:b]):
            continue
        tussen = na[:b]
        art, punt = ARTIKEL.search(tussen), PUNT.search(tussen)
        v = {"h": na[b:e], "c": nummer, "na": art.group(1) if art else None,
             "p": punt.group(1) if punt else None}
        if "referred to" in m.group(1):
            v["s"] = "v"     # "referred to in": verwijst naar de handeling, neemt de definitie niet letterlijk over
        return v
    return None

def main():
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    pages, eigenaar = {}, {}
    for l in cfg["leesversies"]:
        if l.get("onderdeel", "digitaal") != "digitaal" or l.get("lezer") != "algemeen":
            continue
        pad = os.path.join(SITE, l["map"], "index.html")
        if os.path.exists(pad):
            pages[l["map"]] = gegevens(pad)
            for h in pages[l["map"]]["handelingen"]:
                if h.get("hoofd"):
                    eigenaar[h["celex"]] = l["map"]
    # alle definities in de hoofdteksten, met de Nederlandse term ernaast (zelfde eenheid, lid en punt)
    defs, per_plek = [], {}
    for m, d in pages.items():
        for h in d["handelingen"]:
            if not h.get("hoofd"):
                continue
            eenh = {u["id"]: u for u in h["eenheden"]}
            nl = {(b["id"], b.get("n"), b.get("p")): b for b in h.get("begrippen", []) if b["taal"] == "nl"}
            for b in h.get("begrippen", []):
                if b["taal"] != "en" or b["id"] not in eenh:
                    continue
                u = eenh[b["id"]]
                bn = nl.get((b["id"], b.get("n"), b.get("p")))
                t = tekst(u, b, "en")
                x = {"m": m, "a": anker(h, b), "w": waar(u, b, False), "wn": waar(u, b, True),
                     "t": kort(t), "tn": kort(tekst(u, bn, "nl")) if bn else "",
                     "en": b["term"], "nl": bn["term"] if bn else "", "_id": b["id"], "_n": b.get("n"), "_p": b.get("p")}
                v = overname(t)
                if v:
                    v["m"] = eigenaar.get(v["c"]) if eigenaar.get(v["c"]) != m else None
                    x["van"] = v
                defs.append(x)
                per_plek[(m, b["id"], str(b.get("n") or ""))] = x
    # de overgenomen definitie wijst naar de definitie in de bronwet, als die op de site staat (artikel en punt kloppen)
    for x in defs:
        v = x.get("van")
        if v and v.get("m") and v.get("na"):
            bron = per_plek.get((v["m"], f"art-{v['na']}", v.get("p") or ""))
            if bron:
                v["a"] = bron["a"]
    groepen = defaultdict(list)
    for x in defs:
        groepen[sleutel(x["en"])].append(x)
    uit = []
    for k, xs in groepen.items():
        wetten = {x["m"] for x in xs}
        if len(wetten) < 2 and not any(x.get("van") for x in xs):
            continue
        xs.sort(key=lambda x: (bool(x.get("van")), x["m"]))
        nlt = (Counter(x["nl"] for x in xs if x["nl"] and x["en"] == weergave(xs)).most_common(1)
               or Counter(x["nl"] for x in xs if x["nl"]).most_common(1))
        vormen = sorted({x["en"] for x in xs} - {weergave(xs)})
        uit.append({"en": weergave(xs), "nl": nlt[0][0] if nlt else "", **({"ook": vormen} if vormen else {}),
                    "defs": [{kk: vv for kk, vv in x.items() if not kk.startswith("_") and kk not in ("en", "nl")} for x in xs]})
    uit.sort(key=lambda g: g["en"].lower())
    bronnen = Counter()
    namen = {}
    for g in uit:
        for x in g["defs"]:
            v = x.get("van")
            if v:
                bronnen[v["c"]] += 1
                namen.setdefault(v["c"], (v["h"], v.get("m")))
    namen_wet = {l["map"]: {"m": l["map"], "afk": l.get("afk") or {"en": l["titel"], "nl": l.get("titel_nl", l["titel"])}, "kleur": l.get("kleur")}
                 for l in cfg["leesversies"] if l["map"] in pages}
    data = {"wetten": list(namen_wet.values()), "begrippen": uit, "bronnen": [{"c": c, "h": namen[c][0], "m": namen[c][1], "n": n} for c, n in bronnen.most_common()]}
    json.dump(data, open(os.path.join(SITE, "begrippen.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    over = sum(1 for g in uit for x in g["defs"] if x.get("van"))
    print(f"begrippen: {len(uit)} begrippen op de kaart, {over} overgenomen definities uit {len(bronnen)} handelingen, {len(defs)} definities gelezen")
    return data

if __name__ == "__main__":
    main()
