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
een definitiepopup), test_uitvoeringshandelingen.py (elke uitvoeringshandeling bij een artikel tegen haar aanhef) en test_etsi.py (elke ETSI-norm tegen de
bron). De workflow draait ze alle zeven.
Daarna elke leesversie uit site.json met "lezer": "algemeen" via lezer/bouw_lezer.py
(zie de README, "Twee soorten leesversies"). Met een DOEL wordt alleen eIDAS gebouwd.
"""
import json, os, subprocess, sys, shutil
from ophalen_nodig import nodig
HIER = os.path.dirname(os.path.abspath(__file__))
def stap(*args):
    print("»", " ".join(args[1:]))
    subprocess.run([sys.executable, *args], check=True, cwd=HIER)
def terugvallen(map_):
    """Cellar onbereikbaar: verder met de teksten van de vorige keer, als die er zijn (cache in de workflow)."""
    reg = os.path.join(map_, "register.json")
    if not os.path.exists(reg):
        raise
    import json as _j
    o = _j.load(open(reg)).get("opgehaald", "?")
    print(f"LET OP: Cellar niet bereikbaar. Gebouwd met de teksten die op {o} zijn opgehaald ({os.path.basename(map_)}).")

def main():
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
    for l in site["leesversies"]:
        if l.get("lezer") == "algemeen":
            stap("lezer/bouw_lezer.py", l.get("bouw", l["map"]), *(["--ophalen"] if "--ophalen" in sys.argv else []))
if __name__ == "__main__":
    main()
