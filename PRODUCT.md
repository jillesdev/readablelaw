# Product

<!-- impeccable:product-schema 1 -->

Vastgelegd op 17 december 2026, doelgroep verruimd op 22 december 2026. Alleen feiten over het product, geen vormgeving. Hoe de site technisch werkt staat in `README.md`.

## Platform

web

## Users

Mensen die in hun werk met digitale EU-wetgeving en aanverwante Nederlandse wetgeving moeten werken. Eerst collega's van de maker, daarna iedereen. Twee groepen:

- **Juristen en beleidsmedewerkers.** Zij zoeken een bepaling op, leggen haar uit en citeren haar, of bestuderen een hele wet.
- **IT-architecten en developers.** Zij zoeken wat een systeem moet kunnen en vanaf wanneer, en verwijzen daarnaar in een ontwerp of ticket. Daarvoor moeten ook de uitvoeringshandelingen, technische bijlagen en verwijzingen naar normen goed te vinden zijn, zonder juridische voorkennis.

Er is één site met één tekst voor beide groepen. De wettekst blijft leidend: geen vereenvoudigde versie die haar vervangt.

Twee situaties wegen even zwaar, en geen van beide mag ten koste van de ander gaan:

- **Opzoeken.** Tijdens het werk één bepaling vinden, begrijpen, de context bekijken en citeren.
- **Bestuderen.** Langere tijd lezen om een nieuwe wet of een wijziging te doorgronden, met de overwegingen en uitvoeringshandelingen erbij.

## Product Purpose

Readable Law (https://readablelaw.eu) geeft leesbare versies van wetgeving: de actuele tekst, wijzigingen gemarkeerd, uitvoeringshandelingen en toelichtingen bij het artikel, Engels en Nederlands naast elkaar.

Het doel is het lezen van wetgeving leuker en overzichtelijker te maken. Het is geslaagd als een lezer hier een bepaling met haar context sneller vindt en beter begrijpt dan bij de officiële bron, en op de tekst kan vertrouwen.

## Positioning

Drie dingen blijven bij elke keuze overeind. Ze maken het verschil met EUR-Lex en wetten.overheid.nl:

1. **Alles bij het artikel.** Overwegingen, uitvoeringshandelingen, toelichtingen, definities en verwijzingen staan bij de bepaling zelf.
2. **Actueel, met wijzigingen.** Altijd de nieuwste tekst, met zichtbaar wat er is veranderd en door welke handeling.
3. **Engels en Nederlands naast elkaar.** Per lid op gelijke hoogte.

De samenhang tussen wetten (verbanden, matrix, begrippenkaart) is een waardevolle aanvulling, geen kernbelofte.

## Operating Context

- **Twee onderdelen.** Digitale EU-wetgeving is openbaar: 28 wetten in zes thema's. De werkset is er voor collega's: 4 leesversies, alleen via de link, met `noindex` en niet in de sitemap. Een openbare pagina verwijst nooit naar de werkset.
- **Twee interfaces.** eIDAS uitgebreid heeft een eigen, rijke interface; alle andere leesversies gebruiken de algemene lezer. Ze delen huisstijl, kopbalk en opmaak, en een wijziging in de een gaat mee in de ander.
- **Gebruik.** Op desktop en telefoon, in licht en donker. Bezoekers citeren uit de tekst in juridische stukken, verwijzen ernaar in ontwerpen en tickets, en kunnen per bepaling feedback geven.
- **Bronnen.** EU-teksten van het Publicatiebureau (Cellar), Nederlandse wetgeving uit het Basiswettenbestand, toelichtingen uit de officiële bekendmakingen. Elke maandag opnieuw gecontroleerd.

## Capabilities and Constraints

**Wat er is:** zoeken met treffers, springen naar een artikelnummer, definities bij aanwijzen, begrippenlijst, "Verwezen vanuit", overwegingen per artikel, wijzigingen tonen, citeren in gangbare juridische notaties, verbonden wetten, begrippenkaart, feedbackformulier.

**Vaste grenzen:**

- Statische site op GitHub Pages, zonder eigen server. Python-scripts bouwen elke pagina, met sjablonen, CSS en JavaScript zonder framework. `site/` is uitvoer: wijzigingen horen in `bouw/`.
- Elke leesversie is één HTML-pagina met soms honderden artikelen en enkele megabytes aan gegevens.
- Lettertypen staan op het eigen domein. Geen cookies en geen scripts van derden, behalve de bezoekersteller GoatCounter.
- Geen ETSI-tekst, alleen nummer, titel en link. ARF-tekst mag, onder CC BY 4.0 met naamsvermelding.
- Geen verwijzing naar de werkgever van de maker, ook niet in documentatie of commits.
- Geen zoekscherm dat op verzoek leesversies maakt, maar een vaste lijst wetten.

**Taal:** de interface en eigen teksten zijn in het Engels en Nederlands. Datums voluit (4 december 2026). Nederlandse wetsnamen volgen de korte titel in de verordening of de uitvoeringswet, met de afkorting erachter als die gangbaar is.

**Nog niet besloten:** of eIDAS overstapt op de algemene lezer.

## Brand Commitments

- Naam: Readable Law. Domein: readablelaw.eu; leesbarewetgeving.eu verwijst door.
- Een privéproject onder eigen naam, "Gemaakt door Jilles Verweij".
- Eén huisstijl voor de hele site. Komt er ooit een variant, dan hooguit één, die alleen kleur, letter en grootte verandert (besluit van 10 december 2026).
- Toon: zakelijk, beknopt en helder. De site doet zich niet voor als officiële bron.

## Evidence on Hand

- De wetteksten zelf, met `stand/` als register van de gebruikte versies.
- Een woord-voor-woordvergelijking van de tekst met de bron (`bouw/test_tekst.py`) en een browsertest van elke pagina (`bouw/test_browser.py`).
- De koppeling van overwegingen aan artikelen is met AI gemaakt. Gemeten op de AVG klopt de eerste keuze in 88% van de overwegingen. De lezer meldt dat de koppeling niet officieel is.
- Bezoekcijfers in GoatCounter, niet openbaar.

**Niet aanwezig, dus niet verzinnen:** aanbevelingen van gebruikers, logo's van organisaties, openbare gebruikscijfers en keurmerken.

## Product Principles

1. **De tekst moet kloppen.** Geen weglating of afwijking van de bron zonder melding. Twijfel wordt gemeld en niet gegokt.
2. **Zeg wat officieel is en wat niet.** Een eigen consolidatie, een AI-koppeling en eigen duiding zijn altijd als zodanig herkenbaar.
3. **Context komt naar de bepaling.** De lezer hoeft de plek in de tekst niet te verlaten om iets te begrijpen.
4. **Opzoeken en bestuderen tellen even zwaar.** Een nieuwe functie mag snel vinden niet vertragen en rustig lezen niet verstoren.
5. **Beide talen zijn volwaardig.** Wat in het Engels werkt, werkt ook in het Nederlands en in EN+NL.

## Accessibility & Inclusion

Norm: WCAG 2.2 AA (besluit van 17 december 2026). Nieuw en gewijzigd werk voldoet eraan, in licht en donker, op desktop en op 390 px. De bestaande pagina's zijn nog niet aan deze norm getoetst.
