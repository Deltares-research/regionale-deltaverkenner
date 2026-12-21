# Overdracht: regionale waterbalans Nederland, versie 1.5 (21 december 2026)

> Dit document beschrijft de mapindeling van de oorspronkelijke oplevering. De huidige plek van de bestanden staat in [README.md](README.md).

Dit is de eerste oplevering van de vereenvoudigde regionale waterbalans voor Nederland (opdracht Deltares). Deze pagina zegt wat er in de map zit, hoe je het draait en wat nog open staat. De details staan in `README.md`; wijzigingen sinds de eerste zip staan in `CHANGELOG.md`.

## Wat zit erin

- `model/`: het rekenhart (Python): bodemmodel per profiel, optelling per deelregio (21), twee open-waterbakjes, Excel-uitvoer.
- `invoer/`: invoerwerkmap, landgebruik per deelregio, meteo 1970-2022, LHM-vraag 2018 (csv) en de afregeling per regio (`afregeling_v2_LHM2018_netto.xlsx`, de oude set `afregeling_v1_LHM2018.xlsx` staat er nog naast).
- `runs/`, `afregeling/`: meerjarige runs en de scripts die de afregeling bepalen.
- `resultaten/`: werkmappen met uitkomsten van de gedraaide analyses; bedoeld als naslag, niet als onderdeel van de code.
- `documentatie/`: ontwerp- en analysedocumenten (zie `INDEX_projectdocumenten.md`).
- `tests/`: zes tests (hieronder).
- `hulpscripts/`, `archief/`: Dash-app (op hold), Excel-interface, Staring-koppeling (geparkeerd) en oud materiaal. Niet opnieuw doorgerekend vanuit deze map.

## Hoe draai je het

1. Python met `numpy`, `pandas`, `openpyxl` en `matplotlib` (zie `requirements.txt`).
2. Test: `python tests/test_referentie.py`, `python tests/test_baseline_schakelaar.py` en `python tests/test_peilbeheer_netto.py`, `python tests/test_zout_balans.py`, `python tests/test_scenario_veengras.py` (seconden) en `python tests/test_afregeling.py` (enkele minuten). Alle zes moeten `OK` geven.
3. Eén regio doorrekenen: open `model/scenario_regio.py` in Spyder (of een andere omgeving) en werk de cellen af. Regio en scenario's staan bovenaan.
4. Meerjarige runs (1970-2022) vanuit de terminal: `python runs/run_meerjarig.py` (en `run_voorraad.py`, `run_doorlopend.py`). Ze gebruiken multiprocessing.

Alle paden zijn relatief; start de scripts vanuit deze map of vanuit een submap.

## Wat je moet weten over de afregeling

De afregeling is geen onderdeel van het model zelf: de waarden per regio staan in `invoer/afregeling_v2_LHM2018_netto.xlsx` (standaard sinds v1.5) en zijn bepaald met de scripts in `afregeling/` (`herafregeling_*.py`). Set v2 stemt het peilbeheer af op de netto LHM-reeks; zie `documentatie/herafregeling-netto-v2.md`. Zet je de afregeling aan, dan gebruikt het model de afgeregelde waarden; uit betekent de standaardwaarden uit de invoerwerkmap. Het argument `afregeling` in `scenario_regio.py` (`True`/`False`) wint van de schakelaar `afregeling_gebruiken` in blad Algemeen; `None` laat de werkmap beslissen.

In de oplevering staat `AFREGELING = True` en Deelregio17 als regio. Dit zijn instellingen voor een eerste run, geen vaste keuzes.

## Open punten (voor de klant)

1. Is 475 dagen de weerstand c of de responstijd tau (= bergingscoefficient x c)? De afregeling gebruikt nu 475 of 1500 dagen als weerstand.
2. Hoe definieert LHM "peilbeheer"? De afregeling stemt peilbeheer (zomer) en beregening (jaar) af op de LHM-vraag.
3. Moet de bergingscoefficient van zone 2 per bodemtype verschillen? Nu is hij 0,1 voor alle regio's.
4. De afregeling is bepaald op één droog jaar (2018); voor andere jaren is dit niet gevalideerd. Er is geen vergelijking met de LHM-verdamping (ETa).
5. Placeholders in de invoer: kwel en wegzijging per bodemtype, enkele open-waterparameters, en Kampereiland heeft geen meteo.
6. Deelregio13: LHM heeft geen beregening en geen peilbeheer, dus geen afregeling. Deelregio19: geen peilgebied.
7. Wat telt LHM precies als overschot in de netto reeks `vraag_peilbeheer`? De netto reeks van het model telt het watervlak en de peilaanvulling van het land mee, niet de afvoer van het land.

## Beheer en versiebeheer

- `CHECKSUMS.txt` is voor het controleren van de zip; bij overstap naar git kan het bestand weg.
- `.gitignore` en `.gitattributes` staan klaar (tussenbestanden uitgesloten, Excel als binair). Mocht de klant Git LFS gebruiken, dan zijn de `.xlsx`-bestanden in `invoer/` en `resultaten/` de kandidaten.
- Voorstel: leg deze stand vast als eerste commit met tag `v1.0`; nieuwe wijzigingen daarna op een aparte branch of als pull request.
