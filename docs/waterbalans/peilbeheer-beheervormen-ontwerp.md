# Peilbeheer en de zes beheervormen (ontwerp en implementatie, 29 november 2026)

## Besluit

Het model krijgt peilbeheer: de grondwaterzone (zone 2) wordt elke dekade aangevuld tot het streefpeil, zodat zij niet uitdroogt. Peilbeheer is te combineren met elke bestaande vorm, dus er zijn **zes beheervormen**: `niet beheerd`, `niet beheerd + peil`, `beregend_opp`, `beregend_opp + peil`, `beregend_gw` en `beregend_gw + peil`. Later kan blijken dat `niet beheerd + peil` overbodig is; voor nu zijn alle zes beschikbaar (besluit Willem).

## Werking

- Na percolatie, kwel, capillaire opstijging en wegzijging wordt zone 2 aangevuld tot `streefpeil_fractie` × smax2 (standaard 1,0), vóór de overstort. Het aangevulde water is de nieuwe flux `aanvoer_peil` (mm, m3), afkomstig uit oppervlaktewater, met de concentratie `chloride_peilwater_mg_per_l`.
- `aanvoer_peil` zit niet in `aanvoer_opp` (dat blijft alleen beregening). `water_aangevoerd` = beregening + aanvoer_peil. Totale aanvoer uit oppervlaktewater = aanvoer_opp + aanvoer_peil.
- Zone 1 krijgt niets rechtstreeks; het profiel profiteert alleen via capillaire opstijging (begrensd door `max_capillaire_opstijging`).
- De balans van zone 2 telt `aanvoer_peil` mee aan de instroomkant.
- Code: derde hook `_peil_aanvulling` in `BodemProfielBase` (default 0, bestaande klassen onveranderd), mixin `_PeilbeheerMixin` en klassen `OnbeheerdPeilProfiel` en `BeheerdPeilProfiel` in `bodemprofielen.py`. `regiomodel.py` leest de naam van de beheervorm (achtervoegsel ` + peil`) en kiest de klasse. Beregeningsparameters komen uit de eigen rij van de beheervorm; staat daar n.v.t. of niets, dan uit de rij van de basisvorm (terugval, aangepast 29 november). De peilparameters komen uit de rij van de peilvorm zelf.

## Blad `Beheer`: zes rijen, twee nieuwe kolommen

| beheer | chloride_beregeningswater_mg_per_l | chloride_spoelwater_mg_per_l | doorspoeling_cap_mm_dekade | chloride_peilwater_mg_per_l | streefpeil_fractie |
|---|---|---|---|---|---|
| niet beheerd | n.v.t. | n.v.t. | n.v.t. | n.v.t. | n.v.t. |
| niet beheerd + peil | n.v.t. | n.v.t. | n.v.t. | 0 | 1,0 |
| beregend_opp | 0 | 0 | 1000 | n.v.t. | n.v.t. |
| beregend_opp + peil | 0 | 0 | 1000 | 0 | 1,0 |
| beregend_gw | 0 | 0 | 1000 | n.v.t. | n.v.t. |
| beregend_gw + peil | 0 | 0 | 1000 | 0 | 1,0 |

(De peilrijen met beregening hebben nu hun eigen beregeningswaarden, zodat het chloride van het beregeningswater per beheervorm apart kan worden ingesteld. Waarden 0 en 1000 zijn de huidige placeholders; het chloride van het peilwater is nog een aanname.)

## Test (Deelregio17, 30% van elke rij naar de peilvariant)

- De baseline zonder peilrijen is identiek aan de berekening vóór de wijziging (verschil 0,0 m3 per profiel), alle 65 balansen sluiten.
- 130 profielen (65 met peil): alle balansen sluiten, S2 staat bij elke peilprofiel aan het einde van elke dekade op smax2, en de jaarsom van `aanvoer_peil` komt overeen met de herleiding uit de andere fluxen (|wegzijging| + opstijging − percolatie − kwel + overstort2).
- Excel-uitvoer en volledige uitvoer sluiten (nieuwe kolom Aanvoer peil, controles 0).
- **Effect met de huidige parameters:** aanvoer_peil is ca. 90 (klei) tot 185 (veen) mm per jaar en de afvoer per m2 stijgt met gemiddeld ca. 115 mm per jaar (zone 2 blijft vol en loopt dus eerder over). De ETa en het aantal dekaden met vochttekort veranderen **niet**: zonder peilbeheer zakt S2 hooguit tot 60% (zand) tot 87% (klei) van smax2, en de capillaire opstijging wordt begrensd door `max_capillaire_opstijging` (5-10 mm/dekade) en niet door de voorraad van zone 2.

## Besluiten en open punten

1. **Capillaire opstijging bij peilbeheer** (besluit 2 december 2026): peilbeheer heeft in het model **geen effect op de ETa**; dat is een bekende beperking. De gebruikers willen eerst het effect van peilbeheer op aanvoer en afvoer zien. Een koppeling van de maximale opstijging aan de vulling van zone 2 (uit de Staringreeks) is gebouwd en getest maar geparkeerd: ze maakt de afstand tot het grondwater een nieuwe, niet te controleren toestandsvariabele en verschuift de baseline (ETa +26%). Schakelaar `cap_koppeling_zone2` staat standaard uit; zie `capillaire-opstijging-koppeling-zone2.md`. Als het effect later nodig is: twee vaste invoerwaarden per bodemtype (zonder peil en met peil), afgelezen op één gekozen diepte; eerst de ETa van de baseline tegen LHM per deelregio vergelijken.
2. **Landgebruik-tabel** (opgelost 29 november): 510 rijen per regio; de nieuwe peil0/peil1-csv's geven oppervlak voor alle zes beheervormen (zie het laatste onderdeel).
3. **Excel-interface** (opgelost 29 november): `LandgebruiksOppervlaktes_peil.xlsx` heeft blokken met zes kolommen en een nieuw blad `Landgebruik_scenario` met 510 rijen.
4. **Dash-app**: `config.BEHEERVORMEN`, de kolomlijsten in `rekenen.py` (KOL_BASE/CHG/SCEN) en `app.py` (tabelkoppen) hebben nog drie vormen.
5. **Streefpeil**: nu een fractie van smax2; geen echte peilhoogte en geen seizoensverloop (zomer-/winterpeil).

## Landgebruiksinterface met peil0/peil1 (29 november 2026)

Nieuw bestand `LandgebruiksOppervlaktes_peil.xlsx` (map `Bodem_Gewassen_Peil_Oppervlak/Output`), gebouwd met `claude/code/excel_interface/bouw_landgebruik_peil.py` uit de 44 csv's `<regio>_OppHoofdcategorieen_peil0|peil1_m2.csv`.

- **Betekenis**: peil0 = oppervlak zonder peilbeheer, peil1 = oppervlak met peilbeheer; samen het oppervlak van de regio. Beheerrijen: `Niet beregend` → `niet beheerd`, `Opp` → `beregend_opp`, `GW` → `beregend_gw`; peil1 krijgt het achtervoegsel ` + peil`.
- **Tabel `Landgebruik`**: 22 regio's × 5 bodemtypen × 17 landgebruiken × 6 beheervormen = 11.220 rijen, scenario `baseline`, vaste waarden in m². Kolomnamen en bodemtypen (bod1 veen, bod2 moer, bod3 zand, bod4 klei en zavel, bod5 leem) ongewijzigd (`mapping_kolommen.json`).
- **Interface**: `Landgebruik_UI` heeft per bodemtype drie blokken (Baseline, Change, Scenario) met zes beheerkolommen plus totaal; controles (som change = 0, geen negatieve oppervlakte) werken per bodemtype. `Landgebruik_scenario` bevat 510 rijen `case1` voor de gekozen regio. Nieuw blad `Import_controle` vergelijkt de csv-totalen met de oude csv's en met de tabel.
- **Afwijking ten opzichte van de oude csv's**: het totale oppervlak is 2,5% lager (29,87 tegenover 30,63 miljard m²). Deelregio13 mist 49,6%, Deelregio17 10,7%, Deelregio10 5,7%, de rest 0–3,5%. Het verschil zit vooral in duin&heide, verhard, water en bos en in zand. Navragen bij de aanleverende partij.
- **Regio's met één type**: Kampereiland en Deelregio7, 8, 10 t/m 14, 16 en 17 hebben alleen peil1-oppervlak, Deelregio19 alleen peil0.
- **Modeltest**: met de tabel en een Beheer-blad met zes rijen draaien Kampereiland, Deelregio13, 17 en 19 met sluitende balansen (2 s voor vier regio's).
- **Nog niet gedaan**: Dash-app (drie beheervormen), Beheer-blad in de eigen invoerwerkmap (drie rijen en twee kolommen erbij), `scenario_regio.py` Cel 8 (oud scenario `bollen_beheerd`).

### Model leest de bladen basecase en scenario (29 november 2026)

`draai_regio(..., landgebruik_pad="LandgebruiksOppervlaktes_peil.xlsx")` leest de bladen `Landgebruik_basecase` (scenario `baseline`) en `Landgebruik_scenario` (scenario `scenario`; de naam `case1` is vervallen) en voegt ze samen (`lees_landgebruik_peil` in `regiomodel.py`). Beide bladen bevatten alleen de regio die in `Landgebruik_UI` (A1) is gekozen; een andere regio geeft een duidelijke foutmelding. Het bestand moet in Excel zijn doorgerekend en opgeslagen (formulecellen zonder opgeslagen waarde geven een foutmelding). `landgebruik_df` (Dash-app) en blad `Landgebruik` in de invoerwerkmap blijven werken zoals voorheen. In `scenario_regio.py` zijn `LANDGEBRUIK_PAD` en Cel 8 (baseline tegenover scenario) aangepast.
