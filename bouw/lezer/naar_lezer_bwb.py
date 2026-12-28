#!/usr/bin/env python3
"""Zet Nederlandse regelingen uit het BWB om naar het gegevensblok van de algemene lezer.

Gebruik: python3 naar_lezer_bwb.py WETCONFIG.json ALLE UIT.json

- WETCONFIG: bouw/wetten/<naam>.json met "bron": "bwb", de regelingen (bwb, kort), titel en ingangen.
- ALLE: de map met de XML-toestanden en register.json (ophalen_bwb.py).

Zelfde gegevensblok als naar_lezer.py, maar alleen in het Nederlands. Verwijzingen komen uit de
bron zelf (intref en extref, met BWB-nummer en artikel): naar een regeling in deze leesversie
wordt een link binnen de pagina, naar andere wetgeving een link naar wetten.overheid.nl.
In de tekst staan ze als U+E000 doel U+E001 tekst U+E002; lezer.js maakt er links van.
"""
import json, os, re, sys
from lxml import etree

BEGIN, MIDDEN, EIND = "", "", ""
STRUCTUUR = {"deel", "boek", "titeldeel", "hoofdstuk", "afdeling", "paragraaf", "sub-paragraaf", "sub-afdeling"}
MAAND = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september",
         "oktober", "november", "december"]

def datum_nl(iso):
    j, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {MAAND[m - 1]} {j}"

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

class Omzetter:
    def __init__(self, eigen):
        self.eigen = eigen   # BWB-nummer -> tabbladsleutel

    def doel(self, el):
        doc = el.get("doc", "")
        if doc.startswith("http"):
            return doc
        if doc.startswith("CELEX:"):
            return "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=" + doc
        m = re.match(r"jci1\.3:c:(BWB[RV]\d+)(.*)", doc)
        if not m:
            return None
        bwb, rest = m.groups()
        par = dict(re.findall(r"&([a-z]+)=([^&]+)", rest))
        if bwb in self.eigen:
            if "artikel" in par:
                return f"#{self.eigen[bwb]}/art-{par['artikel'].lower()}" + (f"-{par['lid']}" if "lid" in par else "")
            return f"#{self.eigen[bwb]}"
        rest = re.sub(r"&[zg]=[^&]*", "", rest)
        return f"https://wetten.overheid.nl/jci1.3:c:{bwb}{rest}"

    def inline(self, el):
        """Tekst van een element, met verwijzingen als markering."""
        uit = [el.text or ""]
        for k in el:
            if not isinstance(k.tag, str) or k.tag == "meta-data":
                pass
            elif k.tag in ("intref", "extref"):
                t = "".join(k.itertext()).strip()
                d = self.doel(k)
                uit.append(f"{BEGIN}{d}{MIDDEN}{t}{EIND}" if d and t else t)
            elif k.tag == "redactie":
                t = self.inline(k).strip()
                uit.append(t if t.lower() == "vervallen" else f"[{t}]")
            else:
                uit.append(self.inline(k))
            uit.append(k.tail or "")
        return re.sub(r"\s+", " ", "".join(uit))

    def segmenten(self, el, d):
        """Alinea's en lijsten binnen een lid, artikel of onderdeel."""
        uit = []
        for k in el:
            if not isinstance(k.tag, str) or k.tag in ("kop", "meta-data", "lidnr", "li.nr"):
                continue
            if k.tag in ("al", "tussenkop", "redactie"):
                t = self.inline(k).strip()
                if k.tag == "redactie" and t.lower() != "vervallen":
                    t = f"[{t}]"
                if t:
                    uit.append({"t": t, "d": d} if d else {"t": t})
            elif k.tag == "lijst":
                for li in k.findall("li"):
                    uit += self.punt(li, d + 1)
            elif k.tag == "lid":
                uit += self.segmenten(k, d)
            else:
                uit += self.segmenten(k, d)
        return uit

    def punt(self, li, d):
        nr = (li.findtext("li.nr") or "").strip().rstrip(".")
        segs = self.segmenten(li, d)
        if segs:
            segs[0] = dict(segs[0], d=d)
            if nr and nr not in ("–", "-", "•"):
                segs[0]["l"] = nr
        return segs

    def artikel(self, a, begrippen):
        nr = (a.findtext("kop/nr") or "").strip()
        titel = self.inline(a.find("kop/titel")).strip() if a.find("kop/titel") is not None else ""
        uid = "art-" + nr.replace(" ", "").lower()
        paras = []
        leden = a.findall("lid")
        if not leden:
            leden = [a]
        for lid in leden:
            n = (lid.findtext("lidnr") or "").strip().rstrip(".") if lid is not a else None
            # begripsbepalingen: "... wordt verstaan onder:" gevolgd door een lijst
            intro = lid.find("al")
            if intro is not None and re.search(r"verstaan onder:?\s*$", self.inline(intro)) and lid.find("lijst") is not None:
                voor = []
                for k in lid:
                    if k.tag == "lijst":
                        break
                    if k.tag == "al":
                        voor.append({"t": self.inline(k).strip()})
                rec = {"b": [voor]}
                if n:
                    rec["n"] = n
                paras.append(rec)
                for li in lid.find("lijst").findall("li"):
                    ln = (li.findtext("li.nr") or "").strip().rstrip(".")
                    segs = self.segmenten(li, 0)
                    if not segs:
                        continue
                    rec = {"k": "d", "n": ln, "b": [segs]}
                    if n and any(p.get("k") == "d" and p.get("n") == ln for p in paras):     # een tweede lijst in dit artikel: ook daar een onderdeel a
                        rec["lid"] = n
                    paras.append(rec)
                    kaal = re.sub(f"{BEGIN}[^{MIDDEN}]*{MIDDEN}([^{EIND}]*){EIND}", r"\1", segs[0]["t"])
                    m = re.match(r"^([^:;]{2,80}):\s", kaal)
                    if m:
                        begrippen.append({"taal": "nl", "term": m.group(1).strip(), "id": uid, "n": ln, **({"lid": n} if "lid" in rec else {})})
                na = [{"t": self.inline(k).strip()} for k in lid.findall("al")[len(voor):] if k.getprevious() is not None and k.getprevious().tag == "lijst"]
                if na:
                    paras.append({"b": [na]})
                continue
            segs = self.segmenten(lid, 0)
            if segs:
                rec = {"b": [segs]}
                if n:
                    rec["n"] = n
                paras.append(rec)
        return {"id": uid, "num": nr, "annex": False, "titel": {"nl": titel, "en": titel},
                "nl": paras, "en": [], "vervallen": a.get("status") == "vervallen"}

    def bijlage(self, b, i):
        nr = (b.findtext("kop/nr") or "").strip()
        kt = b.find("kop/titel")
        titel = self.inline(kt).strip() if kt is not None else ""
        titel = re.sub(f"{BEGIN}[^{MIDDEN}]*{MIDDEN}([^{EIND}]*){EIND}", r"\1", titel)
        segs = self.segmenten(b, 0)
        return {"id": "annex-" + (slug(nr) or str(i)), "num": nr, "annex": True,
                "titel": {"nl": titel, "en": titel}, "nl": [{"b": [segs]}] if segs else [], "en": []}

    def indeling(self, wettekst):
        koppen = []
        def loop(el, niveau, stapel):
            for k in el:
                if not isinstance(k.tag, str):
                    continue
                if k.tag in STRUCTUUR:
                    label = " ".join(x for x in ((k.findtext("kop/label") or "").strip(), (k.findtext("kop/nr") or "").strip()) if x)
                    kt = k.find("kop/titel")
                    titel = re.sub(f"{BEGIN}[^{MIDDEN}]*{MIDDEN}([^{EIND}]*){EIND}", r"\1", self.inline(kt).strip()) if kt is not None else ""
                    kop = {"id": k.get("bwb-ng-variabel-deel") or f"k{len(koppen) + 1}", "niveau": niveau,
                           "label": label, "titel": titel, "direct": [], "items": []}
                    koppen.append(kop)
                    loop(k, niveau + 1, stapel + [kop])
                elif k.tag == "artikel":
                    aid = "art-" + (k.findtext("kop/nr") or "").strip().replace(" ", "").lower()
                    if stapel:
                        stapel[-1]["direct"].append(aid)
                    for kp in stapel:
                        kp["items"].append(aid)
        loop(wettekst, 1, [])
        return koppen

def intitule_tekst(el):
    """Tekst van de intitule zonder het blok meta-data (Staatsblad, datums), dat in de XML binnen de intitule staat."""
    if el is None:
        return ""
    delen = [el.text or ""]
    for k in el:
        if k.tag != "meta-data":
            delen.append("".join(k.itertext()))
        delen.append(k.tail or "")
    return re.sub(r"\s+", " ", "".join(delen)).strip()

def main():
    cfg_pad, alle, uitpad = sys.argv[1:4]
    cfg = json.load(open(cfg_pad, encoding="utf-8"))
    register = json.load(open(os.path.join(alle, "register.json"), encoding="utf-8"))
    eigen = {r["bwb"]: slug(r["kort"]) for r in cfg["regelingen"]}
    kort = {r["bwb"]: r["kort"] for r in cfg["regelingen"]}
    om = Omzetter(eigen)
    handelingen = []
    for rec in register["regelingen"]:
        bwb = rec["bwb"]
        root = etree.parse(os.path.join(alle, rec["bestand"])).getroot()
        wettekst = root.find(".//wettekst")
        if wettekst is None:
            wettekst = root.find(".//regeling-tekst")   # ministeriële regeling
        naam = (root.findtext(".//citeertitel") or kort[bwb]).strip()
        intitule = intitule_tekst(root.find(".//intitule"))
        begrippen, eenheden = [], []
        for a in wettekst.iter("artikel"):
            eenheden.append(om.artikel(a, begrippen))
        for i, b in enumerate(root.iter("bijlage"), 1):
            eenheden.append(om.bijlage(b, i))
        d = datum_nl(rec["geldt_vanaf"])
        indeling = om.indeling(wettekst)
        handelingen.append({
            "id": eigen[bwb], "celex": bwb, "kort": kort[bwb], "hoofd": True, "wijzigt": False, "bwb": True, "label": "NL",
            "naam": {"nl": naam, "en": naam}, "titel": {"nl": intitule, "en": intitule}, "datum": {"nl": "", "en": ""},
            "tekst": bwb, "geldt_vanaf": rec["geldt_vanaf"],
            "bron": {"nl": f"Tekst: Basiswettenbestand van overheid.nl ({bwb}), versie geldend vanaf {d}.",
                     "en": f"Text: Dutch legislation database at overheid.nl ({bwb}), version in force from {d}."},
            "link": f"https://wetten.overheid.nl/{bwb}/{rec['geldt_vanaf']}",
            "indeling": {"nl": indeling, "en": indeling},
            "eenheden": eenheden, "begrippen": begrippen, "mist_nl": [], "overwegingen": [], "ontbreekt": [],
        })
        print(f"  {kort[bwb]:14} {bwb} {rec['toestand']}: {len(eenheden)} eenheden, {len(indeling)} koppen, {len(begrippen)} begrippen")
    uit = {"titel": cfg.get("titel", {}), "opgehaald": register.get("opgehaald", ""), "talen": ["nl"],
           "voet": {"nl": "Teksten: Basiswettenbestand van overheid.nl. Nederlandse wet- en regelgeving is vrij van auteursrecht (artikel 11 Auteurswet).",
                    "en": "Texts: Dutch legislation database at overheid.nl. Dutch legislation is not subject to copyright (Article 11 of the Dutch Copyright Act)."},
           "handelingen": handelingen, "ingangen": []}
    json.dump(uit, open(uitpad, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Lezer: {len(handelingen)} regelingen, {sum(len(h['eenheden']) for h in handelingen)} eenheden, {os.path.getsize(uitpad):,} bytes")

if __name__ == "__main__":
    main()
