#!/usr/bin/env python3
"""Bouwt de leesversie van begin tot eind.

Gebruik: python3 bouw/bouw_alles.py [--ophalen] [DOEL.html]   (standaard site/eidas/index.html)
  --ophalen  eerst de teksten opnieuw ophalen bij Cellar (enkele minuten)
Stappen: ophalen.py (optioneel), bouwen.py, naar_interface.py (verordening),
handelingen_naar_interface.py (uitvoeringshandelingen), zonder_etsi.py, interface/bouw_pagina.py,
controle.py (stopt als er iets in staat dat niet online mag).
Daarna elke leesversie uit site.json met "lezer": "algemeen" via lezer/bouw_lezer.py
(zie de README, "Twee soorten leesversies"). Met een DOEL wordt alleen eIDAS gebouwd.
"""
import json, os, subprocess, sys, shutil
HIER = os.path.dirname(os.path.abspath(__file__))
def stap(*args):
    print("»", " ".join(args[1:]))
    subprocess.run([sys.executable, *args], check=True, cwd=HIER)
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    doel = os.path.abspath(args[0]) if args else os.path.join(os.path.dirname(HIER), "site", "eidas", "index.html")
    os.makedirs(os.path.dirname(doel), exist_ok=True)
    blokken = os.path.join(HIER, "blokken")
    shutil.rmtree(blokken, ignore_errors=True)
    if "--ophalen" in sys.argv:
        stap("ophalen.py", "eidas.json", "alle")
    stap("bouwen.py", "alle", "gegevens")
    stap("naar_interface.py", "gegevens/reg-2014-910.json", "interface/data", "duiding", "blokken")
    stap("handelingen_naar_interface.py", "alle", "gegevens", "interface/data", "blokken")
    stap("zonder_etsi.py", "interface/data", "blokken")
    stap("interface/bouw_pagina.py", doel, "blokken")
    stap("controle.py", doel)
    if args:
        return
    site = json.load(open(os.path.join(os.path.dirname(HIER), "site.json"), encoding="utf-8"))
    for l in site["leesversies"]:
        if l.get("lezer") == "algemeen":
            stap("lezer/bouw_lezer.py", l.get("bouw", l["map"]), *(["--ophalen"] if "--ophalen" in sys.argv else []))
if __name__ == "__main__":
    main()
