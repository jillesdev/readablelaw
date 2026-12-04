"""Ophalen bij de officiële bekendmakingen (SRU van repository.overheid.nl), met cache op schijf.

Documenten veranderen niet meer na publicatie, dus wat in de cache staat wordt nooit opnieuw opgehaald.
Met ONLINE = False (een bouw zonder ophalen) wordt alleen de cache gebruikt."""
import urllib.request, urllib.parse, re, os, time, json

SRU = os.environ.get('SRU_URL', 'https://repository.overheid.nl/sru')   # SRU_URL alleen voor tests
ONLINE = True

def _get(url, pogingen=4):
    for i in range(pogingen):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'readablelaw-bouw'}), timeout=60) as r:
                return r.read()
        except Exception as e:
            if i == pogingen - 1: raise
            time.sleep(2 * (i + 1))

def sru(query, max_records=100):
    """Records als lijst dicts: id, titel, ondernummer, datum, xml-url."""
    uit, start = [], 1
    while True:
        url = SRU + '?' + urllib.parse.urlencode({'query': query, 'maximumRecords': max_records, 'startRecord': start})
        s = _get(url).decode('utf-8')
        for rec in re.findall(r'<sru:record>(.*?)</sru:record>', s, re.S):
            g = lambda t: (re.search(rf'<{t}[^>]*>(.*?)</{t}>', rec, re.S) or [None, None])[1]
            x = re.search(r'<gzd:itemUrl manifestation="xml">([^<]*)<', rec)
            uit.append({'id': g('dcterms:identifier'), 'titel': g('dcterms:title') or '', 'ondernummer': g('overheidwetgeving:ondernummer'),
                        'datum': g('dcterms:available') or g('dcterms:date'), 'xml': x.group(1) if x else None})
        n = int((re.search(r'<sru:numberOfRecords>(\d+)<', s) or [0, 0])[1])
        start += max_records
        if start > n: break
    return uit

def meta(pub_id, cache):
    """Gegevens van een publicatie uit de SRU (titel, datum), met cache."""
    pad = os.path.join(cache, pub_id + '.meta.json')
    if os.path.exists(pad): return json.load(open(pad))
    if not ONLINE: return {}
    recs = [r for r in sru(f'dt.identifier={pub_id}', 10) if r['id'] == pub_id]   # de SRU geeft ook verbeterbladen (…-n1)
    m = recs[0] if recs else {}
    os.makedirs(cache, exist_ok=True); json.dump(m, open(pad, 'w'))
    return m

def document(pub_id, cache):
    """XML van een publicatie (kst-…, stb-…, stcrt-…), uit de cache of opgehaald."""
    pad = os.path.join(cache, pub_id + '.xml')
    if os.path.exists(pad) and os.path.getsize(pad) > 0:
        return open(pad, encoding='utf-8').read()
    if not ONLINE: return None
    recs = [r for r in sru(f'dt.identifier={pub_id}', 10) if r['id'] == pub_id]
    if not recs or not recs[0]['xml']: return None
    s = _get(recs[0]['xml']).decode('utf-8')
    os.makedirs(cache, exist_ok=True); open(pad, 'w', encoding='utf-8').write(s)
    return s

def mvt_van_dossier(dos, cache):
    """Id van de memorie van toelichting in een dossier (laagste ondernummer met die titel), met cache."""
    pad = os.path.join(cache, 'dossiers.json')
    reg = json.load(open(pad)) if os.path.exists(pad) else {}
    if dos in reg: return reg[dos]
    if not ONLINE: return None
    recs = sru(f'w.dossiernummer=={dos} and w.publicatienaam==Kamerstuk')
    kand = [r for r in recs if re.search(r'memorie van toelichting\s*$', r['titel'], re.I) and r['id'] and r['id'].startswith(f'kst-{dos}-')]
    kand.sort(key=lambda r: int(re.sub(r'\D', '', r['ondernummer'] or '999') or 999))
    reg[dos] = kand[0]['id'] if kand else None
    os.makedirs(cache, exist_ok=True); json.dump(reg, open(pad, 'w'), indent=1, sort_keys=True)
    return reg[dos]
