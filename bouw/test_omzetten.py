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
    gelijk(samen("Article 61 of Directive (EU) 2018/1972", "artikel 61 van Verordening (EU) 2018/1972", lambda c: c != "32018R1972"), [["32018L1972"], [None]])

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

@geval
def meervoud_van_begrippen_in_de_lezer():
    """Lezer (8 december 2026): "consumers" en "bevoegde autoriteiten" horen bij hun begrip, "data" en "gegevens" krijgen
    geen vorm. De regels staan in lezer.js (termVormen); bouw/test_vormen.js test ze met node. Zonder node: overgeslagen."""
    import shutil, subprocess
    if not shutil.which("node"):
        return
    r = subprocess.run(["node", os.path.join(HIER, "test_vormen.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr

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
