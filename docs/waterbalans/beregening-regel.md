# Beregeningsregel: tot veldcapaciteit of alleen behoefte (12 nov 2026)

## Aanleiding
Opmerking van de client: de beregening vult de wortelzone aan tot maximale capaciteit in plaats van tot genoeg om de potentiële verdamping te dekken. Door de vochtigere wortelzone wordt meer neerslag afgevoerd, wat de beregeningsvraag opdrijft (schatting client: ongeveer een derde).

## Bevestiging
Klopt voor de code. `BeheerdProfiel._beregening` gaf `max(0, smax1 - voorraad)`: elke dekade aanvullen tot smax1.

## Nieuwe schakelaar
- Blad Algemeen: `beregening_regel` (0/1). 0 = tot veldcapaciteit (oorspronkelijke regel; de code gebruikt dit als de rij ontbreekt). 1 = alleen behoefte. **Standaard in de invoerwerkmap: 1 (wens van de client, 10 dec 2026).**
- Regel 'behoefte': doelvoorraad = min(smax1, max(kritische grens zone 1, epot x kc van die dekade)); beregening = max(0, doel - voorraad na capillaire opstijging). Ks = 1 en ETa = potentieel, zonder de wortelzone vol te zetten.
- `draai_regio(..., beregening_regel_override='veldcapaciteit'|'behoefte')` voor tests zonder de Excel aan te passen.
- Hook-signatuur: `_beregening(voorraad, eta_pot)`.

## Effect Deelregio17 (hele jaar, mln m3; cap-koppeling uit, fallback uit)
| | veldcapaciteit | behoefte |
|---|---|---|
| beregening opp+gw basecase | 39,1 | 25,3 (-35%) |
| water van buiten basecase (extern) | 72,3 | 59,7 |
| afvoer land basecase | 415,3 | 404,2 |
| ETa land | 629,4 | 629,4 |
| verschil scenario - basecase, water van buiten | -27,1 | -25,0 |

Conclusie: de schatting van de client (ongeveer een derde) klopt voor de beregeningsvraag. De conclusie van de beheerwissel (minder water van buiten bij 50% naar niet-peil) verandert nauwelijks (-27,1 naar -25,0). ETa blijft gelijk.

## Open
- Besloten 10 dec 2026: default = 1 (behoefte), op verzoek van de client. De rij `beregening_regel` (waarde 1) staat nu in blad Algemeen (rij 13) van de invoerwerkmap; door Willem in Excel toegevoegd en door mij gecontroleerd: andere bladen ongewijzigd, model leest de rij, basecase Deelregio17 geeft beregening 25,3 en extern 60,85 mln m3 per jaar (gelijk aan de testrun met regel 'behoefte').
- Betekenistekst in de werkmap noemt nog 'nog af te stemmen met de client': die is achterhaald en kan weg.
- `run_basecase_deelregio17.py` volgt nu de werkmap (BEREGENING_REGEL = None) en toont de waarde.
- Scripts: /home/claude/bw/beregen_test.py.

## Controle kwel/wegzijging: Basis (placeholder) versus kolom Deelregio17 (12 nov 2026)
Alle eerdere Deelregio17-runs gebruikten scen_kwel/scen_wegzijging = "Basis" (placeholder; 22,8 mm kwel en -34,2 mm wegzijging per jaar). De werkmap bevat per deelregio een kolom (Deelregio17: 65,7 en -100,9 mm per jaar; herkomst volgens het blad: LHM-uitvoer, nog te controleren). Hieronder dezelfde runs met de kolom Deelregio17 (hele jaar, mln m3, scenario = 50% van peil naar niet-peil):

| kwel | regel | water van buiten basecase | Δ scenario-basecase | afvoer open water basecase |
|---|---|---|---|---|
| Basis | veldcapaciteit | 72,3 | -27,1 | 450,9 |
| Deelregio17 | veldcapaciteit | 73,4 | -27,9 | 419,4 |
| Basis | behoefte | 59,7 | -25,0 | 439,5 |
| Deelregio17 | behoefte | 60,9 | -25,8 | 408,4 |

Conclusie: kwel/wegzijging veranderen vooral de afvoer (ca. -31 mln m3, netto meer wegzijging); water van buiten en het effect van de beheerwissel veranderen met ca. 1 mln m3 (3%). Het effect van de beheerwissel is dus robuust voor de keuze van deze reeksen. ETa en beregening blijven gelijk. Open water krijgt dezelfde kwel/wegzijging per mm als het land (5,97 kwel en 9,16 wegzijging mln m3 per jaar over het watervlak); of dat klopt voor een watervlak moet met LHM-tussenresultaten worden getoetst. Script: bw/kwel_test.py.
