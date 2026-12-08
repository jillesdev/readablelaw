# Leesversies

Leesbare versies van Europese wetgeving, met alle uitvoeringshandelingen, Engels en Nederlands naast elkaar. Alle wetteksten komen rechtstreeks van het Publicatiebureau van de EU (Cellar). GitHub bouwt de site elke week opnieuw en publiceert hem op GitHub Pages, onder readablelaw.eu. De domeinnamen staan bij TransIP.

## Opbouw

| Map of bestand | Wat |
|---|---|
| `bouw/` | De scripts die ophalen, omzetten en de pagina bouwen. Startpunt: `bouw/bouw_alles.py`. |
| `bouw/eidas.json` | Welke wetgeving: de basishandelingen, de hoofdtekst en de talen. |
| `bouw/duiding/` | Eigen duiding: overwegingen per artikel, open punten, tijdlijn, wijzigingslog (`stand.json`). |
| `bouw/gedeeld/` | Wat de eIDAS-pagina en de algemene lezer delen: `gedeeld.css` en `gedeeld.js` (thema, taal van de wettekst, zijpaneel, definitiepopup, wisselmenu, sneltoets `/`) en `gedeeld.py`, dat ze bij het bouwen in beide pagina's zet, samen met de lijst leesversies uit `site.json`. |
| `bouw/interface/` | Sjabloon, opmaak en script van de pagina, plus de vaste gegevensblokken (`data/`). |
| `bouw/lezer/` | De algemene lezer voor alle wetgeving behalve eIDAS: `bouw_lezer.py` (bouwt één leesversie van ophalen tot controle), `naar_lezer.py` (gegevensblok, plus indeling, titel en overwegingen uit het Publicatieblad), `template.html`, `lezer.css` en `lezer.js`. |
| `bouw/wetten/` | Eén configuratie per leesversie van de algemene lezer: basishandelingen, hoofdtekst, extra hoofdteksten (`ook`), korte namen (`kort`), titel en ingangen. Voorbeeld: `aml.json`. |
| `bouw/controle.py` | Laatste controle: stopt de bouw als er ETSI-tekst, een verwijzing naar een werkgever of een eigen pad in de pagina staat. |
| `bouw/site.py` | Startpagina (digitale EU-wetgeving per thema), werkset (`site/werkset/`), `robots.txt`, `sitemap.xml`, `CNAME` (eigen domein), de bezoekersteller en `noindex` voor de werkset. |
| `site.json` | Domeinnaam, naam van de site, maker, GoatCounter-code, de thema's, de werkset en de lijst leesversies (zie *Onderdelen van de site*). |
| `stand/` | Welke teksten en consolidaties de laatste bouw gebruikte: `register.json` voor eIDAS, `<naam>.json` voor de andere leesversies. De workflow werkt dit bij; de geschiedenis in git laat zien wanneer er bij de bron iets veranderde. |
| `.github/workflows/bijwerken.yml` | Wekelijks ophalen, bouwen en publiceren op GitHub Pages. |

## Onderdelen van de site

Sinds 7 december 2026 heeft de site twee onderdelen. Elke leesversie in `site.json` heeft een veld `onderdeel`.

| | Digitale EU-wetgeving (`"digitaal"`, standaard) | Werkset (`"werkset"`) |
|---|---|---|
| Voor wie | Iedereen | Collega's, alleen via de link |
| Overzicht | De startpagina: thema's (veld `thema`, lijst `themas` in `site.json`) met per thema de wetten | `site/werkset/`: groepen (veld `groep`, lijst `werkset.groepen`) als genummerde lijst |
| Vindbaar | In de sitemap | Niet op de startpagina, niet in de sitemap, `noindex` op het overzicht en op elke leesversie |
| Leesversies | AVG, Data Act, DGA, EHDS, AI-verordening, NIS2, CRA, Cybersecurity Act, DORA, DSA, DMA, EMFA, Toegankelijkheidsrichtlijn, eIDAS (algemene lezer, map `eidas-regulation`) | eIDAS uitgebreid (`eidas`), Handelsregister, Antiwitwas, Vennootschapsrecht |

- **Wisselmenu en terugknop** tonen alleen het eigen onderdeel. De knop naar het overzicht gaat naar de startpagina of naar de werkset (`gedeeld.site`, `RL` zet de link bij het laden).
- **Verwijzingen tussen wetten** gaan vanuit een openbare leesversie nooit naar de werkset. Een verwijzing naar eIDAS gaat daar naar de openbare eIDAS-leesversie, vanuit de werkset naar de uitgebreide (`andere_leesversies` in `bouw_lezer.py`).
- **Nieuwe wet erbij:** een configuratie in `bouw/wetten/`, een regel in `site.json` met `onderdeel`, `thema` (of `groep`), titels, omschrijving en `soort`. De kleur volgt het thema.
- **Namen.** De Nederlandse naam volgt de korte titel in de verordening zelf of de naam van de Nederlandse uitvoeringswet. Gebruiken Rijksoverheid en toezichthouders vooral de Engelse naam, dan staat de afkorting erachter, bijvoorbeeld "Digitaledienstenverordening (DSA)".
- **Kleuren.** Vijf themakleuren: blauw, paars, groen, oranje en rood (`--red`, sinds 7 december 2026).

## Twee soorten leesversies

Besloten op 3 december 2026. De site kent twee soorten leesversies. Ze delen de bouwstraat, maar niet de interface.

| | eIDAS | Alle andere wetgeving |
|---|---|---|
| Interface | De rijke eIDAS-interface in `bouw/interface/` | De algemene lezer in `bouw/lezer/` |
| Extra's | ARF, ETSI-normen, Termijnen, Overzicht, eigen duiding per artikel | Geen eigen duiding. Wel: zoeken, begrippenlijst, "Verwezen vanuit", wisselknop tussen wetten en wijzigingen tonen (zie *Functies van de algemene lezer*) |
| Configuratie | `bouw/eidas.json` | Eén bestand per leesversie in `bouw/wetten/`, bijvoorbeeld `bouw/wetten/aml.json` |
| Bron | Cellar | Cellar (EU-wetgeving) of het Basiswettenbestand van overheid.nl (Nederlandse wetgeving, `"bron": "bwb"`, via `ophalen_bwb.py` en `lezer/naar_lezer_bwb.py`) |
| Bouwen | `bouw_alles.py`, eIDAS-deel | `bouw_alles.py`, via `bouw/lezer/bouw_lezer.py` |

**Gedeeld:** de onderdelen in `bouw/gedeeld/` (zie *Gedeelde interface*), ophalen bij Cellar (`ophalen.py`, `eu_wetgeving.py`), omzetten naar artikelen en leden in het Engels en Nederlands (`bouwen.py`, `omzetten.py`, `koppelen.py`, `markeren.py`), de controle (`controle.py`), de startpagina, de lettertypen in `site/fonts/` en de huisstijl (kleuren, kopbalk met de link naar de startpagina).

**Waarom.** De eIDAS-interface hangt af van eigen duiding en van gegevens uit de oorspronkelijke, met de hand gemaakte versie. Die interface algemeen maken is veel werk en raakt telkens de eIDAS-versie, die goed werkt. Een aparte, slankere lezer is sneller klaar en zonder risico voor eIDAS. Ook het Handelsregister gaat die lezer gebruiken, met teksten van overheid.nl in plaats van Cellar.

**Prijs.** Twee interfaces om te onderhouden. Houd die twee daarom zoveel mogelijk gelijk. Wat beide nodig hebben, staat sinds 7 december 2026 één keer in `bouw/gedeeld/` (zie *Gedeelde interface*). De rest van de kopbalk en de opmaak moet nog op twee plekken.

**Later één regime.** Als de algemene lezer volwassen is, kunnen de eIDAS-extra's er als losse modules bij komen (tijdlijn, eigen duiding, verwante documenten). Dan kan eIDAS overstappen en blijft er één interface over. Dat is ook de weg als een andere wet zo'n extra nodig heeft.

## Functies van de algemene lezer

Toegevoegd op 3 december 2026. Alles zit in `bouw/lezer/lezer.js` en `lezer.css`; `naar_lezer.py` levert de gegevens.

- **Zoeken.** Het zoekveld in de kopbalk zoekt in de tekst van het open tabblad, markeert alle treffers en telt ze. Enter gaat naar de volgende treffer, Shift+Enter naar de vorige, Esc wist. Filteren gebeurt alleen met de knop "Alleen artikelen met treffer". Sinds 7 december 2026 zoekt de eIDAS-pagina op dezelfde manier (daarvoor verborg die de artikelen zonder treffer meteen). Een artikelnummer (bijvoorbeeld `62` of `13a`) springt direct naar dat artikel.
- **Citeren.** Sinds 7 december 2026 ook in de lezer, met hetzelfde venster als op de eIDAS-pagina: wijs een lid of definitie aan en klik op het aanhalingsteken onder het nummer. Je kiest een notatie, eventueel een onderdeel, en of de tekst erbij moet; de keuze geldt voor de hele site. EU-wetgeving: kort ("artikel 51 lid 1 onder a AMLR"), officieel Nederlands ("artikel 51, lid 1, punt a), van Verordening (EU) 2024/1624") en Engels ("Article 51(1), point (a), of Regulation (EU) 2024/1624"). Nederlandse wetgeving: kort ("art. 18 lid 1 onderdeel a Hrw", zoals de Leidraad voor juridische auteurs 2025) en officieel volgens de Aanwijzingen voor de regelgeving ("artikel 18, eerste lid, onderdeel a, van de Handelsregisterwet 2007"); geen Engelse notatie, want er is geen officiële Engelse titel. De korte notatie gebruikt de korte naam alleen als die gangbaar is (één woord, zoals Hrw, Hrb, AMLR); anders de citeertitel, of bij een EU-handeling zonder korte naam "richtlijn 2017/1132".
- **Begrippenlijst.** Boven de tekst een opklapbare lijst van alle gedefinieerde begrippen van de handeling, met de definitie. Een klik gaat naar het definitieartikel.
- **Verwezen vanuit.** Bij elk artikel een knop met de artikelen die ernaar verwijzen, ook vanuit de andere handelingen in dezelfde leesversie. Sinds 6 december 2026 in het zijpaneel rechts, zoals op de eIDAS-pagina: per handeling gegroepeerd, met titel en het stuk tekst waarin de verwijzing staat.
- **Begrippen.** Een gedefinieerd begrip heeft een stippellijn. Wie er met de muis op wijst, ziet de definitie (op een aanraakscherm: tikken), met een link naar de vindplaats. Zo werkt het ook op de eIDAS-pagina. Ook enkelvoud en meervoud van een begrip krijgen de stippellijn ("online platforms" bij "online platform", "bevoegde autoriteiten" bij "bevoegde autoriteit"), zoals op de eIDAS-pagina: `termVormen` in `lezer.js` buigt het hoofdwoord (het laatste woord vóór het eerste voorzetsel, anders het laatste woord) en in het Nederlands ook het bijvoeglijk naamwoord ervoor (met en zonder -e). Woorden als data, means en gegevens blijven ongebogen; een vorm die zelf een begrip is, blijft bij dat begrip. Getest in `bouw/test_vormen.js` (node, via `test_omzetten.py`). Herkend worden definities als eigen punt van het definitieartikel (genummerd met cijfers of, zoals in de DSA, met letters), en binnen een alinea of lid in elk artikel of elke bijlage met de titel "Definitions" of de zin "the following definitions (shall) apply": als punt (EHDS, artikel 2), met het nummer in de tekst ("(1) ‘…’", "1) „…”", "1. „…”") of zonder nummer. Dan wijst de link naar het lid of de eenheid.
- **Wisselknop.** De naam van de wet in de kopbalk opent een menu met alle leesversies van de site.
- **Verbanden tussen de wetten.** Sinds 7 december 2026 maakt `bouw/verwijzingen.py` (draait in `site.py`) de verwijzingstabel `site/verbanden.json`: welke wet (handeling, artikel) naar welke andere wet op de site verwijst, met het genoemde artikel als dat in de tekst staat en of het om een begrip van elders gaat ("as defined in"). Alleen openbare leesversies, alleen de Engelse tekst van artikelen en bijlagen; een verwijzing naar een uitvoeringshandeling telt voor de wet waar die bij hoort. De startpagina toont daaruit een chorddiagram (`bouw/verbanden.js`), alleen met verwijzingen vanuit de hoofdteksten (anders tellen bijvoorbeeld de ECB-besluiten bij de AVG mee). Aanwijzen toont de verbanden van één wet, een klik opent de wet; onder 640 px staat er een lijst met de meest genoemde wetten. De korte namen op de ring staan in `site.json` (`afk`, en/nl). `test_leesversies.py` meldt het als het aantal verwijzingen onder `MIN_VERWIJZINGEN` zakt. Onder het diagram staat een link naar `site/verbanden/` (`verbandenpagina` in `site.py`, script `bouw/matrix.js`): een matrix met rijen voor de verwijzende en kolommen voor de genoemde wet; een klik op een cel toont de artikelen (per verwijzend artikel de genoemde artikelen, "begrip" bij een definitie van elders). Onder 700 px een lijst per wet. In de lezer opent de knop "Verbonden wetten" in de vaste knoppenbalk (naast Markering en Definities) een zijpaneel met dezelfde gegevens voor die wet: "verwijst naar" en "genoemd door", per wet in te klappen, met links naar beide artikelen (`toonVerbonden` in `lezer.js`, laadt `verbanden.json` pas bij een klik; niet in de werkset en niet op de eIDAS-pagina).
- **Rectificaties.** Sinds 8 december 2026 toont de lezer ook rectificaties (►C1 in de geconsolideerde tekst, soort `C`), zoals de eIDAS-pagina: een paarse streep, het label "Gerectificeerd" bij het artikel, in de inhoudsopgave een paarse stip en teller, en met "Wijzigingen tonen" de oude tekst doorgestreept. Een artikel met alleen rectificaties heeft `st` "C" (`naar_lezer.py`). Bij de AVG zijn dat de enige wijzigingen.
- **Inhoudsopgave loopt mee.** Sinds 8 december 2026 markeert de inhoudsopgave het artikel dat bovenin het beeld staat (`tocVolgen`, IntersectionObserver) en opent het hoofdstuk en de afdeling eromheen, zoals de eIDAS-pagina (`tocnav.js`). Groepen die vanzelf opengingen, gaan weer dicht als je verder leest; wat je zelf openklikt blijft open, en een groep rond het artikel die je dichtklikt blijft dicht tot je een ander deel leest.
- **Begrippenkaart.** Sinds 8 december 2026 maakt `bouw/begrippen.py` (draait in `site.py`, na `verwijzingen.py`) `site/begrippen.json`: welke definitie in de hoofdtekst van een wet haar betekenis ontleent aan een andere handeling ("as defined in", "within the meaning of", "has the meaning given in"; "referred to in" heet op de kaart "verwijst naar"), en welke begrippen meer wetten elk zelf definiëren. Begrippen komen uit de lijst die `begrippen_van` maakt; gelijke begrippen worden herkend aan de Engelse term (kleine letters), met enkelvoud en meervoud samen (`sleutel` en `enkelvoud` in `begrippen.py`: elk woord terug naar het enkelvoud, "bodies" wordt "body"; woorden op -ss, -us, -is, -ics en een paar vaste woorden als "data" en "means" blijven staan). De kaart toont de vorm die de meeste wetten gebruiken (bij gelijkspel het enkelvoud) en in het Engels de andere vorm eronder ("also: …"); zoeken en een link met de andere vorm vinden het begrip ook. Staat de bronwet op de site en klopt artikel en punt, dan linkt de overgenomen definitie naar de definitie in de bronwet. De pagina `site/begrippen/` (`begrippenpagina` in `site.py`, script `bouw/kaart.js`) toont de bronnen waaruit het vaakst wordt overgenomen (klik: filter) en een doorzoekbare lijst met per begrip de definities onder elkaar, met filters "Overgenomen" en "Vaker gedefinieerd". `#personal-data` in de URL opent dat begrip. Link vanaf de startpagina onder het chorddiagram en in de sitemap. In de lezer toont de definitiepopup (`elders` in `lezer.js`) bij een definitie uit de hoofdtekst "Overgenomen uit" met link naar de bron, "Ook gedefinieerd in" met de andere wetten (maximaal vijf, daarna "+n meer") en een link naar het begrip op de kaart. `begrippen.json` laadt bij de eerste popup; de open popup tekent zich daarna opnieuw. Niet in de werkset en niet op de eIDAS-pagina (regel 5: daar staan geen gegevens voor, de kaart dekt alleen openbare leesversies).
- **Tabellen en tussenkoppen.** Sinds 8 december 2026 toont de algemene lezer gegevenstabellen uit de bron als tabel (concordantietabellen, de datasettabellen van de HVD-verordening), met samengevoegde cellen en alinea's in een cel op een eigen regel; de eerste rij is de kop, brede tabellen scrollen opzij. Op de telefoon (onder 720 px) krijgen de kolommen een gelijke breedte (`table-layout: fixed`, minstens 6,5em per kolom; `tabelHtml` geeft het aantal kolommen mee als `--k`), worden lange woorden afgebroken en toont een schaduw aan de zijkant dat de tabel verder gaat. Ook lange woorden in artikelkoppen worden daar afgebroken, zodat de pagina niet breder wordt dan het scherm. In een tabel staan geen links naar artikelen (in een concordantietabel gaat de linkerkolom over een andere handeling). Tussenkoppen in bijlagen ("1.1. Datasets in scope") staan vet. `omzetten.py` doet dit alleen met `TABELLEN` (gezet door `bouwen.py --afbeeldingen`), zodat eIDAS gelijk blijft; `naar_lezer.py` geeft `tabel`, `spans` en `kop` door. Een meerdelig nummer (6.7.3) staat als "6.7.3." voor de tekst, niet als "(6.7.3)".
- **Afbeeldingen.** Sinds 7 december 2026 toont de algemene lezer de afbeeldingen uit het Publicatieblad (keurmerken, formules, zegels, schema's). Ze staan in de bron als base64; `omzetten.py` slaat ze op als bestand (naam = hash van de inhoud) en zet een teken in de tekst, met de breedte uit de bron. Dat gebeurt alleen als `bouwen.py --afbeeldingen` draait (de algemene lezer), zodat eIDAS gelijk blijft. `bouw_lezer.py` kopieert de gebruikte afbeeldingen naar `site/<map>/img/`; een klik opent de afbeelding op ware grootte. De eIDAS-pagina toont nog geen afbeeldingen.
- **Handelingen.** Sinds 7 december 2026: bovenin een knop per hoofdtekst (`hoofd`, ook die uit `ook`). Is er één andere handeling, dan is dat ook een knop. Zijn het er meer, dan staan ze in één menu (knop "Uitvoeringshandelingen", of "Wijzigingen" als het alleen wijzigingsbesluiten zijn), ingedeeld naar soort (uitvoeringsverordeningen, uitvoeringsbesluiten, gedelegeerde handelingen, wijzigingen), met per handeling het nummer en een kort onderwerp, en vanaf elf handelingen een zoekveld (zoekt ook in de volledige titel). Is een handeling uit het menu open, dan staat die op de knop. Het korte onderwerp haalt `naar_lezer.py` (`onderwerp`) bij het bouwen uit de titel (het deel na "as regards", "wat betreft", "inzake" enz.); een eigen onderwerp kan in de configuratie van de wet: `"onderwerp": {"CELEX": {"en": "...", "nl": "..."}}`. Alleen in de algemene lezer: de eIDAS-pagina heeft een eigen indeling.
- **Knoppenbalk.** Sinds 7 december 2026 een vaste balk onder de kop, zoals op de eIDAS-pagina, met knoppen in plaats van vinkjes: Markering, Wijzigingen tonen, Definities (onderstreping van begrippen aan of uit, dezelfde keuze als op de eIDAS-pagina), Alleen gewijzigd, en bij een eigen consolidatie Alleen officiële tekst. Tijdens het zoeken komt er "Alleen artikelen met treffer" bij, en rechts de teller ("12 treffers · 5 artikelen"). Elke knop is een label met een verborgen vinkje (`label.chip`), zodat de logica achter de vinkjes gelijk blijft. Daarboven staat de opbouwbalk: een vak per hoofdstuk (bij één of twee hoofdstukken of titels een niveau dieper), een streepje per artikel in de kleur van de wijziging; op de telefoon alleen de streepjes.
- **Wijzigingen.** Alleen bij geconsolideerde teksten. Twee knoppen in de knoppenbalk: *markering* zet een streep in de kantlijn bij ingevoegde (groenblauw) en gewijzigde (oranje) tekst, met bij het artikel een label "Inserted by" of "Amended by". *Wijzigingen tonen* laat ook geschrapte leden en artikelen zien, doorgehaald en met de wijzigende handeling. De keuze wordt per bezoeker onthouden (localStorage). Bron: de markeringen van het Publicatiebureau in de geconsolideerde tekst; Nederlandse wetgeving (BWB) heeft ze niet.

**Opmaak.** Sinds 3 december 2026 volgt de algemene lezer de opmaak van de eIDAS-pagina: tekstkolom van 780 px (breder bij EN+NL), artikelkop met nummer en labels boven en de titel eronder, ronde labels ("Amended by …") en knoppen met een teller, en een inhoudsopgave met inklapbare hoofdstukken, tellers, gekleurde blokjes voor ingevoegde en gewijzigde artikelen en "Alles dicht / Alles open". Koppen en titels die de bron in hoofdletters geeft, staan als gewone zin. Wie de opmaak van de een verandert, past de ander mee aan (zie *Prijs* hierboven).

**EN+NL.** Sinds 5 december 2026 tonen eIDAS en de algemene lezer EN+NL op dezelfde manier: twee gelijke kolommen, Engels links en Nederlands rechts. Het artikelnummer, de titel, de hoofdstukkop en de afdelingskop staan elk boven de eigen kolom, en elk lid begint in beide talen op dezelfde hoogte. Op de telefoon staan de talen onder elkaar, met een stippellijn ertussen.

**Kopbalk.** De knoppen in de kopbalk hebben dezelfde maat als op de eIDAS-pagina. Op de telefoon staat van de taalknoppen alleen de gekozen taal, met ⇄; een tik wisselt naar de volgende (EN, NL, EN+NL).

**Licht en donker.** Sinds 6 december 2026 heeft ook de algemene lezer rechts in de kopbalk de knop voor licht of donker, zoals eIDAS. Zonder keuze volgt de pagina de instelling van het apparaat. De keuze geldt voor de hele site (`eidas-theme` in localStorage), dus ook na wisselen tussen eIDAS en de andere leesversies. De startpagina heeft dezelfde knop.

**Hulp en zoeken (7 december 2026).** Ook de algemene lezer heeft de knop (?) met een korte uitleg in het zijpaneel, in het Engels of Nederlands, met alleen de functies die de leesversie heeft (toelichting alleen bij het Handelsregister, eigen consolidatie alleen bij de vennootschapsrichtlijn). Het zoekveld licht ook de artikelen op waarvan de titel het zoekwoord bevat, of het artikel met dat nummer, zoals het veld "Ga naar" op de eIDAS-pagina. Met `/` sta je in het zoekveld. Bij printen vallen kopbalk, inhoudsopgave, zijpaneel, knoppen en vinkjes weg.

**Voetnoten.** Verwijzingen naar voetnoten van het Publicatieblad ("( 39 )") laat de lezer weg, ook in de overwegingen; de tekst van zulke voetnoten staat niet in de leesversie. Staat de voetnoot zelf wel in de tekst, zoals bij tabellen in een bijlage, dan krijgen de noot en de verwijzing een klein nummer in superscript. Staan de noten in de laatste cel van een gegevenstabel (bijlage III, deel B, van 2017/1132), dan zet `tabelnoten` in `naar_lezer.py` het nummer voor elke noot in die cel, elk op een eigen regel. In eIDAS staat een verwijzing in een uitvoeringshandeling als "(11)".

## Gedeelde interface

Sinds 7 december 2026. `bouw/gedeeld/` bevat wat de eIDAS-pagina en de algemene lezer delen. `interface/bouw_pagina.py` en `lezer/bouw_lezer.py` zetten `gedeeld.css` vóór de eigen opmaak en `gedeeld.js` vóór het eigen script. Zo blijft elke pagina één bestand. Een wijziging in `bouw/gedeeld/` geldt dus voor beide pagina's: bekijk ze allebei.

- **Thema.** De knop voor licht en donker; de keuze geldt voor de hele site (`eidas-theme`).
- **Taal van de wettekst.** EN, NL of EN+NL, één keuze voor de hele site (`rl-tekst`). Wie bij eIDAS NL kiest, krijgt bij AML ook NL. Een eerdere keuze onder de oude sleutels (`eidas-lang`, `wettekst`) telt mee zolang er nog niets is gekozen. Op de telefoon wisselt een tik naar de volgende taal.
- **Zijpaneel.** Openen, sluiten met het kruisje of Escape, en de plaats onder de kopbalk (`RL.paneel`).
- **Definitiepopup.** Tonen bij aanwijzen (op een aanraakscherm bij tikken), plaatsen en verbergen (`RL.definities`). Elke pagina levert zelf de inhoud.
- **Wisselmenu.** De naam van de wet in de kopbalk opent een menu met de leesversies van het eigen onderdeel, nu ook op de eIDAS-pagina. De lijst en de link naar het overzicht komen bij het bouwen uit `site.json` (gegevensblok `#rl-site`).
- **Kopbalk op smalle schermen.** Onder 1000 px staat een pijltje naar de startpagina in plaats van "Readable Law". Onder 720 px blijft de kopbalk op één regel en scrollen de tabbladen opzij.
- **Knoppenbalk en opbouwbalk.** De opmaak van de vaste balk onder de kop (`.filterbar`, `label.chip`), het schaduwrandje zodra hij vastzit, en de opbouwbalk (`.sbar`).
- **Citeervenster.** `RL.citeer` tekent het venster, onthoudt de keuze (`eidas-cite`) en kopieert; `RL.citeKnop` maakt de knop. Elke pagina levert zelf de vindplaats (notaties, onderdelen, tekst).
- **Sneltoets.** `/` zet de cursor in het zoekveld (in de lezer het zoekveld in de kopbalk, bij eIDAS het veld "Ga naar" in de inhoudsopgave).
- **Opmaak.** Merknaam, knoppen, taalknoppen, wisselmenu, zijpaneel, definitiepopup, hulptekst en printen.
- **Kleuren en lettertypen.** Eén palet voor licht en donker, met `color-scheme`, zodat schuifbalken en invoervelden in donker meekleuren. Ook de startpagina neemt het over: `site.py` leest het uit `gedeeld.css`. Sinds 7 december 2026; daarvoor was het oranje op de eIDAS-pagina iets lichter (#a5560c) dan op de rest van de site (#8a4709).

Wat niet gedeeld is: de kopbalk zelf en alle overige opmaak.

## Controle en tests

Sinds 7 december 2026. Vier scripts vangen fouten die je bij het bouwen niet ziet, zoals tekst die bij het omzetten stilletjes wegvalt.

- **`bouw/test_omzetten.py`**: lastige gevallen die eerder fout gingen, met een stukje bron in `bouw/testgevallen/`. Definities met letters (DSA), voetnoten bij geciteerde tekst, kaders in een bijlage (tabel met één kolom), en de herkenning van definities (`begrippen_van` in `naar_lezer.py`). `bouw_alles.py` draait het vooraf; een fout stopt de bouw. Een nieuw lastig geval: stukje bron erbij en een functie met `@geval`.
- **`bouw/test_leesversies.py`**: controleert de gebouwde site, na `site.py` (de workflow draait het, het verslag toont de uitkomst).
  - **FOUT** (de site gaat niet online): een leesversie niet gebouwd; de werkset lekt (link vanaf een openbare pagina, in de sitemap, geen `noindex`); resten van de bron in de tekst (►, ◄, ▼, "( *1 )", opmaakcode).
  - **LET OP**: een artikel zonder tekst of met alleen een aanhef; minder begrippen dan termen tussen aanhalingstekens in een artikel "Definitions"; Engels en Nederlands lopen uiteen; een artikel is veel korter dan in de bron in `bouw/alle-*/` (minder dan 60%).
  - Nagekeken meldingen die kloppen, staan met reden in `bouw/test_uitzonderingen.json`.
  - `--eidas OUD.html` vergelijkt `site/eidas/index.html` byte voor byte met een eerdere versie (harde regel 4).

- **`bouw/test_tekst.py`** (8 december 2026): tekstvergelijking. Per artikel en bijlage, in het Engels en het Nederlands, de woorden op de pagina (het gegevensblok in `site/<map>/index.html`, tabellen per cel) tegen de woorden in het bronbestand van het Publicatiebureau waaruit de pagina is gebouwd. De bron wordt los gelezen met lxml, zonder `omzetten.py`, zodat een fout in de omzetting niet aan beide kanten zit; tekst hoort bij een eenheid van het begin van `art_`/`anx_` tot de volgende. Vergeleken worden woorden zonder hoofdletters en leestekens. Niet meegeteld: labels en nummers van punten en leden (de pagina toont ze los), voetnoten in artikelen, voetnootnummers, de ondertekening ("Done at" en verder), de ELI-slotregel, de Ĳ-ligatuur, Latijnse nummers ("5 bis" toont de lezer als "5a"), een titel die de lezer zelf afleidt, eenheden uit de eigen consolidatie. Elk verschil is een **FOUT**: de site gaat niet online. Nagekeken verschillen staan in `bouw/test_tekst_uitzonderingen.json` met reden en precies de woorden die afwijken; wijkt het daarna anders af, dan is het weer een fout. "(open)" in de reden: een echt klein verlies dat nog gerepareerd moet worden. Draait in de workflow na `test_leesversies.py`; ongeveer 20 seconden.
  - Bij de eerste keer (8 december 2026) vond het, en zijn gerepareerd in `omzetten.py`: bijlagen met het lege id `anx_` (14 bronnen, waaronder 2023/1795, 2024/607 en 2026/1730 NL; ze stonden als "geen Nederlandse tekst"); een bijlage zonder id (2021/915 NL); het Koreaanse rechtskader in bijlage II bij 2022/254 (een los deel na de bijlage, 111.000 tekens); een tabel met drie kolommen in een punt (2026/1731 bijlage I); de kop van een aangehaald artikel ("‘Article 4"); herkomsttekens ⟦…⟧ zichtbaar in tabellen en slotzinnen; U+F106 in plaats van een koppelteken (Cyberbeveiligingsverordening NL); alle artikeltitels van de Gigabit-verordening; de titel van bijlage X bij de AI-verordening. Elk geval staat in `test_omzetten.py`. `test_leesversies.py` meldt nu ook ⟦…⟧ en symbooltekens uit het privébereik.

- **`bouw/test_browser.py`** (8 december 2026): browsertest met Playwright (Chromium; lokaal de geïnstalleerde Chrome). Een eigen webserver op `site/`, verzoeken naar andere hosts (de teller) geblokkeerd. Elke pagina (startpagina, begrippenkaart, verbanden, alle leesversies) op desktop (1280 px, licht) en telefoon (390 px, donker). **FOUT** bij: een JavaScript-fout of foutmelding in de console; een pagina breder dan het scherm (een tabel die in haar eigen kader scrolt, mag); in de lezer een eenheid uit de gegevens die niet op het scherm staat, of een woord uit de gegevens dat niet in de getoonde tekst staat (per handeling, in EN, NL en EN+NL op desktop; op de telefoon de hoofdtekst in alle talen en de rest in het Engels); een link in de inhoudsopgave zonder artikel; een link op de begrippenkaart of de verbandenpagina naar een artikel dat niet bestaat. Samen met `test_tekst.py` (bron → gegevens) dekt dit bron → scherm. **LET OP** bij een handeling zonder artikelen of bijlagen. Geschrapte eenheden (`weg`) tellen niet mee. Ongeveer 2 minuten; de workflow installeert Playwright en Chromium en draait het na `test_tekst.py`.
  - Vond bij de eerste keer: in NIS2 bijlage I zette `tabelnoten` (naar_lezer.py) voetnoot 1 ook midden in een cel, waar de titel van de richtlijn uit de noot toevallig ook stond; nu alleen aan het begin van een cel of regel. En: besluit 2022/480 (Pegasus-enquêtecommissie, bij AVG en richtlijn gegevensbescherming opsporing) heeft geen artikelen, alleen genummerde alinea's, en de pagina toont er geen tekst van (open).

Het script test_leesversies vond bij de eerste keer bijna de helft van bijlage I bij het Korea-besluit (2022/254) terug, en ook tekst in 2019/419, 2023/1795 en 2026/1731: kaders werden overgeslagen.

## Eigen consolidatie (EU-wetgeving)

Toegevoegd op 4 december 2026. Soms zit een wijziging nog niet in de nieuwste officiële geconsolideerde tekst van het Publicatiebureau. Dan verwerkt de bouwstraat die wijziging zelf. Eerste en nu enige geval: de vennootschapsrichtlijn (EU) 2017/1132, consolidatie van 12 augustus 2022, met Richtlijn (EU) 2025/1 (artikel 91) en Richtlijn (EU) 2025/25 (artikel 2 en de bijlage). Dit geldt alleen voor de algemene lezer, niet voor eIDAS.

**Hoe.** `ophalen.py` zet in het register per handeling welke wijzigingen ontbreken (`ontbreekt`, op datum) en haalt hun teksten op (`wijzigers`). `bouwen.py --eigen` (aangeroepen door `bouw_lezer.py`) laat `wijzigen.py` die wijzigingen per taal toepassen, op volgorde van datum, vóór het koppelen van de Nederlandse nummering. `wijzigen.py` leest de vaste formules uit de Gemeenschappelijke praktische handleiding: "is replaced by" / "wordt vervangen door", "the following … is inserted" / "wordt ingevoegd", "is added" / "wordt toegevoegd", "is deleted" / "wordt geschrapt", "is amended as follows" / "wordt als volgt gewijzigd" met de onderdelen eronder. Het werkt op artikelen, leden, alinea's, punten, streepjes, de eerste zin, artikeltitels, koppen van titels, hoofdstukken en afdelingen, nieuwe bijlagen, en het omzetten van alinea's in een genummerd lid ("become the first … subparagraphs of a new paragraph 1").

**Vangnet.** Wat het script niet zeker kan toepassen, past het niet toe. De opdracht staat dan als tekst bij het artikel ("Wijziging niet automatisch verwerkt") en in het bouwverslag met "LET OP". Het verslag telt per wijzigingsbesluit en per taal hoeveel onderdelen zijn verwerkt (vennootschapsrichtlijn: 2025/1 8 van 8, 2025/25 50 van 50, in het Engels en het Nederlands).

**In de lezer.** Standaard de tekst met de wijzigingen. Een blauwe melding bovenaan zegt dat dit een eigen consolidatie is en geen officiële tekst. Met het vinkje eronder toont de lezer alleen de officiële consolidatie: nieuwe artikelen verdwijnen, gewijzigde artikelen en koppen krijgen hun oude tekst terug (`off` per eenheid, `oud` per kop). Het label bij een gewijzigd artikel noemt de datum van toepassing ("Gewijzigd bij 2025/25 · toe te passen vanaf 31 juli 2028") en heeft een gestippelde rand. Die datum komt uit het artikel over omzetting van het wijzigingsbesluit, met uitzonderingen per artikel ("deels vanaf 1 augustus 2029" bij artikel 19). "Wijzigingen tonen" laat het woordverschil zien met de officiële consolidatie.

**Controle bij de bouw (4 december 2026).** Alle 203 nieuwe tekstdelen staan letterlijk in het wijzigingsbesluit, in beide talen. Leden zonder eigen wijziging zijn gelijk aan de officiële consolidatie. De eIDAS-pagina is byte voor byte gelijk gebleven.

**Vanzelf weer officieel.** Zodra het Publicatiebureau een geconsolideerde versie publiceert waarin de wijziging zit, kiest `ophalen.py` die. De wijziging staat dan niet meer in `ontbreekt` en de eigen verwerking vervalt.

## Toelichtingen bij Nederlandse regelgeving

Toegevoegd op 4 december 2026, voor de leesversie Handelsregister (`"toelichtingen": true` in `bouw/wetten/handelsregister.json`). Bij elk artikel staat een knop "Toelichting" met het aantal. Die opent (sinds 6 december 2026) in een zijpaneel rechts, zoals op de eIDAS-pagina, de passages uit de toelichting, nieuwste eerst, met soort, vindplaats en datum, en een link naar officielebekendmakingen.nl. Lange passages zijn ingeklapt ("Toon alles").

**Bronnen.** Per regeling de wetstechnische informatie (WTI) van het BWB: welke wet, welk besluit of welke regeling elk artikel heeft ingevoerd of gewijzigd, met dossiernummer en vindplaats. Bij een wet komt de toelichting uit de memorie van toelichting van het dossier (Kamerstuk, gevonden via de SRU-zoekdienst van repository.overheid.nl), bij een besluit uit de nota van toelichting in het Staatsblad, bij een ministeriële regeling uit de toelichting in de Staatscourant. Alles als XML van de officiële bekendmakingen. Wetsvoorstellen die nog aanhangig zijn en wijzigingen die nog niet gelden, blijven weg, want de leesversie toont de geldende tekst.

**Koppeling.** Bij de oorspronkelijke regeling op artikelnummer ("Artikel 20", "Artikelen 9 tot en met 15"). Bij een wijziging leest het script in de wijzigingswet welk onderdeel het artikel raakt ("Artikel II, onderdeel F: na artikel 16a wordt een artikel ingevoegd") en zoekt dan de kop "Artikel II, onderdeel F" of "Onderdeel F" onder "Artikel II". Lukt dat niet, dan achtereenvolgens: een kop die het onderdeel tussen haakjes noemt, de toelichting bij het hele wijzigingsartikel, een kop die het artikel noemt, de paragraaf over de wijziging van deze regeling. Vindt het niets, dan alleen een link naar het hele document. In de pagina staat bij elke passage hoe de koppeling is gelegd ("bij dit artikel", "bij het onderdeel van de wijziging", enzovoort). Ijkpunt bij de bouw (4 december 2026): de koppeling van de oude Handelsregister-leesversie. Van de 299 passages daaruit vindt het script er 284 terug. Twaalf van de rest horen bij wijzigingen die nog niet gelden.

**Bestanden.** `bouw/toelichting/` bevat `bron.py` (ophalen met cache), `historie.py` (WTI lezen), `blokken.py` (XML van een toelichting naar koppen en alinea's, beide schema's van de officiële bekendmakingen) en `koppel.py`. `bouw/lezer/toelichtingen.py` stuurt het aan en schrijft `site/handelsregister/toelichtingen.json`. Dat bestand laadt pas bij de eerste klik, zodat de pagina zelf licht blijft. De pagina krijgt per artikel alleen het aantal (`tl`).

**Cache en netwerk.** De opgehaalde documenten staan in `bouw/alle-handelsregister/toelichtingen/` en gaan mee in de cache van GitHub Actions. Een document verandert na publicatie niet meer en wordt dus maar één keer opgehaald. De WTI wordt bij elke run met ophalen opnieuw gelezen, zodat een nieuwe wijziging vanzelf meekomt. Een bouw zonder ophalen (een push) gebruikt alleen de cache. Lukt het ophalen niet, dan staat "LET OP" in het verslag en bouwt de site met wat er in de cache staat.

**Bekende beperkingen.** Artikelnummers in een memorie van toelichting volgen het wetsvoorstel. Een artikel dat later in de behandeling is toegevoegd of vernummerd, vindt het script daarom niet op nummer (bijvoorbeeld de artikelen 55a tot en met 55i Hrw). Bij kleine wijzigingen in een verzamelwet of aanpassingswet bespreekt de toelichting vaak alleen het geheel. Dan staat er een link naar het document.

## Lokaal bouwen

De bouw vraagt Python 3.12 of nieuwer, net als de workflow. Op een Mac met een oudere `python3`:

```
brew install python@3.12
python3.12 -m venv .venv && .venv/bin/pip install lxml beautifulsoup4   # daarna .venv/bin/python in plaats van python3
```

```
pip install lxml beautifulsoup4
python3 bouw/bouw_alles.py --ophalen     # haalt alles op bij Cellar (2 tot 3 minuten)
python3 bouw/site.py
open site/index.html
```

Zonder `--ophalen` bouwt het script opnieuw uit de teksten die al in `bouw/alle/` en `bouw/alle-<naam>/` staan. `bouw_alles.py` bouwt eerst eIDAS en daarna elke leesversie met `"lezer": "algemeen"` in `site.json`. Eén leesversie apart: `python3 bouw/lezer/bouw_lezer.py aml`.

## Eenmalig instellen

1. **GitHub.** De repository is openbaar: GitHub Pages is in het gratis abonnement alleen beschikbaar voor openbare repositories. Er staan geen geheimen in.
2. **GitHub Pages aanzetten.** *Settings > Pages > Build and deployment > Source: GitHub Actions.* Vul bij *Custom domain* `readablelaw.eu` in en zet *Enforce HTTPS* aan zodra GitHub het certificaat heeft aangemaakt.
3. **DNS bij TransIP voor readablelaw.eu.** Vier A-records voor `@` naar 185.199.108.153, 185.199.109.153, 185.199.110.153 en 185.199.111.153, vier AAAA-records naar 2606:50c0:8000::153, 2606:50c0:8001::153, 2606:50c0:8002::153 en 2606:50c0:8003::153, en een CNAME voor `www` naar `jillesdev.github.io.`.
4. **Domein verifiëren bij GitHub** (aanbevolen, voorkomt dat een ander het domein aan een eigen site koppelt). *Profiel > Settings > Pages > Add a domain*: GitHub geeft een TXT-record dat bij TransIP in de DNS komt.
5. **leesbarewetgeving.eu.** Stuurt door naar `https://readablelaw.eu/` via de aparte repository `jillesdev/leesbarewetgeving`: een eigen GitHub Pages-site met alleen een doorverwijspagina (`index.html` en `404.html`). De DNS van leesbarewetgeving.eu staat bij TransIP op dezelfde manier ingesteld als die van readablelaw.eu.
6. **GoatCounter.** Maak een gratis account op goatcounter.com, kies een code (bijvoorbeeld `readablelaw`) en zet die in `site.json` bij `goatcounter`. GoatCounter gebruikt geen cookies, dus een cookiemelding is niet nodig.
7. **Eerste publicatie.** Elke push naar `main` met een wijziging in `bouw/` of `site.json` bouwt en publiceert. Met de hand: *Actions > Bijwerken en publiceren > Run workflow*.

## Hoe het bijwerken werkt

- Elke maandag om 04:23 UTC vraagt de workflow alle bronnen of er iets nieuws is (lijst handelingen, consolidaties, nieuwste BWB-toestand) en haalt alleen nieuwe teksten op.
- Een push bouwt met de teksten uit de cache en raadpleegt de bronnen niet. Uitzondering: een wet die nieuw is of waarvan de configuratie veranderde, wordt meteen opgehaald (`bouw/ophalen_nodig.py` vergelijkt de configuratie met die in het register). Met de hand starten (*Run workflow*) controleert ook alle bronnen.
- De teksten van de vorige run komen uit de cache van GitHub Actions terug in `bouw/alle/` en `bouw/alle-<naam>/`. Ophalen slaat bestanden over die er al zijn (een nieuwe consolidatie heeft een eigen CELEX-nummer en wordt dus wel opgehaald), zodat er minder vragen naar Cellar gaan.
- Cellar is soms traag. Elke vraag wordt tot vier keer geprobeerd; de zware vraag welke handelingen er zijn mag drie minuten per poging duren. Blijft Cellar onbereikbaar, dan bouwt de workflow met de teksten uit de cache en staat er in het bouwverslag een regel die begint met **LET OP**. Een push publiceert dan toch, een geplande run niet (er is bij de bron niets veranderd).
- Is er bij de bron iets veranderd (een nieuwe handeling, een nieuwe consolidatie, een rectificatie), dan legt de workflow `stand/register.json` vast en publiceert hij de site opnieuw.
- Is er niets veranderd, dan blijft de site zoals hij is.
- Bij elke wijziging in `bouw/` of `site.json` bouwt en publiceert de workflow ook.
- Gaat er iets mis, dan stuurt GitHub een mail. Het bouwverslag staat bij elke run onder *Summary*.
- GitHub zet een geplande workflow stil als er 60 dagen geen activiteit in de repository is geweest. Je krijgt daar vooraf een mail over. Eén klik op *Enable workflow* of een kleine commit zet hem weer aan.

## Wat met de hand blijft

- Een nieuwe handeling verschijnt vanzelf, ook bij de algemene lezer. Bij eIDAS moet je de indeling per onderwerp, de koppeling met artikelen en de eigen duiding in `bouw/duiding/` moet je zelf aanvullen.
- Het wijzigingslog op de pagina (`bouw/duiding/stand.json`, soort *Regelgeving* en *Leesversie*) vul je zelf aan.
- Een nieuwe versie van de ARF neem je met de hand over in `bouw/interface/data/arf.json`.
- Heeft het Publicatiebureau een wijziging nog niet in een geconsolideerde tekst verwerkt, dan toont de algemene lezer boven de tekst een melding met die wijziging. Wil je de wijziging zelf als tabblad, zet haar dan in `ook` in de configuratie (zoals Richtlijn (EU) 2025/25 bij de vennootschapsrichtlijn). Zodra er een nieuwe consolidatie is, verdwijnt de melding vanzelf; haal de wijziging dan weer uit `ook`.
- Verwijzingen naar een wet die elders op de site staat, gaan naar die leesversie in plaats van naar EUR-Lex. `bouw/lezer/bouw_lezer.py` stelt die lijst samen uit `site.json`.
- Nieuwe wetgeving toevoegen: een configuratiebestand in `bouw/wetten/` en een regel in `site.json` met `"lezer": "algemeen"`. Zie *Twee soorten leesversies*.
