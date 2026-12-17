# Vergelijking met de sigarendoos 2018 (Deelregio17) - 8 dec 2026

Sigarendoos (Willem): peilhandhaving open water + peil = som per dekade van max(0, potentiele verdamping + wegzijging - neerslag - kwel) x oppervlak open water + peil. Deelregio17: 382,6 mm/jaar x 90,75 mln m2 = 34,72 mln m3 (Kc 1,2: 43,2 mln m3).

Het model reproduceert dit exact (34,717 mln m3) op het peilbeheerde open-waterbakje: oppervlak, meteo, kwel en wegzijging zijn gelijk.

## Waarom de modeluitvoer 5,5 gaf
De kolom 'Aanvoer peil' (aanvoer_peil) is de peilaanvulling van de LANDprofielen met '+ peil' naar zone 2 (grondwaterzone van het land), niet de peilhandhaving van het open water. Hernoemd naar 'Peilaanvulling land (zone 2)'. De peilhandhaving van het open water zit in 'Extern' van het peilbeheerde bakje.

## Ontleding Extern peilbeheerd (basecase Deelregio17, beregening 'behoefte', kwel/wegzijging Deelregio17; mln m3 per jaar)
| | jaar | zomer (dek. 10-27) |
|---|---|---|
| tekort watervlak (sigarendoos) | 34,72 | 31,80 |
| + onttrekking beregening (aanvoer opp) | 23,91 | 23,91 |
| + onttrekking peilaanvulling land (zone 2) | 5,51 | 3,17 |
| + verrekening binnen de dekade | -3,29 | -1,49 |
| = Extern (inlaat) | 60,85 | 57,39 |

## Wijzigingen in de code
- openwater.py: nieuwe kolom tekort_watervlak_m3.
- uitvoer_excel.py: nieuw blad Extern_ontleding; kolom 'Aanvoer peil' hernoemd; Open_water-blad met tekortkolom.
- uitvoer_volledig.py: blok E in Regiobalans (ontleding), hernoemde labels, Open_water-blad met tekortkolom.
- Kolomnamen in de data (aanvoer_peil_m3) zijn ongewijzigd.

Open: verdampingsfactor open water (1,0 nu; sigarendoos Kc 1,2; Kc_vector zegt 1,25) is een keuze (zie keuzes-volgende-run.md, punt 6).

## Land: beregening in de sigarendoos versus het model (Deelregio17, basecase, 9 dec 2026)
Sigarendoos: Watervraag Opp = 80,5 mln m3 (210,4 mln m2), Watervraag GW = 3,2 mln m3 (8,4 mln m2), beide = Tekort (zelfde 382,6 mm/jaar als het open water: Epot x 1 + wegzijging - neerslag - kwel, per dekade) x oppervlak. De opp-oppervlakte bevat Glastuinbouw (55,6 mln m2), die het model uitsluit; vergelijkbaar oppervlak is 154,8 mln m2 (beregend_opp + peil) en 8,4 mln m2 (beregend_gw).

Trap van sigarendoos naar model (mln m3 per jaar, opp + gw):
| stap | opp | gw | totaal | % van stap 0 |
|---|---|---|---|---|
| 0 sigarendoos op vergelijkbaar oppervlak | 59,2 | 3,2 | 62,4 | 100 |
| 1 zonder kwel en wegzijging (Epot - P) | 57,2 | 3,1 | 60,3 | 97 |
| 2 met Kc per gewas | 52,6 | 2,7 | 55,3 | 89 |
| 3 model, regel veldcapaciteit, zonder capillaire opstijging | 52,3 | 2,7 | 55,0 | 88 |
| 4 model, regel behoefte, zonder capillaire opstijging | 35,4 | 2,0 | 37,4 | 60 |
| 5 model, regel veldcapaciteit, met capillaire opstijging | 37,2 | 2,0 | 39,1 | 63 |
| 6 model, regel behoefte, met capillaire opstijging | 23,9 | 1,4 | 25,3 | 41 |
Op het volledige sigarendoos-getal (inclusief glastuinbouw, 83,7) is het model 30% (regel behoefte met capillair).

Conclusie: kwel/wegzijging en Kc verklaren ongeveer 11%; wortelzonebuffer (neerslagoverschot bewaren, geen overdracht in de sigarendoos) en capillaire opstijging de rest. De capillaire opstijging is de grootste onzekerheid (vaste 5-10 mm/dekade; Staring-koppeling geparkeerd) en wordt nog niet 'betaald' uit de peilaanvulling.
