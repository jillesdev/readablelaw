#!/usr/bin/env python3
"""Eigen consolidatie: past wijzigingen die nog niet in de officiële geconsolideerde tekst zitten toe
op de eenheden van die tekst (na omzetten.py, vóór koppelen.py), per taal.

Een EU-wijzigingsbesluit gebruikt vaste formules (Gemeenschappelijke praktische handleiding):
"Article 10 is replaced by the following", "in Article 7, paragraph 1 is replaced by",
"the following point is added", "point (c) is deleted", "Article 13g is amended as follows" met
onderdelen (a), (b) ... In het Nederlands: "wordt vervangen door", "wordt toegevoegd",
"wordt geschrapt", "wordt als volgt gewijzigd". Dit script leest die opdrachten en voert ze uit.

Wat het niet zeker kan uitvoeren, voert het niet uit: de opdracht komt dan als tekst bij het artikel
("vangnet"), zodat wat er staat altijd klopt. Elke uitgevoerde wijziging krijgt in de segmenten
s = R (vervangen) of I (ingevoegd), door = CELEX van het wijzigingsbesluit en eigen = 1. Van elk
gewijzigd artikel blijft de officiële tekst bewaard in 'off'; een nieuw artikel krijgt 'nieuw'.

Gebruik als module: wijzig(eenheden, pad_wijzigingsbesluit, celex_wijziger, celex_doel, taal) -> verslag
"""
import copy, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omzetten as O
from omzetten import BeautifulSoup, Tag, NavigableString, tekst, klassen, Lid
from markeren import woordverschil

# ---------------------------------------------------------------- woorden per taal
ORD = {"en": ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"],
       "nl": ["eerste", "tweede", "derde", "vierde", "vijfde", "zesde", "zevende", "achtste", "negende", "tiende"]}
W = {
    "en": dict(art=r"articles?", lid=r"paragraphs?", punt=r"points?", alinea=r"subparagraphs?", zin=r"sentences?",
               streep=r"indents?", kop=r"heading", als_volgt=r"amended as follows",
               vervang=r"(?:is|are) replaced", schrap=r"(?:is|are) deleted", voegin=r"(?:is|are) inserted", voegtoe=r"(?:is|are) added",
               volgende=r"the following", na=r"after the"),
    "nl": dict(art=r"artikel(?:en)?", lid=r"lid|leden", punt=r"punt(?:en)?", alinea=r"alinea'?s?", zin=r"zin(?:nen)?",
               streep=r"streepjes?", kop=r"titel", als_volgt=r"als volgt gewijzigd",
               vervang=r"vervangen", schrap=r"geschrapt|vervalt|vervallen", voegin=r"ingevoegd", voegtoe=r"toegevoegd",
               volgende=r"(?:het|de) volgende", na=r"na het"),
}
STRUCTUUR = {"en": r"(title|chapter|section|part)", "nl": r"(titel|hoofdstuk|afdeling|deel)"}
NUMMER = r"(\d+[a-z]*(?: (?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|undecies|duodecies|terdecies|quaterdecies|quindecies|sexdecies|septdecies|octodecies|novodecies|vicies|[a-z]+vicies|[a-z]+decies))?)"
NUMLID2 = re.compile(r"^(\d+[a-z]*(?:\s(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?)\.\s+(.*)$", re.S)
AANH = "‘'“„\"”’"

def eid(nr):
    return "art-" + nr.replace(" ", "")

# ---------------------------------------------------------------- opdrachten lezen
def wijzigingsartikel(s, doel, taal):
    """Het artikel van het wijzigingsbesluit dat het doelbesluit wijzigt (of None)."""
    jaar, nr = re.match(r"3(\d{4})[RLD](\d{4})", doel).groups()
    ref = f"{jaar}/{int(nr)}"
    for div in s.find_all("div", id=re.compile(r"^art_\d+[a-z]*$")):
        p = div.find("p", class_="oj-normal", recursive=False)
        if p is not None and ref in tekst(p) and re.search(W[taal]["als_volgt"], tekst(p), re.I):
            return div, p
    return None, None

def is_opdracht(t, taal):
    w = W[taal]
    return bool(re.search(f"{w['vervang']}|{w['schrap']}|{w['voegin']}|{w['voegtoe']}|{w['als_volgt']}|\\bbecome\\b|\\bworden de bestaande\\b", t, re.I))

def opdrachten(div, kop, taal):
    """Boom van opdrachten: [{lab, tekst, inhoud: [Tag], sub: [...]}]."""
    def punten(cel, ouder_tekst):
        uit = []
        for tb in cel.find_all("table", recursive=False):
            tr = tb.find("tr")
            tds = tr.find_all("td", recursive=False) if tr else []
            if len(tds) != 2:
                continue
            lab = tekst(tds[0])
            p = tds[1].find("p", recursive=False)
            t = tekst(p) if p is not None else ""
            if lab[:1] in AANH or t[:1] in AANH or not is_opdracht(t, taal):
                continue
            inhoud = [k for k in tds[1].children if isinstance(k, Tag) and k is not p]
            sub = []
            if re.search(W[taal]["als_volgt"], t, re.I):
                sub = punten(tds[1], t); inhoud = []
            uit.append({"lab": lab, "tekst": t, "inhoud": inhoud, "sub": sub})
        return uit
    return punten(div, tekst(kop))

# ---------------------------------------------------------------- opdracht duiden
def duid(t, taal, ctx):
    """Doel en handeling van één opdracht. ctx: {'art', 'lid'} van de bovenliggende opdracht."""
    w = W[taal]
    x = re.sub(r"\s+", " ", t).strip()
    d = {"actie": None, "obj": None, "art": ctx.get("art"), "lid": ctx.get("lid"), "punt": None, "alinea": None,
         "zin": None, "streep": None, "struct": None, "bijlage": None, "nieuw": False}
    if re.search(w["als_volgt"], x, re.I): d["actie"] = "wijzig"
    elif re.search(w["vervang"], x, re.I): d["actie"] = "vervang"
    elif re.search(w["schrap"], x, re.I): d["actie"] = "schrap"
    elif re.search(w["voegin"], x, re.I): d["actie"] = "voegin"
    elif re.search(w["voegtoe"], x, re.I): d["actie"] = "voegtoe"
    # bijlage als geheel ("Annex IIB, as set out in the Annex to this Directive, is inserted")
    m = re.match(r"^(?:annex|bijlage)\s+([IVXLC]+[A-Z]?)\b", x, re.I)
    if m and re.search(r"annex to this|bijlage bij deze", x, re.I):
        d.update(obj="bijlage", bijlage=m.group(1)); return d
    # kop van een titel, hoofdstuk of afdeling
    st = STRUCTUUR[taal]
    if re.search(rf"\b(heading|titel) (?:of|van) {st}\b", x, re.I) or re.search(rf"wordt de titel van {st}\b", x, re.I):
        pad = re.findall(rf"\b{st}\s+([IVXLC]+|\d+[a-z]*)\b", x, re.I)
        d.update(obj="struct", struct=[(a.lower(), b) for a, b in pad]); return d
    # vermeldingen in volgorde
    vermeld = []
    for m in re.finditer(rf"\b(?:{w['art']})\s+{NUMMER}(?:\((\d+[a-z]*)\))?", x, re.I):
        vermeld.append(("art", m.group(1)));
        if m.group(2): vermeld.append(("lid", m.group(2)))
    for m in re.finditer(rf"\b(?:{w['lid']})\s+(\d+[a-z]*(?: bis| ter| quater)?)\b", x, re.I):
        vermeld.append(("lid", m.group(1)))
    pm = re.search(r"\bpoints? \(([a-z0-9]+)\)", x, re.I) if taal == "en" else re.search(r"\bpunt(?:en)? ([a-z0-9]+(?: bis| ter)?)\)", x, re.I)
    if pm: vermeld.append(("punt", pm.group(1)))
    am = re.search(rf"\b({'|'.join(ORD[taal])}) ({w['alinea']})\b", x, re.I)
    if am: vermeld.append(("alinea", ORD[taal].index(am.group(1).lower()) + 1))
    zm = re.search(rf"\b({'|'.join(ORD[taal])}) ({w['zin']})\b", x, re.I)
    if zm: vermeld.append(("zin", ORD[taal].index(zm.group(1).lower()) + 1))
    sm = re.search(rf"{w['na']} ({'|'.join(ORD[taal])}) ({w['streep']})\b", x, re.I)
    if sm: d["streep"] = ORD[taal].index(sm.group(1).lower()) + 1
    for k, v in vermeld:
        if k == "art": d["art"] = eid(v)
        else: d[k] = v
    # wat wordt er gewijzigd: het "volgende" ding, anders de laatste vermelding
    vm = re.search(rf"{w['volgende']} (\w+)", x, re.I)
    if re.search(rf"\b{w['kop']}\b", x, re.I):
        d["obj"] = "kop"
    elif vm:
        n = vm.group(1).lower()
        for obj in ("art", "lid", "punt", "alinea", "zin", "streep"):
            if re.fullmatch(w[obj], n):
                d["obj"] = obj; d["nieuw"] = True; break
    elif vermeld:
        d["obj"] = vermeld[-1][0]
    if re.search(r"\bbecome\b|worden de bestaande", x, re.I):
        d["actie"] = "herindeling"
    d["bron"] = x
    return d

# ---------------------------------------------------------------- nieuwe tekst omzetten
def ontcitaat(nodes):
    """Kopie van de nodes zonder het openende en sluitende aanhalingsteken (en ; of . erachter)."""
    nodes = [copy.copy(n) for n in nodes if not ({"oj-note"} & set(klassen(n)))]
    while nodes and re.fullmatch(r"[;.,\s]*", tekst(nodes[-1])):     # losse ";" na het citaat
        nodes.pop()
    teksten = [t for n in nodes for t in n.find_all(string=True) if t.strip()]
    if teksten:
        a = teksten[0]; a.replace_with(NavigableString(re.sub(rf"^\s*[{AANH}]", "", str(a), 1)))
        z = teksten[-1] if teksten[-1] is not a else None
        if z is None:
            z = [t for n in nodes for t in n.find_all(string=True) if t.strip()][-1]
        z.replace_with(NavigableString(re.sub(rf"[{AANH}]\s*[;.,]?\s*$", "", str(z))))
    # aanhalingsteken in de labelkolom van een punt ("‘(c)")
    for n in nodes:
        for t in n.find_all(string=re.compile(rf"^\s*[{AANH}]\(?[a-z0-9]+[).]?\s*$")):
            t.replace_with(NavigableString(re.sub(rf"[{AANH}]", "", str(t))))
    return nodes

def soep(html):
    return BeautifulSoup(html, "lxml")

def maak_artikelen(nodes):
    """Artikelen uit geciteerde tekst (div's met oj-ti-art)."""
    uit = []
    oud = O.NUMLID; O.NUMLID = NUMLID2
    try:
        for n in nodes:
            divs = [n] if n.find("p", class_="oj-ti-art", recursive=False) else n.find_all(lambda e: e.name == "div" and e.find("p", class_="oj-ti-art", recursive=False) is not None)
            for dv in divs:
                for sti in dv.find_all("p", class_="oj-sti-art", recursive=False):   # in een citaat staat de titel los
                    sti.wrap(BeautifulSoup("", "lxml").new_tag("div", attrs={"class": "eli-title"}))
                u = O.artikel_oj(dv)
                u["num"] = u["num"].strip(AANH + " ")
                u["id"] = eid(u["num"])
                u["title"] = u["title"].strip(AANH + " ")
                uit.append(u)
    finally:
        O.NUMLID = oud
    return uit

def maak_leden(nodes, taal):
    """Genummerde leden of losse alinea's uit geciteerde tekst."""
    s = soep("<div></div>"); wrap = s.div
    groepen, huidig = [], None
    for n in nodes:
        eerste = n if n.name == "p" else n.find("p")
        if eerste is not None and NUMLID2.match(tekst(eerste)) and (n.name == "p" or n.name == "div"):
            huidig = s.new_tag("div"); groepen.append(huidig)
        if huidig is None:
            huidig = s.new_tag("div"); groepen.append(huidig)
        huidig.append(n)
    dv = s.new_tag("div", id="art_X"); t = s.new_tag("p", attrs={"class": "oj-ti-art"}); t.string = "Article X"; dv.append(t)
    for g in groepen:
        # een groep in een div: de eerste p is het nummer, de rest binnen dezelfde div
        if g.find("div", recursive=False) is not None and len([c for c in g.children if isinstance(c, Tag)]) == 1:
            g = g.find("div", recursive=False)
        dv.append(g)
    wrap.append(dv)
    oud = O.NUMLID; O.NUMLID = NUMLID2
    try:
        u = O.artikel_oj(dv)
    finally:
        O.NUMLID = oud
    return u["paras"]

def maak_punten(nodes, d):
    lid = Lid(None, None)
    for n in nodes:
        if n.name == "table":
            O.oj_punten(n, lid, d)
        else:
            for tb in n.find_all("table", recursive=False):
                O.oj_punten(tb, lid, d)
    return [s for b in lid.b for s in b]

def platte_tekst(nodes):
    return re.sub(r"\s+", " ", " ".join(tekst(n) for n in nodes)).strip()

# ---------------------------------------------------------------- toepassen
class Toepasser:
    def __init__(self, eenheden, celex, taal, bijlagen):
        self.e, self.celex, self.taal, self.bijlagen = eenheden, celex, taal, bijlagen
        self.verslag = {"totaal": 0, "toegepast": 0, "vangnet": [], "koppen": []}

    def unit(self, uid):
        return next((u for u in self.e if u["id"] == uid), None)

    def bewaar(self, u):
        if "off" not in u and not u.get("nieuw"):
            u["off"] = copy.deepcopy({k: u[k] for k in ("title", "paras") if k in u})

    def merk(self, segs, code):
        for s in segs:
            if s.get("del"):
                continue
            s["s"] = code; s["door"] = self.celex; s["eigen"] = 1
        return segs

    def merk_paras(self, paras, code):
        for p in paras:
            for b in p["b"]:
                self.merk(b, code)
        return paras

    def lid(self, u, n):
        n2 = (n or "").replace(" ", "")
        return next((p for p in u["paras"] if (p.get("n") or "").replace(" ", "") == n2 and p.get("k", "p") == "p"), None)

    def vangnet(self, u, opdr, inhoud, reden):
        tekst_ = opdr + (": " + platte_tekst(inhoud) if inhoud else "")
        rec = {"door": self.celex, "tekst": tekst_, "reden": reden}
        if u is not None:
            u.setdefault("opdrachten", []).append(rec)
        self.verslag["vangnet"].append(dict(rec, id=u["id"] if u else None))

    def hd(self, nieuw, oud):
        """Woordverschil met de officiële tekst, voor de stand 'wijzigingen tonen'."""
        if oud and nieuw and oud.get("t") != nieuw.get("t"):
            nieuw["hd"] = woordverschil(oud["t"], nieuw["t"])

    # -- één opdracht
    def voer_uit(self, o, ctx, volledig):
        d = duid(o["tekst"], self.taal, ctx)
        if o["sub"]:
            sub_ctx = {"art": d["art"], "lid": d["lid"] if d["obj"] in ("lid", None) or d["lid"] else ctx.get("lid")}
            if d["obj"] == "art":
                sub_ctx["lid"] = None
            for s in o["sub"]:
                self.voer_uit(s, sub_ctx, f"{volledig} {s['lab']} {s['tekst']}")
            return
        self.verslag["totaal"] += 1
        u = self.unit(d["art"]) if d["art"] else None
        inhoud = ontcitaat(o["inhoud"])
        try:
            ok = self.toepassen(d, u, inhoud)
        except Exception as e:      # liever het vangnet dan een kapotte tekst
            ok = f"fout bij toepassen ({type(e).__name__}: {e})"
        if ok is True:
            self.verslag["toegepast"] += 1
        else:
            doelunit = u or (self.unit(d["art"]) if d["art"] else None)
            self.vangnet(doelunit, volledig, inhoud, ok or "opdracht niet herkend")

    def toepassen(self, d, u, inhoud):
        a, obj = d["actie"], d["obj"]
        if a == "herindeling":
            return self.herindeling(d, u, inhoud)
        if obj == "bijlage" and a == "voegin":
            return self.bijlage_invoegen(d["bijlage"])
        if obj == "struct" and a == "vervang":
            t = platte_tekst(inhoud).strip(AANH + " ;.")
            self.verslag["koppen"].append({"pad": d["struct"], "titel": t, "door": self.celex})
            return True
        if obj == "art" and a in ("voegin", "voegtoe") and d["nieuw"]:
            nieuwe = maak_artikelen(inhoud)
            if not nieuwe: return "nieuw artikel niet gevonden in de geciteerde tekst"
            for nu in nieuwe:
                if self.unit(nu["id"]): return f"artikel {nu['num']} bestaat al"
                nu["nieuw"] = self.celex; self.merk_paras(nu["paras"], "I"); nu["title_s"] = "I"
                self.plaats(nu)
            return True
        if u is None:
            return f"artikel {d['art']} niet gevonden" if d["art"] else "geen artikel in de opdracht"
        if obj == "art" and a == "vervang":
            nieuwe = maak_artikelen(inhoud)
            if len(nieuwe) != 1 or nieuwe[0]["id"] != u["id"]: return "vervangend artikel niet eenduidig"
            self.bewaar(u)
            nu = nieuwe[0]; self.merk_paras(nu["paras"], "R")
            oud = {p.get("n"): p for p in u["paras"]}
            for p in nu["paras"]:      # woordverschil per lid met hetzelfde nummer
                q = oud.get(p.get("n"))
                if q:
                    for s, t in zip([s for b in p["b"] for s in b], [s for b in q["b"] for s in b if not s.get("del")]):
                        self.hd(s, t)
            u["paras"] = nu["paras"]; u["title"] = nu["title"] or u["title"]; u["title_s"] = "R"
            return True
        if obj == "kop" and a == "vervang":
            t = platte_tekst(inhoud).strip(AANH + " ;.")
            if not t: return "nieuwe titel leeg"
            self.bewaar(u); u["title"] = t; u["title_s"] = "R"
            return True
        if obj == "lid":
            return self.lid_opdracht(d, u, inhoud)
        if obj in ("punt", "streep"):
            return self.punt_opdracht(d, u, inhoud)
        if obj == "alinea":
            return self.alinea_opdracht(d, u, inhoud)
        if obj == "zin" and a == "vervang":
            return self.zin_vervangen(d, u, inhoud)
        return f"soort opdracht niet ondersteund ({a} {obj})"

    def herindeling(self, d, u, inhoud):
        """'the first, second and third paragraphs become the first, second and third subparagraphs of a new
        paragraph 1 and the following paragraph is added': de bestaande tekst wordt lid 1, het nieuwe lid komt erachter."""
        if u is None: return "artikel niet gevonden"
        m = re.search(r"(?:new paragraph|nieuw lid) (\d+)", d["bron"], re.I)
        if not m or len(u["paras"]) != 1 or u["paras"][0].get("n"):
            return "herindeling van leden: met de hand na te gaan"
        nieuw = maak_leden(inhoud, self.taal) if inhoud else []
        if inhoud and (len(nieuw) != 1 or not nieuw[0].get("n")):
            return "herindeling: nieuw lid niet eenduidig"
        self.bewaar(u)
        p = u["paras"][0]; p["n"] = m.group(1); p["id"] = f"{u['id']}-{m.group(1)}"
        for b in p["b"]:
            if b and not b[0].get("del"):
                b[0]["eigen_n"] = 1     # alleen het lidnummer is nieuw
        if nieuw:
            self.merk_paras(nieuw, "I"); nieuw[0]["id"] = f"{u['id']}-{nieuw[0]['n']}"
            u["paras"].append(nieuw[0])
        return True

    def plaats(self, nu):
        """Nieuw artikel na het artikel met het hoogste lagere nummer."""
        def sleutel(uid):
            m = re.match(r"art-(\d+)([a-z]*)", uid)
            if not m: return None
            from koppelen import LETTER
            suf = m.group(2)
            if suf and suf in LETTER: suf = LETTER[suf]
            return (int(m.group(1)), len(suf), suf)
        k = sleutel(nu["id"]); pos = None
        for i, u in enumerate(self.e):
            if u.get("annex"): break
            ku = sleutel(u["id"])
            if ku and ku < k: pos = i
        for veld in ("ch", "cht", "sec", "sect"):
            if pos is not None: nu[veld] = self.e[pos].get(veld)
        self.e.insert((pos + 1) if pos is not None else 0, nu)

    def bijlage_invoegen(self, num):
        if not self.bijlagen: return "bijlage niet gevonden in het wijzigingsbesluit"
        u, koppen = self.bijlagen[0]
        # de bijlage van het wijzigingsbesluit citeert de nieuwe bijlage: "ANNEX", dan "‘ANNEX IIB" en de titel als koppen
        koppen = koppen + [b[0]["t"] for p in u["paras"] for b in p["b"] if b and b[0].get("kop")]
        if not any(re.match(rf"^[{AANH}]?\s*(ANNEX|BIJLAGE)\s+{num}$", k, re.I) for k in koppen):
            return f"bijlage {num} niet gevonden in de bijlage van het wijzigingsbesluit"
        titels = [k for k in koppen if not re.match(rf"^[{AANH}]?\s*(ANNEX|BIJLAGE)\b", k, re.I)]
        u["num"] = num; u["id"] = "annex-" + num; u["nieuw"] = self.celex; u["title_s"] = "I"
        u["title"] = titels[0].strip(AANH + " ") if titels else ""
        for p in u["paras"]:     # de koppen zelf niet nog eens als tekst
            p["b"] = [b for b in p["b"] if not (b and b[0].get("kop") and b[0]["t"] in koppen)]
        u["paras"] = [p for p in u["paras"] if p["b"]]
        # sluitend aanhalingsteken aan het eind van de bijlage
        laatste = next((p for p in reversed(u["paras"]) if p["b"] and p["b"][-1]), None)
        if laatste:
            laatste["b"][-1][-1]["t"] = re.sub(rf"[{AANH}]\s*[.;]?\s*$", "", laatste["b"][-1][-1].get("t", ""))
        self.merk_paras(u["paras"], "I")
        if self.unit(u["id"]): return f"bijlage {num} bestaat al"
        # na de bijlage die ervoor komt (IIA voor IIB), anders achteraan
        voor = num[:-1] + chr(ord(num[-1]) - 1) if re.search(r"[B-Z]$", num) else None
        i = next((i for i, x in enumerate(self.e) if voor and x["id"] == "annex-" + voor), None)
        self.e.insert(i + 1 if i is not None else len(self.e), u)
        return True

    # -- leden
    def lid_opdracht(self, d, u, inhoud):
        a = d["actie"]
        if a == "schrap":
            p = self.lid(u, d["lid"])
            if not p: return f"lid {d['lid']} niet gevonden"
            self.bewaar(u); i = u["paras"].index(p)
            u["paras"][i] = {"k": "p", "n": None, "id": None, "b": [[{"del": 1, "s": "D", "door": self.celex, "eigen": 1}]]}
            return True
        nieuw = maak_leden(inhoud, self.taal)
        if nieuw and all(not p.get("n") for p in nieuw) and a == "voegtoe" and not any(q.get("n") for q in u["paras"]):
            # "paragraph" in een artikel zonder genummerde leden is een alinea: achteraan erbij
            blokken = [b for q in nieuw for b in q["b"]]
            self.bewaar(u)
            for b in blokken: self.merk(b, "I")
            u["paras"][-1]["b"] += blokken
            return True
        if not nieuw or any(not p.get("n") for p in nieuw):
            return "nieuw lid zonder nummer"
        self.merk_paras(nieuw, "R" if a == "vervang" else "I")
        for p in nieuw:
            p["id"] = f"{u['id']}-{p['n'].replace(' ', '')}"
        if a == "vervang":
            if len(nieuw) != 1: return "meer dan één vervangend lid"
            p = self.lid(u, d["lid"])
            if not p or (nieuw[0]["n"] or "").replace(" ", "") != (d["lid"] or "").replace(" ", ""):
                return f"lid {d['lid']} niet gevonden"
            self.bewaar(u)
            for s, t in zip([s for b in nieuw[0]["b"] for s in b], [s for b in p["b"] for s in b if not s.get("del")]):
                self.hd(s, t)
            u["paras"][u["paras"].index(p)] = nieuw[0]
            return True
        if a in ("voegtoe", "voegin"):
            self.bewaar(u)
            for p in nieuw:
                if self.lid(u, p["n"]): return f"lid {p['n']} bestaat al"
                if a == "voegtoe":
                    u["paras"].append(p)
                else:    # op nummervolgorde: 2a na 2
                    basis = re.match(r"\d+", p["n"]).group(0)
                    idx = max((i for i, q in enumerate(u["paras"]) if re.match(rf"^{basis}(\D|$)", (q.get("n") or ""))), default=None)
                    if idx is None: return f"plaats voor lid {p['n']} niet gevonden"
                    u["paras"].insert(idx + 1, p)
            return True
        return f"lidopdracht niet ondersteund ({a})"

    # -- punten en streepjes
    def punt_opdracht(self, d, u, inhoud):
        a = d["actie"]
        # definities (artikel met k = d): punten zijn genummerde begrippen
        if any(p.get("k") == "d" for p in u["paras"]) and d["obj"] == "punt" and not d["lid"]:
            if a not in ("voegtoe", "voegin"): return "wijziging van een begrip: nog niet ondersteund"
            segs = maak_punten(inhoud, 0)
            nieuw = []
            for s in segs:
                if s.get("l"):
                    nieuw.append({"k": "d", "n": s["l"], "id": f"{u['id']}-def-{s['l']}", "b": [[dict(s, d=0, l=None)]]})
                elif nieuw:
                    nieuw[-1]["b"][-1].append(dict(s, d=max(0, s.get("d", 1) - 1)))
            if not nieuw: return "geen begrippen in de geciteerde tekst"
            self.bewaar(u); self.merk_paras(nieuw, "I"); u["paras"] += nieuw
            return True
        p = self.lid(u, d["lid"]) if d["lid"] else (u["paras"][0] if len(u["paras"]) == 1 or not any(q.get("n") for q in u["paras"]) else None)
        if p is None: return f"lid {d['lid'] or '(zonder nummer)'} niet gevonden"
        segs = [(bi, si, s) for bi, b in enumerate(p["b"]) for si, s in enumerate(b)]
        if d["obj"] == "streep":
            streepjes = [(bi, si) for bi, si, s in segs if s.get("l") in ("—", "-", "–") and s.get("d") == 1]
            if a != "voegin" or not d["streep"] or len(streepjes) < d["streep"]: return "streepje niet gevonden"
            nieuw = self.merk(maak_punten(inhoud, 1), "I")
            if not nieuw: return "geen streepje in de geciteerde tekst"
            bi, si = streepjes[d["streep"] - 1]
            eind = self.einde_punt(p["b"][bi], si)
            self.bewaar(u); p["b"][bi][eind:eind] = nieuw
            return True
        diepte = 1
        if a in ("vervang", "schrap"):
            treffer = [(bi, si) for bi, si, s in segs if s.get("l") == d["punt"] and not s.get("cont")]
            if len(treffer) != 1: return f"punt ({d['punt']}) niet eenduidig gevonden"
            bi, si = treffer[0]; blok = p["b"][bi]; eind = self.einde_punt(blok, si)
            self.bewaar(u)
            if a == "schrap":
                blok[si:eind] = [{"del": 1, "s": "D", "door": self.celex, "eigen": 1}]
                return True
            nieuw = self.merk(maak_punten(inhoud, blok[si].get("d", 1)), "R")
            if not nieuw or nieuw[0].get("l") != d["punt"]: return "vervangend punt niet gevonden"
            for s, t in zip(nieuw, blok[si:eind]): self.hd(s, t)
            blok[si:eind] = nieuw
            return True
        if a in ("voegtoe", "voegin"):
            punten = [(bi, si) for bi, si, s in segs if s.get("l") and s.get("d") == diepte]
            nieuw = self.merk(maak_punten(inhoud, diepte), "I")
            if not nieuw: return "geen punt in de geciteerde tekst"
            if not punten:
                return "lid zonder punten"
            bi, si = punten[-1] if a == "voegtoe" else self.plek_punt(segs, nieuw[0].get("l"), diepte)
            if bi is None: return "plaats voor het nieuwe punt niet gevonden"
            blok = p["b"][bi]; eind = self.einde_punt(blok, si)
            self.bewaar(u)
            # het laatste punt eindigde met een punt; nu volgt er nog een: laat de tekst zoals de bron
            blok[eind:eind] = nieuw
            return True
        return f"puntopdracht niet ondersteund ({a})"

    def plek_punt(self, segs, lab, diepte):
        kand = [(bi, si, s) for bi, si, s in segs if s.get("l") and s.get("d") == diepte and s["l"] < (lab or "")]
        return (kand[-1][0], kand[-1][1]) if kand else (None, None)

    def einde_punt(self, blok, si):
        """Index na het punt dat op si begint (inclusief subpunten en doorlopende tekst)."""
        d = blok[si].get("d", 1); j = si + 1
        while j < len(blok) and (blok[j].get("d", 0) > d or (blok[j].get("d") == d and not blok[j].get("l") and blok[j].get("cont"))):
            j += 1
        return j

    # -- alinea's en zinnen
    def alinea_opdracht(self, d, u, inhoud):
        p = self.lid(u, d["lid"]) if d["lid"] else (u["paras"][0] if len(u["paras"]) == 1 else None)
        if p is None: return f"lid {d['lid']} niet gevonden"
        a = d["actie"]
        if a in ("voegtoe",):
            nieuw = maak_leden(inhoud, self.taal)
            blokken = [b for q in nieuw for b in q["b"]]
            if not blokken or any(q.get("n") for q in nieuw): return "nieuwe alinea niet eenduidig"
            self.bewaar(u)
            for b in blokken: self.merk(b, "I")
            p["b"] += blokken
            return True
        n = d["alinea"]
        if not n or n > len(p["b"]): return f"alinea {n} niet gevonden"
        if a == "schrap":
            self.bewaar(u); p["b"][n - 1] = [{"del": 1, "s": "D", "door": self.celex, "eigen": 1}]
            return True
        if a == "vervang":
            nieuw = maak_leden(inhoud, self.taal)
            blokken = [b for q in nieuw for b in q["b"]]
            if len(blokken) != 1: return "vervangende alinea niet eenduidig"
            self.bewaar(u); self.merk(blokken[0], "R")
            for s, t in zip(blokken[0], p["b"][n - 1]): self.hd(s, t)
            p["b"][n - 1] = blokken[0]
            return True
        return f"alineaopdracht niet ondersteund ({a})"

    def zin_vervangen(self, d, u, inhoud):
        p = self.lid(u, d["lid"]) if d["lid"] else (u["paras"][0] if len(u["paras"]) == 1 else None)
        if p is None or not p["b"] or not p["b"][0]: return f"lid {d['lid']} niet gevonden"
        if d["zin"] != 1: return "alleen de eerste zin wordt ondersteund"
        s = p["b"][0][0]; t = s.get("t", "")
        nieuw = platte_tekst(inhoud).strip(AANH + " ")
        if p.get("n"):     # het citaat begint soms met het lidnummer ("1. Member States …")
            nieuw = re.sub(rf"^{re.escape(p['n'])}\.\s+", "", nieuw)
        m = re.match(r"^(.+?[.:;])(\s+[A-Z(‘“„].*)?$", t, re.S)
        if not m or not nieuw: return "eerste zin niet eenduidig"
        self.bewaar(u)
        oud = dict(s)
        s["t"] = nieuw + (m.group(2) or "")
        self.merk([s], "R"); self.hd(s, oud)
        return True

def toepassingsdata(s, taal="en"):
    """Datum van toepassing uit het artikel over omzetting (richtlijn) of inwerkingtreding."""
    MAANDEN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    def iso(t):
        m = re.match(r"(\d{1,2}) (\w+) (\d{4})", t)
        return f"{m.group(3)}-{MAANDEN.index(m.group(2).lower()) + 1:02d}-{int(m.group(1)):02d}" if m and m.group(2).lower() in MAANDEN else None
    for div in s.find_all("div", id=re.compile(r"^art_\d+$")):
        ti = div.find("p", class_="oj-sti-art")
        if not ti or not re.search(r"^(Transposition|Entry into force)", tekst(ti)):
            continue
        uit = {"datum": None, "uitz": []}
        for p in div.find_all(["p", "div"], recursive=True):
            t = tekst(p)
            if p.name == "div" and p.find("div"): continue
            if t.startswith("Notwithstanding") or "Notwithstanding" in t[:40]:
                arts = re.findall(r"Article (\d+[a-z]*)(?:\(\d+\))?(?:, point \([a-z]+\))?,? of (?:Directive|Regulation)", t)
                arts += re.findall(r"and Article (\d+[a-z]*) of that", t)
                m = re.search(r"apply (?:those|these|the) provisions from (\d{1,2} \w+ \d{4})", t)
                z = {"arts": sorted(set(arts)), "datum": iso(m.group(1))} if m else None
                if z and z not in uit["uitz"]: uit["uitz"].append(z)
                continue
            m = re.search(r"apply (?:those|these|the) measures(?: referred to in [^.]*?)? from (\d{1,2} \w+ \d{4})", t) or re.search(r"(?:It|This Regulation) shall apply from (\d{1,2} \w+ \d{4})", t)
            if m and not uit["datum"]:
                uit["datum"] = iso(m.group(1))
        if uit["datum"]:
            return uit
    return None

def wijzig(eenheden, pad, celex, doel, taal):
    """Past de wijzigingen van één besluit toe op de eenheden van één taal. Geeft het verslag."""
    s = BeautifulSoup(open(pad, encoding="utf-8"), "lxml")
    O.voetnoten(s)
    # voetnoottekst hoort niet bij de wettekst; in geciteerde tekst staat hij soms na een tabel, binnen de opdracht
    for v in s.find_all("p", class_="oj-note"):
        v.decompose()
    div, kop = wijzigingsartikel(s, doel, taal)
    if div is None:
        return {"totaal": 0, "toegepast": 0, "vangnet": [{"tekst": "wijzigingsartikel niet gevonden", "door": celex}], "koppen": []}
    bijlagen = [(O.bijlage_oj(b), [tekst(p) for p in b.find_all("p", class_="oj-doc-ti", recursive=False)]) for b in s.find_all("div", id=re.compile(r"^anx_"))]
    t = Toepasser(eenheden, celex, taal, bijlagen)
    for o in opdrachten(div, kop, taal):
        t.voer_uit(o, {}, f"{o['lab']} {o['tekst']}")
    return t.verslag
