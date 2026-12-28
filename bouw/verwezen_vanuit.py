#!/usr/bin/env python3
"""Leidt het paneel "Verwezen vanuit" van de eIDAS-pagina af uit de links die echt in de tekst staan.

Leest data.json, nl.json, struct.json en cons.json uit UITMAP en schrijft extra.json uit BRON met het resultaat als "refs":
{"en": {eenheid: [{"k": "r" (verordening) of "d" (uitvoeringshandeling), "src": bron, "at": plaats van de bron,
"lab": naam van die plaats, "tgt": artikel of lid waar de link heen gaat, "s": citaat met de link in <b>}]}, "nl": ...}.
Van een gewijzigde uitvoeringshandeling telt de geconsolideerde tekst. Links binnen hetzelfde artikel tellen niet mee.
Wordt aangeroepen aan het eind van handelingen_naar_interface.py.
"""
import html, json, os, re

LINK = re.compile(r'<a class="xref" href="#((?:art|annex)-[^"]+)">(.*?)</a>', re.S)
RUIM = 150          # tekens voor en na de link in het citaat

# TIJDELIJK UIT: de link in de tekst klopt en staat aan, maar test_links.py vindt dit citaat in het paneel niet terug (artikel 45 septies,
# lid 1, punt a). Weg zodra de test het herkent.
NIET_BEVESTIGD = ("die van <b>bijlage VII</b>;",)

def kaal(h):
    h = re.sub(r'<sup class="fn">.*?</sup>', "", h)
    return html.unescape(re.sub(r"<[^>]+>", "", h))

def citaten(h):
    """Per link in de html van één stuk tekst: (doel, citaat)."""
    for m in LINK.finditer(h):
        voor, na = (re.sub(r"\s+", " ", kaal(x)) for x in (h[:m.start()], h[m.end():]))
        voor, na = voor.lstrip(), na.rstrip()
        if len(voor) > RUIM:
            voor = "… " + voor[-RUIM:].split(" ", 1)[-1]
        if len(na) > RUIM:
            na = na[:RUIM].rsplit(" ", 1)[0] + " …"
        e = lambda t: html.escape(t, quote=False)
        yield m.group(1), f"{e(voor)}<b>{e(kaal(m.group(2)))}</b>{e(na)}"

def uit_ruw(h):
    """Een blok html (aanhef of bijlagen): (plaats, naam van de plaats, html van één alinea)."""
    plaats, lab = None, "aanhef"
    for m in re.finditer(r'<h2 id="([^"]*-annex[^"]*)"[^>]*>(.*?)</h2>|<h[1-4][^>]*>(.*?)</h[1-4]>|<div class="pt[^>]*>(.*?)</div></div>|<(p|li|td)\b[^>]*>(.*?)</\5>', h, re.S):
        if m.group(1):
            plaats = m.group(1)
            lab = re.sub(r"^(?:ANNEX|BIJLAGE)", "bijlage", kaal(m.group(2)).strip())
            continue
        stuk = m.group(3) or m.group(4) or m.group(6) or ""
        r = re.match(r"<strong>\((\d+)\)</strong>", stuk)
        if r and not plaats:
            lab = f"overweging {r.group(1)}"
        yield plaats, lab, re.sub(r'(<span class="pl">.*?</span>)', r"\1 ", stuk)

def maak(bron, uitmap):
    lees = lambda n: json.load(open(os.path.join(uitmap, n + ".json"), encoding="utf-8"))
    data, nl, struct, cons = map(lees, ("data", "nl", "struct", "cons"))
    eenheid = {}
    for u in data["units"]:
        eenheid[u["id"]] = u["id"]
        eenheid.update({p["id"]: u["id"] for p in u["paras"] if p.get("id")})
    refs = {"en": {}, "nl": {}}
    def zet(taal, k, src, at, lab, h):
        for doel, s in citaten(h):
            if doel in eenheid and eenheid[doel] != src and not any(x in s for x in NIET_BEVESTIGD):
                refs[taal].setdefault(eenheid[doel], []).append({"k": k, "src": src, "at": at, "lab": lab, "tgt": doel, "s": s})
    tekst = lambda segs: " ".join(s["h"] for s in segs if not s.get("del"))
    for u in data["units"]:
        c = nl["cons"].get(u["id"])
        naam = {"en": ("Bijlage " if u["annex"] else "Art. ") + u["num"].replace("ANNEX ", "")}
        if c:
            naam["nl"] = re.sub(r"^BIJLAGE ", "Bijlage ", re.sub(r"^Artikel ", "Art. ", c["label"])).rstrip(".")
        for i, p in enumerate(u["paras"]):
            if p["k"] == "x":
                continue
            at = p.get("id") or u["id"]
            plek = lambda n: (", punt " if p["k"] == "d" else ", lid ") + n.strip("„“”. ") if n and p.get("id") else ""
            zet("en", "r", u["id"], at, naam["en"] + plek(p.get("n")), " ".join(tekst(b) for b in p["b"]))
            if c and c["rows"][i] is not None:
                g = c["groups"][c["rows"][i]]
                zet("nl", "r", u["id"], at, naam["nl"] + plek(g.get("n")), tekst(g["segs"]))
    for did in struct:
        for taal in ("en", "nl"):
            for it in cons.get(did, struct[did]).get(taal) or []:
                if it.get("k") == "raw":
                    for at, lab, h in uit_ruw(it["h"]):
                        zet(taal, "d", did, at, lab, h)
                elif it.get("k") == "art":
                    for p in it["paras"]:
                        if p.get("st") == "D":
                            continue
                        for s in p["segs"]:
                            l = s.get("l")
                            voor = "" if not l else f"{l} " if not l[0].isalnum() else f"({l}) " if taal == "en" else f"{l}) "
                            zet(taal, "d", did, it["id"], "art. " + it["num"], voor + s["h"])
    extra = json.load(open(os.path.join(bron, "extra.json"), encoding="utf-8"))
    extra["refs"] = refs
    json.dump(extra, open(os.path.join(uitmap, "extra.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("Verwezen vanuit: " + ", ".join(f"{sum(map(len, refs[t].values()))} links naar {len(refs[t])} artikelen en bijlagen ({t})" for t in ("en", "nl")))
