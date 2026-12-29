#!/usr/bin/env python3
"""Koppelt de Nederlandse nummering aan de Engelse.

Het Publicatieblad nummert ingevoegde onderdelen in het Engels met een letter (5a, 1a, (fa))
en in het Nederlands met een Latijns rangtelwoord (5 bis, 1 bis, f bis)). Dit script zet de
Nederlandse vorm om naar de Engelse, zodat beide talen dezelfde sleutels hebben.

Gebruik als module:  nl_naar_en("45 quater.") -> "45c"
Of als script:       python3 koppelen.py NL.json EN.json UIT.json
UIT krijgt de Nederlandse eenheden met Engelse id's en nummers in 'n', de Nederlandse vorm in 'nl'.
"""
import json, re, sys
from omzetten import TERM

LAT = ["bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies",
       "undecies", "duodecies", "terdecies", "quaterdecies", "quindecies", "sexdecies",
       "septdecies", "octodecies", "novodecies", "vicies"]
LETTER = {w: chr(ord("a") + i) for i, w in enumerate(LAT)}
LETTER["novies"] = "h"
LETTER["quinquiesdecies"] = "n"
LETTER["sexiesdecies"] = "o"
LETTER["septiesdecies"] = "p"
# boven de twintig (vennootschapsrichtlijn: 86 unvicies, 160 duovicies)
for i, w in enumerate(["unvicies", "duovicies", "tervicies", "quatervicies", "quinvicies", "sexvicies", "septvicies"]):
    LETTER[w] = chr(ord("t") + i)
LETTER["quinquiesvicies"] = "x"

def schoon(n):
    """Haalt ruis uit een nummer zoals die in de bron voorkomt: „1 quater, 45 quater., a)."""
    if n is None:
        return None
    n = n.strip().strip("„“”\"'").strip()
    n = re.sub(r"[.)]+$", "", n).strip()
    return n

def nl_naar_en(n):
    n = schoon(n)
    if not n:
        return n
    m = re.fullmatch(r"([0-9]+|[a-z]+|[ivxlcdm]+|[IVXLCDM]+)\s+([a-z]+)", n)
    if m and m.group(2) in LETTER:
        return m.group(1) + LETTER[m.group(2)]
    return n

def koppel(nl, en):
    en_ids = [u["id"] for u in en]
    uit, meldingen = [], []
    for i, u in enumerate(nl):
        num = nl_naar_en(u["num"])
        uid = u["id"] if u.get("tekst") else (("annex-" if u["annex"] else "art-") + num).rstrip("-")   # 'tekst': besluit zonder artikelen
        if uid not in en_ids and u["annex"]:   # "ANNEX 1" heet 'annex' (anx_1), "BIJLAGE 1" zou 'annex-1' worden (2019/419): zelfde nummer, zelfde bijlage
            uid = next((e["id"] for e in en if e["annex"] and num and nl_naar_en(e["num"]) == num), uid)
        if uid not in en_ids:
            meldingen.append(f"geen Engelse tegenhanger voor {u['id']} ({u['num']})")
        elif i < len(en) and en[i]["id"] != uid:
            meldingen.append(f"volgorde wijkt af: NL {u['num']} -> {uid}, EN op die plaats {en[i]['id']}")
        v = dict(u, id=uid, num=num, nl=u["num"])
        v["paras"] = []
        for p in u["paras"]:
            n = nl_naar_en(p["n"])
            pid = None
            if n:
                pid = f"{uid}-def-{n}" if p.get("k") == "d" else f"{uid}-{n}"
            q = dict(p, n=n, id=pid, nl=p["n"])
            q["b"] = [[dict(s, l=nl_naar_en(s["l"]) if s.get("l") else s.get("l"), **({"lnl": s["l"] if TERM.fullmatch(s["l"]) else schoon(s["l"])} if s.get("l") else {})) for s in blok] for blok in p["b"]]
            v["paras"].append(q)
        uit.append(v)
    # leden per eenheid vergelijken
    en_map = {u["id"]: u for u in en}
    for v in uit:
        e = en_map.get(v["id"])
        if not e:
            continue
        a = [(p.get("k"), p["n"]) for p in v["paras"]]
        b = [(p.get("k"), p["n"]) for p in e["paras"]]
        if a != b:
            meldingen.append(f"{v['id']}: leden NL {[x[1] for x in a]} / EN {[x[1] for x in b]}")
    return uit, meldingen

if __name__ == "__main__":
    nl, en = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    uit, meldingen = koppel(nl, en)
    json.dump(uit, open(sys.argv[3], "w"), ensure_ascii=False, indent=1)
    print(f"{len(uit)} eenheden gekoppeld, {len(meldingen)} meldingen")
    for m in meldingen:
        print(" -", m)
