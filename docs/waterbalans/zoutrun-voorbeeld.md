# Voorbeeldrun zoutberekening, Deelregio 17, 2018

Stand 18 december 2026, model versie 1.3. Afgesproken in de afsluitende workshop van fase 1: een run met zout als voorbeeld van hoe het werkt, niet afgeregeld en niet gekalibreerd.

## Wat de run is

Een rekenrun van Deelregio 17 voor rekenjaar 2018, zonder afregeling (`afregeling=False`), met drie varianten:

0. zonder zout (de gewone baseline);
1. met zout en doorspoeling zoals het model die al kent (grens 250 mg/l, maximum 1000 mm per dekade);
2. met zout en een doorspoelmaximum van 25 mm per dekade.

De concentraties zijn illustratief en niet gekalibreerd of gevalideerd: neerslag 5 mg/l, kwel 150, peilwater 80, beregeningswater 80 en spoelwater 80 mg/l; begin van het jaar 30 mg/l in zone 1 en 100 mg/l in zone 2. De invoerwerkmap (overal 0 mg/l chloride) is niet gewijzigd: de waarden worden als `zout`-argument aan `draai_regio()` meegegeven.

## Hoe je het zelf draait

```
python runs/run_zout_voorbeeld.py
python tests/test_zout_balans.py
```

Wijzig de waarden in `ZOUT` bovenin `runs/run_zout_voorbeeld.py` om andere aannames te proberen. Toegestane sleutels staan in `ZOUT_SLEUTELS` in `model/regiomodel.py`: `c0_1`, `c0_2`, `chloride_kwelwater`, `chloride_neerslag`, `chloride_beregeningswater`, `chloride_spoelwater`, `chloride_peilwater`, `doorspoeling_cap`, `kritische_chloride`. Een onbekende sleutel geeft een `ValueError`. Zonder `zout`-argument rekent het model exact als in v1.2.

## Hoe de zoutberekening werkt

Elk profiel heeft twee bakjes (zone 1 wortelzone, zone 2 grondwaterzone) met hoeveelheid zout en water. Zout komt binnen met neerslag en beregeningswater en spoelwater (zone 1), kwel en peilwater (zone 2). Verdamping voert alleen water af. Zout verlaat het profiel met overstort/afvoer en met wegzijging. In beregende profielen wordt doorgespoeld als de concentratie in zone 1 boven de kritische grens van het gewas komt (250 mg/l uit blad Gewas): precies zoveel dat de concentratie terugkomt op de grens, begrensd door het doorspoelmaximum. Het spoelwater telt als water van buiten en wordt niet uit het open water gehaald. Het open water houdt geen zout bij.

## Gevonden en opgelost: zoutverlies in droge profielen

De zoutmassa werd per dekade doorgegeven als concentratie. Droogt zone 1 uit (niet-beheerde profielen), dan ging door de ondergrens van 0,1 mm water per dekade zout verloren: ongeveer 3,5 van 22,5 kiloton aan invoer. Nu wordt de massa zelf doorgegeven (`massa1_einde` en `massa2_einde` in de resultaten). De waterresultaten zijn hierdoor niet veranderd; zonder zout rekent het model zoals in v1.2. De nieuwe test `tests/test_zout_balans.py` controleert dat de zoutbalans per dekade sluit (grootste residu 9e-9 kg).

## Resultaten (Deelregio 17, 2018)

| | Zonder zout | Met zout | Met zout, max 25 mm |
|---|---|---|---|
| Doorspoeling (mln m3) | 0 | 41,8 | 28,9 |
| Beregening uit oppervlaktewater (mln m3) | 23,9 | 3,9 | 8,4 |
| Zout in (kiloton Cl) | | 22,5 | 21,9 |
| Zout uit (kiloton Cl) | | 43,7 | 42,6 |
| Maximum Cl zone 1 beregend (mg/l) | | 206 | 412 |

Het zout in komt vooral van kwel (13,5), neerslag (5,0) en spoelwater (3,3); het zout uit gaat met afvoer (32,6) en wegzijging (11,1). De voorraad neemt af met 21,2 kiloton: het eerste jaar heeft geen inloopperiode en begint met een hoge beginconcentratie die uitspoelt.

## Wat je ermee moet doen en wat niet

- Het is een voorbeeld van het mechanisme, geen voorspelling van chloride in Deelregio 17.
- Doorspoeling verandert de waterbalans sterk: beregening uit oppervlaktewater daalt van 23,9 naar 3,9 mln m3 terwijl de totale aanvoer stijgt, omdat spoelwater als water van buiten telt. Of dat zo moet is een open vraag.
- De concentratie in zone 1 van droge, niet-beheerde profielen zegt weinig: daar zit bijna geen water in.
- Zout in het open water, kalibratie en een inloopperiode van meerdere jaren zitten er niet in.

## Uitvoer

`zout_voorbeeld_Deelregio17_2018.xlsx` (Lees mij, Samenvatting, Per beheervorm, Grafieken, Dekade_data) en de presentatie 'Zoutberekening: voorbeeldrun Deelregio 17'.
