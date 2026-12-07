#!/usr/bin/env python3
"""Bouwt de leesversie (één html-bestand) uit de interface en de gegevensblokken.

Gebruik: python3 bouw_pagina.py DOEL.html [GEGEVENSMAP]
Zonder GEGEVENSMAP worden de blokken uit interface/data gebruikt. Met GEGEVENSMAP worden de
blokken die daar staan (bijvoorbeeld data.json en nl.json uit naar_interface.py) eroverheen gelegd.
"""
import sys, json, os
HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "gedeeld"))
import gedeeld

def lees(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()

def bouw(extra=None):
    html = lees(os.path.join(HIER, "template.html"))
    # De lettertypen staan niet in de pagina maar in site/fonts/ (gemaakt door bouw/site.py).
    html = html.replace("/*@STYLE@*/", gedeeld.opmaak(lees(os.path.join(HIER, "style.css"))), 1)
    html = html.replace("/*@APP@*/", gedeeld.script(lees(os.path.join(HIER, "tocnav.js")) + "\n" + lees(os.path.join(HIER, "app.js"))), 1)
    html = html.replace("/*@SITE@*/", gedeeld.site("eidas"), 1)
    for naam in lees(os.path.join(HIER, "data", "volgorde.txt")).split():
        pad = os.path.join(extra, f"{naam}.json") if extra and os.path.exists(os.path.join(extra, f"{naam}.json")) else os.path.join(HIER, "data", f"{naam}.json")
        blok = lees(pad)
        json.loads(blok)
        if "</script" in blok.lower():
            sys.exit(f"Fout: {pad} bevat '</script'.")
        html = html.replace(f"/*@DATA:{naam}@*/", blok, 1)
    if "/*@" in html:
        sys.exit("Fout: er staat nog een plaatshouder in het resultaat.")
    return html

if __name__ == "__main__":
    html = bouw(sys.argv[2] if len(sys.argv) > 2 else None)
    with open(sys.argv[1], "w", encoding="utf-8", newline="") as f:
        f.write(html)
    print(f"Gebouwd: {sys.argv[1]} ({len(html.encode('utf-8')):,} bytes)")
