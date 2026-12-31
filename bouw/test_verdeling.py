#!/usr/bin/env python3
"""Bewaakt dat de verdeelde browsertest niets overslaat.

Gebruik: python3 bouw/test_verdeling.py [--streng]        vooraf, op de gebouwde site en de workflow
         python3 bouw/test_verdeling.py --tellingen MAP   achteraf, op wat alle delen hebben opgeschreven (test_browser.py --telling)

Vooraf: elke pagina uit verdeling.py (en dus elke wet uit site.json) zit in precies een deel; geen deel is leeg; de workflow draait precies die
delen; en elke gebouwde pagina staat in de lijst. Dat laatste is met --streng (de workflow) een FOUT en anders een LET OP, want lokaal kan in
site/ nog een oude of eigen pagina staan.
Achteraf: elk deel heeft gedraaid zonder fouten, elke pagina is precies een keer op desktop en een keer op de telefoon geladen, en de
controles over de hele site uit test_browser.py (is er genoeg gezocht en gesprongen) kloppen voor alle delen samen.
Elke fout is een FOUT; de site gaat niet online.
"""
import glob, json, os, re, sys
from collections import Counter
import test_browser, verdeling

HOOFD = verdeling.HOOFD
SITE = os.path.join(HOOFD, "site")
WORKFLOW = os.path.join(HOOFD, ".github", "workflows", "bijwerken.yml")

def dubbel_of_weg(verwacht, gevonden, wat):
    n, uit = Counter(gevonden), []
    for x in sorted(set(verwacht) | set(n), key=str):
        if n[x] != 1 or x not in verwacht:
            uit.append(f"{x if isinstance(x, str) else ' op '.join(x)}: " + ("hoort niet bij de site" if x not in verwacht else f"{n[x]} keer {wat}, verwacht 1 keer"))
    return uit

def vooraf(cfg, delen, workflow, gebouwd):
    """(fouten, pagina's op de site die niet in de lijst staan)"""
    lijst = verdeling.paginas(cfg)
    fouten = dubbel_of_weg([p[0] for p in lijst], [x for d in delen for x in d], "in een deel")
    fouten += [f"deel {i} is leeg" for i, d in enumerate(delen, 1) if not d]
    taken = [t.strip() for t in re.findall(r"^ *- \{naam: [\w-]+, test: ([^,}]+)", workflow, re.M)]
    fouten += dubbel_of_weg([f"test_browser.py --deel {i}/{len(delen)}" for i in range(1, len(delen) + 1)] + ["test_links.py --bijhouden", "test_definities.py"],
                            [t.split(" --telling ")[0] for t in taken], "in de workflow")
    return fouten, sorted(set(gebouwd) - {p[1] + "index.html" for p in lijst})

def achteraf(cfg, n, tellingen):
    namen = [p[0] for p in verdeling.paginas(cfg)]
    fouten = dubbel_of_weg([f"{i}/{n}" for i in range(1, n + 1)], [t["deel"] for t in tellingen], "gedraaid")
    fouten += [f"deel {t['deel']} heeft {t['fouten']} fout(en)" for t in tellingen if t["fouten"]]
    fouten += dubbel_of_weg([(p, s[0]) for p in namen for s in test_browser.SCHERMEN], [tuple(x) for t in tellingen for x in t["geladen"]], "geladen")
    samen = {"geladen": [x for t in tellingen for x in t["geladen"]]}
    for k in ("bijlagen", "uitvoering", "zoeken", "sprong", "normen"):
        samen[k] = dict(sum((Counter(t[k]) for t in tellingen), Counter()))
    fouten += [f"{waar}: {wat}" for waar, wat in test_browser.zelfcontrole(namen, samen)]
    return fouten, len(samen["geladen"])

def main():
    cfg = verdeling.config()
    if "--tellingen" in sys.argv:
        map_ = sys.argv[sys.argv.index("--tellingen") + 1]
        tellingen = [json.load(open(p, encoding="utf-8")) for p in sorted(glob.glob(os.path.join(map_, "**", "telling-*.json"), recursive=True))]
        fouten, n = achteraf(cfg, verdeling.DELEN, tellingen)
        slot = f"{n} keer een pagina geladen in {len(tellingen)} delen, {len(verdeling.paginas(cfg))} pagina's op desktop en telefoon verwacht"
    else:
        gebouwd = [os.path.relpath(p, SITE) for p in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True)]
        fouten, extra = vooraf(cfg, verdeling.delen(), open(WORKFLOW, encoding="utf-8").read(), gebouwd)
        for x in extra:
            if "--streng" in sys.argv:
                fouten.append(f"{x}: gebouwde pagina die in geen enkel deel zit")
            else:
                print(f"LET OP test_verdeling: site/{x} staat niet in de lijst en wordt niet getest")
        slot = f"{len(verdeling.paginas(cfg))} pagina's in {verdeling.DELEN} delen"
    for x in fouten:
        print("FOUT " + x)
    print(f"test_verdeling: {slot}, {len(fouten)} fout(en)")
    return 1 if fouten else 0

if __name__ == "__main__":
    sys.exit(main())
