"""Geschiedenis per artikel uit het WTI-bestand van het BWB.
historie(wti_pad, toestand_pad) -> {artikellabel: [ {datum, betreft, bronnen:[{dos, pub, type}]} ]}"""
import xml.etree.ElementTree as ET, re

def label_ids(toestand_pad):
    s = open(toestand_pad, encoding='utf-8').read()
    uit = {}
    for m in re.finditer(r'<(artikel|bijlage)\b([^>]*)>', s):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(2)))
        if a.get('label-id') and a.get('label'):
            uit[a['label-id']] = a['label']
    return uit

def historie(wti_pad, toestand_pad):
    ids = label_ids(toestand_pad)
    r = ET.parse(wti_pad).getroot()
    uit = {}
    for el in r.find('wijzigingen').find('regelingelementen'):
        lab = ids.get(el.get('label-id'))
        if not lab: continue
        rij = []
        for d in el.findall('datum'):
            for det in d.findall('details'):
                b = (det.findtext('betreft') or '').strip()
                bronnen = []
                for br in det.findall('ontstaansbron/bron'):
                    bk = br.find('bekendmaking')
                    bronnen.append({'dos': (br.findtext('dossiernummer') or '').strip() or None,
                                    'pub': bk.get('urlidentifier') if bk is not None else None,
                                    'type': br.get('type')})
                rij.append({'datum': d.get('waarde'), 'betreft': b, 'bronnen': bronnen})
        uit[lab] = rij
    return uit

if __name__ == '__main__':
    import sys, json, collections
    h = historie(sys.argv[1], sys.argv[2])
    print(len(h)); print(json.dumps(h.get('Artikel 20'), indent=0)[:1500])
    print(collections.Counter(x['betreft'] for v in h.values() for x in v))
