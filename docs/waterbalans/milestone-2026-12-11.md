# Milestone 11 december 2026: model, data en kalibratie-experimenten Deelregio17

Momentopname voordat het model verder wordt aangepast (Cauchy-uitwisseling open water <-> zone 2, kalibratie op LHM).

## Inhoud
- `code/`: modelcode (regiomodel.py met nieuw argument `smax2_factor`, bodemprofielen.py, openwater.py), runscripts (meerjarig, voorraad, doorlopend), werkmapbouwers, kalibratie- en vergelijkingsscripts, en `test_cauchy.py` (experiment; patcht de peilaanvulling in het testscript, de modelcode is niet gewijzigd).
- `invoer/`: scenario_invoer_template.xlsx (beregening_regel = 1, cap_koppeling_zone2 = 0), LandgebruiksOppervlaktes_peil.xlsx, meteo.xlsx (1970-2022, Deelregio1-21).
- `resultaten/`: de werkmappen van deze fase.
- `tests/test_referentie.py`: Deelregio17, 2018, vergelijkt zes kerncijfers met de referentie (tolerantie 0,01 mln m3). Draaien vanuit `code/`.
- `CHECKSUMS.txt`: sha256 van alle bestanden.

## Referentie (Deelregio17, 2018, onafhankelijk jaar, mln m3)
beregening opp. 23,92; beregening GW 1,42; peilaanvulling land 5,51; ETa land 629,3; extern open water 60,88; afvoer regio 408,6.

## Wat is gedaan sinds de vorige milestone
- Meerjarige meteo 1970-2022 (meteo_dekaden_1970_2022_deelregios.xlsx); basecase per jaar voor 21 regio's; landvoorraad begin/eind/deltaS; doorlopende run met overdracht van de voorraad (spin-up 1970-1979), met grafieken voor aanvoer extern water.
- LHM-vraag 2018 (map Watertekort_uitgesplitst, alleen vraag: doorspoeling, peilbeheer, beregening) in een werkmap met controle dekade/jaar/zomer; vergelijking met het model per regio en dekade.
- Kalibratie Deelregio17 op LHM: zie hieronder.

## Bevindingen kalibratie (alleen Deelregio17, 2018)
- Beregening (LHM 12,95; model 23,9) hangt alleen af van `max_capillaire_opstijging`; factor 2,3 geeft 12,75, maar de ETa stijgt dan van 629 naar 720 mln m3. Toets tegen LHM-ETa nodig.
- `streefpeil_fractie` en `smax2` werken alleen op het peilbeheer en alleen via (1 - fractie) x smax2: niet los te kalibreren. Het zomertotaal peilbeheer (LHM 129,4) en het verloop per dekade zijn niet tegelijk te treffen (fractie 0,8: totaal 130, correlatie 0,29; compromis factor 2,6 / fractie 0,68: 76, RMSE 5,7).
- Test Cauchy-uitwisseling open water -> zone 2 (c = 475 d, mu = 0,1, dus tau = 47,5 d, 19% van het verschil per dekade), streefpeil 1,0, factor 1,0: peilbeheer zomer 124,6, RMSE per dekade 5,3 (beste tot nu toe). Beregening blijft dan 23,9; met capillaire factor 2,3 stijgt het peilbeheer naar 219. Alleen de richting open water naar zone 2 is getest; open vraag bij de client: is 475 dagen de weerstand c of de responstijd (dan 2% per dekade).
- Vergelijking met LHM (alle regio's, 2018): model beregening 1,4 tot 6 keer LHM (totaal 325 tegen 142 mln m3); peilbeheer zomer meestal lager dan LHM (Deelregio5 en 6 hoger).

## Open punten
1. ETa van het model tegen LHM per deelregio (nodig om de capillaire factor te beoordelen).
2. Definitie LHM-peilbeheer (watervlak, zomer-/winterpeil, ontwateringswater) en wat 'extern' in ons model dekt.
3. Cauchy-parameters: c of tau, mu per bodemtype, richting terug (zone 2 -> open water), hoe met de overstort.
4. Betekenistekst beregening_regel in de invoerwerkmap en opmerking bij Bodem (Willem past aan in Excel).
5. Herkomst kwel/wegzijging (LHM?), open-waterparameters (placeholders), Kampereiland (geen meteo).
6. Dash-app staat op hold.
