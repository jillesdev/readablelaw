#!/usr/bin/env python3
"""Tekstvergelijking: klopt de tekst van elke leesversie woord voor woord met de bron?

Gebruik: python3 bouw/test_tekst.py [MAP ...]   (zonder MAP: alle EU-leesversies van de algemene lezer)
Per artikel en bijlage, in het Engels en het Nederlands: de woorden uit de gepubliceerde pagina (het gegevensblok in
site/<map>/index.html) tegen de woorden uit het bronbestand van het Publicatiebureau (bouw/alle-<naam>/). De bron wordt
hier los gelezen, met lxml en zonder omzetten.py, zodat een fout in de omzetting niet in beide kanten zit.

Vergeleken worden woorden (letters en cijfers), zonder hoofdletters, leestekens en opmaak. Niet meegeteld:
  - voetnoten en voetnootverwijzingen ( (1), {fn:1} ), consolidatietekens (►M1, ◄, ▼) en de labels van punten (a), (i);
  - eenheden van een eigen consolidatie (die wijken bewust af van de bron, zie wijzigen.py) en geschrapte eenheden;
  - Nederlandse wetgeving (andere bron, eigen controle).
Ook andersom: een artikel of bijlage met tekst in de bron dat niet op de pagina staat, is een FOUT. Een eenheid op de pagina die niet
in de bron is terug te vinden, komt als LET OP in het verslag en telt mee onder "niet vergeleken"; niets valt stil weg.
Een verschil is een FOUT (de site gaat niet online), tenzij het in bouw/test_tekst_uitzonderingen.json staat met een
reden. Het verslag noemt per eenheid de ontbrekende en de extra woorden.
"""
import difflib, glob, json, os, re, sys, warnings
from lxml import etree

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")
warnings.filterwarnings("ignore")

WOORD = re.compile(r"[\w]+", re.U)
MERK = re.compile(r"[►◄▼][A-Z]?\d*")
FN = re.compile(r"\{(?:fn|noot):[^}]*\}")
AFB = re.compile("\ue010[^\ue011]*\ue011")   # afbeelding in de tekst
VOETNOOT = re.compile(r"\(\s*\*?\d+\s*\)")

# Nederlandse nummers als "5 bis" toont de lezer als "5a", net als de Engelse tekst (zelfde ankers in beide talen)
LATIJN = {"bis": "a", "ter": "b", "quater": "c", "quinquies": "d", "sexies": "e", "septies": "f", "octies": "g",
          "nonies": "h", "decies": "i", "undecies": "j", "duodecies": "k", "terdecies": "l", "quaterdecies": "m",
          "quindecies": "n", "sexdecies": "o", "septdecies": "p", "octodecies": "q", "novodecies": "r", "vicies": "s"}
BIS = re.compile(r"\b(\d+|[IVXLC]+)\s+(" + "|".join(LATIJN) + r")\b")
# slotregel van een document in het Publicatieblad: "ELI: http://data.europa.eu/eli/... ISSN 1977-0677 (electronic edition)"
ELI_SLOT = re.compile(r"ELI\s*:\s*http\S+\s+ISSN\s+\d{4}-\d{3}[\dX]\s*\([^)]*\)")

SUP_TERUG = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")

def woorden(t):
    t = MERK.sub(" ", t).replace("Ĳ", "IJ").replace("ĳ", "ij")
    t = re.sub("[⁰¹²³⁴⁵⁶⁷⁸⁹]+", lambda m: " " + m.group(0).translate(SUP_TERUG), t)   # 10²⁵: zoals de bron, 10 25
    t = BIS.sub(lambda m: m.group(1) + LATIJN[m.group(2)], ELI_SLOT.sub(" ", t))
    t = re.sub(r"(\d)(st|nd|rd|th|e|ste|de)\b", r"\1 \2", t)                           # 1st, 1e: zoals de bron, 1 st
    return [w.lower() for w in WOORD.findall(t)]

def weg(n):
    """Element weghalen, de tekst erna (tail) blijft staan."""
    ouder, voor = n.getparent(), n.getprevious()
    if ouder is None:
        return
    if n.tail:
        if voor is not None:
            voor.tail = (voor.tail or "") + n.tail
        else:
            ouder.text = (ouder.text or "") + n.tail
    ouder.remove(n)

# ---------- bron ----------
# De bron in documentvolgorde: alle tekst vanaf het begin van een artikel of bijlage (id art_3, anx_I) tot het begin
# van de volgende hoort bij die eenheid. Zo telt ook een bijlage mee die in de bron geen eigen omhulling heeft.
# Niet meegeteld: koppen van titels, hoofdstukken en afdelingen (die staan in de inhoudsopgave, niet in de eenheid),
# voetnoten, ondertekening en het slot van het document.
OVERSLAAN = {"title-division-1", "title-division-2", "oj-ti-section-1", "oj-ti-section-2", "oj-signatory",
             "oj-doc-end", "oj-note", "note", "footnote", "separator-short", "signatory"}
_BRON = {}
def bron(pad):
    """Bron-id ('art-3', 'annex-I') -> tekst, uit het XHTML-bestand van het Publicatiebureau."""
    if pad in _BRON:
        return _BRON[pad]
    try:
        boom = etree.parse(pad, etree.HTMLParser(encoding="utf-8"))
    except (OSError, etree.XMLSyntaxError):
        _BRON[pad] = None
        return None
    uit, nu, stapel, open_ = {}, None, [], None   # open_: diepte van het element van de eenheid zolang het open is
    slot = set()   # eenheden waarin de ondertekening begon: wat volgt (plaats, datum, namen, ELI) toont de lezer niet
    def voeg(t):
        if nu and t and nu not in slot:
            if nu.startswith("art") and re.match(r"\s*(Done at|Gedaan te)\b", t):
                slot.add(nu)
                return
            uit[nu].append(t)
    for ev, el in etree.iterwalk(boom, events=("start", "end")):
        if not isinstance(el.tag, str):
            if ev == "end" and not any(stapel):
                voeg(el.tail)
            continue
        if ev == "start":
            kl = set((el.get("class") or "").split())
            notitie = bool(kl & {"oj-note", "note"}) and (nu or "").startswith("annex")   # bijlagen: voetnoot als tekst
            sla = bool((kl - ({"oj-note", "note"} if notitie else set())) & OVERSLAAN) or (el.tag == "sup" or "oj-super" in kl or "superscript" in kl) and \
                any(a.tag == "a" for a in el.iterancestors()) and re.fullmatch(r"\s*\(?\s*\*?\d+\s*\)?\s*", "".join(el.itertext()) or "x") is not None
            m = re.fullmatch(r"(art|anx)_([^.]*)", el.get("id") or "")
            if not m and not any(stapel) and ("title-annex-1" in kl or "oj-doc-ti" in kl and open_ is None):
                # bijlagekop zonder anx-id (2021/915 NL)
                kop = re.fullmatch(r"\s*(?:ANNEX|BIJLAGE|BĲLAGE)(?:\s+([IVXLC]+[A-Z]?(?:\s+(?:bis|ter|quater))?))?\s*", "".join(el.itertext()).replace("\xa0", " "))
                if kop:
                    k = "annex-" + BIS.sub(lambda x: x.group(1) + LATIJN[x.group(2)], kop.group(1)).replace(" ", "") if kop.group(1) else "annex"
                    if k not in uit:
                        nu = k; uit[nu] = []
            if m and not any(stapel):
                if m.group(1) == "anx":
                    # het nummer uit de kop: de id's van bijlagen kloppen niet altijd (2023/1795 NL: "anx_", "anx_V"
                    # voor bijlage IV tot en met VIII; 2022/2359: bijlage XV met het id van bijlage V)
                    kop = re.match(r"\s*(?:ANNEX|BIJLAGE|BĲLAGE)\s+([IVXLC]+|\d+)\b", re.sub(r"\s+", " ", "".join(el.itertext())))
                    k = "annex-" + (kop.group(1) if kop else m.group(2))
                else:
                    k = "art-" + m.group(2)
                if k not in uit:   # een tweede element met hetzelfde nummer: de lopende eenheid loopt door
                    nu = k; uit[nu] = []
                    open_ = len(stapel)
            stapel.append(sla)
            if not any(stapel):
                voeg(el.text)
        else:
            stapel.pop()
            if open_ is not None and len(stapel) == open_:
                open_ = None
            if el.tag in ("p", "div", "td", "th", "li", "br", "tr"):
                voeg(" ")
            if not any(stapel):
                voeg(el.tail)
    uit = {k: " ".join(v) for k, v in uit.items()}
    _BRON[pad] = uit
    return uit

# ---------- pagina ----------
def gegevens(pad):
    t = open(pad, encoding="utf-8").read()
    m = re.search(r'<script id="wet" type="application/json">(.*?)</script>', t, re.S)
    return json.loads(m.group(1)) if m else None

def paginatekst(u, taal, titel=True):
    """Kop (nummer en titel) en alle tekst van een eenheid zoals de pagina hem toont, zonder labels. Zonder titel: voor
    eenheden waarvan de lezer de titel afleidt (een wijzigingsartikel krijgt de kop van wat het invoegt)."""
    soort = ("Bijlage" if taal == "nl" else "Annex") if u.get("annex") else ("Artikel" if taal == "nl" else "Article")
    num = u.get("num") or ""
    delen = [num if re.match(r"(?i)(annex|bijlage)\b", num) else f"{soort} {num}", ((u.get("titel") or {}).get(taal) or "") if titel else ""]
    for p in u.get(taal) or []:
        if p.get("k") == "x":
            continue
        if p.get("n"):
            delen.append(str(p["n"]))
        for blok in p.get("b", []):
            for sg in blok:
                if sg.get("del"):
                    continue
                t = " ".join(" ".join(map(str, r)) for r in sg["tabel"]) if sg.get("tabel") else sg.get("t", "")
                delen.append(AFB.sub(" ", FN.sub(" ", t)))
    return " ".join(delen)

def labels(u, taal):
    """Labels van punten en nummers van leden: de pagina toont ze los, de bron in de tekst. Ze tellen niet mee."""
    ls = [str(sg["l"]) for p in u.get(taal) or [] for blok in p.get("b", []) for sg in blok if sg.get("l")] + \
         [str(p["n"]) for p in u.get(taal) or [] if p.get("n")]
    return {w for l in ls for w in woorden(l)}

def verschil(bw, pw, weg):
    """Woorden die in de bron staan en niet op de pagina (mist) en andersom (extra). weg: labels en nummers die de
    pagina los toont en de bron in de tekst heeft (of andersom); die tellen niet mee als ze los staan."""
    mist, extra = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, bw, pw, autojunk=False).get_opcodes():
        if op in ("delete", "replace"):
            mist += [w for w in bw[i1:i2] if w not in weg]
        if op in ("insert", "replace"):
            extra += [w for w in pw[j1:j2] if w not in weg]
    # alleen een andere volgorde of dubbel genoemd telt niet: vergelijk ook als verzameling
    mist_set = [w for w in mist if w not in set(pw)]
    extra_set = [w for w in extra if w not in set(bw)]
    return mist, extra, mist_set, extra_set

def bronsleutel(u, bt):
    """Onder welk id de eenheid van de pagina in de bron staat, of None. Een enige bijlage heet op de pagina 'annex', in de bron anx_1."""
    if u["id"] in bt:
        return u["id"]
    return "annex-1" if u["id"] == "annex" and "annex-1" in bt else None

NIET = {}   # soort -> aantal eenheden (per taal) dat niet is vergeleken

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    rapport = []
    for l in cfg["leesversies"]:
        if l.get("lezer") != "algemeen" or (args and l["map"] not in args):
            continue
        naam = l.get("bouw", l["map"])
        wc = os.path.join(HIER, "wetten", f"{naam}.json")
        if os.path.exists(wc) and json.load(open(wc)).get("bron") == "bwb":
            continue
        pad = os.path.join(SITE, l["map"], "index.html")
        alle = os.path.join(HIER, f"alle-{naam}")
        if not os.path.exists(pad) or not os.path.exists(os.path.join(alle, "register.json")):
            continue
        d, reg = gegevens(pad), json.load(open(os.path.join(alle, "register.json"), encoding="utf-8"))
        recs = {r["celex"]: r for r in ([reg["hoofdtekst"]] if reg.get("hoofdtekst") else []) + reg.get("handelingen", [])}
        for h in d["handelingen"]:
            rec = recs.get(h["celex"], {})
            for taal, tl in (("en", "eng"), ("nl", "nld")):
                # het bestand waaruit de pagina is gebouwd: de geconsolideerde tekst als die er is (veld tekst)
                b = os.path.join(alle, f'{h.get("tekst") or rec.get("tekst") or h["celex"]}_{tl}.xhtml')
                if not os.path.exists(b):
                    b = (rec.get("bestanden") or {}).get(tl)
                    b = b and os.path.join(alle, os.path.basename(b))
                bt = bron(b) if b and os.path.exists(b) else None
                # de hulp zegt welke artikelen worden vergeleken (hulpHtml in lezer.js); een artikel dat stil buiten de vergelijking valt, maakt dat onwaar
                mee = [u for u in h["eenheden"] if not (u.get("weg") or u.get("off") or u.get("nieuw"))]
                sleutel = {u["id"]: bronsleutel(u, bt or {}) for u in h["eenheden"]}
                los = [u for u in mee if u.get(taal) and not sleutel[u["id"]]]
                for soort, us in (("in een besluit zonder artikelen", [u for u in los if u.get("tekst")]),
                                  ("in een Nederlandse bron zonder artikelnummers", [u for u in los if not u.get("tekst") and taal == "nl" and h.get("nl_ongelezen")])):
                    if us:
                        NIET[soort] = NIET.get(soort, 0) + len(us)
                    los = [u for u in los if u not in us]
                if los:
                    NIET["onverwacht"] = NIET.get("onverwacht", 0) + len(los)
                    print(f'LET OP test_tekst: {l["map"]} {h.get("kort")} {taal}: {len(los)} artikelen of bijlagen niet vergeleken ({" ".join(u["id"] for u in los[:5])}), maar de hulp zegt van wel')
                if not bt:
                    continue
                for k in bt.keys() - set(sleutel.values()):   # in de bron, niet op de pagina
                    if woorden(bt[k]):
                        w = woorden(bt[k])
                        rapport.append({"m": l["map"], "h": h.get("kort"), "u": k, "taal": taal, "bron": len(w), "mist": w, "extra": [], "ms": w, "es": []})
                for u in mee:
                    if not sleutel[u["id"]]:
                        continue
                    tekst = bt[sleutel[u["id"]]]
                    bw = woorden(tekst)
                    weg = labels(u, taal)
                    if re.search(r"\{(?:fn|noot):", json.dumps(u.get(taal), ensure_ascii=False)) or VOETNOOT.search(tekst):
                        weg |= {str(i) for i in range(1, 100)}   # voetnootnummers staan op de pagina en in de bron anders
                    mist, extra, ms, es = min((verschil(bw, woorden(paginatekst(u, taal, t)), weg) for t in (True, False)),
                                              key=lambda v: len(v[0]) + len(v[1]))
                    rapport.append({"m": l["map"], "h": h.get("kort"), "u": u["id"], "taal": taal, "bron": len(bw),
                                    "mist": mist, "extra": extra, "ms": ms, "es": es})
    return rapport

def verslag():
    uitz = json.load(open(os.path.join(HIER, "test_tekst_uitzonderingen.json"), encoding="utf-8"))
    r = main()
    fouten, bekend, gebruikt = [], 0, set()
    for x in r:
        if not (x["mist"] or x["extra"]):
            continue
        sleutel = f'{x["m"]} {x["h"]} {x["u"]} {x["taal"]}'
        u = uitz.get(sleutel)
        if u and sorted(u.get("mist", [])) == sorted(x["mist"]) and sorted(u.get("extra", [])) == sorted(x["extra"]):
            bekend += 1; gebruikt.add(sleutel)
            continue
        fouten.append(f'FOUT {sleutel}: tekst wijkt af van de bron'
                      + (f'; ontbreekt op de pagina: {" ".join(x["mist"][:40])}{" …" if len(x["mist"]) > 40 else ""}' if x["mist"] else "")
                      + (f'; extra op de pagina: {" ".join(x["extra"][:40])}{" …" if len(x["extra"]) > 40 else ""}' if x["extra"] else "")
                      + (" (staat in test_tekst_uitzonderingen.json met andere woorden: opnieuw nakijken)" if u else ""))
    mappen = [a for a in sys.argv[1:] if not a.startswith("-")]
    oud = [k for k in uitz if not k.startswith("_") and k not in gebruikt and (not mappen or k.split()[0] in mappen)]
    for f in fouten:
        print(f)
    for k in oud:
        print(f"LET OP test_tekst: uitzondering '{k}' komt niet meer voor; haal hem weg uit test_tekst_uitzonderingen.json")
    print(f"test_tekst: {len(r)} artikelen en bijlagen vergeleken met de bron, {len(fouten)} fout(en), {bekend} bekend (test_tekst_uitzonderingen.json)"
          + (f'; niet vergeleken: {", ".join(f"{n} {s}" for s, n in NIET.items())}' if NIET else ""))
    return 1 if fouten else 0

if __name__ == "__main__":
    sys.exit(verslag())
