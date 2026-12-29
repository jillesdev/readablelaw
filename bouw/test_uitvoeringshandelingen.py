#!/usr/bin/env python3
"""Uitvoeringshandelingen bij het artikel: klopt elke koppeling met de aanhef in de bron, en ontbreekt er geen?

Gebruik: python3 bouw/test_uitvoeringshandelingen.py [MAP ...] [--site MAP]   (zonder MAP: alle EU-leesversies van de
         algemene lezer; --site: een andere gebouwde site)
De pagina (het gegevensblok in site/<map>/index.html) tegen de aanhef in het Publicatieblad (bouw/alle-<naam>/), in het
Engels en het Nederlands. Los van lezer/grondslagen.py: de bron wordt hier met lxml gelezen en de grondslag met een eigen
ontleding, zodat een fout daar niet in beide kanten zit.
  - pagina -> bron: elke handeling bij een artikel noemt dat artikel in haar aanhef als grondslag, in beide talen, en de
    getoonde grondslag staat letterlijk en volledig in die aanhef;
  - bron -> pagina: elk artikel dat de aanhef in beide talen als grondslag noemt, heeft die handeling op de pagina;
  - elke genoemde handeling en hoofdtekst bestaat op de pagina.
Een verschil is een FOUT (de site gaat niet online). LET OP: de pagina toont niets en dat is ook goed, maar kijk het na (een
grondslag die niet zeker te lezen is, talen die niet hetzelfde artikel noemen, een artikel dat niet op de pagina staat).
"""
import json, os, re, sys, time
from lxml import etree

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
TALEN = {"en": "eng", "nl": "nld"}
FOUTEN = []

def fout(wat):
    FOUTEN.append(wat)
    print(f"FOUT {wat}")

def letop(wat):
    print(f"LET OP test_uitvoeringshandelingen: {wat}")

# ---------- bron ----------
SLOT = {"en": ("whereas", "has adopted", "have adopted"), "nl": ("overwegende", "heeft de volgende", "hebben de volgende", "heeft het volgende")}
NOOT = re.compile(r"\s*\(\s*\*?\d+\s*\)\s*$")

def alineas(pad, taal):
    """De alinea's vóór de overwegingen, zonder nootnummers (een link met alleen een nummer). None als het einde ontbreekt."""
    uit = []
    for p in etree.parse(pad, etree.HTMLParser(encoding="utf-8")).iter("p"):
        stuk = []
        def loop(el):
            if not (el.tag == "a" and NOOT.fullmatch("".join(el.itertext()))):
                stuk.append(el.text or "")
                for k in el:
                    loop(k)
                    stuk.append(k.tail or "")
        loop(p)
        t = " ".join("".join(stuk).split())
        if t.lower().startswith(SLOT[taal]):
            return uit
        uit.append(t)
    return None

WET = {"en": {"R": "Regulation", "L": "Directive"}, "nl": {"R": "Verordening", "L": "Richtlijn"}}
AANLOOP = {"en": ("having regard to",), "nl": ("gezien",)}
KEER = {"en": re.compile(r"\bin particular\b,?"), "nl": re.compile(r"\bmet name\b,?")}   # "and, in particular, Article 83": 2023/1201

def genoemd(alinea, taal, celex):
    """Is dit de zin van de aanhef over deze wet? De wet is de eerste die de zin noemt; het woord Gezien ontbreekt soms (2026/2099)."""
    jaar, nr = celex[1:5], str(int(celex[6:]))
    kop = re.match(r"(.*?)(\d+)/(\d+)", alinea)
    if not kop or {kop.group(2), kop.group(3)} != {jaar, nr}:
        return False
    voor = kop.group(1).lower()
    wet = WET[taal][celex[5]].lower()
    return wet in voor and (voor.startswith(AANLOOP[taal]) or voor.startswith((wet, "de " + wet)))

def grondslag(zinnen, taal, celex):
    """De woorden na "in particular" / "met name" in elke zin over deze wet."""
    uit = []
    for z in zinnen:
        if genoemd(z, taal, celex) and KEER[taal].search(z):
            g = KEER[taal].split(z)[-1].strip().rstrip(",;.").strip()
            if taal == "en" and g.endswith("thereof"):
                g = g[:-len("thereof")].rstrip(" ,")
            uit.append(g)
    return uit

# ---------- artikelen in een grondslag: elk stukje tussen komma's en "en" moet een bekende vorm hebben ----------
RANG = {"en": "first second third fourth fifth sixth seventh last".split(),
        "nl": "eerste tweede derde vierde vijfde zesde zevende laatste".split()}
BIS = "bis ter quater quinquies sexies septies octies nonies decies undecies duodecies terdecies quaterdecies quindecies sexdecies".split()
EN_ART = re.compile(r"(?:articles? )?(\d+[a-z]*)((?: ?\(\w+\))*)(?: points? \(\w+\))?")
EN_DEEL = re.compile(rf"\(\w+\)|(?:{'|'.join(RANG['en'])}) (?:subparagraph|paragraph|sentence)|(?:paragraphs?|points?) \(?\w+\)?")
NL_DEEL = re.compile(rf"(?:{'|'.join(RANG['nl'])}) (?:alinea|zin)|[a-z]\)|punt(?:en)? \w+\)?")
NL_NR = rf"(\d+)(?: ({'|'.join(BIS)}))?"

def lees_en(g):
    uit = []
    for x in re.split(r", and |, | and ", g.lower()):
        a = EN_ART.fullmatch(x)
        if a and (uit or x.startswith("article")):
            uit.append(a.group(1))
        elif not (uit and EN_DEEL.fullmatch(x)):
            return None
    return uit

def lees_nl(g):
    uit, meer, rij = [], False, False      # meer: "de artikelen ..."; rij: in een opsomming van leden of punten
    g = re.sub(r"(?<![,\s])(?= (?:lid|leden) \d)", ",", g.lower())   # "artikel 24 decies lid 1"
    for x in re.split(r", en |, | en ", g):
        a = re.fullmatch(rf"(?:(?:de )?(artikel|artikelen) )?{NL_NR}", x)
        lid = re.fullmatch(rf"(lid|leden) {NL_NR}", x)
        if a and (a.group(1) or uit and meer and not rij):
            uit.append(a.group(2) + (chr(97 + BIS.index(a.group(3))) if a.group(3) else ""))
            if a.group(1):
                meer = a.group(1) == "artikelen"
            rij = False
        elif a and rij and not meer:
            pass                           # "leden 6 en 7"
        elif lid and uit:
            rij = lid.group(1) == "leden"
        elif not (uit and NL_DEEL.fullmatch(x)):
            return None
    return uit

LEES = {"en": lees_en, "nl": lees_nl}

# ---------- vergelijken ----------
def gegevens(pad):
    m = re.search(r'<script id="wet" type="application/json">(.*?)</script>', open(pad, encoding="utf-8").read(), re.S)
    return json.loads(m.group(1)) if m else None

def controleer(map_, d, bron):
    """Alle koppelingen van een leesversie. Geeft (koppelingen, handelingen met een koppeling, handelingen)."""
    reg = json.load(open(os.path.join(bron, "register.json"), encoding="utf-8"))
    recs = {r["celex"]: r for r in [reg["hoofdtekst"]] + reg["handelingen"]}
    per_id = {h["id"]: h for h in d["handelingen"]}
    pagina = {}                            # (hoofdtekst, handeling) -> artikelen
    for h in d["handelingen"]:
        for u in h["eenheden"]:
            for i in u.get("uh") or []:
                if i not in per_id or per_id[i]["hoofd"] or not h["hoofd"]:
                    fout(f"{map_} {h['id']}/{u['id']}: '{i}' is geen andere handeling op deze pagina")
                elif u["id"] in pagina.setdefault((h["id"], i), []):
                    fout(f"{map_} {h['id']}/{u['id']}: {i} staat er dubbel")
                else:
                    pagina[h["id"], i].append(u["id"])
    andere = [h for h in d["handelingen"] if not h["hoofd"]]
    for h in andere:
        # een geconsolideerde tekst heeft geen aanhef: dan het Publicatieblad (origineel)
        rec = recs[h["celex"]]
        best = rec.get("origineel") or rec.get("bestanden") or {}
        zinnen = {}
        for t, x in TALEN.items():
            pad = os.path.join(bron, os.path.basename(best.get(x) or "-"))
            zinnen[t] = alineas(pad, t) if os.path.exists(pad) else None
            if zinnen[t] is None:
                letop(f"{map_} {h['celex']}: geen aanhef gevonden in de bron ({t})")
        for vreemd in set(h.get("grond") or {}) - {w["id"] for w in d["handelingen"] if w["hoofd"]}:
            fout(f"{map_} {h['id']}: grondslag in '{vreemd}', dat is geen hoofdtekst op deze pagina")
        for w in (w for w in d["handelingen"] if w["hoofd"]):
            waar, op = f"{map_} {h['celex']} bij {w['id']}", pagina.get((w["id"], h["id"]), [])
            tekst = {t: grondslag(zinnen[t] or [], t, w["celex"]) for t in TALEN}
            art = {}
            for t in TALEN:
                delen = [LEES[t](g) for g in tekst[t]]
                if None in delen:
                    letop(f"{waar}: grondslag niet zeker te lezen ({t}): {'; '.join(tekst[t])}")
                art[t] = {f"art-{a}" for x in delen for a in x or []}
            # pagina -> bron
            for a in op:
                mist = [t for t in TALEN if a not in art[t]]
                if mist:
                    fout(f"{waar}: {a} heeft deze handeling, maar de aanhef noemt dat artikel niet als grondslag ({', '.join(mist)}): {'; '.join(tekst[mist[0]]) or 'geen grondslag'}")
            grond = (h.get("grond") or {}).get(w["id"])
            if bool(op) != bool(grond):
                fout(f"{waar}: {len(op)} koppelingen en {'een' if grond else 'geen'} grondslag om te tonen")
            for t in TALEN if grond else ():
                if grond.get(t) != "; ".join(tekst[t]):
                    fout(f"{waar}: getoonde grondslag ({t}) is '{grond.get(t)}', in de aanhef staat '{'; '.join(tekst[t])}'")
            # bron -> pagina
            er = {u["id"] for u in w["eenheden"] if not u.get("weg")}
            for a in sorted(art["en"] | art["nl"]):
                if a in op:
                    continue
                if a not in art["en"] or a not in art["nl"]:
                    letop(f"{waar}: alleen de {'Engelse' if a in art['en'] else 'Nederlandse'} aanhef noemt {a}")
                elif a not in er:
                    letop(f"{waar}: {a} uit de aanhef staat niet op de pagina")
                else:
                    fout(f"{waar}: de aanhef noemt {a} als grondslag, de pagina toont die koppeling niet: {'; '.join(tekst['en'])}")
    return sum(map(len, pagina.values())), len({i for _, i in pagina}), len(andere)

def main():
    args, site = sys.argv[1:], os.path.join(HOOFD, "site")
    if "--site" in args:
        i = args.index("--site")
        site = args[i + 1]
        del args[i:i + 2]
    t0, n, met, alle, paginas = time.time(), 0, 0, 0, 0
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    lijst = [l for l in cfg["leesversies"] if l.get("lezer") == "algemeen" and (not args or l["map"] in args)]
    for a in set(args) - {l["map"] for l in lijst}:
        fout(f"{a}: geen leesversie van de algemene lezer in site.json")
    for l in lijst:
        pad = os.path.join(site, l["map"], "index.html")
        if not os.path.exists(pad):
            fout(f"{l['map']}: pagina niet gebouwd")
            continue
        d = gegevens(pad)
        if not d or any(h.get("bwb") for h in d["handelingen"]):
            continue                       # Nederlandse wetgeving heeft geen aanhef in deze vorm
        k, m, h = controleer(l["map"], d, os.path.join(HIER, f"alle-{l.get('bouw', l['map'])}"))
        n, met, alle, paginas = n + k, met + m, alle + h, paginas + bool(k)
    if not args and n < 100:
        fout(f"maar {n} koppelingen op de hele site; de controle zelf of de koppeling werkt niet meer")
    print(f"test_uitvoeringshandelingen: {n} koppelingen in {paginas} leesversies vergeleken met de aanhef in de bron, "
          f"{met} van {alle} handelingen gekoppeld, {len(FOUTEN)} fout(en) ({time.time() - t0:.0f} s)")
    return 1 if FOUTEN else 0

if __name__ == "__main__":
    sys.exit(main())
