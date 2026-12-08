#!/usr/bin/env python3
"""Bouwt de gegevens van de leesversie uit de opgehaalde teksten.

Gebruik: python3 bouwen.py UITMAP GEGEVENSMAP
Leest UITMAP/register.json (van ophalen.py) en schrijft per handeling GEGEVENSMAP/<sleutel>.json:
  {"meta": {...}, "en": {"eenheden": [...], "geschrapt": [...]}, "nl": {...}, "correcties": [...]}
plus GEGEVENSMAP/index.json met de lijst van handelingen.
Stappen per handeling: omzetten en normaliseren (beide talen), Nederlandse nummering koppelen,
en bij een geconsolideerde tekst de wijzigingen afleiden tegen de oorspronkelijke tekst.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omzetten import omzetten, normaliseren, voetnootteksten, BeautifulSoup
import wijzigen
EIGEN = "--eigen" in sys.argv   # eigen consolidatie (alleen de algemene lezer; eIDAS niet)
import omzetten as _omz
if "--afbeeldingen" in sys.argv:  # afbeeldingen als bestand in GEGEVENSMAP/img (alleen de algemene lezer)
    _omz.AFBEELDINGEN = os.path.join(sys.argv[2], "img")
    _omz.TABELLEN = True   # gegevenstabellen als tabel (ook alleen de algemene lezer)
from koppelen import koppel
from markeren import markeer

def sleutel(celex):
    soort = {"R": "reg", "D": "dec", "L": "dir"}[celex[5]]
    return f"{soort}-{celex[1:5]}-{int(celex[6:10])}"

def lees(pad):
    return normaliseren(omzetten(pad)) if pad else None

def bouw_een(rec):
    b, o = rec.get("bestanden") or {}, rec.get("origineel") or {}
    en, nl = lees(b.get("eng")), lees(b.get("nld"))
    meld = []
    eigen, koppen = [], {"en": [], "nl": []}
    if EIGEN and rec.get("wijzigers"):
        # wijzigingen die nog niet in de officiële consolidatie zitten, zelf verwerken (op datum)
        for w in rec["wijzigers"]:
            wb = w.get("bestanden") or {}
            rij = {"celex": w["celex"], "datum": w.get("datum", "")}
            for taal, t3, e in (("en", "eng", en), ("nl", "nld", nl)):
                if not e or not wb.get(t3):
                    continue
                v = wijzigen.wijzig(e, wb[t3], w["celex"], rec["celex"], taal)
                rij[taal] = {"totaal": v["totaal"], "toegepast": v["toegepast"], "vangnet": v["vangnet"]}
                koppen[taal] += v["koppen"]
            if wb.get("eng"):
                rij["toepassing"] = wijzigen.toepassingsdata(BeautifulSoup(open(wb["eng"], encoding="utf-8"), "lxml"))
            eigen.append(rij)
            print(f"  eigen consolidatie {rec['celex']} + {w['celex']}: "
                  + ", ".join(f"{t.upper()} {rij[t]['toegepast']} van {rij[t]['totaal']} onderdelen" for t in ("en", "nl") if t in rij)
                  + (f"; toepassing vanaf {rij['toepassing']['datum']}" if rij.get("toepassing") else ""))
            for t in ("en", "nl"):
                for x in rij.get(t, {}).get("vangnet", []):
                    print(f"    LET OP: niet verwerkt ({t}, {x.get('id') or '-'}): {x['reden']}")
    if nl and en:
        nl, m = koppel(nl, en); meld += [f"koppeling NL-EN: {x}" for x in m]
    uit = {"en": {"eenheden": en or [], "geschrapt": []}, "nl": {"eenheden": nl or [], "geschrapt": []}}
    if o:
        oen, onl = lees(o.get("eng")), lees(o.get("nld"))
        if onl and oen:
            onl, _ = koppel(onl, oen)
        if en and oen:
            uit["en"], _ = markeer(en, oen)
        if nl and onl:
            uit["nl"], _ = markeer(nl, onl)
    uit["en"]["voetnoten"] = voetnootteksten(b["eng"]) if b.get("eng") else {}
    uit["nl"]["voetnoten"] = voetnootteksten(b["nld"]) if b.get("nld") else {}
    correcties = sorted({f"{u['id']}: {c}" for taal in ("en", "nl") for u in uit[taal]["eenheden"] for c in u.get("correcties", [])})
    meta = {k: rec.get(k) for k in ("celex", "tekst", "geldt_vanaf", "datum", "geldig", "titel", "melding")}
    return dict(meta=meta, correcties=correcties, meldingen=meld, eigen=eigen, koppen=koppen, **uit)

def main():
    uit, doel = sys.argv[1], sys.argv[2]
    os.makedirs(doel, exist_ok=True)
    reg = json.load(open(os.path.join(uit, "register.json")))
    index = []
    for rec in [reg["hoofdtekst"]] + reg["handelingen"]:
        g = bouw_een(rec)
        k = sleutel(rec["celex"])
        json.dump(g, open(os.path.join(doel, k + ".json"), "w"), ensure_ascii=False, separators=(",", ":"))
        index.append({"sleutel": k, "celex": rec["celex"], "tekst": rec["tekst"], "geldt_vanaf": rec.get("geldt_vanaf"),
                      "geldig": rec.get("geldig", True), "titel": rec.get("titel", ""),
                      "eenheden": len(g["en"]["eenheden"]), "correcties": len(g["correcties"])})
        print(f"{k:16} {rec['tekst']:22} EN {len(g['en']['eenheden']):3} NL {len(g['nl']['eenheden']):3}"
              f"  correcties {len(g['correcties'])}  {'; '.join(g['meldingen'])[:120]}")
    json.dump({"opgehaald": reg["opgehaald"], "handelingen": index}, open(os.path.join(doel, "index.json"), "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
