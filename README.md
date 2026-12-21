regionale-deltaverkenner
==============================

The Regionale Deltaverkenner is a simplified regional water balance model for the Netherlands, with web apps to
analyse its results.

- **Model** (`src/model`, `src/runs`, `src/afregeling`): two-reservoir soil water model per profile (land use x soil x
  management) and dekade, summed per deelregio, with open water buckets. Developed by Willem van Deursen; documentation
  (in Dutch) in [docs/waterbalans](docs/waterbalans/README.md).
- **Analysis** (`src/analyze`, `src/apps`): exporters, checks and interactive web apps for the model output. Developed by
  Joost Delsman; described below.

Copyright Stichting Deltares, BSD license (see `LICENSE` and `AUTHORS.md`).

Running the model
-----------------

    pip install -r requirements.txt
    python tests/test_referentie.py              # seconds; reproduces the reference figures of Deelregio17
    python tests/test_afregeling.py              # all regions with calibration (set v2; argument v1 for the old set)
    python src/model/scenario_regio.py           # one region (Deelregio17, with calibration): plots and Excel output

The input workbooks are in `data/3-input`. New output goes to `data/4-output/runs`; the apps only read the dated folders
`data/4-output/YYYYMMDD`, so move output to such a folder to view it. The calibration scripts also need the LHM demand
files in `data/1-external/LHM_resultaten`, which are not in git.

Calibration per region follows the switch `afregeling_gebruiken` in the input workbook (on), with the values from
`data/3-input/afregeling_v2_LHM2018_netto.xlsx` (set v2, since model version 1.5: level management calibrated on the net LHM
demand); pass `afregeling=True/False` to `draai_regio` to override the switch, or `afregeling_pad` for the old set
`afregeling_v1_LHM2018.xlsx`. It is always off in the multi-year runs and the base case (`src/runs`), in the calibration
scripts and in the sensitivity script.

Examples for Deelregio17: grassland on peat without sprinkling or level management (`src/runs/run_scenario_veengras.py`,
with set v1) and a run with chloride (`src/runs/run_zout_voorbeeld.py`; illustrative concentrations, not calibrated).

All tests: `python -m unittest discover -s tests` (tests without their data are skipped).

Sensitivity analysis: Deelregio 17
-----------------------------------

Build the offline viewer for the 10 December 2026 peil × capillary-rise sensitivity workbook:

    python src/apps/gevoeligheid_app/build_standalone.py

This requires `openpyxl` and writes `dist/gevoeligheid_deelregio17/gevoeligheid.html`. Open the
HTML file directly in a modern browser, or distribute it on its own. Supply `--input PATH` and
`--out PATH` to select the source workbook and output file.

The viewer compares the 24 uniform level-target grid cases and three mixed-management reference
cases, for the whole year or summer half-year, with a sensitivity matrix, response curves, per-dekade
comparison to R1 and a CSV download. Values are computed from the workbook's raw dekade output,
and checked against cached annual/summer totals when available. It checks the input's Region 17
scenario and key assumptions rather than applying these labels to a different analysis.

These are exploratory model results, not validated predictions. The level target is a fraction of
zone 2 storage, not a measured level; capillary and open-water parameters are assumptions; the
Staring coupling is off; and zone 2 starts full without spin-up. The separate irrigation-rule and
Staring comparisons described in the accompanying document are not cases in this workbook.

Water balance inspector
-----------------------

Interactive web app to inspect the regional water balance per profile (soil type × land use × management)
per dekade. It runs the model itself: choose a region, a weather year and calibration on or off, and the
server runs `draai_regio` for the baseline land use (a few seconds) and shows the result.

    python src/apps/waterbalance_app/serve.py

The server (`src/analyze/waterbalance_model.py`) reads the input workbooks in `data/3-input`: the
parameters and the 2018 weather and seepage series from `scenario_invoer_template.xlsx` (the default,
also for Kampereiland), the years 1970–2022 from `meteo.xlsx` (deelregio's only), the land use from
`LandgebruiksOppervlaktes_peil.xlsx` and the calibration from `afregeling_v2_LHM2018_netto.xlsx` (on by default,
as the switch in the template). Each run gets the closure and consistency checks of
`src/analyze/waterbalance.py`; the last runs are kept in memory.

The app can still show exported Excel output (`uitvoer_volledig_*` in the newest dated folder
`data/4-output/YYYYMMDD/`): `serve.py --excel [--export]`.

- **Inspect profile**: a conceptual two-zone soil diagram with arrow widths proportional to the fluxes
  (animate through the dekaden or show the whole year), the balance table per zone, storage, flux,
  evapotranspiration and ks charts, the closure residual per dekade, and a data table with a CSV download.
  It shows a single profile, or the area-weighted mean (mm) or sum (m³) of the filtered profiles.
  Units: mm, m³ or mm/d. mm/d divides by the length of the dekade (days 1–10, 11–20, 21–end of month,
  for the weather year) or of the period; storages stay in mm. Per dekade or cumulative from 1 January.
- **Closure check**: the Python checks, plus the annual balance and maximum residual per profile, recomputed in the browser.
- **Compare profiles**: annual totals of any flux across profiles.
- **Region & open water** (output with an `Open_water` sheet): balance of the whole region (all land profiles
  plus the open water buckets *peilbeheerd* and *niet peilbeheerd*), water from outside the region
  (aanvoer GW, extern, doorspoeling), the internal exchange land ↔ open water, and the balance per bucket.
  For a whole deelregio (`DeelregioN`) and weather year 2018 also the water demand compared with LHM (see *LHM reference* below).
  For the niet peilbeheerd bucket, *extern* is the supply it could not deliver; that water goes from outside
  the region directly to the land and is shown in brackets, outside the bucket balance.

Switch regions with the *Region* selector; `#<tab>/<region>` in the URL (e.g. `#region/Kampereiland`) opens a
tab of one region directly. Profiles with '+ peil' get `aanvoer_peil` (surface water topping zone 2 up to the
target level) as an input of zone 2. The `_m3` columns of newer Excel output are formulas without cached
values; the export recomputes them as mm × area / 1000.

Closure tests: `python -m unittest discover tests`.

**Distributing the app (offline, no Python or server needed):**

    python src/apps/waterbalance_app/build_standalone.py                      # all regions, 2018
    python src/apps/waterbalance_app/build_standalone.py Deelregio17 --jaar 1976 --afregeling 0

This runs the model for the regions and writes `dist/waterbalance_inspector/` (all regions: about 14 MB), which contains:
- `waterbalance_inspector.html`: the whole app, with the CSS, JavaScript and all runs built in (it cannot run the model itself)
- `start_waterbalance_inspector.bat`: opens the HTML file in the default browser
- `README.txt`

Copy that folder, or just the HTML file, to the users.

The inspector reads the *full* model output (`data/4-output/YYYYMMDD/uitvoer_volledig_*.xlsx`, with the long table
`Profiel_per_dekade` of storages and fluxes per profile, and `Open_water`).

Regional water balance and land use change
------------------------------------------

Interactive web app that runs the regional model for all deelregio's and investigates the effect of land use
change, including sprinkling and level management (*peil*), on the regional demand on surface water.

    python src/apps/regiobalans_app/serve.py

The server (`serve.py`, port 8766) runs the model through `src/analyze/regiobalans_model.py`: the selected region
first, the others in the background (about 2 s per region, cached). Meteo year (2018 from the template, or
1970-2022 from `meteo.xlsx`; Kampereiland only 2018) and calibration on/off are chosen in the app.
The map of the deelregio's is `ZW_deelregios.shp` from the DPZW project
(copied to `data/1-external/ZW_deelregios/`; the exporter falls back to `../dpzw/data/1-external/gis/`).

- **Land use change**: the baseline land use of the region per soil type (area, share sprinkled, share of that
  from groundwater, share with level management), a list of changes, and baseline vs scenario.
  A change moves a share of one land use to another, on one soil type or on all. The management of the moved area is
  - *like the target land use* (implicit): the current shares of sprinkling and level management of the target land
    use in the region (on that soil type, else region-wide; if it does not occur, the level management is kept
    without sprinkling);
  - *keep current*: the moved area keeps its management;
  - *set explicitly*: % sprinkled, % of that from groundwater, % with level management.

  With the same land use as source and target, a change only changes the management (e.g. stop sprinkling on half
  of the grass). The scenario is run next to the baseline: the effect on sprinkling from surface water, level
  management supply, open water deficit, the inlet from outside the region, sprinkling from groundwater, discharge
  and ETa (table, by land use, and per dekade). The scenario is also added to the other tabs (scenario selector).
- **Region**: map of the deelregio's coloured by a chosen quantity (click to select a region, or all regions),
  a conceptual figure of the regional balance (precipitation, ETa, kwel, wegzijging, irrigation from surface
  water and groundwater, water level management supply (*peil*) to the groundwater zone, discharge, open water,
  inlet from outside the region and discharge out of it), the balance table, and charts per dekade.
  The summary has no storages: the storage change of the soil column (root zone + groundwater zone)
  closes the balance, ΔS = P + irrigation (sw + gw) + peil + kwel − ETa − discharge − |wegzijging|
  (verified against the full output, `tests/test_regiobalans.py`).
  **Show full water balance** (on request) adds what the summary leaves out: the root zone (zone 1) and the
  groundwater zone (zone 2) separately, with percolation, capillary rise, overflow to the open water and the storages;
  the open water per bucket (peilbeheerd, niet peilbeheerd) with its storage; and the whole region (land + open
  water) with its exchange with outside the region, each with a closure check, plus charts per dekade. The server
  keeps it with each model run and sends it when asked (`POST api/full`); the offline build includes it.
- **Compare regions**: any term for all regions, plus a table of all terms (CSV download), and the demand of the
  model and of LHM side by side per deelregio (2018 only).
- **Profiles**: supply and discharge per profile (soil type × land use × management), grouped by land use and management.
- **Checks**: regional supply (opp + GW + peil) and discharge equal the sum over the profiles, areas, signs, ET bounds.

Open water comes from the model (`src/model/openwater.py`): a bucket with and one without level management per
region. The inlet from outside the region (`extern`) is what the land and the open water need beyond what the open
water can deliver.

Units mm (over the computed area), mm/d, m³ or m³/s (m³ divided by the seconds of the dekade or period;
the storage stays in m³); per dekade, cumulative or whole year, as in the inspector.
URL parameters: `?regio=17&unit=m3s&scenario=baseline` (unit mm, mmd, m3 or m3s), tab as `#change`, `#region`,
`#compare`, `#profiles`, `#checks`.

**Excel route:** `serve.py --excel [--export]` shows the *summary* Excel output instead
(`data/4-output/YYYYMMDD/uitvoer_<scenario>_<Deelregio>.xlsx`, exported by `src/analyze/regiobalans.py` to
`data/5-visualization/regiobalans/regiobalans.json`), without the land use change tab. That output has no open water
terms: `regiobalans.py` adds a PRELIMINARY ESTIMATE (`OW_FRACTION`, `OW_EVAP_SOURCE`, `OW_EVAP_FACTOR`: open water =
10% of the computed area, P = Prec, E = EPot (meteo) × 1.0, demand = max(0, E − P) per dekade), marked in the app
(⚠, *, dashed, CSV columns `*_PRELIM_ESTIMATE`).

Offline version: `python src/apps/regiobalans_app/build_standalone.py [--year 1976] [--no-afregeling]` runs the
model for all regions and writes `dist/regiobalans/` (`regiobalans.html` with all data built in, plus
`start_regiobalans.bat`); `--excel [--export]` builds from the Excel output. The offline version shows the baseline
balances only: land use change needs the server.

Sigarendoos water demand
------------------------

Interactive web app for the *sigarendoos* (back-of-the-envelope) estimate of the water demand per deelregio,
for the meteorological years 1976 and 2018 (`data/4-output/YYYYMMDD/sigarendoos<YEAR>.xlsx`).

    python src/apps/sigarendoos_app/serve.py --export

This exports the workbooks with `src/analyze/sigarendoos.py` to `data/5-visualization/sigarendoos/sigarendoos.json`
and opens the app. The workbook is a bucket without storage: per dekade, deficit = max(0, Kc × Epot + |wegzijging| − P − kwel)
with Kc = 1 (or 1.2), and demand = deficit × area for open water under level management (*peil*), land sprinkled from
groundwater and land sprinkled from surface water. The exporter re-computes every formula and checks the demand areas
against the area tables (`Open water opp`, `Gewas opp`).

- **Region**: demand by source per dekade (other year as a line), the bucket terms, cumulative deficit for both years and
  both Kc, meteo of both years, and a demand table next to the regional model and LHM (2018).
- **Compare regions**: any quantity for both years; table of all regions (CSV).
- **Model & LHM (2018)**: the sigarendoos 2018 demand next to the regional model (summary output, via `regiobalans.json`:
  export the region app first) and LHM 4.3.3, per category, plus a check that both use the same P, Epot, kwel and wegzijging.
- **Groundwater option**: a slider moves the soil water demand (sprinkling demand of the sprinkled land, or the deficit of
  all land) between surface water and groundwater, and shows the groundwater demand as a water column over the land area
  (V / A) and the groundwater level decline it would cause, Δh = V / (A × Sy), with the specific yield Sy as an input
  (default 0.15). A first-order upper bound: spread evenly over the region, no recharge, lateral inflow or seepage
  response. The trade-off chart shows how many m³ of surface water demand one cm of decline replaces (A × Sy × 0.01 m).
- **Areas & Kc**: area per management type and land use, the demand areas of the workbook vs the area tables, and the
  Kc table (`Kc_vector`, which the demand formulas do not use).
- **Checks**: all workbook checks.

Switches: year, Kc = 1 / 1.2, *Areas: workbook* (as in the demand sheets) or *Areas: area tables* (corrected), totals
or rates (mm/d, m³/s), whole year or summer half-year (dekade 10–27).
Findings in the delivery of 2026-12-08: the open water area of the peil demand differs from the area tables for
Deelregio 2–10 (e.g. Deelregio 2 uses 0 instead of 68.5 km², 3–9 all use 36.3 km², the value of Deelregio 21);
Kampereiland has no meteo in 1976; the dekade lengths of 1976 ignore the leap day.

Offline version: `python src/apps/sigarendoos_app/build_standalone.py --export` writes `dist/sigarendoos/`.

LHM reference
-------------

Both apps compare the model's demand on surface water with the water demand (*vraag*) of the LHM 4.3.3
validation run for 2018, per deelregio (`src/analyze/lhm.py`). Source:
`data/1-external/LHM_resultaten/Watertekort_uitgesplitst/VraagTekort_dec2018_reg<N>_m3s.csv` (project SharePoint,
Validatie_LHM433/Uitvoer), m³/s per dekade, converted to m³ with the calendar dekaden. LHM's supply (*levering*)
and shortage (*tekort*) are not used. There is no link between LHM and the model; LHM is only a reference.

| Category | Model | LHM |
|---|---|---|
| Sprinkling | aanvoer opp (sprinkling from groundwater is not a surface water demand in LHM) | `vraag_beregening` |
| Level management | aanvoer peil + open water: in the region app the preliminary estimate max(0, E − P); in the inspector the net loss of the open water max(0, E + wegz − P − kwel) | `vraag_peilbeheer` (net: negative with a surplus) |
| Flushing | doorspoeling (inspector; not in the summary output) | `vraag_doorspoeling` (Mozart + district model) |
| Total | sum | `vraag_Totaal` |

LHM covers the whole deelregio; in mm both are divided by the model's area. Sub-areas such as Kampereiland have no
LHM region. Re-export (`serve.py --export` or the exporters) after changing the LHM files.

Project Organization
--------------------

    .
    ├── AUTHORS.md
    ├── LICENSE
    ├── README.md
    ├── bin                 <- Your compiled model code can be stored here (not tracked by git)
    ├── config              <- Configuration files, e.g., for doxygen or for your model if needed
    ├── data                
    │   ├── 1-external      <- Data external to the project.
    │   ├── 2-interim       <- Intermediate data that has been altered.
    │   ├── 3-input         <- Model input; the workbooks (*.xlsx) are tracked by git.
    │   ├── 4-output        <- Data dump from the model.
    │   └── 5-visualization <- Post-processed data, ready for visualisation.
    ├── docs                <- Documentation; waterbalans/ describes the model (in Dutch)
    ├── gis                 <- GIS files, projects (not tracked by GIT)
    ├── notebooks           <- Jupyter notebooks
    ├── reports             <- For a manuscript source, e.g., LaTeX, Markdown, etc., or any project reports
    │   └── figures         <- Figures for the manuscript or reports
    ├── src                 <- Source code for this project
    │   ├── model           <- The water balance model; pad.py holds all paths.
    │   ├── runs            <- Multi-year runs 1970-2022 and the base case, from 3-input to 4-output.
    │   ├── afregeling      <- Calibration per deelregio on the LHM demand of 2018.
    │   ├── hulpscripts     <- Helper tools: Staring (parked), Excel interface, Dash app (on hold).
    │   ├── archief         <- Old or one-off model scripts, kept for reference.
    │   ├── analyze         <- Scripts to post-process model results, from 4-output to 5-visualization.
    │   └── apps            <- Web apps for the results, from 5-visualization.
    └── tests               <- Tests of the model and of the analysis

Sensitivity analysis: how the water balance shifts
--------------------------------------------------

Interactive web app for the peil × capillary-rise sensitivity analysis of all regions
(`data/4-output/YYYYMMDD/gevoeligheid_peil_capillair_<Regio>.xlsx`, loose or in `gevoeligheid_alle_regios.zip`,
plus the summary `overzicht_gevoeligheid_peil_capillair_alle_regios.xlsx`). Each workbook has 24 grid cases
(streefpeil_fractie 0.2–1.0 for all '+ peil' types × factor 1.0 / 1.2 / 1.5 on max_capillaire_opstijging) and the
region's own streefpeil values (0.6 / 0.8 / 0.8) × the same factors.

    python src/apps/gevoeligheid_balans_app/serve.py --export

This exports the workbooks with `src/analyze/gevoeligheid_balans.py` to
`data/5-visualization/gevoeligheid_balans/gevoeligheid_balans.json` and opens the app. The workbooks give the land and
open water fluxes per case and dekade but no kwel, wegzijging or storage of the land; the exporter adds the region's
kwel and wegzijging series and closes three balances per case and dekade (land, open water, region; storage change
closes each). Kwel per dekade = open water kwel / open water area; wegzijging likewise where all open water is under
level management, otherwise the input series from `regiobalans.json` (export the region app first). Both are checked
against the totals in the workbooks (Parameters H); the land storage of Deelregio17 (reference) is −14.3 Mm³, as in the
accompanying note. The open water's outflow to the land is the land's intake (opp + peil + doorspoeling): when the bucket
without level management is empty, part of it enters through *extern* without being booked as *onttrekking voor land*.

- **Balance change**: pick a reference and a case (or click the grid of all cases, coloured by the change of a chosen
  quantity), KPIs, a short explanation, where the change comes from and where it goes per balance, the water balance
  figure of the case with the change per flux, the balance table (CSV), the change per dekade and the cumulative storage.
- **Response to the parameters**: any quantity against streefpeil_fractie per capillary factor, and the balance shift per
  streefpeil_fractie and per capillary factor.
- **Compare regions**: the change per region, and a table of all regions (CSV).
- **Checks & method**: all checks (workbook caches, control sheet, seepage totals, areas, closure, open water storage
  bounds, summary workbook) and how the balances are made.

Units Mm³ or mm over the region's computed area (land + open water); whole year, summer or winter half-year.
URL: `?regio=17`, tab as `#change`, `#response`, `#compare`, `#checks`. Tests: `python -m unittest tests.test_gevoeligheid_balans`.
Zone 2 starts full without a spin-up, so the land loses storage in every case (up to ~185 mm in Deelregio1); this
affects absolute numbers more than the differences between cases.

Offline version: `python src/apps/gevoeligheid_balans_app/build_standalone.py --export` writes
`dist/gevoeligheid_balans/` (`gevoeligheid_balans.html` with all data built in, plus `start_gevoeligheid_balans.bat`).
