"""Read the regional water balance model output and check water balance closure.

The full model output (``uitvoer_volledig_<scenario>_<Regio>.xlsx``, one file per region) is read
from the newest dated folder ``data/4-output/YYYYMMDD`` that contains such files (see
``model_output.py``). Sheet ``Profiel_per_dekade`` holds, per profile (bodemtype|landgebruik|beheer)
and per dekade (36 per year), the storages of two zones and the fluxes between them:

    zone 1 (root zone)        in : neerslag + beregening + capillaire_opstijging
                              out: eta + percolatie
    zone 2 (groundwater zone) in : percolatie + kwel + aanvoer_peil
                              out: capillaire_opstijging + overstort2 + |wegzijging|

The flushing terms (``doorspoeling`` supply, ``afvoer_spoeling_bypass`` discharge) act on the
surface water only and are not part of the soil balance. ``aanvoer_peil`` (level management,
profiles with '+ peil') is surface water that tops zone 2 up to the target level; older output
without the column is read with it as zero.

``wegzijging`` is stored negative (LHM convention). ``beregening`` is split into
``aanvoer_opp`` (surface water) and ``aanvoer_gw`` (groundwater); the groundwater
part is *not* withdrawn from zone 2, so it is an external source for the profile.

Sheet ``Open_water`` (newer output) holds per open water bucket (``peilbeheerd`` for the profiles
with '+ peil', ``niet peilbeheerd`` for the others) and dekade the balance in m3:

    in : neerslag + kwel + instroom_land (+ extern, peilbeheerd only)
    out: verdamping + wegzijging + onttrekking_land + afvoer      (+ storage change)

``instroom_land`` is the discharge of the land profiles (water_afgevoerd), ``onttrekking_land`` what the
bucket supplies to them, ``extern`` the water from outside the region. For the peilbeheerd bucket ``extern``
is the inlet that keeps the level and ``onttrekking_land`` the whole supply (aanvoer_opp + aanvoer_peil). For
the niet peilbeheerd bucket (and a bucket without area) ``extern`` is the part of the supply the bucket could
not deliver: it goes from outside the region directly to the land and does not pass through the bucket, so
``onttrekking_land + extern`` is the whole supply (``src/model/openwater.py``).

The ``_m3`` columns of newer output are Excel formulas without cached values; they are then
recomputed as mm x area / 1000.

For a whole deelregio (``Regio`` = ``DeelregioN``) the LHM 4.3.3 water demand of that region is added as a
reference (``lhm.py``, key ``lhm``, m3 per dekade); sub-areas such as Kampereiland have none.

Run as a script to export JSON for the web app:

    python src/analyze/waterbalance.py [xlsx ...] [--out data/5-visualization/waterbalance]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lhm  # noqa: E402
import model_output  # noqa: E402

REPO = model_output.REPO
DEFAULT_INPUT_GLOB = "uitvoer_volledig_*.xlsx"  # full output; the summary files go to regiobalans.py
DEFAULT_INPUT_DIR = model_output.OUTPUT_ROOT
DEFAULT_OUT_DIR = REPO / "data" / "5-visualization" / "waterbalance"
SHEET = "Profiel_per_dekade"
OW_SHEET = "Open_water"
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
    "doorspoeling", "afvoer_spoeling_bypass", "aanvoer_peil", "overstort2", "water_afgevoerd",
    "tekort_vocht",
]
OPTIONAL_FLUXES = ["aanvoer_peil"]  # absent in older output: read as zero
OTHER = ["ks"]

# Terms of each zone balance: (column, sign). Residual = sum(sign*flux) - dS.
ZONE1_TERMS = [
    ("neerslag", +1), ("beregening", +1),
    ("capillaire_opstijging", +1), ("eta", -1), ("percolatie", -1),
]
ZONE2_TERMS = [
    ("percolatie", +1), ("kwel", +1), ("aanvoer_peil", +1), ("wegzijging", +1),  # wegzijging <= 0
    ("capillaire_opstijging", -1), ("overstort2", -1),
]

# open water buckets: all terms in m3, all stored positive
OW_KLASSEN = ["peilbeheerd", "niet peilbeheerd"]
OW_IN = ["neerslag", "kwel", "instroom_land", "extern"]
OW_OUT = ["verdamping", "wegzijging", "onttrekking_land", "afvoer"]
OW_SERIES = OW_IN + OW_OUT + ["verdamping_pot", "voorraad_begin", "voorraad_eind"]


def is_full_output(p: Path) -> bool:
    return p.name.startswith("uitvoer_volledig_")


def default_inputs() -> list[Path]:
    """Full output files of the newest dated folder in data/4-output that has any."""
    return model_output.latest_files(is_full_output, DEFAULT_INPUT_DIR)


def is_peil(beheer: pd.Series) -> pd.Series:
    """Profiles under level management ('... + peil'); they drain to the peilbeheerd bucket."""
    return beheer.astype(str).str.contains(r"\+\s*peil", regex=True)


def read_output(path: Path) -> tuple[pd.DataFrame, dict]:
    """Read the long table and the metadata from the 'Lees mij' sheet."""
    with pd.ExcelFile(path) as xls:
        df = pd.read_excel(xls, SHEET)
        lm = pd.read_excel(xls, "Lees mij", header=None).dropna(how="all") if "Lees mij" in xls.sheet_names else None
    for c in OPTIONAL_FLUXES:
        for u in ("mm", "m3"):
            if f"{c}_{u}" not in df:
                df[f"{c}_{u}"] = 0.0
    # m3 columns written as formulas are read without values: recompute from mm
    recomputed = [c for c in FLUXES + STATES if f"{c}_m3" not in df or df[f"{c}_m3"].isna().all()]
    for c in recomputed:
        df[f"{c}_m3"] = df[f"{c}_mm"] * df.oppervlak_m2 / 1000
    meta = {}
    if lm is not None:
        for _, row in lm.iterrows():
            k, v = row.iloc[0], row.iloc[1] if len(row) > 1 else None
            if isinstance(k, str) and pd.notna(v) and k.strip() not in ("Let op", "Opmerking"):
                meta[k.strip()] = v.item() if hasattr(v, "item") else v
    if recomputed:
        meta["m3 recomputed from mm"] = "ja"
    return df.sort_values(["profiel", "dekade"]).reset_index(drop=True), meta


def read_open_water(path: Path) -> pd.DataFrame | None:
    """The Open_water sheet (one row per bucket and dekade, m3), or None for older output."""
    with pd.ExcelFile(path) as xls:
        if OW_SHEET not in xls.sheet_names:
            return None
        ow = pd.read_excel(xls, OW_SHEET)
    return ow.sort_values(["klasse", "dekade"]).reset_index(drop=True)


def storage1_before_et(df: pd.DataFrame) -> pd.Series:
    """Zone 1 storage (mm) just before evapotranspiration: within a dekade the model adds precipitation
    (the excess above smax1 percolates), capillary rise and sprinkling, then takes ETa (flushing comes after ET)."""
    return (df.voorraad1_begin_mm + df.neerslag_mm - df.percolatie_mm
            + df.capillaire_opstijging_mm + df.beregening_mm)


def critical_fraction(df: pd.DataFrame) -> pd.Series:
    """Critical fraction of smax1 per profile, below which ks < 1, derived from ks = S / (fraction x smax1)
    in dekaden with moisture stress but storage left. Profiles never stressed get the median of the others."""
    smax1 = df.groupby("profiel").voorraad1_begin_mm.transform("max")
    m = (df.ks > 1e-6) & (df.ks < 1 - 1e-6) & (df.tekort_vocht_mm < 1e-9)
    f = (storage1_before_et(df)[m] / (df.ks[m] * smax1[m])).groupby(df.profiel[m]).median()
    fill = float(f.median()) if len(f) else float("nan")
    return f.reindex(df.profiel.unique()).fillna(fill)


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


def extern_bypasses(ow: pd.DataFrame) -> pd.Series:
    """True where ``extern`` goes directly to the land instead of into the bucket: the niet peilbeheerd bucket
    (shortage it could not deliver) and a bucket without area (all supply is external)."""
    return (ow.klasse != "peilbeheerd") | (ow.oppervlak_m2 <= 0)


def ow_residual(ow: pd.DataFrame) -> pd.Series:
    """Per-row residual (m3) of an open water bucket."""
    inflow = sum(ow[f"{c}_m3"] for c in OW_IN) - ow.extern_m3.where(extern_bypasses(ow), 0.0)
    r = inflow - sum(ow[f"{c}_m3"] for c in OW_OUT)
    return r - (ow.voorraad_eind_m3 - ow.voorraad_begin_m3)


def land_per_bucket(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Land discharge and supply (m3 per dekade) of the profiles draining to each bucket."""
    peil = is_peil(df.beheer)
    cols = ["water_afgevoerd_m3", "aanvoer_opp_m3", "aanvoer_peil_m3"]
    idx = pd.Index(range(1, N_DEKADE + 1), name="dekade")
    return {k: df[m].groupby("dekade")[cols].sum().reindex(idx, fill_value=0.0)
            for k, m in (("peilbeheerd", peil), ("niet peilbeheerd", ~peil))}


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def run_checks(df: pd.DataFrame, tol: float = TOLERANCE_MM, ow: pd.DataFrame | None = None) -> list[CheckResult]:
    """Closure and consistency checks on the long table (and the open water, if given)."""
    res = zone_residuals(df)
    g = df.groupby("profiel")
    checks = []

    def add(name, value, ok=None, t=tol):
        ok = (abs(value) <= t) if ok is None else ok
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
    add("aanvoer_peil only on profiles with '+ peil' (mm)",
        df.loc[~is_peil(df.beheer), "aanvoer_peil_mm"].abs().max() if (~is_peil(df.beheer)).any() else 0.0)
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

    if ow is not None:
        # m3 tolerance: TOLERANCE_MM over the whole region (land + open water)
        area = df.groupby("profiel").oppervlak_m2.first().sum() + ow.groupby("klasse").oppervlak_m2.first().sum()
        tol_m3 = max(1e-3, tol * area / 1000)
        add("open water closure per dekade and bucket, max |rest| (m3)", ow_residual(ow).abs().max(), t=tol_m3)
        add("open water balance_residu as written, max |rest| (m3)", ow.balans_residu_m3.abs().max(), t=tol_m3)
        land = land_per_bucket(df)
        d_in = d_out = 0.0
        for k, lb in land.items():
            o = ow[ow.klasse == k].set_index("dekade").reindex(lb.index, fill_value=0.0)
            d_in = max(d_in, (o.instroom_land_m3 - lb.water_afgevoerd_m3).abs().max())
            direct = o.extern_m3.where(extern_bypasses(o.assign(klasse=k)), 0.0)
            d_out = max(d_out, (o.onttrekking_land_m3 + direct - lb.aanvoer_opp_m3 - lb.aanvoer_peil_m3).abs().max())
        add("open water instroom_land = land discharge, per bucket (m3)", d_in, t=tol_m3)
        add("open water supply to the land = aanvoer_opp + aanvoer_peil (m3)", d_out, t=tol_m3)
        neg_ow = int((ow[[f"{c}_m3" for c in OW_SERIES]] < -tol_m3).sum().sum())
        add("open water terms >= 0 (count negative)", neg_ow, ok=neg_ow == 0)
        add("open water evaporation <= potential (max excess, m3)",
            max(0.0, (ow.verdamping_m3 - ow.verdamping_pot_m3).max()), t=tol_m3)
    return checks


def to_json_payload(df: pd.DataFrame, meta: dict, source: Path | str, ow: pd.DataFrame | None = None,
                    year: int = YEAR, crit: dict | None = None) -> dict:
    """JSON for the web app. ``source`` is the output file, or a label for a direct model run
    (``waterbalance_model.py``), which also passes the weather ``year`` and the exact critical fraction per
    profile (``crit``); otherwise the critical fraction is derived from the output."""
    res = zone_residuals(df)
    crit = pd.Series(crit) if crit is not None else critical_fraction(df)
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
            "peil": bool(is_peil(pd.Series([first.beheer])).iloc[0]),
            "area_m2": int(first.oppervlak_m2),
            # ks = min(1, storage before ET / (crit_frac x smax1)); derived, not in the output
            "crit_frac": None if np.isnan(crit[pid]) else round(float(crit[pid]), 4),
            "series": series,
            # residuals from full-precision data (the JSON is rounded to 1e-6)
            "residual_mm": {
                "zone1": [float(f"{x:.3g}") for x in r.rest_zone1_mm],
                "zone2": [float(f"{x:.3g}") for x in r.rest_zone2_mm],
            },
        })
    open_water = None
    if ow is not None:
        open_water = []
        for k in OW_KLASSEN:
            sub = ow[ow.klasse == k].set_index("dekade").reindex(range(1, N_DEKADE + 1), fill_value=0.0)
            open_water.append({
                "klasse": k,
                "area_m2": float(sub.oppervlak_m2.max()),
                "series": {c: np.round(sub[f"{c}_m3"].to_numpy(float), 3).tolist() for c in OW_SERIES},
                "residual_m3": [float(f"{x:.3g}") for x in ow_residual(sub.assign(klasse=k))],
            })
    # LHM 4.3.3 water demand of the deelregio as a reference (only for a whole DeelregioN and the LHM year, m3 per dekade)
    nr = lhm.region_number(meta.get("Regio", ""))
    vraag = lhm.read_vraag(nr) if year == lhm.YEAR else None
    lhm_ref = None if vraag is None else {
        **lhm.info(), "region": nr,
        "series": {k: np.round(v, 1).tolist() for k, v in vraag.items()},
    }
    checks = run_checks(df, ow=ow)
    return {
        "source": source.name if isinstance(source, Path) else str(source),
        "folder": source.parent.name if isinstance(source, Path) else "",
        "meta": {k: (str(v) if not isinstance(v, (int, float)) else v) for k, v in meta.items()},
        "n_dekade": N_DEKADE,
        "year": year,
        "tolerance_mm": TOLERANCE_MM,
        "checks": [c.__dict__ for c in checks],
        "profiles": profiles,
        "open_water": open_water,
        "lhm": lhm_ref,
    }


def export(paths: list[Path], out_dir: Path) -> list[CheckResult]:
    out_dir.mkdir(parents=True, exist_ok=True)
    index, all_checks = [], []
    for p in paths:
        df, meta = read_output(p)
        ow = read_open_water(p)
        payload = to_json_payload(df, meta, p, ow)
        name = p.stem + ".json"
        (out_dir / name).write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        failed = [c for c in payload["checks"] if not c["ok"]]
        region = str(meta.get("Regio", p.stem))
        scenario = str(meta.get("Landgebruiksscenario", "?"))
        index.append({
            "file": name,
            "label": f"{region} ({scenario})",
            "region": region,
            "scenario": scenario,
            "folder": p.parent.name,
            "n_profiles": len(payload["profiles"]),
            "open_water": ow is not None,
            "lhm": payload["lhm"] is not None,
            "checks_ok": not failed,
        })
        print(f"\n{p.parent.name}/{p.name}: {len(payload['profiles'])} profiles"
              f"{', open water' if ow is not None else ''}"
              f"{', LHM demand of region ' + str(payload['lhm']['region']) if payload['lhm'] else ''} -> {out_dir / name}")
        for c in payload["checks"]:
            print(f"  [{'OK ' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
        all_checks += [CheckResult(**c) for c in payload["checks"]]
    index.sort(key=lambda d: (d["region"].lower(), d["scenario"]))
    (out_dir / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    return all_checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", nargs="*", type=Path,
                    help=f"model output files (default: {DEFAULT_INPUT_GLOB} in the newest dated folder of {DEFAULT_INPUT_DIR})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    a = ap.parse_args(argv)
    paths = a.xlsx or default_inputs()
    if not paths:
        print("No input files found.", file=sys.stderr)
        return 2
    checks = export(paths, a.out)
    n_fail = sum(not c.ok for c in checks)
    print(f"\n{'All checks passed.' if n_fail == 0 else f'{n_fail} check(s) FAILED.'}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
