#!/usr/bin/env python3
"""Stelt de map site/ samen rond de gebouwde leesversies.

Gebruik: python3 bouw/site.py   (vanuit de hoofdmap, na bouw_alles.py)
Leest site.json en schrijft site/index.html (startpagina), site/fonts/ (lettertypen voor de hele site),
site/robots.txt, site/sitemap.xml en site/CNAME (het eigen domein voor GitHub Pages). Zet in elke
leesversie (site/<map>/index.html) de bezoekersteller van GoatCounter als in site.json een code staat.

Per leesversie in site.json: map, titel (Engels), titel_nl (optioneel, Nederlandse titel), en, nl (korte
omschrijving), label (EU of NL), kleur (blauw, paars, groen, oranje, rood of geel), soort (en/nl: soort en nummer van de
handeling) en onderdeel:
  "digitaal" (standaard)  openbaar: op de startpagina, per thema (veld thema, zie "themas" in site.json)
  "werkset"               alleen via een link: op site/werkset/ (per groep, zie "werkset"), niet op de startpagina,
                          niet in de sitemap, en met noindex zodat zoekmachines de pagina's niet opnemen.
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

NOINDEX = '<meta name="robots" content="noindex">'

def zet_teller(pad, cfg, verborgen=False):
    """Zet de teller in een leesversie, en noindex als die alleen via een link bereikbaar is (werkset)."""
    t = open(pad, encoding="utf-8").read()
    t = re.sub(re.escape(TELLER_MARK) + r"<script[^>]*></script>\n?", "", t)   # ook de regelovergang, anders groeit de pagina bij elke run
    t = t.replace(NOINDEX + "\n", "")
    if verborgen:
        t = t.replace("</head>", NOINDEX + "\n</head>", 1)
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

# kleuren en lettertypen: het palet uit bouw/gedeeld/gedeeld.css, zodat de hele site één palet heeft
_G = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gedeeld", "gedeeld.css"), encoding="utf-8").read()
PALET = _G[_G.index("/* Huisstijl"):_G.index(".k-blauw{")]
STIJL = PALET + """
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
.knoppen{display:flex;align-items:center;gap:10px}
.thema{display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;border:1px solid var(--rule);border-radius:999px;background:none;color:var(--muted);cursor:pointer}
.thema:hover{color:var(--ink)}
.held{padding-top:48px;padding-bottom:48px}
.boven{margin:0 0 18px;font-family:var(--mono);font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
h1{margin:0;max-width:820px;font-family:var(--serif);font-weight:400;font-size:clamp(40px,7vw,64px);line-height:1.04;letter-spacing:-.02em}
h1 em{color:var(--act)}
/* startpagina: de kop als wetswijziging (gekozen 19 december 2026), met dezelfde tekens als in de lezer: oude tekst doorgehaald,
   nieuwe tekst groen met een lijn eronder, gestreepte streep in de kantlijn */
h1.wijz{position:relative;max-width:none;font-size:clamp(34px,11.4vw,92px);font-weight:500;line-height:1.1;letter-spacing:-.03em}
h1.wijz::before{content:"";position:absolute;left:-20px;top:.1em;bottom:.08em;width:5px;background:repeating-linear-gradient(to bottom,var(--rep) 0 18px,transparent 18px 28px)}
h1.wijz del,h1.wijz ins{display:block;width:fit-content;white-space:nowrap;text-decoration:none}
h1.wijz del{color:var(--rep);font-weight:400;text-decoration:line-through;text-decoration-thickness:.055em}
h1.wijz ins{color:var(--ins);margin-left:-.06em;padding:0 .06em}
h1.wijz ins span{color:var(--ink)}
h1.wijz ins b{font-weight:inherit;padding:0 .06em;margin:0 -.06em;background:linear-gradient(var(--ins),var(--ins)) 0 96%/100% .05em no-repeat,linear-gradient(var(--ins-bg),var(--ins-bg)) 0 100%/100% 74% no-repeat}
h1.wijz~.sub{margin-top:36px;max-width:800px;font-size:20px;color:var(--ink);text-wrap:pretty}
@media (min-width:1200px){h1.wijz::before{left:-28px;width:6px}}
@media (max-width:600px){h1.wijz::before{left:-14px;width:4px}h1.wijz~.sub{margin-top:24px;font-size:17px}.held:has(h1.wijz){padding-top:20px;padding-bottom:40px}}
.sub{margin:24px 0 0;max-width:640px;font-size:19px;color:var(--muted)}
.themas{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:48px 40px;padding-bottom:80px;border-top:2px solid var(--ink)}
.themas section{padding-top:22px;min-width:0}
.themas .tn{font:500 13px var(--mono);color:var(--k)}
.themas h2{margin:4px 0 14px;font:600 27px/1.15 var(--serif);letter-spacing:-.01em}
.themas a{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:11px 0;border-top:1px solid var(--rule);text-decoration:none;color:var(--ink)}
.themas a span{display:flex;flex-direction:column;min-width:0}
.themas b{font:600 17px var(--sans);overflow-wrap:break-word}
.themas small{font:12px var(--mono);color:var(--muted);margin-top:2px}
.themas i{font-style:normal;color:var(--k);transition:transform .15s ease}
.themas a:hover b,.themas a:focus-visible b{color:var(--k)}
.themas a:hover i,.themas a:focus-visible i{transform:translateX(4px)}
@media (max-width:900px){.themas{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:600px){.themas{grid-template-columns:1fr;gap:28px}}
.ix{padding-bottom:72px}
.ix .groep{margin:34px 0 0;font:600 12px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--faint)}
.ix h2{margin:0 0 6px;padding-bottom:10px;border-bottom:2px solid var(--ink);font:600 12px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.ix a{display:grid;grid-template-columns:56px minmax(0,1fr) auto;column-gap:24px;align-items:baseline;padding:26px 0;border-bottom:1px solid var(--rule);text-decoration:none;color:var(--ink)}
.ix .nr{font:500 14px var(--mono);color:var(--k)}
.ix .t{display:flex;align-items:baseline;gap:14px;min-width:0}
.ix h3{margin:0;font:600 34px/1.1 var(--serif);letter-spacing:-.01em;white-space:nowrap}
.ix .lijn{flex:1;min-width:40px;border-bottom:2px dotted var(--rule);transform:translateY(-8px)}
.ix .sr{font:13px var(--mono);color:var(--muted);white-space:nowrap}
.ix p{grid-column:2;margin:10px 0 0;max-width:680px;font-size:16px;line-height:1.5;color:var(--muted)}
.ix .pijl{grid-row:1;grid-column:3;font-size:24px;color:var(--k);transition:transform .15s ease}
.ix a:hover .pijl,.ix a:focus-visible .pijl{transform:translateX(6px)}
.ix a:hover h3,.ix a:focus-visible h3{color:var(--k)}
@media (max-width:640px){
.ix a{grid-template-columns:28px minmax(0,1fr) auto;column-gap:12px;padding:22px 0}
.ix .t{flex-direction:column;align-items:flex-start;gap:6px}
.ix h3{font-size:28px;white-space:normal;hyphens:auto}
.ix .lijn{display:none}
.ix .sr{white-space:normal;font-size:12px}
.ix p{font-size:15px}
.ix .pijl{font-size:20px}
}
.k-blauw{--k:var(--act);--kb:var(--act-bg)}.k-paars{--k:var(--cor);--kb:var(--cor-bg)}.k-oranje{--k:var(--rep);--kb:var(--rep-bg)}.k-groen{--k:var(--ins);--kb:var(--ins-bg)}.k-rood{--k:var(--red);--kb:var(--red-bg)}.k-geel{--k:var(--rec);--kb:var(--rec-bg)}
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
/* chorddiagram: verwijzingen tussen de wetten (bouw/verbanden.js) */
.vb{margin-top:8px;margin-bottom:48px}.vb .kop{display:flex;justify-content:space-between;align-items:flex-end;gap:16px 32px;flex-wrap:wrap;border-top:2px solid var(--ink);padding-top:14px}
.vb h2{font:400 30px/1.15 var(--serif);margin:0}.vb .uitleg{color:var(--muted);font-size:15px;max-width:560px;margin:6px 0 0}
.vb .leg{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--muted);max-width:520px}.vb .leg>span{display:inline-flex;align-items:center;gap:6px}.vb .leg i{width:10px;height:10px;border-radius:50%;background:var(--k)}
.vb .info{font:13px var(--mono);color:var(--muted);min-height:20px;margin-top:14px}
.vb svg{display:block;width:100%;max-width:980px;height:auto;margin:0 auto;overflow:visible}
.vb .band{opacity:.5;transition:opacity .15s}.vb .wet{cursor:pointer;transition:opacity .15s}.vb .wet:focus{outline:none}.vb .wet:focus path{stroke:var(--ink);stroke-width:2px}
.vb .wet text{font:600 12.5px var(--sans);fill:var(--ink)}
.vb.dim .band{opacity:.05}.vb.dim .wet{opacity:.3}.vb.dim .band.aan{opacity:.75}.vb.dim .wet.aan{opacity:1}
.vb .vb-lijst,.vb .vb-smal{display:none}.vb .vb-meer{margin:18px 0 0;font-size:15px}.vb-meer a{display:inline-block;padding:3px 0}
@media (max-width:640px){.vb svg,.vb .info,.vb .leg,.vb .vb-wijs{display:none}.vb .vb-smal{display:block;margin-top:14px}.vb .vb-lijst{display:grid;gap:8px;margin-top:8px}
.vb .vb-lijst a{display:grid;grid-template-columns:minmax(0,9em) 1fr 2.5em;align-items:center;gap:10px;color:var(--ink);text-decoration:none;font-size:14px}
.vb .vb-lijst a>span{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.vb .vb-lijst i{display:block;height:10px;border-radius:5px}.vb .vb-lijst small{font:12px var(--mono);color:var(--muted);text-align:right}}
.meer{grid-column:1/-1;border-top:1px solid var(--rule);padding-top:28px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 40px;font-size:15px;line-height:1.5;color:var(--muted)}
.meer b{color:var(--ink);font-weight:600}.meer a{color:inherit;text-decoration:none}.meer a b{border-bottom:1px solid var(--rule)}.meer a:hover b{border-color:var(--act)}
@media (max-width:640px){.meer{grid-template-columns:1fr}}
.meer h3{grid-column:1/-1;margin:0;font:400 13px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
footer.wrap{padding-top:44px;padding-bottom:56px;font-size:14px;color:var(--muted)}
footer p{margin:0}
[lang=nl] .en,[lang=en] .nl{display:none}
"""

def regel(l, i):
    """Een regel in de inhoudsopgave van de startpagina: nummer, titel, soort handeling en omschrijving."""
    soort = l.get("soort", {})
    en, nl = E(l["titel"]), E(l.get("titel_nl", l["titel"]))
    return f"""<a class="k-{E(l.get('kleur', 'blauw'))}" href="{E(l['map'])}/">
<span class="nr">{i:02d}</span>
<div class="t"><h3><span class="en">{en}</span><span class="nl">{nl}</span></h3><span class="lijn" aria-hidden="true"></span><span class="sr">{E(l.get('label', 'EU'))} · <span class="en">{E(soort.get('en', ''))}</span><span class="nl">{E(soort.get('nl', ''))}</span></span></div>
<span class="pijl" aria-hidden="true">→</span>
<p class="en">{E(l['en'])}</p><p class="nl">{E(l['nl'])}</p>
</a>"""

KENMERKEN = """<section class="kenmerken"><div class="wrap">
<div class="kenmerk">
<h3 class="en">Two languages, one glance</h3><h3 class="nl">Twee talen in één oogopslag</h3>
<a class="proef twee" href="eidas-regulation/#eidas/art-5a"><span><small>EN</small>European Digital Identity Wallets</span><span><small>NL</small>Europese portemonnees voor digitale identiteit</span></a>
<p class="en">Compare the official wording without switching tabs.</p><p class="nl">Vergelijk de officiële formulering zonder te wisselen van tabblad.</p>
</div>
<div class="kenmerk">
<h3 class="en">Every amendment visible</h3><h3 class="nl">Elke wijziging zichtbaar</h3>
<a class="proef en" href="eidas-regulation/#eidas/art-5"><span class="nr">Article 5 </span><del>Data processing and protection</del> <ins>Pseudonyms in electronic transaction</ins></a>
<a class="proef nl" href="eidas-regulation/#eidas/art-5"><span class="nr">Artikel 5 </span><del>Gegevensverwerking en -bescherming</del> <ins>Pseudoniemen in elektronische transacties</ins></a>
<p class="en">See what changed, and by which act.</p><p class="nl">Zie wat er veranderde, en door welke handeling.</p>
</div>
<div class="kenmerk">
<h3 class="en">Implementing acts included</h3><h3 class="nl">Uitvoeringshandelingen erbij</h3>
<div class="proef chips"><span class="en">Article 5a: implementing acts</span><span class="nl">Artikel 5 bis: uitvoeringshandelingen</span>
<a href="eidas-regulation/#2024-2977">2024/2977</a><a href="eidas-regulation/#2024-2979">2024/2979</a><a href="eidas-regulation/#2024-2980">2024/2980</a><a href="eidas-regulation/#2024-2982">2024/2982</a><a href="eidas-regulation/#2026-798">2026/798</a></div>
<p class="en">Read the detailed rules on the same page as the law.</p><p class="nl">Lees de uitgewerkte regels op dezelfde pagina als de wet.</p>
</div>
<div class="meer"><h3 class="en">And also</h3><h3 class="nl">En verder</h3>
<div><b class="en">Recitals with the article</b><b class="nl">Overwegingen bij het artikel</b>: <span class="en">the recitals that explain it</span><span class="nl">de overwegingen die het toelichten</span></div>
<div><a href="begrippen/"><b class="en">Defined terms</b><b class="nl">Begrippen</b></a>: <span class="en">point at a term to see its definition</span><span class="nl">wijs een begrip aan en zie de definitie</span></div>
<div><a href="verbanden/"><b class="en">Links between laws</b><b class="nl">Verbanden tussen wetten</b></a>: <span class="en">references are links, both ways</span><span class="nl">verwijzingen zijn links, in twee richtingen</span></div>
<div><b class="en">Search and cite</b><b class="nl">Zoeken en citeren</b>: <span class="en">find a word, copy a ready citation</span><span class="nl">zoek een woord, kopieer een kant-en-klare verwijzing</span></div>
</div>
</div></section>"""

SCRIPT = """<script>
(function(){
  var pref = 'en';
  try { pref = localStorage.getItem('taal') || ((navigator.language || '').toLowerCase().indexOf('nl') === 0 ? 'nl' : 'en'); } catch (e) {}
  function zet(l){ document.documentElement.lang = l; document.querySelectorAll('.taal button').forEach(function(b){ b.setAttribute('aria-pressed', b.dataset.l === l); }); try { localStorage.setItem('taal', l); } catch (e) {} }
  document.querySelectorAll('.taal button').forEach(function(b){ b.addEventListener('click', function(){ zet(b.dataset.l); }); });
  zet(pref);
  var th = document.getElementById('themeBtn');
  if (th) th.addEventListener('click', function(){
    var r = document.documentElement, dark = r.dataset.theme ? r.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    r.dataset.theme = dark ? 'light' : 'dark'; try { localStorage.setItem('eidas-theme', r.dataset.theme); } catch (e) {}
  });
})();
</script>"""

def thema_blok(t, i, wetten):
    """Een thema op de startpagina: nummer en naam, daaronder de wetten als regels met naam en nummer."""
    w = "".join(f'<a href="{E(l["map"])}/"><span><b><span class="en">{E(l["titel"])}</span><span class="nl">{E(l.get("titel_nl", l["titel"]))}</span></b>'
                f'<small><span class="en">{E(l.get("soort", {}).get("en", ""))}</span><span class="nl">{E(l.get("soort", {}).get("nl", ""))}</span></small></span>'
                f'<i aria-hidden="true">→</i></a>' for l in wetten)
    return (f'<section class="k-{E(t.get("kleur", "blauw"))}"><div class="tn">{i:02d}</div>'
            f'<h2><span class="en">{E(t["en"])}</span><span class="nl">{E(t["nl"])}</span></h2>{w}</section>')

def openbaar(cfg):
    return [l for l in cfg["leesversies"] if l.get("onderdeel", "digitaal") == "digitaal"]

def werkset(cfg):
    return [l for l in cfg["leesversies"] if l.get("onderdeel") == "werkset"]

def kader(cfg, bijgewerkt, *, titel, omschrijving, canonical, wortel, held, inhoud, extra_kop="", nl_erbij=False):
    """De vaste delen van een overzichtspagina: kop, held, inhoud, voet. wortel: pad naar de hoofdmap ("" of "../")."""
    naam, maker, d = E(cfg["naam"]), E(cfg.get("maker", "")), E(cfg["domein"])
    bwb_en = "; Dutch legislation: wetten.overheid.nl" if nl_erbij else ""
    bwb_nl = "; Nederlandse wetgeving: wetten.overheid.nl" if nl_erbij else ""
    door_en = f" Made by {maker}." if maker else ""
    door_nl = f" Gemaakt door {maker}." if maker else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titel}</title>
<meta name="description" content="{omschrijving}">
{extra_kop}<link rel="canonical" href="https://{d}/{canonical}">
<link rel="stylesheet" href="{wortel}fonts/fonts.css">
<script>try{{var t=localStorage.getItem('eidas-theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<style>{STIJL}</style>
</head>
<body>
<header class="wrap top">
<a class="merk" href="{wortel or "./"}"><b>{naam}</b><span>{d}</span></a>
<div class="knoppen"><div class="taal" role="group" aria-label="Language / Taal"><button type="button" data-l="en" aria-pressed="true">EN</button><button type="button" data-l="nl" aria-pressed="false">NL</button></div>
<button type="button" class="thema" id="themeBtn" aria-label="Light or dark / Licht of donker"><svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M13.5 9.6A5.8 5.8 0 0 1 6.4 2.5a5.8 5.8 0 1 0 7.1 7.1Z"/></svg></button></div>
</header>
<main>
<section class="wrap held">
{held}
</section>
{inhoud}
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

KLEUR_VAR = {"groen": "--ins", "paars": "--cor", "rood": "--red", "oranje": "--rep", "blauw": "--act", "geel": "--rec"}

def verbanden_gegevens(ls, themas):
    """site/verbanden.json en de openbare wetten van de algemene lezer op volgorde van thema, met korte namen."""
    v = json.load(open(os.path.join(SITE, "verbanden.json"), encoding="utf-8"))
    volg = [l for t in themas for l in ls if l.get("thema") == t["id"] and l.get("lezer") == "algemeen"]
    wetten = [{"m": l["map"], "en": l.get("afk", {}).get("en", l["titel"]), "nl": l.get("afk", {}).get("nl", l.get("titel_nl", l["titel"])),
               "t": l["thema"], "k": l.get("kleur", "blauw")} for l in volg]
    return v, wetten

def verbanden(cfg, ls, themas):
    """Het chorddiagram: verwijzingen tussen de wetten uit site/verbanden.json (bouw/verwijzingen.py), alleen vanuit
    de hoofdteksten. Geen gegevens: geen diagram."""
    pad = os.path.join(SITE, "verbanden.json")
    if not os.path.exists(pad):
        return ""
    v, wetten = verbanden_gegevens(ls, themas)
    I = {w["m"]: i for i, w in enumerate(wetten)}
    paren = [[I[p["van"]], I[p["naar"]], p["hoofd"]] for p in v["paren"] if p.get("hoofd") and p["van"] in I and p["naar"] in I]
    if not paren:
        return ""
    data = json.dumps({"wetten": wetten, "paren": paren}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    leg = "".join(f'<span style="--k:var({KLEUR_VAR.get(t.get("kleur"), "--act")})"><i></i><span class="en">{E(t["en"])}</span><span class="nl">{E(t["nl"])}</span></span>' for t in themas)
    js = open(os.path.join(HOOFD, "bouw", "verbanden.js"), encoding="utf-8").read()
    n = sum(p[2] for p in paren)
    return f"""<section class="wrap vb"><div class="kop"><div><h2><span class="en">How the laws connect</span><span class="nl">Hoe de wetten samenhangen</span></h2>
<p class="uitleg"><span class="en">{n} references between the laws on this site, counted in their articles and annexes. Each band runs from the law that refers to the law it cites.<span class="vb-wijs"> Hover over a law to see its connections; click to read it.</span></span><span class="nl">{n} verwijzingen tussen de wetten op deze site, geteld in de artikelen en bijlagen. Elke band loopt van de wet die verwijst naar de wet die genoemd wordt.<span class="vb-wijs"> Wijs een wet aan om de verbanden te zien; klik om hem te lezen.</span></span></p>
<p class="uitleg vb-smal"><span class="en">Most cited:</span><span class="nl">Meest genoemd:</span></p></div>
<div class="leg">{leg}</div></div><div class="info" aria-live="polite"></div>
<svg role="group" aria-label="Verwijzingen tussen de wetten / References between the laws"></svg><div class="vb-lijst"></div>
<p class="vb-meer"><a href="verbanden/"><span class="en">All references in a table, down to the article</span><span class="nl">Alle verwijzingen in een tabel, tot op het artikel</span> →</a><br><a href="begrippen/"><span class="en">Which law borrows which defined term</span><span class="nl">Welke wet welk begrip overneemt</span> →</a></p>
<script type="application/json" id="verbanden-data">{data}</script><script>{js}</script></section>"""

def startpagina(cfg, bijgewerkt):
    """De openbare startpagina: de digitale EU-wetgeving, per thema (indeling uit "themas" in site.json)."""
    ls = openbaar(cfg)
    themas = [t for t in cfg.get("themas", []) if any(l.get("thema") == t["id"] for l in ls)]
    zonder = [l for l in ls if l.get("thema") not in {t["id"] for t in themas}]
    if zonder:
        sys.exit("Fout: leesversie zonder bekend thema: " + ", ".join(l["map"] for l in zonder))
    blokken = "\n".join(thema_blok(t, i, [l for l in ls if l.get("thema") == t["id"]]) for i, t in enumerate(themas, 1))
    # aria-label: een schermlezer leest anders de doorgehaalde en de nieuwe tekst achter elkaar als één zin
    held = """<h1 class="wijz en" aria-label="Legislation you can actually read.">Legislation you <del>have to decipher</del> <ins><b>can actually read</b><span>.</span></ins></h1>
<h1 class="wijz nl" aria-label="Wetgeving die je echt kunt lezen.">Wetgeving die je <del>moet ontcijferen</del> <ins><b>echt kunt lezen</b><span>.</span></ins></h1>
<p class="sub en">The current text of the EU digital laws, every amendment marked, implementing acts one click away and references between the laws as links. English and Dutch side by side, straight from the official sources and updated weekly.</p>
<p class="sub nl">De actuele tekst van de Europese digitale wetten, elke wijziging gemarkeerd, uitvoeringshandelingen op één klik en verwijzingen tussen de wetten als link. Engels en Nederlands naast elkaar, rechtstreeks uit de officiële bronnen en wekelijks bijgewerkt.</p>"""
    kenmerken = KENMERKEN if any(l["map"] == "eidas-regulation" for l in ls) else ""
    return kader(cfg, bijgewerkt, titel=f"{E(cfg['naam'])}: EU digital legislation you can actually read",
                 omschrijving="Readable versions of EU digital legislation (GDPR, AI Act, NIS2, DSA, DMA, Data Act, eIDAS and more): the current text with every amendment marked, implementing acts next to the article, English and Dutch side by side. Updated weekly from the official sources.",
                 canonical="", wortel="", held=held,
                 inhoud=f'<section class="wrap"><div class="themas">{blokken}</div></section>\n{verbanden(cfg, ls, themas)}\n{kenmerken}')

MATRIX_STIJL = """<style>
.mx{margin-bottom:56px}.mxw{overflow-x:auto;padding-bottom:6px}
#mx{border-collapse:separate;border-spacing:2px;font-size:12.5px;margin:0 auto}
#mx th{font:600 12px var(--sans);color:var(--ink);white-space:nowrap;background:none}
#mx th a{color:inherit;text-decoration:none}#mx th a:hover{text-decoration:underline}
#mx thead th.kol{height:150px;vertical-align:bottom;padding:0 0 4px}#mx thead th div{writing-mode:vertical-rl;transform:rotate(180deg);text-align:left}
#mx tbody th{text-align:right;padding-right:6px}
#mx th i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--k);margin:0 6px;vertical-align:1px}
#mx td{width:28px;min-width:28px;height:28px;text-align:center;border-radius:4px;font:11px var(--mono);color:var(--ink);padding:0}
#mx td.vol{background:var(--bg);cursor:pointer}#mx td.leeg{background:var(--panel);opacity:.45}
#mx td.zelf{background:repeating-linear-gradient(45deg,var(--rule) 0 1px,transparent 1px 5px)}
#mx td.vol:hover,#mx td.vol:focus,#mx td.kies{outline:2px solid var(--ink);outline-offset:-1px}
#mx tr.nt>*{border-top:0}#mx tr.nt>td,#mx tr.nt>th{box-shadow:0 -6px 0 -4px var(--rule)}
#mx tr.hl>th,#mx th.hl{color:var(--act)}
#mxd{margin-top:32px;max-width:860px}#mxd h2{font:400 28px var(--serif);margin:0 0 4px}#mxd>p{color:var(--muted);margin:0 0 12px}
#mxd .r{display:grid;grid-template-columns:minmax(0,1fr) 22px minmax(0,1.3fr);gap:8px;padding:7px 0;border-bottom:1px solid var(--rule);font-size:14.5px}
#mxd .r>span[aria-hidden]{color:var(--faint);text-align:center}
#mxd .def{font:500 11px var(--mono);background:var(--ins-bg);color:var(--ins);border-radius:4px;padding:1px 5px;margin-left:6px}
#mxl,.mx-klein{display:none}
@media (max-width:700px){.mxw,.mx-groot{display:none}#mxl{display:block}.mx-klein{display:inline}
#mxl details{border-bottom:1px solid var(--rule)}#mxl summary{display:flex;align-items:center;gap:8px;padding:10px 0;font-weight:600;cursor:pointer}
#mxl summary i{width:9px;height:9px;border-radius:50%;background:var(--k)}#mxl summary small,#mxl button small{margin-left:auto;font:12px var(--mono);color:var(--muted)}
#mxl button{display:flex;width:100%;border:0;background:none;color:var(--act);font:14px var(--sans);padding:6px 0 6px 17px;cursor:pointer;text-align:left}}
</style>"""

def verbandenpagina(cfg, bijgewerkt):
    """Overzicht van alle verwijzingen tussen de wetten: een matrix (bouw/matrix.js) met de artikelen per cel."""
    ls = openbaar(cfg)
    themas = [t for t in cfg.get("themas", []) if any(l.get("thema") == t["id"] for l in ls)]
    v, wetten = verbanden_gegevens(ls, themas)
    rijen = [{k: r[k] for k in ("van", "vh", "vid", "va", "naar", "nid", "na", "soort")} for r in v["verwijzingen"] if r.get("hoofd")]
    data = json.dumps({"wetten": wetten, "rijen": rijen}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    js = open(os.path.join(HOOFD, "bouw", "matrix.js"), encoding="utf-8").read()
    held = f"""<p class="boven en"><a href="../">All legislation</a> · references between the laws</p><p class="boven nl"><a href="../">Alle wetgeving</a> · verwijzingen tussen de wetten</p>
<h1 class="en">Which law cites <em>which</em>.</h1>
<h1 class="nl">Welke wet noemt <em>welke</em>.</h1>
<p class="sub en">{len(rijen)} references from the main text of one law to another law on this site.<span class="mx-groot"> Rows: the law that refers; columns: the law it cites. The darker the cell, the more references. Click a cell for the articles.</span><span class="mx-klein"> Open a law to see which laws it cites; tap one for the articles.</span></p>
<p class="sub nl">{len(rijen)} verwijzingen vanuit de hoofdtekst van de ene wet naar een andere wet op deze site.<span class="mx-groot"> Rijen: de wet die verwijst; kolommen: de wet die genoemd wordt. Hoe donkerder de cel, hoe meer verwijzingen. Klik op een cel voor de artikelen.</span><span class="mx-klein"> Open een wet om te zien welke wetten hij noemt; tik er een aan voor de artikelen.</span></p>"""
    inhoud = (f'<section class="wrap mx"><div class="mxw"><table id="mx"></table></div><div id="mxl"></div><div id="mxd" aria-live="polite"></div></section>'
              f'<script type="application/json" id="matrix-data">{data}</script><script>{js}</script>')
    return kader(cfg, bijgewerkt, titel=f"{E(cfg['naam'])}: references between the EU digital laws",
                 omschrijving="Which EU digital law refers to which: a table of all references between the GDPR, NIS2, DSA, AI Act, eIDAS and the other laws on Readable Law, down to the article.",
                 canonical="verbanden/", wortel="../", held=held, inhoud=inhoud, extra_kop=MATRIX_STIJL + "\n")

KAART_STIJL = """<style>
.kaart{margin-bottom:64px}
.kbw{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.6fr);gap:40px;padding-top:22px;border-top:2px solid var(--ink)}
.kbw h2,.klw h2{margin:0 0 6px;font:600 12px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.kbw .uitleg{margin:0;font-size:15px;line-height:1.55;color:var(--muted)}
#kb{display:flex;flex-direction:column;gap:2px}
#kb button{display:grid;grid-template-columns:minmax(0,190px) minmax(0,1fr) 28px;gap:12px;align-items:center;border:0;background:none;padding:5px 6px;border-radius:6px;font:14px var(--sans);color:var(--ink);cursor:pointer;text-align:left}
#kb button:hover,#kb button.aan{background:var(--panel)}#kb button.aan{outline:1.5px solid var(--k)}
.kbn{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kbb{height:8px;background:var(--panel);border-radius:4px;overflow:hidden}.kbb i{display:block;height:100%;background:var(--k);border-radius:4px}
#kb small{font:12px var(--mono);color:var(--muted);text-align:right}
.kbr{margin:6px 6px 0;font-size:13px;color:var(--faint)}
.klw{margin-top:44px}
.kbalk{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin:0 0 8px;padding-bottom:12px;border-bottom:1px solid var(--rule)}
#kq{flex:1 1 220px;min-width:0;font:15px var(--sans);padding:9px 12px;border:1px solid var(--rule);border-radius:8px;background:var(--card);color:var(--ink)}
#ks{display:flex;border:1px solid var(--rule);border-radius:999px;padding:3px;font-size:13px}
#ks button{border:0;background:none;font:inherit;color:var(--muted);padding:6px 12px;border-radius:999px;cursor:pointer}
#ks button[aria-pressed=true]{background:var(--ink);color:var(--paper)}
#kt{font:12px var(--mono);color:var(--muted)}.kfx{border:1px solid var(--rule);background:var(--panel);color:var(--ink);border-radius:99px;padding:2px 9px;font:12px var(--sans);cursor:pointer}
details.kg{border-bottom:1px solid var(--rule)}
details.kg summary{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:14px;align-items:center;padding:12px 2px;cursor:pointer;list-style:none}
details.kg summary::-webkit-details-marker{display:none}
details.kg summary:hover .kn{color:var(--act)}
.kn{font:600 17px var(--sans);overflow-wrap:break-word}html[lang=en] .kn .kook{display:block}.kn .kook{font:400 12.5px var(--sans);color:var(--muted);margin-top:1px}
.kd{display:flex;gap:3px}.kd i{width:9px;height:9px;border-radius:50%;background:var(--k)}
details.kg summary small{font:12px var(--mono);color:var(--muted);min-width:15em;text-align:right}
.kin{padding:0 0 14px 14px;border-left:2px solid var(--rule);margin:0 0 12px 3px}
.kr{display:grid;grid-template-columns:minmax(0,260px) minmax(0,1fr);gap:4px 18px;padding:10px 0;border-top:1px dashed var(--rule)}
.kr:first-child{border-top:0}
.kw{display:flex;gap:8px;align-items:baseline;text-decoration:none;color:var(--ink);font-size:14.5px;flex-wrap:wrap}
.kw i{width:9px;height:9px;border-radius:50%;background:var(--k);flex:none;transform:translateY(-1px)}
.kw small{font:12px var(--mono);color:var(--muted)}.kw:hover b{color:var(--k);text-decoration:underline}
.ks{font-size:13.5px;color:var(--muted)}.ks.eigen{font:500 11px var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--faint)}
.ks.over{color:var(--ins)}.ks.over a{color:inherit;font-weight:600}.ks.verw{color:var(--act)}
.kt{grid-column:1/-1;margin:2px 0 0;font:15px/1.55 var(--serif);color:var(--ink)}
.kleeg{color:var(--muted);padding:20px 0}
@media (max-width:760px){
.kbw{grid-template-columns:1fr;gap:18px}
#kb button{grid-template-columns:minmax(0,1fr) 24px;gap:3px 10px;padding:6px}#kb .kbn{grid-column:1/-1;white-space:normal}
details.kg summary{grid-template-columns:minmax(0,1fr) auto;gap:4px 10px}
details.kg summary small{grid-column:1/-1;min-width:0;text-align:left}
.kr{grid-template-columns:1fr}
.kin{padding-left:10px}
}
</style>"""

def begrippenpagina(cfg, bijgewerkt):
    """De begrippenkaart: welke wet neemt welk begrip over (bouw/begrippen.py, script bouw/kaart.js)."""
    ls = openbaar(cfg)
    themas = [t for t in cfg.get("themas", []) if any(l.get("thema") == t["id"] for l in ls)]
    _, wetten = verbanden_gegevens(ls, themas)
    b = json.load(open(os.path.join(SITE, "begrippen.json"), encoding="utf-8"))
    data = json.dumps({**b, "wetten": wetten}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    js = open(os.path.join(HOOFD, "bouw", "kaart.js"), encoding="utf-8").read()
    n = len(b["begrippen"])
    over = sum(1 for g in b["begrippen"] for x in g["defs"] if x.get("van"))
    eigen = sum(1 for g in b["begrippen"] if sum(1 for x in g["defs"] if not x.get("van")) > 1)
    held = f"""<p class="boven en"><a href="../">All legislation</a> · terms across the laws</p><p class="boven nl"><a href="../">Alle wetgeving</a> · begrippen tussen de wetten</p>
<h1 class="en">Which law borrows <em>which term</em>.</h1>
<h1 class="nl">Welke wet leent <em>welk begrip</em>.</h1>
<p class="sub en">{over} definitions in the laws on this site take their meaning from another act, and {eigen} terms are defined separately in more than one law. Open a term to compare the definitions.</p>
<p class="sub nl">{over} definities in de wetten op deze site ontlenen hun betekenis aan een andere handeling, en {eigen} begrippen worden in meer dan één wet elk apart gedefinieerd. Open een begrip om de definities te vergelijken.</p>"""
    inhoud = f"""<section class="wrap kaart">
<div class="kbw"><div><h2><span class="en">Sources</span><span class="nl">Bronnen</span></h2>
<p class="uitleg"><span class="en">The acts whose definitions other laws take over most often. Click one to see those terms.</span><span class="nl">De handelingen waarvan andere wetten het vaakst een definitie overnemen. Klik er een aan voor die begrippen.</span></p></div>
<div id="kb"></div></div>
<div class="klw"><h2><span class="en">Terms</span><span class="nl">Begrippen</span></h2>
<div class="kbalk"><input id="kq" type="search" autocomplete="off" placeholder="Search a term or law / Zoek een begrip of wet" aria-label="Search / Zoeken">
<div id="ks" role="group"><button type="button" data-s="alle" aria-pressed="true"><span class="en">All</span><span class="nl">Alle</span></button><button type="button" data-s="over" aria-pressed="false"><span class="en">Taken over</span><span class="nl">Overgenomen</span></button><button type="button" data-s="eigen" aria-pressed="false"><span class="en">Defined twice or more</span><span class="nl">Vaker gedefinieerd</span></button></div>
<span id="kt" aria-live="polite"></span></div>
<div id="kl"></div></div>
<p class="vb-meer" style="margin-top:28px"><a href="../verbanden/"><span class="en">All references between the laws</span><span class="nl">Alle verwijzingen tussen de wetten</span> →</a></p>
</section>
<script type="application/json" id="kaart-data">{data}</script><script>{js}</script>"""
    return kader(cfg, bijgewerkt, titel=f"{E(cfg['naam'])}: terms across the EU digital laws",
                 omschrijving="Which EU digital law takes which defined term from another act, and which terms several laws define separately: personal data, consumer, cybersecurity and more, with the definitions side by side.",
                 canonical="begrippen/", wortel="../", held=held, inhoud=inhoud, extra_kop=KAART_STIJL + "\n")

def werksetpagina(cfg, bijgewerkt):
    """Het verborgen overzicht: alleen via de link, niet op de startpagina of in de sitemap, met noindex."""
    ws = cfg.get("werkset", {})
    ls = werkset(cfg)
    regels, i = "", 0
    for g in ws.get("groepen", []):
        leden = [l for l in ls if l.get("groep") == g["id"]]
        if not leden:
            continue
        regels += f'<div class="groep"><span class="en">{E(g["en"])}</span><span class="nl">{E(g["nl"])}</span></div>'
        for l in leden:
            i += 1
            regels += regel(l, i).replace('href="', 'href="../', 1)
    held = """<p class="boven en">Work set · only via this link</p><p class="boven nl">Werkset · alleen via deze link</p>
<h1 class="en">eIDAS and the <em>business register</em>.</h1>
<h1 class="nl">eIDAS en het <em>handelsregister</em>.</h1>
<p class="sub en">The extended eIDAS reading version and the legislation around the business register. This page is not on the start page and not in search engines.</p>
<p class="sub nl">De uitgebreide eIDAS-leesversie en de wetgeving rond het handelsregister. Deze pagina staat niet op de startpagina en niet in zoekmachines.</p>"""
    # onder de lijst: de openbare site, in de vorm van 'En verder' op de startpagina (.meer), buiten .ix zodat de links niet als regel worden opgemaakt
    n = sum(1 for l in cfg["leesversies"] if l.get("onderdeel", "digitaal") == "digitaal")
    meer = ('<section class="wrap"><div class="meer ws-meer"><h3 class="en">Also on Readable Law</h3><h3 class="nl">Ook op Readable Law</h3>\n'
            f'<div><a href="../"><b class="en">All EU digital legislation</b><b class="nl">Alle digitale EU-wetgeving</b> →</a><br><span class="en">{n} reading versions on the public start page: GDPR, AI Act, NIS2, DSA and more.</span>'
            f'<span class="nl">{n} leesversies op de openbare startpagina: AVG, AI-verordening, NIS2, DSA en meer.</span></div>\n'
            '<div><a href="../begrippen/"><b class="en">Defined terms map</b><b class="nl">Begrippenkaart</b> →</a><br><span class="en">Which law borrows which defined term from another.</span>'
            '<span class="nl">Welke wet welk begrip uit een andere wet overneemt.</span></div>\n</div></section>')
    inhoud = (f'<section class="wrap ix"><h2><span class="en">Contents</span><span class="nl">Inhoud</span></h2>\n{regels}\n</section>\n'
              + meer)
    return kader(cfg, bijgewerkt, titel=f"{E(cfg['naam'])}: work set", omschrijving="Work set.",
                 canonical=f"{E(ws.get('map', 'werkset'))}/", wortel="../", held=held, inhoud=inhoud,
                 extra_kop=NOINDEX + "\n<style>.meer.ws-meer{border-top:0;margin-top:0;padding-top:0}</style>\n", nl_erbij=any(l.get("label") == "NL" for l in ls))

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
            zet_teller(pad, cfg, verborgen=l.get("onderdeel") == "werkset")
        else:
            print(f"Let op: {pad} bestaat niet (nog niet gebouwd)")
    lettertypen()
    import verwijzingen
    verwijzingen.main()   # site/verbanden.json: verwijzingen tussen de wetten, voor het chorddiagram
    import begrippen
    begrippen.main()      # site/begrippen.json: overgenomen en gedeelde begrippen, voor de begrippenkaart
    ws = os.path.join(SITE, cfg.get("werkset", {}).get("map", "werkset"))
    os.makedirs(ws, exist_ok=True)
    os.makedirs(os.path.join(SITE, "verbanden"), exist_ok=True)
    os.makedirs(os.path.join(SITE, "begrippen"), exist_ok=True)
    for pad, inh in ((os.path.join(SITE, "index.html"), startpagina(cfg, bijgewerkt)),
                     (os.path.join(SITE, "verbanden", "index.html"), verbandenpagina(cfg, bijgewerkt)),
                     (os.path.join(SITE, "begrippen", "index.html"), begrippenpagina(cfg, bijgewerkt)),
                     (os.path.join(ws, "index.html"), werksetpagina(cfg, bijgewerkt))):
        open(pad, "w", encoding="utf-8").write(inh)
        fouten = controle.controleer(pad)
        if fouten:
            sys.exit("\n".join("FOUT " + f for f in fouten))
    d = cfg["domein"]
    open(os.path.join(SITE, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: https://{d}/sitemap.xml\n")
    urls = [f"https://{d}/", f"https://{d}/verbanden/", f"https://{d}/begrippen/"] + [f"https://{d}/{l['map']}/" for l in openbaar(cfg)]   # de werkset niet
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
