# Wijzigingen

## v1 (stand 11 december 2026, na eerste lokale run)

Wijzigingen ten opzichte van de eerste zip (`Regionale_Waterbalans_v1.zip`, 114 bestanden):

- `model/scenario_regio.py`: standaardinstellingen voor Deelregio17: `AFREGELING = True`, `REGIO`, `SCEN_NEERSLAG`, `SCEN_POTVERDAMPING`, `SCEN_KWEL` en `SCEN_WEGZIJGING` = Deelregio17.
- `invoer/scenario_invoer_template.xlsx`: rij `afregeling_gebruiken` = 1 toegevoegd in blad Algemeen (regel 14); spatie achter de parameternaam verwijderd. Het blad `Regio_afregeling` staat niet in deze werkmap, maar in `invoer/afregeling_v1_LHM2018.xlsx` (via `afregeling_pad`).
- `model/regiomodel.py`: spaties voor of na parameternamen in blad Algemeen worden genegeerd (in de werkmap stond `afregeling_gebruiken ` met een spatie erachter; zonder deze aanpassing werd de schakelaar dan stilzwijgend overgeslagen).
- `tests/test_referentie.py`: roept `draai_regio` nu met `afregeling=False` aan, zodat de test niet afhangt van de schakelaar in de werkmap.

Niet opgenomen: de uitvoerbestanden van de eerste run in `resultaten/` (`uitvoer_baseline_Deelregio17.xlsx`, `uitvoer_volledig_baseline_Deelregio17.xlsx`).
- Toegevoegd voor de overdracht: `OVERDRACHT.md`, `.gitattributes` (Excel als binair) en een uitgebreidere `.gitignore`.
