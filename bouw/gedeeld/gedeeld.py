"""Gedeelde onderdelen voor de eIDAS-pagina en de algemene lezer.

opmaak(eigen)   gedeeld.css vóór de eigen opmaak van de pagina
script(eigen)   gedeeld.js vóór het eigen script van de pagina
site(hier)      gegevensblok #rl-site: de leesversies van het eigen onderdeel voor het wisselmenu, en het overzicht om naar terug te gaan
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

def onderdeel(l):
    """Het onderdeel van een leesversie: "digitaal" (openbaar, op de startpagina) of "werkset" (alleen via een link)."""
    return l.get("onderdeel", "digitaal")

def site(hier):
    s = json.loads(_lees(os.path.join(HOOFD, "site.json")))
    eigen = next((onderdeel(l) for l in s["leesversies"] if l["map"] == hier), "digitaal")
    lijst = [{"map": l["map"], "titel": l["titel"], "titel_nl": l.get("titel_nl", l["titel"]), "label": l.get("label", "EU"),
              "kleur": l.get("kleur", "blauw"), "hier": l["map"] == hier} for l in s["leesversies"] if onderdeel(l) == eigen]
    # terug naar het overzicht van het eigen onderdeel: de startpagina of de werkset
    ws = s.get("werkset", {})
    alle = ({"href": f"../{ws.get('map', 'werkset')}/", "en": ws.get("knop", {}).get("en", "Work set"), "nl": ws.get("knop", {}).get("nl", "Werkset")}
            if eigen == "werkset" else {"href": "../", "en": "All legislation", "nl": "Alle wetgeving"})
    blok = json.dumps({"leesversies": lijst, "alle": alle}, ensure_ascii=False, separators=(",", ":"))
    if "</script" in blok.lower():
        raise SystemExit("Fout: site.json bevat '</script'.")
    return blok
