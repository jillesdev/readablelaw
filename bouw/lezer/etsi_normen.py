#!/usr/bin/env python3
"""Welke ETSI-normen noemt een handeling, in welke versie en waar?

Alleen wat de tekst van de pagina letterlijk zegt: titel, segmenten en tabellen van een eenheid, en de overwegingen. Een
vermelding zonder versie blijft zonder versie, ook als elders wel een versie staat; verschillende versies staan naast elkaar.
Titel en adres komen van etsi.org (etsi_nazoeken.py). bouw/test_etsi.py controleert dit met eigen code.

handeling["etsi"] = [{"n": "EN 319 142-1", "v": [{"v": "1.2.1" of "", "p": [{"u": "annex-I" of "rct-3" (het anker op de pagina),
    "k": {"en": 2, "nl": 2} (aantal vermeldingen), "r": {"en": "ETSI EN 319 142 -1 V1.2.1", ...} (de eerste vermelding, letterlijk),
    "z": {"en": 1} (zo vaak staat die tekst al eerder in de eenheid, als deel van een andere vermelding; ontbreekt bij 0)}]}]}]
Een taal die de norm of de versie daar niet noemt, ontbreekt in "k" en "r".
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

def volgorde(n):
    soort, cijfers = n.split(" ", 1)
    return [int(x) for x in re.findall(r"\d+", cijfers)], soort

def zet_normen(handelingen, meldingen):
    """Zet "etsi" op elke handeling die een ETSI-norm noemt. LET OP als een nummer of versie op een plek maar in een taal staat."""
    for h in handelingen:
        per, overig = {}, {}
        for u, tekst in plekken(h):
            hier = {}
            for t, delen in tekst.items():
                plat = "\n".join(delen)
                begin = 0
                for d in delen:
                    gevonden, rest = lees(d)
                    for n, v, a, b in gevonden:
                        p = hier.setdefault((n, v), {"u": u, "k": {}, "r": {}, "z": {}})
                        p["k"][t] = p["k"].get(t, 0) + 1
                        if t not in p["r"]:
                            p["r"][t] = d[a:b]
                            if (eerder := plat.count(d[a:b], 0, begin + a)):
                                p["z"][t] = eerder
                    for g, a in rest:
                        overig.setdefault(re.sub(r"\s+", " ", d[max(0, a - 12):a + len(g)]), []).append(f"{u} {t}")
                    begin += len(d) + 1
            for (n, v), p in hier.items():
                for t, ander in (("en", "nl"), ("nl", "en")):
                    if t not in p["k"]:
                        meldingen.append(f"LET OP: {h['celex']} {u}: alleen {'Engels' if ander == 'en' else 'Nederlands'} noemt {n} "
                                         f"{'versie ' + v if v else 'zonder versie'}: {p['r'][ander]}")
                if not p["z"]:
                    del p["z"]
                per.setdefault(n, {}).setdefault(v, []).append(p)
        if per:
            h["etsi"] = [{"n": n, "v": [{"v": v, "p": per[n][v]} for v in sorted(per[n], key=lambda v: (not v, [int(x) for x in v.split(".") if x]))]}
                         for n in sorted(per, key=volgorde)]
        if overig:
            meldingen.append(f"{h['celex']}: geen ETSI-norm: " + "; ".join(sorted(overig)))

def genoemd(w):
    """{nummer: de versies ("" = zonder versie)} in een leesversie."""
    uit = {}
    for h in w["handelingen"]:
        for x in h.get("etsi", []):
            uit.setdefault(x["n"], set()).update(v["v"] for v in x["v"])
    return uit

def adressen(w, bekend):
    """Het blok "etsi" van de pagina: titel en adres per nummer en per versie, voor zover ze in etsi_bekend.json staan."""
    def rij(x):
        return {k: x[k] for k in ("titel", "url") if x.get(k)}
    uit = {}
    for n, versies in sorted(genoemd(w).items(), key=lambda x: volgorde(x[0])):
        b = bekend.get(n) or {}
        uit[n] = {**rij(b), "v": {v: rij((b.get("v") or {}).get(v) or {}) for v in sorted(versies - {""})}}
    return uit
