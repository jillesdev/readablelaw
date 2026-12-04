#!/usr/bin/env python3
"""Toelichtingen per artikel voor een leesversie met Nederlandse regelgeving (bron "bwb").

Gebruik: python3 toelichtingen.py CONFIG ALLE UIT.json [--online]

Per regeling uit CONFIG:
1. de wetstechnische informatie (WTI) van het BWB: welke wet, welk besluit of welke regeling elk artikel
   heeft ingevoerd of gewijzigd, met dossiernummer en vindplaats. Met --online opnieuw opgehaald.
2. de toelichtingen: bij een wet de memorie van toelichting uit het Kamerstuk van het dossier, bij een
   besluit of regeling de (nota van) toelichting in het Staatsblad of de Staatscourant zelf. Met --online
   wordt opgehaald wat nog niet in de cache staat (ALLE/toelichtingen/). Een document verandert na
   publicatie niet meer, dus wat er staat blijft staan.
3. de koppeling per artikel (zie toelichting/koppel.py). Wetsvoorstellen die nog aanhangig zijn en
   wijzigingen die nog niet gelden, blijven weg.

UIT.json: {"docs": {id: {...}}, "frag": {id: html}, "per": {handeling-id: {eenheid-id: [{"d","f","v","k"}]}}}
"""
import datetime, json, os, re, sys

HIER = os.path.dirname(os.path.abspath(__file__))
BOUW = os.path.dirname(HIER)
sys.path.insert(0, BOUW)
sys.path.insert(0, os.path.join(BOUW, "toelichting"))
import eu_wetgeving as eu          # _open: tot vier pogingen bij een time-out of serverfout
import bron                        # toelichting/bron.py
from koppel import koppel          # toelichting/koppel.py
from naar_lezer_bwb import slug    # zelfde tabbladsleutel als de lezer

REPO = os.environ.get("BWB_REPO", "https://repository.officiele-overheidspublicaties.nl/bwb")

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cfg_pad, alle, uit = args
    online = "--online" in sys.argv
    bron.ONLINE = online
    cfg = json.load(open(cfg_pad, encoding="utf-8"))
    register = json.load(open(os.path.join(alle, "register.json"), encoding="utf-8"))
    bestand = {r["bwb"]: r["bestand"] for r in register["regelingen"]}
    cache = os.path.join(alle, "toelichtingen")
    regs = []
    for r in cfg["regelingen"]:
        bwb = r["bwb"]
        wti = os.path.join(alle, f"{bwb}.WTI")
        if online:
            try:
                data = eu._open(f"{REPO}/{bwb}/{bwb}.WTI").read()
                open(wti, "wb").write(data)
            except Exception as e:
                print(f"LET OP: wetstechnische informatie van {bwb} niet opgehaald ({e}).")
        if not os.path.exists(wti) or bwb not in bestand:
            print(f"LET OP: geen wetstechnische informatie voor {bwb}; geen toelichtingen bij deze regeling.")
            continue
        regs.append({"bwb": bwb, "namen": r.get("namen") or [r["kort"]], "wti": wti,
                     "toestand": os.path.join(alle, bestand[bwb]), "id": slug(r["kort"])})
    try:
        k = koppel(regs, cache, datetime.date.today().isoformat())
    except Exception as e:
        if not online:
            raise
        print(f"LET OP: toelichtingen niet volledig opgehaald ({e}). Opnieuw zonder netwerk, met wat in de cache staat.")
        bron.ONLINE = False
        k = koppel(regs, cache, datetime.date.today().isoformat())
    per = {}
    for r in regs:
        p = per[r["id"]] = {}
        for lab, lijst in k["per"].get(r["bwb"], {}).items():
            m = re.match(r"Artikel\s+(\S+)", lab)
            if not m:
                continue
            uid = "art-" + m.group(1).rstrip(".").lower()
            p[uid] = [{"d": t["doc"], "f": t["fid"], "v": t["via"], "k": t["kop"]} for t in lijst]
    json.dump({"docs": k["docs"], "frag": k["frag"], "per": per}, open(uit, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    n = sum(len(l) for p in per.values() for l in p.values())
    print(f"Toelichtingen: {len(k['docs'])} documenten, {len(k['frag'])} passages, {n} koppelingen, "
          f"{sum(len(p) for p in per.values())} artikelen, {os.path.getsize(uit):,} bytes")

if __name__ == "__main__":
    main()
