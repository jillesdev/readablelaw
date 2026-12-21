#!/usr/bin/env python3
"""Controleert de gebouwde site op fouten die je bij het bouwen niet ziet.

Gebruik: python3 bouw/test_leesversies.py [MAP ...] [--eidas OUDE_EIDAS.html]
  zonder MAP: alle leesversies uit site.json. Draai het na bouw_alles.py en site.py (de workflow doet dat).
  --eidas PAD  vergelijkt site/eidas/index.html byte voor byte met PAD (harde regel 4), zonder de tellerregel.

FOUT (stopt de workflow, de site gaat dan niet online):
  - een leesversie uit site.json is niet gebouwd
  - de werkset lekt: een openbare pagina linkt ernaar, de sitemap noemt hem, of noindex ontbreekt
  - resten van de bron in de tekst: tekens van de consolidatie (►, ◄, ▼), voetnootverwijzingen als tekst ("( *1 )"),
    losse opmaakcode
  - een afbeelding in de tekst zonder bestand in site/<map>/img/
  - site/verbanden.json of de matrixpagina site/verbanden/ ontbreekt, of verbanden.json noemt een wet uit de werkset
LET OP (melden, de site gaat wel online):
  - een artikel zonder tekst, of met alleen een aanhef die eindigt op een dubbele punt
  - een artikel "Definitions" zonder begrippen, of met minder begrippen dan termen tussen aanhalingstekens
  - Engels en Nederlands lopen uiteen: een artikel ontbreekt in een taal of is veel korter of langer
  - een artikel is veel korter dan in de bron (bouw/alle-*/): er is bij het omzetten tekst verloren gegaan
  - veel minder verwijzingen tussen de wetten dan verwacht (MIN_VERWIJZINGEN)
  - veel minder overgenomen begrippen dan verwacht (MIN_OVERGENOMEN), of de begrippenkaart ontbreekt
"""
import glob, html, json, os, re, sys, warnings
from lxml import etree

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
SITE = os.path.join(HOOFD, "site")
warnings.filterwarnings("ignore")

FOUTEN, MELDINGEN, BEKEND = [], [], []
UITZONDERINGEN = json.load(open(os.path.join(HIER, "test_uitzonderingen.json"), encoding="utf-8"))
def fout(waar, wat): FOUTEN.append(f"FOUT {waar}: {wat}")
def let_op(waar, wat):
    """Een melding, tenzij die in test_uitzonderingen.json staat (nagekeken en in orde)."""
    (BEKEND if waar in UITZONDERINGEN else MELDINGEN).append(f"LET OP {waar}: {wat}")

TERM_EN = re.compile(r"^\s*(?:\(?[0-9a-z]{1,4}[.)]\s*)?‘([^’]+)’")
DEFTITEL = re.compile(r"^(Definitions?|Definities)$")
REST = [(re.compile(r"[►◄▼]"), "teken van de consolidatie"),
        (re.compile(r"⟦[BIRCD]\|"), "herkomstteken van de bouw"),
        (re.compile("[\uf000-\uf8ff]"), "symboolteken uit het privébereik (zoals U+F106 voor een koppelteken)"),
        (re.compile(r"\(\s*\*\d+\s*\)"), "voetnootverwijzing als tekst"),
        (re.compile(r"</?(p|div|span|table|td|tr|a)\b[^>]*>|&(lt|gt|amp|nbsp);"), "opmaakcode")]
FN = re.compile(r"\s*\{(fn|noot):[^}]*\}")
# grenzen voor de meldingen; bewust ruim, zodat er geen vals alarm is (zie de README)
MIN_BRON = 0.6          # artikel op de pagina minstens 60% van de tekst in de bron
TAAL = (0.55, 1.9)      # Nederlands tussen 55% en 190% van het Engels
MIN_LENGTE = 400        # alleen artikelen met minstens zoveel tekens vergelijken
MIN_VERWIJZINGEN = 400  # verwijzingen tussen de wetten vanuit de hoofdteksten (7 december 2026: 497)
MIN_OVERGENOMEN = 120   # overgenomen definities op de begrippenkaart (8 december 2026: 160)

def gegevens(pad):
    t = open(pad, encoding="utf-8").read()
    m = re.search(r'<script id="wet" type="application/json">(.*?)</script>', t, re.S)
    return t, (json.loads(m.group(1)) if m else None)

def segmenten(paras):
    return [sg for p in paras or [] if p.get("k") != "x" for blok in p.get("b", []) for sg in blok if not sg.get("del")]

def tekst(paras):
    return " ".join(FN.sub("", sg.get("t", "")) for sg in segmenten(paras)).strip()

def kort(s, n=90):
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[:n] + "…"

# ---------- bron: tekst per artikel en bijlage uit bouw/alle-<naam>/ ----------

_BRON = {}
def bron_eenheden(pad):
    """Bron-id ('art-3', 'annex-I') -> aantal tekens, uit het XHTML-bestand van het Publicatiebureau."""
    if pad in _BRON:
        return _BRON[pad]
    uit = {}
    try:
        boom = etree.parse(pad, etree.HTMLParser(encoding="utf-8"))
    except (OSError, etree.XMLSyntaxError):
        _BRON[pad] = None
        return None
    for el in boom.iter():
        i = el.get("id") or ""
        m = re.fullmatch(r"(art|anx)_([^.]+)", i)
        if not m:
            continue
        for n in el.xpath('.//*[contains(@class,"oj-note") or contains(@class,"note")]'):
            n.getparent().remove(n)
        t = re.sub(r"[►◄▼][A-Z]?\d*|\s+", " ", "".join(el.itertext())).strip()
        sleutel = ("art-" if m.group(1) == "art" else "annex-") + m.group(2)
        if sleutel in uit:
            # hetzelfde id twee keer in de bron (2022/2359: bijlage XV heeft het id van bijlage V): naam uit de kop
            k = re.match(r"(?:ANNEX|BIJLAGE) ([IVXLC]+)\b", t)
            sleutel = "annex-" + k.group(1) if k and m.group(1) == "anx" else None
        if sleutel and sleutel not in uit:
            uit[sleutel] = len(t)
    _BRON[pad] = uit
    return uit

def bronbestand(alle, rec):
    best = (rec.get("bestanden") or {}).get("eng")
    if not best:
        return None
    p = os.path.join(alle, os.path.basename(best))
    return p if os.path.exists(p) else None

# ---------- per leesversie ----------

def lezer(l, cfg_site, werkset_mappen):
    waar = l["map"]
    pad = os.path.join(SITE, l["map"], "index.html")
    t, d = gegevens(pad)
    openbaar = l.get("onderdeel", "digitaal") == "digitaal"
    if openbaar:
        for m in werkset_mappen:
            if re.search(rf'\.\./{re.escape(m)}/', t):
                fout(waar, f"openbare pagina linkt naar de werkset (../{m}/)")
        if 'name="robots" content="noindex"' in t:
            fout(waar, "openbare pagina heeft noindex")
    elif 'name="robots" content="noindex"' not in t:
        fout(waar, "werksetpagina zonder noindex")
    if d is None:
        return
    # afbeeldingen: elk teken in de tekst heeft een bestand in site/<map>/img/
    for n in sorted(set(re.findall("\ue010([0-9a-f]{16}\\.(?:jpg|png|gif))(?:@\\d+)?\ue011", t))):
        if not os.path.exists(os.path.join(SITE, l["map"], "img", n)):
            fout(waar, f"afbeelding img/{n} ontbreekt")
    wetcfg_pad = os.path.join(HIER, "wetten", f"{l.get('bouw', l['map'])}.json")
    wetcfg = json.load(open(wetcfg_pad, encoding="utf-8")) if os.path.exists(wetcfg_pad) else {}
    alle = os.path.join(HIER, f"alle-{l.get('bouw', l['map'])}")
    reg = json.load(open(os.path.join(alle, "register.json"), encoding="utf-8")) if os.path.exists(os.path.join(alle, "register.json")) else {}
    recs = {r["celex"]: r for r in ([reg["hoofdtekst"]] if reg.get("hoofdtekst") else []) + reg.get("handelingen", [])}
    for h in d["handelingen"]:
        hw = f"{waar} {h.get('kort', h['id'])}"
        bwb = wetcfg.get("bron") == "bwb" or h.get("bwb")
        # koppeling overwegingen-artikelen (bouw/overwegingen/<celex>.json): elke overweging en elk artikel bestaat,
        # en de koppeling komt op de pagina terecht
        kp = os.path.join(HIER, "overwegingen", h["celex"] + ".json")
        if os.path.exists(kp):
            k = json.load(open(kp, encoding="utf-8"))["koppeling"]
            ow_n = {o["n"] for o in h.get("overwegingen", [])}
            ids = {u["id"] for u in h["eenheden"]}
            if set(k) - ow_n:
                fout(hw, f"koppeling noemt overwegingen die niet op de pagina staan: {sorted(set(k) - ow_n)[:5]}")
            weg = sorted({a for v in k.values() for a in v["a"]} - ids)
            if weg:
                fout(hw, f"koppeling noemt artikelen die niet op de pagina staan: {weg[:5]}")
            op = {n for u in h["eenheden"] for n in u.get("ow", [])}
            nodig = {n for n, v in k.items() if v["a"] and n in ow_n and set(v["a"]) & ids}
            if nodig - op:
                fout(hw, f"{len(nodig - op)} gekoppelde overwegingen staan bij geen artikel op de pagina")
        # overwegingen van wijzigingsbesluiten: zelfde controle, met de koppeling per eenheid in owb
        for w in h.get("owWijz", []):
            kpw = os.path.join(HIER, "overwegingen", w["celex"] + ".json")
            ow_n = {o["n"] for o in w["overwegingen"]}
            if not os.path.exists(kpw):
                fout(hw, f"overwegingen van {w['kort']} zonder koppeling (bouw/overwegingen/{w['celex']}.json)"); continue
            k = json.load(open(kpw, encoding="utf-8"))["koppeling"]
            ids = {u["id"] for u in h["eenheden"]}
            if set(k) - ow_n:
                fout(hw, f"koppeling {w['kort']} noemt overwegingen die niet op de pagina staan: {sorted(set(k) - ow_n)[:5]}")
            weg = sorted({a for v in k.values() for a in v["a"]} - ids)
            if weg:
                fout(hw, f"koppeling {w['kort']} noemt artikelen die niet op de pagina staan: {weg[:5]}")
            op = {n for u in h["eenheden"] for n in (u.get("owb") or {}).get(w["kort"], [])}
            nodig = {n for n, v in k.items() if v["a"] and n in ow_n and set(v["a"]) & ids}
            if nodig - op:
                fout(hw, f"{len(nodig - op)} gekoppelde overwegingen van {w['kort']} staan bij geen artikel op de pagina")
            if not all(o["nl"] for o in w["overwegingen"]):
                fout(hw, f"overwegingen van {w['kort']} zonder Nederlandse tekst")
        per_def = {}
        for b in h.get("begrippen", []):
            if b["taal"] == "en":
                per_def[b["id"]] = per_def.get(b["id"], 0) + 1
        bron = None if bwb or h.get("eigen") else (lambda p: p and bron_eenheden(p))(bronbestand(alle, recs.get(h["celex"], {})))
        for u in h["eenheden"]:
            if u.get("weg") or u.get("vervallen") or re.fullmatch(r"\[(Gereserveerd|Vervallen|Reserved|deleted)\]", ((u.get("titel") or {}).get("nl") or "").strip(), re.I):
                continue
            uw = f"{hw} {u['id']}"
            en, nl = tekst(u.get("en")), tekst(u.get("nl"))
            # resten van de bron
            for taal, s in (("en", en), ("nl", nl)):
                for rx, wat in REST:
                    m = rx.search(s)
                    if m:
                        fout(uw, f"{wat} in de tekst ({taal}): …{kort(s[max(0, m.start() - 40):m.end() + 40], 100)}…")
                        break
            # leeg of alleen een aanhef
            hoofd = en or nl
            if not hoofd:
                let_op(uw, "geen tekst")
            elif hoofd.rstrip().endswith(":") and len(segmenten(u.get("en") or u.get("nl"))) <= 1:
                let_op(uw, f"alleen een aanhef: '{kort(hoofd)}'")
            if bwb:
                continue
            # definities
            titel = (u.get("titel") or {}).get("en") or ""
            termen = sum(1 for sg in segmenten(u.get("en")) if TERM_EN.match(sg.get("t", "")))
            # (zonder termen tussen aanhalingstekens geen melding: dan verwijst het artikel naar definities elders,
            # zoals 2026/2098 art. 2; een weggevallen definitielijst vangen de andere controles)
            if DEFTITEL.match(titel) and termen:
                if per_def.get(u["id"], 0) < termen * 0.8:
                    let_op(uw, f"{per_def.get(u['id'], 0)} begrippen herkend, {termen} termen tussen aanhalingstekens")
            # Engels en Nederlands
            if en and not nl and u["id"] not in (h.get("mist_nl") or []):
                let_op(uw, "geen Nederlandse tekst")
            elif len(en) >= MIN_LENGTE and nl and not (TAAL[0] <= len(nl) / len(en) <= TAAL[1]):
                let_op(uw, f"Nederlands {len(nl)} tekens, Engels {len(en)}: lopen uiteen")
            # volledigheid tegen de bron
            if bron and u["id"] in bron and bron[u["id"]] >= MIN_LENGTE and u.get("st") not in ("I", "R"):
                op = len(en) + len(titel) + len(u.get("num") or "") + 10
                if op < bron[u["id"]] * MIN_BRON:
                    let_op(uw, f"{len(en)} tekens op de pagina, {bron[u['id']]} in de bron: tekst verloren bij het omzetten?")

def site_controle(cfg):
    ws = cfg.get("werkset", {}).get("map", "werkset")
    werkset_mappen = [l["map"] for l in cfg["leesversies"] if l.get("onderdeel") == "werkset"] + [ws]
    p = os.path.join(SITE, ws, "index.html")
    if not os.path.exists(p):
        fout(ws, "werksetpagina ontbreekt")
    elif 'name="robots" content="noindex"' not in open(p, encoding="utf-8").read():
        fout(ws, "werksetpagina zonder noindex")
    sm = os.path.join(SITE, "sitemap.xml")
    if os.path.exists(sm):
        t = open(sm, encoding="utf-8").read()
        for m in werkset_mappen:
            if f"/{m}/<" in t:
                fout("sitemap.xml", f"noemt de werkset ({m})")
    # verwijzingen tussen de wetten (chorddiagram op de startpagina, bouw/verwijzingen.py)
    vb = os.path.join(SITE, "verbanden.json")
    if not os.path.exists(vb):
        fout("verbanden.json", "ontbreekt (bouw/verwijzingen.py, draait in site.py)")
    else:
        v = json.load(open(vb, encoding="utf-8"))
        for w in v["wetten"]:
            if w["map"] in werkset_mappen:
                fout("verbanden.json", f"noemt de werkset ({w['map']})")
        n = sum(p.get("hoofd", 0) for p in v["paren"])
        if n < MIN_VERWIJZINGEN:
            let_op("verbanden.json", f"maar {n} verwijzingen tussen de wetten (verwacht minstens {MIN_VERWIJZINGEN}): herkenning stuk?")
    if not os.path.exists(os.path.join(SITE, "verbanden", "index.html")):
        fout("verbanden", "matrixpagina ontbreekt (site.py)")
    bp = os.path.join(SITE, "begrippen.json")
    if not os.path.exists(bp) or not os.path.exists(os.path.join(SITE, "begrippen", "index.html")):
        fout("begrippen", "begrippenkaart ontbreekt (site.py, begrippen.py)")
    else:
        b = json.load(open(bp, encoding="utf-8"))
        n = sum(1 for g in b["begrippen"] for x in g["defs"] if x.get("van"))
        if n < MIN_OVERGENOMEN:
            let_op("begrippen.json", f"maar {n} overgenomen definities (verwacht minstens {MIN_OVERGENOMEN}): herkenning stuk?")
        for g in b["begrippen"]:
            for x in g["defs"]:
                if x["m"] in werkset_mappen:
                    fout("begrippen.json", f"noemt de werkset ({x['m']})")
    start = os.path.join(SITE, "index.html")
    if os.path.exists(start):
        t = open(start, encoding="utf-8").read()
        for m in werkset_mappen:
            if re.search(rf'href="(\.\./|/)?{re.escape(m)}/', t):
                fout("startpagina", f"linkt naar de werkset ({m})")
    return werkset_mappen

def eidas_vergelijk(oud):
    nu = os.path.join(SITE, "eidas", "index.html")
    weg = lambda p: [r for r in open(p, encoding="utf-8").read().split("\n") if not r.startswith("<!--teller-->")]
    if weg(nu) != weg(oud):
        fout("eidas", f"niet byte-gelijk aan {oud} (harde regel 4): bedoeld? Meld het verschil.")
    else:
        print("eIDAS byte-gelijk aan", oud)

def main():
    args = sys.argv[1:]
    oud = None
    if "--eidas" in args:
        i = args.index("--eidas"); oud = args[i + 1]; del args[i:i + 2]
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    werkset_mappen = site_controle(cfg)
    for l in cfg["leesversies"]:
        if args and l["map"] not in args:
            continue
        pad = os.path.join(SITE, l["map"], "index.html")
        if not os.path.exists(pad):
            fout(l["map"], "niet gebouwd")
            continue
        if l.get("lezer") == "algemeen":
            lezer(l, cfg, werkset_mappen)
        elif 'name="robots" content="noindex"' not in open(pad, encoding="utf-8").read() and l.get("onderdeel") == "werkset":
            fout(l["map"], "werksetpagina zonder noindex")
    if oud:
        eidas_vergelijk(oud)
    for r in MELDINGEN + FOUTEN:
        print(r)
    print(f"test_leesversies: {len(FOUTEN)} fout(en), {len(MELDINGEN)} melding(en), {len(BEKEND)} bekend (test_uitzonderingen.json)")
    if FOUTEN:
        sys.exit(1)

if __name__ == "__main__":
    main()
