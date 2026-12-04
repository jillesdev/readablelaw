"""Koppel de toelichtingen aan de artikelen van de Handelsregister-regelingen.

koppel(regelingen, cache, vandaag) -> {'docs': {...}, 'frag': {...}, 'per': {bwb: {artikellabel: [...]}}}
regelingen: [{'bwb': 'BWBR0021777', 'namen': ['Handelsregisterwet 200'], 'toestand': pad, 'wti': pad}]
"""
import re, html
import bron, blokken as T
from historie import historie

SOORT = {'kst': 'Memorie van toelichting', 'stb': 'Nota van toelichting', 'stcrt': 'Toelichting'}

def _cite(pid, m):
    d = pid.split('-')
    if d[0] == 'kst':
        vj = m.get('vergaderjaar') or ''
        vj = re.sub(r'^(\d{4})-\d{2}(\d{2})$', r'\1/\2', vj)
        dos = d[1]; dos = dos[:-3] + ' ' + dos[-3:] if len(dos) > 3 else dos
        return f'Kamerstukken II {vj}, {dos}, nr. {d[2]}'.replace('II , ', 'II ')
    if d[0] == 'stb': return f'Stb. {d[1]}, {d[2]}'
    if d[0] == 'stcrt': return f'Stcrt. {d[1]}, {d[2]}'
    return pid

def _titel(pid, xml):
    r = T._parse(xml)
    if pid.startswith('kst'):
        e = r.find('.//dossier/titel')
        if e is not None: return T._txt(e)
        e = r.find('.//onderw')
        return re.sub(r'^\s*[\d ]+\s+', '', T._txt(e)) if e is not None else ''
    e = r.find('.//intitule')
    return T._txt(e) if e is not None else ''

class Koppelaar:
    def __init__(self, cache):
        self.cache = cache
        self.docs, self.frag = {}, {}
        self._bl, self._fr, self._wz = {}, {}, {}
        self.gemist = []

    def doc(self, pid):
        """Blokken en fragmenten van een toelichting; registreert de documentgegevens."""
        if pid in self._bl: return self._bl[pid], self._fr[pid]
        xml = bron.document(pid, self.cache)
        bl = T.blokken(xml) if xml else []
        fr = T.fragmenten(bl)
        self._bl[pid], self._fr[pid] = bl, fr
        if xml and pid not in self.docs:
            m = bron.meta(pid, self.cache)
            vj = re.search(r'<vergjaar>([^<]*)<|inhoud="vergaderjaar">\s*Vergaderjaar\s*([^<]*)<', xml)
            m['vergaderjaar'] = (vj.group(1) or vj.group(2)).strip() if vj else ''
            self.docs[pid] = {'titel': _titel(pid, xml), 'soort': SOORT.get(pid.split('-')[0], 'Toelichting'),
                              'cite': _cite(pid, m), 'datum': m.get('datum') or '',
                              'url': f'https://zoek.officielebekendmakingen.nl/{pid}'}
        return bl, fr

    def wijz(self, pid):
        if pid not in self._wz:
            xml = bron.document(pid, self.cache)
            self._wz[pid] = T.wijzigingen(xml) if xml else []
        return self._wz[pid]

    def fragment(self, pid, f):
        bl = self._bl[pid]
        fid = f'{pid}#{f["i"]}'
        if fid not in self.frag:
            delen = []
            for b in bl[f['i'] + 1:f['e']]:
                delen.append(f'<h5>{html.escape(b["t"])}</h5>' if b['k'] == 'h' else b['h'])
            self.frag[fid] = ''.join(delen)
        return fid

    def zoek(self, nr, betreft, b, namen):
        """Passages voor artikel nr bij één bron. Lijst van (fragment of None, via, kop)."""
        toel = bron.mvt_van_dossier(b['dos'], self.cache) if b['dos'] else b['pub']
        if not toel: return []
        bl, fr = self.doc(toel)
        if toel not in self.docs: return []
        hits = []
        if betreft == 'nieuwe-regeling':
            for f in fr:
                i = f['info']
                if i['soort'] == 'art' and not i['romein'] and nr in i['nrs']:
                    hits.append((f, 'nummer'))
        else:
            for wa in self.wijz(b['pub']) if b['pub'] else []:
                if not T.raakt(wa, namen): continue
                letters = {L for L, nrs in wa['onderdelen'].items() if nr in nrs}
                direct = nr in wa['direct']
                if not letters and not direct: continue
                eigen = []
                for f in fr:
                    i = f['info']
                    if letters and i['soort'] == 'wart' and i['art'] == wa['art'] and letters & set(i['ond']):
                        eigen.append((f, 'onderdeel'))
                    elif letters and i['soort'] == 'ond' and f['ctx'] == wa['art'] and letters & set(i['ond']):
                        eigen.append((f, 'onderdeel'))
                if not eigen and letters:   # kop die het onderdeel tussen haakjes noemt: "(artikel I, onderdeel C, onder 1)"
                    for f in fr:
                        for ra, rl in T.kop_verwijzingen(f['t']):
                            if ra == wa['art'] and letters & set(rl): eigen.append((f, 'onderdeel')); break
                if not eigen:      # geen kop per onderdeel: de toelichting bij het hele wijzigingsartikel
                    for f in fr:
                        i = f['info']
                        if i['soort'] == 'art' and wa['art'] in i['nrs']:
                            eigen.append((f, 'artikel'))
                # paragraaf over de wijziging van deze regeling ("Wijziging van de Financiële regeling …")
                sectie = next((f for f in fr if f['info']['soort'] is None and any(T._norm(n) in T._norm(f['t']) for n in namen) and f['e'] - f['i'] > 1), None)
                if not eigen:      # kop die het artikel noemt ("Vervallen van artikel 3, tweede lid"), binnen die paragraaf als die er is
                    pat = re.compile(rf'\bartikel(?:en)?\s+(?:\d+[a-z]{{0,2}}\s*(?:,|en)\s*)*{re.escape(nr)}(?![\w.])', re.I)
                    for f in fr:
                        if f['info']['soort'] is None and pat.search(f['t']) and (sectie is None or sectie['i'] < f['i'] < sectie['e']):
                            eigen.append((f, 'vermeld'))
                if not eigen and sectie is not None:
                    eigen.append((sectie, 'regeling'))
                hits += eigen
        uit, gezien = [], set()
        if not hits: self.gemist.append((toel, nr, betreft))
        for f, via in hits:
            fid = self.fragment(toel, f)
            if fid in gezien or not self.frag[fid].strip(): continue
            gezien.add(fid); uit.append({'doc': toel, 'fid': fid, 'via': via, 'kop': f['t']})
        if not uit:
            uit.append({'doc': toel, 'fid': None, 'via': 'doc', 'kop': ''})
        return uit

def koppel(regelingen, cache, vandaag):
    k = Koppelaar(cache)
    per = {}
    for reg in regelingen:
        h = historie(reg['wti'], reg['toestand'])
        per[reg['bwb']] = {}
        for lab, rij in h.items():
            m = re.match(r'Artikel\s+(\S+)', lab)
            if not m: continue
            nr = m.group(1).rstrip('.')
            lijst, gezien = [], set()
            for x in rij:
                if x['betreft'] in ('Aanhangig', 'vervallen') or not x['datum'] or x['datum'] > vandaag: continue
                for b in x['bronnen']:
                    for t in k.zoek(nr, x['betreft'], b, reg['namen']):
                        sleutel = (t['doc'], t['fid'])
                        if sleutel in gezien: continue
                        gezien.add(sleutel); t['datum'] = x['datum']; lijst.append(t)
            met = {t['doc'] for t in lijst if t['fid']}
            lijst = [t for t in lijst if t['fid'] or t['doc'] not in met]
            # nieuwste eerst; per document de volgorde van de passages
            lijst.sort(key=lambda t: (k.docs.get(t['doc'], {}).get('datum', ''), t['doc']), reverse=True)
            if lijst: per[reg['bwb']][lab] = lijst
    gebruikt = {t['doc'] for r in per.values() for l in r.values() for t in l}
    return {'docs': {d: v for d, v in k.docs.items() if d in gebruikt},
            'frag': {f: v for f, v in k.frag.items() if any(t['fid'] == f for r in per.values() for l in r.values() for t in l)},
            'per': per}
