#!/usr/bin/env python3
"""ETSI-normen: klopt elk nummer, elke versie en elke vindplaats met de bron, en ontbreekt er geen?

Gebruik: python3 bouw/test_etsi.py [MAP ...] [--site MAP] [--links]   (zonder MAP: elke leesversie met "etsi" in
         bouw/wetten/<naam>.json; --site: een andere gebouwde site; --links: vraag elk adres echt op bij etsi.org)
De pagina (het gegevensblok in site/<map>/index.html) tegen het Publicatieblad (bouw/alle-<naam>/), in het Engels en het
Nederlands. Los van lezer/etsi_normen.py: de bron wordt hier met lxml gelezen (artikelen en bijlagen met de lezing van
test_tekst.py) en elk getal van zes cijfers wordt van binnen naar buiten bekeken: eerst het getal, dan wat ervoor en erachter staat.
  - pagina -> bron en bron -> pagina: per eenheid en taal dezelfde normen en versies, en even vaak;
  - de getoonde tekst van een vermelding staat op die plek in de eenheid en is die norm in die versie;
  - een norm in een voetnoot die de lezer niet toont, staat als zodanig ("noot") bij de eenheid waar naar die noot wordt verwezen, en
    andersom; die eenheid wordt gevonden met de woorden voor de verwijzing;
  - titel en adres komen uit etsi_bekend.json, en een adres wijst naar het nummer en de versie die ernaast staan;
  - een adres naar een norm in de tekst zelf noemt een norm die daar ook staat.
Een verschil is een FOUT (de site gaat niet online). LET OP: een getal van deze vorm dat geen bekende norm, telefoonnummer of
bedrag is, een norm in de bron die niet bij een eenheid of voetnoot te plaatsen is, en een norm of versie in maar een taal.
"""
import json, os, re, sys, time, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from lxml import etree
import test_tekst

HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(HIER)
TALEN = {"en": "eng", "nl": "nld"}
FOUTEN = []

def fout(wat):
    FOUTEN.append(wat)
    print(f"FOUT {wat}")

def letop(wat):
    print(f"LET OP test_etsi: {wat}")

# ---------- normen in een tekst ----------
SOORTEN = {"EN", "TS", "TR", "ES", "EG", "SR", "GS", "GR"}
ZES = re.compile(r"(?<!\d)(?<!\d[.,/ ])(?:(\d{3})[ .]?(\d{3})|(\d{4}) (\d{2}))(?!\d)(?![.,/ ]\d{3}(?!\d))")
DEEL = re.compile(r" ?[-\u2010-\u2013\u2212](\d{1,2})(?!\d|\.\d)")
DRIE = re.compile(r"(?<!\d)(?<!\d\.)(\d+\.\d+\.\d+)(?![\d]|\.\d)")
ADRES = re.compile(r"https?://\S+")
STREEP = re.compile(r" [\u2013\u2014] ")

def plat(t):
    return " ".join(re.sub("\ue010[^\ue011]*\ue011", " ", t).split())

def versie_na(t, kop):
    """De versie die bij het nummer hoort waarvan t het vervolg is, of "". Eerst de eerste drie getallen met punten, dan de vraag
    of de woorden ertussen alleen 'versie' zeggen. kop: het nummer staat vooraan in een noot of alinea."""
    d = DRIE.search(t)
    if not d:
        return ""
    tussen = t[:d.start()].strip().lower()
    if not (re.search(r"(?:^|[ (,])v\.?$|(?:^|[ (])versi(?:on|e)$", tussen) or tussen == "is" and re.match(r" \([a-z]+ \d{4}\)", t[d.end():].lower())):
        return ""
    if kop and STREEP.match(t) and re.search(r", v$", tussen) and not ZES.search(t[:d.start()]):
        return d.group(1)                  # "EN 319 421 – titel, V1.3.1"
    woorden = re.sub(r"^[(,]\s*", "", tussen)
    return d.group(1) if len(woorden) <= 50 and not re.search(r"[\d.,;:()\[\]{}\u2018\u2019\u201c-\u201e]", re.sub(r"v\.$", "v", woorden)) else ""

def normen(t):
    """([(nummer, versie)], [getallen die niet te plaatsen zijn]) in een tekst."""
    t = ADRES.sub(" ", plat(t))
    uit, los, vorig = [], [], None         # vorig: (soort, einde) van de norm ervoor
    for g in ZES.finditer(t):
        voor = t[:g.start()].rstrip()
        cijfers = "".join(x for x in g.groups() if x)
        w = re.search(r"([\w/]+)$", voor)
        w = w.group(1) if w else ""
        etsi = re.search(r"\bETSI [\w ]+$", voor[-30:]) and not re.search(r"\d", voor[voor.rfind("ETSI"):])
        soort = "EG" if etsi and voor.endswith("Europese Gemeenschap") else w if w in SOORTEN else None
        if not soort and not g.group(3) and vorig and re.fullmatch(r",? ?(?:and|en|or|of)? ?", t[vorig[1]:g.start()]):
            soort, etsi = vorig[0], True   # "EN 301 511 en 301 908-18"
        eigen = {"E": {"EN": "3", "ES": "2", "EG": "2"}, "T": {"TS": "1", "TR": "1"}}.get((soort or "-")[0], {}).get(soort)
        if soort and cijfers[0] != "4" and (etsi or cijfers[0] == eigen) and (etsi or not g.group(3)):
            n, i = f"{soort} {cijfers[:3]} {cijfers[3:]}", g.end()
            while (d := DEEL.match(t, i)):
                n, i = f"{n}-{d.group(1)}", d.end()
            kop = re.fullmatch(r"(?:.*[^\w\s])?\s*(?:\(?\s*\d+\s*\)|\{noot:\d+\})?\s*(?:ETSI )?" + soort, voor) is not None
            uit.append((n, versie_na(t[i:], kop)))
            vorig = (soort, i)
        elif g.group(3) or w.split("/")[-1] in ("EN", "TS") and cijfers.startswith("419"):
            continue                       # "2016 12" of een norm van CEN
        elif re.search(r"(?:^|\D)419 ?211|EUR|€", t[max(0, g.start() - 8):g.end() + 4]) or cijfers.endswith("000") and cijfers != "116000" or cijfers.startswith("116"):
            continue                       # CEN, een bedrag of aantal, een telefoonnummer (116 000)
        else:
            los.append(t[max(0, g.start() - 25):g.end() + 15])
    for m in re.finditer(r"\bETSI (?:[A-Z]{2,4} ){1,3}\d", t):
        if not re.match(r"ETSI (?:EN|TS|TR|ES|EG|SR|GS|GR) \d{3,4}[ .]?\d{2,3}", t[m.start():]):
            los.append(t[m.start():m.start() + 40])
    return uit, los

def adressen_in(t):
    """De normen in adressen naar etsi.org: ".../en_31913201v010301p.pdf" -> ("EN 319 132-1", "1.3.1")."""
    for s, c, delen, v in re.findall(r"/([a-z]{2})_(\d{6})((?:\d\d)*)v(\d{6})p\.pdf", t):
        yield (f"{s.upper()} {c[:3]} {c[3:]}" + "".join(f"-{int(x)}" for x in re.findall("..", delen)), ".".join(str(int(x)) for x in re.findall("..", v)))

# ---------- bron ----------
BLOK = {"p", "div", "td", "th", "tr", "li", "br", "table"}
def alles(el):
    """Alle tekst onder een element, met een spatie na elk blok."""
    uit = []
    for ev, e in etree.iterwalk(el, events=("start", "end")):
        if ev == "start":
            uit.append(e.text or "" if isinstance(e.tag, str) else "")
        else:
            uit.append((" " if e.tag in BLOK else "") + ((e.tail or "") if e is not el else ""))
    return "".join(uit)

_BOOM = {}
def boom(pad):
    if pad not in _BOOM:
        _BOOM[pad] = etree.parse(pad, etree.HTMLParser(encoding="utf-8")).getroot() if pad and os.path.exists(pad) else None
    return _BOOM[pad]

def overwegingen(pad):
    b = boom(pad)
    return {} if b is None else {e.get("id")[4:]: alles(e) for e in b.iter("div") if re.fullmatch(r"rct_\d+", e.get("id") or "")}

def noten_met_norm(pad, alleen_ow=False):
    """[(normen in de voetnoot, tekst van de voetnoot, woorden voor de verwijzing)] voor elke voetnoot die een norm noemt."""
    b = boom(pad)
    uit = []
    for p in b.iter("p") if b is not None else ():
        if (p.get("class") or "") not in ("footnote", "oj-note", "note"):
            continue
        a = next((x for x in p.iter("a") if x.get("id") and (x.get("href") or "").startswith("#")), None)
        ref = next((x for x in b.iter("a") if a is not None and x.get("id") == a.get("href")[1:]), None)
        ns = normen(alles(p))[0]
        if ref is None or not ns:
            continue
        ow = any(re.fullmatch(r"rct_\d+", x.get("id") or "") for x in ref.iterancestors())
        if alleen_ow != ow:
            continue
        blok = next(x for x in ref.iterancestors() if x.tag in BLOK)
        voor = []
        for ev, e in etree.iterwalk(blok, events=("start", "end")):
            if e is ref:
                break
            nummer = any(x.tag == "a" and (x.get("href") or "").startswith("#") for x in [e, *e.iterancestors()])   # een eerdere noot in dezelfde alinea
            voor.append((e.text or "") if ev == "start" and not nummer else (e.tail or "") if ev == "end" and (not nummer or e.tag == "a") else "")
        uit.append((ns, kaal(re.sub(r"^\s*\(?\s*\d+\s*\)?", "", alles(p))), kaal("".join(voor))[-40:]))
    return uit

def kaal(t):
    return re.sub(r"[\W_]+", "", re.sub(r"\{(?:fn|noot):[^}]*\}", "", t)).lower()

# ---------- pagina ----------
def delen(u, taal):
    """De teksten van een eenheid op de pagina."""
    yield (u.get("titel") or {}).get(taal) or ""
    for p in u.get(taal) or []:
        if p.get("k") != "x":
            for blok in p.get("b", []):
                for s in blok:
                    if s.get("tabel"):
                        for rij in s["tabel"]:
                            yield from (c or "" for c in rij)
                    else:
                        yield s.get("t") or ""

def eenheden(h):
    """anker -> (eenheid of None, {taal: teksten op de pagina})."""
    uit = {}
    for voor, rij in [("rct-", h["overwegingen"])] + [(f"rct-{w['kort'].replace('/', '-')}-", w["overwegingen"]) for w in h.get("owWijz") or []]:
        for o in rij:
            uit[voor + str(o["n"])] = (None, {t: [o.get(t) or ""] for t in TALEN})
    for u in h["eenheden"]:
        if not u.get("weg"):
            uit[u["id"]] = (u, {t: list(delen(u, t)) for t in TALEN})
    return uit

def genoemd(h, waar):
    """anker -> taal -> Counter van (nummer, versie) volgens de pagina, en hetzelfde voor de niet-getoonde voetnoten; meldt een dubbele regel."""
    uit, noten = {}, {}
    for x in h.get("etsi") or []:
        for v in x["v"]:
            for p in v["p"]:
                for t, k in p["k"].items():
                    c = (noten if p.get("noot") else uit).setdefault(p["u"], {}).setdefault(t, Counter())
                    if (x["n"], v["v"]) in c or k < 1:
                        fout(f"{waar} {p['u']} {t}: {x['n']} {v['v']} staat er dubbel of met aantal {k}")
                    c[x["n"], v["v"]] = k
                if not p.get("noot") and not p.get("r"):
                    fout(f"{waar} {p['u']}: {x['n']} {v['v']}: geen tekst van de vermelding, en niet gemerkt als voetnoot die de lezer niet toont")
                elif set(p["k"]) != set(p["k"] if p.get("noot") else p["r"]) or set(p.get("z") or {}) - set(p["k"]):
                    fout(f"{waar} {p['u']}: {x['n']} {v['v']}: aantal en tekst noemen niet dezelfde talen")
    return uit, noten

def noem(c):
    return ", ".join(f"{n} {'V' + v if v else 'zonder versie'}{f' ({k} keer)' if k > 1 else ''}" for (n, v), k in sorted(c.items()))

def controleer(map_, d, bron):
    reg = json.load(open(os.path.join(bron, "register.json"), encoding="utf-8"))
    recs = {r["celex"]: r for r in [reg["hoofdtekst"]] + reg["handelingen"]}
    tel = Counter()
    def pad(best, t):
        return os.path.join(bron, os.path.basename((best or {}).get(TALEN[t]) or "-"))
    for h in d["handelingen"]:
        rec, waar = recs[h["celex"]], f"{map_} {h['celex']}"
        (op, op_noot), er = genoemd(h, waar), eenheden(h)
        for a in (set(op) | set(op_noot)) - set(er):
            fout(f"{waar}: vindplaats '{a}' bestaat niet op de pagina")
        tel["handelingen"] += bool(op or op_noot)
        per_taal = {}
        for t in TALEN:
            tekst = os.path.join(bron, f"{h.get('tekst') or h['celex']}_{TALEN[t]}.xhtml")
            tekst = tekst if os.path.exists(tekst) else pad(rec.get("bestanden"), t)
            stuk = dict(test_tekst.bron(tekst) or {})
            enige = [a for a in stuk if a.startswith("annex")]
            if len(enige) == 1:
                stuk["annex"] = stuk[enige[0]]     # de enige bijlage: anx_1 in de bron, "annex" op de pagina
            stuk.update({f"rct-{n}": x for n, x in overwegingen(pad(rec.get("origineel") or rec.get("bestanden"), t)).items()})
            for w in h.get("owWijz") or []:
                stuk.update({f"rct-{w['kort'].replace('/', '-')}-{n}": x for n, x in overwegingen(os.path.join(bron, f"{w['celex']}_{TALEN[t]}.xhtml")).items()})
            geplaatst = Counter()
            for a, (u, teksten) in er.items():
                toont = op.get(a, {}).get(t, Counter())
                eigen = u and (u.get("off") or u.get("nieuw"))
                if a in stuk and not eigen:
                    b, los = normen(stuk[a])
                    los = [("bron", x) for x in los]
                else:                      # eigen consolidatie of niet in de bron te vinden: dan de tekst van de pagina
                    b, los = [], [("pagina", y) for x in teksten[t] for y in normen(x)[1]]
                    for x in teksten[t]:
                        b += normen(x)[0]
                    if b:
                        letop(f"{waar} {a} {t}: niet met de bron vergeleken maar met de tekst van de pagina: {noem(Counter(b))}")
                b = Counter(b)
                geplaatst += b
                if toont - b:
                    fout(f"{waar} {a} {t}: staat op de pagina, niet zo in de bron: {noem(toont - b)}")
                if b - toont:
                    fout(f"{waar} {a} {t}: staat in de bron, niet op de pagina: {noem(b - toont)}")
                for soort, x in los:
                    letop(f"{waar} {a} {t}: getal niet te plaatsen ({soort}): {x}")
                for n, v in set(adressen_in(" ".join(teksten[t]))) - set(toont):
                    letop(f"{waar} {a} {t}: een adres in de tekst noemt {n} V{v}, de tekst zelf niet")
                per_taal.setdefault(a, {})[t] = set(b)
                tel[t] += sum(toont.values())
                tel["plekken " + t] += len(toont)
            # voetnoten die de lezer niet toont: van de getoonde tekst, en van de overwegingen in het Publicatieblad
            verborgen, tekst_van = {}, {a: kaal(" ".join(x[1][t])) for a, x in er.items()}
            for ns, noot, voor in noten_met_norm(tekst) + noten_met_norm(pad(rec.get("origineel") or rec.get("bestanden"), t), True):
                bij = [a for a, x in tekst_van.items() if voor and voor in x]
                if any(noot[:60] in tekst_van[a] for a in bij):
                    continue               # de noot staat op de pagina: al geteld als tekst
                if len(bij) != 1:
                    letop(f"{waar} {t}: voetnoot met {noem(Counter(ns))} hoort niet zeker bij een eenheid ({len(bij)} mogelijk)")
                    continue
                verborgen.setdefault(bij[0], Counter()).update(ns)
                geplaatst.update(ns)
            for a in set(verborgen) | set(op_noot):
                b, toont = verborgen.get(a, Counter()), op_noot.get(a, {}).get(t, Counter())
                if b != toont:
                    fout(f"{waar} {a} {t}: normen in een niet-getoonde voetnoot: in de bron {noem(b) or 'geen'}, op de pagina {noem(toont) or 'geen'}")
                tel["voetnoot " + t] += sum(toont.values())
            if boom(tekst) is not None:
                rest = Counter(normen(alles(boom(tekst)))[0]) - geplaatst
                if rest:
                    letop(f"{waar} {t}: in de bron, maar niet in de tekst die de pagina toont (slot, of een voetnoot): {noem(rest)}")
        for a, x in per_taal.items():
            for n, v in sorted(x["en"] ^ x["nl"]):
                letop(f"{waar} {a}: alleen in het {'Engels' if (n, v) in x['en'] else 'Nederlands'}: {noem({(n, v): 1})}")
        # de letterlijke tekst: staat hij daar, en is het die norm
        for x in h.get("etsi") or []:
            for v in x["v"]:
                for p in v["p"]:
                    for t, r in (p.get("r") or {}).items():
                        r = " ".join(r.split())       # witruimte telt als een spatie, zoals in de lezer
                        s = "\n".join(re.sub(r"\s+", " ", x) for x in er[p["u"]][1][t]) if p["u"] in er else ""
                        i = -1
                        for _ in range((p.get("z") or {}).get(t, 0) + 1):
                            i = s.find(r, 0 if i < 0 else i + len(r))
                            if i < 0:
                                break
                        regel = s[s.rfind("\n", 0, max(i, 0)) + 1:]
                        regel = regel[:len(regel) if "\n" not in regel else None]
                        na = s[i:i + len(r) + 60] if i >= 0 else ""
                        soort = x["n"].split()[0]
                        gevonden = normen(na if na.startswith(("ETSI", soort)) else f"ETSI {soort} {na}")[0][:1]
                        if i < 0 or gevonden[:1] and gevonden[0][0] != x["n"] or not gevonden or gevonden[0][1] != v["v"] and not STREEP.search(r):
                            fout(f"{waar} {p['u']} {t}: de tekst '{r}' staat daar niet als {x['n']} {v['v'] or 'zonder versie'} (gevonden: {gevonden})")
    return tel

# ---------- titel en adres ----------
def controleer_adressen(map_, d, bekend):
    nodig = {}
    for h in d["handelingen"]:
        for x in h.get("etsi") or []:
            nodig.setdefault(x["n"], set()).update(v["v"] for v in x["v"] if v["v"])
    blok, urls = d.get("etsi") or {}, set()
    if {n: set(x["v"]) for n, x in blok.items()} != nodig:
        fout(f"{map_}: het blok met titels en adressen noemt niet dezelfde nummers en versies als de handelingen")
    for n, x in blok.items():
        b = bekend.get(n) or {}
        cijfers = "".join(re.findall(r"\d{3}", n.split("-")[0])) + "".join(f"{int(y):02d}" for y in n.split("-")[1:])
        soort = n.split()[0].lower()
        if n not in bekend:
            letop(f"{map_}: {n} staat niet in etsi_bekend.json: bouw met --ophalen")
        for v, rij, moet in [("", x, b)] + [(v, y, (b.get("v") or {}).get(v) or {}) for v, y in x["v"].items()]:
            for k in ("titel", "url"):
                if rij.get(k) != (moet.get(k) or None):
                    fout(f"{map_}: {k} van {n} {v} is '{rij.get(k)}', in etsi_bekend.json staat '{moet.get(k)}'")
            if rij.get("url"):
                urls.add(rij["url"])
                p = [f"{int(y):02d}" for y in v.split(".")] if v else []
                goed = rf"https://www\.etsi\.org/deliver/etsi_{soort}/\d{{6}}_\d{{6}}/{cijfers}/" + (rf"{'.'.join(p)}_60/{soort}_{cijfers}v{''.join(p)}p\.pdf" if v else "")
                if not re.fullmatch(goed, rij["url"]):
                    fout(f"{map_}: het adres van {n} {v or 'zonder versie'} wijst naar iets anders: {rij['url']}")
    return urls

def vraag_op(url):
    """None als etsi.org het adres geeft, anders de reden. Van een PDF alleen het begin."""
    reden = ""
    for wacht in (0, 3, 10):
        time.sleep(wacht)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib", "Range": "bytes=0-99"}), timeout=30) as a:
                begin = a.read(100)
                if not url.endswith(".pdf") or begin.startswith(b"%PDF"):
                    return None
                reden = "geen PDF"
        except OSError as e:
            reden = str(e)
    return reden

def main():
    args, site = sys.argv[1:], os.path.join(HOOFD, "site")
    if "--site" in args:
        i = args.index("--site")
        site = args[i + 1]
        del args[i:i + 2]
    links = "--links" in args
    args = [a for a in args if a != "--links"]
    t0, tel, urls, nummers = time.time(), Counter(), set(), set()
    bekend = json.load(open(os.path.join(HIER, "etsi_bekend.json"), encoding="utf-8"))
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    lijst = [l for l in cfg["leesversies"] if l.get("lezer") == "algemeen"
             and json.load(open(os.path.join(HIER, "wetten", f"{l.get('bouw', l['map'])}.json"), encoding="utf-8")).get("etsi")]
    for a in set(args) - {l["map"] for l in lijst}:
        fout(f"{a}: geen leesversie met \"etsi\" in de configuratie")
    lijst = [l for l in lijst if not args or l["map"] in args]
    for l in lijst:
        pad = os.path.join(site, l["map"], "index.html")
        m = re.search(r'<script id="wet" type="application/json">(.*?)</script>', open(pad, encoding="utf-8").read(), re.S) if os.path.exists(pad) else None
        if not m:
            fout(f"{l['map']}: pagina niet gebouwd")
            continue
        d = json.loads(m.group(1))
        d["etsi"] = {n: x for n, x in (d.get("normen") or {}).items() if x["g"] == "etsi"}      # voorlopig alleen de normen van ETSI
        for h in d["handelingen"]:
            h["etsi"] = [x for x in h.get("normen") or [] if x["g"] == "etsi"]
        tel += controleer(l["map"], d, os.path.join(HIER, f"alle-{l.get('bouw', l['map'])}"))
        urls |= controleer_adressen(l["map"], d, bekend)
        nummers |= set(d.get("etsi") or {})
    if not args and len(nummers) < 30:
        fout(f"maar {len(nummers)} normen op de hele site; de controle zelf of de herkenning werkt niet meer")
    if links:
        with ThreadPoolExecutor(4) as p:
            for u, reden in zip(sorted(urls), p.map(vraag_op, sorted(urls))):
                if reden:
                    fout(f"etsi.org geeft {u} niet: {reden}")
        print(f"test_etsi: {len(urls)} adressen opgevraagd bij etsi.org")
    print(f"test_etsi: {len(nummers)} ETSI-normen in {tel['handelingen']} handelingen, {tel['en']} vermeldingen in het Engels en {tel['nl']} in het "
          f"Nederlands vergeleken met de bron, {tel['voetnoot en']} en {tel['voetnoot nl']} in een niet-getoonde voetnoot, {len(FOUTEN)} fout(en) ({time.time() - t0:.0f} s)")
    return 1 if FOUTEN else 0

if __name__ == "__main__":
    sys.exit(main())
