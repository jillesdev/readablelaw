#!/usr/bin/env python3
"""Stelt de map site/ samen rond de gebouwde leesversies.

Gebruik: python3 bouw/site.py   (vanuit de hoofdmap, na bouw_alles.py)
Leest site.json en schrijft site/index.html (startpagina), site/fonts/ (lettertypen voor de hele site),
site/robots.txt, site/sitemap.xml en site/CNAME (het eigen domein voor GitHub Pages). Zet in elke
leesversie (site/<map>/index.html) de bezoekersteller van GoatCounter als in site.json een code staat.

Per leesversie in site.json: map, titel, en, nl (korte omschrijving), label (EU of NL), kleur (blauw,
paars of oranje), soort (en/nl: soort en nummer van de handeling), feiten (en/nl: vaste regels op de kaart)
en optioneel register (paden naar register.json; het eerste dat bestaat levert het aantal geldende
uitvoeringshandelingen en de datum van de geconsolideerde tekst).
"""
import base64, datetime, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controle

HOOFD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(HOOFD, "site")
TELLER_MARK = "<!--teller-->"
E = html.escape

def teller(cfg):
    code = (cfg.get("goatcounter") or "").strip()
    if not code:
        return ""
    return (f'{TELLER_MARK}<script data-goatcounter="https://{E(code)}.goatcounter.com/count" '
            f'async src="//gc.zgo.at/count.js"></script>')

def zet_teller(pad, cfg):
    t = open(pad, encoding="utf-8").read()
    t = re.sub(re.escape(TELLER_MARK) + r"<script[^>]*></script>", "", t)
    stuk = teller(cfg)
    if stuk:
        t = t.replace("</head>", stuk + "\n</head>", 1)
    open(pad, "w", encoding="utf-8").write(t)

MAANDEN = {
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
}

def datum(iso, taal):
    """2026-12-02 wordt '2 december 2026' (nl) of '2 December 2026' (en)."""
    j, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {MAANDEN[taal][m - 1]} {j}"

# ---------- lettertypen: uit de interface, als losse woff2-bestanden met één fonts.css voor de hele site ----------

LETTERS = {("Source Serif 4", "normal"): "source-serif-4", ("Source Serif 4", "italic"): "source-serif-4-italic",
           ("Instrument Sans", "normal"): "instrument-sans", ("JetBrains Mono", "normal"): "jetbrains-mono"}

def lettertypen():
    """Schrijft site/fonts/*.woff2 en site/fonts/fonts.css. De startpagina en alle leesversies linken
    naar die ene fonts.css, zodat de browser de lettertypen maar één keer binnenhaalt."""
    bron = open(os.path.join(HOOFD, "bouw", "interface", "fonts.css"), encoding="utf-8").read()
    os.makedirs(os.path.join(SITE, "fonts"), exist_ok=True)
    regels = []
    for blok in re.findall(r"@font-face\{[^}]*\}", bron):
        fam = re.search(r'font-family:"([^"]+)"', blok)
        stijl = re.search(r"font-style:(\w+)", blok)
        bereik = re.search(r"unicode-range:([^;}]+)", blok)
        data = re.search(r"url\(data:font/woff2;base64,([^)]+)\)", blok)
        gewicht = re.search(r"font-weight:([^;}]+)", blok)
        naam = fam and stijl and LETTERS.get((fam.group(1), stijl.group(1)))
        if not (naam and bereik and data):
            continue
        subset = "latin" if bereik.group(1).startswith("U+0000-00FF") else "latin-ext"
        bestand = f"{naam}-{subset}.woff2"
        open(os.path.join(SITE, "fonts", bestand), "wb").write(base64.b64decode(data.group(1)))
        regels.append(f'@font-face{{font-family:"{fam.group(1)}";font-style:{stijl.group(1)};font-display:swap;'
                      f'font-weight:{gewicht.group(1) if gewicht else "400"};src:url({bestand}) format("woff2");'
                      f'unicode-range:{bereik.group(1)}}}')
    if not regels:
        sys.exit("Fout: geen lettertypen gevonden in bouw/interface/fonts.css")
    open(os.path.join(SITE, "fonts", "fonts.css"), "w", encoding="utf-8").write(
        "/* Source Serif 4, Instrument Sans, JetBrains Mono (SIL Open Font License 1.1). Gemaakt door bouw/site.py. */\n"
        + "\n".join(regels) + "\n")
    return len(regels)

# ---------- startpagina ----------

STIJL = """
:root{--paper:#fbfbf8;--panel:#f1f2ee;--card:#fff;--ink:#1d2230;--muted:#5d6474;--rule:#dcded6;
--act:#23407a;--act-bg:#e6ebf5;--cor:#7a2d63;--cor-bg:#f4e3ee;--rep:#8a4709;--rep-bg:#fbecdc;--ins:#0f6b66;--ins-bg:#e2f1ef;
--serif:"Source Serif 4",Georgia,serif;--sans:"Instrument Sans",system-ui,-apple-system,"Segoe UI",sans-serif;--mono:"JetBrains Mono",ui-monospace,Menlo,Consolas,monospace}
@media (prefers-color-scheme:dark){:root{--paper:#14171e;--panel:#1b1f28;--card:#1a1e27;--ink:#e4e6eb;--muted:#a0a7b5;--rule:#303643;
--act:#94b3ef;--act-bg:#1f2b44;--cor:#e09ad0;--cor-bg:#3a2133;--rep:#f0a868;--rep-bg:#3b2a18;--ins:#5fc6bd;--ins-bg:#173532}}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.55 var(--sans)}
a{color:var(--act)}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px}
header.top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:16px;padding-top:28px;padding-bottom:28px}
.merk{display:flex;align-items:baseline;gap:10px;color:var(--ink);text-decoration:none}
.merk b{font-family:var(--serif);font-size:24px;font-weight:600;letter-spacing:-.01em}
.merk span{font-family:var(--mono);font-size:12px;color:var(--muted)}
.taal{display:flex;border:1px solid var(--rule);border-radius:999px;padding:3px;font-size:13px}
.taal button{border:0;background:none;font:inherit;color:var(--muted);padding:6px 12px;border-radius:999px;cursor:pointer;min-height:32px}
.taal button[aria-pressed=true]{background:var(--ink);color:var(--paper)}
.held{padding-top:48px;padding-bottom:48px}
.boven{margin:0 0 18px;font-family:var(--mono);font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
h1{margin:0;max-width:820px;font-family:var(--serif);font-weight:400;font-size:clamp(40px,7vw,64px);line-height:1.04;letter-spacing:-.02em}
h1 em{color:var(--act)}
.sub{margin:24px 0 0;max-width:640px;font-size:19px;color:var(--muted)}
.plank{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:24px;padding-bottom:72px}
.vol{display:flex;flex-direction:column;text-decoration:none;color:var(--ink);background:var(--card);border:1px solid var(--rule);border-radius:14px;overflow:hidden;transition:transform .15s ease,box-shadow .15s ease,border-color .15s ease}
.vol:hover,.vol:focus-visible{transform:translateY(-3px);box-shadow:0 10px 28px rgb(29 34 48/.12);border-color:var(--k)}
.vol .band{height:10px;background:var(--k)}
.vol .in{padding:28px 28px 24px;display:flex;flex-direction:column;gap:14px;flex:1}
.tags{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-family:var(--mono);font-size:12px;color:var(--muted)}
.tag{background:var(--kb);color:var(--k);padding:4px 8px;border-radius:6px}
.vol h2{margin:0;font-family:var(--serif);font-weight:600;font-size:36px;letter-spacing:-.01em;line-height:1.1}
.vol p{margin:0;font-size:16px;line-height:1.5;color:var(--muted)}
.feiten{list-style:none;margin:8px 0 0;padding:16px 0 0;border-top:1px solid var(--rule);display:flex;flex-direction:column;gap:8px;font-family:var(--mono);font-size:13px}
.open{margin-top:auto;padding-top:12px;font-weight:600;color:var(--k)}
.k-blauw{--k:var(--act);--kb:var(--act-bg)}.k-paars{--k:var(--cor);--kb:var(--cor-bg)}.k-oranje{--k:var(--rep);--kb:var(--rep-bg)}.k-groen{--k:var(--ins);--kb:var(--ins-bg)}
.kenmerken{background:var(--panel);border-top:1px solid var(--rule);border-bottom:1px solid var(--rule)}
.kenmerken .wrap{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:40px;padding-top:56px;padding-bottom:56px}
.kenmerk{display:flex;flex-direction:column;gap:12px}
.kenmerk h3{margin:0;font-size:17px;font-weight:600}
.kenmerk p{margin:0;font-size:15px;line-height:1.5;color:var(--muted)}
.proef{display:block;background:var(--card);border:1px solid var(--rule);border-radius:10px;padding:14px;text-decoration:none;color:var(--ink);font-family:var(--serif);font-size:15px;line-height:1.55}
a.proef:hover{border-color:var(--act)}
.proef.twee{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;font-size:14px;line-height:1.45}
.proef small{display:block;margin-bottom:4px;font-family:var(--mono);font-size:11px;color:var(--muted)}
.proef .nr{font-family:var(--mono);font-size:12px;color:var(--muted)}
.proef del{color:var(--rep);background:var(--rep-bg);text-decoration-thickness:1.5px}
.proef ins{color:var(--ins);background:var(--ins-bg);text-decoration:none;border-bottom:2px solid var(--ins)}
.chips{display:flex;flex-wrap:wrap;gap:8px;font-family:var(--mono);font-size:12px}
.chips span{color:var(--muted);width:100%}
.chips a{background:var(--act-bg);color:var(--act);padding:4px 8px;border-radius:6px;text-decoration:none}
.chips a:hover{text-decoration:underline}
footer{padding-top:28px;padding-bottom:48px;font-size:14px;color:var(--muted)}
footer p{margin:0}
[lang=nl] .en,[lang=en] .nl{display:none}
"""

def feiten(l):
    """Regels voor de kaart: uit het register (aantal geldende uitvoeringshandelingen, geconsolideerde tekst)
    plus de vaste regels uit site.json."""
    en, nl = [], []
    for pad in l.get("register", []):
        pad = os.path.join(HOOFD, pad)
        if not os.path.exists(pad):
            continue
        r = json.load(open(pad, encoding="utf-8"))
        n = sum(1 for h in r.get("handelingen", []) if h.get("geldig") and not h.get("hoofd"))
        if n:
            en.append(f"{n} implementing act{'s' if n != 1 else ''}"); nl.append(f"{n} uitvoeringshandeling{'en' if n != 1 else ''}")
        m = re.search(r"-(\d{4})(\d{2})(\d{2})$", (r.get("hoofdtekst") or {}).get("tekst", ""))
        if m:
            iso = "-".join(m.groups())
            en.append(f"Consolidated text of {datum(iso, 'en')}"); nl.append(f"Geconsolideerde tekst van {datum(iso, 'nl')}")
        break
    vast = l.get("feiten", {})
    en[1:1], nl[1:1] = vast.get("en", []), vast.get("nl", [])
    return en, nl

def kaart(l):
    en, nl = feiten(l)
    soort = l.get("soort", {})
    regels = "".join(f'<li class="en">{E(a)}</li><li class="nl">{E(b)}</li>' for a, b in zip(en, nl))
    titel = E(l["titel"])
    return f"""<a class="vol k-{E(l.get('kleur', 'blauw'))}" href="{E(l['map'])}/">
<span class="band"></span>
<span class="in">
<span class="tags"><span class="tag">{E(l.get('label', 'EU'))}</span><span class="en">{E(soort.get('en', ''))}</span><span class="nl">{E(soort.get('nl', ''))}</span></span>
<h2>{titel}</h2>
<p class="en">{E(l['en'])}</p><p class="nl">{E(l['nl'])}</p>
<ul class="feiten">{regels}</ul>
<span class="open en">Open {titel} →</span><span class="open nl">Open {titel} →</span>
</span>
</a>"""

KENMERKEN = """<section class="kenmerken"><div class="wrap">
<div class="kenmerk">
<h3 class="en">Two languages, one glance</h3><h3 class="nl">Twee talen in één oogopslag</h3>
<a class="proef twee" href="eidas/#art-5a"><span><small>EN</small>European Digital Identity Wallets</span><span><small>NL</small>Europese portemonnees voor digitale identiteit</span></a>
<p class="en">Compare the official wording without switching tabs.</p><p class="nl">Vergelijk de officiële formulering zonder te wisselen van tabblad.</p>
</div>
<div class="kenmerk">
<h3 class="en">Every amendment visible</h3><h3 class="nl">Elke wijziging zichtbaar</h3>
<a class="proef en" href="eidas/#art-5"><span class="nr">Article 5 </span><del>Data processing and protection</del> <ins>Pseudonyms in electronic transaction</ins></a>
<a class="proef nl" href="eidas/#art-5"><span class="nr">Artikel 5 </span><del>Gegevensverwerking en -bescherming</del> <ins>Pseudoniemen in elektronische transacties</ins></a>
<p class="en">See what changed, and by which act.</p><p class="nl">Zie wat er veranderde, en door welke handeling.</p>
</div>
<div class="kenmerk">
<h3 class="en">Implementing acts in place</h3><h3 class="nl">Uitvoeringshandelingen ter plekke</h3>
<div class="proef chips"><span class="en">Article 5a: implementing acts</span><span class="nl">Artikel 5 bis: uitvoeringshandelingen</span>
<a href="eidas/#doc/cir-2024-2977">2024/2977</a><a href="eidas/#doc/cir-2024-2979">2024/2979</a><a href="eidas/#doc/cir-2024-2980">2024/2980</a><a href="eidas/#doc/cir-2024-2982">2024/2982</a><a href="eidas/#doc/cir-2026-798">2026/798</a></div>
<p class="en">Open the detailed rules right next to the article.</p><p class="nl">Open de uitgewerkte regels direct naast het artikel.</p>
</div>
</div></section>"""

SCRIPT = """<script>
(function(){
  var pref = 'en';
  try { pref = localStorage.getItem('taal') || ((navigator.language || '').toLowerCase().indexOf('nl') === 0 ? 'nl' : 'en'); } catch (e) {}
  function zet(l){ document.documentElement.lang = l; document.querySelectorAll('.taal button').forEach(function(b){ b.setAttribute('aria-pressed', b.dataset.l === l); }); try { localStorage.setItem('taal', l); } catch (e) {} }
  document.querySelectorAll('.taal button').forEach(function(b){ b.addEventListener('click', function(){ zet(b.dataset.l); }); });
  zet(pref);
})();
</script>"""

def startpagina(cfg, bijgewerkt):
    naam, maker, d = E(cfg["naam"]), E(cfg.get("maker", "")), E(cfg["domein"])
    ls = cfg["leesversies"]
    nl_erbij = any(l.get("label") == "NL" for l in ls)
    boven_en = "EU and Dutch legislation · updated weekly" if nl_erbij else "EU legislation · updated weekly"
    boven_nl = "Europese en Nederlandse wetgeving · wekelijks bijgewerkt" if nl_erbij else "Europese wetgeving · wekelijks bijgewerkt"
    kaarten = "\n".join(kaart(l) for l in ls)
    kenmerken = KENMERKEN if any(l["map"] == "eidas" for l in ls) else ""
    bwb_en = "; Dutch legislation: wetten.overheid.nl" if nl_erbij else ""
    bwb_nl = "; Nederlandse wetgeving: wetten.overheid.nl" if nl_erbij else ""
    door_en = f" Made by {maker}." if maker else ""
    door_nl = f" Gemaakt door {maker}." if maker else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{naam}: legislation you can actually read</title>
<meta name="description" content="Readable versions of EU legislation: the current text with every amendment marked, implementing acts next to the article, English and Dutch side by side. Updated weekly from the official sources.">
<link rel="canonical" href="https://{d}/">
<link rel="stylesheet" href="fonts/fonts.css">
<style>{STIJL}</style>
</head>
<body>
<header class="wrap top">
<a class="merk" href="./"><b>{naam}</b><span>{d}</span></a>
<div class="taal" role="group" aria-label="Language / Taal"><button type="button" data-l="en" aria-pressed="true">EN</button><button type="button" data-l="nl" aria-pressed="false">NL</button></div>
</header>
<main>
<section class="wrap held">
<p class="boven en">{boven_en}</p><p class="boven nl">{boven_nl}</p>
<h1 class="en">Legislation you can actually <em>read</em>.</h1>
<h1 class="nl">Wetgeving die je echt kunt <em>lezen</em>.</h1>
<p class="sub en">The current text, every amendment marked, implementing acts one click away. English and Dutch side by side, straight from the official sources.</p>
<p class="sub nl">De actuele tekst, elke wijziging gemarkeerd, uitvoeringshandelingen op één klik. Engels en Nederlands naast elkaar, rechtstreeks uit de officiële bronnen.</p>
</section>
<section class="wrap plank">
{kaarten}
</section>
{kenmerken}
</main>
<footer class="wrap">
<p class="en">Texts: Publications Office of the European Union (Cellar), © European Union, reused under Decision 2011/833/EU{bwb_en}. Last checked on {datum(bijgewerkt, "en")}.{door_en}</p>
<p class="nl">Teksten: Publicatiebureau van de Europese Unie (Cellar), © Europese Unie, hergebruikt volgens Besluit 2011/833/EU{bwb_nl}. Laatst gecontroleerd op {datum(bijgewerkt, "nl")}.{door_nl}</p>
</footer>
{SCRIPT}
{teller(cfg)}
</body>
</html>
"""

def main():
    cfg = json.load(open(os.path.join(HOOFD, "site.json"), encoding="utf-8"))
    os.makedirs(SITE, exist_ok=True)
    reg = os.path.join(HOOFD, "bouw", "alle", "register.json")
    o = json.load(open(reg)).get("opgehaald", "") if os.path.exists(reg) else ""
    o = o.replace("-", "")
    dag = datetime.date(int(o[:4]), int(o[4:6]), int(o[6:8])) if len(o) == 8 else datetime.date.today()
    bijgewerkt = dag.isoformat()
    for l in cfg["leesversies"]:
        pad = os.path.join(SITE, l["map"], "index.html")
        if os.path.exists(pad):
            zet_teller(pad, cfg)
        else:
            print(f"Let op: {pad} bestaat niet (nog niet gebouwd)")
    lettertypen()
    open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(startpagina(cfg, bijgewerkt))
    fouten = controle.controleer(os.path.join(SITE, "index.html"))
    if fouten:
        sys.exit("\n".join("FOUT " + f for f in fouten))
    d = cfg["domein"]
    open(os.path.join(SITE, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: https://{d}/sitemap.xml\n")
    urls = [f"https://{d}/"] + [f"https://{d}/{l['map']}/" for l in cfg["leesversies"]]
    open(os.path.join(SITE, "sitemap.xml"), "w").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{bijgewerkt}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(SITE, "CNAME"), "w").write(d + "\n")
    oud = os.path.join(SITE, ".htaccess")
    if os.path.exists(oud):
        os.remove(oud)
    print(f"Site samengesteld in {SITE} ({len(cfg['leesversies'])} leesversie(s), teller {'aan' if cfg.get('goatcounter') else 'uit'})")

if __name__ == "__main__":
    main()
