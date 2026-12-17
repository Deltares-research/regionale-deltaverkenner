# -*- coding: utf-8 -*-
"""Instellingen van de Dash-app. Alles is te overschrijven met omgevingsvariabelen,
zodat je niets in de code hoeft aan te passen.

  REGIO_MODEL_DIR   map met bodemprofielen.py, regiomodel.py, uitvoer_excel.py
                    (standaard: de map model/ naast hulpscripts/)
  REGIO_EXCEL       invoerwerkmap met Bodem, Gewas, Beheer, Algemeen, Kc_vector en de tijdreeksen
                    (standaard: data/3-input/scenario_invoer_template.xlsx)
  REGIO_LANDGEBRUIK werkmap met het blad Landgebruik (de baseline van alle regio's, zes beheervormen)
                    (standaard: data/3-input/LandgebruiksOppervlaktes_peil.xlsx)
  REGIO_CASES_DIR   map waar cases als JSON worden bewaard (standaard: dash_app/cases)
"""
import os
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("REGIO_MODEL_DIR", HIER.parent.parent / "model"))
INVOER_DIR = HIER.parents[2] / "data" / "3-input"
EXCEL_PAD = Path(os.environ.get("REGIO_EXCEL", INVOER_DIR / "scenario_invoer_template.xlsx"))
LANDGEBRUIK_PAD = Path(os.environ.get("REGIO_LANDGEBRUIK", INVOER_DIR / "LandgebruiksOppervlaktes_peil.xlsx"))
CASES_DIR = Path(os.environ.get("REGIO_CASES_DIR", HIER / "cases"))

if str(MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(MODEL_DIR))

# Eenheden zoals in de invoerwerkmap (zelfde waarden als in scenario_regio.py)
EENHEDEN = dict(
    eenheid_neerslag="mm/dag",
    eenheid_potverdamping="mm/dag",
    eenheid_kwel="mm/dekade",
    eenheid_wegzijging="mm/dekade",
)

# Regio -> meteokolom. Een koppeltabel ontbreekt nog (open punt 2 in de overdracht).
# Tot die er is: de kolom met de regionaam zelf (ook in Kwel/Wegzijging), anders een
# uitzondering hieronder, anders de eerste kolom.
METEO_UITZONDERING = {"Kampereiland": "Deelregio17"}

BASELINE = "baseline"
# Zes beheervormen: de drie basisvormen, elk zonder en met peilbeheer (zelfde namen als in blad Beheer
# en in de tabel Landgebruik).
BEHEERVORMEN = ["niet beheerd", "niet beheerd + peil", "beregend_opp", "beregend_opp + peil",
                "beregend_gw", "beregend_gw + peil"]
# Korte sleutels voor de kolommen in de change-tabel (base_<sleutel>, chg_<sleutel>, scen_<sleutel>)
BEHEER_SLEUTEL = ["nb", "nbp", "opp", "oppp", "gw", "gwp"]
TOLERANTIE_M2 = 0.5   # som van het change-blok mag hiervan afwijken (afrondingsruis)
