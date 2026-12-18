"""Run the regional water balance model directly and give its result in the form of the full output.

The water balance inspector used to read the Excel output of the model (``uitvoer_volledig_*.xlsx``). This
module runs the model itself (``src/model/regiomodel.draai_regio``) and builds the same long table, open water
table and metadata, so ``waterbalance.run_checks`` and ``waterbalance.to_json_payload`` work unchanged.

Inputs (``data/3-input``):
    scenario_invoer_template.xlsx         parameters and the 2018 weather and seepage series (also Kampereiland)
    LandgebruiksOppervlaktes_peil.xlsx    land use areas, sheet Landgebruik (scenario 'baseline', all regions)
    meteo.xlsx                            weather and seepage 1970-2022 per deelregio (not Kampereiland)
    afregeling_v1_LHM2018.xlsx            calibration per region (used when calibration is on)

The weather and seepage series of a region are its own columns (named after the region). ``jaar=None``
uses the 2018 series of the template; a year uses meteo.xlsx. Calibration follows the switch in the
template unless ``afregeling`` is given.

    python src/analyze/waterbalance_model.py Deelregio17 [--jaar 1976] [--afregeling 0|1] [--out folder]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from functools import lru_cache
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waterbalance  # noqa: E402

REPO = waterbalance.REPO
MODEL_DIR = REPO / "src" / "model"
INPUT_DIR = REPO / "data" / "3-input"
EXCEL = INPUT_DIR / "scenario_invoer_template.xlsx"
LANDGEBRUIK = INPUT_DIR / "LandgebruiksOppervlaktes_peil.xlsx"
METEO = INPUT_DIR / "meteo.xlsx"
SCENARIO = "baseline"
TEMPLATE_YEAR = 2018  # the weather series in the template are 2018

sys.path.insert(0, str(MODEL_DIR))
import regiomodel  # noqa: E402
import uitvoer_volledig  # noqa: E402

# results column of a profile -> column name of the full output (as in sheet Profiel_per_dekade)
COLUMNS = {b: k for b, k, *_ in uitvoer_volledig.VOORRADEN + uitvoer_volledig.FLUXEN + uitvoer_volledig.OVERIG}


@lru_cache(maxsize=1)
def land_use() -> pd.DataFrame:
    lg = pd.read_excel(LANDGEBRUIK, sheet_name=regiomodel.BLADEN_LANDGEBRUIK)
    return lg[lg["scenario"] == SCENARIO]


@lru_cache(maxsize=1)
def options() -> dict:
    """Regions, weather years and defaults for the app."""
    regions = sorted(land_use()["regio"].unique(), key=lambda r: (not r.startswith("Deelregio"), len(r), r))
    in_template = set(regiomodel.beschikbare_scenarios(str(EXCEL), "Neerslag"))
    in_meteo = set(regiomodel.beschikbare_scenarios(str(METEO), "Neerslag")) if METEO.exists() else set()
    years = sorted(int(j) for j in regiomodel._lees_meerjarig(str(METEO), "Neerslag")["jaar"].unique()) if in_meteo else []
    alg = pd.read_excel(EXCEL, sheet_name="Algemeen").set_index("parameter")["waarde"]
    return {
        "regions": [{"region": r, "template": r in in_template, "years": r in in_meteo} for r in regions],
        "years": years,
        "template_year": TEMPLATE_YEAR,
        "afregeling": float(alg.get("afregeling_gebruiken", 0) or 0) == 1,
    }


def run(regio: str, jaar: int | None = None, afregeling: bool | None = None,
        landgebruik_df: pd.DataFrame | None = None, scenario: str = SCENARIO):
    """Run the model for one region; returns the RegioUitvoer of draai_regio. ``landgebruik_df`` (columns
    of sheet Landgebruik) replaces the baseline land use, for a land use scenario named ``scenario``."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return regiomodel.draai_regio(
            str(EXCEL), scenario, regio, regio, regio, regio, regio,
            landgebruik_df=land_use() if landgebruik_df is None else landgebruik_df, afregeling=afregeling,
            tijdreeks_pad=str(METEO) if jaar is not None else None, jaar=jaar)


def model_frame(uitvoer) -> tuple[pd.DataFrame, dict, pd.DataFrame | None, dict]:
    """The long table, metadata, open water table and critical fraction per profile of a model run, with the
    column names of the full Excel output (see ``waterbalance.read_output``)."""
    df = uitvoer_volledig._lang_tabel(uitvoer).rename(columns=COLUMNS)
    for c in waterbalance.FLUXES + waterbalance.STATES:
        df[f"{c}_m3"] = df[f"{c}_mm"] * df.oppervlak_m2 / 1000
    k = uitvoer.keuzes or {}
    meta = {
        "Landgebruiksscenario": k.get("landgebruik_scenario"), "Regio": k.get("regio"),
        "Neerslag-scenario": k.get("neerslag"), "Potentiele verdamping-scenario": k.get("potverdamping"),
        "Kwel-scenario": k.get("kwel"), "Wegzijging-scenario": k.get("wegzijging"),
        "Afregeling per regio": uitvoer_volledig._afregeling_tekst(k),
    }
    crit = {}
    for pid, p in uitvoer.profielobjecten.items():
        crit["|".join(pid.split("|")[2:])] = p.kritische_grens1 / p.smax1 if p.smax1 else float("nan")
    ow = uitvoer.openwater
    if ow is not None:   # same order as waterbalance.read_open_water
        ow = ow.sort_values(["klasse", "dekade"]).reset_index(drop=True)
    return df.sort_values(["profiel", "dekade"]).reset_index(drop=True), meta, ow, crit


def payload(regio: str, jaar: int | None = None, afregeling: bool | None = None) -> dict:
    """Run the model and return the JSON payload of the inspector app."""
    uitvoer = run(regio, jaar, afregeling)
    df, meta, ow, crit = model_frame(uitvoer)
    year = TEMPLATE_YEAR if jaar is None else int(jaar)
    afr = bool((uitvoer.keuzes or {}).get("afregeling", {}).get("aan"))
    label = f"model run {year}{'' if jaar is not None else ' (template)'}, calibration {'on' if afr else 'off'}"
    out = waterbalance.to_json_payload(df, meta, label, ow, year=year, crit=crit)
    out["model"] = {"region": regio, "year": year, "template": jaar is None, "afregeling": afr}
    return out


def export(regions: list[str], out_dir: Path, jaar: int | None = None, afregeling: bool | None = None) -> list:
    """Run the model for each region and write the JSON files plus index.json (as waterbalance.export)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    index, checks = [], []
    for r in regions:
        p = payload(r, jaar, afregeling)
        name = f"model_{SCENARIO}_{r}_{p['year']}.json"
        (out_dir / name).write_text(json.dumps(p, separators=(",", ":")), encoding="utf-8")
        failed = [c for c in p["checks"] if not c["ok"]]
        index.append({"file": name, "label": f"{r} ({SCENARIO}, {p['year']})", "region": r, "scenario": SCENARIO,
                      "folder": "", "n_profiles": len(p["profiles"]), "open_water": p["open_water"] is not None,
                      "lhm": p["lhm"] is not None, "checks_ok": not failed})
        print(f"{r}: {len(p['profiles'])} profiles, {'all checks passed' if not failed else f'{len(failed)} check(s) FAILED'}")
        checks += [waterbalance.CheckResult(**c) for c in p["checks"]]
    (out_dir / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    return checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("regio", nargs="*", help="regions (default: all)")
    ap.add_argument("--jaar", type=int, help="weather year from meteo.xlsx (default: the 2018 series of the template)")
    ap.add_argument("--afregeling", type=int, choices=(0, 1), help="calibration off/on (default: the template switch)")
    ap.add_argument("--out", type=Path, default=waterbalance.DEFAULT_OUT_DIR)
    a = ap.parse_args(argv)
    regions = a.regio or [o["region"] for o in options()["regions"] if (o["years"] if a.jaar else o["template"])]
    checks = export(regions, a.out, a.jaar, None if a.afregeling is None else bool(a.afregeling))
    n_fail = sum(not c.ok for c in checks)
    print(f"\n{'All checks passed.' if n_fail == 0 else f'{n_fail} check(s) FAILED.'}  -> {a.out}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
