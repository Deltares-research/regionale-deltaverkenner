# Bodemparameters per bodemtype (blad `Bodem`), voorstel 25 november 2026

De placeholders in blad `Bodem` (100–300 mm/m, smax2 overal 300 mm, opstijging overal 5 mm/dekade) zijn vervangen door waarden die zijn afgeleid van de Staringreeks (Wösten e.a., 2001, Alterra-rapport 153, https://edepot.wur.nl/43272). Het beschikbaar vocht is het volumetrische vochtgehalte bij pF 2,0 min dat bij pF 4,2, maal 1000. De indeling van de vijf klassen in bouwstenen is een eigen indeling op basis van de omschrijvingen in de Staringreeks; het is niet de officiële BOFEK-koppeltabel.

## Waarden voor blad `Bodem`

| bodemtype | beschikbaar_vocht_mm_per_m | smax2_mm | max_capillaire_opstijging_mm_dekade |
|---|---|---|---|
| Zand | 200 | 320 | 10 |
| Klei en zavel | 230 | 500 | 5 |
| Leem | 285 | 590 | 10 |
| Moer | 310 | 700 | 10 |
| Veen | 460 | 1100 | 10 |

## Herkomst

- **beschikbaar_vocht_mm_per_m** komt uit de bovengrondbouwstenen: zand B1–B4 (186, 208, 285, 278; grof zand B5 is 83), klei en zavel B7–B12 (172–290, gemiddeld 230), leem B13–B14 (297, 271), moer B15/B17/B18 (284, 304, 343), veen B16 (461).
- **smax2_mm** = 2 m × beschikbaar vocht van de ondergrond (zand 160, klei en zavel 250, leem 295, moer 350, veen 550 mm/m, uit de ondergrondbouwstenen O1–O4, O8–O13, O14–O15, O18 en O16–O17). De dikte van zone 2 is **2 m** (besluit Willem, 25 november 2026): dieper dan de meeste beworteling, maar voldoende om zone 1 te beïnvloeden. Bij een andere dikte schaalt smax2 evenredig.
- **max_capillaire_opstijging_mm_dekade** is **niet uit de bron**: de Staringreeks geeft alleen de hoogte boven het grondwater waarbij een flux van 1 mm/dag (10 mm/dekade) mogelijk is (zand 77–87 cm, leem 54–95 cm, veen 71 cm, zavel 64–73 cm, klei 26–37 cm). De waarden 10 en 5 zijn een inschatting en moeten later aan de grondwaterstand gekoppeld worden.

## Kanttekeningen

- Het model gebruikt de bovengrondwaarde voor de hele wortelzone. Bij diepe wortels (bos 1,5 m, fruit 1–1,2 m) overschat dat vooral zand (bovengrond 186 tegen ondergrond 115 mm/m).
- Met pF 2,2 als veldcapaciteit vallen vooral de zandwaarden lager uit.
- Zone 2 is nu veel groter dan de oude 300 mm (bij veen 1100 mm; met `s0_2_fractie` = 1,0 in het huidige invoerbestand begint zone 2 vol). Daardoor loopt zone 2 minder snel over (`overstort2`) en verandert het afvoerpatroon. Draai baseline vóór en na de wijziging en vergelijk de balans en de afvoer.
- Preciezer: BOFEK-eenheden per klasse koppelen aan hun bouwstenen en oppervlaktegewogen middelen per deelregio (vraagt de koppeltabel BOFEK2020 naar bouwsteen).

## Effect van de nieuwe waarden (test 25 november 2026)

Baseline voor Kampereiland en Deelregio17, met de regio's eigen neerslag, verdamping, kwel en wegzijging uit `scenario_invoer_template.xlsx`. Vergeleken zijn de oude placeholders in blad `Bodem` en de nieuwe waarden; de rest van de invoer is gelijk (ook `s0_1_fractie` en `s0_2_fractie` zijn beide 1,0). Alle balansen sluiten, het aantal profielen is gelijk.

| Regio | ETa | Afvoer | Aanvoer oppervlaktewater | Dekaden met vochttekort (alle profielen) |
|---|---|---|---|---|
| Kampereiland | +10,8% (58,0 → 64,3 mln m3) | −12,7% (50,6 → 44,2 mln m3) | −8,3% | 106 → 27 |
| Deelregio17 | +13,5% (440 → 500 mln m3) | −15,1% (345 → 293 mln m3) | −4,1% | 177 → 37 |

De afvoer daalt vooral bij veen (Kampereiland 22,0 → 17,5 mln m3, Deelregio17 69,2 → 52,0) en zand (2,4 → 1,9; 74,2 → 58,1). Een grotere berging in de wortelzone en in zone 2 geeft meer verdamping en minder afvoer; de neerslag is ongewijzigd. De richting is logisch, de omvang moet nog worden vergeleken met gemeten of gemodelleerde afvoer.
