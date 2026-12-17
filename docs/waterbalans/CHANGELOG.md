# Wijzigingen

## Afregeling vinden (17 december 2026)

- `regiomodel.py`: staat de afregeling aan en ontbreekt blad `Regio_afregeling` in de invoerwerkmap, dan wordt `afregeling_v1_LHM2018.xlsx` in dezelfde map gelezen.
  Voorheen stopten de runs, de afregelscripts, het gevoeligheidsscript en de Dash-app met "Worksheet named 'Regio_afregeling' not found".
- `src/afregeling/` en `gevoeligheid_peil_capillair.py` rekenen expliciet met `afregeling=False`. In het gevoeligheidsscript zou anders de capillaire factor 1,0 stil door de afgeregelde factor worden vervangen.
- Let op: `meerjarig_basecase_alle_regios_1970_2022.xlsx` (versie 1.0) is zonder afregeling gemaakt. `run_meerjarig.py` rekent nu met afregeling en geeft dus andere uitkomsten: Deelregio17, 2018: beregening uit oppervlaktewater 12,9 in plaats van 23,9 mln m3, extern water 157,6 in plaats van 60,9 mln m3.

## Opname in git (17 december 2026)

- Model opgenomen in de repository `regionale-deltaverkenner`; indeling en paden aangepast (zie `README.md`), rekenregels ongewijzigd.
- `run_basecase_deelregio17.py`, `gevoeligheid_peil_capillair.py` en de Dash-app zoeken hun invoer nu in `data/3-input`; ze verwachtten de werkmappen naast de scripts.
- De twee tests zijn ook met `python -m unittest` te draaien; de controles zijn gelijk gebleven.

## v1 (stand 11 december 2026, na eerste lokale run)

Wijzigingen ten opzichte van de eerste zip (`Regionale_Waterbalans_v1.zip`, 114 bestanden):

- `model/scenario_regio.py`: standaardinstellingen voor Deelregio17: `AFREGELING = True`, `REGIO`, `SCEN_NEERSLAG`, `SCEN_POTVERDAMPING`, `SCEN_KWEL` en `SCEN_WEGZIJGING` = Deelregio17.
- `invoer/scenario_invoer_template.xlsx`: rij `afregeling_gebruiken` = 1 toegevoegd in blad Algemeen (regel 14); spatie achter de parameternaam verwijderd. Het blad `Regio_afregeling` staat niet in deze werkmap, maar in `invoer/afregeling_v1_LHM2018.xlsx` (via `afregeling_pad`).
- `model/regiomodel.py`: spaties voor of na parameternamen in blad Algemeen worden genegeerd (in de werkmap stond `afregeling_gebruiken ` met een spatie erachter; zonder deze aanpassing werd de schakelaar dan stilzwijgend overgeslagen).
- `tests/test_referentie.py`: roept `draai_regio` nu met `afregeling=False` aan, zodat de test niet afhangt van de schakelaar in de werkmap.

Niet opgenomen: de uitvoerbestanden van de eerste run in `resultaten/` (`uitvoer_baseline_Deelregio17.xlsx`, `uitvoer_volledig_baseline_Deelregio17.xlsx`).
- Toegevoegd voor de overdracht: `OVERDRACHT.md`, `.gitattributes` (Excel als binair) en een uitgebreidere `.gitignore`.
