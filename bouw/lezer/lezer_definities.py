#!/usr/bin/env python3
"""Zet in het gegevensblok van de algemene lezer bij elke tekst de begrippen: sg["m"] = [[begin, eind, nummer], ...], bij een
overweging o["m"] = {"en": [...], "nl": [...]}. Het nummer is de plaats in h["begrippen"]. De tekst zelf blijft ongewijzigd. De
herkenning staat in ../definities.py. Per lid de eerste zekere keer; is dat stuk gewijzigd (de lezer toont dan soms de oude en de
nieuwe tekst door elkaar, zonder begrippen), dan ook de eerstvolgende keer daarna. Gebruikt door bouw_lezer.py."""
import os, re, sys

BOUW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BOUW)
import definities
from definities import TALEN

def _utf16(t, i):
    return i + sum(ord(c) > 0xFFFF for c in t[:i])   # JavaScript telt een teken buiten het basisvlak als twee

MEDE = re.compile(r"\bmede verstaan\b|\bshall also mean\b")

def _uitbreiding(ps, b):
    aanhef, lid = "", None
    for p in ps:
        if p.get("k") != "d":
            aanhef, lid = " ".join(s.get("t", "") for blok in p.get("b", []) for s in blok), p.get("n")
        elif str(p.get("n")) == str(b.get("n")) and str(lid) == str(b.get("lid") or lid):
            return bool(MEDE.search(aanhef))
    return False

def begrippenparen(h):
    """De begrippen van een handeling, Engels en Nederlands bij elkaar op vindplaats, met het bereik van de definitie. De sleutel
    is {"en": nummer, "nl": nummer} in h["begrippen"]."""
    eenheden = {u["id"]: u for u in h["eenheden"]}
    paren = {}
    for i, b in enumerate(h["begrippen"]):
        k = (b["id"], str(b.get("n") or ""), str(b.get("p") or ""))
        if b["taal"] in paren.get(k, {}):
            k += (i,)
        paren.setdefault(k, {})[b["taal"]] = i
    uit = []
    for k, per in paren.items():
        taal = "en" if "en" in per else "nl"
        b = h["begrippen"][per[taal]]
        ps = eenheden[b["id"]][taal]
        # de aanhef: alles voor de eerste definitie in dit artikel; in een lid met definities alleen dat lid
        stukken = [s for p in (ps[:b["pi"] + 1] if b.get("si") is not None else [p for p in ps if p.get("k") not in ("d", "x")]) for blok in p.get("b", []) for s in blok]
        aanhef = " ".join(s.get("t", "") for s in stukken if definities.BEREIK[taal].search(s.get("t", "")))
        # "wordt mede verstaan onder": de definitie breidt het woord alleen uit en zegt niet wat het verder betekent
        if _uitbreiding(ps, b):
            continue
        uit.append({"k": per, "wet": h["id"], "geldt": definities.bereik(aanhef, taal, b["id"], h["indeling"][taal]) if aanhef else None,
                    **{t: h["begrippen"][i]["term"].strip() for t, i in per.items()}})
    return uit

def _eigen(h, u, taal, ps, defs):
    """Per segment (doorgenummerd over het lid) de begrippen die daar worden gedefinieerd, met de punten eronder."""
    uit = {}
    for i, d in enumerate(defs):
        if taal not in d["k"]:
            continue
        b = h["begrippen"][d["k"][taal]]
        if b["id"] == u["id"] and b.get("si") is not None:
            segs = [s for blok in ps[b["pi"]]["b"] for s in blok] if b["pi"] < len(ps) else []
            for j in range(b["si"], len(segs)):
                if j > b["si"] and segs[j].get("d", 0) <= segs[b["si"]].get("d", 0):
                    break
                uit.setdefault(b["pi"], {}).setdefault(j, set()).add(i)
    return uit

def _eerste(rijen, stukken):
    """Per lid alleen de eerste markering van elk begrip."""
    gezien, uit = set(), []
    for rij, s in zip(rijen, stukken):
        keep = []
        for b, e, k in rij:
            if k in gezien:
                continue
            if not (s.get("hd") if isinstance(s, dict) else None):
                gezien.add(k)
            elif any(x[2] == k for x in keep):
                continue
            keep.append((b, e, k))
        uit.append(keep)
    return uit

def zet_definities(w):
    """Vult de markeringen in; geeft het aantal per taal."""
    n = {"en": 0, "nl": 0}
    for h in w["handelingen"]:
        if not h.get("begrippen"):
            continue
        paren = begrippenparen(h)
        zelf = definities.zelf_nummers(h.get("celex"))
        lijsten = {}
        def lijst(plek):
            geldt = tuple(i for i, d in enumerate(paren) if d["geldt"] is None or plek in d["geldt"])
            if geldt not in lijsten:
                # een definitie met een beperkt bereik gaat voor
                lijsten[geldt] = definities.Lijst([dict(paren[i], nr=i) for i in sorted(geldt, key=lambda i: paren[i]["geldt"] is None)], zelf)
            return lijsten[geldt]
        def zet(l, stukken, tekst, bezet, eigen, schrijf):
            paar = {t: [definities.Plat(tekst(s, t), bezet(s, t)) for s in ss] for t, ss in stukken.items() if ss}
            r = definities.markeer(l, paar, eigen)
            for t, ss in stukken.items():
                if ss:
                    rijen = [[(b, e, k[t]) for b, e, k in rij] for rij in r[t]]
                    for s, rij in zip(ss, _eerste(rijen, ss)):
                        if rij:
                            x = tekst(s, t)
                            schrijf(s, t, [[_utf16(x, b), _utf16(x, e), k] for b, e, k in rij]); n[t] += len(rij)
        for u in h["eenheden"]:
            if u.get("weg"):
                continue
            l = lijst(u["id"])
            nr = {d["nr"]: i for i, d in enumerate(l.defs)}
            wijzigt = any(definities.wijzigt_andere_wet((u.get("titel") or {}).get(t), [s.get("t", "") for p in u.get(t) or [] for blok in p.get("b", []) for s in blok], t, zelf) for t in TALEN)
            for bron in (u, u.get("off")):
                if not bron or wijzigt:       # nieuwe tekst voor een andere wet
                    continue
                per = {}
                for t in TALEN:
                    ps = bron.get(t) or []
                    eigen = _eigen(h, u, t, ps, paren) if bron is u else {}
                    gezien = {}
                    for pi, p in enumerate(ps):
                        if p.get("k") in ("x", "d"):       # in een definitie zelf geen begrippen
                            continue
                        k = (p.get("k"), p.get("n")); gezien[k] = gezien.get(k, 0) + 1
                        per.setdefault(k + (gezien[k],), {})[t] = ([s for blok in p["b"] for s in blok], {j: {nr.get(i) for i in x} for j, x in eigen.get(pi, {}).items()})
                for paar in per.values():
                    zet(l, {t: v[0] for t, v in paar.items()}, lambda s, t: "" if s.get("tabel") or s.get("kop") else s.get("t", ""), lambda s, t: [x[:2] for x in s.get("x", [])],
                        {t: v[1] for t, v in paar.items()}, lambda s, t, rij: s.__setitem__("m", rij))
        l = lijst("overweging")
        for lst in [h["overwegingen"]] + [o["overwegingen"] for o in h.get("owWijz", [])]:
            for o in lst:
                zet(l, {t: [o] if o.get(t) else [] for t in TALEN}, lambda s, t: s[t], lambda s, t: [x[:2] for x in s.get("x", {}).get(t, [])], {}, lambda s, t, rij: s.setdefault("m", {}).__setitem__(t, rij))
    return n
