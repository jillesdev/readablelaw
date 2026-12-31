#!/usr/bin/env python3
"""Bouwt de leesversie van begin tot eind.

Gebruik: python3 bouw/bouw_alles.py [--ophalen] [DOEL.html]   (standaard site/eidas/index.html)
  --ophalen  eerst de teksten opnieuw ophalen bij de bron (enkele minuten). Zonder deze optie wordt
             alleen opgehaald wat nieuw is of waarvan de configuratie veranderde (ophalen_nodig.py).
Stappen: ophalen.py (optioneel), bouwen.py, naar_interface.py (verordening),
handelingen_naar_interface.py (uitvoeringshandelingen), zonder_etsi.py, interface/bouw_pagina.py,
celex_nazoeken.py (alleen met --ophalen: welke handelingen bestaan inmiddels), controle.py (stopt als er iets in staat dat niet online mag). Vooraf: test_omzetten.py (bekende lastige gevallen).
Na site.py: test_leesversies.py (controle van de gebouwde site) en test_tekst.py (tekst woord voor woord tegen de bron);
daarna test_browser.py (elke pagina in de browser), test_links.py (elke link tegen wat de zin zegt, en of er geen verdwijnen) en test_definities.py (elk woord met
een definitiepopup), test_uitvoeringshandelingen.py (elke uitvoeringshandeling bij een artikel tegen haar aanhef) en test_etsi.py (elke norm, van
ETSI en andere organisaties, tegen de bron). De workflow draait ze alle zeven, de browsertest, de linktest en de definitietest tegelijk in aparte taken; test_verdeling.py bewaakt dat daarbij elke pagina wordt getest.
Daarna elke leesversie uit site.json met "lezer": "algemeen" via lezer/bouw_lezer.py
(zie de README, "Twee soorten leesversies"). Leesversies die iets ophalen gaan eerst en na elkaar, want zij vullen celex_bekend.json en
etsi_bekend.json aan; de andere daarna naast elkaar (BOUWERS=1: ook na elkaar). Mislukt er een, dan stopt de bouw en noemt hij welke.
Met een DOEL wordt alleen eIDAS gebouwd.
"""
import json, os, subprocess, sys, shutil, threading
from concurrent.futures import ThreadPoolExecutor
from ophalen_nodig import nodig
HIER = os.path.dirname(os.path.abspath(__file__))
BOUWERS = int(os.environ.get("BOUWERS", 4))
def stap(*args):
    print("»", *args, flush=True)
    subprocess.run([sys.executable, *args], check=True, cwd=HIER)
def terugvallen(map_):
    """Cellar onbereikbaar: verder met de teksten van de vorige keer, als die er zijn (cache in de workflow)."""
    reg = os.path.join(map_, "register.json")
    if not os.path.exists(reg):
        raise
    import json as _j
    o = _j.load(open(reg)).get("opgehaald", "?")
    print(f"LET OP: Cellar niet bereikbaar. Gebouwd met de teksten die op {o} zijn opgehaald ({os.path.basename(map_)}).")

def mislukt(naam, code):
    sys.exit(f"FOUT: het bouwen van leesversie {naam} is mislukt (code {code}). De hele bouw stopt.")

def leesversies(namen, ophalen):
    """Bouwt de leesversies van de algemene lezer. Wat iets ophaalt eerst, na elkaar: dat schrijft in gedeelde bestanden, en de rest linkt
    naar de nieuwe teksten. Daarna de rest naast elkaar, elk in een eigen proces dat niets mag ophalen (--niet-ophalen)."""
    eerst = [n for n in namen if nodig(os.path.join(HIER, "wetten", f"{n}.json"), os.path.join(HIER, f"alle-{n}"), ophalen)]
    rest = [n for n in namen if n not in eerst]
    print(f"Leesversies: {len(eerst)} met ophalen, na elkaar{' (' + ', '.join(eerst) + ')' if eerst and rest else ''}; {len(rest)} zonder ophalen, {BOUWERS} naast elkaar", flush=True)
    for n in eerst:
        try:
            stap("lezer/bouw_lezer.py", n, *(["--ophalen"] if ophalen else []))
        except subprocess.CalledProcessError as e:
            mislukt(n, e.returncode)
    bezig, slot, stop = {}, threading.Lock(), threading.Event()
    def bouw(n):
        """Geeft (code, uitvoer), of None als een andere leesversie al is mislukt."""
        with slot:
            if stop.is_set():
                return None
            p = bezig[n] = subprocess.Popen([sys.executable, "lezer/bouw_lezer.py", n, "--niet-ophalen"], cwd=HIER, encoding="utf-8",
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        uit = p.communicate()[0]
        with slot:
            del bezig[n]
            if stop.is_set():
                return None
            if p.returncode:
                stop.set()
                for ander in bezig.values():
                    ander.terminate()
        return p.returncode, uit
    # de uitvoer per leesversie in een blok, in de volgorde van site.json; de mislukte als laatste
    fout = None
    with ThreadPoolExecutor(BOUWERS) as pool:
        for n, r in zip(rest, pool.map(bouw, rest)):
            if r and r[0]:
                fout = n, r
            elif r:
                print(f"» lezer/bouw_lezer.py {n}\n{r[1]}", end="", flush=True)
    if fout:
        print(f"» lezer/bouw_lezer.py {fout[0]}\n{fout[1][1]}", end="", flush=True)
        mislukt(fout[0], fout[1][0])

def main():
    os.environ["PYTHONUNBUFFERED"] = "1"   # de regels in het verslag in de volgorde waarin ze zijn geschreven
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    doel = os.path.abspath(args[0]) if args else os.path.join(os.path.dirname(HIER), "site", "eidas", "index.html")
    os.makedirs(os.path.dirname(doel), exist_ok=True)
    stap("test_omzetten.py")   # eerder opgeloste fouten in de omzetting mogen niet terugkomen
    blokken = os.path.join(HIER, "blokken")
    shutil.rmtree(blokken, ignore_errors=True)
    if nodig(os.path.join(HIER, "eidas.json"), os.path.join(HIER, "alle"), "--ophalen" in sys.argv):
        try:
            stap("ophalen.py", "eidas.json", "alle")
        except subprocess.CalledProcessError:
            terugvallen(os.path.join(HIER, "alle"))
    stap("bouwen.py", "alle", "gegevens")
    stap("naar_interface.py", "gegevens/reg-2014-910.json", "interface/data", "duiding", "blokken")
    stap("handelingen_naar_interface.py", "alle", "gegevens", "interface/data", "blokken")
    stap("zonder_etsi.py", "interface/data", "blokken")
    stap("interface/bouw_pagina.py", doel, "blokken")
    stap("controle.py", doel)
    if args:
        return
    if "--ophalen" in sys.argv:
        stap("celex_nazoeken.py")   # nummers die eerder niet bestonden; nieuwe nummers zoekt bouw_lezer.py na
    site = json.load(open(os.path.join(os.path.dirname(HIER), "site.json"), encoding="utf-8"))
    leesversies([l.get("bouw", l["map"]) for l in site["leesversies"] if l.get("lezer") == "algemeen"], "--ophalen" in sys.argv)
if __name__ == "__main__":
    main()
