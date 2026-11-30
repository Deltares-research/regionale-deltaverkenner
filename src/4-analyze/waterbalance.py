"""Read the regional water balance model output and check water balance closure.

The model output (``data/4-output/uitvoer_volledig_*.xlsx``, sheet ``Profiel_per_dekade``)
holds, per profile (bodemtype|landgebruik|beheer) and per dekade (36 per year),
the storages of two zones and the fluxes between them:

    zone 1 (root zone)        in : neerslag + beregening + capillaire_opstijging
                              out: eta + percolatie
    zone 2 (groundwater zone) in : percolatie + kwel
                              out: capillaire_opstijging + overstort2 + |wegzijging|

The flushing terms (``doorspoeling`` supply, ``afvoer_spoeling_bypass`` discharge) act on the
surface water only and are not part of the soil balance.

``wegzijging`` is stored negative (LHM convention). ``beregening`` is split into
``aanvoer_opp`` (surface water) and ``aanvoer_gw`` (groundwater); the groundwater
part is *not* withdrawn from zone 2, so it is an external source for the profile.

Run as a script to export JSON for the web app:

    python src/4-analyze/waterbalance.py [xlsx ...] [--out data/5-visualization/waterbalance]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
DEFAULT_INPUT_GLOB = "uitvoer_volledig_*.xlsx"  # full output; the summary files go to regiobalans.py
DEFAULT_INPUT_DIR = REPO / "data" / "4-output"
DEFAULT_OUT_DIR = REPO / "data" / "5-visualization" / "waterbalance"
SHEET = "Profiel_per_dekade"
N_DEKADE = 36
# Meteorological year of the model run. Dekaden are days 1-10, 11-20 and 21-end of each month, so the
# length of the third dekade (8-11 days) depends on the year; the app uses it for rates in mm/d.
YEAR = 2018
TOLERANCE_MM = 1e-6  # max allowed |residual| per dekade per zone

KEYS = ["profiel", "bodemtype", "landgebruik", "beheer", "oppervlak_m2"]
STATES = ["voorraad1_begin", "voorraad1_einde", "voorraad2_begin", "voorraad2_einde"]
FLUXES = [
    "neerslag", "epot_x_kc", "eta", "kwel", "wegzijging", "percolatie",
    "capillaire_opstijging", "beregening", "aanvoer_opp", "aanvoer_gw",
    "doorspoeling", "afvoer_spoeling_bypass", "overstort2", "water_afgevoerd",
    "tekort_vocht",
]
OTHER = ["ks"]

# Terms of each zone balance: (column, sign). Residual = sum(sign*flux) - dS.
ZONE1_TERMS = [
    ("neerslag", +1), ("beregening", +1),
    ("capillaire_opstijging", +1), ("eta", -1), ("percolatie", -1),
]
ZONE2_TERMS = [
    ("percolatie", +1), ("kwel", +1), ("wegzijging", +1),  # wegzijging <= 0
    ("capillaire_opstijging", -1), ("overstort2", -1),
]


def read_output(path: Path) -> tuple[pd.DataFrame, dict]:
    """Read the long table and the metadata from the 'Lees mij' sheet."""
    xls = pd.ExcelFile(path)
    df = pd.read_excel(xls, SHEET)
    meta = {}
    if "Lees mij" in xls.sheet_names:
        lm = pd.read_excel(xls, "Lees mij", header=None).dropna(how="all")
        for _, row in lm.iterrows():
            k, v = row.iloc[0], row.iloc[1] if len(row) > 1 else None
            if isinstance(k, str) and pd.notna(v):
                meta[k.strip()] = v.item() if hasattr(v, "item") else v
    return df.sort_values(["profiel", "dekade"]).reset_index(drop=True), meta


def zone_residuals(df: pd.DataFrame) -> pd.DataFrame:
    """Per-row residual (mm) of zone 1, zone 2 and the whole profile."""
    out = df[["profiel", "dekade"]].copy()
    r1 = sum(s * df[f"{c}_mm"] for c, s in ZONE1_TERMS)
    r1 -= df["voorraad1_einde_mm"] - df["voorraad1_begin_mm"]
    r2 = sum(s * df[f"{c}_mm"] for c, s in ZONE2_TERMS)
    r2 -= df["voorraad2_einde_mm"] - df["voorraad2_begin_mm"]
    out["rest_zone1_mm"] = r1
    out["rest_zone2_mm"] = r2
    out["rest_totaal_mm"] = r1 + r2
    return out


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def run_checks(df: pd.DataFrame, tol: float = TOLERANCE_MM) -> list[CheckResult]:
    """Closure and consistency checks on the long table."""
    res = zone_residuals(df)
    g = df.groupby("profiel")
    checks = []

    def add(name, value, ok=None):
        ok = (abs(value) <= tol) if ok is None else ok
        checks.append(CheckResult(name, bool(ok), f"{value:.3g}"))

    add("zone 1 closure per dekade, max |rest| (mm)", res.rest_zone1_mm.abs().max())
    add("zone 2 closure per dekade, max |rest| (mm)", res.rest_zone2_mm.abs().max())
    add("storage 1 continuity end(t)=begin(t+1) (mm)",
        (g.voorraad1_begin_mm.shift(-1) - df.voorraad1_einde_mm).abs().max(skipna=True))
    add("storage 2 continuity end(t)=begin(t+1) (mm)",
        (g.voorraad2_begin_mm.shift(-1) - df.voorraad2_einde_mm).abs().max(skipna=True))
    add("beregening = aanvoer_opp + aanvoer_gw (mm)",
        (df.beregening_mm - df.aanvoer_opp_mm - df.aanvoer_gw_mm).abs().max())
    add("water_afgevoerd = overstort2 + bypass (mm)",
        (df.water_afgevoerd_mm - df.overstort2_mm - df.afvoer_spoeling_bypass_mm).abs().max())
    m3_err = max(
        (df[f"{c}_m3"] - df[f"{c}_mm"] * df.oppervlak_m2 / 1000).abs().max()
        / max(df.oppervlak_m2.max() / 1000, 1)
        for c in FLUXES + STATES if f"{c}_m3" in df
    )
    add("m3 = mm x area / 1000 (mm-equivalent)", m3_err)
    add("ETa <= Epot x Kc (max excess, mm)", max(0.0, (df.eta_mm - df.epot_x_kc_mm).max()))
    add("ETa = Epot x Kc x ks - tekort_vocht (mm)",
        (df.eta_mm - (df.epot_x_kc_mm * df.ks - df.tekort_vocht_mm)).abs().max())
    add("0 <= tekort_vocht <= Epot x Kc x ks (violations)",
        int(((df.tekort_vocht_mm < -tol) | (df.tekort_vocht_mm > df.epot_x_kc_mm * df.ks + tol)).sum()))
    neg = int((df[[f"{s}_mm" for s in STATES]] < -tol).sum().sum())
    add("no negative storages (count)", neg, ok=neg == 0)
    counts = g.dekade.nunique()
    add(f"every profile has {N_DEKADE} dekaden (profiles failing)",
        int((counts != N_DEKADE).sum()), ok=(counts == N_DEKADE).all())
    add("wegzijging <= 0 (LHM sign convention, max)", max(0.0, df.wegzijging_mm.max()))
    return checks


def to_json_payload(df: pd.DataFrame, meta: dict, source: Path) -> dict:
    res = zone_residuals(df)
    profiles = []
    for pid, sub in df.groupby("profiel", sort=False):
        sub = sub.sort_values("dekade")
        r = res.loc[sub.index]
        series = {}
        for c in STATES + FLUXES:
            series[c] = np.round(sub[f"{c}_mm"].to_numpy(float), 9).tolist()
        series["ks"] = np.round(sub["ks"].to_numpy(float), 6).tolist()
        first = sub.iloc[0]
        profiles.append({
            "id": pid,
            "bodemtype": first.bodemtype,
            "landgebruik": first.landgebruik,
            "beheer": first.beheer,
            "area_m2": int(first.oppervlak_m2),
            "series": series,
            # residuals from full-precision data (the JSON is rounded to 1e-6)
            "residual_mm": {
                "zone1": [float(f"{x:.3g}") for x in r.rest_zone1_mm],
                "zone2": [float(f"{x:.3g}") for x in r.rest_zone2_mm],
            },
        })
    checks = run_checks(df)
    return {
        "source": source.name,
        "meta": {k: (str(v) if not isinstance(v, (int, float)) else v) for k, v in meta.items()},
        "n_dekade": N_DEKADE,
        "year": YEAR,
        "tolerance_mm": TOLERANCE_MM,
        "checks": [c.__dict__ for c in checks],
        "profiles": profiles,
    }


def export(paths: list[Path], out_dir: Path) -> list[CheckResult]:
    out_dir.mkdir(parents=True, exist_ok=True)
    index, all_checks = [], []
    for p in paths:
        df, meta = read_output(p)
        payload = to_json_payload(df, meta, p)
        name = p.stem + ".json"
        (out_dir / name).write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        failed = [c for c in payload["checks"] if not c["ok"]]
        index.append({
            "file": name,
            "label": f"{meta.get('Landgebruiksscenario', '?')} - {meta.get('Regio', p.stem)}",
            "n_profiles": len(payload["profiles"]),
            "checks_ok": not failed,
        })
        print(f"\n{p.name}: {len(payload['profiles'])} profiles -> {out_dir / name}")
        for c in payload["checks"]:
            print(f"  [{'OK ' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
        all_checks += [CheckResult(**c) for c in payload["checks"]]
    (out_dir / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    return all_checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", nargs="*", type=Path, help=f"model output files (default: {DEFAULT_INPUT_DIR}/{DEFAULT_INPUT_GLOB})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    a = ap.parse_args(argv)
    paths = a.xlsx or sorted(p for p in DEFAULT_INPUT_DIR.glob(DEFAULT_INPUT_GLOB) if not p.name.startswith("~$"))
    if not paths:
        print("No input files found.", file=sys.stderr)
        return 2
    checks = export(paths, a.out)
    n_fail = sum(not c.ok for c in checks)
    print(f"\n{'All checks passed.' if n_fail == 0 else f'{n_fail} check(s) FAILED.'}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
