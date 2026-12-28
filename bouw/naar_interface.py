#!/usr/bin/env python3
"""Zet de gegevens van de hoofdtekst om naar de blokken 'data' en 'nl' van de interface.

Gebruik: python3 naar_interface.py GEGEVENS/reg-2014-910.json INTERFACE/data DUIDING UITMAP

De wettekst komt uit GEGEVENS (Cellar). De eigen duiding komt uit DUIDING/eidas.json: per
artikel de overwegingen (recN, recO, recNote), de uitvoeringshandelingen (acts, lvlActs) en de
opmerking boven de tekst (pre); per lid de handelingen (acts) en open punten (open); en het
register van uitvoeringshandelingen. De blokken tijdlijn, afgeleid en stand komen ook uit DUIDING.
INTERFACE/data levert alleen nog de overige blokken (overwegingen, Nederlandse documenten).
Schrijft UITMAP/data.json, nl.json, tijdlijn.json, afgeleid.json en stand.json.
"""
import json, re, sys, html, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from koppelen import schoon
import links

def esc(t):
    return html.escape(t, quote=False)

def voetnoot(t, fn):
    def rep(m):
        n = m.group(1)
        titel = html.escape(fn.get(n, ""), quote=True)
        return f' <sup class="fn"><a href="#fn-{n}" title="{titel}">{n}</a></sup>'
    return re.sub(r"\s*\{fn:(\d+)\}", rep, t)

EIGEN = "32014R0910"

def zet_links(en, nl):
    """Zet bij elke tekst s["links"] = [(begin, eind, doel)] naar artikelen, leden en bijlagen van de verordening zelf. Een
    artikel van een andere handeling krijgt hier geen link. De herkenning staat in links.py."""
    anker = {u["id"]: {p["n"]: p["id"] for p in u["paras"] if p.get("n") and p.get("id")} for u in en}
    letters = {u["id"]: {s["l"] for p in u["paras"] for b in p.get("b", []) for s in b if s.get("l")} for u in en}
    def heeft(nr, lid):
        a = anker.get(f"art-{nr}")
        if a is None:
            return False
        if lid and lid.isalpha():
            return lid in letters[f"art-{nr}"]
        return True if not lid or lid in a else (None if not a else False)
    for u in en:
        per = {}
        for taal, v in (("en", u), ("nl", nl.get(u["id"]))):
            ps = [p for p in v["paras"] if p.get("k") != "x"] if v else []
            rijen = [[s for b in p["b"] for s in b] for p in ps]
            stuk = {"celex": EIGEN, "soort": "bijlage" if u["annex"] else "artikel", "wijzigt": False, "titel": u["title"] if taal == "en" else "", "heeft": heeft}
            refs = links.verwijzingen([[(s.get("t") or "", s.get("d", 0)) for s in r] for r in rijen], taal, stuk)
            for p, rij, rr in zip(ps, rijen, refs):
                per.setdefault((p.get("k", "p"), p.get("n")), {})[taal] = (rij, rr)
        for paar in per.values():
            if len(paar) == 2:
                links.vergelijk(*[[r for x in paar[t][1] for r in x] for t in ("en", "nl")], EIGEN)
            for rij, rr in paar.values():
                for s, x in zip(rij, rr):
                    s["links"] = []
                    for r in x:
                        doel = f"art-{r.nr}" if r.soort == "art" else f"annex-{r.nr}"
                        if r.celex == EIGEN and r.soort != "naam" and doel in anker:
                            s["links"].append((r.b, r.e, anker[doel].get(r.lid, doel)))

KLEIN = {"FOR", "AND", "THE", "OF", "TO", "IN", "ON", "BY", "OR", "A", "AN", "AS", "AT", "VAN", "DE", "EN", "HET",
         "TOT", "VOOR", "MET", "BIJ", "OP", "TE", "EEN", "DIE", "DAT", "AAN", "UIT", "OM", "NAAR", "OF"}

AFK = {"EU", "EER", "EEA", "ICT", "PID", "QTSP", "TSP", "ID", "IT"}

def zinsletters(t):
    """Titel in hoofdletters naar gewone schrijfwijze; korte afkortingen (EU, ICT) blijven staan."""
    if not t or not t.isupper():
        return t
    w = t.split(" ")
    uit = []
    for i, x in enumerate(w):
        kaal = re.sub(r"\W", "", x)
        if kaal in AFK or (len(kaal) > 1 and kaal.isalpha() and not re.search(r"[AEIOUY]", kaal)):
            uit.append(x)
        else:
            uit.append(x.lower())
    t = " ".join(uit)
    return t[:1].upper() + t[1:]

def segment(s, taal, fn):
    if s.get("del"):
        return {"del": 1, "s": "D"}
    h = links.met_links(s["t"], [(b, e, f'<a class="xref" href="#{doel}">') for b, e, doel in s.get("links", [])], lambda t: voetnoot(esc(t), fn))
    uit = {"h": h, "s": s.get("s") or "B", "d": s.get("d", 0), "l": (s.get("lnl") or s.get("l")) if taal == "nl" else s.get("l")}
    if s.get("hd"):
        uit["hd"] = s["hd"]
    if s.get("cont"):
        uit["cont"] = 1
    return uit

def mlabel(door, wijz):
    return wijz.get(door, "M?")

def overwegingen(pad):
    """De overwegingen uit een tekst van het Publicatieblad: {nummer: tekst}, zonder voetnootmarkeringen."""
    from lxml import html as LH
    boom = LH.fromstring(open(pad, "rb").read())
    uit = {}
    for div in boom.xpath('//div[starts-with(@id,"rct_")]'):
        tds = div.xpath('.//tr[1]/td')
        if len(tds) < 2:
            continue
        nr = "".join(tds[0].itertext()).strip("() \n\xa0")
        for a in tds[1].xpath('.//a[span[contains(@class,"oj-note-tag")]]'):
            a.drop_tree()
        ps = tds[1].xpath('./p') or [tds[1]]
        tekst = "\n".join(re.sub(r"\s+", " ", "".join(q.itertext())).strip() for q in ps)
        uit[nr] = html.escape(re.sub(r" +([,.;:)])", r"\1", tekst), quote=False)
    return uit

def main():
    g = json.load(open(sys.argv[1]))
    oud_data = json.load(open(os.path.join(sys.argv[2], "data.json")))
    oud_nl = json.load(open(os.path.join(sys.argv[2], "nl.json")))
    duid_map = sys.argv[3]
    duid = json.load(open(os.path.join(duid_map, "eidas.json")))
    uitmap = sys.argv[4]; os.makedirs(uitmap, exist_ok=True)
    oud = duid["artikelen"]; leden = duid["leden"]
    en, nl = g["en"]["eenheden"], {u["id"]: u for u in g["nl"]["eenheden"]}
    zet_links(en, nl)
    # M-nummers van de wijzigende handelingen, op datum (zoals het Publicatiebureau ze nummert)
    wijz = {"32022L2555": "M1", "32024R1183": "M2"}
    meld = []
    units = []
    for u in en:
        o = oud.get(u["id"], {})
        st = u.get("st", "B")
        tst = "I" if st == "I" else ("R" if u.get("title_s") in ("R", "C") else "B")
        nu = {"id": u["id"], "num": ("ANNEX " + u["num"]) if u["annex"] else u["num"], "title": zinsletters(u["title"]),
              "ch": "ANNEXES" if u["annex"] else u.get("ch"), "cht": "" if u["annex"] else u.get("cht"),
              "sec": u.get("sec"), "sect": u.get("sect"), "st": st, "tst": tst,
              "recN": o.get("recN", []), "recO": o.get("recO", []), "recNote": o.get("recNote"),
              "acts": o.get("acts", []), "lvlActs": o.get("lvlActs", []), "annex": u["annex"], "pre": o.get("pre", [])}
        if "titleHd" in o:
            nu["titleHd"] = o["titleHd"]
        paras = []
        for p in u["paras"]:
            if p.get("k") == "x":
                pn = nl.get(u["id"], {}).get("paras", [])
                xnl = next((q for q in pn if q.get("k") == "x" and q.get("was") == p.get("was")), None)
                paras.append({"k": "x", "by": mlabel(p.get("door"), wijz), "gone": p["gone"], "goneNl": xnl["gone"] if xnl else None})
                continue
            q = leden.get(p.get("id"), {})
            paras.append({"k": p.get("k", "p"), "n": p.get("n"), "id": p.get("id"),
                          "b": [[segment(s, "en", g["en"].get("voetnoten", {})) for s in b] for b in p["b"] if b],
                          "acts": q.get("acts", []), "open": q.get("open")})
        nu["paras"] = paras
        units.append(nu)
    nieuw_data = dict(oud_data, units=units, acts=duid["handelingen"], rev=duid["rev"], general=duid["general"],
                      fn=g["en"].get("voetnoten") or oud_data.get("fn", {}))
    # Nederlands: groepen per lid (zonder geschrapte leden) en de koppeling rows naar de Engelse leden
    cons = {}
    for u in units:
        n = nl.get(u["id"])
        if not n:
            meld.append(f"{u['id']}: geen Nederlandse tekst"); continue
        groepen, rows = [], []
        nlp = [p for p in n["paras"] if p.get("k") != "x"]
        sleutels = {(p.get("k", "p"), p.get("n")): i for i, p in enumerate(nlp)}
        for p in u["paras"]:
            if p["k"] == "x":
                rows.append(None); continue
            rows.append(sleutels.get((p["k"], p["n"])))
            if rows[-1] is None:
                meld.append(f"{u['id']} lid {p['n']}: geen Nederlandse tegenhanger")
        for p in nlp:
            groepen.append({"n": schoon(p.get("nl")) if p.get("nl") else p.get("n"), "k": p.get("k", "p"),
                            "segs": [segment(s, "nl", g["nl"].get("voetnoten", {})) for b in p["b"] for s in b]})
        oc = {"titleHd": oud[u["id"]]["titleHdNl"]} if "titleHdNl" in oud.get(u["id"], {}) else {}
        label = ("BIJLAGE " if u["annex"] else "Artikel ") + (n.get("nl") or n["num"])
        c = {"label": label, "title": zinsletters(n["title"]), "ok": True, "rows": rows, "groups": groepen}
        if "titleHd" in oc:
            c["titleHd"] = oc["titleHd"]
        cons[u["id"]] = c
    nieuw_nl = dict(oud_nl, cons=cons)
    # overwegingen van 910/2014 en 2024/1183 uit het Publicatieblad
    reg_pad = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "..", "alle", "register.json")
    basis = json.load(open(reg_pad)).get("basis", {}) if os.path.exists(reg_pad) else {}
    for sleutel, celex in (("recO", "32014R0910"), ("recN", "32024R1183")):
        for blok, taal in ((nieuw_data, "eng"), (nieuw_nl, "nld")):
            pad = (basis.get(celex) or {}).get(taal)
            if pad and os.path.exists(os.path.join(os.path.dirname(reg_pad), "..", pad)):
                rec = overwegingen(os.path.join(os.path.dirname(reg_pad), "..", pad))
                if set(rec) != set(blok[sleutel]):
                    meld.append(f"{celex} {taal}: andere overwegingen dan verwacht ({len(rec)} tegen {len(blok[sleutel])})")
                blok[sleutel] = rec
            else:
                meld.append(f"{celex} {taal}: geen tekst uit het Publicatieblad, overwegingen niet vervangen")
    extra = [(n, json.load(open(os.path.join(duid_map, n + ".json")))) for n in ("tijdlijn", "afgeleid", "stand")]
    # stand van tekst en handelingen uit het register, zodat die bij elke bouw klopt
    if os.path.exists(reg_pad):
        reg = json.load(open(reg_pad))
        stand = dict(extra)["stand"]
        code = (reg.get("hoofdtekst") or {}).get("tekst", "")
        if "-" in code:
            d = code.split("-")[1]; stand["tekst"] = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        if reg.get("opgehaald"):
            o = reg["opgehaald"].replace("-", "")
            stand["handelingen"] = f"{o[:4]}-{o[4:6]}-{o[6:8]}"
    for naam, blok in [("data", nieuw_data), ("nl", nieuw_nl)] + extra:
        t = json.dumps(blok, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        open(os.path.join(uitmap, naam + ".json"), "w", encoding="utf-8").write(t)
    print(f"{len(units)} eenheden; {len(meld)} meldingen")
    for m in meld[:30]:
        print(" -", m)

if __name__ == "__main__":
    main()
