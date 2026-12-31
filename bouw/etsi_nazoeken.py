#!/usr/bin/env python3
"""Zoekt titel en adres van normen na bij de organisatie zelf en houdt bouw/etsi_bekend.json bij (ook voor andere normen dan ETSI).

De pagina toont een titel of een link alleen als die in dat bestand staat. bouw_lezer.py roept vul_aan() aan nadat het teksten
heeft opgehaald: nummers en versies die nog ontbreken worden nagezocht. Wat een organisatie niet kent, staat er als null in en wordt dan
opnieuw geprobeerd (behalve bij ISO). Is een organisatie onbereikbaar, dan blijft er voor haar normen niets of het oude staan en gaat de
bouw door met een LET OP; de andere organisaties worden wel nagezocht. Het bestand is gesorteerd en heeft geen datum, dus zonder nieuwe
nummers verandert het niet.

{"EN 319 142-1": {"titel": titel van de nieuwste gepubliceerde versie, "url": map met alle versies,
                  "v": {"1.2.1": {"titel": titel van die versie, "url": PDF van die versie}}}}
Bij ISO is "url" een uitgave en zegt "jaar" welke.
Alleen nummer, titel en adres, nooit tekst uit een norm. Een adres komt er alleen in als de organisatie het echt geeft.
  ISO     de open gegevens van ISO (iso.org/open-data.html, licentie ODC-By 1.0): een bestand van 80 MB, dus alleen opgehaald voor een
          nummer of jaartal dat nog niet in etsi_bekend.json staat, ook niet als null. iso.org zelf laat geen scripts toe.
          Zonder jaartal: de nieuwste uitgave die niet is ingetrokken. Nooit een ander deel of een andere uitgave
  RFC, FIPS, ITU-T, OpenID   de pagina van dat ene document, als het nummer of de naam daar ook staat
  Agreed Cryptographic Mechanisms   alleen de pagina van ENISA waar alle versies staan, geen titel
  CEN en CENELEC, en een reeks (ISO/IEC 27000 series)   niet na te zoeken: geen titel en geen link

Gebruik: python3 bouw/etsi_nazoeken.py    zoekt na wat de laatst gebouwde leesversies noemen en nog ontbreekt
"""
import functools, glob, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "lezer"))
import etsi_normen
BEKEND = os.path.join(HIER, "etsi_bekend.json")
ZOEK = "https://www.etsi.org/custom/standardssearch/data.php"
WORTEL = "https://www.etsi.org/deliver/"
ISO = "https://isopublicstorageprod.blob.core.windows.net/opendata/_latest/iso_deliverables_metadata/json/iso_deliverables_metadata.jsonl"
ENISA = "https://certification.enisa.europa.eu/publications/eucc-guidelines-cryptography_en"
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
    """Antwoord van een organisatie, na een storing nog twee keer geprobeerd; None als het adres niet bestaat."""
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

def pagina(url, tekens="utf-8"):
    """De tekst van een pagina, of None als het adres niet bestaat."""
    a = open_(url)
    if not a:
        return None
    with a:
        return a.read().decode(tekens, "replace")

def netjes(t):
    return " ".join(html.unescape(t).split())

@functools.lru_cache(1)
def iso_uitgaven():
    """{(nummer, deel): [(jaar, titel, adres, ingetrokken)]} uit de open gegevens van ISO, alleen gepubliceerde uitgaven zonder aanvullingen."""
    a = open_(ISO)
    if not a:
        raise ValueError("bestand bestaat niet meer")
    uit, gelezen = {}, 0
    with a:
        for regel in a:
            gelezen += len(regel)
            r = json.loads(regel)
            m = re.fullmatch(r"(?:ISO|IEC)[A-Z/ ]* (\d+)(?:-(\d+))?:(\d{4})", r["reference"] or "")
            if m and not r["supplementType"] and r["publicationDate"]:
                uit.setdefault((m.group(1), m.group(2) or ""), []).append(
                    (m.group(3), netjes((r["title"] or {}).get("en") or "") or None, f"https://www.iso.org/standard/{int(r['id'])}.html", int(r["currentStage"]) >= 9500))
        if gelezen < int(a.headers.get("Content-Length") or 0):
            raise ValueError("bestand onvolledig")
    return uit

def zoek_iso(nummer, versies):
    er = iso_uitgaven().get(tuple((nummer.split(" ", 1)[1] + "-").split("-")[:2]), [])
    def rij(kan):
        return {"titel": kan[0][1], "url": kan[0][2]} if len(kan) == 1 else None
    geldig = [x for x in er if not x[3]]
    jaar = max((x[0] for x in geldig), default=None)
    nieuwste = rij([x for x in geldig if x[0] == jaar])
    return {**({**nieuwste, "jaar": jaar} if nieuwste else {"titel": None, "url": None}),
            "v": {v: rij([x for x in er if x[0] == v]) for v in versies}}

def zoek_rfc(nummer, versies):
    nr = nummer.split()[1]
    t = pagina(f"https://www.rfc-editor.org/rfc/rfc{nr}.json")
    r = json.loads(t) if t else {}
    return {"titel": netjes(r["title"]), "url": f"https://www.rfc-editor.org/info/rfc{nr}", "v": {}} if r.get("doc_id") == f"RFC{int(nr):04d}" and r.get("title") else None

def zoek_fips(nummer, versies):
    url = f"https://csrc.nist.gov/pubs/fips/{nummer.split()[1]}/final"
    t = pagina(url) or ""
    titel = re.search(r'<meta name="citation_title" content="([^"]+)"', t)
    if not titel or not re.search(rf"<title>\s*{re.escape(nummer)},", t):
        return None
    jaar = re.search(r'<meta name="citation_publication_date" content="(\d{4})', t)
    rij = {"titel": netjes(titel.group(1)), "url": url}
    return {**rij, "v": {v: rij if jaar and v == jaar.group(1) else None for v in versies}}

def zoek_itu(nummer, versies):
    nr = nummer.split()[1]
    url = f"https://www.itu.int/rec/T-REC-{nr}"
    m = re.search(rf"<title>\s*{re.escape(nr)}\s*:\s*([^<]+)</title>", pagina(url, "cp1252") or "")
    return {"titel": netjes(m.group(1)), "url": url, "v": {}} if m else None

def zoek_openid(naam, versies):
    """Elke versie heeft een eigen pagina, met de naam en de versie als titel."""
    uit = {"titel": None, "url": None, "v": {}}
    for v in versies:
        url = f"https://openid.net/specs/{naam.lower().replace(' for ', ' 4 ').replace(' ', '-')}-{v.replace('.', '_')}.html"
        m = re.search(r"<title>([^<]+)</title>", pagina(url) or "")
        uit["v"][v] = {"titel": netjes(m.group(1)), "url": url} if m and netjes(m.group(1)) == f"{naam} {v}" else None
    return uit

def zoek_acm(naam, versies):
    return {"titel": None, "url": ENISA, "v": {v: None for v in versies}} if f"ECCG {naam}" in (pagina(ENISA) or "") else None

# groep (etsi_normen.groep) -> (waar, zoeker, een norm die zeker bestaat). Kent de zoeker die niet, dan is het antwoord niet te vertrouwen
BRONNEN = {"etsi": ("etsi.org", zoek_na, "TS 119 472-2", []),
           "iso": ("ISO", zoek_iso, "ISO 17065", ["2012"]),
           "ietf": ("rfc-editor.org", zoek_rfc, "RFC 7519", []),
           "itu": ("itu.int", zoek_itu, "ITU-T Y.2617", []),
           "nist": ("csrc.nist.gov", zoek_fips, "FIPS 140-3", ["2019"]),
           "openid": ("openid.net", zoek_openid, "OpenID for Verifiable Credential Issuance", ["1.0"]),
           "acm": ("ENISA", zoek_acm, "Agreed Cryptographic Mechanisms", [])}

def bron(n):
    """De sleutel in BRONNEN, of None als deze norm niet is na te zoeken."""
    g = etsi_normen.groep(n)
    return None if n.endswith(" reeks") else "iso" if g == "codes" else g if g in BRONNEN else None

def ontbreekt(n, versies, bekend):
    """Wat van deze norm nog nooit is nagekeken: "" voor het nummer zelf, en versies."""
    if not bron(n):
        return []
    return [""] if n not in bekend else [v for v in sorted(versies) if v and v not in ((bekend[n] or {}).get("v") or {})]

def vul_aan(genoemd, pad=BEKEND, zoekers=None):
    """genoemd: {nummer: versies, "" telt niet}. Zoekt na wat nog niet (of als null) in het bestand staat. Wat er al staat blijft
    gelijk. zoekers: {groep: functie}, om te testen zonder netwerk. Geeft True als het bestand is veranderd."""
    bekend = lees(pad)
    nodig = {}
    for n, versies in genoemd.items():
        b, waar = bekend.get(n) or {}, bron(n)
        mist = sorted(v for v in versies if v and not ((b.get("v") or {}).get(v) or {}).get("url"))
        if waar == "iso":                  # wat ISO niet kent, niet elke week opnieuw: dat kost 80 MB
            if ontbreekt(n, versies, bekend):
                nodig.setdefault(waar, {})[n] = [v for v in mist if v not in (b.get("v") or {})]
        elif waar and (mist or not b):
            nodig.setdefault(waar, {})[n] = mist
    nieuw, gezocht, gevonden = dict(bekend), 0, 0
    for waar, nummers in nodig.items():
        plek, zoek, ijk, ijkversies = BRONNEN[waar]
        zoek = (zoekers or {}).get(waar, zoek)
        try:
            proef = zoek(ijk, ijkversies)
            if not proef or not all(proef["v"].get(v) for v in ijkversies):
                raise ValueError("onvolledig antwoord")
            with ThreadPoolExecutor(4) as p:
                er = dict(zip(nummers, p.map(lambda n: zoek(n, nummers[n]), nummers)))
        except Exception as e:
            print(f"LET OP: {plek} niet bereikbaar, {len(nummers)} {'ETSI-' if waar == 'etsi' else ''}norm(en) niet nagezocht ({type(e).__name__})")
            continue
        gezocht, gevonden = gezocht + len(nummers), gevonden + sum(bool(g and (g["url"] or any(g["v"].values()))) for g in er.values())
        for n, g in er.items():
            oud = bekend.get(n)
            if oud and g:
                nieuw[n] = {**oud, "v": {**oud["v"], **g["v"]}}
            elif not oud:
                nieuw[n] = g
    if nieuw == bekend:
        return False
    schrijf(nieuw, pad)
    print(f"etsi_bekend.json: {gezocht} norm(en) nagezocht, {gevonden} gevonden")
    return True

if __name__ == "__main__":
    alles = {}
    for p in sorted(glob.glob(os.path.join(HIER, "lezer-*.json"))):
        for n, v in etsi_normen.genoemd(lees(p)).items():
            alles.setdefault(n, set()).update(v)
    vul_aan(alles)
