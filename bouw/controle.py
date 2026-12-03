#!/usr/bin/env python3
"""Laatste controle op een gebouwde pagina, voordat die online gaat.

Gebruik: python3 controle.py [--wettekst] PAGINA.html [...]
Stopt met een fout (exitcode 1) als een pagina iets bevat dat niet online mag:
tekst uit ETSI-normen, verwijzingen naar een werkgever of eigen werkmappen, of een
onvervangen plaatshouder. Pas de lijst VERBODEN aan als er iets bij moet.

--wettekst  voor een leesversie van wetgeving waarin de werkgever zelf wordt genoemd (de
            Handelsregisterwet noemt de Kamer van Koophandel). Op zo'n pagina slaat de controle
            alleen de woorden over de werkgever over; de andere regels blijven gelden. Controleer
            de eigen tekst van die leesversie (sjabloon, opschriften, duiding) dan apart, zonder
            --wettekst, zodat daar geen spoor naar de werkgever in kan sluipen.
"""
import re, sys

VERBODEN = [
    (r"©\s*ETSI|ETSI,?\s+all rights reserved", "tekst uit een ETSI-norm"),
    (r"\bKVK\b|\bKvK\b|Kamer van Koophandel|Chamber of Commerce", "werkgever"),
    # "Handelsregister" staat sinds 3 december 2026 niet meer in deze lijst: de site heeft een
    # leesversie van de handelsregisterwetgeving, dus die naam is geen spoor naar de werkgever.
    (r"\bSJZ\b|Innovatielab|Raad van Bestuur", "werkgever"),
    (r"/Users/|Wallets/|Naslag/|Dossierstukken", "pad naar een eigen map"),
    (r"/\*@", "plaatshouder"),
]

def controleer(pad, wettekst=False):
    t = open(pad, encoding="utf-8").read()
    fouten = []
    for pat, wat in VERBODEN:
        if wettekst and wat == "werkgever":
            continue
        for m in re.finditer(pat, t):
            fouten.append(f"{pad}: {wat}: …{t[max(0, m.start() - 60):m.end() + 60]!r}…")
            break
    return fouten

if __name__ == "__main__":
    wettekst = "--wettekst" in sys.argv
    paden = [a for a in sys.argv[1:] if not a.startswith("--")]
    fouten = [f for p in paden for f in controleer(p, wettekst)]
    for f in fouten:
        print("FOUT", f)
    if fouten:
        sys.exit(1)
    print(f"Controle in orde{' (wettekst: werkgever toegestaan)' if wettekst else ''}: {', '.join(paden)}")
