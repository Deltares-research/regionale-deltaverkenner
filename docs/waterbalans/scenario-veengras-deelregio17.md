# Scenario: grasland op veengronden uit beheer, Deelregio 17 (19 december 2026)

## Aanleiding
Het scenario 'beheerd naar onbeheerd' (50% en 100%) gaf een bijna lineair en daardoor voorspelbaar resultaat. Dit scenario is gerichter: één landgebruik op één bodemgroep in één regio, met een hypothese die vooraf niet vaststond.

## Keuzes (Willem, 19 december 2026)
- Landgebruik: alleen `Gras` (natuurgrasland en moeras blijven zoals ze zijn).
- Bodem: Veen en Moer, met expliciete uitsplitsing: elke variant is apart gedraaid voor Veen (a), Moer (b) en beide samen.
- Variant 1, beregening uit: `beregend_opp + peil` en `beregend_gw + peil` worden `niet beheerd + peil` (peilbeheer blijft).
- Variant 2, peilbeheer uit: alle beheervormen van dat gras worden `niet beheerd`.
- Open water blijft ongewijzigd (in Deelregio 17 volledig peilbeheerd). Het oppervlak per bodemtype en landgebruik blijft gelijk.
- Afregeling aan (set v1_LHM2018, niet opnieuw afgeregeld), rekenjaar 2018 en 1970-2022 als onafhankelijke jaren; daarnaast een doorlopende run en een gevoeligheid voor de capillaire koppeling.

## Oppervlak (km2)
Gras op Veen 244,0 (221,9 alleen peil, 21,6 beregend_opp + peil, 0,5 beregend_gw + peil); gras op Moer 83,9 (80,0, 3,75, 0,12). Samen 328 km2 van 1.187,6 km2 (28%).

## Resultaten (mln m3 per jaar)
| | Basis | 1 Beregening uit | 2 Peil uit | 2a Veen | 2b Moer |
|---|---|---|---|---|---|
| Inlaat van buiten 2018 | 157,6 | 157,3 (-0,4) | 118,8 (-38,8; -25%) | -29,2 | -9,6 |
| Peilaanvulling land 2018 | 129,1 | 129,1 | 87,2 (-41,9) | -31,7 | -10,1 |
| Afvoer regio 2018 | 405,8 | 405,8 | 392,0 (-13,8) | -9,0 | -4,9 |
| Verdamping land 2018 | 718,2 | 717,9 | 717,9 (-0,3) | | |
| Inlaat gemiddeld 1970-2022 | 89,3 | 89,3 | 70,2 (-19,1; -21%) | -14,1 | -5,1 |
| Inlaat doorlopend, gemiddeld | 89,4 | 89,3 | 70,3 (-19,1) | -14,1 | -5,1 |

## Wat het laat zien
1. Variant 1 doet vrijwel niets: beregening op veengras is maar 0,4 van de 13,8 mln m3 in Deelregio 17 (2018). Het peilbeheer houdt zone 2 op voorraad; de beregeningsvraag zit vooral op klei en zand.
2. Variant 2 haalt bijna de hele peilaanvulling van het gras weg (41,9 mln m3 in 2018) en verlaagt de inlaat met een kwart (2018) tot een vijfde (gemiddeld). Per km2 krijgt veen (130 mm per jaar) en moer (121) meer peilwater dan klei (61) en zand (108).
3. Het effect hangt van de droogte af: -60,5 in 1976, -38,8 in 2018 en -2,0 in 2012; correlatie met het zomerlijke neerslagtekort -0,84.
4. De verdamping verandert niet. Zone 2 van veen heeft 1100 mm berging (moer 700) en komt in de doorlopende run niet lager dan 768 mm (moer 372). Ook met de capillaire koppeling aan (plafond 20, 30 en 50 mm per dekade) blijft de verdamping gelijk en is de besparing in 2018 38 tot 48 mln m3.
5. Op lange termijn is de bespaarde inlaat gelijk aan de lagere afvoer (-19,1 beide, doorlopend): peilbeheer op veen laat vooral water doorstromen. In 2018 komt 25 van de 42 mln m3 peilaanvulling eenmalig uit de bodemvoorraad (jaren zijn onafhankelijk en starten vol) en 17 uit lagere afvoer.
6. De open-waterkoppeling (`ow_fallback`, landafvoer zonder eigen bakje naar het peilbeheerde bakje) maakt hier geen verschil: het veengras voert alleen in de winter af, als het open water toch overschot heeft.

## Beperkingen
- Geen maaivelddaling, veenoxidatie, CO2-uitstoot of opbrengst: het model rekent alleen water. 'Geen verdampingsverlies' is een modelresultaat; het zegt niets over schade aan het gewas of de bodem.
- Bodemparameters van veen en moer (Staringreeks) zijn niet gekalibreerd op veenweidegebied; kwel en wegzijging zijn placeholders.
- Geen nieuwe afregeling voor het scenario; de afgeregelde capillaire opstijging (cap_factor 2,27) en streefpeilfractie zijn die van de basis.
- Onafhankelijke jaren starten met volle voorraden; de doorlopende run (aparte spin-up per variant) laat zien dat dit de uitkomst op lange termijn niet verandert.

## Code
`runs/run_scenario_veengras.py` (scenario's maken en doorrekenen; 2018 of `meerjarig`, optie `--fallback0`), `runs/run_scenario_veengras_doorlopend.py`, `runs/run_scenario_veengras_gevoeligheid.py` (maakt een tijdelijke kopie van de invoerwerkmap in werk/ met blad CapOpstijging; de oorspronkelijke wordt niet gewijzigd), `tests/test_scenario_veengras.py`. Nieuw argument `ow_fallback` in `draai_regio()` (overschrijft de schakelaar uit blad Algemeen; standaard ongewijzigd).

## Uitvoer
`scenario_veengras_Deelregio17.xlsx` (Lees mij, Oppervlak, Jaar_2018, Veen_Moer_2018, Meerjarig, Per_jaar, Per_dekade_2018, Gevoeligheid) en de presentatie 'Scenario veengras uit beheer, Deelregio 17'.
