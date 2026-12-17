# -*- coding: utf-8 -*-
"""Paden van het project, relatief aan de projectmap (de map boven model/).

Gebruik in een script (bovenaan):
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))   # (diepte aanpassen)
    from pad import *          # ROOT, INVOER, LHM, WERK, RESULTATEN

Effecten bij het importeren:
  - model/, runs/, afregeling/ en afregeling/deelregio17/ komen in sys.path (scripts kunnen elkaar importeren);
  - de werkmap wordt ROOT/werk (tussenbestanden zoals .pkl en logs);
  - ROOT/resultaten wordt aangemaakt als die ontbreekt.
Het script model/scenario_regio.py (Spyder) gebruikt dit bestand niet; het zet zijn eigen werkmap.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVOER = ROOT / "invoer"
LHM = INVOER / "lhm"            # LHM-vraag 2018 (VraagTekort_*.csv)
WERK = ROOT / "werk"            # tussenbestanden (.pkl, .log)
RESULTATEN = ROOT / "resultaten"

for _d in (WERK, RESULTATEN):
    _d.mkdir(exist_ok=True)
for _sub in ("model", "runs", "afregeling", "afregeling/deelregio17"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.chdir(WERK)
