"""PRELIMINARY recalculation of the water balance with a different sprinkling rule.

The model sprinkles by refilling the root zone to its capacity smax1 just before evapotranspiration.
Keeping ETa at its potential only needs the root zone to hold, before ET,

    max(critical fraction x smax1, Epot x Kc)        (ks = 1 and no exhausted storage)

This script re-runs the dekade balance of every profile with the rules reconstructed from the full
output, and with the open water bucket(s) on top, for both sprinkling rules. With rule "full" it must
reproduce the model output (checked, see ``validate``); rule "pot" gives the alternative.

Rules per dekade (reconstructed from uitvoer_volledig_*, they reproduce it to rounding):

    zone 1   S1 += P; percolation = max(0, S1 - smax1); S1 -= percolation
             capillary rise = min(max rise of the soil type, smax1 - S1, S2)
             sprinkling = max(0, target - S1)              (only on beregend_* profiles)
             ks = min(1, S1 / (crit x smax1)); ETa = min(S1, Epot.Kc x ks); tekort = Epot.Kc x ks - ETa
    zone 2   S2 += percolation + kwel + wegzijging(<0) - capillary rise
             overflow = max(0, S2 - smax2); aanvoer_peil = max(0, f x smax2 - S2)
             f = 0.8 for sprinkled profiles, 0.6 for the others (level management, '+ peil')
    open water (peilbeheerd, constant level)
             saldo = P + kwel + land discharge - E - wegzijging - (aanvoer opp + aanvoer peil)
             afvoer = max(0, saldo), extern = max(0, -saldo)

Not modelled here: flushing (doorspoeling, zero in the current output) and the niet peilbeheerd bucket
(no area in the current output); the script stops if either is present.

    python src/4-analyze/beregening_scenario.py [xlsx ...] [--out DIR]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waterbalance as wb  # noqa: E402

DEFAULT_OUT_DIR = wb.REPO / "data" / "5-visualization" / "beregening_scenario"
PEIL_FRACTION = {True: 0.8, False: 0.6}  # target of zone 2 as fraction of smax2: sprinkled / not sprinkled
RULES = {"full": "refill to smax1 (model)", "pot": "refill to max(crit x smax1, Epot x Kc)"}


def simulate_profile(g: pd.DataFrame, rule: str, max_rise: float, crit: float) -> pd.DataFrame:
    """Dekade balance of one profile (rows sorted by dekade) under a sprinkling rule; mm per dekade."""
    smax1 = max(g.voorraad1_begin_mm.max(), g.voorraad1_einde_mm.max())
    smax2 = max(g.voorraad2_begin_mm.max(), g.voorraad2_einde_mm.max())
    beheer = g.beheer.iloc[0]
    sprinkled = beheer.startswith("beregend")
    peil = bool(wb.is_peil(pd.Series([beheer])).iloc[0])
    f2 = PEIL_FRACTION[sprinkled]
    s1, s2 = g.voorraad1_begin_mm.iloc[0], g.voorraad2_begin_mm.iloc[0]
    rows = []
    for r in g.itertuples():
        b1, b2 = s1, s2
        s1 += r.neerslag_mm
        perc = max(0.0, s1 - smax1)
        s1 -= perc
        rise = min(max_rise, max(0.0, smax1 - s1), max(0.0, s2))
        s1 += rise
        irr = 0.0
        if sprinkled:
            target = smax1 if rule == "full" else min(smax1, max(crit * smax1, r.epot_x_kc_mm))
            irr = max(0.0, target - s1)
            s1 += irr
        s1_pre = s1
        ks = min(1.0, s1 / (crit * smax1)) if crit * smax1 > 0 else 1.0
        eta = min(s1, r.epot_x_kc_mm * ks)
        s1 -= eta
        s2 += perc + r.kwel_mm + r.wegzijging_mm - rise
        over = max(0.0, s2 - smax2)
        s2 -= over
        apeil = max(0.0, f2 * smax2 - s2) if peil else 0.0
        s2 += apeil
        rows.append((r.dekade, b1, s1_pre, s1, b2, s2, perc, rise, irr, eta, r.epot_x_kc_mm * ks - eta, ks, over, apeil))
    out = pd.DataFrame(rows, columns=["dekade", "voorraad1_begin", "voorraad1_voor_et", "voorraad1_einde",
                                      "voorraad2_begin", "voorraad2_einde", "percolatie", "capillaire_opstijging",
                                      "beregening", "eta", "tekort_vocht", "ks", "overstort2", "aanvoer_peil"])
    src = "aanvoer_gw" if beheer.startswith("beregend_gw") else "aanvoer_opp"
    out["aanvoer_opp"] = out.beregening if src == "aanvoer_opp" else 0.0
    out["aanvoer_gw"] = out.beregening if src == "aanvoer_gw" else 0.0
    for c in ["neerslag", "epot_x_kc", "kwel", "wegzijging"]:
        out[c] = g[f"{c}_mm"].to_numpy()
    out["water_afgevoerd"] = out.overstort2
    return out


def simulate(df: pd.DataFrame, ow: pd.DataFrame | None, rule: str) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """All profiles (long table, mm and m3) and the open water bucket (m3 per dekade)."""
    if (df.doorspoeling_mm.abs() > 0).any():
        sys.exit("doorspoeling is not zero: flushing is not part of this recalculation")
    max_rise = df.groupby("bodemtype").capillaire_opstijging_mm.max()
    crit = wb.critical_fraction(df)
    parts = []
    for pid, g in df.sort_values(["profiel", "dekade"]).groupby("profiel", sort=False):
        s = simulate_profile(g, rule, float(max_rise[g.bodemtype.iloc[0]]), float(crit[pid]))
        first = g.iloc[0]
        s.insert(0, "profiel", pid)
        for c in ["bodemtype", "landgebruik", "beheer", "oppervlak_m2"]:
            s[c] = first[c]
        parts.append(s)
    land = pd.concat(parts, ignore_index=True)
    bucket = None
    if ow is not None:
        if (ow[ow.klasse != "peilbeheerd"].oppervlak_m2 > 0).any():
            sys.exit("niet peilbeheerd open water present: not part of this recalculation")
        o = ow[ow.klasse == "peilbeheerd"].set_index("dekade").sort_index()
        m3 = lambda c: (land[c] * land.oppervlak_m2 / 1000).groupby(land.dekade).sum()  # noqa: E731
        bucket = pd.DataFrame({
            "neerslag": o.neerslag_m3, "kwel": o.kwel_m3, "verdamping": o.verdamping_m3, "wegzijging": o.wegzijging_m3,
            "instroom_land": m3("water_afgevoerd"), "onttrekking_land": m3("aanvoer_opp") + m3("aanvoer_peil"),
        })
        saldo = (bucket.neerslag + bucket.kwel + bucket.instroom_land
                 - bucket.verdamping - bucket.wegzijging - bucket.onttrekking_land)
        bucket["afvoer"], bucket["extern"] = saldo.clip(lower=0), (-saldo).clip(lower=0)
    return land, bucket


def validate(df: pd.DataFrame, ow: pd.DataFrame | None, land: pd.DataFrame, bucket: pd.DataFrame | None) -> float:
    """Largest difference between the 'full' recalculation and the model output (mm, or m3 for open water)."""
    m = df.sort_values(["profiel", "dekade"]).reset_index(drop=True)
    land = land.sort_values(["profiel", "dekade"]).reset_index(drop=True)
    cols = ["voorraad1_einde", "voorraad2_einde", "percolatie", "capillaire_opstijging", "beregening",
            "aanvoer_opp", "aanvoer_gw", "eta", "tekort_vocht", "overstort2", "aanvoer_peil"]
    err = max(float((land[c] - m[f"{c}_mm"]).abs().max()) for c in cols)
    if bucket is not None:
        o = ow[ow.klasse == "peilbeheerd"].set_index("dekade").sort_index()
        err_ow = max(float((bucket[c] - o[f"{c}_m3"]).abs().max()) / max(float(o[f"{c}_m3"].abs().max()), 1.0)
                     for c in ["afvoer", "extern", "instroom_land", "onttrekking_land"])
        err = max(err, err_ow)
    return err


def totals(land: pd.DataFrame, bucket: pd.DataFrame | None) -> dict:
    """Annual totals in Mm3."""
    v = lambda c: float((land[c] * land.oppervlak_m2).sum() / 1e9)  # noqa: E731
    t = {"beregening": v("beregening"), "aanvoer_opp": v("aanvoer_opp"), "aanvoer_gw": v("aanvoer_gw"),
         "aanvoer_peil": v("aanvoer_peil"), "eta": v("eta"), "epot_x_kc": v("epot_x_kc"),
         "tekort_vocht": v("tekort_vocht"), "percolatie": v("percolatie"),
         "capillaire_opstijging": v("capillaire_opstijging"), "overstort2": v("overstort2")}
    if bucket is not None:
        t["onttrekking_open_water"] = float(bucket.onttrekking_land.sum() / 1e6)
        t["extern"] = float(bucket.extern.sum() / 1e6)
        t["afvoer_regio"] = float(bucket.afvoer.sum() / 1e6)
    t["van_buiten_regio"] = t["aanvoer_gw"] + t.get("extern", 0.0)
    return t


LABELS = {
    "beregening": "Sprinkling, total", "aanvoer_opp": "  from surface water", "aanvoer_gw": "  from groundwater",
    "aanvoer_peil": "Level-management supply to zone 2", "eta": "ETa", "epot_x_kc": "Potential ET (Epot x Kc)",
    "tekort_vocht": "ET deficit (storage exhausted)", "percolatie": "Percolation zone 1 -> 2",
    "capillaire_opstijging": "Capillary rise", "overstort2": "Overflow zone 2 -> open water",
    "onttrekking_open_water": "Withdrawal from open water (opp + peil)", "extern": "Inlet from outside (extern)",
    "afvoer_regio": "Discharge out of the region", "van_buiten_regio": "Water from outside (GW + extern)",
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", nargs="*", type=Path, help="full output files (default: newest dated folder)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    a = ap.parse_args(argv)
    paths = a.xlsx or wb.default_inputs()
    if not paths:
        print("No input files found.", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    summary, per_profile = [], []
    for p in paths:
        df, meta = wb.read_output(p)
        ow = wb.read_open_water(p)
        region = str(meta.get("Regio", p.stem))
        res = {rule: simulate(df, ow, rule) for rule in RULES}
        err = validate(df, ow, *res["full"])
        print(f"\n{region}: recalculation with the model rule reproduces the output to {err:.2g} "
              f"(mm; open water relative) -> {'OK' if err < 1e-6 else 'NOT REPRODUCED'}")
        if err >= 1e-6:
            return 1
        t = {rule: totals(*res[rule]) for rule in RULES}
        print(f"  {'Mm3 per year':42s} {'model rule':>11s} {'pot. ET':>9s} {'change':>9s}")
        for k, lbl in LABELS.items():
            if k in t["full"]:
                f, q = t["full"][k], t["pot"][k]
                pct = f"{100 * (q - f) / f:+.0f}%" if abs(f) > 1e-9 else ""
                print(f"  {lbl:42s} {f:11.2f} {q:9.2f} {q - f:+9.2f} {pct:>6s}")
                summary.append({"regio": region, "term": k, "label": lbl.strip(), "model_rule_Mm3": f,
                                "pot_et_rule_Mm3": q, "change_Mm3": q - f})
        for rule, (land, _) in res.items():
            land.to_csv(a.out / f"{p.stem}_{rule}.csv", index=False)
        g = {rule: res[rule][0].assign(V=lambda d: d.beregening * d.oppervlak_m2 / 1e9)
             .groupby(["profiel", "bodemtype", "landgebruik", "beheer", "oppervlak_m2"])
             .agg(beregening_mm=("beregening", "sum"), beregening_Mm3=("V", "sum")) for rule in RULES}
        pp = g["full"].join(g["pot"], lsuffix="_model", rsuffix="_pot").reset_index()
        pp = pp[pp.beregening_mm_model > 0].assign(regio=region)
        per_profile.append(pp)
    pd.DataFrame(summary).to_csv(a.out / "summary.csv", index=False)
    pp = pd.concat(per_profile, ignore_index=True)
    pp["change_%"] = 100 * (pp.beregening_mm_pot / pp.beregening_mm_model - 1)
    pp.sort_values("beregening_Mm3_model", ascending=False).to_csv(a.out / "per_profile.csv", index=False)
    print(f"\nTables: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
