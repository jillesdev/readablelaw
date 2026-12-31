#!/usr/bin/env python3
"""Welke pagina's test_browser.py controleert, en hoe ze over de taken van de workflow zijn verdeeld (--deel K/N).

De lijst komt uit site.json: een nieuwe wet zit er vanzelf in. De verdeling gaat op duur: de langste pagina eerst, telkens naar het deel dat
tot dan het minste werk heeft. Dezelfde lijst geeft altijd dezelfde verdeling. test_verdeling.py bewaakt dat elke pagina in precies een deel
zit en dat de workflow alle delen draait.
"""
import json, os

HOOFD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELEN = 4          # zoveel taken browser-1, browser-2, ... in .github/workflows/bijwerken.yml
# seconden per pagina in de workflow (29 december 2026; de wetten met normen lokaal gemeten op 31 december 2026), alleen voor een eerlijke verdeling. Klopt een getal niet meer, dan duurt een deel
# langer; er valt niets weg. Een pagina die hier niet staat, telt voor NIEUW seconden. Hoe lang elk deel duurt, staat in het bouwverslag.
DUUR = {"eidas-regulation": 160, "eecc": 30, "cybersecurity-act": 28, "dora": 24, "gdpr": 22, "eidas": 20, "ai": 19, "company-law": 19, "eudpr": 19, "dsa": 17,
        "single-digital-gateway": 16, "ehds": 14, "aml": 14, "nis2": 14, "cra": 13, "law-enforcement-directive": 11, "dma": 11, "political-advertising": 10,
        "data-act": 9, "dga": 9, "open-data": 9, "cyber-solidarity-act": 9, "interoperable-europe": 9, "chips-act": 8, "accessibility-act": 8, "emfa": 8,
        "roaming": 8, "gigabit": 8, "platform-work": 8, "digital-content": 8, "free-flow": 7, "handelsregister": 7, "start": 2, "begrippen": 2, "verbanden": 1, "werkset": 1}
NIEUW = 15

def config():
    with open(os.path.join(HOOFD, "site.json"), encoding="utf-8") as f:
        return json.load(f)

def paginas(cfg=None):
    """[(naam, pad)] van elke pagina op de site, in de volgorde waarin een gewone test ze controleert."""
    cfg = cfg or config()
    werkset = [cfg["werkset"].get("map", "werkset")] if "werkset" in cfg else []
    return [("start", "")] + [(m, m + "/") for m in ["begrippen", "verbanden"] + werkset + [l["map"] for l in cfg["leesversies"]]]

def delen(n=DELEN, cfg=None):
    """De pagina's in n delen: lijst van lijsten met namen."""
    uit, som = [[] for _ in range(n)], [0] * n
    for naam in sorted((p[0] for p in paginas(cfg)), key=lambda x: (-DUUR.get(x, NIEUW), x)):
        i = som.index(min(som))
        uit[i].append(naam)
        som[i] += DUUR.get(naam, NIEUW)
    return uit

if __name__ == "__main__":
    for i, d in enumerate(delen(), 1):
        print(f"deel {i}/{DELEN}, ongeveer {sum(DUUR.get(x, NIEUW) for x in d)} s: {' '.join(d)}")
