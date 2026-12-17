# Herrun gevoeligheidsanalyses Deelregio17 met beregening_regel = 1 (10 dec 2026)

## Instellingen
- Invoerwerkmap: scenario_invoer_template.xlsx van Willem (sha 315f14f2..., 10 dec 2026), met beregening_regel = 1 (behoefte), cap_koppeling_zone2 = 0.
- Kwel en wegzijging: kolom Deelregio17 (herkomst LHM nog te bevestigen). Landgebruik: LandgebruiksOppervlaktes_peil.xlsx, blad Landgebruik, baseline.
- Code: regiomodel e9b24744..., bodemprofielen 48392e85..., openwater 46ea7982... (ongewijzigd t.o.v. de eerdere run).
- Werkmappen: gevoeligheid_peil_capillair_Deelregio17_regel1.xlsx (24 rastercases + 3 referenties; Controle: alle verschillen 0, alle balansen sluiten) en beheerwissel_Deelregio17_vergelijking_regel1.xlsx (basecase, scenario A en B, gevoeligheid open water, Staring-raster). 0 formulefouten na recalc.

## Peil x capillair, hele jaar (mln m3), regel 1 versus eerdere run (regel 0)
| case | extern oud | extern nieuw | peilaanvulling oud | nieuw | ETa |
|---|---|---|---|---|---|
| R1 (0,6/0,8/0,8; factor 1,0) | 73,4 | 60,9 | 4,4 | 5,5 | 629,4 |
| R2 (factor 1,2) | 74,7 | 62,8 | 8,7 | 10,6 | 646,2 |
| R3 (factor 1,5) | 79,7 | 69,0 | 16,8 | 19,1 | 670,9 |
| 0,2 overal | 71,5 | 58,4 | 0,0 | 0,0 | 629,4 |
| 0,8 overal | 85,7 | 73,1 | 19,2 | 20,3 | 629,4 |
| 1,0 overal | 232,8 | 227,5 | 178,3 | 181,9 | 629,4 |
Water van buiten totaal (extern + aanvoer GW) R1: 62,3.
- Extern daalt in alle cases 11-13 mln m3 door de nieuwe beregeningsregel (beregening opp+gw 39,1 naar 25,3); de peilaanvulling stijgt licht (1-2 mln m3) omdat de wortelzone minder vol staat.
- ETa verandert niet met de streefpeil_fractie; alleen met de capillaire factor.
- Peilaanvulling en extern stijgen sterk boven streefpeil_fractie 0,8 (0,9: extern 110; 1,0: 227).

## Beheerwissel (50% van '+ peil' naar zonder peil), hele jaar
- Water van buiten: 62,3 (basecase), 36,5 (A), 60,9 (B). Delta A = -25,8 (met regel 0 was dit -27,9).
- Afvoer regio: 408,4 / 378,2 / 408,9. Peilaanvulling 5,51 / 2,76 / 2,76. ETa gelijk in alle cases.
- Met capillaire koppeling aan (plafond 50): aanvoer land -49%; zie blad Aanvoer_koppeling (geparkeerd).

## Let op
- Jaarbalans land: voorraadafname -14,3 mln m3 in de basecase (begin 986,8, eind 972,5), omdat zone 2 vol begint (s0_2_fractie = 1) en naar het streefpeil zakt. Geen inspeelperiode; ook bij regel 0 (-12). Effect op deltas is klein, op absolute cijfers niet.
- De betekenistekst bij beregening_regel in de werkmap zegt nog 'nog af te stemmen met de client'.
