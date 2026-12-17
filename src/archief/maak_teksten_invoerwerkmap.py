# -*- coding: utf-8 -*-
"""Maakt teksten_invoerwerkmap.xlsx: plakklare teksten voor de opschoning van de invoerwerkmap (3 december 2026)."""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

LEES_MIJ = [
 ("Invoerbestand voor het regiomodel (regiomodel.py, draai_regio)", True),
 ("Versie 3 december 2026. Dit bestand bevat de invoer voor bodem, gewas, beheer, algemene parameters, Kc en de vier tijdreeksen. De landgebruikstabel (oppervlak per regio, bodemtype, landgebruik en beheervorm) staat NIET in dit bestand maar in LandgebruiksOppervlaktes_peil.xlsx (blad Landgebruik; of de bladen Landgebruik_basecase en Landgebruik_scenario voor het scenario).", False),
 ("", False),
 ("Legenda", True),
 ("Blauwe tekst = invoercel (zelf in te vullen).", False),
 ("Gele vulling = placeholder of schatting: vervang door eigen data of onderbouw voordat je de uitkomsten voor echte scenario's gebruikt.", False),
 ("Grijze tekst 'n.v.t.' = niet van toepassing voor die beheervorm.", False),
 ("", False),
 ("Bladen die het model leest", True),
 ("Bodem: per bodemtype het beschikbaar vocht (mm per m), smax2 (mm) en de maximale capillaire opstijging (mm per dekade). Beschikbaar vocht en smax2 zijn afgeleid van de Staringreeks (Wösten e.a., 2001, Alterra-rapport 153; zie claude/bodemparameters-nederlandse-bodemtypen.md in het project). De maximale capillaire opstijging is een schatting (geel).", False),
 ("Gewas: per landgebruik de rekenwijze (bodemprofiel, uitgesloten of open water), de worteldiepte (m) en de kritische chlorideconcentratie (mg/l). 'open water' levert het oppervlak voor de open-waterbakjes; 'uitgesloten' (verhard, glastuinbouw) wordt niet doorgerekend.", False),
 ("Beheer: zes beheervormen: niet beheerd, beregend_opp, beregend_gw en elk met ' + peil'. Per vorm het chloride van beregenings- en spoelwater, de doorspoelingscap (mm per dekade) en voor de peilvormen het chloride van het peilwater en de streefpeil_fractie (fractie van smax2, geen peilhoogte).", False),
 ("Algemeen: parameters voor alle profielen (kritische fractie, beginvoorraden, beginconcentraties, chloride van kwel en neerslag), de open-waterparameters (ow_...) en de schakelaar cap_koppeling_zone2 (staat op 0).", False),
 ("Kc_vector: gewasfactor per dekade; de kolomkop is het landgebruik (zelfde naam als in blad Gewas). Rij 2 noemt de csv-codes van het landgebruik. Bronnen en kleurcode: zie de legenda rechts.", False),
 ("Neerslag, Potverdamping, Kwel, Wegzijging: 36 dekaden, één kolom per regio (kolomkop = scenarionaam, hoofdlettergevoelig). Welke kolom gebruikt wordt, geef je mee aan draai_regio (scen_neerslag, scen_potverdamping, scen_kwel, scen_wegzijging).", False),
 ("", False),
 ("Eenheden en conventies", True),
 ("Neerslag en potentiële verdamping: mm per dag, gemiddeld over de dekade (het model vermenigvuldigt met het aantal dagen van de dekade). Kwel en wegzijging: mm per dekade (som). Wijkt een reeks af, geef dan de eenheid mee aan draai_regio (eenheid_neerslag enz.).", False),
 ("Kwel is altijd >= 0; wegzijging is altijd <= 0 (al negatief opgeslagen, zoals in de LHM-bronkolom).", False),
 ("Dekaden: 36 per jaar, dekade 1 = eerste dekade van januari; elke maand heeft drie dekaden (de laatste telt 8 tot 11 dagen). April t/m september = dekade 10 t/m 27.", False),
 ("Voorraden (smax1, smax2, beginvoorraden) zijn mm; max_capillaire_opstijging en doorspoeling_cap zijn mm per dekade; Kc is dimensieloos; chloride in mg/l.", False),
 ("", False),
 ("Open water en peilbeheer", True),
 ("Open water is een eigen waterbalans met twee bakjes per regio: peilbeheerd (beheervormen met ' + peil') en niet-peilbeheerd. De parameters staan in blad Algemeen (ow_verdampingsfactor en ow_diepte_niet_peil_mm zijn placeholders). Zie claude/open-water-ontwerp.md.", False),
 ("Peilbeheer houdt zone 2 op streefpeil_fractie x smax2; het aangevulde water is aanvoer_peil (uit oppervlaktewater). Peilbeheer heeft in het model geen effect op de verdamping: de capillaire opstijging heeft een vaste bovengrens. Zie claude/peilbeheer-beheervormen-ontwerp.md.", False),
 ("De koppeling van de capillaire opstijging aan de vulling van zone 2 (Staringtabel, blad CapOpstijging) is gebouwd maar geparkeerd: cap_koppeling_zone2 staat op 0. Zie claude/capillaire-opstijging-koppeling-zone2.md.", False),
 ("", False),
 ("Aanpassen", True),
 ("Extra regio of scenario: zet een kolom rechts van de laatste in elk van de vier tijdreeksbladen (kolomkop = unieke naam, geen lege kolommen ertussen). Extra landgebruik: rij in Gewas en kolom in Kc_vector met dezelfde naam. Extra bodemtype: rij in Bodem en in de landgebruikstabel.", False),
 ("Sla dit bestand niet op via scripts (bijvoorbeeld openpyxl) wanneer er externe koppelingen in zitten; beheer het bestand in Excel.", False),
]

OVERIG = [
 ("Algemeen", "rij ow_verdampingsfactor, kolom eenheid", "-"),
 ("Algemeen", "rij ow_verdampingsfactor, kolom betekenis", "Factor op de potentiële verdamping (blad Potverdamping) voor open water. 1,0 = gelijk aan de potentiële verdamping. PLACEHOLDER."),
 ("Algemeen", "rij ow_diepte_niet_peil_mm, kolom eenheid", "mm"),
 ("Algemeen", "rij ow_diepte_niet_peil_mm, kolom betekenis", "Waterdiepte van het niet-peilbeheerde open water. Maximale voorraad = diepte x oppervlak; daarboven volgt overstort en het bakje kan leeglopen. PLACEHOLDER."),
 ("Algemeen", "rij ow_s0_niet_peil_fractie, kolom eenheid", "-"),
 ("Algemeen", "rij ow_s0_niet_peil_fractie, kolom betekenis", "Beginvulling van het niet-peilbeheerde open water als fractie van de maximale voorraad (0 = leeg, 1 = vol). Geen effect als de regio geen niet-peilbeheerd open water heeft."),
 ("Algemeen", "rij cap_koppeling_zone2, kolom eenheid", "0/1"),
 ("Algemeen", "rij cap_koppeling_zone2, kolom betekenis", "Schakelaar Staring-koppeling. 0 = vaste maximale capillaire opstijging uit blad Bodem. 1 = afhankelijk van de vulling van zone 2 (vereist blad CapOpstijging). Staat op 0: geparkeerd (2 december 2026)."),
 ("Algemeen", "rij zone2_dikte_m (alleen als je hem houdt), kolom betekenis", "Dikte van zone 2. Alleen bij cap_koppeling_zone2 = 1: afstand tot het grondwater = (1 - vulling) x dikte."),
 ("Algemeen", "rij cap_plafond_mm_dekade (alleen als je hem houdt), kolom betekenis", "Bovengrens van de opstijging bij schakelaar 1. Alleen een begrenzing, geen kalibratieparameter (standaard in de code 50)."),
 ("Bodem", "kolomkop of opmerking bij max_capillaire_opstijging_mm_dekade", "Schatting, niet uit een bron (gele cellen). De Staringreeks geeft alleen de hoogte boven het grondwater waarop 1 mm/dag (10 mm/dekade) kan opstijgen."),
 ("Bodem", "bronregel (vervangt de losse tekst in H2)", "Bron beschikbaar vocht en smax2: Wösten e.a. (2001), De Staringreeks, Alterra-rapport 153, https://edepot.wur.nl/43272. Indeling van de vijf klassen in bouwstenen: eigen indeling (zie claude/bodemparameters-nederlandse-bodemtypen.md)."),
 ("Beheer", "opmerking bij kolom streefpeil_fractie", "Fractie van smax2 waartoe zone 2 elke dekade wordt aangevuld (0 tot 1). Geen echte peilhoogte en geen seizoensverloop."),
 ("Beheer", "opmerking bij kolom chloride_peilwater_mg_per_l", "Concentratie van het aangevulde peilwater. Nog een aanname (0)."),
 ("Neerslag", "A2", "Neerslag in mm per dag, gemiddeld over de dekade. Eén kolom per regio (kolomkop = scenarionaam). Bron: LHM-uitvoer per deelregio (volgens de projectdocumentatie LHM 4.3.3, jaar 2018: controleer en pas aan). 'Average' is het gemiddelde over de regio's."),
 ("Potverdamping", "A2", "Potentiële (referentie)verdamping in mm per dag, gemiddeld over de dekade. Eén kolom per regio (kolomkop = scenarionaam). Bron: LHM-uitvoer per deelregio (volgens de projectdocumentatie LHM 4.3.3, jaar 2018: controleer en pas aan)."),
 ("Kwel", "A2 (samengevoegd met B2 en C2)", "Kwel (>= 0) in mm per dekade (som). Eén kolom per regio (kolomkop = scenarionaam). Bron: LHM-uitvoer per deelregio (controleer en pas aan). 'Basis' en 'Hoog' zijn placeholder-scenario's."),
 ("Wegzijging", "A2 (samengevoegd met B2 en C2)", "Wegzijging (<= 0, al negatief) in mm per dekade (som). Eén kolom per regio (kolomkop = scenarionaam). Bron: LHM-uitvoer per deelregio (controleer en pas aan). 'Basis' en 'Hoog' zijn placeholder-scenario's."),
 ("Kc_vector", "A2", "Kc per dekade per landgebruik (kolomkop = landgebruik, zelfde naam als in blad Gewas). Rij 2 noemt de csv-codes. Bronnen en kleurcode: zie de legenda rechts (kolom V)."),
 ("Kwel / Wegzijging", "rij 'Jaartotaal (mm/jaar)'", "Alleen informatief; het model leest alleen de 36 dekaden. Neerslag en Potverdamping hebben deze rij niet. Houd het in alle vier gelijk of verwijder de rij."),
]

wb = Workbook()
ws = wb.active; ws.title = "Lees mij (nieuw)"
for i, (t, vet) in enumerate(LEES_MIJ, 1):
    c = ws.cell(i, 1, t if t else None); c.font = Font(name="Arial", bold=vet); c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 150
w2 = wb.create_sheet("Overige teksten")
for j, k in enumerate(["blad", "waar", "tekst om te plakken"], 1):
    c = w2.cell(1, j, k); c.font = Font(name="Arial", bold=True); c.fill = PatternFill("solid", start_color="DDEBF7")
for i, rij in enumerate(OVERIG, 2):
    for j, t in enumerate(rij, 1):
        c = w2.cell(i, j, t); c.font = Font(name="Arial"); c.alignment = Alignment(wrap_text=True, vertical="top")
w2.column_dimensions["A"].width = 18; w2.column_dimensions["B"].width = 44; w2.column_dimensions["C"].width = 120
w3 = wb.create_sheet("Uitleg")
for i, t in enumerate([
    "Lees mij (nieuw): kopieer kolom A (de gevulde cellen) en plak in cel A1 van blad 'Lees mij' in de invoerwerkmap, nadat je de oude tekst hebt gewist. Vetgedrukte regels zijn kopjes; pas de opmaak zo nodig aan.",
    "Overige teksten: per regel staat bij welk blad en welke cel of rij de tekst hoort. Plak de kolom 'tekst om te plakken' in de genoemde cel.",
    "Controleer de bronvermelding bij de tijdreeksen (LHM-versie en jaar) voordat je ze plakt: die komt uit de projectdocumentatie en niet uit het bestand zelf."], 1):
    c = w3.cell(i, 1, t); c.font = Font(name="Arial"); c.alignment = Alignment(wrap_text=True, vertical="top")
w3.column_dimensions["A"].width = 140
wb.save("teksten_invoerwerkmap.xlsx")
print("ok", len(LEES_MIJ), len(OVERIG))
