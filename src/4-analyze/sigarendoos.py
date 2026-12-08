"""Read the 'sigarendoos' (back-of-the-envelope) water demand workbooks and export them for the sigarendoos app.

A sigarendoos workbook (``sigarendoos<YEAR>.xlsx``, read from the newest dated folder ``data/4-output/YYYYMMDD``
that contains such files) estimates the water demand per deelregio and dekade for one meteorological year
from a bucket without storage:

    In      = P x days + kwel                         (Influxes tot, mm/dekade)
    Out     = Epot x days + |wegzijging|              (Pot Outfluxes tot, Kc = 1)
    Out_1.2 = 1.2 x Epot x days + |wegzijging|        (Pot Outfluxes tot Kc=1.2)
    Tekort  = max(0, Out - In)                        (Tekort / Tekort Kc=1.2, mm/dekade)
    Vraag   = Tekort x area / 1000                    (Watervraag Peilbeheer / GW / Opp, m3/dekade, Kc = 1)

with P and Epot in mm/d (dekade means), kwel and wegzijging in mm/dekade (wegzijging negative). The areas of the
three demand sheets are the open water under level management (``niet beheerd + peil``), the land sprinkled from
groundwater (``beregend_gw`` + ``beregend_gw + peil``) and from surface water (``beregend_opp`` + ``.. + peil``);
the sheets ``Open water opp`` and ``Gewas opp`` hold those areas as pivot tables. The sheet ``Kc_vector`` (Kc per
land use per dekade) is not used by the demand formulas, which take Kc = 1 or 1.2 for every land use.

The export re-computes every formula and checks the demand areas against the pivot tables. As a reference it adds,
for the same deelregio's, the demand of the regional model (summary output, via ``regiobalans.json``) and of LHM
4.3.3 (``lhm.py``), both for 2018.

Run as a script to export JSON for the app (``data/5-visualization/sigarendoos/sigarendoos.json``):

    python src/4-analyze/sigarendoos.py [xlsx ...] [--out DIR]
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lhm  # noqa: E402
import model_output  # noqa: E402

REPO = model_output.REPO
DEFAULT_INPUT_DIR = model_output.OUTPUT_ROOT
DEFAULT_OUT_DIR = REPO / "data" / "5-visualization" / "sigarendoos"
OUT_NAME = "sigarendoos.json"
REGIOBALANS_JSON = REPO / "data" / "5-visualization" / "regiobalans" / "regiobalans.json"
N_DEKADE = 36
SUMMER = (10, 27)  # 'zomerhalfjaar' in the workbooks: dekade 10-27 (April - September)
TOL = 1e-6

# per-region series sheets: key -> (sheet, unit of the sheet values)
SERIES_SHEETS = {
    "prec": ("Neerslag", "mm/d"),
    "epot": ("Potverdamping", "mm/d"),
    "kwel": ("Kwel", "mm"),
    "wegz": ("Wegzijging", "mm"),
    "in": ("Influxes tot", "mm"),
    "out": ("Pot Outfluxes tot", "mm"),
    "out12": ("Pot Outfluxes tot Kc=1.2", "mm"),
    "tekort": ("Tekort", "mm"),
    "tekort12": ("Tekort Kc=1.2", "mm"),
}
# demand sheets: key -> (sheet, beheer types of the pivot tables whose area it uses)
DEMAND_SHEETS = {
    "peil": ("Watervraag Peilbeheer", ["niet beheerd + peil"]),
    "gw": ("Watervraag GW", ["beregend_gw", "beregend_gw + peil"]),
    "opp": ("Watervraag Opp", ["beregend_opp", "beregend_opp + peil"]),
}
BEHEER = ["beregend_gw", "beregend_gw + peil", "beregend_opp", "beregend_opp + peil", "niet beheerd", "niet beheerd + peil"]


def is_sigarendoos_file(path: Path) -> bool:
    return path.suffix == ".xlsx" and path.name.lower().startswith("sigarendoos") and not path.name.startswith("~$")


def default_inputs() -> list[Path]:
    """Sigarendoos workbooks of the newest dated folder in data/4-output that has any."""
    return model_output.latest_files(is_sigarendoos_file, DEFAULT_INPUT_DIR)


def file_year(path: Path) -> int:
    m = re.search(r"(\d{4})", path.stem)
    if not m:
        raise ValueError(f"{path.name}: no year in the file name")
    return int(m.group(1))


def region_number(name: str) -> int | None:
    m = re.fullmatch(r"\s*Deelregio\s*(\d+)\s*", str(name))
    return int(m.group(1)) if m else None


def calendar_days(year: int) -> np.ndarray:
    days = []
    for m in range(1, 13):
        days += [10, 10, calendar.monthrange(year, m)[1] - 20]
    return np.array(days, float)


def _num(x) -> float:
    v = pd.to_numeric(x, errors="coerce")
    return float(v) if pd.notna(v) else np.nan


def region_table(df: pd.DataFrame) -> tuple[dict[str, np.ndarray], dict[str, dict[str, float]]]:
    """A 'dekade x region' sheet: header row 0, description row 1, dekaden 1-36, then optional summary rows.

    Returns the 36 values per region (the 'Average' column and empty headers skipped) and the summary
    rows (label in column 0, e.g. 'Sum', 'Jaartotaal (mm/jaar)') per region.
    """
    head = df.iloc[0]
    cols = {j: str(head.iloc[j]).strip() for j in range(1, df.shape[1])
            if isinstance(head.iloc[j], str) and head.iloc[j].strip() and head.iloc[j].strip() != "Average"}
    dek = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    rows = [i for i in range(2, len(df)) if dek.iloc[i] in range(1, N_DEKADE + 1)]
    if [int(dek.iloc[i]) for i in rows] != list(range(1, N_DEKADE + 1)):
        raise ValueError("dekaden 1-36 not found in order")
    values = {name: np.array([_num(df.iat[i, j]) for i in rows], float) for j, name in cols.items()}
    extra = {}
    for i in range(rows[-1] + 1, len(df)):
        lbl = df.iat[i, 0]
        if isinstance(lbl, str):
            extra[lbl.strip()] = {name: _num(df.iat[i, j]) for j, name in cols.items()}
    return values, extra


def demand_table(df: pd.DataFrame) -> tuple[dict[str, np.ndarray], dict[str, float], dict[str, dict[str, float]]]:
    """A 'Watervraag' sheet: like region_table, with the area (m2) in row 1."""
    values, extra = region_table(df)
    head = df.iloc[0]
    area = {str(head.iloc[j]).strip(): _num(df.iat[1, j]) for j in range(1, df.shape[1])
            if isinstance(head.iloc[j], str) and str(head.iloc[j]).strip() in values}
    return values, area, extra


def beheer_pivot(df: pd.DataFrame, r0: int, c0: int, regions: list[str]) -> dict[str, dict[str, float]]:
    """Area per region and beheer type from a pivot block whose header row ('beregend_gw', ...) is at (r0, c0 + 1)."""
    hdr = [str(df.iat[r0, c0 + 1 + k]).strip() for k in range(len(BEHEER))]
    if hdr != BEHEER:
        raise ValueError(f"unexpected pivot header {hdr}")
    out = {}
    for i in range(r0 + 1, len(df)):
        name = df.iat[i, c0]
        if isinstance(name, str) and name.strip() in regions:
            out[name.strip()] = {b: _num(df.iat[i, c0 + 1 + k]) for k, b in enumerate(BEHEER)}
    return out


def crop_pivot(df: pd.DataFrame, regions: list[str]) -> dict[str, dict[str, dict[str, float]]]:
    """'Gewas opp' left pivot: region rows, each followed by its land use rows. -> region -> land use -> beheer -> m2."""
    hdr = [str(df.iat[1, 1 + k]).strip() for k in range(len(BEHEER))]
    if hdr != BEHEER:
        raise ValueError(f"unexpected 'Gewas opp' header {hdr}")
    out, cur = {}, None
    for i in range(2, len(df)):
        name = df.iat[i, 0]
        if not isinstance(name, str):
            continue
        name = name.strip()
        if name in regions:
            cur = out.setdefault(name, {})
        elif name == "Grand Total":
            cur = None
        elif cur is not None:
            cur[name] = {b: _num(df.iat[i, 1 + k]) for k, b in enumerate(BEHEER)}
    return out


def find_cell(df: pd.DataFrame, text: str) -> tuple[int, int]:
    for i in range(len(df)):
        for j in range(df.shape[1]):
            if isinstance(df.iat[i, j], str) and df.iat[i, j].strip() == text:
                return i, j
    raise ValueError(f"'{text}' not found")


def read_workbook(path: Path) -> dict:
    """Read one sigarendoos workbook into arrays per region (mm/dekade, m3/dekade, m2)."""
    xls = pd.read_excel(path, sheet_name=None, header=None)
    year = file_year(path)
    dl = xls["decade lengte"]
    days = np.array([_num(dl.iat[i, 1]) for i in range(2, 2 + N_DEKADE)], float)

    raw, extra = {}, {}
    for key, (sheet, _) in SERIES_SHEETS.items():
        raw[key], extra[key] = region_table(xls[sheet])
    regions = list(raw["tekort"])
    demand, d_area, d_extra = {}, {}, {}
    for key, (sheet, _) in DEMAND_SHEETS.items():
        demand[key], d_area[key], d_extra[key] = demand_table(xls[sheet])

    ow = xls["Open water opp"]
    r0, c0 = find_cell(ow, "beregend_gw")
    area_ow = beheer_pivot(ow, r0, c0 - 1, regions)
    gw = xls["Gewas opp"]
    # the right-hand summary block of 'Gewas opp' (beheer per region, all land uses)
    hits = [(i, j) for i in range(len(gw)) for j in range(1, gw.shape[1])
            if isinstance(gw.iat[i, j], str) and gw.iat[i, j].strip() == "beregend_gw"]
    r1, c1 = next((i, j) for i, j in hits if j > 1)
    area_land = beheer_pivot(gw, r1, c1 - 1, regions)
    crops = crop_pivot(gw, regions)

    kc = xls["Kc_vector"]
    kc_cols = [j for j in range(1, kc.shape[1]) if isinstance(kc.iat[0, j], str) and kc.iat[0, j].strip() != "Legenda"]
    kc_tab = {
        "landgebruik": [kc.iat[0, j].strip() for j in kc_cols],
        "codes": [str(kc.iat[1, j]).strip() for j in kc_cols],
        "values": [[_num(kc.iat[2 + d, j]) for d in range(N_DEKADE)] for j in kc_cols],
    }

    # series in mm/dekade (P and Epot are given in mm/d)
    reg = {}
    for name in regions:
        s = {k: raw[k][name] * (days if SERIES_SHEETS[k][1] == "mm/d" else 1.0) for k in SERIES_SHEETS}
        reg[name] = {
            "series": s,
            "demand_m3": {k: demand[k][name] for k in DEMAND_SHEETS},
            "area_sheet": {k: d_area[k][name] for k in DEMAND_SHEETS},
            "area_ow": area_ow.get(name, {}),
            "area_land": area_land.get(name, {}),
            "crops": crops.get(name, {}),
            "sum_rows": {"tekort": extra["tekort"].get(name), **{f"demand_{k}": {lbl: v.get(name) for lbl, v in d_extra[k].items()} for k in DEMAND_SHEETS}},
            "meteo": bool(np.nansum(np.abs(raw["prec"][name])) + np.nansum(np.abs(raw["epot"][name])) > 0),
        }
    return {"source": path.name, "folder": path.parent.name, "year": year, "days": days, "regions": reg, "kc": kc_tab,
            "descriptions": {k: str(xls[sheet].iat[1, 0]) for k, (sheet, _) in SERIES_SHEETS.items()}}


def pivot_area(r: dict, key: str) -> float:
    """Area (m2) of a demand category from the pivot tables."""
    src = r["area_ow"] if key == "peil" else r["area_land"]
    return float(sum(np.nan_to_num(src.get(b, np.nan)) for b in DEMAND_SHEETS[key][1]))


@dataclass
class CheckResult:
    regio: str
    name: str
    ok: bool
    detail: str
    severity: str = "error"  # error | warning | info


def run_checks(wb: dict) -> list[CheckResult]:
    """Re-compute the workbook formulas and compare the areas with the pivot tables."""
    out = []
    days, year = wb["days"], wb["year"]
    cal = calendar_days(year)
    dd = cal - days
    out.append(CheckResult("all", "dekade lengths = calendar of the year", bool(np.all(dd == 0)),
                           "equal" if np.all(dd == 0) else
                           "; ".join(f"dekade {i + 1}: {days[i]:g} d, calendar {cal[i]:g} d" for i in np.flatnonzero(dd)),
                           "warning"))
    for name, r in wb["regions"].items():
        s, d = r["series"], r["demand_m3"]

        def add(check, err, tol=TOL, fmt="max |diff| {:.3g}", severity="error"):
            out.append(CheckResult(name, check, bool(err <= tol), fmt.format(err), severity))

        if not r["meteo"]:
            out.append(CheckResult(name, "meteo present (P, Epot)", False, "P and Epot empty: demand is zero", "error"))
            continue
        absmax = lambda a: float(np.nanmax(np.abs(a))) if np.isfinite(a).any() else 0.0  # noqa: E731
        add("Influxes = P x days + kwel", absmax(s["in"] - (s["prec"] + s["kwel"])))
        add("Outfluxes = Epot x days + |wegz| (Kc = 1)", absmax(s["out"] - (s["epot"] - s["wegz"])))
        add("Outfluxes Kc=1.2 = 1.2 Epot x days + |wegz|", absmax(s["out12"] - (1.2 * s["epot"] - s["wegz"])))
        add("Tekort = max(0, Out - In)", absmax(s["tekort"] - np.maximum(0, s["out"] - s["in"])))
        add("Tekort Kc=1.2 = max(0, Out - In)", absmax(s["tekort12"] - np.maximum(0, s["out12"] - s["in"])))
        add("wegzijging <= 0, kwel >= 0", max(0.0, float(np.nanmax(s["wegz"])), -float(np.nanmin(s["kwel"]))), 0.0, "max violation {:.3g} mm")
        sr = (r["sum_rows"]["tekort"] or {})
        if "Sum" in sr:
            add("Tekort 'Sum' row = sum of dekaden", abs(sr["Sum"] - np.nansum(s["tekort"])), 1e-6)
        if "Sum zomerhalfjaar" in sr:
            a, b = SUMMER
            add(f"Tekort 'Sum zomerhalfjaar' = dekade {a}-{b}", abs(sr["Sum zomerhalfjaar"] - np.nansum(s["tekort"][a - 1:b])), 1e-6)
        for k in DEMAND_SHEETS:
            A = r["area_sheet"][k]
            if np.isfinite(A):
                rel = absmax(d[k] - s["tekort"] * A / 1000) / max(absmax(d[k]), 1.0)
                add(f"Vraag {k} = Tekort (Kc = 1) x area", rel, 1e-9, "max rel. diff {:.2g}")
            pa = pivot_area(r, k)
            ok = np.isfinite(A) and abs(A - pa) <= 1
            out.append(CheckResult(name, f"area {k} (demand sheet) = area tables ({' + '.join(DEMAND_SHEETS[k][1])})", bool(ok),
                                   f"sheet {A / 1e6:.2f} km2, tables {pa / 1e6:.2f} km2" + ("" if ok else f" (diff {(A - pa) / 1e6:+.2f} km2)")))
    return out


def model_reference(path: Path = REGIOBALANS_JSON) -> dict | None:
    """Demand and inputs of the regional model (2018) per deelregio, from the export of the region app, in m3 and mm."""
    if not path.exists():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    regs = {}
    for r in d["regions"]:
        if r.get("scenario") != "baseline" and any(q.get("scenario") == "baseline" for q in d["regions"]):
            continue
        A, s = r["area_m2"], r["series"]
        m3 = lambda k: (np.array(s[k]) * A / 1000)  # noqa: E731
        regs[r["regio"]] = {
            "area_m2": A, "scenario": r["scenario"], "source": r["source"],
            "demand_m3": {"opp": m3("aanvoer_opp"), "gw": m3("aanvoer_gw"), "peil": m3("aanvoer_peil"), "ow": m3("ow_demand")},
            "series": {k: np.array(s[k]) for k in ["prec", "epot", "kwel", "wegzijging", "eact", "epot_crop"]},
        }
    return {"year": d.get("year", 2018), "file": str(path.relative_to(REPO)).replace("\\", "/"), "regions": regs,
            "names": {r["regio"]: r["naam"] for r in d["regions"]}, "map": d.get("map"),
            "open_water_note": (d.get("open_water") or {}).get("note")}


def to_payload(wbs: list[dict], model: dict | None) -> dict:
    rnd = lambda a, n=4: [None if not np.isfinite(x) else round(float(x), n) for x in np.asarray(a, float)]  # noqa: E731
    regions = []
    for wb in wbs:
        for name in wb["regions"]:
            if name not in regions:
                regions.append(name)
    regions.sort(key=lambda n: (region_number(n) is None, region_number(n) or 0, n))
    names = (model or {}).get("names", {})
    years, checks = [], []
    for wb in sorted(wbs, key=lambda w: w["year"]):
        cs = run_checks(wb)
        checks += [{"year": wb["year"], **c.__dict__} for c in cs]
        years.append({
            "year": wb["year"], "source": wb["source"], "folder": wb["folder"], "days": rnd(wb["days"], 0),
            "descriptions": wb["descriptions"],
            "regions": {n: {
                "meteo": r["meteo"],
                "series": {k: rnd(v) for k, v in r["series"].items()},
                "demand_m3": {k: rnd(v, 1) for k, v in r["demand_m3"].items()},
                "area_sheet": {k: (None if not np.isfinite(v) else v) for k, v in r["area_sheet"].items()},
                "area_tables": {k: pivot_area(r, k) for k in DEMAND_SHEETS},
            } for n, r in wb["regions"].items()},
        })
    # areas and Kc of the newest workbook (the area tables are the same in every workbook, see the checks)
    last = max(wbs, key=lambda w: w["year"])
    same_areas = all(w["regions"][n]["area_land"] == last["regions"][n]["area_land"] and
                     w["regions"][n]["area_ow"] == last["regions"][n]["area_ow"]
                     for w in wbs for n in w["regions"] if n in last["regions"])
    checks.append({"year": None, "regio": "all", "name": "area tables equal in all workbooks", "ok": same_areas,
                   "detail": "equal" if same_areas else "differ: the app shows the newest", "severity": "warning"})
    areas = {n: {"beheer": {**{b: r["area_land"].get(b, 0.0) for b in BEHEER}},
                 "open_water": {b: r["area_ow"].get(b, 0.0) for b in BEHEER},
                 "crops": r["crops"]} for n, r in last["regions"].items()}

    ref = None
    if model:
        ref = {"year": model["year"], "file": model["file"], "open_water_note": model["open_water_note"], "regions": {}}
        for n in regions:
            m = model["regions"].get(n)
            v = lhm.read_vraag(region_number(n))
            ref["regions"][n] = {
                "model": None if m is None else {"area_m2": m["area_m2"], "source": m["source"],
                                                 "demand_m3": {k: rnd(x, 1) for k, x in m["demand_m3"].items()},
                                                 "series": {k: rnd(x) for k, x in m["series"].items()}},
                "lhm": None if v is None else {k: rnd(v[k], 1) for k in ["beregening", "peilbeheer", "doorspoeling", "totaal"]},
            }
    return {
        "n_dekade": N_DEKADE, "summer": list(SUMMER),
        "regions": [{"key": n, "nummer": region_number(n), "naam": names.get(n, n)} for n in regions],
        "years": years, "areas": areas, "beheer": BEHEER, "kc": last["kc"],
        "demand_areas": {k: v[1] for k, v in DEMAND_SHEETS.items()},
        "reference": ref, "lhm": lhm.info(), "map": (model or {}).get("map"),
        "checks": checks,
    }


def export(paths: list[Path], out_dir: Path) -> list[dict]:
    wbs = [read_workbook(p) for p in paths]
    payload = to_payload(wbs, model_reference())
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / OUT_NAME
    target.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    for y in payload["years"]:
        tot = {k: sum(np.nansum(np.array(r["demand_m3"][k], float)) for r in y["regions"].values()) / 1e6 for k in DEMAND_SHEETS}
        print(f"{y['source']}: {len(y['regions'])} regions, demand (Kc = 1, sheet areas) "
              + ", ".join(f"{k} {v:,.0f} Mm3" for k, v in tot.items()))
    bad = [c for c in payload["checks"] if not c["ok"]]
    for c in bad:
        print(f"  {'FAIL' if c['severity'] == 'error' else 'WARN'} {c['year'] or ''} {c['regio']}: {c['name']} - {c['detail']}")
    print(f"reference: {'regional model + LHM (' + payload['reference']['file'] + ')' if payload['reference'] else 'none (regiobalans.json missing)'}")
    print(f"-> {target} ({target.stat().st_size / 1e6:.2f} MB)")
    return payload["checks"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", nargs="*", type=Path, help=f"sigarendoos workbooks (default: sigarendoos*.xlsx in the newest dated folder of {DEFAULT_INPUT_DIR})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    a = ap.parse_args(argv)
    paths = a.xlsx or default_inputs()
    if not paths:
        print("No sigarendoos workbooks found.", file=sys.stderr)
        return 2
    checks = export(paths, a.out)
    n_err = sum(not c["ok"] and c["severity"] == "error" for c in checks)
    print("All checks passed." if not n_err else f"{n_err} check(s) FAILED.")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
