"""Read the regional summary output of the water balance model and export it for the region app.

The summary output (``uitvoer_<scenario>_<Deelregio>.xlsx``, read from the newest dated folder
``data/4-output/YYYYMMDD`` that contains such files) has, per deelregio:

* ``Regio_per_dekade``: per dekade (36 per year)
    - Prec, EPot (meteo), EPot (crop) = EPot x Kc, EAct in mm/dekade. Prec, EPot (crop) and EAct are
      area-weighted means over the computed profiles; EPot (meteo), Kwel and Wegzijging are the
      input series (equal for every profile; wegzijging is negative, LHM convention).
    - Aanvoer opp (sprinkling from surface water), Aanvoer GW (sprinkling from groundwater),
      Afvoer (discharge from the profiles to surface water) and Aanvoer peil (surface water that
      replenishes zone 2 under water level management, "... + peil") in m3/dekade.
* ``Profielen``: per profile the area (m2) and Aanvoer (opp + GW + peil) and Afvoer per dekade (m3).

It does *not* hold the soil storages, so the closing term of the regional balance is the storage
change of the soil column (zone 1 + 2) implied by the fluxes:

    dS = Prec + Aanvoer opp + Aanvoer GW + Aanvoer peil + Kwel - EAct - Afvoer - |Wegzijging|

(verified on the full output ``uitvoer_volledig_*``, where this equals the modelled storage change
to rounding, with the flushing terms zero). Aanvoer GW is an external source: it is not withdrawn
from zone 2.

Open water (precipitation on and evaporation from the surface water) is not in the output yet; a
provisional estimate is added (see OW_FRACTION) until the model provides it.

The LHM 4.3.3 water demand per deelregio (``lhm.py``) is added as a reference (series ``lhm_*``, in mm
over the computed area like the other series, so the volumes compare); the region number links them.

Run as a script to export JSON for the app (``data/5-visualization/regiobalans/regiobalans.json``):

    python src/analyze/regiobalans.py [xlsx ...] [--out DIR] [--regions SHP]
"""

from __future__ import annotations

import argparse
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
DEFAULT_OUT_DIR = REPO / "data" / "5-visualization" / "regiobalans"
OUT_NAME = "regiobalans.json"
# map of the 21 deelregios (copied from the DPZW project, dpzw/data/1-external/gis/ZW_deelregios.shp)
REGION_SHP_CANDIDATES = [
    REPO / "data" / "1-external" / "ZW_deelregios" / "ZW_deelregios.shp",
    REPO.parent / "dpzw" / "data" / "1-external" / "gis" / "ZW_deelregios.shp",
]
N_DEKADE = 36
YEAR = 2018  # meteorological year of the model run (sets the length of the third dekade)
SIMPLIFY_M = 150  # map simplification tolerance (m)
REL_TOL = 1e-9  # relative tolerance for regio = sum of profiles

# PROVISIONAL open water estimate, for checking only, until the model writes open water terms itself.
# Open water area = OW_FRACTION x computed area (on top of the soil profiles, so the soil balance is unchanged);
# precipitation on it = Prec; evaporation = OW_EVAP_FACTOR x the OW_EVAP_SOURCE series (open water is not
# moisture limited, so the potential rate). Demand for level management = max(0, E - P) per dekade.
OW_FRACTION = 0.10
OW_EVAP_SOURCE = "epot"  # EPot (meteo); alternatives: "epot_crop", "eact"
OW_EVAP_FACTOR = 1.0

# columns of Regio_per_dekade -> keys used in the app (all exported in mm/dekade over the computed area)
REGION_COLS = {
    "Prec": "prec", "EPot (meteo)": "epot", "EPot (crop)": "epot_crop", "EAct": "eact",
    "Kwel": "kwel", "Wegzijging": "wegzijging",
    "Aanvoer opp": "aanvoer_opp", "Aanvoer GW": "aanvoer_gw", "Aanvoer peil": "aanvoer_peil", "Afvoer": "afvoer",
}
M3_COLS = {"Aanvoer opp", "Aanvoer GW", "Aanvoer peil", "Afvoer"}
LHM_KEYS = ["beregening", "peilbeheer", "doorspoeling", "totaal"]  # LHM demand terms exported (lhm.VRAAG)
BALANCE_IN = ["prec", "aanvoer_opp", "aanvoer_gw", "aanvoer_peil", "kwel"]
BALANCE_OUT = ["eact", "afvoer"]  # plus |wegzijging| (stored negative)


def is_summary_file(path: Path) -> bool:
    return path.suffix == ".xlsx" and not path.name.startswith(("~$", "uitvoer_volledig_"))


def default_inputs() -> list[Path]:
    """Summary output files of the newest dated folder in data/4-output that has any."""
    return model_output.latest_files(lambda p: p.name.startswith("uitvoer_") and is_summary_file(p), DEFAULT_INPUT_DIR)


def read_meta(xls: pd.ExcelFile) -> dict:
    lm = pd.read_excel(xls, "Lees mij", header=None).dropna(how="all")
    meta = {}
    for _, row in lm.iterrows():
        k = row.iloc[0]
        v = row.iloc[1] if len(row) > 1 else None
        if isinstance(k, str) and pd.notna(v) and not (isinstance(v, str) and v.startswith("=")):
            meta[k.strip()] = v.item() if hasattr(v, "item") else v
    return meta


def region_number(name: str) -> int | None:
    m = re.search(r"(\d+)\s*$", str(name))
    return int(m.group(1)) if m else None


def read_summary(path: Path) -> dict:
    """Read one summary file into plain arrays (mm/dekade on the computed area)."""
    xls = pd.ExcelFile(path)
    meta = read_meta(xls)
    area = float(meta["Oppervlak doorgerekend (m2)"])

    reg = pd.read_excel(xls, "Regio_per_dekade", header=0)
    reg = reg[pd.to_numeric(reg["dekade"], errors="coerce").notna()]  # drop the unit row and 'Jaar'
    reg = reg.astype(float).sort_values("dekade")
    series_m3, series = {}, {}
    for col, key in REGION_COLS.items():
        x = reg[col].to_numpy(float)
        if col in M3_COLS:
            series_m3[key] = x
            series[key] = x / area * 1000
        else:
            series[key] = x

    prof = pd.read_excel(xls, "Profielen", header=0)
    prof = prof[prof["bodemtype"].notna() & (prof["profiel"] != "Totaal")]
    prof = prof[pd.to_numeric(prof["oppervlak"], errors="coerce").notna()]
    a_cols = [f"Aanvoer d{i}" for i in range(1, N_DEKADE + 1)]
    f_cols = [f"Afvoer d{i}" for i in range(1, N_DEKADE + 1)]
    profiles = []
    for _, p in prof.iterrows():
        pa = float(p["oppervlak"])
        profiles.append({
            "id": p["profiel"],
            "bodemtype": p["bodemtype"], "landgebruik": p["landgebruik"], "beheer": p["beheer (bron)"],
            "area_m2": pa,
            "aanvoer_m3": p[a_cols].to_numpy(float),
            "afvoer_m3": p[f_cols].to_numpy(float),
        })
    regio = meta.get("Regio", path.stem.split("_")[-1])
    return {
        "source": path.name, "meta": meta, "regio": regio, "nummer": region_number(regio),
        "scenario": meta.get("Landgebruiksscenario", "?"),
        "area_m2": area, "area_excluded_m2": float(meta.get("Oppervlak uitgesloten (m2)", 0) or 0),
        "n_dekade": len(reg), "series": series, "series_m3": series_m3, "profiles": profiles,
    }


def add_open_water_estimate(series: dict) -> dict:
    """Provisional open water terms in mm over the computed area (volume / computed area)."""
    ow_prec = series["prec"] * OW_FRACTION
    ow_evap = series[OW_EVAP_SOURCE] * OW_EVAP_FACTOR * OW_FRACTION
    return {"ow_prec": ow_prec, "ow_evap": ow_evap, "ow_demand": np.maximum(0.0, ow_evap - ow_prec)}


def storage_change(series: dict) -> np.ndarray:
    """Storage change of the soil column (zone 1 + 2) per dekade, mm, implied by the fluxes."""
    return (sum(series[k] for k in BALANCE_IN) + series["wegzijging"]
            - sum(series[k] for k in BALANCE_OUT))


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def run_checks(r: dict) -> list[CheckResult]:
    s, m3, profs = r["series"], r["series_m3"], r["profiles"]
    checks = []

    def add(name, value, ok, fmt="{:.3g}"):
        checks.append(CheckResult(name, bool(ok), fmt.format(value)))

    add(f"{N_DEKADE} dekaden in Regio_per_dekade", r["n_dekade"], r["n_dekade"] == N_DEKADE, "{}")
    pa = sum(p["area_m2"] for p in profs)
    add("sum of profile areas = Oppervlak doorgerekend (m2)", pa - r["area_m2"], abs(pa - r["area_m2"]) <= 1)
    if profs:
        tot_a = sum(p["aanvoer_m3"] for p in profs)
        tot_f = sum(p["afvoer_m3"] for p in profs)
        reg_a = m3["aanvoer_opp"] + m3["aanvoer_gw"] + m3["aanvoer_peil"]
        ea = np.abs(tot_a - reg_a).max()
        ef = np.abs(tot_f - m3["afvoer"]).max()
        add("supply opp + GW + peil = sum over profiles (max |diff| m3)", ea, ea <= REL_TOL * max(reg_a.max(), 1) + 1e-3)
        add("discharge = sum over profiles (max |diff| m3)", ef, ef <= REL_TOL * max(m3["afvoer"].max(), 1) + 1e-3)
        neg = sum(int((p["aanvoer_m3"] < 0).sum() + (p["afvoer_m3"] < 0).sum()) for p in profs)
        add("no negative supply or discharge per profile (count)", neg, neg == 0, "{}")
    neg = int(sum((s[k] < -1e-9).sum() for k in ["prec", "epot", "epot_crop", "eact", "kwel", "aanvoer_opp", "aanvoer_gw", "aanvoer_peil", "afvoer"]))
    add("no negative fluxes in Regio_per_dekade (count)", neg, neg == 0, "{}")
    add("wegzijging <= 0 (LHM sign convention, max mm)", max(0.0, s["wegzijging"].max()), s["wegzijging"].max() <= 1e-9)
    exc = max(0.0, (s["eact"] - s["epot_crop"]).max())
    add("EAct <= EPot (crop) (max excess mm)", exc, exc <= 1e-6)
    return checks


def region_map(shp: Path | None, tol: float = SIMPLIFY_M) -> dict | None:
    """Simplified outlines as SVG paths in RD coordinates (units of 100 m, y pointing down)."""
    if shp is None:
        return None
    import geopandas as gpd
    g = gpd.read_file(shp).to_crs(28992)
    x0, y0, x1, y1 = g.total_bounds
    q = 100.0

    def ring(coords):
        pts = [(round((x - x0) / q), round((y1 - y) / q)) for x, y in coords]
        out = [pts[0]]
        for p in pts[1:]:
            if p != out[-1]:
                out.append(p)
        if len(out) < 4:
            return ""
        return "M" + "L".join(f"{a},{b}" for a, b in out[:-1]) + "Z"

    regions = []
    for _, row in g.iterrows():
        geom = row.geometry.simplify(tol, preserve_topology=True)
        polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        d = "".join(ring(p.exterior.coords) + "".join(ring(i.coords) for i in p.interiors) for p in polys)
        c = row.geometry.representative_point()
        regions.append({
            "nummer": int(row["Nummer"]), "naam": str(row["Naam"]).strip(),
            "area_km2": round(row.geometry.area / 1e6, 1), "path": d,
            "label": [round((c.x - x0) / q), round((y1 - c.y) / q)],
        })
    return {"source": shp.name, "crs": "EPSG:28992", "unit_m": q,
            "width": round((x1 - x0) / q), "height": round((y1 - y0) / q),
            "regions": sorted(regions, key=lambda r: r["nummer"])}


def region_entry(r: dict, names: dict | None = None, year: int = YEAR) -> dict:
    """App entry of one region. ``r`` as from ``read_summary`` (or ``regiobalans_model.summary``, which adds the
    model's own open water terms as ``r['open_water']``, mm over the computed area); without them the
    provisional estimate is used. The LHM demand is added only for the LHM year."""
    rnd = lambda a, d=6: np.round(np.asarray(a, float), d).tolist()  # noqa: E731
    checks = run_checks(r)
    A = r["area_m2"]
    vraag = lhm.read_vraag(r["nummer"]) if year == lhm.YEAR else None
    lhm_series = {f"lhm_{k}": (vraag[k] if vraag else np.zeros(N_DEKADE)) / A * 1000 for k in LHM_KEYS}
    ow = r.get("open_water") or add_open_water_estimate(r["series"])
    series = {k: rnd(v) for k, v in {**r["series"], **ow, **lhm_series}.items()}
    return {
        "source": r["source"], "scenario": r["scenario"], "regio": r["regio"], "nummer": r["nummer"],
        "naam": (names or {}).get(r["nummer"], r["regio"]),
        "area_m2": A, "area_excluded_m2": r["area_excluded_m2"],
        "n_profiles": len(r["profiles"]),
        "meta": {k: (v if isinstance(v, (int, float)) else str(v)) for k, v in r["meta"].items()},
        "series": series,
        "lhm": vraag is not None,
        "checks": [c.__dict__ for c in checks],
        # per profile: mm/dekade on the profile area
        "profiles": [{
            "id": p["id"], "bodemtype": p["bodemtype"], "landgebruik": p["landgebruik"], "beheer": p["beheer"],
            "area_m2": p["area_m2"],
            "aanvoer": rnd(p["aanvoer_m3"] / p["area_m2"] * 1000),
            "afvoer": rnd(p["afvoer_m3"] / p["area_m2"] * 1000),
        } for p in r["profiles"]],
    }


def open_water_info(estimate: bool = True) -> dict:
    if not estimate:
        return {"estimate": False, "note": "Open water from the model: a peilbeheerd and a niet peilbeheerd bucket per region "
                                           "(src/model/openwater.py); E = potential evaporation x ow_verdampingsfactor."}
    src_lbl = {"epot": "EPot (meteo)", "epot_crop": "EPot (crop)", "eact": "EAct"}[OW_EVAP_SOURCE]
    return {"estimate": True, "fraction": OW_FRACTION,
            "evap": f"{src_lbl} x {OW_EVAP_FACTOR:g}", "prec": "Prec",
            "note": f"Estimate, not model output: open water = {OW_FRACTION:.0%} of the computed area, "
                    f"P = Prec, E = {src_lbl} x {OW_EVAP_FACTOR:g}."}


def sort_key(r: dict):
    return (r["scenario"], r["nummer"] if r["nummer"] is not None else 1e9, r["regio"])


def to_payload(regions: list[dict], shp: Path | None) -> dict:
    mp = region_map(shp)
    names = {r["nummer"]: r["naam"] for r in mp["regions"]} if mp else {}
    out = sorted((region_entry(r, names) for r in regions), key=sort_key)
    return {"year": YEAR, "n_dekade": N_DEKADE, "regions": out, "map": mp, "open_water": open_water_info(True),
            "lhm": {**lhm.info(), "n_regions": sum(r["lhm"] for r in out)}}


def find_region_shp(explicit: Path | None) -> Path | None:
    if explicit:
        return explicit
    return next((p for p in REGION_SHP_CANDIDATES if p.exists()), None)


def export(paths: list[Path], out_dir: Path, shp: Path | None) -> list[CheckResult]:
    out_dir.mkdir(parents=True, exist_ok=True)
    regions = []
    for p in paths:
        xls = pd.ExcelFile(p)
        if "Regio_per_dekade" not in xls.sheet_names:
            print(f"skip {p.name}: no sheet Regio_per_dekade (not a summary output file)")
            continue
        regions.append(read_summary(p))
    payload = to_payload(regions, shp)
    target = out_dir / OUT_NAME
    target.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    all_checks = []
    for r in payload["regions"]:
        ds = sum(storage_change({k: np.array(v) for k, v in r["series"].items()}))
        failed = [c for c in r["checks"] if not c["ok"]]
        print(f"{r['source']}: {r['n_profiles']} profiles, {r['area_m2'] / 1e6:.0f} km2, "
              f"annual dS soil column {ds:+.1f} mm  [{'OK' if not failed else 'FAIL: ' + '; '.join(c['name'] for c in failed)}]")
        all_checks += [CheckResult(**c) for c in r["checks"]]
    print(f"\nmap: {shp if shp else 'NOT FOUND - the app shows no map'}")
    print(f"-> {target} ({target.stat().st_size / 1e6:.1f} MB)")
    return all_checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", nargs="*", type=Path, help=f"summary output files (default: uitvoer_*.xlsx except uitvoer_volledig_* in the newest dated folder of {DEFAULT_INPUT_DIR})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--regions", type=Path, help="shapefile of the deelregios (field Nummer, Naam)")
    a = ap.parse_args(argv)
    paths = a.xlsx or default_inputs()
    if not paths:
        print("No input files found.", file=sys.stderr)
        return 2
    checks = export(paths, a.out, find_region_shp(a.regions))
    n_fail = sum(not c.ok for c in checks)
    print(f"{'All checks passed.' if n_fail == 0 else f'{n_fail} check(s) FAILED.'}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
