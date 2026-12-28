#!/usr/bin/env python3
"""Zet in het gegevensblok van de algemene lezer bij elke tekst de links: sg["x"] = [[begin, eind, doel], ...], bij een
overweging o["x"] = {"en": [...], "nl": [...]}. De tekst zelf blijft ongewijzigd. De herkenning staat in ../links.py.
Gebruikt door bouw_lezer.py. Nederlandse wetgeving (bwb) houdt de links uit de bron."""
import json, os, re, sys

BOUW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BOUW)
import links

ADEQUAAT = re.compile(r"\badequa(?:te|cy)\b.*\b(?:protection|personal data)\b", re.I)   # adequaatheidsbesluit: de bijlagen gaan over buitenlands recht

WIJZIGT = re.compile(r"(?:on )?amending\b")    # "on amending Decision 2008/411/EC ..."

def artikelen_in(pad):
    """De artikelnummers in een opgehaalde tekst (Publicatieblad of geconsolideerd), zonder de hele omzetting te doen."""
    if not pad or not os.path.exists(pad):
        return set()
    t = open(pad, encoding="utf-8").read()
    return set(re.findall(r'\bid="art_(\d+[a-z]*)"', t)) | set(re.findall(r'class="title-article-norm"[^>]*>\s*Article(?:\s|&nbsp;|&#160;)+(\d+[a-z]*)\b', t))

class Doelen:
    """Van een verwijzing naar een adres: op deze pagina, in een andere leesversie, of op EUR-Lex."""
    def __init__(self, w, site):
        self.w, self.site, self.adressen = w, site, links.Adressen()
        self.per, self.ankers = {}, {}
        for h in w["handelingen"]:
            self.per.setdefault(h["celex"], h)
            a = self.ankers[h["id"]] = {}
            for u in h["eenheden"]:
                if not u.get("weg"):
                    a[u["id"]] = {p["n"]: ("def-" if p.get("k") == "d" else "") + p["n"] for p in u["en"] if p.get("n") and p.get("k") != "x"}
    def heeft(self, h):
        """Heeft deze wet artikel nr met dit lid of deze letter? None: het artikel heeft geen genummerde leden."""
        punten = {u["id"]: {s["l"] for p in u["en"] for blok in p.get("b", []) for s in blok if s.get("l")} for u in h["eenheden"]}
        def f(nr, lid):
            a = self.ankers[h["id"]].get(f"art-{nr}")
            if a is None:
                return False
            if lid and lid.isalpha():
                return lid in punten[f"art-{nr}"]
            return True if not lid or lid in a else (None if not a else False)
        return f
    def adres(self, r, h, taal):
        c = r.celex
        if not c:
            return None
        op = self.per.get(c)
        if r.soort == "bijlage":    # een bijlage van een andere handeling krijgt geen link
            return f"#{h['id']}/annex-{r.nr}" if op is h and f"annex-{r.nr}" in self.ankers[h["id"]] else None
        if r.soort == "naam":
            if op:
                return None if op is h else f"#{op['id']}"
            return self.site[c]["basis"] if c in self.site else self.adressen.eurlex(r, taal)
        if op:
            a = self.ankers[op["id"]].get(f"art-{r.nr}")
            if a is None:
                return None if op is h else f"#{op['id']}"
            return f"#{op['id']}/art-{r.nr}" + (f"-{a[r.lid]}" if taal == "en" and r.lid in a else "")
        if c in self.site:
            s = self.site[c]
            return s["art"].replace("{n}", r.nr) if r.nr in s["artikelen"] else s["basis"]
        return self.adressen.eurlex(r, taal)

def _utf16(t, i):
    return i + sum(ord(c) > 0xFFFF for c in t[:i])   # JavaScript telt een teken buiten het basisvlak als twee

def zet_links(w, site):
    """Vult de links in; geeft (aantal links, aantal tegenspraken tussen Engels en Nederlands, meldingen)."""
    d = Doelen(w, site)
    n = tegen = 0
    bestaat = lambda c: c in d.per or c in site or d.adressen.bestaat(c)
    for h in w["handelingen"]:
        eigen_bijlage = not ADEQUAAT.search(h["titel"].get("en", ""))
        basis = {"celex": h["celex"], "wijzigt": h["wijzigt"] or bool(WIJZIGT.match(h["titel"].get("en", ""))), "heeft": d.heeft(h), "hoofd": h["hoofd"], "bijlage_eigen": eigen_bijlage}
        def maak(r, t, taal):
            if not r.hoofd:
                return None
            doel = d.adres(r, h, taal)
            return [_utf16(t, r.wb), _utf16(t, r.en if taal == "nl" and r.soort == "art" else r.e), doel] if doel else None
        for u in h["eenheden"]:
            for bron in (u, u.get("off")):
                if not bron or u.get("weg"):
                    continue
                per = {}
                for taal in ("en", "nl"):
                    ps = [p for p in bron.get(taal) or [] if p.get("k") != "x"]
                    segs = [[s for blok in p["b"] for s in blok] for p in ps]
                    stuk = dict(basis, soort="bijlage" if u.get("annex") else "artikel", titel=(bron.get("titel") or u["titel"]).get(taal))
                    refs = links.verwijzingen([[("" if s.get("tabel") else s.get("t", ""), s.get("d", 0)) for s in rij] for rij in segs], taal, stuk)
                    gezien = {}
                    for p, rij, rr in zip(ps, segs, refs):
                        k = (p.get("k"), p.get("n")); gezien[k] = gezien.get(k, 0) + 1
                        per.setdefault(k + (gezien[k],), {})[taal] = (rij, rr)
                for paar in per.values():
                    if len(paar) == 2:
                        tegen += links.vergelijk(*[[r for x in paar[t][1] for r in x] for t in ("en", "nl")], h["celex"], bestaat)
                    for taal, (rij, rr) in paar.items():
                        for s, x in zip(rij, rr):
                            x = [y for y in (maak(r, s.get("t", ""), taal) for r in x) if y]
                            if x:
                                s["x"] = x; n += len(x)
        for celex, lijst in [(h["celex"], h["overwegingen"])] + [(o["celex"], o["overwegingen"]) for o in h.get("owWijz", [])]:
            # in de overwegingen van een wijzigingsbesluit is een artikel zonder naam van dat besluit of van de gewijzigde wet
            stuk = dict(basis, celex=celex, soort="overweging", wijzigt=basis["wijzigt"] or celex != h["celex"])
            for o in lijst:
                rr = {t: links.verwijzingen([[(o[t], 0)]], t, stuk)[0][0] for t in ("en", "nl")}
                tegen += links.vergelijk(rr["en"], rr["nl"], celex, bestaat)
                x = {t: [y for y in (maak(r, o[t], t) for r in rr[t]) if y] for t in ("en", "nl")}
                x = {t: v for t, v in x.items() if v}
                if x:
                    o["x"] = x; n += sum(map(len, x.values()))
    return n, tegen, d.adressen.melding()
