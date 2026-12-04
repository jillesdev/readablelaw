"""Toelichtingen bij de Handelsregister-regelingen: omzetten naar blokken en per artikel koppelen.

Bronnen (XML van de officiële bekendmakingen), twee schema's:
- nieuw (officiele-publicatie): koppen in <kop> binnen <divisie>, <tussenkop>, toelichting in <nota-toelichting>
- oud (vóór ongeveer 2009): koppen in <tuskop>, toelichting in <notatoe>, wijzigingsartikelen in <wart>/<wlid>
"""
import re, html
import xml.etree.ElementTree as ET

ROMEIN = r'[IVXLC]+'

def _txt(e):
    return re.sub(r'\s+', ' ', ''.join(e.itertext())).strip() if e is not None else ''

def _parse(xml):
    xml = re.sub(r'<!DOCTYPE[^>]*>', '', xml)
    return ET.fromstring(xml.encode('utf-8'))

# ---------- inline-opmaak naar html ----------
OVERSLAAN = {'noot', 'voetnoot', 'voetref', 'nootref', 'noot.nr', 'noot.al', 'histnoot', 'meta', 'metadata', 'illustratie', 'plaatje'}

def _link(doc):
    doc = (doc or '').strip()
    if re.match(r'https?://', doc): return doc
    if doc.startswith('jci'):
        return 'https://wetten.overheid.nl/' + doc
    if re.match(r'(kst|stb|stcrt|trb|ah|h)-[\w-]+$', doc):
        return 'https://zoek.officielebekendmakingen.nl/' + doc
    return None

def inline(e):
    """Html van de inhoud van een element (tekst met nadruk, links, sup)."""
    uit = [html.escape(e.text or '')]
    for c in e:
        t = c.tag
        if t in OVERSLAAN:
            pass
        elif t == 'nadruk':
            tg = {'vet': 'b', 'cur': 'i', 'onderstreept': 'u'}.get(c.get('type'), 'i')
            uit.append(f'<{tg}>{inline(c)}</{tg}>')
        elif t in ('sup', 'inf'):
            uit.append(f'<{"sup" if t == "sup" else "sub"}>{inline(c)}</{"sup" if t == "sup" else "sub"}>')
        elif t in ('extref', 'intref'):
            u = _link(c.get('doc'))
            uit.append(f'<a href="{html.escape(u)}" target="_blank" rel="noopener">{inline(c)}</a>' if u else inline(c))
        else:
            uit.append(inline(c))
        uit.append(html.escape(c.tail or ''))
    return re.sub(r'\s+', ' ', ''.join(uit))

# ---------- documenten naar blokken ----------
KOPTAGS = {'kop', 'tussenkop', 'tuskop'}

def _kop_tekst(k):
    if k.tag == 'kop':
        delen = [_txt(x) for x in k if x.tag in ('label', 'nr', 'titel')]
        return re.sub(r'\s+', ' ', ' '.join(d for d in delen if d)).strip() or _txt(k)
    return _txt(k)

def _lijst(e):
    items = []
    for li in e.findall('li'):
        nr = _txt(li.find('li.nr'))
        inhoud = ''.join(_blok_html(c) for c in li if c.tag != 'li.nr')
        items.append(f'<li>{"<span class=\"ln\">" + html.escape(nr) + "</span>" if nr else ""}<div>{inhoud}</div></li>')
    return '<ul class="tl">' + ''.join(items) + '</ul>'

def _tabel(e):
    rijen = []
    for row in e.iter('row'):
        cellen = ''.join(f'<td>{" ".join(inline(a) for a in en.iter("al")) or inline(en)}</td>' for en in row.findall('entry'))
        rijen.append(f'<tr>{cellen}</tr>')
    return '<table class="tt">' + ''.join(rijen) + '</table>'

def _blok_html(e):
    t = e.tag
    if t in OVERSLAAN: return ''
    if t in ('al', 'considerans.al'):
        x = inline(e).strip()
        return f'<p>{x}</p>' if x else ''
    if t == 'lijst': return _lijst(e)
    if t == 'table': return _tabel(e)
    if t == 'definitielijst':
        return '<dl>' + ''.join(f'<dt>{inline(d.find("term")) if d.find("term") is not None else ""}</dt><dd>{"".join(_blok_html(c) for c in (d.find("definitie") if d.find("definitie") is not None else []))}</dd>' for d in e.findall('definitie-item')) + '</dl>'
    return ''.join(_blok_html(c) for c in e if c.tag not in KOPTAGS)

def blokken(xml):
    """Blokken van de toelichting in een document: [{'k':'h','t':kop,'n':niveau} | {'k':'p','h':html}].
    Kamerstuk: de hele tekst. Staatsblad/Staatscourant: alleen de (nota van) toelichting."""
    r = _parse(xml)
    deel = r.find('.//nota-toelichting')
    if deel is None: deel = r.find('.//notatoe')
    if deel is None and r.tag in ('kamerwrk', 'officiele-publicatie'):
        deel = r.find('.//stuk')
    if deel is None: return []
    uit = []
    def loop(e, diepte):
        for c in e:
            t = c.tag
            if t in OVERSLAAN or t in ('ondertekening', 'ondtek', 'stuknr', 'kamerstukkop', 'tekst-sluiting', 'ltrlabel', 'nummer'): continue
            if t == 'kop' and e is deel: continue        # titel "NOTA VAN TOELICHTING" / "MEMORIE VAN TOELICHTING"
            if t == 'titel' and e is deel: continue
            if t in KOPTAGS:
                tekst = _kop_tekst(c)
                if not tekst: continue
                if t == 'tuskop':
                    niv = {'vet': 3, 'cur': 6}.get(c.get('letat'), 7)
                elif t == 'tussenkop':
                    niv = diepte + 1
                else:
                    niv = diepte
                uit.append({'k': 'h', 't': tekst, 'n': niv})
            elif t in ('divisie', 'vrije-tekst', 'algemeen', 'artikelsgewijs', 'al-groep'):
                loop(c, diepte + (1 if t == 'divisie' else 0))
            elif any(x.tag in KOPTAGS for x in c.iter()) and t not in ('lijst', 'table', 'definitielijst'):
                loop(c, diepte)          # onbekende omhulling met koppen erin (oude kamerstukken)
            else:
                h = _blok_html(c)
                if h: uit.append({'k': 'p', 'h': h})
    loop(deel, 0)
    return uit

# ---------- koppen herkennen ----------
def _nummers(s):
    """Artikelnummers uit '3, 4 en 5a' of '10 tot en met 12'."""
    s = re.sub(r'\s*(?:tot en met|t/m|–)\s*', '-', s)
    uit = []
    for deel in re.split(r',|\ben\b|\bjuncto\b', s):
        deel = deel.strip()
        m = re.match(r'^(\d+)([a-z]?)\s*-\s*(\d+)([a-z]?)$', deel)
        if m and not m.group(2) and not m.group(4):
            uit += [str(i) for i in range(int(m.group(1)), int(m.group(3)) + 1)]
        else:
            m = re.match(r'^(\d+(?:\.\d+)*[a-z]{0,2}|[IVXLC]+[A-Z]?)\b', deel)
            if m: uit.append(m.group(1))
    return uit

def _letters(s):
    """Onderdeelletters uit 'A en B', 'A tot en met D', 'C, onder 1'."""
    s = re.sub(r',?\s*onder \d+.*$', '', s.strip())
    s = re.sub(r'\s*(?:tot en met|t/m|–)\s*', '-', s)
    uit = []
    for deel in re.split(r',|\ben\b', s):
        deel = deel.strip()
        m = re.match(r'^([A-Z]{1,2})\s*-\s*([A-Z]{1,2})$', deel)
        if m and len(m.group(1)) == 1 and len(m.group(2)) == 1:
            uit += [chr(i) for i in range(ord(m.group(1)), ord(m.group(2)) + 1)]
        else:
            m = re.match(r'^([A-Z]{1,2})\b', deel)
            if m: uit.append(m.group(1))
    return uit

def kop_info(t):
    """Duid een kop: {'soort': 'art'|'wart'|'ond'|'hfd'|None, ...}."""
    s = re.sub(r'\s+', ' ', t).strip().rstrip('.:')
    s = re.sub(r'\s*\((?:[^()]|\([^()]*\))*\)\s*$', '', s)                 # "(wijziging Wet …)" achteraan
    m = re.match(rf'^artikel(?:en)?\s+({ROMEIN}|\d+(?:\.\d+)?[a-z]?)\s*,?\s*onderde(?:el|len)\s+(.+)$', s, re.I)
    if m:
        return {'soort': 'wart', 'art': m.group(1).upper() if re.fullmatch(ROMEIN, m.group(1), re.I) else m.group(1), 'ond': _letters(m.group(2))}
    m = re.match(r'^onderde(?:el|len)\s+(.+)$', s, re.I)
    if m and _letters(m.group(1)):
        return {'soort': 'ond', 'ond': _letters(m.group(1))}
    if re.fullmatch(r'[A-Z]{1,2}(?:\s*(?:,|en|tot en met)\s*[A-Z]{1,2})*', s):     # kale kop "A" of "B en C"
        return {'soort': 'ond', 'ond': _letters(s)}
    m = re.match(rf'^artikel(?:en)?\s+(.+)$', s, re.I)
    if m:
        nrs = _nummers(m.group(1))
        if nrs:
            return {'soort': 'art', 'nrs': nrs, 'romein': all(re.fullmatch(ROMEIN, n) for n in nrs)}
    if re.match(r'^(hoofdstuk|paragraaf|§|titel|afdeling|[IVX]+\.?\s|artikelsgewijs|artikelen$)', s, re.I):
        return {'soort': 'hfd'}
    return {'soort': None}

# tussenkoppen binnen een artikeltoelichting ("Tweede lid", "Onderdeel b") horen bij het artikel, ook als ze even zwaar zijn opgemaakt
LIDKOP = re.compile(r'^((eerste|tweede|derde|vierde|vijfde|zesde|zevende|achtste|negende|tiende|elfde|twaalfde|\w+tiende)(\s*(,|en|tot en met)\s*\w+)*\s+(lid|leden)\b|leden\b|lid\s+\d|onderde(el|len)\s+[a-z]{1,2}\b|aanhef\b|subonderdeel|sub\s+[a-z0-9])', re.I)

def kop_verwijzingen(t):
    """Verwijzingen naar onderdelen van een wijzigingsartikel in een kop: [('I', ['C']), …]."""
    uit = []
    for a, l in re.findall(rf'\b[Aa]rtikel\s+({ROMEIN}[A-Z]?),\s*onderde(?:el|len)\s+([A-Z]{{1,2}}(?:\s*(?:,|en|tot en met)\s*[A-Z]{{1,2}}\b)*)', t):
        uit.append((a, _letters(l)))
    return uit

def fragmenten(bl):
    """Per kop: (index kop, index eind) en de kop-informatie, met het omringende wijzigingsartikel."""
    uit = []
    context = None    # laatst geziene 'Artikel I' (romeins of 2.3) zonder onderdeel
    for i, b in enumerate(bl):
        if b['k'] != 'h': continue
        info = kop_info(b['t'])
        if info['soort'] == 'art' and len(info['nrs']) == 1:
            context = info['nrs'][0]
        elif info['soort'] == 'hfd':
            context = None
        # einde: volgende kop van gelijk of hoger niveau, of een volgende artikel-/onderdeelkop
        j = i + 1
        while j < len(bl):
            c = bl[j]
            if c['k'] == 'h':
                ci = kop_info(c['t'])
                sub = ci['soort'] is None and c['n'] == b['n'] and LIDKOP.match(c['t'].strip())
                if (c['n'] <= b['n'] and not sub) or ci['soort'] in ('art', 'wart', 'hfd') or (ci['soort'] == 'ond' and info['soort'] in ('ond', 'wart')):
                    break
            j += 1
        uit.append({'i': i, 'e': j, 'info': info, 'ctx': context, 't': b['t']})
    return uit

# ---------- wijzigingsdocumenten: welk onderdeel raakt welk artikel ----------
def _artikelen_in(tekst):
    """Artikelnummers waarover een wijzigingsopdracht gaat ('Artikel 20 wordt', 'In artikel 15a, tweede lid', 'Na artikel 9 wordt een artikel ingevoegd')."""
    # alleen het artikel waarover de opdracht gaat (de eerste vermelding), niet artikelen die in de nieuwe tekst worden genoemd;
    # bij "Na artikel 9 wordt … ingevoegd" gaat het om het ingevoegde artikel, niet om artikel 9
    tekst = re.sub(r'\b(na|voor|vóór)\s+artikel\s+\d+[a-z]{0,2}\b', '', tekst, flags=re.I)   # plaats van een nieuw artikel, niet het gewijzigde
    m = re.search(r'\b[Aa]rtikelen\s+(.*?)(?:\bvervalt|\bvervallen|\bwordt|\bworden|\bkomt|\bkomen|$)', tekst)
    if m and re.match(r'\d', m.group(1)):
        # "de artikelen 5, onderdeel c, en 6, eerste lid, …": alle getallen in de opsomming, behalve "onder 1°"
        seg = re.sub(r'\s*(?:tot en met|t/m)\s*', '-', m.group(1))
        uit = []
        for a, b in re.findall(r'(?<!onder )\b(\d+[a-z]{0,2})(?:-(\d+))?\b(?!°)', seg):
            if b and a.isdigit(): uit += [str(i) for i in range(int(a), int(b) + 1)]
            elif a not in uit: uit.append(a)
        return uit
    m = re.search(r'\b[Aa]rtikel\s+(\d+[a-z]{0,2})', tekst)
    return [m.group(1)] if m else []

def wijzigingen(xml):
    """[{'art': 'I', 'wat': tekst, 'onderdelen': {'A': [nrs], …}, 'direct': [nrs]}]"""
    r = _parse(xml)
    uit = []
    for wa in list(r.iter('wijzig-artikel')) + list(r.iter('wart')):
        kop = wa.find('kop')
        nr = re.sub(r'^artikel\s+', '', _txt(kop.find('nr') if kop is not None and kop.find('nr') is not None else kop), flags=re.I).strip().rstrip('.')
        wat = _txt(wa.find('wat')) or _txt(wa.find('al'))
        ond = {}
        for wl in [x for x in wa if x.tag in ('wijzig-lid', 'wlid', 'wijzig-divisie')]:
            k = wl.find('kop')
            l = _txt(wl.find('lidnr')) or _txt(wl.find('nr')) or (_txt(k.find('nr')) if k is not None else '')
            l = l.strip().rstrip('.')
            eigen = _txt(wl.find('wat')) or _txt(wl.find('al'))
            nrs = _artikelen_in(eigen)
            if re.search(r'\bvolgende artikelen\b|\bde artikelen\b.*:\s*$', eigen, re.I):     # opsomming van artikelen onder de opdracht
                for g in re.findall(r'\b[Aa]rtikel(?:en)?\s+(\d+[a-z]{0,2}(?:(?:\s*(?:,|en|tot en met)\s*)\d+[a-z]{0,2})*)', _txt(wl)[len(eigen):]):
                    nrs += [n for n in _nummers(g) if n not in nrs]
            # ingevoegde artikelen: koppen van artikelen in de nieuwe tekst
            for a in list(wl.iter('artikel')):
                ak = a.find('kop')
                if ak is not None:
                    m = re.search(r'(\d+[a-z]{0,2})', _txt(ak.find('nr')) or _txt(ak))
                    if m and m.group(1) not in nrs: nrs.append(m.group(1))
            if l: ond.setdefault(l.upper(), [])
            if l: ond[l.upper()] += nrs
        direct = []
        if not ond:
            direct = _artikelen_in(wat)
            for a in wa.iter('artikel'):          # ingevoegde artikelen
                ak = a.find('kop')
                m = re.search(r'(\d+[a-z]{0,2})', (_txt(ak.find('nr')) or _txt(ak)) if ak is not None else '')
                if m and m.group(1) not in direct: direct.append(m.group(1))
        uit.append({'art': nr.upper() if re.fullmatch(ROMEIN, nr, re.I) else nr, 'wat': wat, 'onderdelen': ond, 'direct': direct})
    return uit

def _norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

def raakt(wa, namen):
    """Gaat dit wijzigingsartikel over de regeling (een van de namen)?"""
    w = _norm(wa['wat'])
    return any(_norm(n) in w for n in namen)
