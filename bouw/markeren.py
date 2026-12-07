#!/usr/bin/env python3
"""Leidt af wat er ten opzichte van de oorspronkelijke tekst is veranderd.

De herkomst per segment (s = B, I, R, C, D) komt uit de geconsolideerde tekst zelf: omzetten.py
leest de markeringen van het Publicatiebureau. Dit script voegt daar aan toe:
  - st per eenheid: I (geheel ingevoegd), B (ongewijzigd) of R (gewijzigd);
  - hd per gewijzigd segment: de tekst met <ins> en <del> ten opzichte van de oorspronkelijke tekst;
  - geschrapte leden (k = "x") met de oude tekst in beide talen, op hun oude plaats;
  - een lijst van geheel geschrapte artikelen.

Gebruik: python3 markeren.py CONS_EN.json ORIG_EN.json [CONS_NL.json ORIG_NL.json] UIT.json
De Nederlandse bestanden moeten al aan de Engelse nummering gekoppeld zijn (koppelen.py).
"""
import json, re, sys, difflib, html

def woorden(t):
    return re.findall(r"\S+|\s+", t)

def woordverschil(oud, nieuw):
    a, b = woorden(oud), woorden(nieuw)
    uit = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            uit.append(html.escape("".join(b[j1:j2])))
            continue
        if i2 > i1 and "".join(a[i1:i2]).strip():
            uit.append("<del>" + html.escape("".join(a[i1:i2])) + "</del>")
        if j2 > j1 and "".join(b[j1:j2]).strip():
            uit.append("<ins>" + html.escape("".join(b[j1:j2])) + "</ins>")
        elif j2 > j1:
            uit.append("".join(b[j1:j2]))
    return "".join(uit)

def segmenten(p):
    return [s for blok in p["b"] for s in blok if not s.get("del")]

def lidtekst(p):
    t = []
    for s in segmenten(p):
        t.append((f"({s['l']}) " if s.get("l") else "") + s["t"])
    return " ".join(t)

def sleutel(p):
    return (p.get("k", "p"), p.get("n"))

def markeer(cons, orig, cons_nl=None, orig_nl=None):
    orig_map = {u["id"]: u for u in orig}
    orig_nl_map = {u["id"]: u for u in (orig_nl or [])}
    cons_ids = {u["id"] for u in cons}
    cons_map = {u["id"]: u for u in cons}
    geschrapt = []
    vorige = None
    for u in orig:
        if u["id"] in cons_ids:
            vorige = u["id"]; continue
        geschrapt.append({"id": u["id"], "num": u["num"], "title": u["title"], "na": vorige})
    # de schrappingsmarkeringen staan in de bron aan het eind van het artikel ervoor; welke
    # markering bij welk geschrapt artikel hoort, staat er niet bij: geef per plek alle wijzigende handelingen
    for na in {g["na"] for g in geschrapt if g["na"]}:
        laatste = cons_map[na]["paras"][-1] if cons_map[na]["paras"] else None
        door = []
        while laatste and laatste.get("b") and laatste["b"][-1] and laatste["b"][-1][-1].get("del"):
            door.insert(0, laatste["b"][-1].pop().get("door"))
        for g in geschrapt:
            if g["na"] == na:
                g["door"] = door
    tel = {"I": 0, "B": 0, "R": 0, "hd": 0, "x": 0}
    for u in cons:
        codes = {s.get("s") for p in u["paras"] for s in segmenten(p)} - {None}
        o = orig_map.get(u["id"])
        # ingevoegd: nieuw artikel, of alles erin is ingevoegd; een ongemarkeerd stuk (eigen consolidatie) is oude tekst
        if not o or (codes == {"I"} and all(s.get("s") == "I" for p in u["paras"] for s in segmenten(p))):
            u["st"] = "I"
        elif codes <= {"B"} and u.get("title_s", "B") == "B" and not any(s.get("del") for p in u["paras"] for b in p["b"] for s in b):
            u["st"] = "B"
        else:
            u["st"] = "R"
        tel[u["st"]] += 1
        if not o:
            continue
        op = {sleutel(p): p for p in o["paras"]}
        # gewijzigde segmenten: woordverschil met het segment op dezelfde plaats in het oude lid
        for p in u["paras"]:
            q = op.get(sleutel(p))
            if not q:
                continue
            oud = segmenten(q)
            for i, s in enumerate(segmenten(p)):
                if s.get("s") not in ("R", "C") or s.get("eigen"):
                    continue   # eigen consolidatie: het woordverschil is al gemaakt tegen de officiële consolidatie
                kand = [x for x in oud if x.get("l") == s.get("l") and x.get("d") == s.get("d")] if s.get("l") else []
                tegen = kand[0] if kand else (oud[i] if i < len(oud) else None)
                if tegen and tegen["t"] != s["t"]:
                    s["hd"] = woordverschil(tegen["t"], s["t"]); tel["hd"] += 1
        # geschrapte leden: in de oude tekst, niet meer in de geconsolideerde
        nu = [sleutel(p) for p in u["paras"]]
        onl = {sleutel(p): p for p in orig_nl_map.get(u["id"], {}).get("paras", [])}
        for j, q in enumerate(o["paras"]):
            k = sleutel(q)
            if k in nu or q.get("n") is None:
                continue
            # plaats: na het laatste lid dat in de oude tekst ervoor stond en er nog is
            pos = 0
            for vorige in o["paras"][:j][::-1]:
                if sleutel(vorige) in nu:
                    pos = [sleutel(p) for p in u["paras"]].index(sleutel(vorige)) + 1
                    break
            x = {"k": "x", "n": None, "was": q["n"], "gone": f"<b>{q['n']}.</b> " + html.escape(lidtekst(q))}
            if k in onl:
                x["goneNl"] = f"<b>{onl[k]['nl'] or q['n']}.</b> " + html.escape(lidtekst(onl[k]))
            # alleen waar de geconsolideerde tekst zelf een schrapping markeert; bij een geheel
            # vervangen artikel zijn de oude leden niet 'geschrapt' maar vervangen
            vorig = u["paras"][pos - 1] if pos > 0 else None
            if not (vorig and vorig.get("b") and vorig["b"][-1] and vorig["b"][-1][-1].get("del")):
                continue
            x["door"] = vorig["b"][-1].pop().get("door")
            u["paras"].insert(pos, x); nu.insert(pos, ("x", None)); tel["x"] += 1
    return {"eenheden": cons, "geschrapt": geschrapt}, tel

if __name__ == "__main__":
    a = sys.argv[1:]
    cons, orig = json.load(open(a[0])), json.load(open(a[1]))
    cons_nl = orig_nl = None
    if len(a) == 5:
        cons_nl, orig_nl = json.load(open(a[2])), json.load(open(a[3]))
    uit, tel = markeer(cons, orig, cons_nl, orig_nl)
    json.dump(uit, open(a[-1], "w"), ensure_ascii=False, indent=1)
    print(tel, "geheel geschrapt:", [g["id"] for g in uit["geschrapt"]])
