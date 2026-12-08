#!/usr/bin/env python3
"""Verwijzingstabel: welke wet op de site verwijst naar welke andere wet op de site, tot op het artikel.

Gebruik: python3 bouw/verwijzingen.py   (na de leesversies, vóór site.py; bouw_alles.py doet dat)
Leest de gegevens uit site/<map>/index.html van de openbare leesversies van de algemene lezer en schrijft
site/verbanden.json:
  {"wetten": [{map, titel, titel_nl, afk, thema, kleur}],
   "verwijzingen": [{van, vh, vid, hoofd, va, naar, nc, nid, na, soort}],
                                                           van/naar = map, vh/vid = verwijzende handeling (kort, id), hoofd = vanuit
                                                           de hoofdtekst (niet een uitvoeringshandeling), va = eenheid,
                                                           nc/nid = genoemde handeling (CELEX, id op de pagina), na = genoemd artikel of null,
                                                           soort = "definitie" (begrip van elders) of "verwijzing"
   "paren": [{van, naar, n, hoofd, definities}]}            opgeteld per paar wetten; hoofd = alleen vanuit de hoofdtekst
Alleen de Engelse tekst, alleen artikelen en bijlagen (geen overwegingen), geen geschrapte tekst. Een verwijzing
naar een uitvoeringshandeling telt als verwijzing naar de wet waar die bij hoort. Dezelfde herkenning als in
lezer.js (functie verwijzingen): "Regulation (EU) 2016/679", "Regulation (EU) No 910/2014", "Directive 2002/58/EC".
"""
import json, os, re, sys
from collections import Counter

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")

HANDELING = re.compile(r"\b(Regulation|Directive|Decision) (?:\((?:EU|EC|EU, Euratom)\) (?:No )?(\d{1,4})/(\d{1,4})|(\d{4})/(\d{1,4})/(?:EU|EC|EEC)\b)")
ARTIKEL_VOOR = re.compile(r"\bArticles? (\d+[a-z]?)(?:\(\d+[a-z]?\))?(?:\s|,|\(\w{1,4}\)|\d+[a-z]?\b|paragraphs?\b|points?\b|subparagraphs?\b|first\b|second\b|third\b|and\b|to\b|or\b)*?\b(?:of|in) $")
DEFINITIE = re.compile(r"(as defined in|within the meaning of|has the meaning|have the meaning|definition (?:of|laid down in)|referred to in)[^.;]{0,80}$")
FN = re.compile(r"\s*\{(fn|noot):[^}]*\}")

def celex(soort, a, b):
    jaar, nr = (a, b) if len(a) == 4 and int(a) >= 1950 else (b, a)
    return "3" + jaar + {"Regulation": "R", "Directive": "L", "Decision": "D"}[soort] + nr.zfill(4)

def gegevens(pad):
    t = open(pad, encoding="utf-8").read()
    m = re.search(r'<script id="wet" type="application/json">(.*?)</script>', t, re.S)
    return json.loads(m.group(1)) if m else None

def main():
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    wetten, pages, eigenaar, hid = [], {}, {}, {}
    for l in cfg["leesversies"]:
        if l.get("onderdeel", "digitaal") != "digitaal" or l.get("lezer") != "algemeen":
            continue
        pad = os.path.join(SITE, l["map"], "index.html")
        if not os.path.exists(pad):
            continue
        d = gegevens(pad)
        pages[l["map"]] = d
        wetten.append({k: l.get(k) for k in ("map", "titel", "titel_nl", "afk", "thema", "kleur")})
        for h in d["handelingen"]:
            hid.setdefault((l["map"], h["celex"]), h["id"])
            if h.get("hoofd"):
                eigenaar[h["celex"]] = l["map"]          # hoofdtekst wint
            else:
                eigenaar.setdefault(h["celex"], l["map"])
    rijen = []
    for van, d in pages.items():
        for h in d["handelingen"]:
            for u in h["eenheden"]:
                if u.get("weg") or u.get("vervallen"):
                    continue
                for p in u.get("en") or []:
                    if p.get("k") == "x":
                        continue
                    for blok in p.get("b", []):
                        for sg in blok:
                            if sg.get("del"):
                                continue
                            t = FN.sub("", sg.get("t", ""))
                            for m in HANDELING.finditer(t):
                                soort, a, b, c, e = m.groups()
                                nc = celex(soort, a or c, b or e)
                                naar = eigenaar.get(nc)
                                if not naar or naar == van:
                                    continue
                                voor = t[max(0, m.start() - 200):m.start()]
                                art = ARTIKEL_VOOR.search(voor)
                                rijen.append({"van": van, "vh": h["kort"], "vid": h["id"], "hoofd": bool(h.get("hoofd")), "va": u["id"],
                                              "naar": naar, "nc": nc, "nid": hid.get((naar, nc)),
                                              "na": art.group(1) if art else None,
                                              "soort": "definitie" if DEFINITIE.search(voor) else "verwijzing"})
    paren = Counter((r["van"], r["naar"]) for r in rijen)
    defs = Counter((r["van"], r["naar"]) for r in rijen if r["soort"] == "definitie")
    hoofd = Counter((r["van"], r["naar"]) for r in rijen if r["hoofd"])
    uit = {"wetten": wetten, "verwijzingen": rijen,
           "paren": [{"van": a, "naar": b, "n": n, "hoofd": hoofd[(a, b)], "definities": defs[(a, b)]} for (a, b), n in paren.most_common()]}
    json.dump(uit, open(os.path.join(SITE, "verbanden.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"verwijzingen: {len(rijen)} verwijzingen tussen {len(paren)} paren van {len(wetten)} wetten")

if __name__ == "__main__":
    main()
