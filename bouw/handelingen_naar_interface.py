#!/usr/bin/env python3
"""Zet de tekst van de uitvoeringshandelingen uit de bron in de blokken 'struct' en 'cons' van de interface.

Gebruik: python3 handelingen_naar_interface.py ALLE GEGEVENS INTERFACE/data UITMAP

- struct: per handeling de tekst zoals vastgesteld (Publicatieblad). Artikelen en bijlagen komen
  uit de bron; de aanhef, de overwegingen, de wijzigingsoverzichten en de inhoudsopgave blijven
  uit het bestaande blok.
- cons: per gewijzigde handeling de officiële geconsolideerde tekst, met per lid de herkomst
  (ingevoegd, gewijzigd, geschrapt) en bij een gewijzigd lid de oude tekst.
Schrijft UITMAP/struct.json en UITMAP/cons.json en meldt wat niet aansloot.
"""
import json, os, re, sys, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omzetten import omzetten, normaliseren
from koppelen import koppel
import links, definities_eidas, verwezen_vanuit

EIDAS = "32014R0910"

ROM = {"I": 1, "V": 5, "X": 10}

def esc(t):
    return html.escape(t, quote=False)

def did_van(celex):
    return f"cir-{celex[1:5]}-{int(celex[6:10])}"

# de vormen waarbij de hele verwijzing een link is: "Article 5a(5), point (a), of Regulation (EU) No 910/2014"; niet bij meer leden tegelijk
STAART = {"en": re.compile(r"(?:\([a-z0-9]+\))*(?:,? (?:(?:first|second|third) subparagraph, )?points? \([a-z0-9]+\)(?: (?:and|to) \([a-z0-9]+\))?,?)? of "),
          "nl": re.compile(r"(?:, (?:punt|onder) [a-z0-9]+\)?)?,? van ")}

class Linker:
    """Zet een tekst om naar html met links: "Article 5a(5) of Regulation (EU) No 910/2014" naar dat artikel of lid op de pagina,
    een andere uitvoeringshandeling naar haar tekst, een ETSI-norm naar het normpaneel. De herkenning staat in links.py."""
    def __init__(self, docs, etsi, ankers):
        self.docs, self.etsi, self.ankers = docs, etsi, ankers
    def __call__(self, t, taal):
        p, plek = links.plat(t)
        uit = []
        def zet(b, e, tag):
            uit.append((plek[b], plek[e - 1] + 1, tag))
        namen = list(links.NAAM[taal].finditer(p))
        refs = [r for r in links.ontleed(p, taal) if r.soort == "art"]
        for i, r in enumerate(refs):
            laatste = i + 1 == len(refs) or refs[i + 1].keten != r.keten
            if not (laatste and r.hoofd and r.doc == ("celex", EIDAS) and re.match(r"[Aa]rti(?:cle|kel) ", p[r.wb:])):
                continue
            n = next((m for m in namen if m.start() >= r.e), None)
            anker = self.ankers.get(f"art-{r.nr}")
            if n and anker is not None and STAART[taal].fullmatch(p, r.e, n.start()):
                zet(r.wb, n.end(), f'<a class="xref" href="#{anker.get(r.lid, f"art-{r.nr}")}">')
        for m in namen + list(links.NAAM["nl" if taal == "en" else "en"].finditer(p)):    # Engelse namen staan ook in Nederlandse bijlagen
            d = did_van(links.celex("R", m["a"], m["b"], False) or "3000000000") if m["a"] else None
            if m["bij"] and m["bij"].lower() in ("implementing", "uitvoerings") and d in self.docs:
                zet(m.start("bij"), m.end(), f'<a class="xref" href="#doc/{d}">')
        for m in re.finditer(r"ETSI (EN|TS|TR) (\d{3} \d{3}(?:-\d+)?)", p):
            key = f"{m.group(1)} {m.group(2)}"
            if key in self.etsi:
                zet(m.start(), m.end(), f'<a class="xref etsi" data-etsi="{key}" href="#">')
        return links.met_links(t, uit, lambda x: esc(re.sub(r"\s*\{fn:(\d+)\}", r" (\1)", x)))

from lxml import html as LH

def _fn(el):
    for a in el.xpath('.//a[span[contains(@class,"oj-note-tag")]]'):
        n = "".join(a.itertext()).strip("() \n")
        a.text, a.tail = "{fn:" + n + "}", (a.tail or "")
        for c in list(a): a.remove(c)
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()

def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40].rstrip("-")

def preambule_html(pad, did, link, taal, h2ids):
    """Titel, aanhef, overwegingen en slotformule van de aanhef uit het Publicatieblad."""
    boom = LH.fromstring(open(pad, "rb").read())
    titels = [_fn(p) for p in boom.xpath('//div[contains(@class,"eli-main-title")]//p[contains(@class,"oj-doc-ti")]')]
    pbl = boom.xpath('//div[@id="pbl_1"]')
    if not titels or not pbl:
        return None, 0
    uit = []
    for i, ti in enumerate(titels):
        hid = h2ids[i] if i < len(h2ids) else f"{did}-h-{_slug(ti)}"
        uit.append(f'<h2 id="{hid}">{esc(re.sub(r"\s*\{fn:\d+\}", "", ti))}</h2>')
    n = 0
    for el in pbl[0]:
        eid = el.get("id") or ""
        if eid.startswith("rct_"):
            cellen = el.xpath('.//tr[1]/td')
            if len(cellen) >= 2:
                nr = _fn(cellen[0]).strip("() ")
                ps = cellen[1].xpath('./p|./div|./table') or [cellen[1]]
                for j, q in enumerate(ps):
                    tx = link(_fn(q), taal)
                    uit.append(f"<p><strong>({nr})</strong> {tx}</p>" if j == 0 else f"<p>{tx}</p>")
            else:
                uit.append(f"<p>{link(_fn(el), taal)}</p>")
            n += 1
        elif el.tag in ("p", "div"):
            tx = _fn(el)
            if tx:
                uit.append(f"<p>{link(tx, taal)}</p>")
    return "\n".join(uit), n

AANHEF_TITEL = re.compile(r"<(?:p|h[12])[^>]*>\s*(?:<a [^>]*>\s*)?(?:COMMISSION\s+IMPLEMENTING|COMMISSION\s+DECISION|UITVOERINGS(?:VERORDENING|BESLUIT)|BESLUIT\s+VAN\s+DE\s+COMMISSIE)")
AANHEF_EIND = re.compile(r"<p>\s*(?:HAS\s+ADOPTED\s+THIS\s+(?:REGULATION|DECISION)|HEEFT\s+(?:DE\s+VOLGENDE\s+VERORDENING|HET\s+VOLGENDE\s+BESLUIT)\s+VASTGESTELD)\s*:\s*</p>")

def vervang_aanhef(items, did, pad, link, taal, meld):
    pre = next((x for x in items if x.get("k") == "raw" and not x.get("post")), None)
    if not pre or not pad or not os.path.exists(pad):
        meld.append(f"{did} {taal}: aanhef niet vervangen (geen blok of bron)"); return
    h = pre["h"]
    m = AANHEF_EIND.search(h)
    kandidaten = [h.find("<h2")] + [x.start() for x in [AANHEF_TITEL.search(h)] if x]
    kandidaten = [k for k in kandidaten if k >= 0]
    i = min(kandidaten) if kandidaten else -1
    if i < 0 or not m:
        meld.append(f"{did} {taal}: aanhef niet herkend in het bestaande blok"); return
    h2ids = re.findall(r'<h[12] id="([^"]+)"', h[i:m.end()])
    nieuw, n = preambule_html(pad, did, link, taal, h2ids)
    if not nieuw:
        meld.append(f"{did} {taal}: geen aanhef in de bron"); return
    pre["h"] = h[:i] + nieuw + h[m.end():]
    return n

def segs_van(p, link, taal, aid=None, met_st=False):
    """Segmenten in het formaat van de interface: {d, h, l?, sub?, st?}."""
    uit = []
    for bi, blok in enumerate(p["b"]):
        for si, s in enumerate(blok):
            if s.get("del"):
                continue
            h = link(s["t"], taal)
            g = {"d": s.get("d", 0), "h": h}
            l = (s.get("lnl") or s.get("l")) if taal == "nl" else s.get("l")
            if l:
                g["l"] = l
                if aid and g["d"] == 1:
                    g["h"] = f'<a id="{aid}-p{s.get("l")}"></a>' + g["h"]
            elif g["d"] == 0:
                g["sub"] = 0 if (bi == 0 and si == 0) else 1
            if s.get("q"):
                g["q"] = 1
            if met_st and s.get("s") in ("I", "R", "C"):
                g["st"] = "R" if s["s"] == "C" else s["s"]
            uit.append(g)
    return uit

def para_st(p):
    codes = {s.get("s") for b in p["b"] for s in b if not s.get("del")} - {None}
    if codes and codes <= {"I"}:
        return "I"
    if codes & {"R", "C"} or any(s.get("del") for b in p["b"] for s in b):
        return "R"
    return None

def bijlage_html(did, u, link, taal, met_st=False, amrows=None):
    rid = u["id"].replace("annex", "").strip("-").lower()
    hid = f"{did}-annex" + (f"-{rid}" if rid else "")
    kop = ("ANNEX" if taal == "en" else "BIJLAGE") + (" " + (u.get("nl") or u["num"]) if (u.get("nl") or u["num"]) else "")
    if taal == "nl" and u.get("nl"):
        kop = "BIJLAGE " + u["nl"]
    h = f'<h2 id="{hid}">{esc(kop.strip())}</h2>'
    if amrows:
        h += amrows
    if u.get("title"):
        h += f'<p class="atitle"><strong>{esc(u["title"])}</strong></p>'
    for p in u["paras"]:
        if p.get("k") == "x":
            continue
        eerste = True
        for b in p["b"]:
            for s in b:
                if s.get("del"):
                    continue
                m = " m-" + ("R" if s.get("s") == "C" else s["s"]) if met_st and s.get("s") in ("I", "R", "C") else ""
                t = link(s["t"], taal)
                if s.get("tabel"):
                    rijen = "".join("<tr>" + "".join(f"<td>{link(c, taal)}</td>" for c in r) + "</tr>" for r in s["tabel"])
                    h += f'<table><tbody>{rijen}</tbody></table>'
                elif s.get("kop"):
                    num = f'{esc(p["n"])}. ' if (eerste and p.get("n")) else ""   # kop als eerste regel van een genummerd lid (2015/1501)
                    h += f'<h4>{num}{t}</h4>'
                elif s.get("l"):
                    l = (s.get("lnl") or s["l"]) if taal == "nl" else s["l"]
                    lab = l if (l in ("—", "–", "-") or l.startswith("[")) else (f"{l})" if taal == "nl" else f"({l})")
                    h += f'<div class="pt d{max(1, s.get("d", 1))}{m}"><span class="pl">{esc(lab)}</span><div>{t}</div></div>'
                elif s.get("d", 0) > 0:
                    h += f'<div class="pt d{s["d"]} cont{m}"><span class="pl"></span><div>{t}</div></div>'
                else:
                    num = f'<strong>{esc(p["n"])}.</strong> ' if (eerste and p.get("n")) else ""
                    h += f'<p class="{m.strip()}">{num}{t}</p>' if m else f'<p>{num}{t}</p>'
                eerste = False
    return h

def lees(pad):
    return normaliseren(omzetten(pad)) if pad else None

def talen(paden):
    en, nl = lees(paden.get("eng")), lees(paden.get("nld"))
    if en and nl:
        nl, _ = koppel(nl, en)
    return en, nl

def amrows_per_bijlage(raw_h, did):
    """De wijzigingsregels (amrow) die in het bestaande blok direct onder een bijlagekop staan."""
    uit = {}
    for m in re.finditer(rf'<h2 id="({re.escape(did)}-annex[^"]*)">.*?</h2>((?:\s*<div class="amrow">.*?</div>)*)', raw_h, re.S):
        uit[m.group(1)] = m.group(2)
    return uit

def vervang(S, did, en, nl, link, meld, met_st=False, origineel=None):
    """Vervangt de artikelen en bijlagen in S (een struct- of cons-item) door de tekst uit de bron."""
    is_wijz = any(re.search(r"is amended as follows|wordt als volgt gewijzigd", s["t"]) for u in en for p in u["paras"] for b in p.get("b", []) for s in b if s.get("t"))
    en_map = {f"{did}-{u['id']}": u for u in en if not u["annex"]}
    nl_map = {f"{did}-{u['id']}": u for u in (nl or []) if not u["annex"]}
    origineel = origineel or {}
    orig_t = {tl: {f"{did}-{u['id']}": u for u in (origineel.get(tl) or []) if not u["annex"]} for tl in ("en", "nl")}
    gezien = set()
    for taal in ("en", "nl"):
        items = S[taal]
        bron = en_map if taal == "en" else nl_map
        for i, it in enumerate(items):
            if it.get("k") != "art":
                continue
            u = bron.get(it["id"])
            if not u:
                meld.append(f"{did} {taal}: {it['id']} niet in de bron, oude tekst behouden"); continue
            gezien.add((taal, it["id"]))
            aid = f"{did}-a{u['num']}" if is_wijz else None
            paras, rows = [], []
            for p in u["paras"]:
                if p.get("k") == "x":
                    if met_st:
                        paras.append({"n": p.get("was"), "st": "D", "segs": [{"d": 0, "h": esc(re.sub(r"<[^>]+>", "", html.unescape(p["gone"])))}]})
                    continue
                q = {"n": p.get("n"), "segs": segs_van(p, link, taal, aid, met_st)}
                if met_st:
                    st = para_st(p)
                    if st:
                        q["st"] = st
                    orig = orig_t[taal]
                    if st == "R" and it["id"] in orig:
                        o = next((x for x in orig[it["id"]]["paras"] if x.get("n") == p.get("n")), None)
                        if o:
                            q["old"] = {"n": o.get("n"), "segs": segs_van(o, link, taal)}
                paras.append(q)
            it["paras"] = paras
            if u.get("title"):
                it["title"] = esc(u["title"])
            if met_st:
                sts = {p.get("st") for p in paras}
                it["cst"] = "I" if sts == {"I"} else ("R" if sts & {"R", "I", "D"} else it.get("cst"))
                if not it["cst"]:
                    it.pop("cst", None)
    # rows: Engels lid i -> Nederlands lid
    for i, it in enumerate(S["en"]):
        if it.get("k") != "art":
            continue
        nt = next((x for x in S["nl"] if x.get("id") == it["id"]), None)
        if nt is None:
            continue
        nn = [p.get("n") for p in nt["paras"]]
        it["rows"] = [nn.index(p.get("n")) if p.get("n") in nn else (j if j < len(nn) else None) for j, p in enumerate(it["paras"])]
    # bijlagen: het laatste ruwe blok (post) vervangen, met behoud van de wijzigingsregels
    for taal, units in (("en", en), ("nl", nl or [])):
        bijl = [u for u in units if u["annex"]]
        if not bijl:
            continue
        post = [x for x in S[taal] if x.get("k") == "raw" and x.get("post")]
        if not post:
            meld.append(f"{did} {taal}: bijlagen in de bron, maar geen bijlageblok in de interface"); continue
        am = amrows_per_bijlage(post[-1]["h"], did)
        delen = []
        for u in bijl:
            rid = u["id"].replace("annex", "").strip("-").lower()
            hid = f"{did}-annex" + (f"-{rid}" if rid else "")
            delen.append(bijlage_html(did, u, link, taal, met_st, am.get(hid)))
        voor = post[-1]["h"]
        # een samenvatting van wijzigingen boven de bijlagen blijft staan
        kop = re.search(r'<h2 id="' + re.escape(did) + r'-annex', voor)
        post[-1]["h"] = (voor[:kop.start()] if kop else "") + "".join(delen)
    return S

def main():
    alle, gegevens, idata, uit = sys.argv[1:5]
    os.makedirs(uit, exist_ok=True)
    reg = json.load(open(os.path.join(alle, "register.json")))
    S = json.load(open(os.path.join(idata, "struct.json")))
    C = json.load(open(os.path.join(idata, "cons.json")))
    docs = json.load(open(os.path.join(idata, "docs.json")))
    data = json.load(open(os.path.join(uit, "data.json")))      # van naar_interface.py
    ankers = {u["id"]: {p["n"]: p["id"] for p in u["paras"] if p.get("n") and p.get("id")} for u in data["units"]}
    link = Linker(set(docs["docs"]), {e["key"] for e in docs["etsi"]}, ankers)
    meld = []
    for r in reg["handelingen"]:
        did = did_van(r["celex"])
        if did not in S:
            meld.append(f"{did}: niet in de interface"); continue
        geconsolideerd = r["tekst"] != r["celex"]
        # zonder eigen consolidatieweergave (alleen rectificaties verwerkt): de gerectificeerde tekst tonen
        rectificatie = geconsolideerd and did not in C
        oorspr = r.get("origineel") if (geconsolideerd and not rectificatie) else r.get("bestanden")
        en_o, nl_o = talen(oorspr or {})
        if not en_o:
            meld.append(f"{did}: geen oorspronkelijke tekst"); continue
        vervang(S[did], did, en_o, nl_o, link, meld)
        oj = r.get("origineel") if geconsolideerd else r.get("bestanden")
        for taal, sleutel in (("en", "eng"), ("nl", "nld")):
            for blok in (S, C):
                if did in blok:
                    vervang_aanhef(blok[did][taal], did, (oj or {}).get(sleutel), link, taal, meld)
        if geconsolideerd and did in C:
            en_c, nl_c = talen(r["bestanden"])
            # geschrapte leden en herkomst komen uit de gegevens (markeren.py)
            g = json.load(open(os.path.join(gegevens, ("dec" if r["celex"][5] == "D" else "reg") + f"-{r['celex'][1:5]}-{int(r['celex'][6:10])}.json")))
            vervang(C[did], did, g["en"]["eenheden"], g["nl"]["eenheden"], link, meld, met_st=True, origineel={"en": en_o, "nl": nl_o})
        elif rectificatie:
            meld.append(f"{did}: tekst uit {r['tekst']}, met de rectificatie verwerkt")
    # bronvermelding per handeling, uit het register
    MAAND = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"]
    def dat(s):
        s = s.replace("-", "")
        return f"{int(s[6:8])} {MAAND[int(s[4:6]) - 1]} {s[:4]}" if len(s) == 8 else s
    for r in reg["handelingen"]:
        did = did_van(r["celex"])
        if did not in docs["docs"]:
            continue
        delen = [f'Publicatiebureau van de Europese Unie, CELEX {r["celex"]}.']
        if r["tekst"] != r["celex"]:
            delen.append(f'Tekst: officiële geconsolideerde versie {r["tekst"]} (stand {dat(r["tekst"].split("-")[1])}).')
            if r.get("geldt_vanaf"):
                delen.append(f'Deze versie is van toepassing vanaf {dat(r["geldt_vanaf"])}.')
        else:
            delen.append("Tekst: zoals bekendgemaakt in het Publicatieblad.")
        if r.get("ontbreekt"):
            delen.append("Nog niet in deze versie verwerkt: " + ", ".join(r["ontbreekt"]) + ".")
        delen.append(f'Opgehaald op {dat(reg.get("opgehaald", ""))}.')
        # de link gaat naar de versie die de bronregel noemt; app.js (eurLex) gebruikt hetzelfde nummer
        url = f'https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:{r["tekst"]}'
        if r["tekst"] != r["celex"]:
            docs["docs"][did]["tekst"] = r["tekst"]
        docs["docs"][did]["pre"] = f'<p>{" ".join(esc(x) for x in delen)} <a class="xref" href="{url}" target="_blank" rel="noopener">EUR-Lex ↗</a></p>'
    open(os.path.join(uit, "docs.json"), "w", encoding="utf-8").write(json.dumps(docs, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    for naam, blok in (("struct", S), ("cons", C)):
        t = json.dumps(blok, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        open(os.path.join(uit, naam + ".json"), "w", encoding="utf-8").write(t)
    verwezen_vanuit.maak(idata, uit)
    definities_eidas.maak(idata, uit)     # als laatste: de begrippen in de tekst
    print(f"{len(meld)} meldingen")
    for m in meld:
        print(" -", m)

if __name__ == "__main__":
    main()
