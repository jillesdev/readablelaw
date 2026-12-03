#!/usr/bin/env python3
"""Zet de gegevens van een leesversie om naar het gegevensblok van de algemene lezer.

Gebruik: python3 naar_lezer.py WETCONFIG.json ALLE GEGEVENS UIT.json

- WETCONFIG: bouw/wetten/<naam>.json (basis, hoofdtekst, ook, talen, plus titel, kort en ingangen).
- ALLE: de map met de opgehaalde teksten en register.json (ophalen.py).
- GEGEVENS: de map met de omgezette handelingen en index.json (bouwen.py).

De wettekst komt uit GEGEVENS. De indeling in hoofdstukken en afdelingen, de titel en de
overwegingen leest dit script rechtstreeks uit de XHTML van het Publicatieblad in ALLE, zodat
omzetten.py (dat ook eIDAS bedient) daarvoor niet hoeft te veranderen.
"""
import json, os, re, sys, warnings
from bs4 import BeautifulSoup
warnings.filterwarnings("ignore")

TAAL = {"en": "eng", "nl": "nld"}

def tekst(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).replace(" ,", ",").replace(" .", ".").strip() if el else ""

def soep(pad):
    return BeautifulSoup(open(pad, encoding="utf-8").read(), "lxml") if pad and os.path.exists(pad) else None

def naam_uit_kop(regel, taal):
    """'REGULATION (EU) 2024/1624 OF THE EUROPEAN PARLIAMENT ...' -> 'Regulation (EU) 2024/1624'."""
    regel = regel.replace("\xa0", " ")
    regel = re.split(r" OF THE | VAN HET | VAN DE ", regel)[0].strip()
    woorden = []
    for w in regel.split(" "):
        if re.fullmatch(r"\((EU|EG|EC|EEG|EEC|Euratom)\)|[\d/]+", w):
            woorden.append(w)
        elif taal == "en":
            woorden.append(w.capitalize())
        else:
            woorden.append(w.lower())
    uit = " ".join(woorden)
    return uit[:1].upper() + uit[1:]

def kop(s, taal):
    """Naam, datum en onderwerp uit de eerste regels van de tekst."""
    regels = [tekst(p) for p in s.find_all("p", class_="oj-doc-ti", limit=3)] if s else []
    naam = naam_uit_kop(regels[0], taal) if regels else ""
    datum = regels[1].replace("\xa0", " ") if len(regels) > 1 else ""
    onderwerp = regels[2] if len(regels) > 2 else ""
    return naam, datum, onderwerp

MARK = re.compile(r"[►▼]\s*[A-Z]\d*\s*|◄")
NIVEAU = [(r"^(PART|DEEL)\b", 0), (r"^(TITLE|TITEL)\b", 1), (r"^(CHAPTER|HOOFDSTUK)\b", 2),
          (r"^(SUB-?SECTION|ONDERAFDELING)\b", 4), (r"^(SECTION|AFDELING)\b", 3)]
KOPDIV = re.compile(r"^(cpt|tis|prt)_|\.(sct|cpt|tis)_")

def niveau(label):
    for pat, n in NIVEAU:
        if re.match(pat, label, re.I):
            return n
    return None

def schoon(el):
    return MARK.sub("", tekst(el)).replace("\xa0", " ").strip()

def indeling(s):
    """Koppen (deel, titel, hoofdstuk, afdeling) in volgorde, met hun artikelen. Werkt voor het
    Publicatieblad (oj-ti-section) en voor geconsolideerde teksten (title-division)."""
    if not s:
        return []
    koppen, stapel = [], []
    for el in s.find_all("p"):
        c = el.get("class") or []
        if "oj-ti-section-1" in c or "title-division-1" in c:
            houder = el.find_parent("div", id=True)
            if "oj-ti-section-1" in c and not (houder and KOPDIV.search(houder["id"])):
                continue   # kop in een citaat, bijvoorbeeld in een wijzigingsrichtlijn
            label = schoon(el); n = niveau(label)
            if n is None:
                continue
            kid = houder["id"] if houder and KOPDIV.search(houder["id"]) else f"k{len(koppen) + 1}"
            kop = {"id": kid, "niveau": n, "label": label, "titel": "", "direct": [], "items": []}
            while stapel and stapel[-1]["niveau"] >= n:
                stapel.pop()
            stapel.append(kop); koppen.append(kop)
        elif ("oj-ti-section-2" in c or "title-division-2" in c) and koppen and not koppen[-1]["titel"]:
            koppen[-1]["titel"] = schoon(el)
        elif "oj-ti-art" in c or "title-article-norm" in c:
            if "oj-ti-art" in c and not str(el.parent.get("id", "")).startswith("art_"):
                continue
            num = re.sub(r"^(Article|Artikel)\s*", "", schoon(el)).rstrip(".").strip()
            aid = "art-" + num
            if koppen:
                koppen[-1]["direct"].append(aid)
            for k in stapel:
                k["items"].append(aid)
    return koppen

def naam_uit_celex(celex, taal):
    m = re.match(r"3(\d{4})([RLD])(\d{4})", celex)
    if not m:
        return celex
    soort = {"R": ("Regulation", "Verordening"), "L": ("Directive", "Richtlijn"), "D": ("Decision", "Besluit")}[m.group(2)]
    return f"{soort[0 if taal == 'en' else 1]} (EU) {m.group(1)}/{int(m.group(3))}"

def overwegingen(s):
    if not s:
        return {}
    uit = {}
    for d in s.find_all("div", id=re.compile(r"^rct_\d+$")):
        cellen = d.find_all("td")
        t = tekst(cellen[-1]) if cellen else tekst(d)
        uit[d["id"][4:]] = t
    return uit

TERM = {"en": re.compile(r"^‘([^’]+)’"), "nl": re.compile(r"^[“\"]([^”\"]+)[”\"]")}

def kort_celex(c):
    m = re.match(r"3(\d{4})[A-Z](\d{4})", c or "")
    return f"{m.group(1)}/{int(m.group(2))}" if m else (c or "")

def paras(eenheid):
    """Wat de lezer nodig heeft: soort, nummer en segmenten (tekst, niveau, label), plus bij een
    geconsolideerde tekst de herkomst (s: I ingevoegd, R gewijzigd, D geschrapt), de wijzigende
    handeling (door) en bij een gewijzigd segment de tekst met <ins> en <del> (hd)."""
    uit = []
    for p in eenheid.get("paras", []):
        if p.get("k") == "x":   # geschrapt lid: alleen zichtbaar als de lezer wijzigingen toont
            uit.append({"k": "x", "was": p.get("was"), "gone": p.get("gone", ""), "door": kort_celex(p.get("door"))})
            continue
        b = []
        for blok in p.get("b", []):
            rij = []
            for s in blok:
                seg = {k: v for k, v in (("t", s.get("t", "")), ("d", s.get("d", 0)), ("l", s.get("lnl") or s.get("l"))) if v not in (None, "", 0)}
                if s.get("s") in ("I", "R", "D"):
                    seg["s"] = s["s"]; seg["door"] = kort_celex(s.get("door"))
                    if s.get("hd"):
                        seg["hd"] = s["hd"]
                rij.append(seg)
            b.append(rij)
        if not any(b):
            continue
        rec = {"b": b}
        if p.get("n"):
            rec["n"] = p["n"]
        if p.get("k") and p["k"] != "p":
            rec["k"] = p["k"]
        uit.append(rec)
    return uit

def main():
    cfg_pad, alle, gegevens, uitpad = sys.argv[1:5]
    cfg = json.load(open(cfg_pad, encoding="utf-8"))
    register = json.load(open(os.path.join(alle, "register.json"), encoding="utf-8"))
    index = json.load(open(os.path.join(gegevens, "index.json"), encoding="utf-8"))
    kort = cfg.get("kort", {})
    volgorde = [cfg["hoofdtekst"]] + cfg.get("ook", [])
    recs = {r["celex"]: r for r in [register["hoofdtekst"]] + register["handelingen"]}
    items = sorted(index["handelingen"], key=lambda h: (volgorde.index(h["celex"]) if h["celex"] in volgorde else 99, h["celex"]))
    handelingen, meldingen = [], []
    for h in items:
        rec = recs.get(h["celex"], {})
        if rec.get("geldig") is False and h["celex"] not in volgorde:
            meldingen.append(f"{h['celex']}: niet meer geldig, niet opgenomen")
            continue
        d = json.load(open(os.path.join(gegevens, h["sleutel"] + ".json"), encoding="utf-8"))
        bestanden = rec.get("bestanden") or {}
        s = {t: soep(bestanden.get(TAAL[t])) for t in ("en", "nl")}
        # titel en overwegingen uit het Publicatieblad, ook als de tekst een consolidatie is
        orig = rec.get("origineel") or bestanden
        so = {t: soep(orig.get(TAAL[t])) for t in ("en", "nl")}
        naam, titel, datum = {}, {}, {}
        for t in ("en", "nl"):
            naam[t], datum[t], titel[t] = kop(so[t], t)
        jaar, nr = re.match(r"\d(\d{4})[A-Z](\d{4})", h["celex"]).groups()
        sleutel = (kort.get(h["celex"]) or f"{jaar}/{int(nr)}").lower().replace("/", "-")
        en = {u["id"]: u for u in d["en"]["eenheden"]}
        nl = {u["id"]: u for u in d.get("nl", {}).get("eenheden", [])}
        eenheden, begrippen, mist = [], [], []
        for u in d["en"]["eenheden"]:
            v = nl.get(u["id"])
            if v is None:
                mist.append(u["id"])
            e = {"id": u["id"], "num": u.get("num", ""), "annex": bool(u.get("annex")), "st": u.get("st") or "B",
                 "titel": {"en": u.get("title", ""), "nl": (v or {}).get("title", "")},
                 "en": paras(u), "nl": paras(v) if v else []}
            eenheden.append(e)
            for taal in ("en", "nl"):
                for p in e[taal]:
                    if p.get("k") == "d" and p["b"] and p["b"][0]:
                        m = TERM[taal].match(p["b"][0][0].get("t", ""))
                        if m:
                            begrippen.append({"taal": taal, "term": m.group(1), "id": u["id"], "n": p.get("n")})
        # geheel geschrapte artikelen op hun oude plaats, alleen zichtbaar als de lezer wijzigingen toont
        nl_weg = {g["id"]: g for g in d.get("nl", {}).get("geschrapt", [])}
        for g in d["en"].get("geschrapt", []):
            stub = {"id": g["id"], "num": g.get("num", ""), "annex": False, "weg": True, "st": "D",
                    "titel": {"en": g.get("title", ""), "nl": nl_weg.get(g["id"], {}).get("title", "")},
                    "door": [kort_celex(c) for c in g.get("door", [])], "en": [], "nl": []}
            plek = next((i for i, x in enumerate(eenheden) if x["id"] == g.get("na")), len(eenheden) - 1)
            eenheden.insert(plek + 1, stub)
        ow = {t: overwegingen(so[t]) for t in ("en", "nl")}
        handelingen.append({
            "id": sleutel, "celex": h["celex"], "kort": kort.get(h["celex"]) or f"{jaar}/{int(nr)}",
            "hoofd": h["celex"] in volgorde,
            "wijzigt": titel["en"].lower().startswith("amending"),
            "naam": naam, "titel": titel, "datum": datum,
            "tekst": rec.get("tekst", h["celex"]), "geldt_vanaf": rec.get("geldt_vanaf"),
            "ontbreekt": [{"celex": c, "naam": {t: naam_uit_celex(c, t) for t in ("en", "nl")}} for c in (rec.get("ontbreekt") or [])],
            "indeling": {t: indeling(s[t]) for t in ("en", "nl")},
            "eenheden": eenheden, "begrippen": begrippen, "mist_nl": mist,
            "gewijzigd": any(x.get("st") in ("I", "R", "D") for x in eenheden),
            "overwegingen": [{"n": n, "en": ow["en"].get(n, ""), "nl": ow["nl"].get(n, "")} for n in ow["en"]],
        })
        if mist:
            meldingen.append(f"{h['celex']}: geen Nederlandse tekst voor {', '.join(mist)}")
    # ingangen: verwijzen naar een hoofdstuk, afdeling of hele handeling
    per_celex = {x["celex"]: x for x in handelingen}
    ingangen = []
    for ing in cfg.get("ingangen", []):
        delen = []
        for dl in ing["delen"]:
            x = per_celex.get(dl["celex"])
            if not x:
                meldingen.append(f"ingang: {dl['celex']} niet gevonden"); continue
            if "deel" in dl:
                ids = None
                for k in x["indeling"]["en"]:
                    if k["id"] == dl["deel"]:
                        ids = k["items"]
                if not ids:
                    meldingen.append(f"ingang: {dl['deel']} niet gevonden in {dl['celex']}"); continue
                delen.append({"h": x["id"], "deel": dl["deel"], "van": ids[0], "tot": ids[-1]})
            else:
                delen.append({"h": x["id"]})
        ingangen.append({"titel": ing["titel"], "uitleg": ing.get("uitleg", {}), "delen": delen})
    uit = {"titel": cfg.get("titel", {}), "opgehaald": register.get("opgehaald", ""),
           "handelingen": handelingen, "ingangen": ingangen}
    json.dump(uit, open(uitpad, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for m in meldingen:
        print("  melding:", m)
    print(f"Lezer: {len(handelingen)} handelingen, {sum(len(x['eenheden']) for x in handelingen)} eenheden, "
          f"{os.path.getsize(uitpad):,} bytes")

if __name__ == "__main__":
    main()
