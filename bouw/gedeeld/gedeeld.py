"""Gedeelde onderdelen voor de eIDAS-pagina en de algemene lezer.

opmaak(eigen)   gedeeld.css vóór de eigen opmaak van de pagina
script(eigen)   gedeeld.js vóór het eigen script van de pagina
site(hier)      gegevensblok #rl-site: de leesversies voor het wisselmenu, uit site.json
"""
import json, os
HIER = os.path.dirname(os.path.abspath(__file__))
HOOFD = os.path.dirname(os.path.dirname(HIER))

def _lees(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()

def opmaak(eigen):
    return _lees(os.path.join(HIER, "gedeeld.css")) + "\n" + eigen

def script(eigen):
    return _lees(os.path.join(HIER, "gedeeld.js")) + "\n" + eigen

def site(hier):
    s = json.loads(_lees(os.path.join(HOOFD, "site.json")))
    lijst = [{"map": l["map"], "titel": l["titel"], "titel_nl": l.get("titel_nl", l["titel"]), "label": l.get("label", "EU"),
              "kleur": l.get("kleur", "blauw"), "hier": l["map"] == hier} for l in s["leesversies"]]
    blok = json.dumps({"leesversies": lijst}, ensure_ascii=False, separators=(",", ":"))
    if "</script" in blok.lower():
        raise SystemExit("Fout: site.json bevat '</script'.")
    return blok
