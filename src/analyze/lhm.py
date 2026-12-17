"""Read the water demand (vraag) of the LHM 4.3.3 validation run per deelregio, as a reference for the model.

Source: ``data/1-external/LHM_resultaten/Watertekort_uitgesplitst/VraagTekort_dec2018_reg<N>_m3s.csv``
(copied from the project SharePoint, Validatie_LHM433/Uitvoer). One file per deelregio 1-21 (the same
numbering as the ZW_deelregios and the model's ``DeelregioN``), 36 rows = dekaden of 2018, in m3/s.

Only the demand is used; the supply (levering) and shortage (tekort) columns are ignored. Demand terms:

* ``vraag_beregening``: sprinkling from surface water (Mozart ``demand_agric``). Sprinkling from groundwater
  is not a surface water demand in LHM, so it compares with the model's ``aanvoer opp`` only.
* ``vraag_peilbeheer``: level management of the surface water. A net term: negative in dekaden with a
  surplus (it then lowers ``vraag_Totaal``).
* ``vraag_doorspoeling``: flushing, the sum of the Mozart (``_mz``) and district model (``_dm``) parts.
* ``vraag_Totaal`` = doorspoeling + peilbeheer + beregening.

m3/s are converted to m3 per dekade with the calendar dekaden (10, 10 and the rest of the month). This
reproduces the yearly file ``VraagTekort_jaar2018_m3jaar.csv`` exactly for sprinkling and the Mozart flushing;
the district model terms in the yearly file differ from the dekade sums by 1-3 % (different time base).
"""

from __future__ import annotations

import calendar
import re
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
LHM_DIR = REPO / "data" / "1-external" / "LHM_resultaten" / "Watertekort_uitgesplitst"
YEAR = 2018
N_DEKADE = 36
SOURCE = "LHM 4.3.3 validation run 2018 (Watertekort_uitgesplitst, VraagTekort_dec2018_reg<N>_m3s.csv)"

# key -> column prefix in the LHM file (the region number is appended)
VRAAG = {
    "beregening": "vraag_beregening",
    "peilbeheer": "vraag_peilbeheer",
    "doorspoeling": "vraag_doorspoeling",
    "doorspoeling_mz": "vraag_doorspoeling_mz",
    "doorspoeling_dm": "vraag_doorspoeling_dm",
    "totaal": "vraag_Totaal",
}


def dekade_seconds(year: int = YEAR) -> np.ndarray:
    """Seconds per dekade: days 1-10, 11-20 and 21 to the end of each month."""
    days = []
    for m in range(1, 13):
        days += [10, 10, calendar.monthrange(year, m)[1] - 20]
    return np.array(days, float) * 86400


def region_number(name: str) -> int | None:
    """17 for 'Deelregio17'; None for other names (sub-areas such as 'Kampereiland' have no LHM region)."""
    m = re.fullmatch(r"\s*Deelregio\s*(\d+)\s*", str(name))
    return int(m.group(1)) if m else None


def lhm_file(region: int, folder: Path = LHM_DIR) -> Path:
    return folder / f"VraagTekort_dec{YEAR}_reg{region}_m3s.csv"


def read_vraag(region: int | None, folder: Path = LHM_DIR, year: int = YEAR) -> dict[str, np.ndarray] | None:
    """LHM demand per dekade in m3 for one deelregio, or None if there is no file for it."""
    if region is None:
        return None
    path = lhm_file(region, folder)
    if not path.exists():
        return None
    df = pd.read_csv(path, index_col=0)
    if len(df) != N_DEKADE:
        raise ValueError(f"{path.name}: {len(df)} rows, expected {N_DEKADE} dekaden")
    s = dekade_seconds(year)
    return {k: df[f"{c}{region}"].to_numpy(float) * s for k, c in VRAAG.items()}


def info(folder: Path = LHM_DIR) -> dict:
    """Description of the reference for the app payloads."""
    return {
        "source": SOURCE,
        "folder": str(folder.relative_to(REPO)).replace("\\", "/") if folder.is_relative_to(REPO) else str(folder),
        "year": YEAR,
        "note": "LHM demand (vraag) per deelregio; supply and shortage are not used. Level management "
                "(peilbeheer) is net: negative in dekaden with a surplus. LHM covers the whole deelregio, "
                "including the area the regional model excludes.",
    }
