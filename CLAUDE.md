# Readable Law (leesversies)

Leesbare versies van wetgeving op https://readablelaw.eu: de actuele tekst, wijzigingen gemarkeerd, uitvoeringshandelingen en toelichtingen bij het artikel, Engels en Nederlands naast elkaar. Doel: het lezen van wetgeving leuker en overzichtelijker maken, eerst voor collega's van de maker (Jilles Verweij), daarna voor iedereen. Doelgroep: juristen en beleidsmedewerkers, en IT-architecten en developers (zie `PRODUCT.md`).

## Waar wat staat

- `README.md`: hoe de site werkt (opbouw, twee soorten leesversies, functies, eigen consolidatie, toelichtingen, bijwerken). Openbaar.
- `PRODUCT.md`: voor wie de site is, wat die belooft en de vaste grenzen. Openbaar.
- `Plan.md`: de onderwerpen waaraan we werken, hoogstens drie, elk met doel, grenzen en "klaar als". Lees dit aan het begin van elke sessie. Staat niet in git.
- `Werknotitie.md`: stand van zaken, open punten, keuzes en accounts. Lees deze aan het begin van elke sessie. Werk aan het eind **Stand nu** bij (overschrijven). Staat niet in git.
- `Verloop.md`: de geschiedenis. Niet standaard lezen: alleen gericht zoeken als de geschiedenis ertoe doet. Voeg aan het eind van een sessie onderaan een regel toe, met datum. Staat niet in git.
- `Andere sites.md`: vergelijking met andere sites (december 2026). Alleen lezen als dat nodig is. Staat niet in git.
- Een nieuwe functie of werkwijze komt in de README, een keuze of tussenstand in de Werknotitie.

## Harde regels

1. **Openbaar.** De repository en de site zijn openbaar. Geen enkel spoor naar de werkgever van de maker: niet in pagina's, commits, README of code. De verboden termen staan in `VERBODEN` in `bouw/controle.py`. Alleen in de wettekst zelf mag de werkgever voorkomen (`--wettekst`, nu alleen bij het Handelsregister). Geen geheimen of tokens in de repository.
2. **De eigen werkdocumenten nooit committen**: `Werknotitie.md`, `Plan.md`, `Verloop.md` en `Andere sites.md`. Ze staan in `.gitignore` en dat blijft zo.
3. **Geen ETSI-tekst**, alleen nummer, titel en link naar etsi.org (auteursrecht). ARF-tekst mag, onder CC BY 4.0 met naamsvermelding.
4. **eIDAS blijft gelijk.** Na elke wijziging in de gedeelde bouwstraat (`bouwen.py`, `omzetten.py`, `koppelen.py`, `markeren.py`, `ophalen.py`, `eu_wetgeving.py`, `celex_nazoeken.py`, `links.py`, `verwezen_vanuit.py`, `definities.py` met `definities.json`, `definities_eidas.py`) bouw je eIDAS opnieuw en vergelijk je `site/eidas/index.html` byte voor byte met de versie van vóór de wijziging. Een verschil is alleen goed als het bedoeld is, en dan meld je het.
5. **Twee interfaces gelijk houden.** eIDAS (`bouw/interface/`) en de algemene lezer (`bouw/lezer/`) delen huisstijl, kopbalk en opmaak. Een wijziging in de een pas je in de ander mee aan, of je meldt waarom niet. Wat beide nodig hebben (kleuren, thema, taal, zijpaneel, definitiepopup, wisselmenu, kopbalkknoppen) staat in `bouw/gedeeld/`; de startpagina leest het palet daar ook; zet het daar en niet opnieuw in een van beide. Let op: de gedeelde opmaak staat vóór de eigen opmaak, dus een eigen regel met dezelfde specificiteit wint.
6. **Altijd de nieuwste tekst**, ook als die pas later van toepassing wordt. Een eigen consolidatie heet nooit officieel: de lezer meldt het en heeft een vinkje voor alleen de officiële tekst.
7. **Bronnen.** EU-wetgeving komt van het Publicatiebureau (Cellar), niet van EUR-Lex. Nederlandse wetgeving komt uit het Basiswettenbestand (repository.officiele-overheidspublicaties.nl). Toelichtingen komen uit de officiële bekendmakingen (SRU van repository.overheid.nl).

## Bouwen en testen

```
.venv/bin/python bouw/bouw_alles.py              # bouwt uit de teksten die al lokaal staan
.venv/bin/python bouw/bouw_alles.py --ophalen    # haalt eerst alles op bij de bronnen (enkele minuten)
.venv/bin/python bouw/lezer/bouw_lezer.py aml    # één leesversie van de algemene lezer
.venv/bin/python bouw/site.py                    # startpagina, robots.txt, sitemap, CNAME
.venv/bin/python bouw/test_omzetten.py          # lastige gevallen van de omzetting (draait ook in bouw_alles.py)
.venv/bin/python bouw/test_leesversies.py        # controle van de gebouwde site; --eidas OUD.html voor regel 4
.venv/bin/python bouw/test_tekst.py              # tekst van elke leesversie woord voor woord tegen de bron
.venv/bin/python bouw/test_uitvoeringshandelingen.py [MAP]   # elke uitvoeringshandeling bij een artikel tegen haar aanhef, beide richtingen
.venv/bin/python bouw/test_browser.py [MAP]      # elke pagina in de browser (Playwright, lokaal met Chrome), 8 minuten; --deel 1/4 tot en met 4/4 kan tegelijk
.venv/bin/python bouw/test_verdeling.py          # zit elke pagina in precies een taak van de workflow
.venv/bin/python bouw/test_links.py [MAP]        # elke link: juiste wet en juist artikel; --stand legt het aantal links opnieuw vast
.venv/bin/python bouw/test_definities.py [MAP]   # elk begrip met een stippellijn: geldt die definitie daar
.venv/bin/python bouw/test_etsi.py [MAP] [--links] [--iso PAD]   # elke norm, versie en vindplaats tegen de bron; --links vraagt elk adres op (niet bij iso.org), --iso PAD vergelijkt met het bestand van ISO
python3 -m http.server 8765 --bind 127.0.0.1 -d site   # bekijken op http://localhost:8765
```

- De bouw vraagt Python 3.12, net als de workflow. De systeem-`python3` van de Mac is 3.9 en werkt niet. `.venv` (niet in git) heeft Python 3.12 met lxml, beautifulsoup4 en playwright. Ontbreekt die: `brew install python@3.12 && python3.12 -m venv .venv && .venv/bin/pip install lxml beautifulsoup4 playwright`.

- De opgehaalde teksten staan in `bouw/alle/` en `bouw/alle-<naam>/` en zijn niet in git. Ontbreken ze, bouw dan één keer met `--ophalen`.
- Elke bouw eindigt met `controle.py`. Een bouw die daar stopt, gaat niet online. Los de oorzaak op en zet de controle nooit uit.
- Bekijk een wijziging in de lezer in Engels, Nederlands en EN+NL, op desktop en op telefoonbreedte (390 px), in licht en donker. Bekijk het resultaat zelf voordat je zegt dat het klaar is.
- Lees het bouwverslag op regels met **LET OP**: daar staan onderdelen die niet automatisch zijn verwerkt.
- Na een wijziging in de bouwstraat: draai `test_leesversies.py`, `test_links.py` en `test_definities.py`. De laatste twee gebruiken bewust niet de herkenning van `links.py` en `definities.py`, zodat ze elkaars fouten zien. Een fout die je oplost, krijgt een geval in `test_omzetten.py`, zodat hij niet terugkomt.

## Git en publiceren

- `main` is wat online staat. Aan een onderwerp uit `Plan.md` werk je lokaal op een eigen branch, `onderwerp/<naam>`. Kleine reparaties mogen op `main`. Een push naar `main` met een wijziging in `bouw/`, `site.json` of `.github/workflows/` start de workflow `bijwerken.yml`. Die bouwt uit de cache en publiceert op GitHub Pages. Elke maandag om 04:23 UTC haalt de workflow de bronnen op.
- De workflow legt zelf `stand/` vast. Haal daarom altijd eerst binnen: `git pull --rebase`, dan `git push`.
- Commit alleen de bestanden die bij de wijziging horen, met naam genoemd. Nooit `git add -A` of `git add .`.
- Op een onderwerpbranch commit je zonder te vragen. Samenvoegen met `main` en pushen doe je pas als Jilles "publiceer" zegt. Op `main` commit en push je pas als Jilles daarom vraagt of het voorstel goedkeurt. Een onderwerpbranch push je niet. Commitberichten in het Nederlands, kort en beschrijvend.
- Na een push: controleer de run (met `gh run list` en `gh run view` als de GitHub CLI is geïnstalleerd, anders vraag je Jilles het verslag te bekijken). Bij een mislukte run lees je eerst het verslag voordat je iets verandert.
- Het token voor pushen ("push readablelaw") verloopt op 1 december 2027. Zie de Werknotitie.

## Werkwijze en toon

- Eén sessie per onderwerp uit `Plan.md`. Staan de keuzes van een onderwerp in `Plan.md` onder "Keuzes", dan werk je het uit volgens "Werken met agents". Zo niet, maak dan eerst een plan en begin pas na akkoord van Jilles. Staat een wens niet in `Plan.md`, meld dat dan voordat je begint. Kleine reparaties mogen zonder.
- Brainstormen gebeurt in het Claude-project "Readable Law", niet hier. Dat project kan deze sessie niet zien: wat het moet weten, staat in de bestanden hierboven.
- `--bind 127.0.0.1` houdt de lokale server onbereikbaar voor andere apparaten. Laat het alleen weg om op een telefoon te testen, op een vertrouwd netwerk. Stop de server aan het eind van de sessie.
- Communicatie in het Nederlands, beknopt, conclusie voorop. Geen opsomming van stappen achteraf.
- Teksten op de site zijn tweetalig (Engels en Nederlands). EU-documenten zijn standaard Engels.
- Datums voluit: 4 december 2026.
- Bij een ontwerp- of inrichtingskeuze die niet in `Plan.md` staat en niet past in een bestaand patroon: eerst de opties naast elkaar laten zien (bijvoorbeeld als schermafbeeldingen), dan pas bouwen.
- Werk de README, de Werknotitie en `Verloop.md` bij in dezelfde sessie als de wijziging. Is een onderwerp klaar, haal het dan uit `Plan.md`.
- Twijfel over wat de wet zegt of wat een bron bedoelt: melden en voorleggen, niet gokken. Bij het werken met agents betekent dat: niet tonen en in het verslag zetten.

## Werken met agents

Voor een onderwerp waarvan de keuzes in `Plan.md` staan. De hoofdsessie is de hoofdagent en stuurt `bouwer` en `tester` aan (`.claude/agents/`, niet in git).

1. **Begin.** `git status` moet schoon zijn, op de bekende losse bestanden na (`.github/hooks/`, `bouw/naast/`, `bouw/test_naast.js`). Haal `main` binnen en maak de branch. Bewaar een kopie van de gebouwde `site/` onder `/tmp` om mee te vergelijken.
2. **Verdeel** het onderwerp in kleine opdrachten met elk een eigen "klaar als". Eén bouwer tegelijk, in deze map en niet in een worktree: de opgehaalde teksten staan niet in git en ontbreken daar.
3. **Bouwen, dan testen.** Na elke opdracht controleert de tester. Bij "Afgekeurd" gaat het terug naar de bouwer, hoogstens drie keer. Daarna haal je dat deel eruit en meld je het.
4. **Zelf kiezen.** Kleine, omkeerbare keuzes maak je zelf: de eenvoudigste oplossing die past bij wat er is. Noteer ze voor het verslag. Vraag tussendoor niets aan Jilles.
5. **Wel stoppen** bij: een harde regel die in de weg zit, tekst van een wet die zou veranderen, een nieuwe dienst, kosten of een account, of iets wat niet terug te draaien is. Maak de rest van het onderwerp wel af.
6. **Slot.** Werk README, Werknotitie en `Verloop.md` bij. Geef een verslag van hoogstens één scherm: wat is er nu, wat vond de tester, welke keuzes maakte je zelf, wat bleef open, waar kan Jilles het bekijken. Vraag dan alleen: "Publiceren?"
7. **Na "publiceer".** Voeg samen, push, controleer de run en bekijk de site online. Gaat de run mis, dan blijft de vorige versie staan. Lees het verslag en meld het.
