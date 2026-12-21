# Regionale waterbalans Nederland, versie 1.5 (21 december 2026)

Vereenvoudigde regionale waterbalans voor Nederland (opdracht Deltares, strategische planning). Een dekadaal (36 dekaden per jaar) twee-reservoirs bodemwatermodel
per profiel (landgebruik x bodemtype x beheervorm), opgeteld per deelregio (21), met twee open-waterbakjes (peilbeheerd en niet-peilbeheerd).
Eenheden: mm per dekade; m3 = mm x m2 / 1000. Zomerhalfjaar = dekade 10 t/m 27. Beheervormen: niet beheerd, beregend_opp, beregend_gw, elk met en zonder " + peil".

Het model is ontwikkeld door Willem van Deursen en staat sinds december 2026 in de repository `regionale-deltaverkenner`, samen met
de analyse-apps. Alle paden zijn relatief (zie `src/model/pad.py`) en hieronder gegeven vanaf de hoofdmap van de repository.

## Indeling

```
src/model/         het rekenhart: bodemprofielen.py, regiomodel.py, openwater.py, uitvoer_excel.py, uitvoer_volledig.py,
                   scenario_regio.py (Spyder-script met cellen: regio kiezen, rekenen, plots, Excel-uitvoer), pad.py (paden)
src/runs/          meerjarige en doorlopende runs 1970-2022 (run_meerjarig, run_voorraad, run_doorlopend) en de Excel-bouwer van de uitkomsten;
                   scenario veengras uit beheer (run_scenario_veengras*) en de voorbeeldrun met zout (run_zout_voorbeeld), Deelregio17
src/afregeling/    afregeling op de LHM-vraag 2018: kalibreer_alle, cauchy_alle_regios, bouw_* (set v1), herafregeling_* (set v2); deelregio17/ = de Deelregio17-experimenten
src/hulpscripts/   staring/ (capillaire koppeling, geparkeerd), excel_interface/ (Excel-UI en bouw landgebruiksbestand), dash_app/ (Dash, op hold)
src/archief/       oud of eenmalig; bewaard ter referentie
data/1-external/   LHM_resultaten/Watertekort_uitgesplitst/: LHM-vraag 2018 per deelregio, csv (niet in git)
data/2-interim/    tussenbestanden van scripts (.pkl, .log); mag leeg zijn (niet in git)
data/3-input/      scenario_invoer_template.xlsx (invoerwerkmap, stand 10 dec), LandgebruiksOppervlaktes_peil.xlsx, meteo.xlsx (1970-2022, 21 deelregio's),
                   afregeling_v2_LHM2018_netto.xlsx (standaard) en afregeling_v1_LHM2018.xlsx (blad Regio_afregeling)
data/4-output/     runs/ = nieuwe uitvoer; v1.0/ en v1.5/ = de uitkomsten bij de opleveringen (v1.5/ alleen de nieuwe); JJJJMMDD/ = leveringen voor de apps (niet in git)
tests/             test_referentie.py (afregeling uit), test_baseline_schakelaar.py, test_peilbeheer_netto.py, test_zout_balans.py,
                   test_scenario_veengras.py, test_afregeling.py (afregeling aan, alle regio's) en de tests van de analyse-apps
docs/waterbalans/  deze documentatie, momentopname van het Claude-project; zie INDEX_projectdocumenten.md
```

De oorspronkelijke oplevering had een andere indeling. In de overige documenten in deze map staan nog de oude namen:
`invoer/` = `data/3-input/`, `invoer/lhm/` = `data/1-external/LHM_resultaten/Watertekort_uitgesplitst/`, `resultaten/` = `data/4-output/v1.0/` (nieuw in v1.5: `data/4-output/v1.5/`),
`werk/` = `data/2-interim/`, `documentatie/` = `docs/waterbalans/`; `model/`, `runs/`, `afregeling/`, `hulpscripts/` en `archief/` staan nu onder `src/`.

## Snel starten

1. Python met `numpy`, `pandas`, `openpyxl` (en `matplotlib` voor de plots); zie `requirements.txt`.
2. Spyder: open `src/model/scenario_regio.py` en werk de cellen (`#%%`) af. Keuzes (regio, scenario's) staan in Cel 2. De invoer komt uit `data/3-input`, de uitvoer gaat naar `data/4-output/runs`.
   Zet `AFREGELING = True` om de afregeling per regio te gebruiken.
3. In code: `from regiomodel import draai_regio` (zie de docstring voor alle argumenten), met `afregeling=True, afregeling_pad=".../afregeling_v2_LHM2018_netto.xlsx"`.
4. Test na elke wijziging: `python tests/test_referentie.py`, `python tests/test_baseline_schakelaar.py` en `python tests/test_peilbeheer_netto.py`, `python tests/test_zout_balans.py`, `python tests/test_scenario_veengras.py` (seconden) en `python tests/test_afregeling.py` (enkele minuten; met het argument `v1` de oude set). Alle zes moeten "OK" geven.

## Afregeling per regio (standaard: set v2_LHM2018_netto)

Per deelregio staan in blad `Regio_afregeling` (in `data/3-input/afregeling_v2_LHM2018_netto.xlsx`) vijf parameters: `cap_factor` (factor op de max. capillaire opstijging van alle bodemtypen),
`streefpeil_fractie` (een waarde per regio voor alle '+ peil'-beheervormen), `smax2_factor` (1,0), `peil_weerstand_dagen` (Cauchy-vertraging c; 0 = uit) en `bergingscoefficient_zone2` (0,1).
De waarden zijn bepaald op de LHM-vraag van 2018 (droog jaar): beregening (jaar) en peilbeheer (zomer) per regio gelijk aan LHM. In set v2 is het model-peilbeheer de netto reeks (`openwater.peilbeheer_netto_per_dekade`, in dezelfde zin als de LHM-reeks `vraag_peilbeheer`, met negatieve waarden bij overschot); in de oude set v1 was dat de inlaat minus beregening uit oppervlaktewater. De cap_factor is gelijk in v1 en v2; streefpeil_fractie is opnieuw bepaald, de keuze voor de vertraging (c) is gelijk gebleven. Lege cel of 'n.v.t.' = standaardgedrag.
Aan/uit: argument `afregeling` of rij `afregeling_gebruiken` (0/1) in blad Algemeen van de invoerwerkmap. Details: `docs/waterbalans/afregeling-per-regio.md`, `docs/waterbalans/herafregeling-netto-v2.md` en `docs/waterbalans/cauchy-uitwisseling-open-water-zone2.md`.

Afregeling opnieuw maken (vanuit `src/afregeling/`, in deze volgorde): `kalibreer_alle.py` -> `cauchy_alle_regios.py` -> `bouw_beste_afregeling.py` -> `bouw_afregelbestand.py`
(let op: de laatste overschrijft `data/3-input/afregeling_v1_LHM2018.xlsx`; kopieer dat bestand eerst naar een nieuwe naam als je de oude set wilt houden).
Set v2 opnieuw maken (vanuit `src/afregeling/`, in deze volgorde): `herafregeling_netto.py` -> `herafregeling_basis.py` -> `herafregeling_selectie.py` -> `herafregeling_bouw.py` -> `herafregeling_werkmap.py`
(duurt samen ongeveer een kwartier; leest de cap_factor uit `afregeling_v1_LHM2018.xlsx`, schrijft `data/3-input/afregeling_v2_LHM2018_netto.xlsx` en `data/4-output/runs/afregeling_per_deelregio_2018_netto_met_neerslag.xlsx`; tussenbestanden in `data/2-interim/`).
`bouw_afregeling_per_deelregio.py` en `vergelijk_lhm_model_2018.py` + `bouw_werkmap_vergelijking_lhm.py` maken de overzichts- en vergelijkingswerkmappen.

## Runs 1970-2022

`src/runs/run_meerjarig.py` (onafhankelijke jaren), `src/runs/run_voorraad.py` (voorraad begin/eind per profiel), `src/runs/run_doorlopend.py` (aaneengesloten jaren met overdracht van de voorraad,
inspeelperiode 1970-1979) en `src/runs/bouw_werkmap_doorlopend.py` (Excel met grafieken, o.a. aanvoer van extern water). Tussenresultaten komen in `data/2-interim/`.
De scripts gebruiken multiprocessing (Pool); start ze vanuit de terminal (`python src/runs/run_meerjarig.py`), niet vanuit een Spyder-cel.

## Wat is getest

- `tests/test_referentie.py`: Deelregio17, 2018, afregeling uit: beregening opp. 23,922; beregening GW 1,420; peilaanvulling 5,511; ETa land 629,305; extern 60,881; afvoer regio 408,556 mln m3 (tolerantie 0,01).
- `tests/test_afregeling.py`: alle regio's met afregeling aan reproduceren de waarden uit blad Resultaat_2018 van het afregelbestand (standaard set v2; `v1` voor de oude set; tolerantie 0,05 mln m3); alle balansen sluiten.
- Alle scripts compileren en de modules die door anderen worden geimporteerd (run_meerjarig, run_voorraad, run_doorlopend, kalibreer_alle) importeren vanuit deze map.
- Niet opnieuw doorgerekend vanuit deze map: de Deelregio17-experimenten in `src/afregeling/deelregio17/`, de Excel-bouwers `bouw_*` en `src/hulpscripts/` (Dash, Excel-interface, Staring); ze staan hier als naslag. Dash staat op hold.

## Bekende beperkingen en open punten

- Wanneer staat de afregeling aan? De schakelaar `afregeling_gebruiken` staat in de invoerwerkmap op 1, dus `draai_regio` zonder argument `afregeling`, de analyse-apps en de Dash-app rekenen met afregeling (set v2).
  De runs 1970-2022 en de basecase (`src/runs/`), de afregelscripts en `gevoeligheid_peil_capillair.py` zetten haar altijd uit (sinds v1.1); het scenario veengras rekent met set v1.
- Het scenariovoorbeeld Deelregio17 (`src/runs/run_scenario_veengras*.py`, `tests/test_scenario_veengras.py`, `data/4-output/v1.5/scenario_veengras_Deelregio17.xlsx`), de zoutvoorbeeldrun en de meerjarige resultaten in `data/4-output/v1.0/` zijn berekend met set v1 of zonder afregeling en niet opnieuw doorgerekend met v2. Het scenariovoorbeeld gebruikt in de code nog set v1 (constante `AFR`); het effect van v2 is daar klein (streefpeil Deelregio17 0,990 tegen 0,997).
- Afregeling op een droog jaar (2018); geen validatie op andere jaren. Geen ETa-controle tegen LHM (de afregeling verhoogt de ETa gemiddeld met 16% t.o.v. de basis).
- De afregeling is effectief (compenseert verschillen in definities, bijvoorbeeld wat LHM onder peilbeheer rekent), geen fysische kalibratie.
- Client: is 475 dagen de weerstand c of de responstijd tau (= bergingscoefficient x c)? Definitie LHM-peilbeheer? bergingscoefficient per bodemtype?
- Deelregio13: LHM heeft geen beregening en geen peilbeheer, geen afregeling toegepast. Deelregio19: geen peilgebied. In set v2 zit geen regio meer op de ondergrens van streefpeil_fractie (Deelregio11 was 0,05 in set v1, nu 0,264).
- Placeholders: kwel/wegzijging per bodemtype, open-waterparameters (`ow_verdampingsfactor`, `ow_diepte_niet_peil_mm`), Kampereiland heeft geen meteo.
- De invoerwerkmap in `data/3-input/` is de versie van 10 december 2026 en bevat het blad `Regio_afregeling` niet; dat staat in `data/3-input/afregeling_v2_LHM2018_netto.xlsx` (de oude set `afregeling_v1_LHM2018.xlsx` staat er nog naast) en wordt automatisch gelezen als het naast de invoerwerkmap staat (of via `afregeling_pad`).
  Wil je de afregeling in de invoerwerkmap zelf hebben: kopieer het blad in Excel (niet via een script, om externe koppelingen niet te beschadigen) en voeg in Algemeen `afregeling_gebruiken` toe.
- Overige keuzes die per run vastliggen: `docs/waterbalans/keuzes-volgende-run.md`.

## Versie en controle

Versie 1.0 is in git opgenomen zoals opgeleverd (eerste commit van het model); daarna zijn alleen de indeling en de paden aangepast. `CHECKSUMS.txt` is vervallen: git bewaart zelf de controlesom van elke versie.
Versie 1.5 (21 december 2026) is daar met een driewegsamenvoeging in verwerkt. Wijzigingen na de eerste oplevering: zie `CHANGELOG.md`.
Voorgaande momentopname: `milestone_2026-12-11.zip` (voor de Cauchy- en afregelwijzigingen in de code).
