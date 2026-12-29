#!/usr/bin/env python3
"""Zet een tekst uit Cellar (XHTML, Publicatieblad of geconsolideerd) om naar de
eenhedenstructuur van de leesversie: artikelen en bijlagen, met leden, alinea's en punten.

Gebruik:
  python3 omzetten.py BRON.xhtml UIT.json

Uitvoer per eenheid:
  {id, num, title, ch, cht, sec, sect, annex, paras: [{n, id, b: [[{t, d, l, cont?}]]}]}
  t = tekst, d = niveau (0 = lid, 1 = punt, 2 = subpunt ...), l = label zonder haakjes.
"""
import base64, hashlib, json, os, re, sys, warnings
from bs4 import XMLParsedAsHTMLWarning
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
from bs4 import BeautifulSoup, NavigableString, Tag

WS = re.compile(r"\s+")

# U+F106 (privébereik) staat in sommige Nederlandse bronnen voor een vast koppelteken ("ICT\uf106product")
PRIVE_TEKENS = str.maketrans({"\uf106": "\u2011"})

def tekst(el):
    return WS.sub(" ", el.get_text(" ").translate(PRIVE_TEKENS)).replace(" ,", ",").replace(" .", ".").replace(" ;", ";").replace(" :", ":").strip()

def klassen(el):
    return el.get("class", []) if isinstance(el, Tag) else []

AANHALING = "‘'“„\""

TERM = re.compile(r"[‘“„\"][^\W\d][^()]+[’”\"]")   # een aangehaald woord vooraan een rij: ‘Act’, „Wet”

def label(raw):
    raw = kaal(raw).strip()
    if TERM.fullmatch(raw):
        return raw   # 2019/419 bijlage 1: een term met zijn aanhalingstekens, geen puntnummer
    raw = raw.lstrip(AANHALING).strip()
    m = re.fullmatch(r"\((\w+)\)", raw) or re.fullmatch(r"(\w+(?: [a-z]+)?)\)", raw)
    if m:
        return m.group(1)
    return raw.rstrip(".").strip() or None

# Herkomst per tekstdeel in een geconsolideerde tekst (de ▼-markeringen van het Publicatiebureau):
# B = basistekst, I = ingevoegd, R = vervangen, C = gerectificeerd, D = op deze plek geschrapt.
MARK = re.compile(r"⟦([BIRCD])\|([^⟧]*)⟧")
HERKOMST = {"code": None, "door": None, "del": []}

def kaal(t):
    """Haalt herkomstmarkeringen uit een tekst die geen segment wordt (nummer, label, titel),
    maar onthoudt ze: de code geldt voor wat volgt, een schrapping komt bij het volgende segment."""
    for code, door in MARK.findall(t or ""):
        if code == "D":
            vorig = HERKOMST.get("laatste")
            if vorig is not None and vorig.b:
                # een schrapping staat achter het laatste segment van het vorige lid
                vorig.b[-1].append({"del": 1, "s": "D", "door": door})
            else:
                HERKOMST["del"].append(door)
        else:
            HERKOMST.update(code=code, door=door)
    return MARK.sub("", t or "").strip()

def herkomst_markeren(s):
    HERKOMST.update({"code": None, "door": None, "del": [], "laatste": None})
    for p in s.find_all("p", class_="modref"):
        a = p.find("a")
        t = (a.get("title", "") if a else "")
        celex = t.split(":")[0].strip()
        soort = t.split(":")[1].strip() if ":" in t else ""
        if soort == "DELETED":
            code = "D"
        elif soort == "INSERTED":
            code = "I"
        elif soort == "REPLACED":
            code = "C" if re.search(r"R\(\d+\)$", celex) else "R"
        else:
            code = "B"
        zus = p.find_next_sibling()
        if zus is not None and ("eli-title" in klassen(zus) or "stitle-article-norm" in klassen(zus)):
            zus["data-s"] = code; zus["data-door"] = celex  # herkomst van de artikeltitel
            continue
        volgende = p.find_next(string=lambda x: x.strip() and not x.find_parent("p", class_="modref")
                               and not x.find_parent(class_=["title-article-norm", "stitle-article-norm", "title-division-1", "title-division-2"]))
        if volgende is not None:
            # meerdere markeringen voor hetzelfde tekstdeel: in de volgorde van het document
            m = re.match(r"\s*(?:⟦[^⟧]*⟧)*", volgende)
            volgende.replace_with(NavigableString(volgende[:m.end()] + f"⟦{code}|{celex}⟧" + volgende[m.end():]))

class Lid:
    def __init__(self, n, uid):
        self.n, self.id, self.b = n, uid, []

    def seg(self, t, d, l, cont=False):
        t = kaal(t).translate(PRIVE_TEKENS)
        if HERKOMST["del"]:
            if not self.b:
                self.b.append([])
            for door in HERKOMST["del"]:
                self.b[-1].append({"del": 1, "s": "D", "door": door})
            HERKOMST["del"] = []
        if not t and l is None:
            return   # (een leeg punt met label blijft: vennootschapsrichtlijn art. 37, punt (i) met alleen streepjes)
        # een nieuwe alinea op lidniveau begint een nieuw blok
        if not self.b or (d == 0 and l is None and not cont and self.b[-1]):
            self.b.append([])
        HERKOMST["laatste"] = self
        s = {"t": t, "d": d, "l": l}
        if HERKOMST["code"]:
            s["s"] = HERKOMST["code"]
            if HERKOMST["code"] != "B":
                s["door"] = HERKOMST["door"]
        if cont:
            s["cont"] = 1
        self.b[-1].append(s)

    k = "p"
    def json(self):
        if self.k == "d" and len(self.b) > 1 and len(self.b[0]) == 1:
            a = self.b[0][0]
            # definitie: de term staat in de bron soms in een eigen alinea ("„term” :")
            if a["t"].endswith(":") and len(a["t"]) < 120:
                b = self.b[1]
                self.b[0:2] = [[dict(a, t=a["t"] + " " + b[0]["t"])] + b[1:]]
        return {"k": self.k, "n": self.n, "id": self.id, "b": self.b}

DEF = re.compile(r"^(Definitions|Definities)$")
OVERSLAAN = {"modref", "title-article-norm", "stitle-article-norm", "eli-title", "arrow", "footnote"}

def inhoud(el, lid, d):
    """Loop de kinderen van een container af en voeg segmenten toe."""
    eerste = True
    for k in el.children:
        if isinstance(k, NavigableString):
            if k.strip():
                lid.seg(WS.sub(" ", k).strip(), d, None, cont=(d > 0))
            continue
        c = klassen(k)
        if OVERSLAAN & set(c) or k.name in ("hr", "br"):
            continue
        if "grid-container" in c:
            kol1 = k.find(class_="grid-list-column-1")
            kol2 = k.find(class_="grid-list-column-2")
            lab = label(tekst(kol1)) if kol1 else None
            punt(kol2, lid, d + 1, lab)
            continue
        if k.name == "table":
            if is_lijst(k):
                oj_punten(k, lid, d + 1)
            else:
                tabel_seg(lid, k, d, cont=(d > 0))
            continue
        heeft_blok = k.find(["p", "div", "table"]) is not None
        if heeft_blok:
            inhoud(k, lid, d)
        else:
            t = tekst(k)
            if t:
                lid.seg(t, d, None, cont=(d > 0))

def punt(kol2, lid, d, lab):
    """Kolom 2 van een punt: de eerste tekst krijgt het label, de rest loopt door."""
    gehad = False
    for k in kol2.children:
        if isinstance(k, NavigableString):
            if k.strip():
                if not gehad:
                    lid.seg(WS.sub(" ", k).strip(), d, lab); gehad = True
                else:
                    lid.seg(WS.sub(" ", k).strip(), d, None, cont=True)
            continue
        c = klassen(k)
        if OVERSLAAN & set(c):
            continue
        if "grid-container" in c:
            if not gehad:
                lid.seg("", d, lab); gehad = True
            k1 = k.find(class_="grid-list-column-1"); k2 = k.find(class_="grid-list-column-2")
            punt(k2, lid, d + 1, label(tekst(k1)) if k1 else None)
            continue
        if k.find(["p", "div", "table"]) is not None and k.name != "table":
            # container binnen een punt: recursief, eerste tekst krijgt label
            sub = Lid(None, None)
            inhoud(k, sub, d)
            for blok in sub.b:
                for s in blok:
                    if not gehad and s["d"] == d:
                        lid.seg(s["t"], d, lab); gehad = True
                    else:
                        lid.seg(s["t"], s["d"], s["l"], cont=bool(s.get("cont")) or (s["l"] is None))
            continue
        t = tekst(k)
        if not t:
            continue
        if not gehad:
            lid.seg(t, d, lab); gehad = True
        else:
            lid.seg(t, d, None, cont=True)

def is_lijst(tabel):
    """Een tabel met twee kolommen waarvan de eerste een label is, is een opsomming."""
    rijen = tabel.find_all("tr")
    if not rijen:
        return False
    for tr in rijen[:3]:
        tds = tr.find_all("td", recursive=False)
        if len(tds) == 3 and not tekst(tds[0]):
            tds = tds[1:]
        if len(tds) != 2 or len(MARK.sub("", tekst(tds[0]))) > 12:
            return False
    return True

def tabelrijen(tabel):
    for tr in tabel.find_all("tr"):
        if tr.find_parent("table") is not tabel:
            continue
        tds = tr.find_all("td", recursive=False)
        if len(tds) == 3 and not tekst(tds[0]):
            tds = tds[1:]  # lijst met een lege inspringkolom
        if len(tds) == 2:
            yield tr, label(tekst(tds[0])), tds[1]

def artikel(div, ctx):
    num = kaal(tekst(div.find(class_="title-article-norm"))).replace("Article", "").replace("Artikel", "").strip()
    tit = div.find(class_="stitle-article-norm")
    if tit is None:
        # 2024/1309 (Gigabit): de titel staat als gewone alinea in het eli-title-blok, zonder stitle-article-norm
        et = div.find(class_="eli-title", recursive=False)
        tit = et if et is not None and et.find(class_="title-article-norm") is None else None
    uid = "art-" + num.replace(" ", "")
    u = {"id": uid, "num": num, "title": kaal(tekst(tit)) if tit else "", **ctx, "annex": False, "paras": []}
    et = div.find(class_="eli-title")
    if et is not None and et.get("data-s"):
        u["title_s"] = et["data-s"]
    los = None
    for k in div.children:
        if not isinstance(k, Tag):
            continue
        c = klassen(k)
        if OVERSLAAN & set(c):
            continue
        nr = k.find("span", class_="no-parag", recursive=False) if k.name == "div" else None
        if nr is not None:
            n = kaal(tekst(nr)).rstrip(".").strip().strip("()")
            lid = Lid(n, f"{uid}-{n}")
            rest = [x for x in k.children if x is not nr]
            for x in rest:
                if isinstance(x, Tag):
                    if x.find(["p", "div", "table"]) is not None or "grid-container" in klassen(x):
                        inhoud(x, lid, 0) if "grid-container" not in klassen(x) else inhoud_een(x, lid)
                    else:
                        lid.seg(tekst(x), 0, None)
            u["paras"].append(lid.json())
            los = None
            continue
        if k.name == "table" and is_lijst(k) and DEF.search(u["title"]):
            for tr, n, td in tabelrijen(k):
                d = Lid(n, f"{uid}-def-{n}"); d.k = "d"
                oj_inhoud(td, d, 0)
                u["paras"].append(d)
            los = None
            continue
        if "grid-container" in c and DEF.search(u["title"]):
            k1 = k.find(class_="grid-list-column-1")
            n = label(tekst(k1)) if k1 else None
            if n and re.fullmatch(r"\d+[a-z]*(?: [a-z]+)?", n):
                d = Lid(n, f"{uid}-def-{n}"); d.k = "d"
                punt(k.find(class_="grid-list-column-2"), d, 0, None)
                u["paras"].append(d); los = None
                continue
        if los is None:
            vorig = u["paras"][-1] if u["paras"] else None
            if isinstance(vorig, dict) and vorig.get("n"):
                # doorlopende alinea van het vorige lid (staat in de bron buiten het lid)
                los = Lid(vorig["n"], vorig["id"]); los.b = vorig["b"]; u["paras"][-1] = los
            else:
                los = Lid(None, None)
                u["paras"].append(los)
        if "grid-container" in c:
            inhoud_een(k, los)
        elif k.find(["p", "div"]) is not None:
            inhoud(k, los, 0)
        else:
            los.seg(tekst(k), 0, None)
    u["paras"] = [p.json() if isinstance(p, Lid) else p for p in u["paras"]]
    return u

def inhoud_een(grid, lid):
    k1 = grid.find(class_="grid-list-column-1"); k2 = grid.find(class_="grid-list-column-2")
    punt(k2, lid, 1, label(tekst(k1)) if k1 else None)

def bijlage(div):
    t1 = div.find(class_="title-annex-1")
    num = kaal(tekst(t1)).replace("Ĳ", "IJ").replace("ANNEX", "").replace("BIJLAGE", "").strip()
    t2 = div.find(class_="title-annex-2")
    if t2 is None:
        # een tussenkop is alleen de titel als hij direct na de kop staat (AI-verordening bijlage XIV: eerst een
        # alinea, dan "1. Introduction"; die werd de titel en stond niet meer in de tekst)
        na = t1.find_next_sibling(lambda x: isinstance(x, Tag) and x.get_text(strip=True)) if t1 is not None else None
        t2 = na if na is not None and "title-gr-seq-level-1" in klassen(na) else None
    koppen = div.find_all(class_="title-annex-1")
    if len(koppen) > 1 and koppen[0] is t1 and koppen[1].find_previous_sibling(class_="title-gr-seq-level-1") is None:
        t2 = koppen[1]   # AI-verordening bijlage X: de titel staat in een tweede title-annex-1, vóór de eerste tussenkop
    u = {"id": ("annex-" + num).rstrip("-"), "num": num, "title": kaal(tekst(t2)) if t2 else "", "annex": True, "paras": []}
    lid = Lid(None, None); leden = [lid]
    for k in div.children:
        if not isinstance(k, Tag) or k in (t1, t2):
            continue
        c = klassen(k)
        if OVERSLAAN & set(c) or "title-annex-1" in c or k.name == "hr":
            continue
        if "grid-container" in c:
            k1 = k.find(class_="grid-list-column-1")
            n = label(tekst(k1)) if k1 else None
            if n and re.fullmatch(r"\d+", n):
                lid = Lid(n, f"{u['id']}-{n}"); leden.append(lid)
                punt(k.find(class_="grid-list-column-2"), lid, 0, None)
                continue
            inhoud_een(k, lid)
        elif k.find(["p", "div", "table"]) is not None and k.name != "table":
            inhoud(k, lid, 0)
        elif k.name == "table" and not is_lijst(k):
            tabel_seg(lid, k, 0)
        else:
            t = tekst(k)
            lid.seg(t, 0, None)
            # tussenkop in de geconsolideerde tekst ("2.1. Enrolment" in 2015/1502): kop, zoals oj-ti-grseq-1 in bijlage_oj
            if any(x.startswith("title-gr-seq-level") for x in c) and kaal(t).strip() and lid.b and lid.b[-1]:
                lid.b[-1][-1]["kop"] = 1
    u["paras"] = [l.json() for l in leden if l.b]
    return u

def sternoten_bij_bijlage(s):
    """Een noot met sterretje (*1) hoort meestal bij geciteerde tekst en gaat weg (zie omzetten). Staat de verwijzing
    in een bijlage (2020/1121: onder de tabel, 2019/235, 2022/173), dan hoort de noot bij de bijlage: verwijzing en
    noot worden een zichtbaar '*', zoals in de bron."""
    for ref in s.find_all("a", id=re.compile(r"^ntc\*")):
        if not ref.find_parent("div", id=re.compile(r"^anx_")):
            continue
        noot = s.find("a", id=ref["id"].replace("ntc", "ntr", 1))
        for a in (ref, noot):
            if a is None:
                continue
            v, na = a.previous_sibling, a.next_sibling
            if isinstance(v, NavigableString) and v.rstrip().endswith("("):
                v.replace_with(NavigableString(v.rstrip()[:-1]))
            if isinstance(na, NavigableString) and na.lstrip().startswith(")"):
                na.replace_with(NavigableString(na.lstrip()[1:]))
            a.replace_with(NavigableString("*" if a is ref else "* "))

def voetnoten(s):
    """Voetnootverwijzing '(<a href="#E0001">1</a>)' wordt '{fn:1}'. In het Publicatieblad staan de
    haakjes binnen de link: '<a href="#ntr1-...">(<span class="oj-note-tag">1</span>)</a>'. Een voetnoot
    in geciteerde tekst van een wijzigingsbesluit heeft een sterretje: '#ntr*1-...', '{fn:*1}'."""
    for a in s.find_all("a", href=re.compile(r"^#(E\d+|ntr\*?\d+-)")):
        n = a.get_text().strip().strip("()").strip()
        v, na = a.previous_sibling, a.next_sibling
        if isinstance(v, NavigableString) and v.rstrip().endswith("("):
            v.replace_with(NavigableString(v.rstrip()[:-1].rstrip() + " "))
        if isinstance(na, NavigableString) and na.lstrip().startswith(")"):
            na.replace_with(NavigableString(na.lstrip()[1:]))
        a.replace_with(NavigableString("{fn:" + n + "}"))

def inpakken(s):
    """Oudere geconsolideerde teksten hebben geen div per artikel of bijlage. Pak ze in."""
    ouder = s.find(class_="title-article-norm").parent
    huidig = None
    for k in list(ouder.children):
        c = klassen(k)
        if isinstance(k, Tag) and "title-article-norm" in c:
            num = re.sub(r"^(Article|Artikel)\s*", "", tekst(k)).replace(" ", "_")
            huidig = s.new_tag("div", id="art_" + num); k.insert_before(huidig)
        elif isinstance(k, Tag) and "title-annex-1" in c:
            num = re.sub(r"^(ANNEX|BIJLAGE)\s*", "", tekst(k)) or "1"
            huidig = s.new_tag("div", id="anx_" + num); k.insert_before(huidig)
        elif isinstance(k, Tag) and ("title-division-1" in c or "title-division-2" in c) and huidig is not None and huidig["id"].startswith("art_"):
            huidig = None   # kop van een hoofdstuk of afdeling: het artikel is af (anders schuift de kop in het vorige artikel)
            continue
        elif isinstance(k, Tag) and k.name == "hr" and "separator" in c and huidig is not None and huidig["id"].startswith("anx_"):
            huidig = None
            continue
        if huidig is not None:
            huidig.append(k.extract())

def slotformule(s, eenheden):
    """De slotformule ('This Regulation shall be binding ...') staat in de bron buiten het laatste artikel."""
    fnp = s.find("div", id="fnp_1")
    arts = [u for u in eenheden if not u["annex"]]
    if not fnp or not arts:
        return
    p = fnp.find("p", class_=re.compile(r"^(oj-normal|norm)$"))
    if p is not None and re.match(r"(Done at|Gedaan te)", tekst(p)):
        p = None
    laatste = " ".join(x.get("t", "") for b in arts[-1]["paras"][-1]["b"] for x in b) if arts[-1]["paras"] else ""
    if p is not None and tekst(p) in laatste:
        p = None
    if p is not None and arts[-1]["paras"]:
        arts[-1]["paras"][-1]["b"].append([dict({"t": MARK.sub("", tekst(p)).strip(), "d": 0, "l": None, "slot": 1}, **({"s": "B"} if HERKOMST["code"] else {}))])

def bijlagen_inpakken(s):
    """Een bijlage waarvan de kop niet in een div anx_... staat (bijlage IIA in de Engelse
    geconsolideerde vennootschapsrichtlijn), krijgt alsnog een eigen div, tot de volgende bijlage."""
    for i, t1 in enumerate(s.find_all(class_="title-annex-1")):
        if t1.find_parent("div", id=re.compile(r"^anx_")):
            continue
        div = s.new_tag("div", id=f"anx_los{i}")
        t1.insert_before(div)
        knoop = t1
        while knoop is not None:
            volgende = knoop.next_sibling
            if knoop is not t1 and isinstance(knoop, Tag) and (
                    {"title-annex-1", "separator-annex"} & set(klassen(knoop))
                    or (knoop.name == "div" and str(knoop.get("id", "")).startswith("anx_"))
                    or knoop.find(class_="title-annex-1")):
                break
            div.append(knoop.extract())
            knoop = volgende

# afbeeldingen (alleen de algemene lezer zet dit, via bouwen.py --afbeeldingen; eIDAS niet, die blijft gelijk):
# map waarin de afbeeldingen uit de bron komen. In de tekst staat dan een teken AFB_BEGIN naam AFB_EIND.
AFBEELDINGEN = None
# gegevenstabellen als tabel (veld "tabel" bij het segment), niet alleen als tekst; ook alleen de algemene lezer
TABELLEN = False

def tabel_seg(lid, k, d, cont=False):
    """Een gegevenstabel: de tekst als segment (voor zoeken) en, als TABELLEN aan staat, de cellen erbij."""
    lid.seg(tekst(k), d, None, cont=cont)
    if TABELLEN and lid.b and lid.b[-1] and lid.b[-1][-1].get("t"):
        lid.b[-1][-1]["tabel"] = tabel_cellen(k)
        sp = tabel_spans(k)
        if sp:
            lid.b[-1][-1]["spans"] = sp

def tabel_blok(k):
    """Gegevenstabel in een bijlage (Publicatieblad-opmaak) als eigen segment; samengevoegde cellen alleen met TABELLEN."""
    seg = {"t": MARK.sub("", tekst(k)), "d": 0, "l": None, "tabel": tabel_cellen(k)}
    sp = tabel_spans(k) if TABELLEN else None
    if sp:
        seg["spans"] = sp
    return seg

def tabel_spans(tabel):
    """Samengevoegde cellen (colspan, rowspan) per rij, in dezelfde vorm als tabel_cellen: [kolommen, rijen] of 0.
    Geen samengevoegde cellen: None."""
    uit, iets = [], False
    for tr in tabel.find_all("tr"):
        if tr.find_parent("table") is not tabel:
            continue
        rij = []
        for td in tr.find_all(["td", "th"], recursive=False):
            cs, rs = int(td.get("colspan") or 1), int(td.get("rowspan") or 1)
            rij.append([cs, rs] if cs > 1 or rs > 1 else 0)
            iets = iets or cs > 1 or rs > 1
        uit.append(rij)
    return uit if iets else None
AFB_BEGIN, AFB_EIND = "\ue010", "\ue011"
AFB_SRC = re.compile(r"^data:image/(jpe?g|png|gif);base64,(.+)$", re.S)

def afbeeldingen(s):
    """Afbeeldingen staan als base64 in de bron. Sla ze op als bestand (naam = hash van de inhoud) en zet een
    teken in de tekst. Een afbeelding in een <figure> wordt een eigen alinea; een afbeelding in de tekst blijft daar."""
    for img in s.find_all("img"):
        m = AFB_SRC.match(img.get("src", ""))
        if not m:
            continue   # de Europese vlag in de kop (een gewone link) en dergelijke
        data = base64.b64decode(m.group(2))
        naam = hashlib.sha1(data).hexdigest()[:16] + "." + ("jpg" if m.group(1).startswith("jp") else m.group(1))
        os.makedirs(AFBEELDINGEN, exist_ok=True)
        doel = os.path.join(AFBEELDINGEN, naam)
        if not os.path.exists(doel):
            open(doel, "wb").write(data)
        # breedte zoals in het Publicatieblad (attribuut width), zodat een afbeelding niet groter wordt dan bedoeld
        b = re.match(r"\d+(?:\.\d+)?", img.get("width", ""))
        teken = AFB_BEGIN + naam + (f"@{round(float(b.group()))}" if b else "") + AFB_EIND
        fig = img.find_parent("figure")
        if fig is not None and not fig.get_text(strip=True):
            p = s.new_tag("p", attrs={"class": "oj-normal norm"}); p.string = teken
            fig.replace_with(p)
        else:
            img.replace_with(NavigableString(" " + teken + " "))

SUP_CIJFERS = str.maketrans("0123456789+-−", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻")

def superscript(s):
    """Superscript dat geen voetnootverwijzing is (die staan in een link): een exponent na een cijfer wordt
    superscript-cijfers ("10²⁵", AI-verordening art. 51; was "10 25"), een rangtelwoord sluit aan ("1st", "16th")."""
    for sp in s.find_all(["span", "sup"], class_=re.compile(r"(^|\s)(oj-)?super(script)?(\s|$)")):
        if sp.find_parent("a") or sp.find("a"):
            continue
        inhoud = sp.get_text()
        voor = sp.previous_sibling
        if not isinstance(voor, NavigableString) or not voor:
            continue
        if re.fullmatch(r"[0-9+\-−]{1,4}", inhoud) and re.search(r"\d$", voor):
            voor.replace_with(voor + inhoud.translate(SUP_CIJFERS)); sp.decompose()
        elif re.fullmatch(r"(st|nd|rd|th|e|ste|de|o)", inhoud) and re.search(r"\d$", voor):
            voor.replace_with(voor + inhoud); sp.decompose()

def omzetten(pad):
    s = BeautifulSoup(open(pad, encoding="utf-8"), "lxml")
    if AFBEELDINGEN:
        afbeeldingen(s)
    sternoten_bij_bijlage(s)
    voetnoten(s)
    superscript(s)
    # voetnoten bij geciteerde tekst (*1, *2) horen bij die tekst, niet bij deze handeling: weg, net als de verwijzing {fn:*1}
    for v in s.find_all("p", class_="oj-note"):
        if v.find("a", id=re.compile(r"^ntr\*")):
            v.decompose()
    for m in s.find_all(string=re.compile("[►◄▼]")):
        m.replace_with(re.sub(r"[►▼]\s*[A-Z]\d*\s*|◄", "", m))
    if s.find(class_="oj-ti-art"):
        e = omzetten_oj(s); slotformule(s, e); return e
    if not s.find("div", id=re.compile(r"^(art|anx)_")) and not s.find(class_="title-article-norm") and s.find("p", class_="oj-normal"):
        return zonder_artikelen(s)
    if not s.find("div", id=re.compile(r"^art_")) and s.find(class_="title-article-norm"):
        inpakken(s)
    herkomst_markeren(s)
    eenheden = []
    for div in s.find_all("div", id=re.compile(r"^art_[^.]+$")):
        ctx = {"ch": None, "cht": None, "sec": None, "sect": None}
        sct = div.find_parent("div", id=re.compile(r"^cpt_[^.]+\.sct_\d+$"))
        cpt = div.find_parent("div", id=re.compile(r"^cpt_[^.]+$"))
        if cpt:
            ctx["ch"] = MARK.sub("", tekst(cpt.find(class_="title-division-1", recursive=False)))
            t2 = cpt.find(class_="title-division-2", recursive=False)
            ctx["cht"] = MARK.sub("", tekst(t2)) if t2 else None
        if sct:
            ctx["sec"] = MARK.sub("", tekst(sct.find(class_="title-division-1", recursive=False)))
            t2 = sct.find(class_="title-division-2", recursive=False)
            ctx["sect"] = MARK.sub("", tekst(t2)) if t2 else None
        eenheden.append(artikel(div, ctx))
    bijlagen_inpakken(s)
    for div in s.find_all("div", id=re.compile(r"^anx_[^.]*$")):
        eenheden.append(bijlage(div))
    slotformule(s, eenheden)
    return eenheden


# ------------------------------------------------------------------ Publicatieblad-opmaak (oj-*)
NUMLID = re.compile(r"^(\d+[a-z]*)\.\s+(.*)$", re.S)

def kader(td, lid, d):
    """Een tabel met één kolom is een kader rond tekst (bijvoorbeeld aangehaalde wetsartikelen in bijlage I bij
    2022/254). Werd overgeslagen omdat alleen rijen met twee kolommen (label en tekst) meetelden (7 december 2026)."""
    for k in td.children:
        if not isinstance(k, Tag):
            continue
        if k.name == "table":
            oj_punten(k, lid, d)
        elif k.name == "div" and k.find(["p", "table"]) is not None:
            kader(k, lid, d)
        else:
            t = tekst(k)
            if t:
                lid.seg(t, d, None)

def oj_punten(tabel, lid, d):
    """Rijen van een opsommingstabel in volgorde: twee kolommen (label en tekst) is een punt, één kolom een kader."""
    for tr in tabel.find_all("tr"):
        if tr.find_parent("table") is not tabel:
            continue
        tds = tr.find_all("td", recursive=False)
        if len(tds) == 3 and not tekst(tds[0]):
            tds = tds[1:]  # lijst met een lege inspringkolom
        if len(tds) == 1:
            kader(tds[0], lid, d)
        elif len(tds) == 2:
            oj_punt(tr, label(tekst(tds[0])), tds[1], lid, d)

def oj_punt(tr, lab, td2, lid, d):
    tds = [None, td2]
    ruw = tekst(tr.find_all("td", recursive=False)[0])
    open_q = ruw if ruw[:1] in AANHALING else None
    gehad = False
    for k in tds[1].children:
        if isinstance(k, NavigableString):
            if k.strip() and lid.b and lid.b[-1]:
                lid.b[-1][-1]["t"] += MARK.sub("", k.strip())
            continue
        if k.name == "table":
            if not gehad and lab:
                # een punt dat met punten begint, houdt zijn nummer (2026/1731 bijlage XII: "(7)" voor "5.1 Introduction")
                if not lid.b:
                    lid.b.append([])
                lid.b[-1].append({"t": "", "d": d, "l": lab}); gehad = True
            if meer_kolommen(k):
                tabel_seg(lid, k, d + 1)   # gegevenstabel in een punt (2026/1731 bijlage I)
            else:
                oj_punten(k, lid, d + 1)
            continue
        t = tekst(k)
        if not t:
            continue
        if not gehad:
            lid.seg(t, d, lab); gehad = True
            if open_q:
                lid.b[-1][-1]["q"] = open_q
        else:
            lid.seg(t, d, None, cont=True)
    if not gehad and lab:
        # een punt zonder tekst houdt zijn nummer (2021/915 bijlage I: "2." voor een tweede partij, in te vullen)
        if not lid.b:
            lid.b.append([])
        lid.b[-1].append({"t": "", "d": d, "l": lab})

def meer_kolommen(tabel):
    """Een tabel zonder oj-table-klasse met drie of meer gevulde kolommen is een gegevenstabel, geen opsomming."""
    for tr in tabel.find_all("tr"):
        if tr.find_parent("table") is not tabel:
            continue
        tds = tr.find_all(["td", "th"], recursive=False)
        if len(tds) == 3 and not tekst(tds[0]):
            tds = tds[1:]
        if len(tds) >= 3:
            return True
    return False

def oj_inhoud(el, lid, d=0):
    for k in el.children:
        if not isinstance(k, Tag):
            continue
        c = klassen(k)
        if k.name == "table":
            if "oj-table" in c or meer_kolommen(k):
                tabel_seg(lid, k, d)  # gegevenstabel (ook zonder oj-table: de inhoudsopgave van 2022/254 bijlage I)
            else:
                oj_punten(k, lid, d + 1)
        elif k.name == "div" and "grid-container" in c:
            k1 = k.find(class_="grid-list-column-1")
            punt(k.find(class_="grid-list-column-2"), lid, d + 1, label(tekst(k1)) if k1 else None)
        elif k.name == "div":
            oj_inhoud(k, lid, d)
        elif k.name == "p" and not ({"oj-ti-art", "oj-sti-art"} & set(c) and str(k.parent.get("id", "")).startswith("art_")):
            # de kop van het eigen artikel niet, wel die van een aangehaald artikel ("‘Article 4" in een vervanging)
            lid.seg(tekst(k), d, None)

def artikel_oj(div):
    num = tekst(div.find(class_="oj-ti-art")).replace("Article", "").replace("Artikel", "").strip()
    tit = div.find(class_="oj-sti-art")
    uid = "art-" + num
    u = {"id": uid, "num": num, "title": tekst(tit) if tit else "", "annex": False, "paras": []}
    los = None
    huidige_def = None
    for k in div.children:
        if not isinstance(k, Tag) or "eli-title" in klassen(k) or "oj-ti-art" in klassen(k):
            continue
        # definities als genummerde alinea's ("1.   „term”: ...")
        if DEF.search(u["title"]) and k.name == "p":
            m = NUMLID.match(tekst(k))
            if m:
                huidige_def = Lid(m.group(1), f"{uid}-def-{m.group(1)}"); huidige_def.k = "d"
                huidige_def.seg(m.group(2).strip(), 0, None)
                u["paras"].append(huidige_def); continue
        if huidige_def is not None and k.name == "table" and "oj-table" not in klassen(k):
            oj_punten(k, huidige_def, 1); continue
        # genummerd lid met daarin de definities in tabellen (AMLR art. 2, lid 1) of met punten
        eerste_p = k.find("p", recursive=False) if k.name == "div" else None
        m_lid = NUMLID.match(tekst(eerste_p)) if eerste_p is not None and DEF.search(u["title"]) else None
        if m_lid and k.find("table", recursive=False):
            lid = Lid(m_lid.group(1), f"{uid}-{m_lid.group(1)}")
            lid.seg(m_lid.group(2).strip(), 0, None)
            u["paras"].append(lid); los = None
            for x in k.children:
                if x is eerste_p or not isinstance(x, Tag):
                    continue
                rijen = list(tabelrijen(x)) if x.name == "table" and "oj-table" not in klassen(x) else []
                if rijen and all(n and re.fullmatch(r"\d+[a-z]*", n) for _, n, _ in rijen):
                    for tr, n, td in rijen:
                        dl = Lid(n, f"{uid}-def-{n}"); dl.k = "d"
                        oj_inhoud(td, dl, 0)
                        u["paras"].append(dl)
                    lid = Lid(None, None); u["paras"].append(lid)   # tekst na de definities hoort bij hetzelfde lid
                else:
                    oj_inhoud_een(x, lid)
            continue
        if DEF.search(u["title"]) and (k.name == "table" or (k.name == "div" and k.find("table", recursive=False))):
            tabellen = [k] if k.name == "table" else k.find_all("table", recursive=False)
            for tb in tabellen:
                for tr, n, td in tabelrijen(tb):
                    # genummerd met cijfers (1, 2a) of met letters (a, b: DSA art. 3)
                    if n and re.fullmatch(r"\d+[a-z]*|[a-z]{1,4}", n):
                        dl = Lid(n, f"{uid}-def-{n}"); dl.k = "d"
                        oj_inhoud(td, dl, 0)
                        u["paras"].append(dl)
                    else:   # niet herkend: niet weglaten, als gewone alinea houden
                        dl = Lid(None, None)
                        oj_inhoud(td, dl, 0)
                        u["paras"].append(dl)
            if k.name == "div":
                for x in k.find_all("p", recursive=False):
                    if los is None:
                        los = Lid(None, None); u["paras"].insert(0, los)
                    los.seg(tekst(x), 0, None)
            continue
        eerste = k.find("p", class_="oj-normal") if k.name == "div" else None
        m = NUMLID.match(tekst(eerste)) if eerste is not None and eerste.parent is k else None
        if m:
            lid = Lid(m.group(1), f"{uid}-{m.group(1)}")
            lid.seg(m.group(2).strip(), 0, None)
            for x in k.children:
                if x is eerste or not isinstance(x, Tag):
                    continue
                oj_inhoud_een(x, lid)
            u["paras"].append(lid); los = None
            continue
        if los is None:
            los = Lid(None, None); u["paras"].append(los)
        oj_inhoud_een(k, los)
    u["paras"] = [p.json() for p in u["paras"] if p.b]
    return u

def oj_inhoud_een(x, lid):
    if x.name == "table":
        if "oj-table" in klassen(x):
            tabel_seg(lid, x, 0)
        else:
            oj_punten(x, lid, 1)
    elif x.name == "div":
        oj_inhoud(x, lid, 0)
    elif x.name == "p":
        lid.seg(tekst(x), 0, None)

def tabel_cellen(tabel):
    """Gegevenstabel als lijst van rijen met celteksten (rowspan/colspan genegeerd). Met TABELLEN (algemene lezer)
    staan meerdere alinea's in een cel op een eigen regel (\\n); eIDAS krijgt de cel als één regel, zoals altijd."""
    rijen = []
    for tr in tabel.find_all("tr"):
        if tr.find_parent("table") is not tabel:
            continue
        # herkomstmarkeringen in een cel gaan weg (de rij krijgt geen eigen markering)
        rijen.append([MARK.sub("", cel_tekst(td) if TABELLEN else tekst(td)) for td in tr.find_all(["td", "th"], recursive=False)])
    return rijen

def cel_tekst(td):
    # regels in volgorde: elke alinea, en losse tekst buiten een alinea (2024/436 bijlage I: een schuingedrukte
    # aanwijzing als span tussen een alinea en een geneste tabel)
    regels, los = [], []
    def klaar():
        t = WS.sub(" ", " ".join(los)).replace(" ,", ",").replace(" .", ".").replace(" ;", ";").replace(" :", ":").strip()
        if t:
            regels.append(t)
        los.clear()
    def loop(el):
        for k in el.children:
            if isinstance(k, NavigableString):
                los.append(str(k))
            elif k.name == "p" and not k.find("p"):
                klaar()
                if tekst(k):
                    regels.append(tekst(k))
            elif k.find(["p", "div", "table"]) is not None or k.name in ("div", "table", "tbody", "tr", "td", "th"):
                klaar(); loop(k); klaar()
            else:
                los.append(k.get_text(" "))
    loop(td); klaar()
    return "\n".join(regels) if len(regels) > 1 and len("".join(regels)) >= len(tekst(td)) - 5 * len(regels) else tekst(td)

def bijlage_oj(div):
    uid = "annex-" + (div["id"][4:].replace(" ", "") if div["id"] != "anx_1" else "")
    uid = uid.rstrip("-")
    tit = div.find_all("p", class_="oj-doc-ti", recursive=False)
    num = re.sub(r"^(ANNEX|BIJLAGE|BĲLAGE)\s*", "", tekst(tit[0]).strip(AANHALING + " ")) if tit else ""
    if re.fullmatch(r"[IVXLC]+", num):   # het nummer uit de kop; het id in de bron is niet altijd betrouwbaar
        uid = "annex-" + num
    u = {"id": uid, "num": num, "title": tekst(tit[1]) if len(tit) > 1 else "", "annex": True, "paras": []}
    huidig = Lid(None, None); leden = [huidig]

    def loop(el):
        nonlocal huidig
        for k in el.children:
            if not isinstance(k, Tag) or k in tit[:2]:   # een derde kopregel (2023/1795 bijlage VII: het adres) blijft
                continue
            c = klassen(k)
            if k.name == "p" and ({"oj-ti-grseq-1", "oj-ti-tbl", "oj-doc-ti", "oj-ti-annotation"} & set(c)):
                huidig.b.append([{"t": MARK.sub("", tekst(k)), "d": 0, "l": None, "kop": 1}])
            elif k.name == "p" and ("oj-normal" in c or "oj-note" in c):
                t = tekst(k)
                m = NUMLID.match(t)
                if m and "oj-normal" in c:
                    huidig = Lid(m.group(1), f"{uid}-{m.group(1)}"); leden.append(huidig)
                    huidig.seg(m.group(2).strip(), 0, None)
                else:
                    huidig.seg(t, 0, None)
            elif k.name == "table" and ("oj-table" in c or meer_kolommen(k)):
                # ook drie kolommen zonder oj-table: inhoudsopgave 2022/254 bijlage I (die worden samengevoegd)
                huidig.b.append([dict(tabel_blok(k), **({} if "oj-table" in c else {"los_tabel": 1}))])
            elif k.name == "table":
                oj_punten(k, huidig, 1)
            elif k.name == "div" and "oj-enumeration-spacing" in c:
                kids = [x for x in k.children if isinstance(x, Tag)]
                if not kids:
                    continue
                lab = label(tekst(kids[0]))
                genummerd = bool(lab and re.fullmatch(r"\d+", lab))
                if genummerd:
                    huidig = Lid(lab, f"{uid}-{lab}"); leden.append(huidig)
                diepte = 0 if genummerd else 1
                eerste = True
                for x in kids[1:]:
                    if x.name == "table" and "oj-table" in klassen(x):
                        huidig.b.append([tabel_blok(x)])
                    elif x.name == "table":
                        oj_punten(x, huidig, diepte + 1)
                    else:
                        t = tekst(x)
                        if t:
                            huidig.seg(t, diepte, (None if genummerd else lab) if eerste else None, cont=not eerste)
                            eerste = False
            elif k.name == "div":
                loop(k)
            elif k.name == "p" and k.get("style", "").startswith("display: inline"):
                continue
    loop(div)
    for l in leden:
        l.b = rijen_samen(l.b)
    u["paras"] = [l.json() for l in leden if l.b]
    return u

def rijen_samen(blokken):
    """Opeenvolgende tabellen van één rij met evenveel kolommen (de inhoudsopgave van 2022/254 bijlage I: één tabel
    per regel) worden één tabel."""
    uit = []
    for b in blokken:
        een = len(b) == 1 and b[0].get("los_tabel") and len(b[0]["tabel"]) == 1 and not b[0].get("spans")
        vorig = uit[-1] if uit else None
        if een and vorig and len(vorig) == 1 and vorig[0].get("tabel") and not vorig[0].get("spans") \
                and vorig[0].get("rijen1") and len(vorig[0]["tabel"][0]) == len(b[0]["tabel"][0]) and vorig[0].get("s") == b[0].get("s"):
            vorig[0]["tabel"].append(b[0]["tabel"][0])
            vorig[0]["t"] += " " + b[0]["t"]
            continue
        if een:
            b = [dict(b[0], rijen1=1)]
        uit.append(b)
    for b in uit:
        for sg in b:
            sg.pop("rijen1", None); sg.pop("los_tabel", None)
    return uit

def omzetten_oj(s):
    # een bijlage zonder anx-id (2021/915 NL: de kop "BĲLAGE" staat in een div zonder id) krijgt er alsnog een
    for kop in s.find_all("p", class_="oj-doc-ti"):
        d = kop.parent
        if (d.name == "div" and not d.get("id") and kop is d.find("p") and not d.find_parent("div", id=re.compile(r"^anx_"))
                and re.fullmatch(r"(ANNEX|BIJLAGE|BĲLAGE)(\s+[IVXLC]+)?", tekst(kop).replace("\xa0", " "))
                and not s.find("div", id="anx_1")):
            d["id"] = "anx_1"
    # een los deel na een bijlage, zonder artikel of bijlage erin, hoort bij die bijlage (2022/254: het Koreaanse
    # rechtskader na de brief in bijlage II staat in een eigen deel van het Publicatieblad, zonder anx-id)
    if s.body is not None:
        vorige = None
        for deel in s.body.find_all("div", recursive=False):
            bijl = deel.find_all("div", id=re.compile(r"^anx_[^.]*$"))
            if bijl:
                vorige = bijl[-1]
            elif vorige is not None and not deel.find("div", id=re.compile(r"^art_")) and deel.get_text(strip=True):
                for k in list(deel.children):
                    vorige.append(k.extract())
    uit = []
    for div in s.find_all("div", id=re.compile(r"^art_[^.]+$")):
        uit.append(artikel_oj(div))
    for div in s.find_all("div", id=re.compile(r"^anx_[^.]*$")):
        uit.append(bijlage_oj(div))
    return uit

def zonder_artikelen(s):
    """Een besluit zonder artikelen en bijlagen (2022/480 van het Europees Parlement: overwegingen en genummerde
    besluitpunten) wordt één eenheid 'tekst' met alles na de titel, zonder voetnoten en ondertekening."""
    deel = s.find("div", class_="eli-container")
    if deel is None:
        return []
    lid = Lid(None, None)
    for k in list(deel.children):
        if not isinstance(k, Tag):
            continue
        c = set(klassen(k))
        if k.get("id") == "tit_1" or c & {"oj-note", "oj-signatory", "oj-final", "oj-doc-end", "oj-separator"} or k.name == "hr":
            continue
        if k.name == "p" and re.match(r"(Done at|Gedaan te)\b", tekst(k)):
            break
        if k.name == "table" and not ("oj-table" in c or meer_kolommen(k)):
            oj_punten(k, lid, 1)
        elif k.name == "table":
            tabel_seg(lid, k, 0)
        elif k.name == "div":
            oj_inhoud(k, lid, 0)
        elif k.name == "p" and tekst(k):
            lid.seg(tekst(k), 0, None)
    # punten in geneste tabellen springen te ver in: de minst diepe punten op niveau 1
    diep = [sg["d"] for b in lid.b for sg in b if sg.get("l")]
    for b in lid.b:
        for sg in b:
            if diep and sg["d"] > 1:
                sg["d"] = max(1, sg["d"] - (min(diep) - 1))
    return [{"id": "tekst", "num": "", "title": "", "annex": False, "tekst": True, "paras": [lid.json()]}] if lid.b else []

# ------------------------------------------------------------------ algemene correcties
SUBALINEA = re.compile(r"\b(of the first subparagraph|van de eerste alinea)\b")

def normaliseren(eenheden):
    """Vangt bekende eigenaardigheden van de bron op. Elke ingreep wordt vastgelegd in
    u['correcties'], zodat zichtbaar blijft wat er is aangepast en waarom."""
    for u in eenheden:
        log = []
        ps = u["paras"]
        # 1. eerste lid zonder nummer, gevolgd door lid 2: het eerste lid is lid 1
        if not u["annex"] and len(ps) > 1 and ps[0].get("k") == "p" and ps[1].get("k") == "p" and ps[0]["n"] is None and ps[1]["n"] == "2":
            ps[0]["n"] = "1"; ps[0]["id"] = f"{u['id']}-1"
            log.append("lidnummer 1 toegevoegd: de bron nummert het eerste lid niet")
        # 2. bijlage, of artikel in een oudere geconsolideerde tekst, met genummerde leden als
        #    gewone tekst ("1. ...") wordt in leden verdeeld
        if len(ps) == 1 and (u["annex"] or not DEF.search(u.get("title", ""))):
            segs = [s for b in ps[0]["b"] for s in b]
            nrs = [re.match(r"^(\d+)[.)]\s", s.get("t", "")).group(1) for s in segs if s.get("d") == 0 and re.match(r"^\d+[.)]\s", s.get("t", ""))]
            if len(nrs) >= 2 and len(nrs) == len(set(nrs)):
                nieuw, huidig = [], None
                for s in segs:
                    m = re.match(r"^(\d+)[.)]\s+(.*)$", s.get("t", ""), re.S) if s.get("d") == 0 else None
                    if m:
                        huidig = {"k": "p", "n": m.group(1), "id": f"{u['id']}-{m.group(1)}", "b": [[dict(s, t=m.group(2))]]}
                        nieuw.append(huidig)
                    elif huidig is None:
                        huidig = {"k": "p", "n": None, "id": None, "b": [[s]]}; nieuw.append(huidig)
                    else:
                        huidig["b"][-1].append(s)
                u["paras"] = ps = nieuw
                log.append(("bijlage" if u["annex"] else "artikel") + " in genummerde leden verdeeld")
        # 2b. bijlage waarvan de genummerde punten als opsomming op niveau 1 staan
        if u["annex"] and len(ps) == 1:
            segs = [s for b in ps[0]["b"] for s in b]
            nrs = [s["l"] for s in segs if s.get("d") == 1 and s.get("l") and re.fullmatch(r"\d+", s["l"])]
            if len(nrs) >= 2 and len(nrs) == len(set(nrs)):
                nieuw, huidig = [], None
                for s in segs:
                    if s.get("d") == 1 and s.get("l") and re.fullmatch(r"\d+", s["l"]):
                        huidig = {"k": "p", "n": s["l"], "id": f"{u['id']}-{s['l']}", "b": [[dict(s, d=0, l=None)]]}
                        nieuw.append(huidig)
                    elif huidig is None:
                        # wat vóór het eerste punt staat, houdt het nummer van het lid (2024/2979 bijlage IV: "1.")
                        huidig = {"k": "p", "n": ps[0].get("n"), "id": ps[0].get("id"), "b": [[s]]}; nieuw.append(huidig)
                    else:
                        huidig["b"][-1].append(dict(s, d=max(0, s.get("d", 0) - 1)) if not s.get("del") else s)
                u["paras"] = ps = nieuw
                log.append("bijlage in genummerde leden verdeeld")
        # 2c. genummerde leden van een bijlage met dubbele nummers (elk deel nummert opnieuw):
        #     terug naar één lid met genummerde punten, anders lopen de verwijzingen door elkaar
        if u["annex"]:
            nrs = [p["n"] for p in ps if p.get("n")]
            if len(nrs) != len(set(nrs)):
                b = []
                for p in ps:
                    for i, blok in enumerate(p["b"]):
                        if i == 0 and p.get("n") and blok:
                            blok = [dict(blok[0], d=1, l=p["n"])] + [dict(x, d=x.get("d", 0) + 1) if not x.get("del") else x for x in blok[1:]]
                        b.append(blok)
                u["paras"] = ps = [{"k": "p", "n": None, "id": None, "b": b}]
                log.append("bijlage met doorlopende nummering per deel: nummers als punten weergegeven")
        # 3. een alinea die naar het punt verwijst waarin ze zou staan, of naar "the first
        #    subparagraph", hoort op lidniveau en niet in dat punt
        for p in ps:
            for b in p.get("b", []):
                lab = None
                for s in b:
                    if s.get("l"):
                        lab = s["l"]; continue
                    if s.get("d", 0) < 1 or s.get("del"):
                        continue
                    t = s.get("t", "")[:160]
                    eigen = lab and (f"point ({lab})" in t or f"punt {lab})" in t)
                    if eigen or SUBALINEA.search(t):
                        s["d"] = 0; s.pop("cont", None)
                        log.append(f"alinea op lidniveau gezet (lid {p.get('n') or '-'}): verwijst naar het punt of de eerste alinea")
        if log:
            u["correcties"] = log
    return eenheden

def voetnootteksten(pad):
    """Teksten van de voetnoten: {'1': 'Regulation (EU) 2016/679 ...'}."""
    s = BeautifulSoup(open(pad, encoding="utf-8"), "lxml")
    uit = {}
    for p in s.find_all("p", class_=re.compile(r"^(footnote|oj-note)$")):
        a = p.find("a", id=re.compile(r"^E\d+"))
        if not a:
            continue
        n = str(int(a["id"][1:]))
        a.extract()
        t = re.sub(r"^\s*\(\s*\)\s*", "", WS.sub(" ", p.get_text(" "))).strip()
        uit[n] = re.sub(r"(\d{4})([a-z])", r"\1 \2", t)  # de bron mist hier soms een spatie
    return uit

if __name__ == "__main__":
    e = normaliseren(omzetten(sys.argv[1]))
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)
    print(f"{len(e)} eenheden, {sum(len(u['paras']) for u in e)} leden")


