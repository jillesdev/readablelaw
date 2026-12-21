#!/usr/bin/env python3
"""Haalt de verordening en alle bindende handelingen op die erop gebaseerd zijn.

Gebruik: python3 ophalen.py CONFIG.json UITMAP
CONFIG: {"basis": ["32014R0910", "32024R1183"], "hoofdtekst": "32014R0910", "talen": ["eng", "nld"]}
Wijzigingen die nog niet in de nieuwste consolidatie zitten, staan in 'ontbreekt' (op datum); hun teksten
worden ook opgehaald ('wijzigers'), zodat bouwen.py ze zelf kan verwerken (eigen consolidatie).
Optioneel "ook": ["32024L1640"]: nog meer hoofdteksten die als handeling meegaan, ook als ze niet op de
basis zijn gebaseerd (bij de AML-wetgeving staat AMLD6 naast de AMLR). Ze krijgen "hoofd": true in het register.

Werkwijze:
1. Vraagt Cellar welke bindende handelingen (verordening, richtlijn, besluit) de basis als
   rechtsgrondslag hebben. Correcties van één taalversie vallen af.
2. Kiest per handeling de tekst: de nieuwste officiële geconsolideerde versie, ook als die
   pas later ingaat (dan staat de datum in 'geldt_vanaf'), anders de tekst uit het Publicatieblad.
3. Schrijft UITMAP/register.json met per handeling: celex, datum, geldig, gekozen tekst,
   geldt_vanaf, en de wijzigingen die nog niet in de gekozen tekst zitten.
"""
import json, os, re, sys, datetime, urllib.parse, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eu_wetgeving as eu

VANDAAG = datetime.date.today().strftime("%Y%m%d")

def lijst(basis):
    waarden = ",".join(f'"{b}"' for b in basis)
    q = f"""SELECT DISTINCT ?celex ?date ?force ?titel WHERE {{
      ?basis cdm:resource_legal_id_celex ?b . FILTER(STR(?b) IN ({waarden}))
      ?act cdm:resource_legal_based_on_resource_legal ?basis ; cdm:resource_legal_id_celex ?celex .
      FILTER(REGEX(STR(?celex), "^3[0-9]{{4}}[RDL][0-9]{{4}}$"))
      OPTIONAL {{ ?act cdm:work_date_document ?date }}
      OPTIONAL {{ ?act cdm:resource_legal_in-force ?force }}
      OPTIONAL {{ ?exp cdm:expression_belongs_to_work ?act ; cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ; cdm:expression_title ?titel }}
    }} ORDER BY ?date"""
    uit, gezien = [], set()
    for x in eu.sparql(q, timeout=180):   # zware vraag: Cellar heeft er soms ruim anderhalve minuut voor nodig
        titel = x.get("titel", "")
        if x["celex"] in gezien:
            continue
        gezien.add(x["celex"])
        if re.search(r"correcting the \w+ language version", titel):
            continue
        uit.append({"celex": x["celex"], "datum": x.get("date", ""),
                    "geldig": x.get("force") == "1", "titel": titel})
    return uit

def metadata(celexen):
    """Datum, geldigheid en Engelse titel van handelingen die met naam in de configuratie staan ("ook")."""
    if not celexen:
        return []
    waarden = " ".join(f'"{c}"^^<http://www.w3.org/2001/XMLSchema#string>' for c in celexen)
    q = f"""SELECT DISTINCT ?celex ?date ?force ?titel WHERE {{ VALUES ?celex {{ {waarden} }}
      ?act cdm:resource_legal_id_celex ?celex .
      OPTIONAL {{ ?act cdm:work_date_document ?date }}
      OPTIONAL {{ ?act cdm:resource_legal_in-force ?force }}
      OPTIONAL {{ ?exp cdm:expression_belongs_to_work ?act ; cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ; cdm:expression_title ?titel }}
    }}"""
    uit = {}
    for x in eu.sparql(q):
        uit.setdefault(x["celex"], {"celex": x["celex"], "datum": x.get("date", ""), "geldig": x.get("force") == "1",
                                    "titel": x.get("titel", ""), "hoofd": True})
    return [uit.get(c, {"celex": c, "datum": "", "geldig": True, "titel": "", "hoofd": True}) for c in celexen]

def consolidaties(celexen):
    """Officiële geconsolideerde versies per handeling, via de koppeling in Cellar."""
    waarden = " ".join(f'"{c}"^^<http://www.w3.org/2001/XMLSchema#string>' for c in celexen)
    q = f"""SELECT ?b ?id WHERE {{ VALUES ?b {{ {waarden} }}
      ?act cdm:resource_legal_id_celex ?b .
      ?c cdm:act_consolidated_based_on_resource_legal ?act ; cdm:resource_legal_id_celex ?id . }}"""
    per = {}
    for x in eu.sparql(q):
        per.setdefault(x["b"], []).append(x["id"])
    return {k: sorted(set(v)) for k, v in per.items()}

def wijzigingen(celex):
    """Handelingen die deze handeling wijzigen, met datum."""
    q = f"""SELECT DISTINCT ?w ?d WHERE {{
      ?doel cdm:resource_legal_id_celex "{celex}"^^<http://www.w3.org/2001/XMLSchema#string> .
      ?m cdm:resource_legal_amends_resource_legal ?doel ; cdm:resource_legal_id_celex ?w .
      OPTIONAL {{ ?m cdm:work_date_document ?d }} }}"""
    try:
        return sorted((x["w"], x.get("d", "")) for x in eu.sparql(q))
    except Exception:
        return None

def kies(celex, cons):
    """Altijd de nieuwste versie, ook als die pas later ingaat. De datum gaat mee als 'geldt vanaf'."""
    if not cons:
        return celex, None
    nieuwste = cons[-1]
    d = nieuwste.split("-")[1]
    return nieuwste, (f"{d[:4]}-{d[4:6]}-{d[6:]}" if d > VANDAAG else None)

def haal_een(celex, talen, uit):
    paden = {}
    for taal in talen:
        pad = os.path.join(uit, f"{celex}_{taal}.xhtml")
        if not os.path.exists(pad):
            eu.haal(celex, [taal], None, uit)
        paden[taal] = pad if os.path.exists(pad) else None
    return paden

def main():
    cfg = json.load(open(sys.argv[1])); uit = sys.argv[2]
    os.makedirs(uit, exist_ok=True)
    talen = cfg.get("talen", ["eng", "nld"])
    hand = lijst(cfg["basis"])
    ook = [c for c in cfg.get("ook", []) if c != cfg["hoofdtekst"] and c not in {h["celex"] for h in hand}]
    hand = metadata(ook) + hand
    alle = [cfg["hoofdtekst"]] + [h["celex"] for h in hand]
    cons = consolidaties(alle)
    register = {"opgehaald": VANDAAG, "config": cfg, "hoofdtekst": None, "handelingen": []}
    taken = []
    for c in alle:
        gekozen, vanaf = kies(c, cons.get(c, []))
        rec = {"celex": c, "tekst": gekozen, "geldt_vanaf": vanaf, "consolidaties": cons.get(c, [])}
        if c == cfg["hoofdtekst"]:
            register["hoofdtekst"] = rec
        else:
            rec.update(next(h for h in hand if h["celex"] == c))
            register["handelingen"].append(rec)
        taken.append(gekozen)
        if gekozen != c:
            taken.append(c)  # de oorspronkelijke tekst, nodig om wijzigingen af te leiden
    # de basishandelingen zelf (Publicatieblad), voor de overwegingen
    for b in cfg["basis"]:
        if b not in taken:
            taken.append(b)
    # wijzigingsbesluiten waarvan de lezer de overwegingen toont (wijzigingsoverwegingen, naar_lezer.py): alleen de tekst
    # uit het Publicatieblad, zonder hun uitvoeringshandelingen (dan zouden ze in basis staan)
    for c in cfg.get("wijzigingsoverwegingen", []):
        if c not in taken:
            taken.append(c)
    with cf.ThreadPoolExecutor(6) as ex:
        res = dict(zip(taken, ex.map(lambda t: haal_een(t, talen, uit), taken)))
    register["basis"] = {b: res.get(b) for b in cfg["basis"]}
    # geconsolideerde versie zonder inhoud: terug naar de tekst uit het Publicatieblad
    for rec in [register["hoofdtekst"]] + register["handelingen"]:
        if "-" in rec["tekst"] and not all((res.get(rec["tekst"]) or {}).values()):
            rec["melding"] = f"{rec['tekst']} staat in de metadata maar heeft geen tekst; Publicatieblad gebruikt"
            rec["tekst"] = rec["celex"]; rec["geldt_vanaf"] = None
            res[rec["celex"]] = haal_een(rec["celex"], talen, uit)
    # wijzigingen die nog niet in de gekozen consolidatie zitten
    for rec in [register["hoofdtekst"]] + register["handelingen"]:
        rec["bestanden"] = res.get(rec["tekst"])
        if rec["tekst"] != rec["celex"]:
            rec["origineel"] = res.get(rec["celex"])
        w = wijzigingen(rec["celex"])
        stand = rec["tekst"].split("-")[1] if "-" in rec["tekst"] else "00000000"
        rec["ontbreekt"] = [x for x, d in sorted(w or [], key=lambda xd: (xd[1], xd[0])) if d.replace("-", "") > stand] if w is not None else None
        # de teksten van die wijzigingsbesluiten, voor de eigen consolidatie (wijzigen.py)
        if rec["ontbreekt"] and "-" in rec["tekst"]:
            datums = dict(w)
            rec["wijzigers"] = [{"celex": x, "datum": datums.get(x, ""), "bestanden": haal_een(x, talen, uit)} for x in rec["ontbreekt"]]
    json.dump(register, open(os.path.join(uit, "register.json"), "w"), ensure_ascii=False, indent=1)
    n_cons = sum(1 for r in register["handelingen"] if "-" in r["tekst"])
    print(f"{len(register['handelingen'])} handelingen, {n_cons} uit een officiële consolidatie, "
          f"{sum(1 for r in register['handelingen'] if r['geldt_vanaf'])} met een tekst die later ingaat")
    for r in register["handelingen"]:
        if r["geldt_vanaf"]:
            print(f"  {r['celex']}: {r['tekst']} geldt vanaf {r['geldt_vanaf']}")
    for r in [register["hoofdtekst"]] + register["handelingen"]:
        if r.get("ontbreekt"):
            print(f"  {r['celex']}: wijzigingen nog niet in {r['tekst']}: {', '.join(r['ontbreekt'])}")
        if r.get("melding"):
            print(f"  {r['celex']}: {r['melding']}")
        if not all((r.get("bestanden") or {}).values()):
            print(f"  {r['celex']}: niet alle talen opgehaald")

if __name__ == "__main__":
    main()
