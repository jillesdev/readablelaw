#!/usr/bin/env python3
"""Zoekt CELEX-nummers na bij het Publicatiebureau (Cellar) en houdt bouw/celex_bekend.json bij.

Een link naar EUR-Lex komt er alleen als het nummer in dat bestand als bestaand staat. bouw_lezer.py roept vul_aan() aan nadat het
teksten heeft opgehaald: de nummers die nog ontbreken worden nagezocht en daarna worden de links opnieuw bepaald. Een nummer dat niet
bestaat, staat er als null in. Is Cellar onbereikbaar, dan blijft het bestand gelijk en gaat de bouw door: geen link, wel een LET OP.
Het bestand is gesorteerd en heeft geen datum, dus zonder nieuwe nummers verandert het niet.

Gebruik: python3 bouw/celex_nazoeken.py    zoekt de nummers met null opnieuw na (bouw_alles.py --ophalen doet dat elke keer):
een handeling die er eerst niet was, kan er nu wel zijn.
"""
import json, os, re, time, urllib.parse, urllib.request

BEKEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "celex_bekend.json")
SPARQL = "http://publications.europa.eu/webapi/rdf/sparql"
IJK = "32016R0679"     # bestaat zeker: staat dit nummer niet in het antwoord, dan is het antwoord niet te vertrouwen

def lees(pad=BEKEND):
    if not os.path.exists(pad):
        return {}
    with open(pad, encoding="utf-8") as f:
        return json.load(f)

def schrijf(bekend, pad=BEKEND):
    with open(pad + ".nieuw", "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(f"{json.dumps(c)}: {json.dumps(bekend[c])}" for c in sorted(bekend)) + "\n}\n")
    os.replace(pad + ".nieuw", pad)

def vraag(nummers):
    """{CELEX: ELI-pad of ''} voor de nummers die bestaan; een vraag per 150 nummers. Er gaat geen naam of adres van de maker mee."""
    uit = {}
    for i in range(0, len(nummers), 150):
        q = ("PREFIX cdm:<http://publications.europa.eu/ontology/cdm#> PREFIX xsd:<http://www.w3.org/2001/XMLSchema#> SELECT ?c ?eli WHERE { VALUES ?c { "
             + " ".join(f'"{c}"^^xsd:string' for c in [IJK] + nummers[i:i + 150]) + " } ?w cdm:resource_legal_id_celex ?c . OPTIONAL { ?w cdm:resource_legal_eli ?eli } }")
        for poging in (1, 2):
            try:
                r = urllib.request.Request(SPARQL, urllib.parse.urlencode({"query": q}).encode(),
                                           {"Accept": "application/sparql-results+json", "User-Agent": "python-urllib"})
                with urllib.request.urlopen(r, timeout=30) as a:
                    rijen = json.load(a)["results"]["bindings"]
                if not any(x["c"]["value"] == IJK for x in rijen):
                    raise ValueError("onvolledig antwoord")
                break
            except Exception:
                if poging == 2:
                    raise
                time.sleep(5)
        for x in rijen:
            c = x["c"]["value"]
            m = re.search(r"/eli/([a-z_]+/\d{4}/\d+|treaty/\w+/\w+)", x.get("eli", {}).get("value", ""))
            if c in nummers:
                uit[c] = max(uit.get(c, ""), m.group(1) if m else "")   # meer dan een ELI: altijd dezelfde keuze
        time.sleep(0.5)
    return uit

def vul_aan(nummers, pad=BEKEND, vraag=vraag):
    """Zoek de nummers na die nog niet (of als null) in het bestand staan. Geeft True als het bestand is veranderd."""
    bekend = lees(pad)
    zoek = sorted(c for c in set(nummers) if bekend.get(c) is None)
    if not zoek:
        return False
    try:
        gevonden = vraag(zoek)
        # bestaat een nummer niet, dan noemt de wet misschien de verkeerde soort: test_links.py wil weten of een andere soort wel bestaat
        ander = {c[:5] + x + c[6:] for c in zoek if c not in gevonden and re.fullmatch(r"3\d{4}[RLD]\d{4}", c) for x in "RLD"}
        ander = sorted(c for c in ander if c not in bekend and c not in zoek)
        gevonden.update(vraag(ander) if ander else {})
    except Exception as e:
        print(f"LET OP: Cellar niet bereikbaar, {len(zoek)} CELEX-nummer(s) niet nagezocht ({type(e).__name__})")
        return False
    nieuw = {**bekend, **{c: gevonden.get(c) for c in zoek}, **{c: gevonden[c] for c in ander if c in gevonden}}
    if nieuw == bekend:
        return False
    schrijf(nieuw, pad)
    print(f"celex_bekend.json: {len(zoek)} nummer(s) nagezocht, {sum(c in gevonden for c in zoek)} gevonden")
    return True

if __name__ == "__main__":
    vul_aan([c for c, e in lees().items() if e is None])
