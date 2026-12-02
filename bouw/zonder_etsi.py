#!/usr/bin/env python3
"""Haalt de teksten van ETSI-normen uit de gegevensblokken. ETSI-normen zijn auteursrechtelijk
beschermd ("© ETSI, all rights reserved"); de leesversie verwijst er alleen naar.

Gebruik: python3 zonder_etsi.py BRONMAP UITMAP
Leest docs.json en extra.json uit UITMAP als ze daar staan, anders uit BRONMAP, en zet ook in
struct.json, cons.json en nl.json de links naar een normtekst om. Schrijft naar UITMAP.

- De volledige normteksten (docs['etsi-...']) vervallen.
- Bij elke norm in de lijst vervalt de verwijzing naar een eigen tekst (doc, ver, vdate).
  Nummer, titel, eigen omschrijving en de link naar etsi.org blijven.
- Een link in de tekst van een handeling naar een normtekst wordt een link naar het normpaneel,
  dat naar etsi.org verwijst.
- Verwijzingen vanuit een normtekst naar de verordening (met een citaat uit de norm) vervallen.
"""
import json, os, re, sys

def lees(naam, bron, uit):
    p = os.path.join(uit, naam + ".json")
    return json.load(open(p if os.path.exists(p) else os.path.join(bron, naam + ".json"), encoding="utf-8"))

def schrijf(naam, blok, uit):
    t = json.dumps(blok, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    open(os.path.join(uit, naam + ".json"), "w", encoding="utf-8").write(t)

def main():
    bron, uit = sys.argv[1], sys.argv[2]
    os.makedirs(uit, exist_ok=True)
    docs = lees("docs", bron, uit)
    sleutel = {e["id"]: e["key"] for e in docs["etsi"]}
    weg = [k for k, v in docs["docs"].items() if v.get("kind") == "etsi"]
    for k in weg:
        del docs["docs"][k]
    for e in docs["etsi"]:
        e["doc"] = None; e["ver"] = ""; e["vdate"] = ""
    schrijf("docs", docs, uit)

    def link(t):
        def rep(m):
            key = sleutel.get(m.group(1))
            return f'<a class="xref etsi" data-etsi="{key}" href="#"' if key else m.group(0)
        return re.sub(r'<a class="xref etsi" href="#doc/(etsi-[a-z0-9-]+?)(?:/[^"]*)?"', rep, t)

    n_links = 0
    for naam in ("docs", "struct", "cons", "nl", "data"):
        blok = lees(naam, bron, uit)
        t = json.dumps(blok, ensure_ascii=False)
        nieuw = link(t)
        n_links += t.count('href=\\"#doc/etsi-') - nieuw.count('href=\\"#doc/etsi-')
        # json.dumps escapet de aanhalingstekens; werk op de geëscapete vorm
        nieuw = re.sub(r'<a class=\\"xref etsi\\" href=\\"#doc/(etsi-[a-z0-9-]+?)(?:/[^"\\]*)?\\"',
                       lambda m: f'<a class=\\"xref etsi\\" data-etsi=\\"{sleutel.get(m.group(1), "")}\\" href=\\"#\\"', nieuw)
        schrijf(naam, json.loads(nieuw), uit)

    extra = lees("extra", bron, uit)
    n_refs = 0
    for taal, refs in extra["refs"].items():
        for k in list(refs):
            voor = len(refs[k])
            refs[k] = [r for r in refs[k] if not str(r.get("src", "")).startswith("etsi-")]
            n_refs += voor - len(refs[k])
            if not refs[k]:
                del refs[k]
    for g in extra.get("gloss", []):
        g["src"] = [s for s in g["src"] if not str(s.get("s", "")).startswith("etsi-")]
    extra["gloss"] = [g for g in extra.get("gloss", []) if g["src"]]
    schrijf("extra", extra, uit)

    # controle: geen normtekst meer over
    rest = sum(open(os.path.join(uit, f), encoding="utf-8").read().count("© ETSI") for f in os.listdir(uit) if f.endswith(".json"))
    print(f"{len(weg)} normteksten verwijderd, {n_refs} verwijzingen met citaat uit een norm verwijderd; '© ETSI' nog {rest} keer")

if __name__ == "__main__":
    main()
