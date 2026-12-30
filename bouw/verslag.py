#!/usr/bin/env python3
"""Houdt per taak van de workflow bij wat er draait, en maakt er een bouwverslag van.

Gebruik: python3 bouw/verslag.py --draai TAAK SCRIPT [ARGUMENTEN]   draait een script; uitvoer en duur komen in verslag/
         python3 bouw/verslag.py MAP                                het verslag van alle taken, als Markdown

--draai toont de uitvoer gewoon, bewaart haar in verslag/<TAAK>.log en zet duur en uitkomst in verslag/<TAAK>.jsonl. De exitcode is die van het
script, dus een fout houdt de taak tegen. In MAP staan de bestanden van alle taken; de omgevingsvariabele NEEDS (toJSON(needs)) noemt de
uitkomst van elke taak, zodat ook een taak die niets heeft opgeschreven in het verslag staat.
"""
import glob, json, os, re, subprocess, sys, time

HOOFD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW = os.path.join(HOOFD, ".github", "workflows", "bijwerken.yml")
TOON = re.compile(r"LET OP|Toelichtingen:|meldingen| - |wijzigingen nog niet|geldt vanaf|Controle|FOUT|Gebouwd|handelingen,|test_")
KOP = re.compile(r"» lezer/bouw_lezer\.py ")
UITKOMST = {"success": "geslaagd", "failure": "MISLUKT", "cancelled": "afgebroken", "skipped": "overgeslagen"}

def draai(taak, args):
    map_ = os.path.join(HOOFD, "verslag")
    os.makedirs(map_, exist_ok=True)
    t0 = time.time()
    p = subprocess.Popen([sys.executable, *args], cwd=HOOFD, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                         env={**os.environ, "PYTHONUNBUFFERED": "1"})
    with open(os.path.join(map_, taak + ".log"), "a", encoding="utf-8") as log:
        for regel in p.stdout:
            sys.stdout.write(regel); sys.stdout.flush()
            log.write(regel)
    code = p.wait()
    with open(os.path.join(map_, taak + ".jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"wat": " ".join([os.path.basename(args[0])] + args[1:]).split(" --telling ")[0], "duur": round(time.time() - t0), "code": code}) + "\n")
    return 1 if code < 0 else code

def tijd(s):
    return f"{s // 60}:{s % 60:02d}"

def regels(log):
    """De regels die ertoe doen; bij een leesversie staat de naam erboven. Van een Python-fout de hele melding."""
    uit, kop, spoor = [], None, False
    for r in log.splitlines():
        if r.startswith("Traceback "):
            spoor = True
        if KOP.match(r):
            kop, spoor = r, False
        elif TOON.search(r) or spoor:
            uit += ([kop] if kop else []) + [r]
            kop = None
            spoor = spoor and (r.startswith((" ", "Traceback ")))
        elif r.startswith("» "):
            kop = None
    return uit

def verslag(map_, needs):
    logs = {os.path.basename(p)[:-4]: open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(map_, "**", "*.log"), recursive=True)}
    stappen = {os.path.basename(p)[:-6]: [json.loads(r) for r in open(p, encoding="utf-8")] for p in glob.glob(os.path.join(map_, "**", "*.jsonl"), recursive=True)}
    uit = ["### Bouwverslag", "", "| Taak | Test of stap | Uitkomst | Duur |", "|---|---|---|---:|"]
    for taak in sorted(stappen, key=lambda t: (t != "bouwen", t == "akkoord", t)):
        for x in stappen[taak]:
            uit.append(f"| {taak} | {x['wat']} | {'geslaagd' if x['code'] == 0 else '**MISLUKT**'} | {tijd(x['duur'])} |")
    if needs:
        is_ = lambda t: needs.get(t, {}).get("result")
        with open(WORKFLOW, encoding="utf-8") as f:
            taken = ["bouwen"] + re.findall(r"^ *- \{naam: ([\w-]+)", f.read(), re.M) + ["akkoord"]
        uit += [f"| {t} | | niet gedraaid, of gestopt voor de test begon | |" for t in taken if t not in stappen]
        uit += ["", "Taken: " + ", ".join(f"{t} {UITKOMST.get(x['result'], x['result'])}" for t, x in needs.items()) + ".", ""]
        if any(is_(t) != "success" for t in ("bouwen", "testen", "akkoord")):
            uit.append("**Niet alles is geslaagd: er is niets vastgelegd en niets gepubliceerd.**")
        elif "failure" in (is_("vastleggen"), is_("publiceren")):
            uit.append("**De tests zijn geslaagd, maar het vastleggen of publiceren is mislukt: de vorige versie staat nog online.**")
        elif os.environ.get("GITHUB_REF") != "refs/heads/main":
            uit.append("Alles is geslaagd. Dit is een proefrun: er is niets vastgelegd en niets gepubliceerd.")
        elif needs["akkoord"].get("outputs", {}).get("publiceren") == "nee":
            uit.append("Geen wijziging bij de bron: de site blijft zoals hij is.")
    for taak in sorted(logs, key=lambda t: (t != "bouwen", t == "akkoord", t)):
        uit += ["", f"#### {taak}", "```", *regels(logs[taak]), "```"]
    return "\n".join(uit)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--draai"] and len(sys.argv) > 3:
        sys.exit(draai(sys.argv[2], sys.argv[3:]))
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(verslag(sys.argv[1], json.loads(os.environ.get("NEEDS") or "{}")))
