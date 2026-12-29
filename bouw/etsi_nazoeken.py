#!/usr/bin/env python3
"""Zoekt titel en adres van ETSI-normen na op etsi.org en houdt bouw/etsi_bekend.json bij.

De pagina toont een titel of een link alleen als die in dat bestand staat. bouw_lezer.py roept vul_aan() aan nadat het teksten
heeft opgehaald: nummers en versies die nog ontbreken worden nagezocht. Wat etsi.org niet kent, staat er als null in en wordt dan
opnieuw geprobeerd. Is etsi.org onbereikbaar, dan blijft het bestand gelijk en gaat de bouw door met een LET OP. Het bestand is
gesorteerd en heeft geen datum, dus zonder nieuwe nummers verandert het niet.

{"EN 319 142-1": {"titel": titel van de nieuwste gepubliceerde versie, "url": map met alle versies,
                  "v": {"1.2.1": {"titel": titel van die versie, "url": PDF van die versie}}}}
Alleen nummer, titel en adres, nooit tekst uit een norm. Een adres komt er alleen in als etsi.org het echt geeft.

Gebruik: python3 bouw/etsi_nazoeken.py    zoekt na wat de laatst gebouwde leesversies noemen en nog ontbreekt
"""
import glob, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
BEKEND = os.path.join(HIER, "etsi_bekend.json")
ZOEK = "https://www.etsi.org/custom/standardssearch/data.php"
WORTEL = "https://www.etsi.org/deliver/"
IJK = "TS 119 472-2"      # bestaat zeker: geeft etsi.org dit nummer niet, dan is het antwoord niet te vertrouwen
NAAM = re.compile(r"ETSI ([A-Z]+ \d{3} \d{3}(?:-\d+)*) V(\d+\.\d+\.\d+) \(\d{4}-\d\d\)")

def lees(pad=BEKEND):
    if not os.path.exists(pad):
        return {}
    with open(pad, encoding="utf-8") as f:
        return json.load(f)

def schrijf(bekend, pad=BEKEND):
    with open(pad + ".nieuw", "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(f"{json.dumps(n)}: {json.dumps(bekend[n], ensure_ascii=False, sort_keys=True)}" for n in sorted(bekend)) + "\n}\n")
    os.replace(pad + ".nieuw", pad)

def open_(url, **koppen):
    """Antwoord van etsi.org, na een storing nog twee keer geprobeerd; None als het adres niet bestaat."""
    for poging in (1, 2, 3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib", **koppen}), timeout=30)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            fout = e
        except OSError as e:
            fout = e
        time.sleep(3 * poging)
    raise fout

def bestaat(url):
    """Geeft etsi.org dit adres echt? Van een PDF alleen de eerste bytes."""
    a = open_(url, Range="bytes=0-7")
    if not a:
        return False
    with a:
        return a.status in (200, 206) and (not url.endswith(".pdf") or a.read(5) == b"%PDF-")

def zoek(nummer):
    """{versie: (titel, pad, bestand)} van de gepubliceerde versies van precies dit nummer."""
    uit, blad, gezien = {}, 1, 0
    while True:
        vraag = {"format": "json", "page": blad, "search": nummer.split(" ", 1)[1], "title": 0, "etsiNumber": 1, "content": 0, "version": 1,
                 "onApproval": 0, "published": 1, "withdrawn": 1, "historical": 1, "isCurrent": 1, "superseded": 1, "startDate": "1988-01-15",
                 "endDate": "2099-12-31", "harmonized": 0, "keyword": "", "TB": "", "stdType": "", "frequency": "", "mandate": "", "collection": "", "sort": 1}
        a = open_(ZOEK + "?" + urllib.parse.urlencode(vraag, quote_via=urllib.parse.quote))
        if not a:
            raise ValueError("zoekadres bestaat niet meer")
        with a:
            rijen = json.load(a)
        for r in rijen:
            m = NAAM.fullmatch(" ".join(r["ETSI_DELIVERABLE"].split()))
            if m and m.group(1) == nummer:
                uit[m.group(2)] = (" ".join(html.unescape(r["TITLE"] or "").split()), r["EDSpathname"] or "", r["EDSPDFfilename"] or "")
        gezien, blad = gezien + len(rijen), blad + 1
        if not rijen or gezien >= int(rijen[0]["total_count"]):
            return uit

def zoek_na(nummer, versies):
    """De regel voor etsi_bekend.json, of None als etsi.org dit nummer niet kent."""
    er = zoek(nummer)
    if not er:
        return None
    nieuwste = max(er, key=lambda v: [int(x) for x in v.split(".")])
    map_ = WORTEL + er[nieuwste][1].rstrip("/").rsplit("/", 1)[0] + "/"
    uit = {"titel": er[nieuwste][0] or None, "url": map_ if er[nieuwste][1] and bestaat(map_) else None, "v": {}}
    for v in versies:
        if v not in er:
            uit["v"][v] = None
            continue
        titel, pad, bestand = er[v]
        url = WORTEL + pad + bestand
        uit["v"][v] = {"titel": titel or None, "url": url if pad and bestand and bestaat(url) else None}
    return uit

def vul_aan(genoemd, pad=BEKEND, zoek_na=zoek_na):
    """genoemd: {nummer: versies, "" telt niet}. Zoekt na wat nog niet (of als null) in het bestand staat. Wat er al staat blijft
    gelijk. Geeft True als het bestand is veranderd."""
    bekend = lees(pad)
    nodig = {}
    for n, versies in genoemd.items():
        b = bekend.get(n) or {}
        mist = sorted(v for v in versies if v and not ((b.get("v") or {}).get(v) or {}).get("url"))
        if mist or not b:
            nodig[n] = mist
    if not nodig:
        return False
    try:
        if not zoek_na(IJK, []):
            raise ValueError("onvolledig antwoord")
        with ThreadPoolExecutor(4) as p:
            gevonden = dict(zip(nodig, p.map(lambda n: zoek_na(n, nodig[n]), nodig)))
    except Exception as e:
        print(f"LET OP: etsi.org niet bereikbaar, {len(nodig)} ETSI-norm(en) niet nagezocht ({type(e).__name__})")
        return False
    nieuw = dict(bekend)
    for n, g in gevonden.items():
        oud = bekend.get(n)
        if oud and g:
            nieuw[n] = {**oud, "v": {**oud["v"], **g["v"]}}
        elif not oud:
            nieuw[n] = g
    if nieuw == bekend:
        return False
    schrijf(nieuw, pad)
    print(f"etsi_bekend.json: {len(nodig)} ETSI-norm(en) nagezocht, {sum(bool(g) for g in gevonden.values())} gevonden")
    return True

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HIER, "lezer"))
    import etsi_normen
    alles = {}
    for p in sorted(glob.glob(os.path.join(HIER, "lezer-*.json"))):
        for n, v in etsi_normen.genoemd(lees(p)).items():
            alles.setdefault(n, set()).update(v)
    vul_aan(alles)
