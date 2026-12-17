# Regionale waterbalans Nederland, versie 1.0 (11 december 2026)

Vereenvoudigde regionale waterbalans voor Nederland (opdracht Deltares, strategische planning). Een dekadaal (36 dekaden per jaar) twee-reservoirs bodemwatermodel
per profiel (landgebruik x bodemtype x beheervorm), opgeteld per deelregio (21), met twee open-waterbakjes (peilbeheerd en niet-peilbeheerd).
Eenheden: mm per dekade; m3 = mm x m2 / 1000. Zomerhalfjaar = dekade 10 t/m 27. Beheervormen: niet beheerd, beregend_opp, beregend_gw, elk met en zonder " + peil".

Het model is ontwikkeld door Willem van Deursen en staat sinds december 2026 in de repository `regionale-deltaverkenner`, samen met
de analyse-apps. Alle paden zijn relatief (zie `src/model/pad.py`) en hieronder gegeven vanaf de hoofdmap van de repository.

## Indeling

```
src/model/         het rekenhart: bodemprofielen.py, regiomodel.py, openwater.py, uitvoer_excel.py, uitvoer_volledig.py,
                   scenario_regio.py (Spyder-script met cellen: regio kiezen, rekenen, plots, Excel-uitvoer), pad.py (paden)
src/runs/          meerjarige en doorlopende runs 1970-2022 (run_meerjarig, run_voorraad, run_doorlopend) en de Excel-bouwer van de uitkomsten
src/afregeling/    afregeling op de LHM-vraag 2018: kalibreer_alle, cauchy_alle_regios, bouw_* ; deelregio17/ = de Deelregio17-experimenten
src/hulpscripts/   staring/ (capillaire koppeling, geparkeerd), excel_interface/ (Excel-UI en bouw landgebruiksbestand), dash_app/ (Dash, op hold)
src/archief/       oud of eenmalig; bewaard ter referentie
data/1-external/   LHM_resultaten/Watertekort_uitgesplitst/: LHM-vraag 2018 per deelregio, csv (niet in git)
data/2-interim/    tussenbestanden van scripts (.pkl, .log); mag leeg zijn (niet in git)
data/3-input/      scenario_invoer_template.xlsx (invoerwerkmap, stand 10 dec), LandgebruiksOppervlaktes_peil.xlsx, meteo.xlsx (1970-2022, 21 deelregio's),
                   afregeling_v1_LHM2018.xlsx (blad Regio_afregeling)
data/4-output/     runs/ = nieuwe uitvoer; v1.0/ = de uitkomsten bij de oplevering van versie 1.0; JJJJMMDD/ = leveringen voor de apps (niet in git)
tests/             test_referentie.py (afregeling uit), test_afregeling.py (afregeling aan, alle regio's)
docs/waterbalans/  deze documentatie, momentopname van het Claude-project; zie INDEX_projectdocumenten.md
```

De oorspronkelijke oplevering had een andere indeling. In de overige documenten in deze map staan nog de oude namen:
`invoer/` = `data/3-input/`, `invoer/lhm/` = `data/1-external/LHM_resultaten/Watertekort_uitgesplitst/`, `resultaten/` = `data/4-output/v1.0/`,
`werk/` = `data/2-interim/`, `documentatie/` = `docs/waterbalans/`; `model/`, `runs/`, `afregeling/`, `hulpscripts/` en `archief/` staan nu onder `src/`.

## Snel starten

1. Python met `numpy`, `pandas`, `openpyxl` (en `matplotlib` voor de plots); zie `requirements.txt`.
2. Spyder: open `src/model/scenario_regio.py` en werk de cellen (`#%%`) af. Keuzes (regio, scenario's) staan in Cel 2. De invoer komt uit `data/3-input`, de uitvoer gaat naar `data/4-output/runs`.
   Zet `AFREGELING = True` om de afregeling per regio te gebruiken.
3. In code: `from regiomodel import draai_regio` (zie de docstring voor alle argumenten), met `afregeling=True, afregeling_pad=".../afregeling_v1_LHM2018.xlsx"`.
4. Test na elke wijziging: `python tests/test_referentie.py` (seconden) en `python tests/test_afregeling.py` (enkele minuten). Beide moeten "OK" geven.

## Afregeling per regio (set v1_LHM2018)

Per deelregio staan in blad `Regio_afregeling` (in `data/3-input/afregeling_v1_LHM2018.xlsx`) vijf parameters: `cap_factor` (factor op de max. capillaire opstijging van alle bodemtypen),
`streefpeil_fractie` (een waarde per regio voor alle '+ peil'-beheervormen), `smax2_factor` (1,0), `peil_weerstand_dagen` (Cauchy-vertraging c; 0 = uit) en `bergingscoefficient_zone2` (0,1).
De waarden zijn bepaald op de LHM-vraag van 2018 (droog jaar): beregening (jaar) en peilbeheer (zomer) per regio gelijk aan LHM. Lege cel of 'n.v.t.' = standaardgedrag.
Aan/uit: argument `afregeling` of rij `afregeling_gebruiken` (0/1) in blad Algemeen van de invoerwerkmap. Details: `docs/waterbalans/afregeling-per-regio.md` en `docs/waterbalans/cauchy-uitwisseling-open-water-zone2.md`.

Afregeling opnieuw maken (vanuit `src/afregeling/`, in deze volgorde): `kalibreer_alle.py` -> `cauchy_alle_regios.py` -> `bouw_beste_afregeling.py` -> `bouw_afregelbestand.py`
(let op: de laatste overschrijft `data/3-input/afregeling_v1_LHM2018.xlsx`; kopieer dat bestand eerst naar een nieuwe naam als je de oude set wilt houden).
`bouw_afregeling_per_deelregio.py` en `vergelijk_lhm_model_2018.py` + `bouw_werkmap_vergelijking_lhm.py` maken de overzichts- en vergelijkingswerkmappen.

## Runs 1970-2022

`src/runs/run_meerjarig.py` (onafhankelijke jaren), `src/runs/run_voorraad.py` (voorraad begin/eind per profiel), `src/runs/run_doorlopend.py` (aaneengesloten jaren met overdracht van de voorraad,
inspeelperiode 1970-1979) en `src/runs/bouw_werkmap_doorlopend.py` (Excel met grafieken, o.a. aanvoer van extern water). Tussenresultaten komen in `data/2-interim/`.
De scripts gebruiken multiprocessing (Pool); start ze vanuit de terminal (`python src/runs/run_meerjarig.py`), niet vanuit een Spyder-cel.

## Wat is getest

- `tests/test_referentie.py`: Deelregio17, 2018, afregeling uit: beregening opp. 23,922; beregening GW 1,420; peilaanvulling 5,511; ETa land 629,305; extern 60,881; afvoer regio 408,556 mln m3 (tolerantie 0,01).
- `tests/test_afregeling.py`: alle regio's met afregeling aan reproduceren de waarden uit blad Resultaat_2018 (tolerantie 0,05 mln m3); alle balansen sluiten.
- Alle scripts compileren en de modules die door anderen worden geimporteerd (run_meerjarig, run_voorraad, run_doorlopend, kalibreer_alle) importeren vanuit deze map.
- Niet opnieuw doorgerekend vanuit deze map: de Deelregio17-experimenten in `src/afregeling/deelregio17/`, de Excel-bouwers `bouw_*` en `src/hulpscripts/` (Dash, Excel-interface, Staring); ze staan hier als naslag. Dash staat op hold.

## Bekende beperkingen en open punten

- Scripts die `draai_regio` zonder `afregeling` aanroepen (`src/runs/`, `src/afregeling/`, `gevoeligheid_peil_capillair.py`, Dash) stoppen met "Worksheet named 'Regio_afregeling' not found":
  in de invoerwerkmap staat `afregeling_gebruiken` op 1, maar het blad `Regio_afregeling` zit er niet in. Nog te kiezen: in deze scripts `afregeling=False` meegeven, of `afregeling=True` met `afregeling_pad`.
- Afregeling op een droog jaar (2018); geen validatie op andere jaren. Geen ETa-controle tegen LHM (de afregeling verhoogt de ETa gemiddeld met 16% t.o.v. de basis).
- De afregeling is effectief (compenseert verschillen in definities, bijvoorbeeld wat LHM onder peilbeheer rekent), geen fysische kalibratie.
- Client: is 475 dagen de weerstand c of de responstijd tau (= bergingscoefficient x c)? Definitie LHM-peilbeheer? bergingscoefficient per bodemtype?
- Deelregio13: LHM heeft geen beregening en geen peilbeheer, geen afregeling toegepast. Deelregio19: geen peilgebied. Deelregio11: streefpeil_fractie op de ondergrens 0,05.
- Placeholders: kwel/wegzijging per bodemtype, open-waterparameters (`ow_verdampingsfactor`, `ow_diepte_niet_peil_mm`), Kampereiland heeft geen meteo.
- De invoerwerkmap in `data/3-input/` is de versie van 10 december 2026 en bevat het blad `Regio_afregeling` niet; dat staat in `data/3-input/afregeling_v1_LHM2018.xlsx` en wordt via `afregeling_pad` gelezen.
  Wil je de afregeling in de invoerwerkmap zelf hebben: kopieer het blad in Excel (niet via een script, om externe koppelingen niet te beschadigen) en voeg in Algemeen `afregeling_gebruiken` toe.
- Overige keuzes die per run vastliggen: `docs/waterbalans/keuzes-volgende-run.md`.

## Versie en controle

Versie 1.0 is in git opgenomen zoals opgeleverd (eerste commit van het model); daarna zijn alleen de indeling en de paden aangepast. `CHECKSUMS.txt` is vervallen: git bewaart zelf de controlesom van elke versie.
Wijzigingen na de eerste oplevering: zie `CHANGELOG.md`.
Voorgaande momentopname: `milestone_2026-12-11.zip` (voor de Cauchy- en afregelwijzigingen in de code).
