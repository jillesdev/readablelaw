#!/usr/bin/env python3
"""EU-wetgeving ophalen uit Cellar (Publicatiebureau, publications.europa.eu).

Alleen standaardbibliotheek. Werkt alleen als publications.europa.eu bereikbaar is.

  python3 eu_wetgeving.py info CELEX
      Titel (NL/EN), datum, geconsolideerde versies, wijzigingen en rectificaties.
      Meldt welke wijzigingen nog niet in de nieuwste geconsolideerde versie zitten.

  python3 eu_wetgeving.py haal CELEX [--taal nld,eng] [--cons laatste|JJJJMMDD] [--uit MAP]
      Haalt de tekst op als XHTML (valt terug op PDF als er geen HTML is). Zonder --cons de tekst uit het Publicatieblad.
      Met --cons de geconsolideerde versie (geen rechtskracht, leeshulp).
      Documenten die uit meerdere delen bestaan (zoals Commissievoorstellen met
      bijlage) worden per deel opgeslagen.

CELEX-voorbeelden: 32024R1183 (verordening), 32017L1132 (richtlijn),
32024R2977 (uitvoeringsverordening), 52025PC0838 (Commissievoorstel),
32024R1183R(01) (rectificatie), 02017L1132-20220812 (geconsolideerde versie).
"""
import sys, json, re, os, argparse, datetime, html
import urllib.request, urllib.parse, urllib.error

BASE = 'https://publications.europa.eu/resource/celex/'
SPARQL = 'https://publications.europa.eu/webapi/rdf/sparql'
CDM = 'PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>\n'
XSD = '^^<http://www.w3.org/2001/XMLSchema#string>'
LANG = 'http://publications.europa.eu/resource/authority/language/'
TIMEOUT = 90


class NietBereikbaar(Exception):
    pass


POGINGEN = 4   # Cellar is soms traag of geeft een tijdelijke fout: tot vier keer proberen, met oplopende pauze


def _wacht(poging, url, reden):
    import time
    pauze = 10 * poging
    print(f'  Cellar: {reden} bij {url[:90]}… opnieuw over {pauze} s (poging {poging + 1} van {POGINGEN})', file=sys.stderr)
    time.sleep(pauze)


def _open(url, headers=None, poging=1, timeout=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        return urllib.request.urlopen(req, timeout=timeout or TIMEOUT)
    except urllib.error.HTTPError as e:
        if e.code == 300:          # meerdere delen: lijst met items
            return e
        if e.code >= 500 and poging < POGINGEN:   # Cellar geeft af en toe een tijdelijke 500
            _wacht(poging, url, f'fout {e.code}')
            return _open(url, headers, poging + 1, timeout)
        raise
    except (TimeoutError, ConnectionError) as e:
        if poging < POGINGEN:
            _wacht(poging, url, 'geen antwoord op tijd')
            return _open(url, headers, poging + 1, timeout)
        raise NietBereikbaar(f'{url}: geen antwoord na {POGINGEN} pogingen ({e})')
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, ConnectionError)) and poging < POGINGEN:
            _wacht(poging, url, 'geen antwoord op tijd')
            return _open(url, headers, poging + 1, timeout)
        raise NietBereikbaar(f'{url}: {e.reason}. Staat publications.europa.eu op de allowlist?')


def sparql(q, timeout=None):
    """timeout: seconden per poging; standaard TIMEOUT. Zware vragen mogen langer duren."""
    url = SPARQL + '?' + urllib.parse.urlencode({'query': CDM + q})
    for poging in range(1, POGINGEN + 1):
        try:
            r = _open(url, {'Accept': 'application/sparql-results+json'}, timeout=timeout)
            return [{k: v['value'] for k, v in b.items()} for b in json.load(r)['results']['bindings']]
        except (TimeoutError, ConnectionError) as e:   # time-out tijdens het lezen van het antwoord
            if poging == POGINGEN:
                raise NietBereikbaar(f'SPARQL: geen antwoord na {POGINGEN} pogingen ({e})')
            _wacht(poging, url, 'antwoord niet op tijd binnen')


def lit(celex):
    return '"' + celex + '"' + XSD


def titels(celexen):
    if not celexen:
        return {}
    vals = ' '.join(lit(c) for c in celexen)
    rows = sparql(f'''SELECT ?id ?lang ?t ?d WHERE {{
      VALUES ?id {{ {vals} }}
      ?w cdm:resource_legal_id_celex ?id .
      OPTIONAL {{ ?w cdm:work_date_document ?d }}
      OPTIONAL {{ ?e cdm:expression_belongs_to_work ?w ; cdm:expression_title ?t ; cdm:expression_uses_language ?lang .
                 FILTER(?lang IN (<{LANG}NLD>, <{LANG}ENG>)) }} }}''')
    out = {}
    for r in rows:
        o = out.setdefault(r['id'], {'datum': r.get('d', '')[:10]})
        if 'lang' in r:
            o[r['lang'][-3:].lower()] = r['t']
    return out


def info(celex):
    basis = re.sub(r'^0(\d{4}[A-Z]+\d+)-\d{8}$', r'3\1', celex)
    cons = [r['id'] for r in sparql(f'''SELECT DISTINCT ?id WHERE {{ ?c cdm:resource_legal_id_celex ?id .
        FILTER(STRSTARTS(STR(?id), "0{basis[1:]}-")) }} ORDER BY DESC(?id)''')]
    wijz = [r['id'] for r in sparql(f'''SELECT DISTINCT ?id WHERE {{ ?w cdm:resource_legal_id_celex {lit(basis)} .
        ?a cdm:resource_legal_amends_resource_legal ?w ; cdm:resource_legal_id_celex ?id . }}''')]
    rect = [r['id'] for r in sparql(f'''SELECT DISTINCT ?id WHERE {{ ?c cdm:resource_legal_id_celex ?id .
        FILTER(STRSTARTS(STR(?id), "{basis}R(")) }} ORDER BY ?id''')]
    t = titels([basis] + wijz)
    b = t.get(basis, {})
    laatste = cons[0].rsplit('-', 1)[1] if cons else None
    ld = f'{laatste[:4]}-{laatste[4:6]}-{laatste[6:]}' if laatste else None
    res = {'celex': basis, 'datum': b.get('datum'), 'nl': b.get('nld'), 'en': b.get('eng'),
           'geconsolideerd': cons, 'nieuwste_consolidatie': ld,
           'wijzigingen': sorted(({'celex': w, 'datum': t.get(w, {}).get('datum'), 'nl': t.get(w, {}).get('nld'),
                                   'en': t.get(w, {}).get('eng'),
                                   'na_consolidatie': bool(ld and (t.get(w, {}).get('datum') or '') > ld)}
                                  for w in wijz), key=lambda x: x['datum'] or ''),
           'rectificaties': rect}
    return res


def print_info(r):
    print(f"{r['celex']}  ({r['datum']})")
    print(f"  NL: {r['nl']}\n  EN: {r['en']}")
    print(f"  Geconsolideerde versies: {', '.join(r['geconsolideerd']) or 'geen'}")
    if r['wijzigingen']:
        print('  Wijzigende handelingen (datum van de handeling):')
        for w in r['wijzigingen']:
            vlag = '  << NIET in nieuwste consolidatie' if w['na_consolidatie'] else ''
            print(f"    {w['celex']}  {w['datum']}  {(w['nl'] or w['en'] or '')[:110]}{vlag}")
    if r['rectificaties']:
        print(f"  Rectificaties: {', '.join(r['rectificaties'])}")
    print('  Let op: "na consolidatie" vergelijkt datums. Een handeling die kort voor de consolidatiedatum is'
          ' vastgesteld maar later in werking treedt, kan ook nog ontbreken. Controleer dat bij twijfel.')


def haal(celex, talen, cons, uit):
    if cons:
        basis = re.sub(r'^3', '0', celex)
        if cons == 'laatste':
            r = info(celex)
            if not r['geconsolideerd']:
                raise SystemExit(f'Geen geconsolideerde versie gevonden voor {celex}.')
            celex = r['geconsolideerd'][0]
        else:
            celex = f'{basis}-{cons}'
    os.makedirs(uit, exist_ok=True)
    stamp = datetime.date.today().isoformat()
    geschreven = []
    for taal in talen:
        url = BASE + urllib.parse.quote(celex, safe='')
        r = None
        for acc in ('application/xhtml+xml', 'text/html'):
            try:
                r = _open(url, {'Accept': acc, 'Accept-Language': taal})
                break
            except urllib.error.HTTPError as e:
                if e.code not in (404, 406):
                    raise
        naam = celex.replace('(', '').replace(')', '')
        if r is None:
            try:
                r = _open(url, {'Accept': 'application/pdf', 'Accept-Language': taal})
                if getattr(r, 'code', 200) != 300:
                    data = r.read(); f = os.path.join(uit, f'{naam}_{taal}.pdf')
                    open(f, 'wb').write(data); geschreven.append((f, len(data), 'alleen PDF beschikbaar'))
                    continue
            except urllib.error.HTTPError as e:
                if e.code not in (404, 406):
                    raise
                print(f'  {celex} {taal}: niet beschikbaar in deze taal')
                continue
        if getattr(r, 'code', 200) == 300:
            lijst = r.read().decode('utf-8', 'replace')
            items = re.findall(r'<a href="([^"]+/DOC_\d+)">.*?<li title="stream_name">([^<]+)</li>', lijst, re.S)
            for i, (href, sn) in enumerate(items, 1):
                data = _open(href.replace('http://', 'https://')).read()
                f = os.path.join(uit, f'{naam}_{taal}_deel{i}.html')
                open(f, 'wb').write(data)
                geschreven.append((f, len(data), sn))
        else:
            data = r.read()
            f = os.path.join(uit, f'{naam}_{taal}.xhtml')
            open(f, 'wb').write(data)
            geschreven.append((f, len(data), ''))
    for f, n, sn in geschreven:
        print(f'  {f}  ({n:,} bytes){"  " + sn if sn else ""}')
    print(f'Herkomst: Cellar (publications.europa.eu), CELEX {celex}, opgehaald op {stamp}.'
          + (' Geconsolideerde tekst, geen rechtskracht.' if celex.startswith('0') else ''))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('info'); a.add_argument('celex'); a.add_argument('--json', action='store_true')
    b = sub.add_parser('haal'); b.add_argument('celex'); b.add_argument('--taal', default='nld,eng')
    b.add_argument('--cons'); b.add_argument('--uit', default='.')
    x = ap.parse_args()
    try:
        if x.cmd == 'info':
            r = info(x.celex)
            print(json.dumps(r, ensure_ascii=False, indent=1)) if x.json else print_info(r)
        else:
            haal(x.celex, [t.strip() for t in x.taal.split(',')], x.cons, x.uit)
    except NietBereikbaar as e:
        raise SystemExit(f'Niet bereikbaar: {e}')


if __name__ == '__main__':
    main()
