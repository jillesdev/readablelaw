#!/usr/bin/env python3
"""Laatste controle op een gebouwde pagina, voordat die online gaat.

Gebruik: python3 controle.py PAGINA.html [...]
Stopt met een fout (exitcode 1) als een pagina iets bevat dat niet online mag:
tekst uit ETSI-normen, verwijzingen naar een werkgever of eigen werkmappen, of een
onvervangen plaatshouder. Pas de lijst VERBODEN aan als er iets bij moet.
"""
import re, sys

VERBODEN = [
    (r"©\s*ETSI|ETSI,?\s+all rights reserved", "tekst uit een ETSI-norm"),
    (r"\bKVK\b|\bKvK\b|Kamer van Koophandel|Chamber of Commerce", "werkgever"),
    (r"Handelsregister|Business Register Act", "werkgever"),
    (r"\bSJZ\b|Innovatielab|Raad van Bestuur", "werkgever"),
    (r"/Users/|Wallets/|Naslag/|Dossierstukken", "pad naar een eigen map"),
    (r"/\*@", "plaatshouder"),
]

def controleer(pad):
    t = open(pad, encoding="utf-8").read()
    fouten = []
    for pat, wat in VERBODEN:
        for m in re.finditer(pat, t):
            fouten.append(f"{pad}: {wat}: …{t[max(0, m.start() - 60):m.end() + 60]!r}…")
            break
    return fouten

if __name__ == "__main__":
    fouten = [f for p in sys.argv[1:] for f in controleer(p)]
    for f in fouten:
        print("FOUT", f)
    if fouten:
        sys.exit(1)
    print(f"Controle in orde: {', '.join(sys.argv[1:])}")
