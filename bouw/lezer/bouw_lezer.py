#!/usr/bin/env python3
"""Bouwt een leesversie met de algemene lezer, van ophalen tot controle.

Gebruik: python3 bouw/lezer/bouw_lezer.py NAAM [--ophalen | --niet-ophalen]
  NAAM       de leesversie zoals in site.json (map) en bouw/wetten/NAAM.json, bijvoorbeeld aml
  --ophalen  eerst de teksten opnieuw ophalen bij Cellar
  --niet-ophalen  stoppen als er iets opgehaald zou moeten worden (bouw_alles.py, voor leesversies die naast elkaar worden gebouwd)

Stappen: ophalen.py (optioneel) naar bouw/alle-NAAM/, bouwen.py naar bouw/gegevens-NAAM/,
naar_lezer.py, de links (lezer_links.py; na het ophalen vult celex_nazoeken.py onbekende CELEX-nummers aan), de gedefinieerde begrippen (lezer_definities.py), titel en adres van normen (etsi_nazoeken.py, bij elke openbare wet: "thema" in site.json), de pagina samenstellen uit template.html, lezer.css en lezer.js, en controle.py.
Schrijft site/<map>/index.html. Zie de README, "Twee soorten leesversies".
"""
import html, json, os, re, subprocess, sys
from collections import Counter

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "gedeeld"))
import etsi_normen, gedeeld, lezer_definities, lezer_links
BOUW = os.path.dirname(HIER)
HOOFD = os.path.dirname(BOUW)

def stap(script, *args):
    print("»", os.path.basename(script), " ".join(os.path.relpath(a, HOOFD) if os.path.isabs(a) else a for a in args))
    subprocess.run([sys.executable, script, *args], check=True, cwd=BOUW)

def lees(p):
    return open(p, encoding="utf-8").read()

def sleutel(celex, kort):
    """Zelfde tabbladsleutel als naar_lezer.py: korte naam of jaar-nummer, in kleine letters."""
    import re
    jaar, nr = re.match(r"\d(\d{4})[A-Z](\d{4})", celex).groups()
    return (kort.get(celex) or f"{jaar}/{int(nr)}").lower().replace("/", "-").replace(" ", "-")

def andere_leesversies(site, huidig):
    """CELEX -> adres van die wet elders op de site, met een patroon voor artikelen ({n}) en de artikelen die er staan.
    Een openbare leesversie linkt niet naar de werkset (die is alleen via een link bereikbaar). Staat een wet in
    beide onderdelen (eIDAS), dan wint de versie uit het eigen onderdeel: die komt als laatste in de lijst."""
    uit = {}
    eigen = gedeeld.onderdeel(huidig)
    volgorde = sorted(site["leesversies"], key=lambda l: gedeeld.onderdeel(l) == eigen)
    for l in volgorde:
        if l["map"] == huidig["map"]:
            continue
        if eigen == "digitaal" and gedeeld.onderdeel(l) == "werkset":
            continue
        basis = f"../{l['map']}/"
        if l.get("lezer") == "algemeen":
            cfg = json.load(open(os.path.join(BOUW, "wetten", f"{l.get('bouw', l['map'])}.json"), encoding="utf-8"))
            if cfg.get("bron") == "bwb":
                continue   # Nederlandse wetgeving: EU-teksten verwijzen er niet met een CELEX-nummer naar
            art = artikelen(f"alle-{l.get('bouw', l['map'])}")
            for c in [cfg["hoofdtekst"]] + cfg.get("ook", []):
                s = sleutel(c, cfg.get("kort", {}))
                uit[c] = {"basis": f"{basis}#{s}", "art": f"{basis}#{s}/art-{{n}}", "artikelen": art.get(c, set())}
        elif l["map"] == "eidas":
            # alleen de verordening zelf: de naam van een handeling linkt naar die handeling, niet naar de wet die zij wijzigt
            cfg = json.load(open(os.path.join(BOUW, "eidas.json"), encoding="utf-8"))
            uit[cfg["hoofdtekst"]] = {"basis": basis, "art": f"{basis}#art-{{n}}", "artikelen": artikelen("alle").get(cfg["hoofdtekst"], set())}
    return uit

def artikelen(map_):
    """CELEX -> de artikelnummers in de opgehaalde teksten van een andere leesversie. Ontbreken die teksten nog (eerste keer
    ophalen), dan gaat een link daar naar de wet zelf."""
    reg = os.path.join(BOUW, map_, "register.json")
    if not os.path.exists(reg):
        return {}
    r = json.load(open(reg, encoding="utf-8"))
    return {x["celex"]: lezer_links.artikelen_in(os.path.join(BOUW, (x.get("bestanden") or {}).get("eng") or "-")) for x in [r["hoofdtekst"]] + r["handelingen"]}

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    naam = args[0]
    site = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    lv = next((l for l in site["leesversies"] if l.get("bouw") == naam or l["map"] == naam), None)
    if not lv:
        sys.exit(f"Fout: {naam} staat niet in site.json")
    cfg = os.path.join(BOUW, "wetten", f"{naam}.json")
    alle = os.path.join(BOUW, f"alle-{naam}")
    gegevens = os.path.join(BOUW, f"gegevens-{naam}")
    blok = os.path.join(BOUW, f"lezer-{naam}.json")
    sys.path.insert(0, BOUW)
    from ophalen_nodig import nodig
    import celex_nazoeken, etsi_nazoeken
    bwb = json.load(open(cfg, encoding="utf-8")).get("bron") == "bwb"
    ophaler = os.path.join(BOUW, "ophalen_bwb.py" if bwb else "ophalen.py")
    bronnaam = "overheid.nl (BWB)" if bwb else "Cellar"
    opgehaald = False
    if nodig(cfg, alle, "--ophalen" in sys.argv):
        if "--niet-ophalen" in sys.argv:
            sys.exit(f"Fout: de teksten van {naam} moeten eerst worden opgehaald. Dat kan niet naast andere leesversies.")
        try:
            stap(ophaler, cfg, alle)
            opgehaald = True
        except subprocess.CalledProcessError:
            reg = os.path.join(alle, "register.json")
            if not os.path.exists(reg):
                raise
            o = json.load(open(reg)).get("opgehaald", "?")
            print(f"LET OP: {bronnaam} niet bereikbaar. Gebouwd met de teksten die op {o} zijn opgehaald (alle-{naam}).")
    toel = os.path.join(BOUW, f"toelichtingen-{naam}.json")
    if bwb:
        stap(os.path.join(HIER, "naar_lezer_bwb.py"), cfg, alle, blok)
        if json.load(open(cfg, encoding="utf-8")).get("toelichtingen"):
            stap(os.path.join(HIER, "toelichtingen.py"), cfg, alle, toel, *(["--online"] if opgehaald else []))
    else:
        stap(os.path.join(BOUW, "bouwen.py"), alle, gegevens, "--eigen", "--afbeeldingen")
        stap(os.path.join(HIER, "naar_lezer.py"), cfg, alle, gegevens, blok, *(["--normen"] if lv.get("thema") else []))

    # links in de tekst, ook naar wetten die in een andere leesversie op deze site staan (links.py)
    w = json.loads(lees(blok))
    if not bwb:
        andere = andere_leesversies(site, lv)
        n, tegen, adressen = lezer_links.zet_links(w, andere)
        # nieuwe teksten noemen soms een handeling die nog niet in celex_bekend.json staat: nazoeken en de links opnieuw bepalen
        if opgehaald and adressen.mist and celex_nazoeken.vul_aan(adressen.mist):
            w = json.loads(lees(blok))
            n, tegen, adressen = lezer_links.zet_links(w, andere)
        print(f"Links: {n}" + (f"; {tegen} keer geen link omdat Engels en Nederlands elkaar tegenspreken" if tegen else ""))
        for m in adressen.melding():
            print(m)
    n = lezer_definities.zet_definities(w)
    print("Begrippen gemarkeerd: " + ", ".join(f"{x} {t.upper()}" for t, x in n.items() if x))
    # normen: titel en adres van de organisatie zelf (etsi_bekend.json); nieuwe nummers alleen na het ophalen nazoeken
    genoemd = etsi_normen.genoemd(w)
    if genoemd:
        if opgehaald:
            etsi_nazoeken.vul_aan(genoemd)
        bekend = etsi_nazoeken.lees()
        w["normen"] = etsi_normen.adressen(w, bekend)
        per = Counter(x["g"] for x in w["normen"].values())
        print(f"Normen: {len(genoemd)} nummers in {sum('normen' in h for h in w['handelingen'])} handelingen (" + ", ".join(f"{g} {per[g]}" for g in etsi_normen.GROEPEN if per[g]) + ")")
        mist = [f"{n} {v}".strip() for n, x in w["normen"].items() for v in etsi_nazoeken.ontbreekt(n, x["v"], bekend)]
        if mist:
            print(f"LET OP: geen titel en link bij {len(mist)} norm(en) die nog niet zijn nagekeken (bouw met --ophalen): {', '.join(mist[:8])}")
    # toelichtingen: per artikel het aantal in de pagina, de tekst in een los bestand dat pas bij een klik laadt
    if os.path.exists(toel) and json.load(open(cfg, encoding="utf-8")).get("toelichtingen"):
        per = json.load(open(toel, encoding="utf-8"))["per"]
        for h in w["handelingen"]:
            for u in h["eenheden"]:
                n = len(per.get(h["id"], {}).get(u["id"], []))
                if n:
                    u["tl"] = n
        w["toel"] = "toelichtingen.json"
    json.dump(w, open(blok, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    data = lees(blok)
    if "</script" in data.lower():
        sys.exit("Fout: het gegevensblok bevat '</script'.")
    taal = "nl" if w.get("talen") == ["nl"] else "en"
    pagina = lees(os.path.join(HIER, "template.html"))
    vervang = {
        "/*@STYLE@*/": gedeeld.opmaak(lees(os.path.join(HIER, "lezer.css"))),
        "/*@APP@*/": gedeeld.script(lees(os.path.join(HIER, "lezer.js"))),
        "/*@SITE@*/": gedeeld.site(lv["map"]),
        "/*@DATA@*/": data,
        "@TITEL@": html.escape(w["titel"].get(taal) or lv["titel"]),
        "@WET@": html.escape(w["titel"].get(taal) or lv["titel"]),
        "@KLEUR@": html.escape(lv.get("kleur", "blauw")),
        "@DESC@": html.escape(lv.get("en", "")),
    }
    for k, v in vervang.items():
        if k not in pagina:
            sys.exit(f"Fout: plaatshouder {k} ontbreekt in template.html")
        pagina = pagina.replace(k, v, 1)
    doel = os.path.join(HOOFD, "site", lv["map"], "index.html")
    os.makedirs(os.path.dirname(doel), exist_ok=True)
    open(doel, "w", encoding="utf-8").write(pagina)
    # afbeeldingen: alleen die de pagina noemt, naar site/<map>/img/
    import shutil
    img = os.path.join(os.path.dirname(doel), "img")
    shutil.rmtree(img, ignore_errors=True)
    namen = sorted(set(re.findall("\ue010([0-9a-f]{16}\\.(?:jpg|png|gif))(?:@\\d+)?\ue011", data)))
    if namen:
        os.makedirs(img)
        for n in namen:
            shutil.copy(os.path.join(gegevens, "img", n), img)
    if w.get("toel"):
        import shutil
        shutil.copy(toel, os.path.join(os.path.dirname(doel), w["toel"]))
    print(f"Gebouwd: {os.path.relpath(doel, HOOFD)} ({len(pagina.encode('utf-8')):,} bytes)")
    controle = [os.path.join(BOUW, "controle.py")] + (["--wettekst"] if lv.get("wettekst") else []) + [doel]
    subprocess.run([sys.executable, *controle], check=True)

if __name__ == "__main__":
    main()
