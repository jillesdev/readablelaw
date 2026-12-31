#!/usr/bin/env python3
"""Testgevallen voor de omzetting: fouten die eerder voorkwamen, mogen niet terugkomen.

Gebruik: python3 bouw/test_omzetten.py   (stopt met een foutmelding als een geval niet meer klopt)
bouw_alles.py draait dit vóór het bouwen. Elk geval noemt de fout die het bewaakt. De bronstukjes staan in
bouw/testgevallen/. Een nieuw lastig geval: voeg een stukje bron en een functie toe.
"""
import json, os, sys, warnings
HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(HIER, "lezer"))
warnings.filterwarnings("ignore")
import definities
import etsi_nazoeken
import etsi_normen
import grondslagen
import links
import omzetten
from naar_lezer import begrippen_van, kop_als_punt

GEVALLEN = []
def geval(f):
    GEVALLEN.append(f)
    return f

def bron(naam):
    return omzetten.omzetten(os.path.join(HIER, "testgevallen", naam))

def seg(t, d=0, l=None):
    return {"t": t, **({"d": d} if d else {}), **({"l": l} if l else {})}

# ---------- omzetting ----------

@geval
def definities_met_letters():
    """DSA art. 3: definities genummerd (a), (b), (c). Werden overgeslagen (7 december 2026)."""
    u = next(e for e in bron("dsa_art3.xhtml") if e["id"] == "art-3")
    defs = [p for p in u["paras"] if p.get("k") == "d"]
    assert [p["n"] for p in defs] == ["a", "b", "c"], [p.get("n") for p in u["paras"]]
    assert defs[0]["b"][0][0]["t"].startswith("‘information society service’"), defs[0]

@geval
def voetnoot_bij_geciteerde_tekst():
    """Richtlijn 2025/25: de noot *1 hoort bij de geciteerde tekst en stond als '( *1 )' in de lezer (7 december 2026)."""
    t = json.dumps(bron("voetnoot_geciteerd.xhtml"), ensure_ascii=False)
    assert "OJ L 169" not in t, "de tekst van de noot staat er nog"
    assert "( *1 )" not in t and "(*1)" not in t, "de verwijzing staat er nog als tekst"

@geval
def kader_in_bijlage():
    """Uitvoeringsbesluit 2022/254, bijlage I: aangehaalde wetsartikelen in een tabel met één kolom. Werden overgeslagen
    (bijna de helft van de bijlage, gevonden met test_leesversies.py op 7 december 2026)."""
    u = next(e for e in bron("kader_bijlage.xhtml") if e["id"] == "annex-I")
    t = [sg["t"] for p in u["paras"] for blok in p["b"] for sg in blok]
    verwacht = ["Supplementary rules", "Article 3 (Principles", "(2) The controller", "Where special provisions", "The Act applies"]
    plek = [next((i for i, x in enumerate(t) if x.startswith(v)), None) for v in verwacht]
    assert None not in plek, f"ontbreekt: {[v for v, p in zip(verwacht, plek) if p is None]}"
    assert plek == sorted(plek), f"volgorde klopt niet: {t}"

@geval
def afbeelding_in_bijlage():
    """Uitvoeringsverordening 2015/806, bijlage I: het vertrouwensmerk is een afbeelding (base64 in de bron).
    Werd weggelaten (7 december 2026); nu een bestand en een teken in de tekst, alleen als AFBEELDINGEN gezet is."""
    import tempfile
    oud = omzetten.AFBEELDINGEN
    try:
        omzetten.AFBEELDINGEN = None
        zonder = json.dumps(bron("afbeelding_bijlage.xhtml"), ensure_ascii=False)
        assert "\ue010" not in zonder, "zonder AFBEELDINGEN (eIDAS) mag er niets veranderen"
        with tempfile.TemporaryDirectory() as d:
            omzetten.AFBEELDINGEN = d
            u = next(e for e in bron("afbeelding_bijlage.xhtml") if e["id"] == "annex-I")
            t = [sg["t"] for p in u["paras"] for blok in p["b"] for sg in blok]
            namen = [x for x in t if x.startswith("\ue010")]
            assert len(namen) == 1 and ".png" in namen[0], t
            assert os.listdir(d) == [namen[0][1:-1].split("@")[0]], os.listdir(d)
    finally:
        omzetten.AFBEELDINGEN = oud

@geval
def gegevenstabel_in_bijlage():
    """Uitvoeringsverordening 2023/138 (HVD), bijlage: tabellen met samengevoegde cellen en tussenkoppen werden in de
    lezer één lap tekst (8 december 2026). Met TABELLEN: cellen, samengevoegde cellen, alinea's in een cel op een eigen
    regel; zonder (eIDAS) zoals vroeger. naar_lezer.paras houdt tabel, spans en kop."""
    from naar_lezer import paras
    oud = omzetten.TABELLEN
    try:
        omzetten.TABELLEN = False
        u = next(e for e in bron("tabel_bijlage.xhtml") if e["id"] == "annex")
        sg = next(x for p in u["paras"] for b in p["b"] for x in b if x.get("tabel"))
        assert "spans" not in sg and sg["tabel"][2][1] == "Unique identifier; geometry.", sg
        omzetten.TABELLEN = True
        u = next(e for e in bron("tabel_bijlage.xhtml") if e["id"] == "annex")
        sg = next(x for p in paras(u) for b in p["b"] for x in b if x.get("tabel"))
        assert sg["tabel"][1] == ["Geographical coverage", "Single or multiple datasets that shall cover the entire Member State when combined."], sg["tabel"]
        assert sg["spans"][1] == [0, [2, 1]], sg.get("spans")
        assert sg["tabel"][2][1] == "Unique identifier;\ngeometry.", sg["tabel"][2]
        koppen = [x["t"] for p in paras(u) for b in p["b"] for x in b if x.get("kop")]
        assert "1.1. Datasets in scope" in koppen, koppen
    finally:
        omzetten.TABELLEN = oud

@geval
def voetnoten_onder_een_tabel():
    """Richtlijn 2017/1132, bijlage III, deel B: de voetnoten onder de tabel stonden in de laatste cel zonder nummer,
    en de verwijzingen in de cellen verdwenen (8 december 2026). naar_lezer.tabelnoten zet ze weer als {noot:n}."""
    from naar_lezer import noten
    sg = {"t": "Directive Date 89/666/EEC 1 January 1993 {fn:1} 2012/17/EU 7 July 2014 {fn:2} ( 1 ) Under Article 16(2) of Directive 89/666/EC, Member States apply. ( 2 ) Under Article 5(2) of Directive 2012/17/EU Member States are required to:",
          "tabel": [["Directive", "Date"], ["89/666/EEC", "1 January 1993 {fn:1}"], ["2012/17/EU", "7 July 2014 {fn:2}"],
                    ["Under Article 16(2) of Directive 89/666/EC, Member States apply.\nUnder Article 5(2) of Directive 2012/17/EU Member States are required to:\n— Article 1(3)"]]}
    noten([{"b": [[sg]]}])
    assert sg["tabel"][1][1] == "1 January 1993 {noot:1}", sg["tabel"][1]
    assert sg["tabel"][3][0].startswith("{noot:1} Under Article 16(2)"), sg["tabel"][3]
    assert "\n{noot:2} Under Article 5(2)" in sg["tabel"][3][0], sg["tabel"][3]

@geval
def overgenomen_begrip_herkennen():
    """Begrippenkaart (bouw/begrippen.py, 8 december 2026): een definitie die naar een andere handeling verwijst, is
    overgenomen, met artikel en punt; 'as defined in Article 3 of this Regulation' niet."""
    from begrippen import overname
    v = overname("‘consent’ means consent as defined in Article 4, point (11), of Regulation (EU) 2016/679;")
    assert v and v["c"] == "32016R0679" and v["na"] == "4" and v["p"] == "11" and "s" not in v, v
    v = overname("‘data subject’ means data subject as referred to in Article 4, point (1), of Regulation (EU) 2016/679;")
    assert v and v.get("s") == "v", v
    assert overname("‘provider’ means a provider as defined in Article 3 of this Regulation, other than Regulation (EU) 2016/679;") is None
    assert overname("‘user’ means a natural or legal person;") is None

@geval
def rectificatie_in_de_lezer():
    """AVG (8 december 2026): de geconsolideerde tekst heeft alleen rectificaties (►C1, s "C"); naar_lezer gaf alleen
    I, R en D door, dus de lezer toonde geen markering en geen wijziging. Nu gaat "C" mee, met de oude en nieuwe tekst."""
    from naar_lezer import paras
    u = {"paras": [{"k": "p", "n": "1", "b": [[{"t": "special categories or data", "d": 1, "l": "c", "s": "C", "door": "32016R0679R(02)",
                                                "hd": "special categories <del>and</del><ins>or</ins> data"}]]}]}
    sg = paras(u)[0]["b"][0][0]
    assert sg.get("s") == "C" and "<del>and</del>" in sg.get("hd", ""), sg

@geval
def enkelvoud_en_meervoud_samen():
    """Begrippenkaart (8 december 2026): enkelvoud en meervoud van een begrip horen bij elkaar, andere woorden niet."""
    from begrippen import sleutel
    assert sleutel("‘audiovisual media services’") == sleutel("audiovisual media service")
    assert sleutel("bodies governed by public law") == sleutel("body governed by public law")
    assert sleutel("microenterprises") == sleutel("microenterprise")
    assert sleutel("access") == "access" and sleutel("data") == "data" and sleutel("process") == "process"
    assert sleutel("personal data") != sleutel("personal data breach")

# ---------- definities in de lezer ----------

def termen(e, titel, taal="en"):
    return [(b["term"], b.get("p")) for b in begrippen_van(e, titel) if b["taal"] == taal]

@geval
def definitie_als_eigen_alinea():
    """De gewone vorm (AI-verordening art. 3, DSA art. 3)."""
    e = {"id": "art-3", "en": [{"k": "d", "n": "1", "b": [[seg("‘AI system’ means a machine-based system;")]]}],
         "nl": [{"k": "d", "n": "1", "b": [[seg("„AI-systeem”: een machinegebaseerd systeem;")]]}]}
    assert termen(e, "Definitions") == [("AI system", None)]
    assert termen(e, "Definitions", "nl") == [("AI-systeem", None)]

@geval
def definitie_met_de_term_voor_de_aanhaling():
    """AI-verordening art. 3, punt 67 NL: de term staat zonder aanhalingstekens voor de Engelse. Werd niet herkend (28 december 2026)."""
    e = {"id": "art-3", "en": [], "nl": [{"k": "d", "n": "67", "b": [[seg("zwevendekommabewerking of „floating-point operation (FLOP)”: elke wiskundige bewerking;")]]},
                                         {"k": "d", "n": "68", "b": [[seg("aanbieder of „provider” die een systeem aanbiedt;")]]}]}
    assert termen(e, "Definitions", "nl") == [("zwevendekommabewerking", None)]

@geval
def definities_als_punten_in_een_lid():
    """EHDS art. 2, lid 2: 'a) „term”: ...' binnen het lid. Werden niet herkend (7 december 2026)."""
    e = {"id": "art-2", "en": [{"n": "2", "b": [[seg("In addition, the following definitions apply:"),
                                                 seg("‘personal electronic health data’ means data concerning health;", 1, "a"),
                                                 seg("‘dataset’ means a structured collection;", 1, "b")]]}],
         "nl": [{"n": "2", "b": [[seg("Voorts gelden de volgende definities:"),
                                 seg("“persoonlijke elektronische gezondheidsgegevens”: gegevens over gezondheid;", 1, "a")]]}]}
    assert termen(e, "Definitions") == [("personal electronic health data", "a"), ("dataset", "b")]
    assert termen(e, "Definitions", "nl") == [("persoonlijke elektronische gezondheidsgegevens", "a")]

@geval
def nummer_in_de_tekst():
    """ECB-besluit 2026/1942 art. 2: '(1) ‘processing’ ...' en '1) “verwerking”: ...'. Werden niet herkend (7 december 2026)."""
    e = {"id": "art-2", "en": [{"b": [[seg("For the purposes of this Decision, the following definitions apply:")],
                                      [seg("(1) ‘processing’ means processing as defined in Article 3;")]]}],
         "nl": [{"b": [[seg("Voor de toepassing van dit besluit gelden de volgende definities:")],
                       [seg("1) “verwerking”: verwerking als gedefinieerd in artikel 3;")]]}]}
    assert termen(e, "Definitions") == [("processing", "1")]
    assert termen(e, "Definitions", "nl") == [("verwerking", "1")]

@geval
def definities_in_een_bijlage_zonder_nummer():
    """Bijlage bij 2015/1502: titel is geen 'Definitions', wel 'the following definitions shall apply'."""
    e = {"id": "annex", "en": [{"b": [[seg("For the purposes of this Annex, the following definitions shall apply:")],
                                      [seg("‘authoritative source’ means any source that can be relied upon;")]]}],
         "nl": [{"b": [[seg("Voor de toepassing van deze bijlage wordt verstaan onder:")],
                       [seg("1. „gezaghebbende bron”: elke bron;")]]}]}
    assert termen(e, "Technical specifications") == [("authoritative source", None)]
    assert termen(e, "Technical specifications", "nl") == [("gezaghebbende bron", "1")]

@geval
def geen_definities_buiten_een_definitieartikel():
    """DSA-auditverordening art. 8: 'positive', 'negative' zijn beoordelingen, geen begrippen."""
    e = {"id": "art-8", "en": [{"n": "1", "b": [[seg("The audit conclusions shall be either:"),
                                                 seg("‘positive’, where the provider complies;", 1, "a")]]}], "nl": []}
    assert termen(e, "Audit opinion") == []

# ---------- links in de tekst (links.py, 28 december 2026) ----------

def heeft(nr, lid):
    """De wet in deze gevallen: artikelen 1 tot en met 20, elk met leden 1 tot en met 5 en punten a tot en met c."""
    return nr.isdigit() and int(nr) <= 20 and (not lid or lid in "12345abc")

STUK = {"celex": "32025R0100", "soort": "artikel", "wijzigt": False, "titel": "", "heeft": heeft, "hoofd": True}

def gelinkt(t, taal="en", **anders):
    """'artikel (lid) > handeling' van elke verwijzing in één stuk tekst, of in een lijst stukken (tekst, diepte) van een lid."""
    lid = [(t, 0)] if isinstance(t, str) else t
    return [f"{r.nr}{'(' + r.lid + ')' if r.lid else ''} > {r.celex}" for refs in links.verwijzingen([lid], taal, dict(STUK, **anders))[0]
            for r in refs if r.soort != "naam"]

def gelijk(is_, verwacht):
    assert is_ == verwacht, f"{is_}, verwacht {verwacht}"

@geval
def link_naar_die_verordening():
    """'Article 23 of that Regulation' ging naar artikel 23 van de wet zelf. Alleen met één kandidaat een link."""
    gelijk(gelinkt("as established by Article 95(1) of Regulation (EU) 2025/327 for the infrastructure referred to in Article 3 of that Regulation"),
           ["95(1) > 32025R0327", "3 > 32025R0327"])
    gelijk(gelinkt("opgericht bij artikel 95, lid 1, van Verordening (EU) 2025/327 voor de in artikel 3 van die verordening bedoelde infrastructuur", "nl"),
           ["95(1) > 32025R0327", "3 > 32025R0327"])
    gelijk(gelinkt("Regulation (EU) 2016/679 and Regulation (EU) 2018/1725 apply, and Article 4 of that Regulation"), ["4 > None"])
    gelijk(gelinkt("Verordening (EU) 2016/679 en Verordening (EU) 2018/1725, en artikel 4 van die verordening", "nl"), ["4 > None"])
    gelijk(gelinkt("Directive (EU) 2022/2555 and Regulation (EU) 2016/679, and Article 8 of that Directive"), ["8 > 32022L2555"])

@geval
def link_met_thereof():
    """'thereof' en 'daarvan': het laatst genoemde document, ook als dat deze wet is of een verdrag zonder nummer."""
    gelijk(gelinkt("comply with Regulation (EU) 2016/679, and in particular Article 6(1) thereof"), ["6(1) > 32016R0679"])
    gelijk(gelinkt("in overeenstemming met Verordening (EU) 2016/679, en met name artikel 6, lid 1, daarvan", "nl"), ["6(1) > 32016R0679"])
    gelijk(gelinkt("Directive 96/9/EC shall not apply to data within the scope of this Regulation, in particular Articles 4 and 5 thereof"),
           ["4 > 32025R0100", "5 > 32025R0100"])
    gelijk(gelinkt("the United Nations Convention on the Rights of Persons with Disabilities, in particular Articles 9 and 12 thereof"), ["9 > None", "12 > None"])

@geval
def link_met_de_wet_achter_het_laatste_artikel():
    """In een opsomming staat de wet soms pas achter het laatste artikel; elk artikel hoort dan bij die wet."""
    gelijk(gelinkt("Article 32(1), Article 40 and Articles 5, 7(2) and 8 of Regulation (EU) No 910/2014"),
           ["32(1) > 32014R0910", "40 > 32014R0910", "5 > 32014R0910", "7(2) > 32014R0910", "8 > 32014R0910"])
    gelijk(gelinkt("artikel 13, lid 3, artikel 15, lid 3, of artikel 16, lid 3, van Richtlijn (EU) 2016/680", "nl"),
           ["13(3) > 32016L0680", "15(3) > 32016L0680", "16(3) > 32016L0680"])

@geval
def link_bij_meer_handelingen_tegelijk():
    """'Article 16 of Regulations A, B and C' hoort bij drie wetten: geen link."""
    gelijk(gelinkt("Article 16(1) of Regulations (EU) No 1093/2010, (EU) No 1094/2010 and (EU) No 1095/2010"), ["16(1) > None"])
    gelijk(gelinkt("artikel 16, lid 1, van de Verordeningen (EU) nr. 1093/2010, (EU) nr. 1094/2010 en (EU) nr. 1095/2010", "nl"), ["16(1) > None"])

@geval
def link_in_een_wijzigingsbepaling():
    """In 'Regulation X is amended as follows' gaan de artikelen in de punten eronder over X, niet over deze wet."""
    gelijk(gelinkt([("Regulation (EC) No 1060/2009 is amended as follows:", 0), ("Article 6 is replaced by the following:", 1), ("in Annex I, point 4 is deleted;", 1)]),
           ["6 > 32009R1060", "I > None"])
    gelijk(gelinkt([("Verordening (EG) nr. 1060/2009 wordt als volgt gewijzigd:", 0), ("artikel 6 wordt vervangen door:", 1)], "nl"), ["6 > 32009R1060"])
    gelijk(gelinkt("Article 6 is replaced by the following:", wijzigt=True), ["6 > None"])

@geval
def link_in_een_lijst_onder_een_aanhef():
    """'the following provisions of Regulation X:' met de artikelen als punten eronder."""
    gelijk(gelinkt([("rights provided for in the following provisions of Regulation (EU) 2018/1725:", 0), ("Article 14 (transparent information);", 1)]), ["14 > 32018R1725"])
    gelijk(gelinkt([("in de volgende bepalingen van Verordening (EU) 2018/1725:", 0), ("artikel 14 (transparante informatie);", 1)], "nl"), ["14 > 32018R1725"])

@geval
def link_naar_een_bijlage_van_een_andere_handeling():
    """Bijlage I van een andere handeling ging naar de eigen bijlage I, en een artikel uit zo'n bijlage naar het eigen artikel."""
    gelijk(gelinkt("listed in Section A of Annex I to Regulation (EU) 2024/1689"), ["I > 32024R1689"])
    gelijk(gelinkt("de in bijlage I bij Verordening (EU) 2024/1689 vermelde wetgeving", "nl"), ["I > 32024R1689"])
    gelijk(gelinkt("Article 2(3) of the Annex to Recommendation 2003/361/EC"), ["2(3) > 32003H0361"])
    gelijk(gelinkt("Article 3(4) of the Annex to that Recommendation"), ["3(4) > None"])
    gelijk(gelinkt("de technische specificaties van bijlage I bis", "nl"), ["Ia > 32025R0100"])

@geval
def link_naar_handvest_en_verdragen():
    """Artikel 8 van het Handvest ging naar artikel 8 van de wet. Herkend: Handvest, VWEU en VEU; een ander verdrag geeft geen link."""
    gelijk(gelinkt("Article 1, Article 3(1) and Articles 4, 7 and 8 of the Charter"), ["1 > 12016P", "3(1) > 12016P", "4 > 12016P", "7 > 12016P", "8 > 12016P"])
    gelijk(gelinkt("artikel 8, lid 1, van het Handvest van de grondrechten van de Europese Unie en artikel 16, lid 1, VWEU", "nl"), ["8(1) > 12016P", "16(1) > 12016E"])
    gelijk(gelinkt("the principle of subsidiarity as set out in Article 5 of the Treaty on European Union"), ["5 > 12016M"])
    for t in ("in accordance with Article 11 of the Treaty", "Article 6 of Protocol No 21 on the position of Ireland", "Article 8 of Convention 108",
              "Article 8 of the European Convention for the Protection of Human Rights"):
        assert all(x.endswith("> None") for x in gelinkt(t)), (t, gelinkt(t))
    a = links.Adressen({"12016P008": "treaty/char_2016/art_8"})
    assert a.eurlex(links.Ref(soort="art", nr="8", celex="12016P"), "nl") == "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:12016P008"

@geval
def link_bij_buitenlands_recht():
    """Adequaatheidsbesluiten: 'Article 15 PIPA' ging naar artikel 15 van het besluit."""
    for t in ("Article 15 PIPA", "Article 6 of the UK GDPR", "Article 17 of the Act on Wiretapping", "pursuant to Article 12 of the Constitution"):
        assert all(x.endswith("> None") for x in gelinkt(t)), (t, gelinkt(t))
    gelijk(gelinkt("artikel 3 van het Statuut van de ambtenaren", "nl"), ["3 > None"])
    gelijk(gelinkt("in accordance with Article 3", soort="bijlage", bijlage_eigen=False), ["3 > None"])

@geval
def link_in_een_uitvoeringshandeling():
    """Een uitvoeringshandeling noemt een artikel van haar basiswet soms zonder naam: twijfel, dus geen link."""
    gelijk(gelinkt("submissions pursuant to Article 3, requests pursuant to Article 8(3) and notifications pursuant to Articles 14 and 15 of Regulation (EU) 2022/1925", hoofd=False),
           ["3 > None", "8(3) > None", "14 > 32022R1925", "15 > 32022R1925"])
    gelijk(gelinkt("the list referred to in Article 2", hoofd=False), ["2 > 32025R0100"])

@geval
def link_naar_een_artikel_dat_niet_bestaat():
    """'Article 101' in een wet met twintig artikelen gaat over iets anders. Een onbekend CELEX-nummer geeft geen link, wel een melding."""
    gelijk(gelinkt("proceedings under Article 101"), ["101 > None"])
    gelijk(gelinkt("Article 2 and point (a) of Article 3(1)"), ["2 > 32025R0100", "3(1) > 32025R0100"])
    a = links.Adressen({"32016R0679": "reg/2016/679", "32018R1972": None})
    r = lambda c: links.Ref(soort="naam", celex=c)
    assert a.eurlex(r("32016R0679"), "en") and not a.eurlex(r("32018R1972"), "en") and not a.melding()
    assert not a.eurlex(r("32099R0001"), "en") and "32099R0001" in a.melding()[0]

@geval
def nieuw_celex_nummer_nazoeken():
    """Onbekende nummers worden bij het ophalen nagezocht. Zonder iets nieuws, of als Cellar niet antwoordt, blijft het bestand gelijk."""
    import celex_nazoeken as c, contextlib, io, tempfile
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as uit:
        pad = os.path.join(d, "bekend.json")
        c.schrijf({"32016R0679": "reg/2016/679", "32018R1972": None}, pad)
        begin = open(pad).read()
        def stuk(n): raise OSError("geen verbinding")
        assert not c.vul_aan(["32026R0001"], pad, stuk) and "LET OP" in uit.getvalue() and open(pad).read() == begin
        assert not c.vul_aan(["32016R0679"], pad, stuk)                      # al bekend: geen vraag
        assert not c.vul_aan(["32018R1972"], pad, lambda n: {}) and open(pad).read() == begin
        er = {"32026L0001": "dir/2026/1", "32026D0002": ""}
        assert c.vul_aan(["32026R0001", "32026D0002"], pad, lambda n: {x: er[x] for x in n if x in er})
        gelijk(list(c.lees(pad).items()), [("32016R0679", "reg/2016/679"), ("32018R1972", None), ("32026D0002", ""), ("32026L0001", "dir/2026/1"), ("32026R0001", None)])
        assert links.Adressen(c.lees(pad)).bestaat("32026D0002") and not links.Adressen(c.lees(pad)).bestaat("32026R0001")

@geval
def linktest_zelf():
    """De eigen herkenning van test_links.py: drie zinnen waarin zij een foute link goed vond, en het opmerken van verdwenen links."""
    import test_links as t
    def leest(taal, plaats, *zinnen, wet="32025R0100"):
        act = t.Handeling(wet, {"art-4": set(), "art-5": set(), "annex-III": set(), "annex-V": set()})
        regels = [{"t": z, "lid": lid, "lb": "", "d": 0, "tabel": False} for lid, z in zinnen]
        verw = t.verwijzingen_in(regels, taal, act, plaats, None, lambda c, s, n, l: ("art-" if s == "art" else "annex-") + n in act.eenheden if c == wet else None)
        t.zelfde_opsomming([("x", taal, act, regels, verw)])
        return [f"{v.n} > {v.doc}" for l in verw for v in l if v.soort != "handeling"]
    gelijk(leest("en", "artikel", ("1", "users of the services listed in Annex III and referred to in Article 7 of Regulation (EU) 2018/1724;")), ["III > None", "7 > 32018R1724"])
    gelijk(leest("nl", "artikel", ("1", "gebruikers van de in bijlage III vermelde diensten, waarnaar in artikel 7 van Verordening (EU) 2018/1724 wordt verwezen;")), ["III > None", "7 > 32018R1724"])
    gelijk(leest("en", "artikel", ("", "Decision 2009/766/EC is hereby repealed. Its Article 5 and its Annex shall remain applicable.")), ["5 > 32009D0766"])
    gelijk(leest("nl", "artikel", ("", "Beschikking 2009/766/EG wordt ingetrokken. Artikel 5 en de bijlage daarbij blijven van toepassing.")), ["5 > 32009D0766"])
    gelijk(leest("en", "bijlage", ("", "Point V.1 of Annex V to Implementing Regulation (EU) 2024/482 is replaced by the following:"), ("", "‘V.1 Certification report"),
                 ("12", "the level referred to in Article 4 of this Regulation"), ("15", "in accordance with Annex V to this Regulation.’")), ["V > 32024R0482", "4 > 32024R0482", "V > 32024R0482"])
    oud = {"p en": "a", "p w en": [100, 20]}
    assert not t.vergelijk_stand(oud, oud) and not t.vergelijk_stand(oud, {"p en": "a", "p w en": [101, 19], "p nieuw en": [0, 9]})
    assert t.vergelijk_stand(oud, {"p en": "a", "p w en": [99, 21]})            # zelfde tekst, een link weg
    assert not t.vergelijk_stand(oud, {"p en": "b", "p w en": [90, 19]})        # artikelen vervallen
    assert not t.vergelijk_stand(oud, {"p en": "b", "p w en": [130, 32]})       # nieuwe tekst
    assert t.vergelijk_stand(oud, {"p en": "b", "p w en": [90, 30]})            # de tekst is bijna gelijk, tien links zijn weg

@geval
def link_met_latijnse_nummers():
    """'artikel 126bis', '5 septies, lid 1 bis' en een los 'lid' of 'punt' erachter."""
    ja = lambda nr, lid: True
    gelijk(gelinkt("artikel 126bis, artikel 5 septies, lid 1 bis, en de artikelen 5 bis, 45 terdecies en 46 ter", "nl", heeft=ja),
           ["126a > 32025R0100", "5f(1a) > 32025R0100", "5a > 32025R0100", "45l > 32025R0100", "46b > 32025R0100"])
    gelijk(gelinkt("artikel 6, lid 1, eerste alinea, onder a), en artikel 9, lid 2, punt b), van Verordening (EU) 2016/679", "nl"), ["6(1) > 32016R0679", "9(2) > 32016R0679"])

@geval
def link_engels_en_nederlands_gelijk():
    """Noemt het Nederlands een andere wet dan het Engels, dan in geen van beide een link. Een nummer dat niet bestaat telt niet mee."""
    def samen(en, nl, bestaat=lambda c: True):
        a, b = (links.verwijzingen([[(t, 0)]], taal, STUK)[0][0] for t, taal in ((en, "en"), (nl, "nl")))
        links.vergelijk(a, b, STUK["celex"], bestaat)
        return [[r.celex for r in x if r.soort == "art"] for x in (a, b)]
    gelijk(samen("Article 7 of this Regulation", "artikel 7 van Verordening (EU) 2016/679"), [[None], [None]])
    gelijk(samen("Article 2(1) of the Convention", "als bedoeld in artikel 2, lid 1, wat betreft"), [[None], [None]])
    # "of this Regulation" zegt het zelf; "die verordening" is afgeleid (2024/1774 art. 36)
    gelijk(samen("under Regulation (EU) 2022/2554 in accordance with Article 7 of this Regulation", "uit hoofde van Verordening (EU) 2022/2554 overeenkomstig artikel 7 van die verordening"),
           [["32025R0100"], [None]])
    gelijk(samen("Article 61 of Directive (EU) 2018/1972", "artikel 61 van Verordening (EU) 2018/1972", lambda c: c != "32018R1972"), [["32018L1972"], [None]])

@geval
def link_bijlage_samen_met_een_artikel_van_een_andere_wet():
    """2020/1121 art. 1: 'listed in Annex III and referred to in Article 7 of Regulation (EU) 2018/1724' ging naar de eigen bijlage III."""
    for t, taal in (("services listed in Annex III and referred to in Article 7 of Regulation (EU) 2018/1724", "en"),
                    ("de in bijlage III vermelde diensten voor ondersteuning, waarnaar in artikel 7 van Verordening (EU) 2018/1724 wordt verwezen", "nl"),
                    ("de diensten vermeld in bijlage III en bedoeld in artikel 7 van Verordening (EU) 2018/1724", "nl")):
        gelijk(gelinkt(t, taal, hoofd=False), ["III > None", "7 > 32018R1724"])
    gelijk(gelinkt("use the template laid down in Annex I to submit the report referred to in Article 19(4) of Regulation (EU) 2022/2554", hoofd=False),
           ["I > 32025R0100", "19(4) > 32022R2554"])

@geval
def link_in_de_zin_na_een_intrekking():
    """2022/173 art. 7: 'Decision 2009/766/EC is hereby repealed. Its Article 5 ...' ging naar artikel 5 van het besluit zelf."""
    gelijk(gelinkt("Decision 2009/766/EC is hereby repealed. Its Article 5 and its Annex shall remain applicable."), ["5 > 32009D0766"])
    gelijk(gelinkt("Beschikking 2009/766/EG van de Commissie wordt ingetrokken. Artikel 5 en de bijlage daarbij blijven van toepassing.", "nl"), ["5 > 32009D0766"])
    gelijk(gelinkt("Decision 2009/766/EC is hereby repealed. Article 5 shall remain applicable."), ["5 > None"])
    gelijk(gelinkt("Beschikking 2009/766/EG wordt ingetrokken. Artikel 5 blijft van toepassing.", "nl"), ["5 > None"])
    gelijk(gelinkt("Article 5 and Article 6 apply. Its Article 7 applies."), ["5 > 32025R0100", "6 > 32025R0100", "7 > None"])

@geval
def link_in_nieuwe_tekst_voor_een_andere_wet():
    """2025/2462 bijlage V: na 'Point V.1 of Annex V to Implementing Regulation (EU) 2024/482 is replaced by the following:' is 'this Regulation' 2024/482."""
    kop = {"en": ["Point V.1 of Annex V to Implementing Regulation (EU) 2024/482 is replaced by the following:",
                  "In the table in Annex II to Implementing Regulation (EU) 2024/482, the entry ‘Starting’ is replaced by the following:",
                  "In Part C1, in the table, of Annex II to Implementing Regulation (EU) 2024/482, the following entry is added:",
                  "Section 2 of Annex II to Implementing Regulation (EU) 2024/482 is deleted and replaced by the following:"],
           "nl": ["Punt V.1 van bijlage V bij Uitvoeringsverordening (EU) 2024/482 wordt vervangen door:",
                  "In de tabel in bijlage II bij Uitvoeringsverordening (EU) 2024/482 wordt de vermelding “Starten” vervangen door:",
                  "In deel IV.3 van bijlage IV bij Uitvoeringsverordening (EU) 2024/482 worden de punten 5 en 6 vervangen door:",
                  "Artikel 4 van Uitvoeringsverordening (EU) 2024/482 komt te luiden:"]}
    for taal, tekst in (("en", ["‘V.1 Certification report", "as referred to in Article 4 of this Regulation, and point V.2 of Annex V to this Regulation.’"]),
                        ("nl", ["“V.1 Certificeringsrapport", "als bedoeld in artikel 4 van deze verordening, en punt V.2 van bijlage V bij deze verordening.”"])):
        for k in kop[taal]:
            gelijk(gelinkt([(k, 0)] + [(t, 0) for t in tekst], taal, soort="bijlage", wijzigt=True, hoofd=False)[-2:], ["4 > 32024R0482", "V > 32024R0482"])
        # de opdracht staat in het artikel, de bijlage zelf is alleen nieuwe tekst: van wie "deze verordening" is, is niet zeker
        gelijk(gelinkt(tekst[1], taal, soort="bijlage", wijzigt=True, hoofd=False), ["4 > None", "V > None"])
    gelijk(gelinkt("Annex I is replaced by the text in Annex I to this Regulation;", wijzigt=True, hoofd=False), ["I > None", "I > 32025R0100"])

@geval
def link_met_deze_wet_erbij():
    """'Article 2 to this Regulation', 'onderhavig besluit' en 'Annex VII or parts thereof' gaven ten onrechte geen link."""
    gelijk(gelinkt("the deadline for publication set out in Article 2 to this Regulation applies"), ["2 > 32025R0100"])
    gelijk(gelinkt("overeenkomstig artikel 6 van onderhavig besluit", "nl", celex="32025D0100"), ["6 > 32025D0100"])
    gelijk(gelinkt("the procedure referred to in Annex VII or parts thereof"), ["VII > 32025R0100"])
    gelijk(gelinkt("de procedure als bedoeld in bijlage VII of delen daarvan", "nl"), ["VII > 32025R0100"])

@geval
def link_naar_de_concordantietabel():
    """EECC art. 125: na 'Article 5 of Decision No 243/2012/EU is deleted' verviel de link naar de eigen concordantietabel."""
    gelijk(gelinkt([("Article 5 of Decision No 243/2012/EU is deleted with effect from 21 December 2020.", 0),
                    ("References to the repealed Directives shall be construed as references to this Regulation and shall be read in accordance with the correlation table in Annex XIII.", 0)]),
           ["5 > 32012D0243", "XIII > 32025R0100"])
    gelijk(gelinkt([("Artikel 5 van Besluit nr. 243/2012/EU wordt geschrapt.", 0),
                    ("Verwijzingen naar de ingetrokken richtlijnen gelden als verwijzingen naar de onderhavige verordening en worden gelezen volgens de concordantietabel in bijlage XIII.", 0)], "nl"),
           ["5 > 32012D0243", "XIII > 32025R0100"])

@geval
def link_naar_het_lid():
    """'Article 3(2)' gaat in het Engels naar lid 2 (#wet/art-3-2) en een definitie naar art-2-def-1; vervallen de ankers, dan valt dit geval om."""
    from lezer_links import zet_links
    par = lambda n, t, **k: {"n": n, "b": [[{"t": t}]], **k}
    def eenheid(i, en, nl, **k):
        return {"id": i, "titel": {"en": "", "nl": ""}, "en": [par(n, t, **k) for n, t in en], "nl": [par(n, t, **k) for n, t in nl]}
    h = {"id": "wet", "celex": "32025R0100", "hoofd": True, "wijzigt": False, "titel": {"en": "Regulation", "nl": "Verordening"}, "overwegingen": [], "eenheden": [
        eenheid("art-2", [("1", "‘data’ means data")], [("1", "„data”: data")], k="d"),
        eenheid("art-3", [("1", "One."), ("2", "Two.")], [("1", "Een."), ("2", "Twee.")]),
        eenheid("art-4", [("1", "As referred to in Article 3(2) and Article 2(1), and in Article 3.")], [("1", "Als bedoeld in artikel 3, lid 2, en artikel 2, punt 1, en in artikel 3.")])]}
    w = {"handelingen": [h, {"id": "uitv", "celex": "32025R0200", "hoofd": False, "wijzigt": False, "titel": {"en": "Implementing Regulation", "nl": "Uitvoeringsverordening"},
                             "overwegingen": [], "eenheden": [eenheid("art-1", [("1", "Article 3(1) of Regulation (EU) 2025/100")], [("1", "artikel 3, lid 1, van Verordening (EU) 2025/100")])]}]}
    zet_links(w, {})
    doelen = lambda u, taal: [x[2] for p in u[taal] for b in p["b"] for s in b for x in s.get("x", [])]
    gelijk(doelen(h["eenheden"][2], "en"), ["#wet/art-3-2", "#wet/art-2-def-1", "#wet/art-3"])
    gelijk(doelen(h["eenheden"][2], "nl"), ["#wet/art-3", "#wet/art-2", "#wet/art-3"])
    gelijk(doelen(w["handelingen"][1]["eenheden"][0], "en")[0], "#wet/art-3-1")

@geval
def link_verandert_de_tekst_niet():
    """De links staan naast de tekst: met voetnoten en vaste spaties blijft elk teken staan."""
    import re
    t = "Article\u00a05(1) of Regulation (EU) 2016/679 {fn:3} and Article 7 & 8"
    x = [(r.wb, r.e, "<a>") for r in links.verwijzingen([[(t, 0)]], "en", STUK)[0][0] if r.soort == "art" and r.celex]
    h = links.met_links(t, x, lambda d: d)
    assert re.sub(r"</?a>", "", h) == t and h.startswith("<a>Article\u00a05(1)</a> of "), h
    assert [t[b:e] for b, e, _ in x][-1] == "Article 7", x

@geval
def verwezen_vanuit_volgt_de_links():
    """eIDAS-pagina: het paneel stond vast in extra.json en noemde bij artikel 2 ook artikel 2 van andere wetten."""
    import verwezen_vanuit as V
    h = 'as defined in Article 2 of Regulation (EU) 2016/679 and in Article <a class="xref" href="#art-3">3</a>, point (1);'
    assert list(V.citaten(h)) == [("art-3", "as defined in Article 2 of Regulation (EU) 2016/679 and in Article <b>3</b>, point (1);")], list(V.citaten(h))
    ruw = '<h2 id="cir-1-annex-ii">BIJLAGE II</h2><p>zie artikel 4</p>'
    assert list(V.uit_ruw(ruw)) == [("cir-1-annex-ii", "bijlage II", "zie artikel 4")], list(V.uit_ruw(ruw))

# ---------- verwijzingen tussen de wetten ----------

@geval
def verwijzingen_herkennen():
    """bouw/verwijzingen.py: nummers in drie vormen en het artikel ervoor (chorddiagram, 7 december 2026)."""
    import verwijzingen as V
    t = "personal data as defined in Article 4, point (1), of Regulation (EU) 2016/679, Regulation (EU) No 910/2014 and Directive 2002/58/EC"
    r = [x for x in links.verwijzingen([[(t, 0)]], "en", STUK)[0][0]]
    assert [x.celex for x in r if x.soort == "naam"] == ["32016R0679", "32014R0910", "32002L0058"], r
    assert [(x.nr, x.celex) for x in r if x.soort == "art"] == [("4", "32016R0679")], r
    voor = t[:r[0].e]
    assert V.DEFINITIE.search(voor)

@geval
def tekstverlies_gevonden_met_de_tekstvergelijking():
    """Gevonden met test_tekst.py (8 december 2026), elk geval naar een echte bron:
    bijlage met leeg id anx_ (2023/1795 NL, 2024/607 NL) en bijlage zonder id (2021/915 NL) werden overgeslagen;
    een los deel na een bijlage (2022/254: het Koreaanse rechtskader) viel weg; een tabel met drie kolommen in een punt
    (2026/1731 bijlage I) verdween; de kop van een aangehaald artikel ("‘Article 4") viel weg; U+F106 voor een vast
    koppelteken (Cyberbeveiligingsverordening NL); de titel in eli-title zonder stitle-article-norm (Gigabit-verordening);
    een tweede title-annex-1 als titel (AI-verordening bijlage X); herkomsttekens ⟦…⟧ in tabelcellen (2018/1724)."""
    oud = omzetten.TABELLEN
    try:
        omzetten.TABELLEN = True
        oj = {e["id"]: e for e in bron("tekstverlies_oj.xhtml")}
        cons = {e["id"]: e for e in bron("tekstverlies_cons.xhtml")}
    finally:
        omzetten.TABELLEN = oud
    tekst = lambda e: [sg["t"] for p in e["paras"] for b in p["b"] for sg in b]
    assert sorted(oj) == ["annex", "annex-I", "art-1"], sorted(oj)
    assert "‘Article 4" in tekst(oj["art-1"]), tekst(oj["art-1"])
    t = tekst(oj["annex-I"])
    assert "Eisen voor het ICT\u2011product." in t, t
    assert "Tekst van het losse deel na de bijlage." in t, t
    tab = next(sg for p in oj["annex-I"]["paras"] for b in p["b"] for sg in b if sg.get("tabel"))
    assert tab["tabel"][1] == ["family_name", "family_name", "tstr"], tab
    assert tekst(oj["annex"]) == ["Standaardcontractbepalingen zonder anx-id."], tekst(oj["annex"])
    assert cons["art-1"]["title"] == "Subject matter and scope", cons["art-1"]
    assert cons["annex-X"]["title"] == "Union legislative acts on large-scale IT systems", cons["annex-X"]["title"]
    assert "1. Schengen Information System" in tekst(cons["annex-X"]), tekst(cons["annex-X"])
    assert "⟦" not in json.dumps(cons, ensure_ascii=False), "herkomstteken in de tekst"
    tab = next(sg for p in cons["annex-X"]["paras"] for b in p["b"] for sg in b if sg.get("tabel"))
    assert tab.get("s") == "I" and tab["tabel"][0][0] == "Area", tab

@geval
def kleine_verliezen_gevonden_met_de_tekstvergelijking():
    """De 24 kleine verliezen van test_tekst.py (8 december 2026): exponent "10 25" (AI-verordening art. 51), het
    nummer van een leeg punt (2021/915 bijlage I) en van een punt dat met punten begint (2026/1731 bijlage XII), een
    derde kopregel (2023/1795 bijlage VII), het kopje "Notes" (2025/1410), de inhoudsopgave als tabellen van drie
    kolommen (2022/254), een noot met sterretje bij een bijlage (2020/1121), losse tekst in een tabelcel (2024/436),
    punt (i) met alleen streepjes (2017/1132 art. 37), de titel van AI-bijlage XIV, en een besluit zonder artikelen
    (2022/480)."""
    oud = omzetten.TABELLEN
    try:
        omzetten.TABELLEN = True
        oj = {e["id"]: e for e in bron("kleine_verliezen_oj.xhtml")}
        zonder = bron("zonder_artikelen.xhtml")
        cons = {e["id"]: e for e in bron("bijlage_cons_titel.xhtml")}
    finally:
        omzetten.TABELLEN = oud
    segs = lambda e: [sg for p in e["paras"] for b in p["b"] for sg in b]
    assert "greater than 10²⁵ for the 1st time." in segs(oj["art-1"])[0]["t"], segs(oj["art-1"])[0]
    a = segs(oj["annex-I"])
    t = [sg.get("t") for sg in a]
    assert "WASHINGTON, DC 20511" in t and "Notes" in t, t
    labels = [sg.get("l") for sg in a]
    assert labels[labels.index("1"):labels.index("1") + 4] == ["1", "2", "7", "5.1"], labels
    toc = next(sg for sg in a if sg.get("tabel") and sg["tabel"][0][0] == "I.")
    assert [r[0] for r in toc["tabel"]] == ["I.", "II."] and "los_tabel" not in toc, toc
    cel = next(sg for sg in a if sg.get("tabel") and "Type of service" in sg["tabel"][0][0])
    assert cel["tabel"][0][0] == "Type of service *", cel["tabel"]
    assert "For each member of the team, provide:" in cel["tabel"][0][1].split("\n"), cel["tabel"]
    assert any(x.startswith("* If a page contains") for x in t), t
    assert [e["id"] for e in zonder] == ["tekst"] and zonder[0].get("tekst"), zonder
    z = [sg["t"] for sg in segs(zonder[0])]
    assert z[0] == "The European Parliament," and z[-1] == "Decides to set up a committee of inquiry;", z
    assert "The President" not in z and not any("OJ L 1" in x for x in z), z
    assert ("i", "") in [(sg.get("l"), sg["t"]) for sg in segs(cons["art-1"])], segs(cons["art-1"])
    assert cons["annex-XIV"]["title"] == "", cons["annex-XIV"]["title"]
    assert "1. Introduction" in [sg["t"] for sg in segs(cons["annex-XIV"])]
    from koppelen import koppel
    assert koppel(zonder, zonder)[0][0]["id"] == "tekst"

@geval
def overweging_met_opsomming():
    """EHDS overweging 105: de opsomming staat in geneste tabellen; naar_lezer nam de laatste cel van de hele
    overweging en toonde alleen het laatste punt (8 december 2026)."""
    from bs4 import BeautifulSoup
    import naar_lezer
    s = BeautifulSoup(open(os.path.join(HIER, "testgevallen", "overweging_met_opsomming.xhtml"), encoding="utf-8").read(), "lxml")
    t = naar_lezer.overwegingen(s)["105"]
    assert t.startswith("Implementing powers") and "proxy services" in t and t.endswith("EHDS Board."), t

@geval
def voetnoot_alleen_aan_het_begin_van_een_cel():
    """NIS2 bijlage I: de titel van de richtlijn uit voetnoot 1 staat ook midden in een cel; tabelnoten zette daar een
    tweede {noot:1} ("of¹ Directive (EU) 2019/944"). Gevonden met test_browser.py (8 december 2026)."""
    from naar_lezer import tabelnoten
    s = {"t": "Electricity undertakings ( 1 ) Directive (EU) 2019/944 of the European Parliament and of the Council",
         "tabel": [["Sector", "Electricity undertakings as defined in Article 2 of Directive (EU) 2019/944 of the European Parliament and of the Council {fn:1}"],
                   ["", "Directive (EU) 2019/944 of the European Parliament and of the Council"]]}
    tabelnoten(s)
    assert "{noot:1} Directive" not in s["tabel"][0][1], s["tabel"][0][1]
    assert s["tabel"][1][1].startswith("{noot:1} Directive"), s["tabel"][1][1]

# ---------- begrippen met een definitiepopup (bouw/definities.py) ----------

def gemarkeerd(defs, en=None, nl=None, wet="proef", eigen=None):
    """De gemarkeerde woorden in een lid, per taal. defs: [(Engels, Nederlands, bereik), ...]; en/nl: een tekst of een lijst segmenten."""
    lijst = definities.Lijst([{"k": i, "en": d[0], "nl": d[1], "wet": wet, "geldt": d[2] if len(d) > 2 else None} for i, d in enumerate(defs)])
    st = {t: [x] if isinstance(x, str) else x for t, x in (("en", en), ("nl", nl)) if x}
    r = definities.markeer(lijst, {t: [definities.Plat(x) for x in xs] for t, xs in st.items()}, eigen)
    uit = {t: [xs[j][b:e] for j, rij in enumerate(r[t]) for b, e, _ in rij] for t, xs in st.items()}
    return uit if len(uit) > 1 else next(iter(uit.values()))

@geval
def meervoud_van_begrippen():
    """8 december 2026: "consumers" en "bevoegde autoriteiten" horen bij hun begrip, "data" en "gegevens" krijgen geen vorm. Stond in
    test_vormen.js, voor de regels die toen in lezer.js zaten."""
    for term, taal, vorm in [("consumer", "en", "consumers"), ("entity", "en", "entities"), ("personal data breach", "en", "personal data breaches"),
            ("provider of trust services", "en", "providers of trust services"), ("small enterprises", "en", "small enterprise"), ("online platform", "en", "online platforms"),
            ("process", "en", "processes"), ("consument", "nl", "consumenten"), ("bevoegde autoriteit", "nl", "bevoegde autoriteiten"), ("lidstaat", "nl", "lidstaten"),
            ("persoon", "nl", "personen"), ("verwerker", "nl", "verwerkers"), ("onlineplatform", "nl", "onlineplatforms"), ("handelaar", "nl", "handelaren"),
            ("risico", "nl", "risico's"), ("instantie", "nl", "instanties"), ("elektronisch identificatiemiddel", "nl", "elektronische identificatiemiddelen"),
            ("ondernemingen", "nl", "onderneming"), ("kwetsbaarheid", "nl", "kwetsbaarheden"), ("geavanceerd elektronisch zegel", "nl", "geavanceerde elektronische zegels"),
            ("gekwalificeerd certificaat voor elektronische zegels", "nl", "gekwalificeerde certificaten voor elektronische zegels")]:
        assert vorm in definities.vormen(term, taal), f"{term} mist {vorm}: {definities.vormen(term, taal)}"
    for term, taal, vorm in [("data", "en", "datas"), ("means", "en", "mean"), ("access", "en", "acces"), ("persoonsgegevens", "nl", "persoonsgegeven"),
            ("gegevens", "nl", "gegeven"), ("workers", "en", "worker"), ("microenterprises", "en", "microenterprise")]:
        assert vorm not in definities.vormen(term, taal), f"{term} geeft ten onrechte {vorm}"

@geval
def begrip_alleen_binnen_zijn_bereik():
    """Richtlijn 2017/1132: 'company' is in art. 86b, 119 en 160b telkens iets anders, elk 'for the purposes of this Chapter'."""
    indeling = [{"niveau": 2, "items": ["art-86a", "art-86b", "art-86c"]}, {"niveau": 2, "items": ["art-118", "art-119"]}]
    gelijk(definities.bereik("For the purposes of this Chapter:", "en", "art-86b", indeling), frozenset(["art-86a", "art-86b", "art-86c"]))
    gelijk(definities.bereik("Voor de toepassing van deze bijlage wordt verstaan onder:", "nl", "annex", indeling), frozenset(["annex"]))
    gelijk(definities.bereik("For the purposes of this Section:", "en", "art-9", indeling), frozenset())     # afdeling niet gevonden: nergens
    gelijk(definities.bereik("For the purposes of this Directive:", "en", "art-2", indeling), None)
    # twee keer hetzelfde begrip met hetzelfde bereik: niet te zeggen welke het is
    gelijk(gemarkeerd([("control risk", "controlerisico"), ("control risk", "controlerisico")], "the control risk is high"), [])

@geval
def gewoon_woord_is_geen_begrip():
    """'to control', 'the risk of', 'calls for' en 'derde land' kregen de definitie van control, risk, call en derde."""
    en = lambda term, t, **k: gemarkeerd([(term, None)], t, **k)
    nl = lambda term, t, **k: gemarkeerd([(None, term)], nl=t, **k)
    gelijk(en("control", "Undertakings to control the use of it"), [])
    gelijk(en("test", "Providers shall test the system"), [])
    gelijk(en("risk", "They run the risk of a fine and are at risk"), [])
    gelijk(en("risk", "The system presents a risk to health"), ["risk"])
    gelijk(en("product", "for products and services"), [])
    gelijk(en("user", "the user interface and the end-user"), [])
    gelijk(en("user", "the rights of the user of the service"), ["user"])
    gelijk(nl("derde", "doorgifte aan een derde land"), [])
    gelijk(nl("derde", "gegevens van een derde, behalve"), ["derde"])
    gelijk(gemarkeerd([("subject", "proefpersoon")], "The authority shall be subject to the rules, and subjects may object", "De autoriteit valt onder de regels"), {"en": [], "nl": []})
    # in de andere taal staat iets anders: "zorgen" is geen "care"
    gelijk(gemarkeerd([("care", "zorg")], "access to care and medicine", "toegang tot hulp en medicijnen"), {"en": [], "nl": []})

@geval
def begrip_in_een_langer_begrip():
    """'data' in 'personal data' en 'provider' in 'service provider' zijn een ander begrip, ook als het langere hier niet is gedefinieerd."""
    gelijk(gemarkeerd([("data", "gegevens"), ("personal data", "persoonsgegevens")], "the personal data, and the data of others"), ["personal data", "data"])
    gelijk(gemarkeerd([("provider", None)], "a service provider or the provider of the system"), ["provider"])
    gelijk(gemarkeerd([("controller", None)], "the joint controller and the controller"), ["controller"])
    gelijk(gemarkeerd([("trust service", None)], "a qualified trust service provider"), [])

@geval
def begrip_van_een_andere_wet():
    """De titel van een andere handeling, 'as defined in' een andere wet, een citaat, nieuwe tekst voor een andere wet en de eigen definitie."""
    d = [("personal data", "persoonsgegevens"), ("electronic signature", "elektronische handtekening")]
    gelijk(gemarkeerd(d, "Regulation (EU) 2016/679 of the European Parliament and of the Council of 27 April 2016 on the protection of personal data {fn:3} applies to personal data."), ["personal data"])
    gelijk(gemarkeerd(d, "an electronic signature as defined in Article 3 of Regulation (EU) No 910/2014 and an electronic signature as defined in this Regulation"), ["electronic signature"])
    gelijk(gemarkeerd(d, "the words ‘personal data’ and personal data"), ["personal data"])
    gelijk(gemarkeerd(d, ["Article 5 is replaced by the following:", "‘1. Personal data shall be kept.", "2. The personal data are deleted.’", "personal data"]), ["personal data"])
    gelijk(gemarkeerd(d, "‘electronic signature’ means personal data; the electronic signature", eigen={"en": {0: {1}}}), ["personal data"])

@geval
def begrip_in_een_titel_of_naam():
    """28 december 2026: titels van normen, mededelingen en verdragen en namen van organen kregen een stippellijn."""
    d = [("electronic signature", "elektronische handtekening"), ("cybersecurity", "cyberbeveiliging"), ("personal data", "persoonsgegevens"), ("semiconductor", "halfgeleider")]
    gelijk(gemarkeerd(d, "ETSI EN 319 411-2 V2.5.1 (2023-10) — Policy requirements for electronic signatures"), [])
    gelijk(gemarkeerd(d, "ETSI EN 319 401, the provider shall protect electronic signatures"), ["electronic signatures"])
    gelijk(gemarkeerd(d, "The Council Conclusions of 2 December 2020 on the cybersecurity of connected devices are clear that cybersecurity is important."), ["cybersecurity"])
    gelijk(gemarkeerd(d, nl="In Verklaring nr. 21 betreffende de bescherming van persoonsgegevens is erkend dat persoonsgegevens regels vergen."), ["persoonsgegevens"])
    gelijk(gemarkeerd(d, nl="De Europese Raad voor halfgeleiders adviseert over halfgeleiders."), ["halfgeleiders"])

@geval
def begrip_in_tekst_over_een_andere_wet():
    """Nieuwe tekst voor een andere wet zonder aanhalingstekens (DORA art. 60), een zin die zegt wat een andere wet regelt, en een begrip dat
    enkele woorden verder een definitie van elders krijgt (AMLR: 'geldmiddelen van hun cliënt als gedefinieerd in ...')."""
    eigen = definities.zelf_nummers("32022R2554")
    w = lambda titel, *t, taal="en": definities.wijzigt_andere_wet(titel, t, taal, eigen)
    assert w("Amendments to Regulation (EU) No 648/2012", "Article 26 is replaced")
    assert w("Wijzigingen van Verordening (EU) nr. 648/2012", taal="nl")
    assert w("", "Annex I to Regulation (EU) 2021/694 is amended as follows:")
    assert not w("Amendments to Annex III", "Regulation (EU) 2022/2554 is amended as follows:")       # de wet zelf
    assert not w("Subject matter", "This Regulation lays down rules. It applies next to Regulation (EU) 2016/679.")
    d = [("document", "document"), ("funds", "geldmiddelen"), ("large-scale incident", None)]
    gelijk(gemarkeerd(d, "Directive 2003/98/EC of the European Parliament and of the Council established rules on any document. The document is public."), ["document"])
    gelijk(gemarkeerd(d, "the funds of their client as defined in Directive (EU) 2015/2366, and the funds of the client"), ["funds"])
    gelijk(gemarkeerd(d, "A large-scale incident should mean an event. The large-scale incident ends."), [])
    gelijk(gemarkeerd([(None, "rechtspersoon")], nl="een rechtspersoon met een overheidstaak als bedoeld in artikel 1 van de Wet bevordering, en de rechtspersoon"), ["rechtspersoon"])

@geval
def begrip_met_een_ander_hoofdwoord():
    """'web browser engine', 'conformity assessment procedure' en 'non-personal data' zijn een ander begrip."""
    d = [("web browser", None), ("conformity assessment", None), ("personal data", None)]
    gelijk(gemarkeerd(d, "a web browser engine, or a web browser"), ["web browser"])
    gelijk(gemarkeerd(d, "the conformity assessment procedure and the conformity assessment required by law"), ["conformity assessment"])
    gelijk(gemarkeerd(d, "non-personal data and personal data"), ["personal data"])
    gelijk(gemarkeerd([("cybersecurity", None)], "cybersecurity related tools, and the cybersecurity related to them"), ["cybersecurity"])

@geval
def alledaags_woord_alleen_in_een_zekere_omgeving():
    """AI-verordening: 'a risk as referred to in Article 79(1)' is een ander risico; eIDAS: 'users' van een website; en in een lid waar het woord
    ergens iets anders is, ook de andere keren niet."""
    ai = lambda t: gemarkeerd([("risk", "risico")], t, wet="ai-act")
    gelijk(ai("an AI system to present a risk to health or safety"), [])
    gelijk(ai("measures to avoid a risk to health or safety"), ["risk"])
    gelijk(ai("The risk is described."), [])
    gelijk(gemarkeerd([("user", None)], "users will have confidence in a website with a trust service", wet="eidas"), [])
    gelijk(gemarkeerd([("user", None)], "the user of the wallet", wet="eidas"), ["user"])
    gelijk(gemarkeerd([("template", None)], ["A template for the digital power of attorney is adopted.", "The template for formation is published."], wet="2017-1132"), [])
    gelijk(gemarkeerd([("supervisory authority", None)], ["The supervisory authority is informed.", "The data subject may object."], wet="amlr"), [])

@geval
def productbegrip_van_een_ander_product():
    """AI-verordening en CRA: 'manufacturer' of 'conformity assessment' van een medisch hulpmiddel of een machine is niet het begrip van deze wet.
    Alleen als de zin zelf een AI-systeem of een product met digitale elementen noemt."""
    d = [("manufacturer", "fabrikant"), ("conformity assessment", "conformiteitsbeoordeling"), ("placing on the market", "in de handel brengen")]
    gelijk(gemarkeerd(d, "The manufacturer of a medical device draws up a declaration.", wet="cra"), [])
    gelijk(gemarkeerd(d, "The manufacturer of a product with digital elements draws up a declaration.", wet="cra"), ["manufacturer"])
    gelijk(gemarkeerd(d, nl="De fabrikant van machines stelt een verklaring op.", wet="cra"), [])
    gelijk(gemarkeerd(d, "The conformity assessment of machinery is carried out by a third party.", wet="ai-act"), [])
    gelijk(gemarkeerd(d, "Before the placing on the market of a high-risk AI system, the file is complete.", wet="ai-act"), ["placing on the market"])
    gelijk(gemarkeerd(d, nl="Voor het in de handel brengen van een AI-systeem met een hoog risico is het dossier volledig.", wet="ai-act"), ["in de handel brengen"])

@geval
def zin_die_de_definitie_uitsluit():
    """2015/1505: 'nationally defined trust services'; 2015/1501: 'additional attributes' van de minimale gegevensset; data-act ow 36."""
    gelijk(gemarkeerd([("trust service", "vertrouwensdienst")], "Member States may add nationally defined trust services to the list.", wet="eidas"), [])
    gelijk(gemarkeerd([("trust service", "vertrouwensdienst")], nl="De lijst bevat nationaal gedefinieerde vertrouwensdiensten.", wet="eidas"), [])
    gelijk(gemarkeerd([("attribute", "attribuut")], "The set may contain one or more of the following additional attributes.", wet="eidas"), [])
    gelijk(gemarkeerd([("interested party", None)], "an interested party within the meaning of Directive (EU) 2015/2366, and the interested party"), [])
    gelijk(gemarkeerd([("interested party", None)], "an interested party within the meaning of this Regulation is informed"), ["interested party"])

@geval
def begrip_in_een_lange_naam():
    """De naam van een groep, comite, netwerk of risicobeoordeling, ook zonder hoofdletters en zonder nummer."""
    d = [("personal data", "persoonsgegevens"), ("cybersecurity", "cyberbeveiliging"), ("semiconductor", "halfgeleider")]
    gelijk(gemarkeerd(d, nl="de groep voor de bescherming van personen in verband met de verwerking van persoonsgegevens"), [])
    gelijk(gemarkeerd(d, "the EU coordinated risk assessment of the cybersecurity of 5G networks"), [])
    gelijk(gemarkeerd(d, "a European network of competence centres in semiconductors shall be established"), [])
    gelijk(gemarkeerd(d, nl="een Europees netwerk van kenniscentra voor halfgeleiders wordt opgericht"), [])

@geval
def instantie_van_een_andere_wet():
    """LED ow 76, CRA art. 12, AI-verordening art. 43, DORA ow 37: een instantie die door of volgens een andere wet bestaat, bevoegd of vrijgesteld is.
    Ook een andere keer in het lid ("those notified bodies") is dan niet zeker. Wie zijn positie van deze wet heeft, blijft gemarkeerd."""
    d = [("supervisory authority", "toezichthoudende autoriteit"), ("notified body", "aangemelde instantie"), ("payment institution", "betalingsinstelling")]
    m = lambda en=None, nl=None: gemarkeerd(d, en, nl)
    gelijk(m("Member States may entrust a supervisory authority already established under Regulation (EU) 2016/679 with the tasks."), [])
    gelijk(m(nl="een toezichthoudende autoriteit die reeds krachtens Verordening (EU) 2016/679 is ingesteld, belasten met de taken"), [])
    gelijk(m("notified bodies which are competent to control the conformity of the systems under Regulation (EU) 2024/1689. Those notified bodies are listed."), [])
    gelijk(m(nl="aangemelde instanties die zijn aangemeld uit hoofde van de in bijlage I vermelde harmonisatiewetgeving van de Unie"), [])
    gelijk(m("electronic money institutions and payment institutions exempted pursuant to Article 9(1) of Directive 2009/110/EC"), [])
    gelijk(m(nl="alle betalingsinstellingen die krachtens artikel 32, lid 1, van Richtlijn (EU) 2015/2366 zijn vrijgesteld"), [])
    gelijk(m("a supervisory authority established under this Regulation is independent"), ["supervisory authority"])
    gelijk(m(nl="een toezichthoudende autoriteit die krachtens deze verordening is ingesteld, is onafhankelijk"), ["toezichthoudende autoriteit"])

@geval
def begrip_in_de_algemene_betekenis():
    """CRA ow 41 en AI-verordening ow 128 ('the commonly established concept of'), EECC ow 211 (artikel 169 VWEU), EAA ow 28 en 90."""
    d = [("substantial modification", "ingrijpende wijziging"), ("consumer", "consument"), ("service provider", "dienstverlener"), ("technical specification", "technische specificatie")]
    m = lambda en=None, nl=None: gemarkeerd(d, en, nl)
    gelijk(m("In line with the commonly established concept of substantial modification for products, it is appropriate."), [])
    gelijk(m(nl="In lijn met het algemeen erkende begrip van ingrijpende wijziging van producten is het passend."), [])
    gelijk(m("The concept of substantial modification is explained."), ["substantial modification"])
    gelijk(m("Under Article 169 TFEU, the Union is to contribute to the protection of consumers. The consumer is informed."), ["consumer"])
    gelijk(m(nl="Krachtens artikel 169 VWEU moet de Unie bijdragen tot de bescherming van de consument."), [])
    gelijk(m("determine a relay service provider, and a service provider"), ["service provider"])
    gelijk(m("For all procurement, the technical specifications are to be drawn up."), [])
    gelijk(m("The technical specifications are adopted by the Commission."), ["technical specifications"])

@geval
def lang_begrip_in_een_andere_vorm():
    """Aanhalingstekens, een verbuiging of een onderbreking: het lange begrip krijgt de stippellijn, of niets, maar nooit het korte."""
    d = [("remote biometric identification system", None), ("real-time remote biometric identification system", None)]
    gelijk(gemarkeerd(d, "the use of a ‘real-time’ remote biometric identification system is allowed"), ["‘real-time’ remote biometric identification system"])
    d = [(None, "elektronischecommunicatienetwerk"), (None, "openbaar elektronischecommunicatienetwerk")]
    gelijk(gemarkeerd(d, nl="aanbieders van openbare elektronischecommunicatienetwerken"), ["openbare elektronischecommunicatienetwerken"])
    gelijk(gemarkeerd(d, nl="aanbieders van niet-openbare elektronischecommunicatienetwerken"), [])
    d = [(None, "elektronisch tijdstempel"), (None, "gekwalificeerde elektronische tijdstempel")]
    gelijk(gemarkeerd(d, nl="een gekwalificeerd elektronisch tijdstempel voldoet"), ["gekwalificeerd elektronisch tijdstempel"])
    gelijk(gemarkeerd([(None, "actief antennesysteem")], nl="de actieve antennesystemen zijn"), ["actieve antennesystemen"])
    d = [("wallet-relying party", None), ("wallet-relying party access certificate", None)]
    gelijk(gemarkeerd(d, "wallet-relying parties’ access certificates should be common"), [])
    gelijk(gemarkeerd([("semiconductor", None), ("semiconductor value chain", None)], "strengthening the semiconductor supply and value chain"), [])
    gelijk(gemarkeerd([(None, "cyberbeveiliging")], nl="de nationale cyberbeveiliging s certificeringsautoriteiten"), [])      # een spatie te veel in de bron

@geval
def definitie_die_een_woord_alleen_uitbreidt():
    """Handelsregisterbesluit art. 1, lid 2: 'wordt mede verstaan onder' zegt niet wat een handtekening of commissaris verder is."""
    from lezer import lezer_definities as L
    ps = [{"n": "1", "b": [[{"t": "In dit besluit wordt verstaan onder:"}]]}, {"k": "d", "n": "a", "b": [[{"t": "wet: iets;"}]]},
          {"n": "2", "b": [[{"t": "In dit besluit wordt mede verstaan onder:"}]]}, {"k": "d", "n": "a", "lid": "2", "b": [[{"t": "handtekening: iets;"}]]}]
    gelijk(L._uitbreiding(ps, {"n": "a"}), False)
    gelijk(L._uitbreiding(ps, {"n": "a", "lid": "2"}), True)

@geval
def begrip_met_een_andere_schrijfwijze():
    """Een hoofdletter die het begrip niet heeft, is een naam; andersom ook ('de Kamer' is niet elke kamer)."""
    gelijk(gemarkeerd([("digital service", None)], "The Digital Service Act; digital services are"), ["digital services"])
    gelijk(gemarkeerd([(None, "Kamer")], nl="een kamer in het gebouw en de Kamer"), ["Kamer"])
    gelijk(gemarkeerd([("trust service", None)], "Trust services are available."), ["Trust services"])      # begin van een zin

@geval
def begrippenlijst_goed_uitgelezen():
    """Begrippen die verkeerd of niet uit de definitielijst kwamen."""
    from naar_lezer import TERM
    eerste = lambda t, x: next((g for g in (TERM[t].match(x) or [None, None]).groups() if g), None) if TERM[t].match(x) else None
    gelijk(eerste("en", "‘natural person’s wallet’ means a wallet"), "natural person’s wallet")
    gelijk(eerste("en", "the definition of ‘incident’ laid down in Article 6, point (6), of Directive (EU) 2022/2555"), "incident")
    gelijk(eerste("en", "“group” means an ultimate parent company"), "group")
    gelijk(eerste("nl", "“verwerking”: verwerking als gedefinieerd in"), "verwerking")

@geval
def tweede_begrippenlijst_in_een_artikel():
    """Handelsregisterbesluit art. 1 heeft twee lijsten met een onderdeel a en b: 'handtekening' kreeg de definitie van 'wet'."""
    from lxml import etree
    from naar_lezer_bwb import Omzetter
    def lid(nr, *termen):
        return (f"<lid><lidnr>{nr}</lidnr><al>In dit besluit wordt verstaan onder:</al><lijst>" +
                "".join(f"<li><li.nr>{l}.</li.nr><al>{t}: iets;</al></li>" for l, t in zip("abc", termen)) + "</lijst></lid>")
    b = []
    u = Omzetter({}).artikel(etree.fromstring(f"<artikel><kop><nr>1</nr></kop>{lid(1, 'wet', 'register')}{lid(2, 'handtekening', 'commissaris')}</artikel>"), b)
    gelijk([(x["term"], x["n"], x.get("lid")) for x in b], [("wet", "a", None), ("register", "b", None), ("handtekening", "a", "2"), ("commissaris", "b", "2")])
    gelijk([p.get("lid") for p in u["nl"] if p.get("k") == "d"], [None, None, "2", "2"])

@geval
def eigen_begrip_van_een_uitvoeringshandeling():
    """eIDAS-pagina: in 2024/2977 is 'wallet user' een eigen begrip; het woord 'user' daar is dan niet zeker de gebruiker van de verordening."""
    import definities_eidas as E
    reg = E.paren([{"t": "user"}, {"t": "trust service"}], [{"t": "gebruiker"}, {"t": "vertrouwensdienst"}])
    def zet(eigen, t):
        h = {"h": t}
        E.Zetter(eigen, reg, "proef", "e").zet({"en": [(h, "h")]}, -1)
        return h["h"]
    eigen = E.paren([{"t": "wallet user"}], [{"t": "portemonneegebruiker"}])
    gelijk(zet(eigen, "The wallet user and the user of a trust service."), 'The <span data-def="e0">wallet user</span> and the user of a <span data-def="r1">trust service</span>.')
    # de overwegingen van een uitvoeringshandeling staan samen in een stuk html: "<p><strong>(1)</strong> ..."
    en, nl = ({"h": f"<p><strong>(1)</strong> {a}</p><p><strong>(2)</strong> {a}</p>"} for a in ("A trust service.", "Een vertrouwensdienst."))
    assert E.overwegingen(en["h"]) == [("1", 0, 44), ("2", 44, 88)], E.overwegingen(en["h"])
    # niet in een link, en de tekst blijft gelijk
    gelijk(zet([], 'The <a class="xref" href="#art-3">trust service</a>.'), 'The <a class="xref" href="#art-3">trust service</a>.')

@geval
def tussenkoppen_in_een_bijlage():
    """Inhoudsopgave van bijlagen (17 december 2026). (1) Geconsolideerde tekst, 2015/1502: "2.1. Enrolment" staat als
    title-gr-seq-level-N en werd gewone tekst; nu een kop, en een gewone alinea niet. (2) Lezer, 2024/2982 bijlage II:
    "2.1 Normative references" staat als genummerd punt met de eisen eronder; kop_als_punt maakt er een kop van, maar
    niet van een punt dat een zin is of waar niets onder staat."""
    u = next(e for e in bron("kop_cons_bijlage.xhtml") if e["id"] == "annex")
    segs = [sg for p in u["paras"] for b in p["b"] for sg in b]
    koppen = [sg["t"] for sg in segs if sg.get("kop")]
    assert koppen == ["1. Applicable definitions", "2.1. Enrolment"], segs
    assert u["title"] == "Technical specifications and procedures", u["title"]
    ps = [{"b": [[{"t": "Scope", "d": 1, "l": "1"}, {"t": "The present document specifies.", "d": 2, "l": "—"}],
                 [{"t": "Normative references", "d": 1, "l": "2.1"}, {"t": "[15] ISO 639", "d": 2, "l": "—"}],
                 [{"t": "The provider shall register.", "d": 1, "l": "3"}, {"t": "Details", "d": 2, "l": "a"}],
                 [{"t": "Surname", "d": 1, "l": "4"}, {"t": "Given name", "d": 1, "l": "5"}]]}]
    kop_als_punt(ps)
    assert [sg["t"] for b in ps[0]["b"] for sg in b if sg.get("kop")] == ["Scope", "Normative references"], ps

# ---------- uitvoeringshandelingen bij het artikel (lezer/grondslagen.py) ----------

@geval
def artikelen_in_een_grondslag():
    """De grondslag in een aanhef: "15(3) and 24(6)" zijn twee artikelen, "leden 6 en 7" zijn leden, en een reeks is niet zeker (29 december 2026)."""
    for en, nl, art in (
            ("Articles 15(3) and 24(6)", "de artikelen 15, lid 3, en 24, lid 6", ["15", "24"]),
            ("Articles 45d(5), 45e(2), 45f(6) and 45f(7)", "artikel 45 quinquies, lid 5, artikel 45 sexies, lid 2, en artikel 45 septies, leden 6 en 7", ["45d", "45e", "45f"]),
            ("Article 16, paragraph (2)", "artikel 16, lid 2", ["16"]),
            ("Article 5a(23)", "artikel 5 bis, lid 23", ["5a"])):
        gelijk(grondslagen.artikelen(en, "en"), art)
        gelijk(grondslagen.artikelen(nl, "nl"), art)
    gelijk(grondslagen.artikelen("Articles 5 to 7", "en"), None)
    gelijk(grondslagen.artikelen("de artikelen 5 tot en met 7", "nl"), None)

@geval
def meldingen_bij_een_grondslag():
    """LET OP alleen als er iets na te kijken is: niet als de aanhef de hoofdtekst niet of zonder artikel noemt, zoals 2019/235 bij de EECC (29 december 2026)."""
    def proef(en, nl):
        wet = {"id": "wet", "celex": "32018L1972", "hoofd": True, "eenheden": [{"id": "art-5"}]}
        h, m = {"id": "h", "celex": "32019D0235", "hoofd": False}, []
        grondslagen.koppel([wet, h], {"32019D0235": {"en": en, "nl": nl}}, m)
        return wet["eenheden"][0].get("uh"), h.get("grond"), ["LET OP" in x for x in m]
    en, nl = "Having regard to Directive (EU) 2018/1972 of the European Parliament", "Gezien Richtlijn (EU) 2018/1972 van het Europees Parlement"
    gelijk(proef([en + ", and in particular Article 5(1) thereof,"], [nl + ", en met name artikel 5, lid 1,"]),
           (["h"], {"wet": {"en": "Article 5(1)", "nl": "artikel 5, lid 1"}}, []))
    gelijk(proef([en + ","], [nl + ","]), (None, None, [False]))
    gelijk(proef(["Having regard to the Treaty,"], ["Gezien het Verdrag,"]), (None, None, [False]))
    gelijk(proef([], [nl + ","])[2], [True])
    from bs4 import BeautifulSoup   # een besluit van het Parlement schrijft "whereas" met een kleine letter (2022/480)
    gelijk(grondslagen.aanhef(BeautifulSoup("<p>having regard to Article 226 TFEU,</p><p>whereas there have been</p>", "lxml")), ["having regard to Article 226 TFEU,"])
    gelijk(proef([en + ", and in particular Articles 5 to 7 thereof,"], [nl + ", en met name de artikelen 5 tot en met 7,"]), (None, None, [True, True]))

@geval
def schrijfwijzen_van_etsi_normen():
    """Elke schrijfwijze van een ETSI-norm in de handelingen bij eIDAS en de EECC (29 december 2026)."""
    for t, verwacht in (
            ("ETSI TS 119 472-2 V1.2.1 (2026-03)", [("TS 119 472-2", "1.2.1")]),
            ("ETSI EN 319 142 -1 V1.2.1 (2024-01)", [("EN 319 142-1", "1.2.1")]),
            ("of ETSI\xa0EN\xa0319\xa0411\u20111 [2], clause 6.3.3 shall apply", [("EN 319 411-1", "")]),
            ("ETSI TS 119612 v.2.4.1, the", [("TS 119 612", "2.4.1")]),                          # 2025/2162
            ("ETSI TS 119 612 (V2.3.1) ‘Electronic", [("TS 119 612", "2.3.1")]),                 # 2025/1946
            ("ETSI TS 119 472-3, V1.1.1, March 2026.", [("TS 119 472-3", "1.1.1")]),             # 2026/1731
            ("ETSI EN 319.401 [1] aangevraagde", [("EN 319 401", "")]),                          # 2025/1929 NL
            ("‘ETSI EN 3191 22-1 V1.3.1 (2023-06)", [("EN 319 122-1", "1.3.1")]),                # tikfout in 2024/2979 EN
            ("ETSI EN 319 403 version 2.2.2, or earlier", [("EN 319 403", "2.2.2")]),
            ("ETSI EN 319 522-4-1 V1.2.1 (2019-01) (‘ETSI EN 319 522-4-1’)", [("EN 319 522-4-1", "1.2.1"), ("EN 319 522-4-1", "")]),
            ("met name EN 301 502, EN 301 511 en 301 908-18, met", [("EN 301 502", ""), ("EN 301 511", ""), ("EN 301 908-18", "")]),   # 2022/173 NL
            ("Het versienummer van ETSI Europese Gemeenschap 202 057-1 is 1.3.1 (juli 2008).", [("EG 202 057-1", "1.3.1")]),   # EECC NL
            ("Standard ETSI TS 119 612 has been updated to version 2.4.1, and", [("TS 119 612", "2.4.1")]),                     # 2025/2164
            ("norm ETSI TS 119 612 bij te werken naar de nieuwere versie 2.4.1.", [("TS 119 612", "2.4.1")]),
            ("{noot:1}EN 319 421 – Electronic Signatures; Policy for Time Stamps, V1.3.1.", [("EN 319 421", "1.3.1")]),          # 2025/1929
            ("ETSI TS 119 461\n— ETSI EN 319 401", [("TS 119 461", ""), ("EN 319 401", "")]),
            # een versie die bij iets anders hoort, wordt nooit ingevuld
            ("ETSI TS 119 612 clause 5.3.9.", [("TS 119 612", "")]),
            ("ETSI EN 319 401 and ETSI EN 319 421 V1.3.1", [("EN 319 401", ""), ("EN 319 421", "1.3.1")]),
            # geen norm van ETSI
            ("EN 419 211 Part 5 and 419 211 Part 6, CEN/TS 419261:2015, defined in TS 419261 [6]", []),
            ("the number ‘116000’, 116 111 and EUR 5 000 000", []),
            ("https://www.etsi.org/deliver/etsi_en/319100_319199/31913201/01.03.01_60/en_31913201v010301p.pdf.", [])):
        gelijk([x[:2] for x in etsi_normen.lees(t)[0]], verwacht)

@geval
def etsi_norm_in_een_taal_en_eerdere_tekst():
    """Noemt maar een taal de versie, dan staat alleen die taal erbij en komt er een LET OP; z telt dezelfde tekst ervoor (29 december 2026)."""
    e = {"id": "annex", "titel": {"en": "", "nl": ""}, "en": [{"b": [[seg("ETSI EN 319 421 V1.3.1 (‘ETSI EN 319 421’)")]]}, {"k": "x", "was": "ETSI EN 319 422"}],
         "nl": [{"b": [[seg("ETSI EN 319 421 (“ETSI EN 319 421”)")]]}]}
    h, m = {"celex": "x", "overwegingen": [], "eenheden": [e]}, []
    etsi_normen.zet_normen([h], m, {})
    gelijk(h["normen"], [{"n": "EN 319 421", "g": "etsi", "v": [
        {"v": "1.3.1", "p": [{"u": "annex", "k": {"en": 1}, "r": {"en": "ETSI EN 319 421 V1.3.1"}}]},
        {"v": "", "p": [{"u": "annex", "k": {"en": 1, "nl": 2}, "r": {"en": "ETSI EN 319 421", "nl": "ETSI EN 319 421"}, "z": {"en": 1}}]}]}])
    gelijk(["LET OP" in x for x in m], [True])

@geval
def etsi_norm_in_een_voetnoot_die_de_lezer_niet_toont():
    """2024/2979, bijlage Ib: de versie van TS 119 472-3 staat alleen in voetnoot 5, die niet op de pagina staat (29 december 2026)."""
    from bs4 import BeautifulSoup
    noot = '<p>see ETSI TS 119 472-3 (<a href="#E5" id="src.E5">5</a>)</p><p class="footnote">(<a href="#src.E5" id="E5"> <span>5</span> </a>) ETSI, JAdES, ETSI TS 119 472-3, V1.1.1, March 2026.</p>'
    noten = etsi_normen.voetnoten(BeautifulSoup(noot, "lxml"))
    gelijk(noten, [("5", "ETSI, JAdES, ETSI TS 119 472-3, V1.1.1, March 2026.", "")])
    def proef(noten):
        e = {"id": "annex-Ib", "titel": {}, **{t: [{"b": [[seg("see ETSI TS 119 472-3 {fn:5}")]]}] for t in ("en", "nl")}}
        h, m = {"celex": "x", "overwegingen": [], "eenheden": [e]}, []
        etsi_normen.zet_normen([h], m, {"x": {t: {"tekst": noten, "ow": []} for t in ("en", "nl")}})
        return [(v["v"], [(p["u"], p.get("noot"), p["k"]) for p in v["p"]]) for v in h["normen"][0]["v"]], m
    een = {"en": 1, "nl": 1}
    gelijk(proef(noten), ([("1.1.1", [("annex-Ib", 1, een)]), ("", [("annex-Ib", None, een)])], []))
    zonder, m = proef(noten + [("5", "Another note.", "")])      # twee voetnoten 5: niet zeker welke
    gelijk((zonder, len(m), "LET OP" in m[0]), ([("", [("annex-Ib", None, een)])], 2, True))

@geval
def etsi_nazoeken_bij_een_storing():
    """Is etsi.org niet bereikbaar, dan blijft etsi_bekend.json gelijk; wat er al staat, wordt niet opnieuw gevraagd (29 december 2026)."""
    import contextlib, io, tempfile
    rij = {"titel": "T", "url": "https://x", "v": {"1.1.1": {"titel": "T", "url": "https://x"}}}
    with tempfile.TemporaryDirectory() as m, contextlib.redirect_stdout(io.StringIO()) as uit:
        pad = os.path.join(m, "b.json")
        etsi_nazoeken.schrijf({"EN 319 401": rij}, pad)
        def storing(n, v):
            raise OSError
        gelijk(etsi_nazoeken.vul_aan({"EN 319 401": {"", "1.1.1"}}, pad, {"etsi": storing}), False)
        gelijk(uit.getvalue(), "")
        gelijk(etsi_nazoeken.vul_aan({"EN 319 401": {"1.2.1"}}, pad, {"etsi": storing}), False)
        assert "LET OP" in uit.getvalue()
        gelijk(etsi_nazoeken.lees(pad), {"EN 319 401": rij})
        gelijk(etsi_nazoeken.vul_aan({"EN 319 401": {"1.2.1"}, "EN 319 999": {""}}, pad,
                                     {"etsi": lambda n, v: None if n == "EN 319 999" else {"titel": "Nieuw", "url": "https://y", "v": {x: None for x in v}}}), True)
        gelijk(etsi_nazoeken.lees(pad), {"EN 319 401": {**rij, "v": {**rij["v"], "1.2.1": None}}, "EN 319 999": None})

@geval
def schrijfwijzen_van_andere_normen():
    """Elke schrijfwijze van een norm van een andere organisatie dan ETSI in de openbare wetten (31 december 2026): (nummer, versie, naam)."""
    def g(t):
        gevonden, _, twijfel = etsi_normen.lees_alle(t)
        gelijk(twijfel, [])
        return [(n, v, naam) if naam != n else (n, v) for n, v, _, _, _, naam, _ in gevonden]
    for t, verwacht in (
            # ISO en IEC: een sleutel, met de naam uit de tekst
            ("accordance with EN-ISO/IEC 17065/2012 and with", [("ISO 17065", "2012", "EN ISO/IEC 17065")]),                       # AVG art. 43
            ("standards ISO/IEC 15408 and 18045. Implementing", [("ISO 15408", "", "ISO/IEC 15408"), ("ISO 18045", "", "ISO/IEC 18045")]),   # 2024/3144
            ("de normen ISO/IEC 15408 en 18045. In de", [("ISO 15408", "", "ISO/IEC 15408"), ("ISO 18045", "", "ISO/IEC 18045")]),
            ("ISO/IEC 15408:2022 (parts 1 to 5): ‘Information", [("ISO 15408", "2022", "ISO/IEC 15408")]),
            ("ISO/IEC 15408:2022 (delen 1 tot en met 5) “Infor", [("ISO 15408", "2022", "ISO/IEC 15408")]),
            ("the ISO 3166–1 alpha–2 code", [("ISO 3166-1", "")]),                                # DORA
            ("ISO 3166 – Alfa 2 (EL voor", [("ISO 3166", "")]),                                   # 2020/1121: geen deel 2
            ("ISO 3166 –Alpha 2 code, ISO 3166 ALPHA-2 van, ISO 639-1 Alpha 2 Code", [("ISO 3166", ""), ("ISO 3166", ""), ("ISO 639-1", "")]),
            ("punt 7.4.1 van EN ISO/IEC 17065;2012; ISO 23257: 2022 Block", [("ISO 17065", "2012", "EN ISO/IEC 17065"), ("ISO 23257", "2022")]),   # 2024/2981, 2025/2531
            ("c) ISO:IEC 18045:2008; d)", [("ISO 18045", "2008", "ISO/IEC 18045")]),               # 2024/482 NL
            ("ISO/IEC EN 17021-1:2015. ISO/TS\xa023635:2022.", [("ISO 17021-1", "2015", "ISO/IEC EN 17021-1"), ("ISO 23635", "2022", "ISO/TS 23635")]),
            ("overeenkomstig ISO-norm 17442 toegewezen, de ISO 17442-norm, ISO-8859-1 Byte, ISO 8601-code (jjjj-mm-dd)",
             [("ISO 17442", ""), ("ISO 17442", ""), ("ISO 8859-1", ""), ("ISO 8601", "")]),
            ("ISO/IEC 18013-7-related requirements, ISO/IEC 19794-5, clauses 8.2 and 8.3", [("ISO 18013-7", "", "ISO/IEC 18013-7"), ("ISO 19794-5", "", "ISO/IEC 19794-5")]),
            # reeksen
            ("such as the ISO/IEC 27000 and the ISO/IEC 20000 series.", [("ISO 27000 reeks", "", "ISO/IEC 27000 reeks"), ("ISO 20000 reeks", "", "ISO/IEC 20000 reeks")]),   # 2015/1502
            ("normen zoals ISO/IEC 27000 en de normenreeks ISO/IEC 20000 zijn", [("ISO 27000", "", "ISO/IEC 27000"), ("ISO 20000 reeks", "", "ISO/IEC 20000 reeks")]),
            ("zoals die in de ISO/IEC 27000-reeks. In", [("ISO 27000 reeks", "", "ISO/IEC 27000 reeks")]),                        # NIS2
            # CEN en CENELEC, en ernaast ETSI
            ("EN 419211-2:2013 – Protection", [("EN 419211-2", "2013")]),
            ("EN 419 211 Part 5 and 419 211 Part 6", [("EN 419211", ""), ("EN 419211", "")]),      # 2016/650
            ("standard CEN EN 17640 for, de EN 17640:2018-methode voor", [("EN 17640", ""), ("EN 17640", "2018")]),
            ("[6] CEN/TS 419261:2015 ‘Sec’, as defined in TS 419261 [6]", [("CEN/TS 419261", "2015"), ("CEN/TS 419261", "")]),
            ("CEN/TS 18170 — ISO 23257 — ETSI EN 301 549, EN 62232:2017 and EN 319 401 V2.3.1", [("CEN/TS 18170", ""), ("ISO 23257", ""), ("EN 301 549", ""), ("EN 62232", "2017"), ("EN 319 401", "2.3.1")]),
            # IETF, ITU, NIST
            ("signed in accordance with IETF 7515 and IETF RFC 7519, RFC 8392.", [("RFC 7515", ""), ("RFC 7519", ""), ("RFC 8392", "")]),    # 2025/848
            ("(‘IETF’) request for comments (‘RFC’) 9162 Cert, opmerkingen (“RFC”) 9162", [("RFC 9162", ""), ("RFC 9162", "")]),
            ("ITU-T Y.2617 and Recommendation X.509", [("ITU-T Y.2617", "")]),
            ("FIPS-140-2level 3 to be used until 31.08.2027 or FIPS PUB 140-3 [3] level 3", [("FIPS 140-2", ""), ("FIPS 140-3", "")]),       # 2025/1569
            ("FIPS-140-2-niveau 3; FIPS PUB 140-3 (2019) ‘Sec", [("FIPS 140-2", ""), ("FIPS 140-3", "2019")]),
            # vaste namen
            ("Appendix E of OpenID for Verifiable Credential Issuance v1.0 {fn:4} ('OID4VCI')", [("OpenID for Verifiable Credential Issuance", "1.0")]),
            ("the ‘Agreed Cryptographic Mechanisms’ published by ENISA; Agreed Cryptographic Mechanisms, version 2, April",
             [("Agreed Cryptographic Mechanisms", ""), ("Agreed Cryptographic Mechanisms", "2")]),
            # geen norm: eis-nummers, organisaties, drafts, afkortingen, krommen, voegwoorden, verordeningen en adressen
            ("ISO/IEC 18013-5-REQ-04: Device, ISO/IEC 18013-7-API-01, OIDFVP-HAIP-ISO/IEC_18013_5_REQ-02, ISO/IEC 18013-ADD-API-01, ISO/IEC 18013-5-RESP-02", []),
            ("ISO/IEC mdoc, ISO/IEC-mdoc-01: void, ISO mdocs, Part 1. ISO, 2009. ISO/IEC-normen", []),
            ("IETF draft-ietf-oauth-status-list-20, IETF Token Status List, IETF SD-JWT VCs, OpenID4VP section 5.9.3, OpenID4VC-HAIP [11], OID4VCI, ACM-ECCG", []),
            ("ECDSA with curve NIST P-256, W3C VCDM, X.509, E.164 numbers, CSC, HDF5, TECHNICAL SPECIFICATIONS 12345", []),
            ("ARTIKEL 44, LEDEN 1 EN 2, ARTIKELEN 89 EN 90, Regulation (EU) No 910/2014, BSI-CC-PP-0084-2014", []),
            ("https://www.rfc-editor.org/rfc/rfc7519 https://www.iso.org/standard/ISO 1", []),
            ("ISO 3166 and 1500 euros", [("ISO 3166", "")])):
        gelijk(g(t), verwacht)
    gelijk(etsi_normen.lees_alle("ISO/IEC 15408:2022 (parts 1 to 5)")[0][0][6], "parts 1 to 5")
    # wat op een norm lijkt en niet zeker is, staat niet op de pagina maar wel in het bouwverslag
    for t, twijfel in (("under prEN 18031 and IEEE 802.11", ["prEN 18031", "IEEE 802"]), ("PUNTEN 1 EN 20000", ["EN 20000"])):
        gelijk(etsi_normen.lees_alle(t)[::2], ([], twijfel))

@geval
def norm_die_per_taal_of_plek_anders_heet():
    """2024/2981: "EN ISO/IEC 17065:2012" en op dezelfde plek "EN 17065:2012" is een norm; 2025/2162: de naam verschilt per artikel; 2015/1502:
    "ISO/IEC 27000 ... series" en "ISO/IEC 27000" is dezelfde reeks (31 december 2026)."""
    def proef(*plekken):
        h, m = {"celex": "x", "overwegingen": [], "eenheden": [{"id": f"art-{i}", "titel": {}, "en": [{"b": [[seg(en)]]}], "nl": [{"b": [[seg(nl)]]}]}
                                                               for i, (en, nl) in enumerate(plekken, 1)]}, []
        etsi_normen.zet_normen([h], m, {})
        return h["normen"], m
    een = {"en": 1, "nl": 1}
    def plek(u, en, nl, **meer):
        return {"u": u, "k": een, "r": {"en": en, "nl": nl}, **meer}
    gelijk(proef(("EN ISO/IEC 17065:2012", "EN 17065:2012")), ([{"n": "ISO 17065", "g": "iso", "naam": {"en": "EN ISO/IEC 17065", "nl": "EN 17065"},
        "v": [{"v": "2012", "p": [plek("art-1", "EN ISO/IEC 17065:2012", "EN 17065:2012")]}]}], []))
    normen, m = proef(("EN 17640:2018", "EN 17640:2018"), ("ISO/IEC 17065", "EN 17065:2012"))      # een andere versie: niet zeker dezelfde
    gelijk(([x["n"] for x in normen], len(m)), (["ISO 17065", "EN 17065", "EN 17640"], 2))
    gelijk(proef(("EN ISO/IEC 17065:2012", "EN ISO/IEC 17065:2012"), ("ISO/IEC 17065:2012", "ISO/IEC 17065:2012")), ([{"n": "ISO 17065", "g": "iso",
        "naam": {"en": "EN ISO/IEC 17065", "nl": "EN ISO/IEC 17065"}, "v": [{"v": "2012", "p": [plek("art-1", "EN ISO/IEC 17065:2012", "EN ISO/IEC 17065:2012"),
        plek("art-2", "ISO/IEC 17065:2012", "ISO/IEC 17065:2012", naam={"en": "ISO/IEC 17065", "nl": "ISO/IEC 17065"})]}]}], []))
    normen, m = proef(("the ISO/IEC 27000 and the ISO/IEC 20000 series", "ISO/IEC 27000 en de normenreeks ISO/IEC 20000"))
    gelijk(([(x["n"], x["naam"]) for x in normen], m), ([("ISO 20000 reeks", {"en": "ISO/IEC 20000 series", "nl": "ISO/IEC 20000-reeks"}),
                                                        ("ISO 27000 reeks", {"en": "ISO/IEC 27000 series", "nl": "ISO/IEC 27000"})], []))
    # groepen in de vaste volgorde, daarbinnen op nummer
    t = "ISO 4217, RFC 9110, RFC 822, EN 62232, ISO/IEC 27001, ISO 5218, EN 301 549, FIPS 140-3"
    gelijk([x["n"] for x in proef((t, t))[0]], ["EN 301 549", "ISO 5218", "ISO 27001", "EN 62232", "RFC 822", "RFC 9110", "FIPS 140-3", "ISO 4217"])

@geval
def andere_normen_nazoeken():
    """Een storing bij de ene organisatie houdt de andere niet tegen; ISO alleen voor wat nog nooit is gevraagd, nooit een ander deel of een
    andere uitgave, en CEN en reeksen worden niet nagezocht (31 december 2026)."""
    import contextlib, io, tempfile
    regels = [("ISO/IEC 17065:2012", 1, 9092, None), ("ISO/IEC 17065:2012/Cor 1:2013", 2, 6060, "Cor"), ("ISO/IEC 27001:2013", 3, 9599, None), ("ISO/IEC 27001:2022", 4, 6060, None),
              ("ISO 17442:2012", 5, 9599, None), ("ISO 17442-1:2020", 6, 9093, None), ("ISO/IEC TS 18013-7:2024", 7, 9599, None), ("ISO/IEC 18013-7:2025", 8, 6060, None),
              ("ISO/IEC 9999:2020", 9, 6060, None), ("ISO 9999:2020", 10, 6060, None)]
    data = "".join(json.dumps({"reference": r, "id": i, "title": {"en": f"T{i}"}, "publicationDate": "2020-01-01", "currentStage": s, "supplementType": x}) + "\n"
                   for r, i, s, x in regels).encode()
    keer, echt = [], etsi_nazoeken.open_
    def open_(url, **k):
        assert url == etsi_nazoeken.ISO, url
        keer.append(url)
        a = io.BytesIO(data)
        a.headers = {"Content-Length": str(len(data) + (len(keer) == 1))}      # de eerste keer onvolledig
        return a
    def rij(i):
        return {"titel": f"T{i}", "url": f"https://www.iso.org/standard/{i}.html"}
    def storing(n, v):
        raise OSError
    rfc = {"titel": "R", "url": "https://r", "v": {}}
    genoemd = {"ISO 17065": {"2012"}, "ISO 27001": {""}, "ISO 17442": {""}, "ISO 18013-7": {"2025", "2021"}, "ISO 9999": {"2020"}, "ISO 27000 reeks": {""}, "EN 62232": {"2017"},
               "CEN/TS 18170": {""}, "RFC 7515": {""}, "FIPS 140-3": {"2019"}}
    zoekers = {"ietf": lambda n, v: rfc, "nist": storing}
    with tempfile.TemporaryDirectory() as m, contextlib.redirect_stdout(io.StringIO()) as uit:
        pad = os.path.join(m, "b.json")
        etsi_nazoeken.open_ = open_
        try:
            etsi_nazoeken.iso_uitgaven.cache_clear()
            gelijk(etsi_nazoeken.vul_aan(genoemd, pad, zoekers), True)
            gelijk(etsi_nazoeken.lees(pad), {"RFC 7515": rfc})
            gelijk([x.split(" niet ber")[0] for x in uit.getvalue().splitlines() if "LET OP" in x], ["LET OP: ISO", "LET OP: csrc.nist.gov"])
            gelijk(etsi_nazoeken.vul_aan(genoemd, pad, zoekers), True)
            bekend, leeg = etsi_nazoeken.lees(pad), {"titel": None, "url": None}
            gelijk(bekend, {"RFC 7515": rfc, "ISO 17065": {**rij(1), "jaar": "2012", "v": {"2012": rij(1)}}, "ISO 27001": {**rij(4), "jaar": "2022", "v": {}}, "ISO 17442": {**leeg, "v": {}},
                            "ISO 18013-7": {**rij(8), "jaar": "2025", "v": {"2021": None, "2025": rij(8)}}, "ISO 9999": {**leeg, "v": {"2020": None}}})
            etsi_nazoeken.iso_uitgaven.cache_clear()
            gelijk((etsi_nazoeken.vul_aan(genoemd, pad, zoekers), len(keer)), (False, 2))      # ook wat ISO niet kent, niet opnieuw
            gelijk([etsi_nazoeken.ontbreekt(n, v, bekend) for n, v in (("ISO 17065", {"2012", "2030"}), ("ISO 1", {""}), ("EN 62232", {"2017"}), ("ISO 27000 reeks", {""}))],
                   [["2030"], [""], [], []])
        finally:
            etsi_nazoeken.open_ = echt
            etsi_nazoeken.iso_uitgaven.cache_clear()

@geval
def bijlage_met_een_cijfer_als_nummer():
    """2019/419: bijlage 1 heet in de bron anx_1 en kreeg in het Engels 'annex' en in het Nederlands 'annex-1'; de pagina toonde geen Nederlandse tekst (29 december 2026)."""
    from koppelen import koppel
    b = lambda i, n: {"id": i, "num": n, "annex": True, "paras": [{"n": None, "k": "p", "b": [[seg("x")]]}]}
    uit, m = koppel([b("annex", "1"), b("annex-2", "2")], [b("annex", "1"), b("annex-2", "2")])
    gelijk(([u["id"] for u in uit], m), (["annex", "annex-2"], []))
    uit, m = koppel([b("annex", "1")], [b("annex-2", "2")])      # geen bijlage met dat nummer: melden, niet gokken
    gelijk((uit[0]["id"], len(m)), ("annex-1", 1))

@geval
def enige_bijlage_in_de_tekstvergelijking():
    """test_tekst.py sloeg een enige bijlage over: 'annex' op de pagina, 'annex-1' in de bron (29 december 2026)."""
    from test_tekst import bronsleutel
    gelijk([bronsleutel({"id": i}, bt) for i, bt in (("annex", {"annex-1": ""}), ("annex", {"annex": "", "annex-1": ""}), ("annex-2", {"annex-1": ""}), ("annex", {"annex-I": ""}), ("art-1", {"art-1": ""}))],
           ["annex-1", "annex", None, None, "art-1"])

@geval
def woord_in_plaats_van_puntnummer():
    """‘Act’, resident_address en AIP 0102 stonden met haakjes in de smalle kolom voor puntnummers en braken midden in het woord af (29 december 2026)."""
    from omzetten import label
    from koppelen import koppel
    from naar_lezer import woord_als_label
    gelijk([label(x) for x in ("‘Act’", "„Wet”", '"General Rules"', "‘(a)", "(a)", "‘1.", "a bis)")], ["‘Act’", "„Wet”", '"General Rules"', "a", "a", "1", "a bis"])
    b = lambda l: [{"id": "annex", "num": "", "annex": True, "paras": [{"n": None, "k": "p", "b": [[seg("x", 1, l)]]}]}]
    gelijk(koppel(b("„Wet”"), b("‘Act’"))[0][0]["paras"][0]["b"][0][0]["lnl"], "„Wet”")
    w = lambda *ls: [s["l"] for s in woord_als_label([{"b": [[seg("x", d, l) for d, l in ls]]}])[0]["b"][0] if s.get("w")]
    gelijk(w((1, "—"), (2, "sex"), (2, "email_address")), ["sex", "email_address"])
    gelijk(w((1, "AIA Code"), (1, "AIP 0102")), ["AIA Code", "AIP 0102"])
    gelijk(w((1, "[1]")), ["[1]"])
    gelijk([s.get("w") for blok in woord_als_label([{"b": [[seg("x", 1, "‘Act’")], [seg("x", 1, "1")]]}])[0]["b"] for s in blok], [1, None])
    gelijk(w((1, "a"), (1, "b bis"), (2, "xviii"), (1, "2.1"), (1, "5.a"), (1, "3b"), (1, "1°"), (2, "—")), [])

@geval
def opsommingsteken_zonder_haakjes():
    """De begrippenkaart en de lezer toonden een opsommingsstreepje als "(—)"; de bron heeft "—" (30 december 2026). De lezer zelf: test_browser.py."""
    from begrippen import tekst
    b = [[seg("vervoer van:"), seg("gas,", 1, "—"), seg("water,", 1, "•"), seg("warmte.", 1, "a")]]
    gelijk(tekst({"nl": [{"k": "d", "n": "1", "b": b}]}, {"n": "1"}, "nl"), "vervoer van: — gas, • water, (a) warmte.")

# ---------- volgorde van bouwen en verdeling van de tests ----------

def bouw_na(kapot=()):
    """Draait leesversies() uit bouw_alles.py met een nagemaakte bouw_lezer.py: a tot en met f, waarvan b en e nog geen teksten hebben.
    Geeft (exitmelding, uitvoer, [(naam, argumenten, begin, eind)])."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as t:
        for m in ["lezer", "wetten"] + ["alle-" + n for n in "acdf"]:
            os.mkdir(os.path.join(t, m))
        for n in "abcdef":
            open(os.path.join(t, "wetten", n + ".json"), "w").write("{}")
        for n in "acdf":
            open(os.path.join(t, f"alle-{n}", "register.json"), "w").write('{"config": {}}')
        open(os.path.join(t, "lezer", "bouw_lezer.py"), "w").write(f"""
import sys, time
n, begin = sys.argv[1], time.time()
print("begin", n); time.sleep(0.3 if n in "be" else 0.1); print("eind", n)
open("log-" + n, "w").write(repr((n, sys.argv[2:], begin, time.time())))
sys.exit(3 if n in {tuple(kapot)!r} else 0)
""")
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {HIER!r}); import bouw_alles as b; b.HIER = {t!r}; b.leesversies(list('abcdef'), False)"],
                           capture_output=True, text=True)
        logs = [eval(open(os.path.join(t, x)).read()) for x in os.listdir(t) if x.startswith("log-")]
    return r.stderr.strip(), r.stdout, sorted(logs, key=lambda x: x[2])

@geval
def ophalen_eerst_en_na_elkaar():
    """Leesversies worden naast elkaar gebouwd, maar wie ophaalt schrijft in celex_bekend.json en etsi_bekend.json: eerst en na elkaar (30 december 2026)."""
    fout, uit, logs = bouw_na()
    gelijk(fout, "")
    gelijk([x[0] for x in logs[:2]], ["b", "e"])
    assert logs[0][3] <= logs[1][2] and all(logs[1][3] <= x[2] for x in logs[2:]), logs
    gelijk(sorted((x[0], x[1]) for x in logs), [(n, [] if n in "be" else ["--niet-ophalen"]) for n in "abcdef"])
    gelijk([r for r in uit.splitlines() if r.startswith(("begin", "eind"))], [f"{w} {n}" for n in "beacdf" for w in ("begin", "eind")])

@geval
def mislukte_leesversie_stopt_de_bouw():
    """Mislukt een leesversie, dan stopt de bouw en noemt hij welke; ook bij het ophalen (30 december 2026)."""
    for n in "db":
        fout, uit, logs = bouw_na([n])
        gelijk(fout, f"FOUT: het bouwen van leesversie {n} is mislukt (code 3). De hele bouw stopt.")
        gelijk(uit.splitlines()[-2:], [f"begin {n}", f"eind {n}"])
    gelijk([x[0] for x in logs], ["b"])   # b haalt op: daarna wordt er niets meer gebouwd

@geval
def verdeling_van_de_browsertest():
    """Een pagina die in geen of in twee delen zit, of een deel dat niet draait, is een FOUT (30 december 2026)."""
    import contextlib, io
    import test_verdeling as tv
    import verdeling
    cfg = verdeling.config()
    delen, namen = verdeling.delen(4, cfg), [p[0] for p in verdeling.paginas(cfg)]
    wf = "\n".join([f"          - {{naam: browser-{i}, test: test_browser.py --deel {i}/4 --telling x}}" for i in (1, 2, 3, 4)] + ["          - {naam: links, test: test_links.py --bijhouden, teksten: ja}",
                    "          - {naam: definities, test: test_definities.py, teksten: ja}"])
    gebouwd = [p[1] + "index.html" for p in verdeling.paginas(cfg)]
    n = lambda d=delen, w=wf, c=cfg: len(tv.vooraf(c, d, w, gebouwd)[0])
    nieuw = {**cfg, "leesversies": cfg["leesversies"] + [{"map": "nieuwe-wet"}]}
    gelijk([n(), n([d[1:] for d in delen[:1]] + delen[1:]), n(delen[:3] + [delen[3] + ["gdpr"]]), n(w=wf.replace("3/4", "2/4")), n(w=wf.replace("test_links.py", "test_links.py aml")), n(c=nieuw)], [0, 2, 1, 2, 2, 1])
    gelijk(n(verdeling.delen(4, nieuw), c=nieuw), 0)
    gelijk(tv.vooraf(cfg, delen, wf, gebouwd + ["x/index.html"])[1], ["x/index.html"])
    leeg = {"bijlagen": {"nis2": 1}, "uitvoering": {}, "zoeken": {}, "sprong": {}, "fouten": 0,
            "normen": {"andere schrijfwijze": 5, **{f"andere schrijfwijze bij {g}": 1 for g in ("iso", "cen", "ietf", "nist", "codes")}}}
    t = [{**leeg, "deel": f"{i}/4", "geladen": [[p, s] for p in d for s in ("desktop", "telefoon")]} for i, d in enumerate(delen, 1)]
    t[0].update(zoeken={"a": 101}, sprong=dict.fromkeys("abcd", 1))
    def na(x):
        with contextlib.redirect_stdout(io.StringIO()):
            return len(tv.achteraf(cfg, 4, x)[0])
    gelijk([na(t), na(t[:3]) > len(delen[3]), na(t + t[3:]) > len(delen[3]), na([{**t[0], "geladen": t[0]["geladen"][1:]}] + t[1:]), na([{**t[0], "sprong": {}}] + t[1:]), na([{**t[0], "fouten": 1}] + t[1:])], [0, True, True, 1, 1, 1])

def main():
    fout = 0
    for f in GEVALLEN:
        try:
            f()
            print(f"  ok    {f.__name__}")
        except AssertionError as e:
            fout += 1
            print(f"  FOUT  {f.__name__}: {(f.__doc__ or '').strip()}\n        {e}")
    print(f"test_omzetten: {len(GEVALLEN) - fout} van {len(GEVALLEN)} gevallen in orde")
    if fout:
        sys.exit(1)

if __name__ == "__main__":
    main()
