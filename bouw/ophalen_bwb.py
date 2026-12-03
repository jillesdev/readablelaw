#!/usr/bin/env python3
"""Haalt Nederlandse regelingen op uit het Basiswettenbestand (BWB) van overheid.nl.

Gebruik: python3 ophalen_bwb.py CONFIG.json UITMAP
CONFIG: {"bron": "bwb", "regelingen": [{"bwb": "BWBR0021777", "kort": "Hrw"}, ...], ...}

Per regeling: het manifest van het BWB-archief, daarin de nieuwste toestand (_latestItem, ook als
die pas later in werking treedt), en de XML van die toestand. Schrijft UITMAP/<BWB>.xml en
UITMAP/register.json met per regeling het BWB-nummer, de toestand en de datum van inwerkingtreding.
Een toestand die er al is, wordt niet opnieuw opgehaald.
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eu_wetgeving as eu   # alleen voor _open: tot vier pogingen bij een time-out of serverfout

REPO = os.environ.get("BWB_REPO", "https://repository.officiele-overheidspublicaties.nl/bwb")   # BWB_REPO alleen voor tests
VANDAAG = datetime.date.today().strftime("%Y%m%d")

def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8")); uit = sys.argv[2]
    os.makedirs(uit, exist_ok=True)
    register = {"opgehaald": VANDAAG, "config": cfg, "bron": "bwb", "regelingen": []}
    for r in cfg["regelingen"]:
        bwb = r["bwb"]
        manifest = eu._open(f"{REPO}/{bwb}/manifest.xml").read().decode("utf-8")
        item = re.search(r'_latestItem="([^"]+)"', manifest).group(1)
        toestand = item.split("/")[0]                      # 2025-07-16_0
        pad = os.path.join(uit, f"{bwb}_{toestand}.xml")
        if not os.path.exists(pad):
            data = eu._open(f"{REPO}/{bwb}/{item}").read()
            open(pad, "wb").write(data)
            print(f"  {bwb} {toestand}: {len(data):,} bytes")
        else:
            print(f"  {bwb} {toestand}: al aanwezig")
        register["regelingen"].append({"bwb": bwb, "toestand": toestand, "geldt_vanaf": toestand[:10],
                                       "bestand": os.path.basename(pad)})
    json.dump(register, open(os.path.join(uit, "register.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{len(register['regelingen'])} regelingen uit het BWB, opgehaald op {VANDAAG}")

if __name__ == "__main__":
    main()
