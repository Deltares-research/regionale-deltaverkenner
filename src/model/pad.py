# -*- coding: utf-8 -*-
"""Paden van het project, relatief aan de projectmap (de map boven src/).

Gebruik in een script (bovenaan):
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))   # (diepte aanpassen)
    from pad import *          # ROOT, INVOER, LHM, WERK, RESULTATEN

Effecten bij het importeren:
  - src/model, src/runs, src/afregeling en src/afregeling/deelregio17 komen in sys.path (scripts kunnen elkaar importeren);
  - de werkmap wordt ROOT/data/2-interim (tussenbestanden zoals .pkl en logs);
  - ROOT/data/4-output/runs (RESULTATEN) wordt aangemaakt als die ontbreekt. Nieuwe uitvoer komt daar; de apps lezen
    alleen de mappen data/4-output/JJJJMMDD, dus verplaats uitvoer naar zo'n map om haar in de apps te tonen.
Het script model/scenario_regio.py (Spyder) gebruikt dit bestand niet; het zet zijn eigen werkmap.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
INVOER = ROOT / "data" / "3-input"
LHM = ROOT / "data" / "1-external" / "LHM_resultaten" / "Watertekort_uitgesplitst"   # LHM-vraag 2018 (VraagTekort_*.csv)
WERK = ROOT / "data" / "2-interim"   # tussenbestanden (.pkl, .log)
RESULTATEN = ROOT / "data" / "4-output" / "runs"

for _d in (WERK, RESULTATEN):
    _d.mkdir(parents=True, exist_ok=True)
for _sub in ("model", "runs", "afregeling", "afregeling/deelregio17"):
    _p = str(SRC / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.chdir(WERK)
