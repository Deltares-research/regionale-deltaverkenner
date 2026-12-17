# Gevoeligheid voor verandering van beheervorm, Deelregio17 (3 december 2026)

## Vraag en opzet
Basecase: Deelregio17 uit `LandgebruiksOppervlaktes_peil.xlsx` (alle 1.517,5 km² onder peilbeheer, waarvan 90,75 km² open water). Scenario A: 50% van elke beheervorm met ' + peil' gaat naar de bijbehorende vorm zonder peil, voor alle bodemtypen en landgebruiken inclusief open water. Scenario B: zoals A, maar open water blijft peilbeheerd. Invoerwerkmap: de schoongemaakte template (streefpeil 0,6/0,8/0,8; ow_diepte_niet_peil_mm 300; ow_s0_niet_peil_fractie 0; cap_koppeling_zone2 0).

## Hoofdrun: capillaire koppeling uit (jaar, mln m³)
| | Basecase | A | B |
|---|---|---|---|
| Water van buiten de regio | 74,2 | 47,1 | 73,6 |
| Afvoer uit de regio | 450,9 | 420,1 | 451,5 |
| Peilaanvulling zone 2 | 3,23 | 1,61 | 1,61 |
| ETa land | 629,4 | 629,4 | 629,4 |
| Verdamping open water | 62,0 | 53,2 | 62,0 |

- ETa verandert niet: met cap_koppeling_zone2 = 0 is de capillaire opstijging een vast plafond, onafhankelijk van de vulling van zone 2. Peilaanvulling is dan vrijwel nul.
- Het effect komt uit het open water: het niet-peilbeheerde bakje is een buffer die inlaat en afvoer verlaagt; een leeg bakje verdampt minder. Beginvulling 0 maakt dat 13,6 mln m³ van de afvoerafname eenmalig vulling is.

## Capillaire koppeling aan (zone2_dikte_m 2 m, beginvulling open water 1, ow_fallback_andere_klasse 1)
Zie blad Aanvoer_koppeling in `beheerwissel_Deelregio17_vergelijking.xlsx`. Verschil met de basecase, jaar, mln m³:

| Instelling | Δ aanvoer naar land (A en B) | Δ water van buiten, B (land) | Δ water van buiten, A (land + open water) | Δ gecorrigeerd voor voorraad, B / A |
|---|---|---|---|---|
| uit | −1,6 (−4%) | −0,7 | −27,1 | +0,5 / −25,9 |
| plafond 20 | −21,6 (−34%) | −19,2 | −42,2 | −14,1 / −37,0 |
| plafond 30 | −46,0 (−45%) | −44,8 | −65,8 | −30,0 / −49,3 |
| plafond 50 | −52,8 (−47%) | −52,2 | −72,0 | −34,4 / −51,8 |

- Het absolute volume peilaanvoer hangt vrijwel geheel af van cap_plafond_mm_dekade (basecase: 3, 43, 94, 113 mln m³ voor uit, 20, 30, 50). Het relatieve effect verzadigt rond −45 tot −47% (halvering van het peilareaal) vanaf plafond 30.
- ETa van de basecase stijgt van 629 (77% van de potentiële 813) naar 748, 794 en 801 (plafond 20, 30, 50). Het effect van A op ETa blijft klein (−0,0 tot −5,1 mln m³).
- Zone 2 begint elke run vol; zonder peil eindigt die lager. Daarom is ook "water van buiten, gecorrigeerd voor voorraadverandering" opgenomen (alleen zinvol voor het hele jaar).
- Het effect van het open water (A − B) op water van buiten is −20 tot −26 mln m³ en hangt vooral af van diepte en beginvulling (placeholders).

## Advies en open punten
1. Capillaire koppeling aan, plafond één keer ijken tegen LHM over alle 22 deelregio's; rapporteer aanvoerkengetallen met een bandbreedte.
2. Referentiecijfers uit LHM per deelregio (jaar en zomerhalfjaar): capillaire opstijging, ETa en potentiële verdamping, beregening naar bron, aanvoer/infiltratie uit oppervlaktewater, kwel en wegzijging, en neerslag en potentiële verdamping uit dezelfde run.
3. Open-waterparameters (diepte, beginvulling, verdampingsfactor) zijn placeholders.

## Bestanden
`LandgebruiksOppervlaktes_peil_Deelregio17_scenario.xlsx` (change-blokken ingevuld), `beheerwissel_Deelregio17_vergelijking.xlsx`, `beheerwissel_scripts.zip`, bijgewerkte `regiomodel.py` en `openwater.py`.
