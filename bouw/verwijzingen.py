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
naar een uitvoeringshandeling telt als verwijzing naar de wet waar die bij hoort. Telt de links die in de tekst staan
(sg.x, gemaakt door links.py): elk genoemd artikel, en elke genoemde handeling waar geen artikel bij staat.
"""
import json, os, re, sys
from collections import Counter
import links

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")

DEFINITIE = re.compile(r"(as defined in|within the meaning of|has the meaning|have the meaning|definition (?:of|laid down in)|referred to in)[^.;]{0,80}$")
TUSSEN = re.compile(r"[^.;]{0,200}\b(?:of|in) (?:the )?(?:(?:Commission|Council) )?(?:(?:Implementing|Delegated) )?")

def stukken(sg):
    """De links in een stuk tekst: (begin, eind, doel), met begin en eind als plaats in de Python-tekst. Een tabel heeft in de
    lezer geen links; daar tellen de handelingen die met nummer zijn genoemd."""
    if sg.get("tabel"):
        t, plek = links.plat(sg.get("t", ""))
        return [(plek[r.wb], plek[r.e - 1] + 1, "CELEX:" + r.doc[1]) for r in links.ontleed(t, "en")
                if r.hoofd and r.soort != "bijlage" and r.doc[0] == "celex"]
    b16 = sg.get("t", "").encode("utf-16-le")
    plek = lambda i: len(b16[:2 * i].decode("utf-16-le"))
    return [(plek(b), plek(e), doel) for b, e, doel in sg.get("x", [])]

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
    celex = {(m, h["id"]): h["celex"] for m, d in pages.items() for h in d["handelingen"]}
    def handeling(van, doel):
        """CELEX-nummer bij het adres van een link."""
        m = re.search(r"CELEX:(\w+)", doel) or re.match(r"(?:\.\./([\w-]+)/)?#([^/]+)", doel)
        return m and (m.group(1) if m.re.groups == 1 else celex.get((m.group(1) or van, m.group(2))))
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
                            t, vorig = sg.get("t", ""), None
                            for b, e, doel in stukken(sg):
                                nc = handeling(van, doel)
                                art = links.KOP["en"].match(t, b)
                                if not art and vorig and vorig[1] == nc and TUSSEN.fullmatch(t, vorig[0], b):
                                    continue        # "Article 5 of Regulation (EU) 2016/679": al geteld bij het artikel
                                vorig = (e, nc) if art else None
                                naar = eigenaar.get(nc)
                                if not naar or naar == van or nc == h["celex"]:
                                    continue
                                rijen.append({"van": van, "vh": h["kort"], "vid": h["id"], "hoofd": bool(h.get("hoofd")), "va": u["id"],
                                              "naar": naar, "nc": nc, "nid": hid.get((naar, nc)),
                                              "na": art["n"] if art else None,
                                              "soort": "definitie" if DEFINITIE.search(t[max(0, b - 200):b]) else "verwijzing"})
    paren = Counter((r["van"], r["naar"]) for r in rijen)
    defs = Counter((r["van"], r["naar"]) for r in rijen if r["soort"] == "definitie")
    hoofd = Counter((r["van"], r["naar"]) for r in rijen if r["hoofd"])
    uit = {"wetten": wetten, "verwijzingen": rijen,
           "paren": [{"van": a, "naar": b, "n": n, "hoofd": hoofd[(a, b)], "definities": defs[(a, b)]} for (a, b), n in paren.most_common()]}
    json.dump(uit, open(os.path.join(SITE, "verbanden.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"verwijzingen: {len(rijen)} verwijzingen tussen {len(paren)} paren van {len(wetten)} wetten")

if __name__ == "__main__":
    main()
