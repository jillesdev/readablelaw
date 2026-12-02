# Leesversies

Leesbare versies van Europese wetgeving, met alle uitvoeringshandelingen, Engels en Nederlands naast elkaar. Alle wetteksten komen rechtstreeks van het Publicatiebureau van de EU (Cellar). GitHub bouwt de site elke week opnieuw en publiceert hem op GitHub Pages, onder readablelaw.eu. De domeinnamen staan bij TransIP.

## Opbouw

| Map of bestand | Wat |
|---|---|
| `bouw/` | De scripts die ophalen, omzetten en de pagina bouwen. Startpunt: `bouw/bouw_alles.py`. |
| `bouw/eidas.json` | Welke wetgeving: de basishandelingen, de hoofdtekst en de talen. |
| `bouw/duiding/` | Eigen duiding: overwegingen per artikel, open punten, tijdlijn, wijzigingslog (`stand.json`). |
| `bouw/interface/` | Sjabloon, opmaak en script van de pagina, plus de vaste gegevensblokken (`data/`). |
| `bouw/controle.py` | Laatste controle: stopt de bouw als er ETSI-tekst, een verwijzing naar een werkgever of een eigen pad in de pagina staat. |
| `bouw/site.py` | Startpagina, `robots.txt`, `sitemap.xml`, `CNAME` (eigen domein) en de bezoekersteller. |
| `site.json` | Domeinnaam, naam van de site, maker, GoatCounter-code en de lijst leesversies. |
| `stand/register.json` | Welke teksten en consolidaties de laatste bouw gebruikte. De workflow werkt dit bij; de geschiedenis in git laat zien wanneer er bij de bron iets veranderde. |
| `.github/workflows/bijwerken.yml` | Wekelijks ophalen, bouwen en publiceren op GitHub Pages. |

## Lokaal bouwen

```
pip install lxml beautifulsoup4
python3 bouw/bouw_alles.py --ophalen     # haalt alles op bij Cellar (2 tot 3 minuten)
python3 bouw/site.py
open site/index.html
```

Zonder `--ophalen` bouwt het script opnieuw uit de teksten die al in `bouw/alle/` staan.

## Eenmalig instellen

1. **GitHub.** De repository is openbaar: GitHub Pages is in het gratis abonnement alleen beschikbaar voor openbare repositories. Er staan geen geheimen in.
2. **GitHub Pages aanzetten.** *Settings > Pages > Build and deployment > Source: GitHub Actions.* Vul bij *Custom domain* `readablelaw.eu` in en zet *Enforce HTTPS* aan zodra GitHub het certificaat heeft aangemaakt.
3. **DNS bij TransIP voor readablelaw.eu.** Vier A-records voor `@` naar 185.199.108.153, 185.199.109.153, 185.199.110.153 en 185.199.111.153, vier AAAA-records naar 2606:50c0:8000::153, 2606:50c0:8001::153, 2606:50c0:8002::153 en 2606:50c0:8003::153, en een CNAME voor `www` naar `jillesdev.github.io.`.
4. **Domein verifiëren bij GitHub** (aanbevolen, voorkomt dat een ander het domein aan een eigen site koppelt). *Profiel > Settings > Pages > Add a domain*: GitHub geeft een TXT-record dat bij TransIP in de DNS komt.
5. **leesbarewetgeving.eu.** Stuurt door naar `https://readablelaw.eu/` via de aparte repository `jillesdev/leesbarewetgeving`: een eigen GitHub Pages-site met alleen een doorverwijspagina (`index.html` en `404.html`). De DNS van leesbarewetgeving.eu staat bij TransIP op dezelfde manier ingesteld als die van readablelaw.eu.
6. **GoatCounter.** Maak een gratis account op goatcounter.com, kies een code (bijvoorbeeld `readablelaw`) en zet die in `site.json` bij `goatcounter`. GoatCounter gebruikt geen cookies, dus een cookiemelding is niet nodig.
7. **Eerste publicatie.** Elke push naar `main` met een wijziging in `bouw/` of `site.json` bouwt en publiceert. Met de hand: *Actions > Bijwerken en publiceren > Run workflow*.

## Hoe het bijwerken werkt

- Elke maandag om 04:23 UTC haalt de workflow de lijst handelingen en alle teksten opnieuw op.
- Is er bij de bron iets veranderd (een nieuwe handeling, een nieuwe consolidatie, een rectificatie), dan legt de workflow `stand/register.json` vast en publiceert hij de site opnieuw.
- Is er niets veranderd, dan blijft de site zoals hij is.
- Bij elke wijziging in `bouw/` of `site.json` bouwt en publiceert de workflow ook.
- Gaat er iets mis, dan stuurt GitHub een mail. Het bouwverslag staat bij elke run onder *Summary*.
- GitHub zet een geplande workflow stil als er 60 dagen geen activiteit in de repository is geweest. Je krijgt daar vooraf een mail over. Eén klik op *Enable workflow* of een kleine commit zet hem weer aan.

## Wat met de hand blijft

- Een nieuwe handeling verschijnt vanzelf. De indeling per onderwerp, de koppeling met artikelen en de eigen duiding in `bouw/duiding/` moet je zelf aanvullen.
- Het wijzigingslog op de pagina (`bouw/duiding/stand.json`, soort *Regelgeving* en *Leesversie*) vul je zelf aan.
- Een nieuwe versie van de ARF neem je met de hand over in `bouw/interface/data/arf.json`.
- Nieuwe wetgeving toevoegen: een nieuw configuratiebestand naast `eidas.json` en een regel in `site.json`. De scripts zijn nu nog op eIDAS ingericht. Dat gaat pas algemeen werken bij de tweede leesversie.
