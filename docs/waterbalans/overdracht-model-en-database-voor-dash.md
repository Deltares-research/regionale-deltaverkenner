# Overdracht: model en database, startpunt voor de Dash-interface (23 november 2026)

Deze notitie is geschreven om een nieuwe thread in dit project direct verder te laten werken aan een Dash-interface rondom het regiomodel. Lees eerst deze notitie en daarna, voor het ontwerp, `claude/python-soilprofile-boezem-architectuur.md` (bevat het volledige ontwerplogboek) en `claude/doelgroepen-en-gebruikersniveaus.md`.

## 1. Waar staat wat

**De python-code staat in dit project** onder `claude/code/` (lees ze met `project_read`):

- `claude/code/bodemprofielen.py`: de profielklassen (twee-reservoirs water- en zoutbalans per profiel).
- `claude/code/regiomodel.py`: bouwt per tabelrij een profiel, rekent alle profielen door en telt ze op (`draai_regio`).
- `claude/code/uitvoer_excel.py`: schrijft de Excel-uitvoer (regio per dekade, per profiel).
- `claude/code/scenario_regio.py`: Spyder-script met cellen om te draaien, plots te maken en Excel te schrijven. Dit is de bestaande werkwijze die de Dash-app moet vervangen of aanvullen.
- `claude/code/importeer_landgebruik_csv.py`: eenmalig script dat de baseline van alle regio's uit de csv-bestanden in de platte tabel zet.

**De database (Excel) staat op Willems Google Drive**, in een submap van de gekoppelde map `.../Regionale Waterbalans/Data/Landgebruik&Oppervlaktes/Bodem_Gewassen_Oppervlak/Output/`, met de naam `_model_overdracht_2026-11-23`. Daarin staan een kopie van alle python-bestanden en het bestand `LandgebruiksOppervlaktes.xlsx` (de landgebruiksdatabase met de scenario-interface, zie 4). Dit is een momentopname van 23 november; Willem kan nieuwere versies hebben.

**De invoerwerkmap voor het model** (`scenario_invoer_template.xlsx`, met bladen Bodem, Gewas, Beheer, Algemeen, Kc_vector, Neerslag, Potverdamping, Kwel, Wegzijging, Landgebruik) is van Willem zelf en staat niet in dit project. Vraag in de nieuwe thread om de actuele versie (bijlage of Drive-map). De exemplaren die in eerdere sessies zijn gemaakt kunnen verouderd zijn.

## 2. Het model in het kort

- Het model rekent een **parallel bodemprofiel per combinatie van landgebruik × bodemtype × beheer**. Het oppervlak (m²) per profiel beschrijft de gewassamenstelling van de regio. Elk profiel heeft precies één gewas (één Kc-kolom).
- Interne eenheid is mm per dekade (36 dekaden per jaar). Reeksen in mm/dag worden bij het inlezen met het aantal dagen per dekade vermenigvuldigd. Uitvoer in m³ is mm × oppervlak_m2 / 1000.
- Beheervormen in de tabel: `niet beheerd` (klasse `OnbeheerdProfiel`), `beregend_opp` en `beregend_gw` (klasse `BeheerdProfiel`, met `bron_aanvoer` "opp" of "gw"). De berekening is gelijk; alleen de bron van het aanvoerwater is gescheiden (`aanvoer_opp`, `aanvoer_gw`). Het beheerde profiel vult elke dekade aan tot smax1. Beginwaarde s0_1 = smax1 (fractie 1).
- Rekenwijze per profiel: smax1 = beschikbaar vocht (mm/m) × worteldiepte (m). Landgebruiken met rekenwijze "uitgesloten" (Open water, Verhard oppervlak/kale grond, Glastuinbouw) worden gerapporteerd maar niet doorgerekend.
- Aanroep: `draai_regio(excel_pad, landgebruik_scenario, regio, scen_neerslag, scen_potverdamping, scen_kwel, scen_wegzijging, eenheid_neerslag="mm/dag", eenheid_potverdamping="mm/dag", eenheid_kwel="mm/dekade", eenheid_wegzijging="mm/dekade", schrikkeljaar=False)`. Het resultaat (`RegioUitvoer`) heeft `profielen` (tabel met jaartotalen per profiel), `totaal_per_dekade(groeperen_op)`, `balans_sluit()`, `uitgesloten`, `profielobjecten`, `tijdreeksen`, `keuzes` en `rijen_nul_overgeslagen`. Rijen met 0 m² worden overgeslagen en geteld.
- De scenario's voor neerslag/potentiële verdamping, kwel en wegzijging worden los gekozen (kolomnaam per blad). Ze zijn nog niet aan de regio gekoppeld.
- Test: alle 22 regio's draaien met de bijbehorende meteo (Deelregio N); alle balansen sluiten; ca. 18 seconden voor alle regio's samen. Kwel en wegzijging gebruiken voorlopig placeholderwaarden ("Basis", "Hoog").

## 3. De platte tabel `Landgebruik` (de basis)

Kolommen: `scenario | regio | bodemtype | landgebruik | beheer | oppervlak_m2`, oppervlak in m². De tabel bevat de volledige grid inclusief nullen: 5 bodemtypen (Zand, Klei en zavel, Leem, Moer, Veen) × 17 landgebruiken × 3 beheervormen = 255 rijen per regio en scenario. Nu 22 regio's (Kampereiland en Deelregio1 t/m Deelregio21), alleen scenario `baseline`, 5.610 rijen, vaste waarden (geen formules). Deze tabel is de bron; Kampereiland is het pilotgebied (134.375.000 m²). Het model filtert op scenario én regio.

## 4. De scenario-interface in `LandgebruiksOppervlaktes.xlsx`

Bladen: `Landgebruik` (de tabel hierboven), `Landgebruik_UI`, `Landgebruik_scenario`, `Lijsten`, en twee ruwe imports van de client (`Reg17OppHoofdcategorieen_m2`, `Kampereiland_OppHoofdcategoriee`).

- **`Landgebruik_UI`**: cel A1 is een keuzelijst met regio's (uit blad `Lijsten`, vaste waarden, gedefinieerde naam `Regio_lijst`). Per bodemtype zijn er drie blokken naast elkaar, in vijf rijen van blokken. **Baseline** (kolommen A:E) toont de tabel via SUMIFS voor de gekozen regio. **Change** (G:K) is het invoerblok: positieve waarden voor toename, negatieve voor afname, in m², per landgebruik en beheervorm. **Scenario** (M:Q) is baseline plus change.
- **Controles**: per bodemtype moet de som van het change-blok 0 zijn (er komt geen oppervlak bij of weg, het wordt alleen anders toegewezen) en baseline plus change mag nergens negatief worden. Cel G1 vat alle vijf de blokken samen; E1 controleert UI tegen de tabel.
- **`Landgebruik_scenario`**: platte tabel in dezelfde indeling als `Landgebruik`, 255 rijen, scenario `case1`, regio uit A1, oppervlak uit de scenarioblokken. Dit is wat het model als scenario kan inlezen. Voor een draai moeten deze rijen nu nog als waarden handmatig onder de baselinetabel in `Landgebruik` van de invoerwerkmap worden geplakt. Het blad bevat steeds één regio (de gekozen) en wordt overschreven bij elke nieuwe keuze.

Test van het geheel: met change-waarden wijkt case1 alleen af in de gewijzigde cellen, het totaal blijft gelijk, en `draai_regio(..., "case1", "Kampereiland", ...)` draait met sluitende balansen.

## 4b. Bouwscripts van de Excel-interface

De scripts waarmee de bladen `Landgebruik_UI`, `Lijsten` en `Landgebruik_scenario` zijn gebouwd staan in `claude/code/excel_interface/`. Volgorde: `ui_regio_dropdown.py` (verschuift de blokken, maakt de keuzelijst) → `ui_formules.py` (SUMIFS in de baselineblokken) → `ui_change.py` (change- en scenarioblokken met controles) → `ui_scenariotabel.py` (blad `Landgebruik_scenario`). Daarna: de vier externe-linkonderdelen herstellen uit het bronbestand en `check_rels.py` draaien (zie 5). De scripts lezen tussenbestanden die niet zijn bewaard (`LandgebruiksOppervlaktes_ui1.xlsx`, het originele bestand van Willem). Ze zijn dus vooral naslag voor de gebruikte patronen. Voor een aanpassing is het meestal het eenvoudigst het opgeleverde `LandgebruiksOppervlaktes.xlsx` te openen met openpyxl en `ui_change.py` of `ui_scenariotabel.py` als voorbeeld te gebruiken.

## 5. Valkuilen uit dit traject

- **Excel-melding "problem with some content"**: openpyxl verliest bij opslaan een relatie in de externe-linkonderdelen (`xl/externalLinks/externalLink1.xml` en `2.xml` met hun `_rels`) van Willems bestand, omdat dat externe verwijzingen en gedefinieerde namen (`LHM_*`, `Bodem_tabel`) bevat. Herstel na elke openpyxl-opslag: vervang die vier onderdelen door de originelen uit het bronbestand en controleer of er geen verwijzing naar een ontbrekend onderdeel is.
- **openpyxl `merge_cells`** wist de waarden van niet-ankercellen in het bereik. Voeg cellen samen ná het verplaatsen van cellen en verzamel eerst alle bereiken.
- **Geen zware matrixformules**: een uniekelijst met matrixformules over 50.000 rijen maakte het openen van het bestand tot ca. 15 minuten traag. Gebruik vaste lijsten of SUMIFS.
- **Formules in invoertabellen**: het model leest waarden. Formulecellen zonder opgeslagen waarde (niet eerder in Excel opgeslagen) lezen als leeg; het model geeft dan een foutmelding.
- Willem werkt in Spyder, mengt Nederlands en Engels en wil antwoorden in het Nederlands. Het bestand `LandgebruiksOppervlaktes.xlsx` is niet de hoofdwerkmap; overschrijf nooit zijn masterbestanden, lever nieuwe bestanden.

## 6. Open punten (inhoudelijk)

1. **Opslag van scenario's/cases**: nu één case (`case1`) voor één regio tegelijk, handmatig kopiëren naar de invoerwerkmap. Voor Dash moeten meerdere cases per regio bewaard kunnen worden (bijvoorbeeld als csv/json of in de tabel `Landgebruik` met eigen scenarionaam).
2. **Koppeling regio → meteo**: nu kiest het script de meteoscenario's los. Een koppeltabel (regio → neerslag-/verdampingskolom) ontbreekt.
3. **Kwel en wegzijging** per bodemtype of profiel in plaats van per regio; de huidige waarden zijn placeholders.
4. **Betekenis van "beheerd" voor natuur** is nog niet vastgesteld.
5. **Extra profieltype** met een andere rekenwijze (uit overleg met de eindgebruiker, nog zonder invulling): het model is hierop voorbereid, zie de ontwerpnotitie in het architectuurdocument.
6. **Region- en Boezem-klassen** (aggregatie boven profielniveau) zijn nog niet gebouwd.

## 7. Voorstel voor de Dash-interface (nog niet besloten)

Dit is een voorstel om te bespreken, geen besluit. De Dash-app zou de huidige Spyder-werkwijze in een scherm vatten:

1. Keuze van regio, baseline en case, met de meteo-/kwelscenario's.
2. Een bewerkbare tabel voor het change-blok per bodemtype met dezelfde controles (som 0, geen negatieve oppervlakte), vergelijkbaar met de Excel-interface.
3. Een knop "Draai" die `draai_regio` aanroept voor baseline en case en de uitkomsten toont: jaartotalen, regio per dekade (neerslag, EPot, EAct, afvoer, aanvoer opp/gw) en vergelijking baseline versus case.
4. Download van de Excel-uitvoer met `schrijf_uitvoer_excel`.

Beslis eerst met Willem: wie gebruikt de app (zie het doelgroepen-document), waar draait hij (lokaal of gedeeld), en hoe worden cases opgeslagen. Dat bepaalt of de Excel-interface naast de app blijft bestaan of vervangen wordt.
