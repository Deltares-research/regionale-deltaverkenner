# Wijzigingen

## Versie 1.5 opgenomen in git (21 december 2026)

- Versie 1.1 tot en met 1.5 van Willem van Deursen (hieronder beschreven) samengevoegd met de wijzigingen in deze repository; indeling en paden aangepast. De invoerwerkmappen zijn gelijk aan v1.0; nieuw is `data/3-input/afregeling_v2_LHM2018_netto.xlsx`.
- Set v2 is de standaard, ook voor `draai_regio` zonder `afregeling_pad` (`AFREGELING_BESTAND` in `regiomodel.py`) en dus voor de analyse-apps: afgeregelde uitkomsten in de apps veranderen. Extern water 2018 verschuift per regio tussen -4,3 (Deelregio6) en +4,9 mln m3 (Deelregio16); Deelregio17: 157,6 naar 161,8 mln m3.
- De runs 1970-2022 en de basecase rekenen weer zonder afregeling, zoals in v1.1. Dit vervangt de opmerking van 17 december hieronder dat `run_meerjarig.py` met afregeling rekent.
- De nieuwe tests draaien ook met `python -m unittest`; `tests/test_afregeling.py` controleert dan set v1 en v2.
- `run_scenario_veengras_gevoeligheid.py`: het pad van de werkmap per plafond wordt in elk proces bepaald; onder Windows kenden de processen van `Pool` de variabele `PADEN` niet.
- De nieuwe resultaten staan in `data/4-output/v1.5/` (niet in git).

## v1.5 (21 december 2026): afregeling opnieuw bepaald op de netto peilbeheerreeks (set v2)

- `invoer/afregeling_v2_LHM2018_netto.xlsx` (nieuw): afregelset v2. De streefpeil_fractie en de keuze voor de Cauchy-vertraging zijn opnieuw bepaald tegen de netto LHM-reeks `vraag_peilbeheer` (zomerhalfjaar, dekade 10-27), met als model-peilbeheer de netto reeks `openwater.peilbeheer_netto_per_dekade` (sinds v1.2). De cap_factor is ongewijzigd (de beregening hangt niet van het peilbeheer af) en de keuze voor de vertraging is ongewijzigd (c = 1500 voor Deelregio 3, 4, 5, 9, 10 en 17; 475 voor Deelregio 14; overal elders 0). Verschillen in streefpeil_fractie groter dan 0,02: Deelregio4 (0,757 naar 0,707), Deelregio6 (0,245 naar 0,208), Deelregio11 (0,050 naar 0,264, niet meer op de ondergrens). Het zomertotaal komt nu voor alle afgeregelde regio's binnen 0,3% van LHM (streefpeil wordt met bisectie nauwkeuriger opgelost dan in v1). Het verloop per dekade verbetert niet (gemiddelde RMSE 3,56 in v1 tegen 3,58 in v2).
- `invoer/afregeling_v1_LHM2018.xlsx` blijft ongewijzigd in de map staan. De standaard is nu set v2: `AFREGELING_PAD` in `model/scenario_regio.py` en `tests/test_afregeling.py` (argument `v1` voor de oude set). De rekenkern (`model/`) is niet gewijzigd; alleen `model/scenario_regio.py` heeft een ander standaardpad.
- `afregeling/herafregeling_netto.py`, `herafregeling_basis.py`, `herafregeling_selectie.py`, `herafregeling_bouw.py`, `herafregeling_werkmap.py` (nieuw): bepalen set v2 en bouwen de vergelijkingswerkmap.
- `resultaten/afregeling_per_deelregio_2018_netto_met_neerslag.xlsx` (nieuw): grafieken per regio (kies de regio in Grafieken!B2) voor beregening en netto peilbeheer, met neerslag, model basis en model afgeregeld (v2); blad Afregeling zet v2 naast v1.
- `documentatie/herafregeling-netto-v2.md` (nieuw), `documentatie/afregeling-per-regio.md` (aanvulling).
- Niet opnieuw doorgerekend met set v2: het scenariovoorbeeld Deelregio17 (de code gebruikt nog set v1 via `AFR` in `runs/run_scenario_veengras.py`; `tests/test_scenario_veengras.py` heeft daarom dezelfde referentiewaarden als in v1.4), de zoutvoorbeeldrun en de meerjarige resultaten in `resultaten/`. Het effect van v2 is naar verwachting klein, behalve voor Deelregio 4, 6, 11 en 16.
- Alle zes tests geven OK vanuit deze map; `tests/test_afregeling.py` ook voor beide sets.

## v1.4 (19 december 2026): scenario grasland op veen uit beheer (Deelregio 17)

- `runs/run_scenario_veengras.py`, `runs/run_scenario_veengras_doorlopend.py`, `runs/run_scenario_veengras_gevoeligheid.py` (nieuw): scenario's maken en doorrekenen, ook doorlopend en met de capillaire koppeling.
- `model/regiomodel.py`: optioneel argument `ow_fallback` in `draai_regio()` (achteraan in de signatuur) dat de schakelaar `ow_fallback_andere_klasse` uit blad Algemeen overschrijft. Standaard ongewijzigd; alle bestaande uitkomsten zijn gelijk aan v1.3.
- `tests/test_scenario_veengras.py` (nieuw).
- `documentatie/scenario-veengras-deelregio17.md` (nieuw), `resultaten/scenario_veengras_Deelregio17.xlsx`.

## v1.3 (18 december 2026): zoutberekening als voorbeeld, open punten fase 1

- `model/regiomodel.py`: optioneel argument `zout` (dict) in `draai_regio()`, achteraan in de signatuur; overschrijft chloridewaarden en doorspoelparameters zonder de invoerwerkmap te wijzigen (sleutels in `ZOUT_SLEUTELS`). Zonder dit argument is het gedrag gelijk aan v1.2.
- `model/bodemprofielen.py`: de zoutmassa per zone wordt nu zelf doorgegeven in plaats van de concentratie. Reparatie van zoutverlies in profielen waar zone 1 droogvalt (ongeveer 3,5 van 22,5 kiloton in het voorbeeld). Nieuwe resultaatkolommen `massa1_einde` en `massa2_einde` (mg/m2). Waterresultaten ongewijzigd.
- `model/uitvoer_excel.py`: kolom `Peilbeheer_netto` (LHM-zin, negatief = overschot) in de dekade-uitvoer.
- `runs/run_zout_voorbeeld.py` (nieuw): voorbeeldrun Deelregio 17, 2018, drie varianten.
- `tests/test_zout_balans.py` (nieuw): de zoutbalans sluit per dekade; zonder zout is er geen zout; ETa ongewijzigd. `tests/test_peilbeheer_netto.py` controleert ook de Excelkolom.
- `documentatie/zoutrun-voorbeeld.md` en `documentatie/open-punten-fase1.md` (nieuw).

## v1.2 (18 december 2026): netto peilbeheer in LHM-zin

Toegevoegd (rapportage, de rekenkern is niet gewijzigd; alle bestaande uitkomsten zijn gelijk aan v1.1):

- `model/openwater.py`: functie `peilbeheer_netto_per_dekade()` (verdamping + wegzijging - neerslag - kwel op het peilbeheerde watervlak, niet naar 0 afgekapt, plus peilaanvulling van het land; negatief = overschot).
- `runs/run_meerjarig.py`: `kern()` geeft de extra kolommen `peilbeheer_netto`, `peilbeheer_netto_zomer` en `peilbeheer_overschot`; ook het scenarioscript krijgt ze.
- `tests/test_peilbeheer_netto.py` (nieuw).
- `documentatie/peilbeheer-netto-lhm.md` (nieuw): aanleiding, definitie, vergelijking met LHM 2018 en open punten.

## v1.1 (14 december 2026): reparatie schakelaar `afregeling_gebruiken`

Probleem: staat de schakelaar `afregeling_gebruiken` in blad Algemeen van de invoerwerkmap op 1 (zoals in v1), dan volgt `draai_regio()` die schakelaar wanneer het argument `afregeling` niet is meegegeven. Alle baseline- en kalibratiescripts gaven dan de fout `ValueError: Worksheet named 'Regio_afregeling' not found`, omdat dat blad niet in de invoerwerkmap staat maar in `invoer/afregeling_v1_LHM2018.xlsx`. Aan de rekenresultaten verandert niets.

Oplossing: de scripts die bewust zonder afregeling rekenen geven nu expliciet `afregeling=False` mee, zodat ze niet van de schakelaar afhangen:

- `runs/run_meerjarig.py`, `runs/run_doorlopend.py`, `runs/run_voorraad.py`, `runs/run_basecase_deelregio17.py`
- `afregeling/kalibreer_alle.py`, `afregeling/cauchy_alle_regios.py`, `afregeling/vergelijk_lhm_model_2018.py`
- `afregeling/deelregio17/`: `bouw_kal17.py`, `cauchy17.py`, `cauchy17b.py`, `kalibreer17.py`, `kalibreer17b.py`, `kritisch17.py`
- `model/gevoeligheid_peil_capillair.py`

Toegevoegd: `tests/test_baseline_schakelaar.py` (baselinescripts draaien ook met de schakelaar op 1). `README.md` en `OVERDRACHT.md` noemen deze test. De invoer, `model/regiomodel.py` en `model/scenario_regio.py` zijn ongewijzigd (`AFREGELING = True` blijft de standaard in `scenario_regio.py`).

Controle: `tests/test_referentie.py` en `tests/test_baseline_schakelaar.py` geven OK. De scripts die afregeling aan gebruiken (`tests/test_afregeling.py`, de runs met `afregeling_pad`) zijn niet gewijzigd.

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
