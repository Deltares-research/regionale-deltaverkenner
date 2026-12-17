# Dash-interface: ontwerp, besluiten en gebruik (bijgewerkt 29 november 2026)

Status: werkende versie (niveau 3, lokaal), sinds 29 november omgezet naar de nieuwe werkmap `LandgebruiksOppervlaktes_peil.xlsx` en zes beheervormen. Code: `claude/code/dash_app/` (app.py, config.py, data.py, cases.py, rekenen.py, patch_regiomodel.py). Vervolg op `overdracht-model-en-database-voor-dash.md`; de beheervormen staan beschreven in `peilbeheer-beheervormen-ontwerp.md`.

## Besluiten (Willem, 23 nov 2026)
- **Doelgroep:** niveau 3, de analist (zie `doelgroepen-en-gebruikersniveaus.md`). Niveau 1/2 (hendels, voorberekende baseline) zijn nog niet gebouwd.
- **Waar:** lokaal op de laptop, Python + Dash, leest de Excel-werkmappen direct.
- **Opslag cases:** één JSON-bestand per case in een map. Er wordt niets in een Excel-masterbestand geschreven; dat voorkomt het externe-link-probleem van openpyxl.

## Twee werkmappen (aangepast 29 nov 2026)
- `LandgebruiksOppervlaktes_peil.xlsx`: de baseline. De app leest alleen het blad `Landgebruik` (alle 22 regio's, scenario `baseline`, 510 rijen per regio: 5 bodemtypen × 17 landgebruiken × 6 beheervormen, vaste waarden). De bladen `Landgebruik_UI`, `Landgebruik_basecase` en `Landgebruik_scenario` zijn voor de Excel-werkwijze en worden door de app niet gebruikt.
- `scenario_invoer_template.xlsx`: modelparameters en tijdreeksen (Bodem, Gewas, Beheer met zes rijen, Algemeen, Kc_vector, Neerslag, Potverdamping, Kwel, Wegzijging). Het blad Landgebruik in de template wordt niet meer gelezen.
- Paden: omgevingsvariabelen `REGIO_LANDGEBRUIK` en `REGIO_EXCEL` (standaard in de modelmap), zie `config.py`.

## Opzet
- `data.py` leest de tabel `Landgebruik` (controleert dat alle beheervormen een van de zes bekende namen zijn) en de scenario-opties uit de invoerwerkmap, met cache op wijzigingstijd.
- `rekenen.py` (zonder Dash-afhankelijkheid): brede change-tabel per regio (bodemtype × landgebruik, **zes beheervormen**; kolommen `base_`, `chg_`, `scen_` plus `nb`, `nbp`, `opp`, `oppp`, `gw`, `gwp`), controles, omzetten naar de platte tabel, doorrekenen van baseline en case, kengetallen (nu ook aanvoer peilbeheer) en groepstabellen.
- `cases.py`: bewaren/laden/verwijderen. Een case bevat regio, meteo-/kwelkeuze, schrikkeljaar, opmerking en alleen de change-cellen ≠ 0 (`delta_m2`), plus de namen van de gebruikte werkmappen. Oude cases met de drie oorspronkelijke beheernamen blijven laden. Bij laden wordt de case op de huidige baseline gezet; verwijst hij naar een cel of scenario dat niet meer bestaat, dan volgt een melding.
- `app.py`: zijbalk (regio, case, meteo, knoppen) en twee tabbladen: Landgebruik (change-tabel met controles, 20 kolommen) en Resultaten.
- **Enige wijziging aan het model voor de app:** `draai_regio` heeft de optionele parameter `landgebruik_df`. Is die gezet, dan wordt blad `Landgebruik` niet uit Excel gelezen maar de meegegeven tabel gebruikt. Zonder de parameter werkt alles als voorheen. De nieuwste `regiomodel.py` bevat deze parameter al; `patch_regiomodel.py` is alleen nodig voor een oudere versie.

## Controles in de change-tabel (zelfde als de Excel-interface)
Per bodemtype: som van het change-blok = 0 (tolerantie 0,5 m²) en baseline + change ≥ 0 in elke cel. Zijn de controles niet OK, dan is "Draai" uitgeschakeld; bewaren mag wel (met waarschuwing).

## Uitvoer
Kengetallen per jaar (neerslag, EAct, afvoer, beregening uit oppervlaktewater en grondwater, aanvoer peilbeheer, chloride) voor baseline, case, verschil en verschil in %; grafieken per dekade (neerslag/verdamping, afvoer, aanvoer = beregening + peilbeheer); tabel per landgebruik, bodemtype of beheervorm; Excel-download van case en baseline met `schrijf_uitvoer_excel`.

## Getest
- 23 nov: 8 unit-tests en een doorloop in een echte browser, met een synthetische werkmap.
- 29 nov (zes beheervormen): met `LandgebruiksOppervlaktes_peil.xlsx` (22 regio's, 11.220 rijen) en een invoerwerkmap met zes Beheer-rijen: brede tabel gelijk aan de bron (som baseline gelijk aan de tabel), controles, verschuiving tussen beheervormen (Zand/Gras, niet beheerd + peil → beregend_opp + peil) geeft sluitende balansen voor baseline en case, case zonder change gelijk aan baseline (rtol 1e-9), bewaren en terugladen van een case. In de browser: tabel met 6 beheerkoppen per blok, regiowissel, bewerken van een change-cel (controle meldt som ≠ 0 en blokkeert "Draai"), draaien en kengetallen tonen. Doorrekenen duurt ca. 1 s per regio (baseline + case).
- Niet getest: de opmaak (`assets`/css van Willems lokale kopie), Excel-downloads en case laden/verwijderen in de browser na de omzetting.

## Open punten
1. Test met Willems actuele `scenario_invoer_template.xlsx` (de test gebruikte een kopie met zes Beheer-rijen).
2. Koppeltabel regio → meteo (nu vuistregel in `config.py`: regionaam = meteokolom, Kampereiland → Deelregio17).
3. Kwel/wegzijging per bodemtype of profiel (nu één scenario voor de regio).
4. Resultaten staan alleen in het geheugen (laatste 6 runs); persistente opslag is niet gebouwd.
5. Niveau 1/2: hendels en voorberekende baseline; extra profieltype; Region-/Boezem-aggregatie.
6. De totale oppervlakken in de nieuwe csv's zijn gemiddeld 2,5% lager dan in de oude (Deelregio13 −50%, Deelregio17 −11%); de baseline van de app volgt de nieuwe csv's.
7. Peilbeheer heeft nog geen effect op de verdamping (capillaire opstijging gelijk aan die zonder peil).
