regionale-deltaverkenner
==============================

A short description of your project

Water balance inspector
-----------------------

Interactive web app to inspect the regional water balance model output
(`data/4-output/uitvoer_*.xlsx`) per profile (soil type × land use × management) per dekade.

    python src/5-visualize/waterbalance_app/serve.py --export

This exports the Excel output to JSON (`data/5-visualization/waterbalance/`) with
`src/4-analyze/waterbalance.py`, runs the closure and consistency checks, and opens the app in the browser.

- **Inspect profile**: a conceptual two-zone soil diagram with arrow widths proportional to the fluxes
  (animate through the dekaden or show the whole year), the balance table per zone, storage, flux,
  evapotranspiration and ks charts, the closure residual per dekade, and a data table with a CSV download.
  It shows a single profile, or the area-weighted mean (mm) or sum (m³) of the filtered profiles.
  Units: mm, m³ or mm/d. mm/d divides by the length of the dekade (days 1–10, 11–20, 21–end of month,
  for the model year 2018) or of the period; storages stay in mm. Per dekade or cumulative from 1 January.
- **Closure check**: the Python checks, plus the annual balance and maximum residual per profile, recomputed in the browser.
- **Compare profiles**: annual totals of any flux across profiles.

Closure tests: `python -m unittest discover tests`.

**Distributing the app (offline, no Python or server needed):**

    python src/5-visualize/waterbalance_app/build_standalone.py --export

This writes `dist/waterbalance_inspector/`, which contains:
- `waterbalance_inspector.html`: the whole app, with the CSS, JavaScript and all datasets built in
- `start_waterbalance_inspector.bat`: opens the HTML file in the default browser
- `README.txt`

Copy that folder, or just the HTML file, to the users.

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
    │   ├── 3-input         <- The processed data sets, ready for modeling.
    │   ├── 4-output        <- Data dump from the model.
    │   └── 5-visualization <- Post-processed data, ready for visualisation.
    ├── docs                <- Documentation, e.g., doxygen or scientific papers (not tracked by git)
    ├── gis                 <- GIS files, projects (not tracked by GIT)
    ├── notebooks           <- Jupyter notebooks
    ├── reports             <- For a manuscript source, e.g., LaTeX, Markdown, etc., or any project reports
    │   └── figures         <- Figures for the manuscript or reports
    └── src                 <- Source code for this project
        ├── 0-setup         <- Install necessary software, dependencies, pull other git projects, etc.
        ├── 1-prepare       <- Scripts and programs to process data, from 1-external to 2-interim.
        ├── 2-build         <- Scripts to create model specific inputm from 2-interim to 3-input. 
        ├── 3-model         <- Scripts to run model and convert or compress model results, from 3-input to 4-output.
        ├── 4-analyze       <- Scripts to post-process model results, from 4-output to 5-visualization.
        └── 5-visualize     <- Scripts for visualisation of your results, from 5-visualization to ./report/figures.