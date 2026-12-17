# Open water als eigen bakje (ontwerp en implementatie, 1 december 2026; invoer aangepast 2 december)

## Besluit (Willem)
Open water wordt niet meer buiten de berekening gelaten maar krijgt twee eigen reservoirs per regio: **peilbeheerd** (wordt op niveau gehouden) en **niet-peilbeheerd** (loopt leeg). De verdamping van het open water is de verliesterm. Keuzes: gekoppeld aan het land (afvoer erin, aanvoer eruit), verdamping = Makkink x factor, berging als diepte in mm in de invoer, kwel en wegzijging werken ook op het open water.

## Werking (code: `openwater.py`, aangeroepen vanuit `draai_regio`)
- Oppervlak: de rijen met landgebruik Open water in de landgebruikstabel (rekenwijze `open water` in blad Gewas). Beheer met achtervoegsel ` + peil` telt als peilbeheerd, de rest als niet-peilbeheerd.
- Landprofielen rekenen zoals voorheen; daarna worden twee open-waterbakjes doorgerekend (eenrichtingskoppeling, geen terugkoppeling naar het land).
- Instroom = afvoer van de landprofielen van dezelfde soort (met ` + peil` naar het peilbeheerde bakje, de rest naar het niet-peilbeheerde). Onttrekking = `aanvoer_opp` + `aanvoer_peil` van die profielen (beregend_gw niet). Wat het bakje niet kan leveren is `extern`.
- Per dekade, m3: IN = neerslag op open water + kwel + instroom land; UIT = verdamping + wegzijging + onttrekking land + afvoer + verandering voorraad.
- Niet-peilbeheerd: voorraad 0..smax (smax = diepte_niet_peil_mm x oppervlak). Volgorde: onttrekking (tekort = extern), verdamping (beperkt tot wat er is), wegzijging, overstort boven smax.
- Peilbeheerd: voorraad constant. Verdamping, wegzijging en onttrekking gaan volledig door; saldo > 0 is afvoer, saldo < 0 is inlaat (extern).
- Oppervlak 0 van een soort: geen bakje, landafvoer gaat ongewijzigd door, aanvoer is extern. Zo is het gedrag identiek aan voor de invoering (getest: ETa en afvoer gelijk met de oude template waarin Open water `uitgesloten` staat).
- Regio-afvoer = afvoer uit het open water (`RegioUitvoer.afvoer_regio_per_dekade()`); de afvoer uit de landprofielen blijft apart zichtbaar.

## Invoer
Drie nieuwe rijen in blad `Algemeen` (kolommen parameter | waarde | eenheid | betekenis): `ow_verdampingsfactor` (placeholder 1,0), `ow_diepte_niet_peil_mm` (placeholder 300 mm) en `ow_s0_niet_peil_fractie` (1,0). In blad Gewas moet de rekenwijze van Open water `open water` zijn (was `uitgesloten`). Een apart blad `OpenWater` is niet nodig (dat is alleen nog een alternatief als het blad bestaat); bestaande invoerwerkmappen worden handmatig aangepast, niet via openpyxl, omdat de template externe links bevat die openpyxl bij opslaan beschadigt (Excel meldt dan een corrupt bestand; 2 dec 2026).

## Uitvoer
Excel: blad Regio_per_dekade heeft kolommen Afvoer land, Afvoer regio en Extern (open water); nieuw blad Open_water met de balans per bakje per dekade; controle van het balansresidu in Lees mij. Dash: kengetallen Afvoer regio, Afvoer uit landprofielen, Verdamping open water, Extern water; afvoergrafiek toont regio-afvoer.

## Volledige uitvoer (2 dec 2026)
`uitvoer_volledig.py`: nieuw blad `Open_water` (lange tabel per bakje en dekade), `Regio_totaal` heeft extra kolommen voor de open-waterposten en EXTERN, en een nieuw blad `Regiobalans` met (A) jaarbalans land, (B) jaarbalans totale regio inclusief open water en voorraadverandering, (C) totaal water van buiten de regio = aanvoer GW + extern + doorspoeling, (D) interne overdracht land <-> open water. Aanvoer opp en aanvoer peil komen uit het open water en tellen dus niet mee als instroom van buiten in de regiobalans. Test Deelregio17: residu land en regio 0,0; instroom regio 1.329,2 en uitstroom 1.330,5 mln m3, verschil = voorraadverandering land (-1,3).

## Test
Alle 22 regio's: balansen van de landprofielen en van het open water sluiten (residu < 1e-8 m3), ETa gelijk aan het oude model. Deelregio17 (52,5 km2 open water, alles als peilbeheerd): neerslag op open water 38,6, verdamping 35,9, instroom land 392,6, onttrekking land 144,7, inlaat extern 152,4, afvoer regio 402,5 mln m3/jaar (was 392,6). Test met half niet-peilbeheerd en 5 mm diepte: 13 dekaden leeg, verdamping beperkt.

## Beperkingen en open punten
1. Chloride in het open water wordt niet bijgehouden (de chloride van peil- en beregeningswater blijft invoer).
2. Geen terugkoppeling: beregening wordt niet beperkt als het niet-peilbeheerde open water leeg is.
3. Neerslag en EAct in de kengetallen (Dash, mm in Regio_per_dekade) betreffen alleen de landprofielen; open water staat in het blad Open_water.
4. In de csv-levering van 1 december stond al het open water van Deelregio17 onder `niet beheerd + peil`; in de levering van 2 december heeft de meeste regio's ook niet-peilbeheerd open water (bijv. Deelregio6: 41,2 km2, loopt in 8 dekaden leeg bij 300 mm diepte).
5. Verdampingsfactor, diepte en s0 zijn placeholders; één factor voor het hele jaar (een factor per maand/dekade is een kleine uitbreiding).
6. `uitvoer_volledig.py` (per profiel) en de Excel-landgebruiksinterface zijn niet aangepast; de Dash-opmaak is niet opnieuw in de browser getest.
