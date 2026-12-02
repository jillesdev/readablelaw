#!/usr/bin/env python3
"""Stelt de map site/ samen rond de gebouwde leesversies.

Gebruik: python3 bouw/site.py   (vanuit de hoofdmap, na bouw_alles.py)
Leest site.json en schrijft site/index.html (startpagina), site/robots.txt, site/sitemap.xml
en site/CNAME (het eigen domein voor GitHub Pages). Zet in elke leesversie (site/<map>/index.html) de bezoekersteller van
GoatCounter als in site.json een code staat.
"""
import datetime, html, json, os, re

HOOFD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(HOOFD, "site")
TELLER_MARK = "<!--teller-->"

def teller(cfg):
    code = (cfg.get("goatcounter") or "").strip()
    if not code:
        return ""
    return (f'{TELLER_MARK}<script data-goatcounter="https://{html.escape(code)}.goatcounter.com/count" '
            f'async src="//gc.zgo.at/count.js"></script>')

def zet_teller(pad, cfg):
    t = open(pad, encoding="utf-8").read()
    t = re.sub(re.escape(TELLER_MARK) + r"<script[^>]*></script>", "", t)
    stuk = teller(cfg)
    if stuk:
        t = t.replace("</head>", stuk + "\n</head>", 1)
    open(pad, "w", encoding="utf-8").write(t)

STIJL = """
:root{--ink:#1d2330;--mute:#5d6576;--line:#e2e5ea;--bg:#fbfbfa;--acc:#2f5fb3}
@media (prefers-color-scheme:dark){:root{--ink:#e7e9ee;--mute:#a0a7b5;--line:#2c313b;--bg:#15181d;--acc:#94b3ef}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:720px;margin:0 auto;padding:56px 24px 40px}
h1{font-size:30px;margin:0 0 6px;letter-spacing:-.01em}.sub{color:var(--mute);margin:0 0 36px}
.taal{float:right;font-size:14px}.taal a{color:var(--mute);margin-left:10px}.taal a.on{color:var(--ink);font-weight:600;text-decoration:none}
a{color:var(--acc)}.kaart{display:block;border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin:0 0 14px;text-decoration:none;color:inherit}
.kaart:hover{border-color:var(--acc)}.kaart b{font-size:20px;color:var(--acc)}.kaart p{margin:6px 0 0;color:var(--mute)}
footer{border-top:1px solid var(--line);margin-top:48px;padding-top:16px;font-size:14px;color:var(--mute)}
[lang=nl] .en,[lang=en] .nl{display:none}
"""

MAANDEN = {
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
}

def datum(iso, taal):
    """2026-12-02 wordt '2 december 2026' (nl) of '2 December 2026' (en)."""
    j, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {MAANDEN[taal][m - 1]} {j}"

def startpagina(cfg, bijgewerkt):
    kaarten = "".join(
        f'<a class="kaart" href="{html.escape(l["map"])}/"><b>{html.escape(l["titel"])}</b>'
        f'<p class="en">{html.escape(l["en"])}</p><p class="nl">{html.escape(l["nl"])}</p></a>'
        for l in cfg["leesversies"])
    naam, maker = html.escape(cfg["naam"]), html.escape(cfg.get("maker", ""))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{naam}</title>
<meta name="description" content="Readable versions of EU legislation with all implementing acts, English and Dutch side by side, updated weekly from the Publications Office of the EU.">
<link rel="canonical" href="https://{html.escape(cfg['domein'])}/">
<style>{STIJL}</style>
</head>
<body>
<main>
<div class="taal"><a href="#" data-l="en">English</a><a href="#" data-l="nl">Nederlands</a></div>
<h1>{naam}</h1>
<p class="sub en">EU legislation as a readable text, with the implementing acts and their amendments, in English and Dutch. Updated weekly from the Publications Office of the European Union.</p>
<p class="sub nl">Europese wetgeving als leesbare tekst, met de uitvoeringshandelingen en hun wijzigingen, in het Engels en het Nederlands. Wekelijks bijgewerkt vanuit het Publicatiebureau van de Europese Unie.</p>
{kaarten}
<footer>
<p class="en">Texts: Publications Office of the European Union (Cellar), © European Union, reused under Decision 2011/833/EU. Last checked on {datum(bijgewerkt, "en")}.{' Made by ' + maker + '.' if maker else ''}</p>
<p class="nl">Teksten: Publicatiebureau van de Europese Unie (Cellar), © Europese Unie, hergebruikt volgens Besluit 2011/833/EU. Laatst gecontroleerd op {datum(bijgewerkt, "nl")}.{' Gemaakt door ' + maker + '.' if maker else ''}</p>
</footer>
</main>
<script>
(function(){{
  var pref = 'en';
  try {{ pref = localStorage.getItem('taal') || ((navigator.language || '').toLowerCase().indexOf('nl') === 0 ? 'nl' : 'en'); }} catch (e) {{}}
  function zet(l){{ document.documentElement.lang = l; document.querySelectorAll('.taal a').forEach(function(a){{ a.classList.toggle('on', a.dataset.l === l); }}); try {{ localStorage.setItem('taal', l); }} catch (e) {{}} }}
  document.querySelectorAll('.taal a').forEach(function(a){{ a.addEventListener('click', function(e){{ e.preventDefault(); zet(a.dataset.l); }}); }});
  zet(pref);
}})();
</script>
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
    open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(startpagina(cfg, bijgewerkt))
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
