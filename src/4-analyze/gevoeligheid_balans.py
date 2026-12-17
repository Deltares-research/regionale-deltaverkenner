"""Read the peil x capillary-rise sensitivity workbooks of all regions and export their water balances for the app.

A delivery (``data/4-output/YYYYMMDD``) holds one workbook per region, ``gevoeligheid_peil_capillair_<Regio>.xlsx``
(loose, or in a zip such as ``gevoeligheid_alle_regios.zip``), and a summary workbook
``overzicht_gevoeligheid_peil_capillair_alle_regios.xlsx``. Each region workbook has 27 cases:

    G01-G24  streefpeil_fractie 0.2 ... 1.0 (all '+ peil' management types) x factor 1.0 / 1.2 / 1.5 on
             max_capillaire_opstijging
    R1-R3    the region's own streefpeil_fractie values (0.6 / 0.8 / 0.8) x factor 1.0 / 1.2 / 1.5

and per case and dekade the raw output in m3 (sheet ``Dekade_uitvoer``). The output has no kwel, wegzijging or
storage of the land, so the export adds the seepage per dekade and closes three balances per case and dekade:

    land        P + kwel + beregening opp + beregening GW + peil + doorspoeling
                  = ETa + afvoer land + |wegzijging| + dS land
    open water  P + kwel + instroom uit land + extern
                  = E + |wegzijging| + naar land (beregening opp + peil + doorspoeling) + afvoer regio + dS open water
    region      the sum (the internal exchange land <-> open water cancels)

Kwel and wegzijging are the region's input series (mm per dekade, equal for land and open water), times the area.
Kwel per dekade = open water kwel / open water area (exact: the totals equal sheet Parameters H). Wegzijging per
dekade comes from the open water as well when all open water is under level management; the bucket without level
management stops losing water when it is empty, so for those regions the input series is taken from the export
of the region app (``regiobalans.json``, the same input columns), checked against the totals of Parameters H.

The open water outflow to the land is the land's intake (opp + peil + doorspoeling), not the sheet column
'onttrekking voor land': when the bucket without level management is empty, part of the intake is not booked as a
withdrawal but enters through 'extern' (the column definition: water let in from outside or missing for the
withdrawal). With the intake, dS open water is the storage change of that bucket, which stays between empty and full.

Run as a script to export JSON for the app (``data/5-visualization/gevoeligheid_balans/gevoeligheid_balans.json``):

    python src/4-analyze/gevoeligheid_balans.py [FOLDER] [--out DIR]
"""

from __future__ import annotations

import argparse
import io
import json
import math
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model_output  # noqa: E402

REPO = model_output.REPO
DEFAULT_OUT_DIR = REPO / "data" / "5-visualization" / "gevoeligheid_balans"
OUT_NAME = "gevoeligheid_balans.json"
REGIOBALANS_JSON = REPO / "data" / "5-visualization" / "regiobalans" / "regiobalans.json"
N_DEKADE = 36
FILE_RE = re.compile(r"^gevoeligheid_peil_capillair_([A-Za-z]+\d*)\.xlsx$")
OVERVIEW_RE = re.compile(r"^overzicht_gevoeligheid_peil_capillair.*\.xlsx$")

# columns D:T of Dekade_uitvoer (m3 per dekade) -> key
COLUMNS = {
    "Neerslag land": "p",
    "ETa land": "eta",
    "Epot x Kc land (potentieel)": "epot",
    "Tekort vocht (vraag niet gedekt)": "tekort",
    "Aanvoer opp (beregening)": "ber_opp",
    "Peilaanvulling land (zone 2)": "peil",
    "Aanvoer GW (beregening)": "ber_gw",
    "Doorspoeling": "door",
    "Afvoer uit land": "afv_land",
    "Open water: neerslag": "ow_p",
    "Open water: kwel": "ow_kwel",
    "Open water: instroom uit land": "ow_in",
    "Open water: verdamping": "ow_e",
    "Open water: wegzijging": "ow_wegz",
    "Open water: onttrekking voor land": "ow_ont",
    "Open water: extern (inlaat/tekort)": "extern",
    "Afvoer regio": "afv_regio",
}
# series kept per case in the export (ow_in = afv_land and ow_ont are checked, not exported)
EXPORT = ["p", "eta", "epot", "tekort", "ber_opp", "peil", "ber_gw", "door", "afv_land",
          "ow_p", "ow_kwel", "ow_e", "ow_wegz", "extern", "afv_regio"]
# Resultaten_jaar / _zomer columns E:R
RESULT_COLUMNS = ["extern", "ber_gw", "door", "buiten", "peil", "ber_opp", "eta", "ow_e", "et_tot",
                  "epot", "eta_pct", "tekort", "afv_land", "afv_regio"]
OW_DEPTH_NP_M = 0.3  # ow_diepte_niet_peil_mm (sheet Parameters, F): checked per workbook
TOL_M3 = 1.0
TOL_MM = 0.15  # Parameters H is rounded to 0.1 mm


@dataclass
class CheckResult:
    regio: str
    name: str
    ok: bool
    detail: str
    severity: str = "error"  # error | warning | info


def region_number(name: str) -> int | None:
    m = re.fullmatch(r"Deelregio(\d+)", name)
    return int(m.group(1)) if m else None


def region_sort(name: str):
    n = region_number(name)
    return (n is None, n or 0, name)


# ------------------------------------------------------------------------------------------------ inputs
def has_sensitivity(folder: Path) -> bool:
    return any(FILE_RE.match(p.name) for p in folder.glob("*.xlsx")) or any(
        any(FILE_RE.match(Path(n).name) for n in zipfile.ZipFile(z).namelist()) for z in folder.glob("gevoeligheid*.zip"))


def latest_folder(root: Path = model_output.OUTPUT_ROOT) -> Path | None:
    for folder in reversed(model_output.output_folders(root)):
        if has_sensitivity(folder):
            return folder
    return None


def workbook_sources(folder: Path) -> dict[str, tuple[str, bytes | Path]]:
    """Region -> (label, workbook bytes or path); loose files override the zip."""
    out: dict[str, tuple[str, bytes | Path]] = {}
    for z in sorted(folder.glob("gevoeligheid*.zip")):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                m = FILE_RE.match(Path(n).name)
                if m:
                    out[m.group(1)] = (f"{z.name}/{Path(n).name}", zf.read(n))
    for p in sorted(folder.glob("*.xlsx")):
        m = FILE_RE.match(p.name)
        if m and not p.name.startswith("~$"):
            out[m.group(1)] = (p.name, p)
    return dict(sorted(out.items(), key=lambda kv: region_sort(kv[0])))


def _open(src: bytes | Path):
    return load_workbook(io.BytesIO(src) if isinstance(src, bytes) else src, read_only=True, data_only=True)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def read_region(region: str, label: str, src: bytes | Path) -> dict:
    """One region workbook: cases, dekade output (m3), parameters, checks against its own caches and control sheet."""
    wb = _open(src)
    checks: list[CheckResult] = []
    add = lambda name, ok, detail, sev="error": checks.append(CheckResult(region, name, bool(ok), detail, sev))  # noqa: E731
    try:
        prm = [r for r in wb["Parameters"].iter_rows(values_only=True)]
        args = {r[0]: r[1] for r in prm if isinstance(r[0], str) and r[1] is not None}
        summer = (args.get("eerste dekade zomerhalfjaar"), args.get("laatste dekade zomerhalfjaar"))
        if not all(isinstance(x, int) for x in summer) or not 1 <= summer[0] <= summer[1] <= N_DEKADE:
            raise ValueError(f"{label}: invalid summer half-year {summer}")
        if args.get("regio") != region:
            raise ValueError(f"{label}: Parameters 'regio' is {args.get('regio')!r}, file name says {region!r}")
        algemeen = {r[0]: r[1] for r in prm if isinstance(r[0], str) and len(r) > 3 and isinstance(r[3], str)}
        if algemeen.get("cap_koppeling_zone2") != 0:
            raise ValueError(f"{label}: cap_koppeling_zone2 = {algemeen.get('cap_koppeling_zone2')!r}, expected 0")
        meta = {k: args.get(k) for k in ["landgebruik_scenario", "scen_neerslag", "scen_potverdamping", "scen_kwel",
                                          "scen_wegzijging", "gemaakt op"]}
        meta.update({k: algemeen.get(k) for k in ["beregening_regel", "cap_koppeling_zone2", "ow_verdampingsfactor",
                                                   "ow_diepte_niet_peil_mm", "ow_s0_niet_peil_fractie", "kritische_fractie"]})
        # Parameters E: own streefpeil_fractie per '+ peil' management type
        own, sec = {}, None
        for r in prm:
            if isinstance(r[0], str) and re.match(r"^[A-Z]\. ", r[0]):
                sec = r[0][0]
            elif sec == "E" and isinstance(r[0], str) and r[0].endswith("+ peil") and _num(r[1]):
                own[r[0]] = float(r[1])
        if not own:
            raise ValueError(f"{label}: own streefpeil_fractie values (Parameters E) not found")
        # Parameters H: totals of the input series (mm, year / summer / winter)
        H = {}
        for r in prm:
            if r[0] in ("neerslag", "kwel", "wegzijging") and _num(r[1]):
                H[r[0]] = tuple(float(x) for x in r[1:4])
        if set(H) != {"neerslag", "kwel", "wegzijging"}:
            raise ValueError(f"{label}: totals of neerslag/kwel/wegzijging (Parameters H) not found")

        cases: dict[str, dict] = {}
        for r in wb["Cases"].iter_rows(min_row=2, values_only=True):
            cid = r[0]
            if not cid:
                continue
            if not re.fullmatch(r"[GR]\d{1,2}", str(cid)) or cid in cases or not _num(r[3]):
                raise ValueError(f"{label}: invalid or duplicate case {cid!r}")
            grid = str(r[1]).startswith("raster")
            if grid and not _num(r[2]):
                raise ValueError(f"{label}: grid case {cid} has no streefpeil_fractie")
            cases[cid] = {"id": cid, "fraction": float(r[2]) if grid else None, "factor": float(r[3]),
                          "cap": [x for x in r[4:9]], "m3": {k: np.full(N_DEKADE, np.nan) for k in COLUMNS.values()}}

        rows = wb["Dekade_uitvoer"].iter_rows(values_only=True)
        header = next(rows)
        cols = [COLUMNS.get(h) for h in header[3:]]
        if set(c for c in cols if c) != set(COLUMNS.values()):
            raise ValueError(f"{label}: Dekade_uitvoer columns {header[3:]} do not match the expected ones")
        for r in rows:
            if not r[0]:
                continue
            cid, d = r[0], r[1]
            if cid not in cases or not isinstance(d, int) or not 1 <= d <= N_DEKADE:
                raise ValueError(f"{label}: unknown case or dekade in Dekade_uitvoer: {cid!r}, {d!r}")
            for k, v in zip(cols, r[3:]):
                if not k:
                    continue
                if not _num(v):
                    raise ValueError(f"{label}: missing or non-numeric {k} for {cid}, dekade {d}")
                if not np.isnan(cases[cid]["m3"][k][d - 1]):
                    raise ValueError(f"{label}: duplicate dekade {d} for {cid}")
                cases[cid]["m3"][k][d - 1] = float(v)
        for c in cases.values():
            if any(np.isnan(a).any() for a in c["m3"].values()):
                raise ValueError(f"{label}: {c['id']} does not have all 36 dekaden")

        grid = [c for c in cases.values() if c["fraction"] is not None]
        fr = sorted({c["fraction"] for c in grid})
        fa = sorted({c["factor"] for c in grid})
        own_cases = sorted((c for c in cases.values() if c["fraction"] is None), key=lambda c: c["factor"])
        full = len(grid) == len(fr) * len(fa) == len({(c["fraction"], c["factor"]) for c in grid})
        add("cases: complete grid fraction x factor plus own-value cases",
            full and [c["factor"] for c in own_cases] == fa,
            f"{len(grid)} grid cases ({len(fr)} fractions x {len(fa)} factors), own: {', '.join(c['id'] for c in own_cases)}")

        # cached results (formulas on Dekade_uitvoer) must match the recomputation, when Excel stored them
        sm = slice(summer[0] - 1, summer[1])
        for sheet, sl in (("Resultaten_jaar", slice(None)), ("Resultaten_zomer", sm)):
            worst, n = 0.0, 0
            for r in wb[sheet].iter_rows(min_row=3, values_only=True):
                if r[0] not in cases:
                    continue
                t = totals(cases[r[0]]["m3"], sl)
                for k, cached in zip(RESULT_COLUMNS, r[4:18]):
                    if _num(cached):
                        n += 1
                        scale = 1 if k == "eta_pct" else 1e6
                        worst = max(worst, abs(t[k] - cached * scale) / (1e6 if scale == 1e6 else 1))
            add(f"{sheet}: cached values = recomputed from Dekade_uitvoer", n == 0 or worst < 1e-5,
                f"{n} cached values, max diff {worst:.2g} {'Mm3' if n else ''}".strip() if n else "no cached values (recomputed)",
                "error" if n else "info")
        # control sheet of the workbook: python = workbook and both balances close
        ctl = [r for r in wb["Controle"].iter_rows(min_row=2, values_only=True) if r[0] in cases]
        bad = [r[0] for r in ctl if not (r[10] == "ja" and r[11] == "ja")]
        add("sheet Controle: land and open water balance close (per the model run)", len(ctl) == len(cases) and not bad,
            f"{len(ctl)} cases" + (f", not closed: {', '.join(bad)}" if bad else ""))
        return {"region": region, "label": label, "summer": list(summer), "meta": meta, "own": own, "H": H,
                "cases": cases, "fractions": fr, "factors": fa, "checks": checks}
    finally:
        wb.close()


def totals(m3: dict[str, np.ndarray], sl=slice(None)) -> dict[str, float]:
    """The workbook's Resultaten columns (m3; eta_pct in %) for a period."""
    t = {k: float(np.sum(v[sl])) for k, v in m3.items()}
    t["buiten"] = t["extern"] + t["ber_gw"] + t["door"]
    t["et_tot"] = t["eta"] + t["ow_e"]
    t["eta_pct"] = 100 * t["eta"] / t["epot"] if t["epot"] else 0.0
    return t


def read_overview(folder: Path) -> dict | None:
    """Sheet Basis (areas, own-value results) and Streefpeil (extern per fraction) of the summary workbook."""
    files = [p for p in folder.glob("*.xlsx") if OVERVIEW_RE.match(p.name)]
    if not files:
        return None
    wb = load_workbook(files[0], read_only=True, data_only=True)
    try:
        basis = {}
        for r in wb["Basis"].iter_rows(min_row=3, values_only=True):
            if isinstance(r[0], str) and _num(r[1]) and not r[0].lower().startswith("som"):
                basis[r[0]] = {"land": r[1], "peil_frac": r[2], "ow_peil": r[3] or 0.0, "ow_np": r[4] or 0.0,
                               "excluded": r[5] or 0.0, "beregening": r[6], "peil": r[7], "extern": r[8], "buiten": r[9],
                               "eta": r[10], "epot": r[11], "afv_regio": r[13]}
        streef, fr = {}, None
        for r in wb["Streefpeil"].iter_rows(values_only=True):
            if isinstance(r[0], str) and r[0].startswith("Extern open water"):
                streef, fr = {}, None
                continue
            if r[0] == "regio" and fr is None:
                fr = [float(str(x).replace(",", ".")) for x in r[1:] if x and re.fullmatch(r"[\d,.]+", str(x))]
                continue
            if fr and isinstance(r[0], str) and _num(r[1]):
                streef[r[0]] = dict(zip(fr, r[1:1 + len(fr)]))
            if fr and r[0] is None:
                break
        return {"file": files[0].name, "basis": basis, "extern_by_fraction": streef}
    finally:
        wb.close()


def regiobalans_seepage(path: Path = REGIOBALANS_JSON) -> dict[str, dict]:
    """Input series kwel / wegzijging (mm per dekade, wegzijging negative) per deelregio from the region app export."""
    if not path.exists():
        return {}
    d = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for r in d["regions"]:
        if r.get("scenario", "baseline") == "baseline":
            out[r["regio"]] = {"kwel": np.array(r["series"]["kwel"], float), "wegz": np.array(r["series"]["wegzijging"], float),
                               "scen_kwel": r["meta"].get("Scenario kwel"), "scen_wegz": r["meta"].get("Scenario wegzijging"),
                               "source": r.get("source")}
    return out


def regiobalans_map(path: Path = REGIOBALANS_JSON) -> tuple[dict | None, dict[str, str]]:
    if not path.exists():
        return None, {}
    d = json.loads(path.read_text(encoding="utf-8"))
    return d.get("map"), {r["regio"]: r["naam"] for r in d["regions"]}


# ------------------------------------------------------------------------------------------ the balances
def seasons(summer):
    yr = np.ones(N_DEKADE, bool)
    sm = np.zeros(N_DEKADE, bool)
    sm[summer[0] - 1:summer[1]] = True
    return {"year": yr, "summer": sm, "winter": ~sm}


def build_region(rw: dict, ov: dict | None, seep: dict[str, dict]) -> dict:
    """Areas, seepage series and balance checks for one region (adds to rw['checks'])."""
    region, checks = rw["region"], rw["checks"]
    add = lambda name, ok, detail, sev="error": checks.append(CheckResult(region, name, bool(ok), detail, sev))  # noqa: E731
    H, S = rw["H"], seasons(rw["summer"])
    ref = rw["cases"]["R1"]["m3"]
    hp = H["neerslag"][0]

    # areas: summary workbook (sheet Basis), checked against precipitation / mm; else derived from it
    b = (ov or {}).get("basis", {}).get(region)
    a_land_p = ref["p"].sum() / (hp * 1e-3) / 1e6 if hp else 0.0  # km2
    a_ow_p = ref["ow_p"].sum() / (hp * 1e-3) / 1e6 if hp else 0.0
    if b:
        area = {k: float(b[k]) for k in ["land", "ow_peil", "ow_np", "excluded"]}
        area["peil_frac"] = float(b["peil_frac"] or 0.0)
        add("land area (Basis) = P land / P (Parameters H)", abs(area["land"] - a_land_p) <= 0.002 * area["land"] + 0.05,
            f"Basis {area['land']:.2f} km2, from P {a_land_p:.2f} km2")
        add("open water area (Basis) = P open water / P (Parameters H)",
            abs(area["ow_peil"] + area["ow_np"] - a_ow_p) <= 0.002 * a_ow_p + 0.05,
            f"Basis {area['ow_peil'] + area['ow_np']:.3f} km2, from P {a_ow_p:.3f} km2")
    else:
        area = {"land": a_land_p, "ow_peil": a_ow_p, "ow_np": 0.0, "excluded": 0.0, "peil_frac": None}
        add("areas from the summary workbook", False, "summary workbook (sheet Basis) missing: areas derived from P; "
            "the open water without level management is unknown", "warning")
    A_l, A_ow, A_np = area["land"] * 1e6, (area["ow_peil"] + area["ow_np"]) * 1e6, area["ow_np"] * 1e6

    # seepage per dekade (mm)
    src_w = None
    if A_ow > 0:
        kwel = ref["ow_kwel"] / A_ow * 1e3
        src_k = "open water kwel / open water area"
    else:
        kwel, src_k = None, None
    if A_ow > 0 and A_np == 0:
        wegz = -ref["ow_wegz"] / A_ow * 1e3
        src_w = "open water wegzijging / open water area (all open water under level management)"
    else:
        wegz = None
    rb = seep.get(region)
    if rb is not None:
        if kwel is None:
            kwel, src_k = rb["kwel"], f"regiobalans.json ({rb['source']})"
        if wegz is None:
            wegz, src_w = rb["wegz"], f"regiobalans.json ({rb['source']}): the open water without level management limits its wegzijging"
        else:
            add("wegzijging per dekade: open water = region app input series", np.allclose(wegz, rb["wegz"], atol=0.02),
                f"max diff {np.max(np.abs(wegz - rb['wegz'])):.3f} mm", "warning")
    if kwel is None or wegz is None:
        raise ValueError(f"{region}: no kwel/wegzijging series per dekade (no open water under level management and "
                         f"no regiobalans.json entry); export the region app first")
    for name, arr, h in (("kwel", kwel, H["kwel"]), ("wegzijging", wegz, H["wegzijging"])):
        got = [float(arr[S[p]].sum()) for p in ("year", "summer", "winter")]
        add(f"{name} per dekade: totals = Parameters H (year, summer, winter)",
            all(abs(g - x) <= TOL_MM for g, x in zip(got, h)),
            f"{' / '.join(f'{g:.1f}' for g in got)} mm vs {' / '.join(f'{x:.1f}' for x in h)} mm; source: "
            + (src_k if name == "kwel" else src_w))

    kwel_l, wegz_l = kwel * A_l / 1e3, -wegz * A_l / 1e3  # m3, wegz positive (outflow)
    max_np = A_np * OW_DEPTH_NP_M
    worst = {"ow_in": 0.0, "ow_ext": 0.0, "ow_store": 0.0, "kwel_ow": 0.0, "const": 0.0}
    gaps = []
    for c in rw["cases"].values():
        m = c["m3"]
        worst["ow_in"] = max(worst["ow_in"], float(np.max(np.abs(m["ow_in"] - m["afv_land"]))))
        to_land = m["ber_opp"] + m["peil"] + m["door"]
        gap = to_land - m["ow_ont"]
        gaps.append((c["id"], float(gap.sum())))
        ds_ow = m["ow_p"] + m["ow_kwel"] + m["ow_in"] + m["extern"] - m["ow_e"] - m["ow_wegz"] - to_land - m["afv_regio"]
        s = np.cumsum(ds_ow)
        worst["ow_store"] = max(worst["ow_store"], float(max(-s.min(), s.max() - max_np, 0.0)))
        worst["ow_ext"] = max(worst["ow_ext"], float(np.max(np.minimum(m["extern"] - np.maximum(gap, 0), 0) * -1)))
        if A_ow:
            worst["kwel_ow"] = max(worst["kwel_ow"], float(np.max(np.abs(m["ow_kwel"] - kwel * A_ow / 1e3))))
        for k in ("p", "ow_p", "epot"):
            worst["const"] = max(worst["const"], float(np.max(np.abs(m[k] - ref[k]))))
    add("open water: instroom uit land = afvoer uit land", worst["ow_in"] <= TOL_M3, f"max diff {worst['ow_in']:.2g} m3")
    add("open water kwel = kwel series x open water area (all cases)", worst["kwel_ow"] <= max(TOL_M3, 1e-6 * A_ow),
        f"max diff {worst['kwel_ow']:.3g} m3")
    add("P, P open water and Epot x Kc equal in all cases", worst["const"] <= TOL_M3, f"max diff {worst['const']:.2g} m3")
    add(f"open water storage between empty and full (0 .. {OW_DEPTH_NP_M * 1e3:.0f} mm x {area['ow_np']:.2f} km2 without level management)",
        worst["ow_store"] <= max(10.0, 1e-6 * max_np), f"max excess {worst['ow_store']:.3g} m3")
    gmax = max(abs(g) for _, g in gaps)
    add("land intake from open water (opp + peil + doorspoeling) booked as 'onttrekking voor land'", gmax <= 1e3,
        "equal" if gmax <= 1e3 else
        f"up to {gmax / 1e6:.3f} Mm3/yr not booked as withdrawal: supplied through 'extern' when the open water without "
        f"level management is empty (the app uses the intake)", "info")
    add("'extern' covers the unbooked intake in every dekade", worst["ow_ext"] <= TOL_M3, f"max shortfall {worst['ow_ext']:.2g} m3",
        "warning")
    if rw["meta"].get("ow_diepte_niet_peil_mm") not in (None, OW_DEPTH_NP_M * 1e3):
        add("ow_diepte_niet_peil_mm", False, f"{rw['meta']['ow_diepte_niet_peil_mm']} mm, the storage check assumes "
            f"{OW_DEPTH_NP_M * 1e3:.0f}", "warning")

    # summary workbook: own-value results (R1) and extern per fraction (factor 1.0)
    if b:
        t = totals(ref)
        pairs = {"beregening": t["ber_opp"] + t["ber_gw"], "peil": t["peil"], "extern": t["extern"], "buiten": t["buiten"],
                 "eta": t["eta"], "epot": t["epot"], "afv_regio": t["afv_regio"]}
        d = max(abs(v / 1e6 - float(b[k] or 0)) for k, v in pairs.items())
        add("summary workbook (Basis) = R1 of the region workbook", d < 1e-5, f"max diff {d:.2g} Mm3")
    ext = (ov or {}).get("extern_by_fraction", {}).get(region)
    if ext:
        d = 0.0
        for c in rw["cases"].values():
            if c["fraction"] is not None and c["factor"] == 1.0 and c["fraction"] in ext:
                d = max(d, abs(c["m3"]["extern"].sum() / 1e6 - float(ext[c["fraction"]])))
        add("summary workbook (Streefpeil) = extern per fraction (factor 1.0)", d < 1e-5, f"max diff {d:.2g} Mm3")
    return {"area": area, "kwel_mm": kwel, "wegz_mm": wegz, "kwel_m3": kwel_l, "wegz_m3": wegz_l,
            "ow_np_max_m3": max_np, "seepage_source": {"kwel": src_k, "wegzijging": src_w}}


def land_storage(m3: dict[str, np.ndarray], kwel_m3, wegz_m3) -> np.ndarray:
    return (m3["p"] + kwel_m3 + m3["ber_opp"] + m3["ber_gw"] + m3["peil"] + m3["door"]
            - m3["eta"] - m3["afv_land"] - wegz_m3)


# ---------------------------------------------------------------------------------------------- export
def to_payload(folder: Path, regions: list[dict], ov: dict | None, map_: dict | None, names: dict) -> dict:
    rnd = lambda a, n=5: [round(float(x), n) for x in np.asarray(a, float)]  # noqa: E731
    out, checks = [], []
    fr = regions[0]["fractions"]
    fa = regions[0]["factors"]
    summer = regions[0]["summer"]
    for rw in regions:
        if rw["fractions"] != fr or rw["factors"] != fa or rw["summer"] != summer:
            rw["checks"].append(CheckResult(rw["region"], "same grid and summer half-year as the other regions", False,
                                            f"{rw['fractions']} x {rw['factors']}, summer {rw['summer']}"))
        x = rw["x"]
        cases = {}
        for c in rw["cases"].values():
            s = {k: rnd(c["m3"][k] / 1e6) for k in EXPORT}
            cases[c["id"]] = {"fraction": c["fraction"], "factor": c["factor"], "s": s}
        out.append({
            "key": rw["region"], "nummer": region_number(rw["region"]), "naam": names.get(rw["region"], rw["region"]),
            "file": rw["label"], "area_km2": x["area"], "own": rw["own"], "meta": rw["meta"],
            "kwel_mm": rnd(x["kwel_mm"], 3), "wegz_mm": rnd(x["wegz_mm"], 3),
            "kwel": rnd(x["kwel_m3"] / 1e6), "wegz": rnd(x["wegz_m3"] / 1e6),
            "ow_np_max": round(x["ow_np_max_m3"] / 1e6, 5), "seepage_source": x["seepage_source"],
            "cases": cases,
        })
        checks += [c.__dict__ for c in rw["checks"]]
    return {
        "folder": folder.name, "overview": (ov or {}).get("file"), "n_dekade": N_DEKADE, "summer": summer,
        "fractions": fr, "factors": fa, "regions": out, "map": map_, "checks": checks,
    }


def export(folder: Path, out_dir: Path) -> list[dict]:
    srcs = workbook_sources(folder)
    if not srcs:
        raise FileNotFoundError(f"no sensitivity workbooks in {folder}")
    ov = read_overview(folder)
    seep = regiobalans_seepage()
    map_, names = regiobalans_map()
    regions = []
    for region, (label, src) in srcs.items():
        rw = read_region(region, label, src)
        rw["x"] = build_region(rw, ov, seep)
        regions.append(rw)
    payload = to_payload(folder, regions, ov, map_, names)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / OUT_NAME
    target.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{folder.name}: {len(regions)} regions, {sum(len(r['cases']) for r in regions)} cases"
          f"{', summary ' + ov['file'] if ov else ', no summary workbook'}")
    for c in payload["checks"]:
        if not c["ok"] and c["severity"] != "info":
            print(f"  {'FAIL' if c['severity'] == 'error' else 'WARN'} {c['regio']}: {c['name']} - {c['detail']}")
    print(f"-> {target} ({target.stat().st_size / 1e6:.2f} MB)")
    return payload["checks"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", type=Path, help="delivery folder (default: newest data/4-output/YYYYMMDD with sensitivity workbooks)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    a = ap.parse_args(argv)
    folder = a.folder or latest_folder()
    if folder is None:
        print("No sensitivity workbooks found.", file=sys.stderr)
        return 2
    checks = export(folder, a.out)
    n_err = sum(not c["ok"] and c["severity"] == "error" for c in checks)
    print("All checks passed." if not n_err else f"{n_err} check(s) FAILED.")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
