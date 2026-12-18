# Wijzigingen

## Regionale balans: landgebruiksverandering (18 december 2026)

- De app regionale waterbalans (`src/apps/regiobalans_app`) draait het model nu zelf voor alle deelregio's, via `src/analyze/regiobalans_model.py`: meteojaar en afregeling zijn in de app te kiezen. Het open water komt uit het model in plaats van de voorlopige schatting (10% van het oppervlak); die schatting blijft alleen in de Excel-route (`serve.py --excel`).
- Nieuw tabblad Land use change: verplaats een deel van een landgebruik naar een ander landgebruik, per bodemtype of overal, en vergelijk het scenario met de basis (beregening uit oppervlaktewater, peilbeheer, open water, inlaat van buiten de regio, afvoer, ETa). Het beheer van het verplaatste oppervlak volgt impliciet het huidige aandeel beregening en peilbeheer van het nieuwe landgebruik in de regio, blijft gelijk, of wordt expliciet opgegeven (% beregend, % daarvan uit grondwater, % peilbeheer). Met hetzelfde landgebruik als bron en doel verandert alleen het beheer. Het oppervlak per bodemtype blijft gelijk; rekenregels van het model ongewijzigd.
- `build_standalone.py` rekent de basis van alle regio's met het model door (`--year`, `--no-afregeling`; `--excel` voor de oude route).
- Tabblad Region: op verzoek de volledige waterbalans uit de modelrun: wortelzone en grondwaterzone apart (percolatie, capillaire opstijging, overstort, bergingen), open water per bakje met berging, en de regio als geheel (uitwisseling met buiten de regio), elk met sluitingscontrole.

## Waterbalans-inspector rekent zelf (18 december 2026)

- De waterbalans-inspector (`src/apps/waterbalance_app`) draait het model nu zelf via `src/analyze/waterbalance_model.py`: regio, meteojaar (2018 uit het sjabloon of 1970-2022 uit `meteo.xlsx`) en afregeling aan/uit zijn in de app te kiezen. De Excel-uitvoer is niet meer nodig (nog wel te gebruiken met `serve.py --excel`). Rekenregels van het model ongewijzigd.
- Controle open water in `src/analyze/waterbalance.py` gecorrigeerd: bij het niet-peilbeheerde open water gaat `extern` (wat het bakje niet kon leveren) rechtstreeks naar het land en telt niet mee in de balans van het bakje, zoals in `openwater.py`. Voorheen faalde de controle in regio's waar dat bakje tekortschoot (Deelregio1, 4, 5, 6, 15 en 20 in 2018); dat bleef onopgemerkt omdat de Excel-uitvoer alleen Deelregio17 en Kampereiland bevatte.
- Bevinding, niet aangepast: in tien regio's (Deelregio1-6, 9, 15, 18 en 19, 2018 met afregeling) wordt de voorraad van zone 2 licht negatief, tot circa -5 mm, bij niet-beheerde profielen op zand (bos, natuur) met veel wegzijging. Wegzijging wordt onttrokken ook als zone 2 leeg is. De inspector meldt dit als mislukte controle "no negative storages".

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
