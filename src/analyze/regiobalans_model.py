"""Land use scenarios for the regional water balance app: build them, run the model, summarise per region.

The app (``src/apps/regiobalans_app``) runs the model through ``serve.py``; this module does the work:

* ``baseline_rows(regio)``: the baseline land use of a region, one row per soil type x land use x management
  (sheet Landgebruik of ``LandgebruiksOppervlaktes_peil.xlsx``).
* ``apply_changes(rows, changes)``: a land use scenario from a list of changes (below).
* ``run_entry(regio, ...)``: run the model and return the region in the format of the app
  (``regiobalans.region_entry``), with the model's own open water terms instead of the provisional estimate.

A change moves a share of the area of one land use (``from``) to another (``to``), on one soil type or on all
(``soil`` empty). ``share`` is a fraction of the baseline area of ``from`` on that soil type. The six management
forms are niet beheerd, beregend_opp, beregend_gw, each with or without '+ peil'. The management of the moved area:

* ``target`` (implicit): the current management of ``to`` in the region: its baseline area split over the six
  forms on that soil type, else on all soil types of the region; if ``to`` does not occur in the region, the
  level management share of the moved area is kept, without sprinkling.
* ``keep``: the moved area keeps its forms.
* ``custom`` (explicit): ``sprinkled`` (fraction sprinkled), ``groundwater`` (fraction of the sprinkled area
  sprinkled from groundwater) and ``peil`` (fraction with level management), applied independently.

``from`` equal to ``to`` changes only the management (e.g. no sprinkling on half of the grass: share 0.5, custom
with sprinkled 0). Land uses that are not computed as a soil profile (open water, excluded) are never sprinkled:
their sprinkled forms fall back to the same level management without sprinkling. The area per soil type is kept.
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

_gdal = Path(sys.prefix) / "Library" / "share" / "gdal"   # conda on Windows: geopandas needs it for the map
if _gdal.is_dir():
    os.environ.setdefault("GDAL_DATA", str(_gdal))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import regiobalans as rb  # noqa: E402
import waterbalance_model as wm  # noqa: E402  (puts src/model on the path)
import regiomodel  # noqa: E402

NB, NBP = "niet beheerd", "niet beheerd + peil"
OPP, OPPP = "beregend_opp", "beregend_opp + peil"
GW, GWP = "beregend_gw", "beregend_gw + peil"
FORMS = [NB, NBP, OPP, OPPP, GW, GWP]
PEIL = {NBP, OPPP, GWP}
SPRINKLED = {OPP, OPPP, GW, GWP}
FROM_GW = {GW, GWP}
SCENARIO = "scenario"
MANAGEMENT = ("target", "keep", "custom")
TOL_M2 = 1.0


@lru_cache(maxsize=1)
def land_uses() -> pd.DataFrame:
    """Land uses of sheet Gewas with their rekenwijze (bodemprofiel, open water, uitgesloten), in sheet order."""
    g = pd.read_excel(wm.EXCEL, sheet_name="Gewas")
    return g[["landgebruik", "rekenwijze"]].reset_index(drop=True)


def sprinklable(landgebruik: str) -> bool:
    r = land_uses().set_index("landgebruik")["rekenwijze"]
    return r.get(landgebruik) == "bodemprofiel"


@lru_cache(maxsize=1)
def region_names() -> dict:
    mp = map_data()
    return {r["nummer"]: r["naam"] for r in mp["regions"]} if mp else {}


@lru_cache(maxsize=1)
def map_data() -> dict | None:
    return rb.region_map(rb.find_region_shp(None))


def options() -> dict:
    o = dict(wm.options())
    o["land_uses"] = land_uses().to_dict("records")
    o["forms"] = FORMS
    return o


def baseline_rows(regio: str) -> pd.DataFrame:
    lg = wm.land_use()
    rows = lg[lg["regio"] == regio]
    if rows.empty:
        raise ValueError(f"unknown region {regio!r}")
    return (rows.groupby(["bodemtype", "landgebruik", "beheer"], as_index=False, sort=False)["oppervlak_m2"].sum())


def form_split(peil: float, sprinkled: float, groundwater: float) -> dict:
    """Fractions of the six forms for independent shares of level management, sprinkling and groundwater."""
    s, g, p = sprinkled, groundwater, peil
    return {NB: (1 - s) * (1 - p), NBP: (1 - s) * p, OPP: s * (1 - g) * (1 - p), OPPP: s * (1 - g) * p,
            GW: s * g * (1 - p), GWP: s * g * p}


def shares(by_form: dict) -> dict | None:
    """Level management, sprinkled and groundwater shares of an area split over the forms (None if empty)."""
    tot = sum(by_form.values())
    if tot <= 0:
        return None
    spr = sum(v for f, v in by_form.items() if f in SPRINKLED)
    return {"area_m2": tot, "peil": sum(v for f, v in by_form.items() if f in PEIL) / tot, "sprinkled": spr / tot,
            "groundwater": (sum(v for f, v in by_form.items() if f in FROM_GW) / spr) if spr > 0 else 0.0}


def _by_form(rows: pd.DataFrame, landgebruik: str, soil: str | None = None) -> dict:
    m = rows["landgebruik"] == landgebruik
    if soil:
        m &= rows["bodemtype"] == soil
    g = rows[m].groupby("beheer")["oppervlak_m2"].sum()
    return {f: float(g.get(f, 0.0)) for f in FORMS}


def _no_sprinkling(dist: dict) -> dict:
    """Sprinkled forms -> the same level management without sprinkling."""
    return {NB: dist[NB] + dist[OPP] + dist[GW], NBP: dist[NBP] + dist[OPPP] + dist[GWP],
            OPP: 0.0, OPPP: 0.0, GW: 0.0, GWP: 0.0}


def _check_change(c: dict, i: int, soils: list, uses: set) -> dict:
    where = f"change {i + 1}"
    frm, to = c.get("from"), c.get("to")
    if frm not in uses or to not in uses:
        raise ValueError(f"{where}: unknown land use {frm if frm not in uses else to!r}")
    soil = c.get("soil") or ""
    if soil and soil not in soils:
        raise ValueError(f"{where}: soil type {soil!r} does not occur in this region")
    share = float(c.get("share", 0))
    if not 0 <= share <= 1:
        raise ValueError(f"{where}: share must be between 0 and 100%")
    mg = c.get("management", "target")
    if mg not in MANAGEMENT:
        raise ValueError(f"{where}: management must be one of {MANAGEMENT}")
    out = {"soil": soil, "from": frm, "to": to, "share": share, "management": mg}
    if mg == "custom":
        for k in ("sprinkled", "groundwater", "peil"):
            v = float(c.get(k, 0))
            if not 0 <= v <= 1:
                raise ValueError(f"{where}: {k} must be between 0 and 100%")
            out[k] = v
    return out


def apply_changes(base: pd.DataFrame, changes: list[dict]) -> tuple[pd.DataFrame, list[str]]:
    """Scenario rows (bodemtype, landgebruik, beheer, oppervlak_m2) and notes on what was applied."""
    soils = list(dict.fromkeys(base["bodemtype"]))
    uses = set(land_uses()["landgebruik"])
    area = {(r.bodemtype, r.landgebruik, r.beheer): float(r.oppervlak_m2) for r in base.itertuples(index=False)}
    notes = []
    for i, raw in enumerate(changes):
        c = _check_change(raw, i, soils, uses)
        moved_total = wanted_total = 0.0
        for soil in ([c["soil"]] if c["soil"] else soils):
            want = {f: _by_form(base, c["from"], soil)[f] * c["share"] for f in FORMS}
            moved = {f: min(want[f], area.get((soil, c["from"], f), 0.0)) for f in FORMS}
            wanted_total += sum(want.values())
            M = sum(moved.values())
            if M <= 0:
                continue
            for f in FORMS:
                area[(soil, c["from"], f)] = area.get((soil, c["from"], f), 0.0) - moved[f]
            if c["management"] == "keep":
                dist = {f: moved[f] / M for f in FORMS}
            elif c["management"] == "custom":
                dist = form_split(c["peil"], c["sprinkled"], c["groundwater"])
            else:
                cur = _by_form(base, c["to"], soil)
                if sum(cur.values()) <= 0:
                    cur = _by_form(base, c["to"])
                if sum(cur.values()) > 0:
                    dist = {f: cur[f] / sum(cur.values()) for f in FORMS}
                else:
                    p = sum(moved[f] for f in PEIL) / M
                    dist = form_split(p, 0.0, 0.0)
                    notes.append(f"Change {i + 1}: {c['to']} does not occur in this region; the moved area keeps its "
                                 f"level management ({p:.0%}) without sprinkling.")
            if not sprinklable(c["to"]):
                dist = _no_sprinkling(dist)
            for f in FORMS:
                if dist[f] > 0:
                    area[(soil, c["to"], f)] = area.get((soil, c["to"], f), 0.0) + M * dist[f]
            moved_total += M
        if wanted_total - moved_total > TOL_M2 and moved_total > 0:
            notes.append(f"Change {i + 1}: moved {moved_total / 1e6:.2f} of {wanted_total / 1e6:.2f} km² {c['from']}: "
                         "earlier changes already took the rest.")
        if moved_total <= 0:
            notes.append(f"Change {i + 1}: {'earlier changes already took all' if wanted_total > 0 else 'there is no'} "
                         f"{c['from']} {'on ' + c['soil'] if c['soil'] else 'in this region'}; nothing moved.")
    rows = pd.DataFrame([(b, lu, f, a) for (b, lu, f), a in area.items()],
                        columns=["bodemtype", "landgebruik", "beheer", "oppervlak_m2"])
    rows.loc[rows["oppervlak_m2"].abs() < 1e-6, "oppervlak_m2"] = 0.0
    if (rows["oppervlak_m2"] < -TOL_M2).any():
        raise RuntimeError("negative area after the changes")  # cannot happen: moves are capped
    rows["oppervlak_m2"] = rows["oppervlak_m2"].clip(lower=0.0)
    b0 = base.groupby("bodemtype")["oppervlak_m2"].sum()
    b1 = rows.groupby("bodemtype")["oppervlak_m2"].sum().reindex(b0.index)
    if (b1 - b0).abs().max() > TOL_M2:
        raise RuntimeError("area per soil type not kept")
    return rows, notes


def wide(rows: pd.DataFrame) -> list[dict]:
    """Rows -> one record per soil type x land use with the area (m2) per form, in the order of FORMS."""
    p = rows.pivot_table(index=["bodemtype", "landgebruik"], columns="beheer", values="oppervlak_m2",
                         aggfunc="sum", sort=False).reindex(columns=FORMS).fillna(0.0)
    return [{"bodemtype": b, "landgebruik": lu, "area": [round(float(x), 3) for x in v]}
            for (b, lu), v in zip(p.index, p.to_numpy())]


def scenario_frame(regio: str, rows: pd.DataFrame, name: str) -> pd.DataFrame:
    """Rows of one region -> the table draai_regio expects (columns of sheet Landgebruik)."""
    df = rows[rows["oppervlak_m2"] > 0].copy()
    df.insert(0, "regio", regio)
    df.insert(0, "scenario", name)
    return df[regiomodel.LANDGEBRUIK_KOLOMMEN]


def summary(u, year: int) -> dict:
    """A model run in the format of ``regiobalans.read_summary``, plus the model's open water terms."""
    tl = u.tijd_lang
    A = float(u.profielen["area_m2"].sum())
    g = tl.groupby("dekade")[["neerslag_m3", "eta_m3", "aanvoer_opp_m3", "aanvoer_gw_m3", "aanvoer_peil_m3",
                              "water_afgevoerd_m3"]].sum().reindex(range(1, rb.N_DEKADE + 1), fill_value=0.0)
    ts = u.tijdreeksen
    epot_crop = sum(p.results["epot_potentieel"].to_numpy() * p.area_m2 for p in u.profielobjecten.values()) / A
    mm = lambda x: np.asarray(x, float) / A * 1000  # noqa: E731
    m3 = {"aanvoer_opp": g.aanvoer_opp_m3.to_numpy(), "aanvoer_gw": g.aanvoer_gw_m3.to_numpy(),
          "aanvoer_peil": g.aanvoer_peil_m3.to_numpy(), "afvoer": g.water_afgevoerd_m3.to_numpy()}
    series = {"prec": mm(g.neerslag_m3), "epot": ts.epot_meteo_mm.to_numpy(float), "epot_crop": epot_crop,
              "eact": mm(g.eta_m3), "kwel": ts.kwel_mm.to_numpy(float), "wegzijging": ts.wegzijging_mm.to_numpy(float),
              **{k: mm(v) for k, v in m3.items()}}
    ow = u.openwater
    if ow is not None:
        o = ow.groupby("dekade")[["neerslag_m3", "verdamping_m3", "tekort_watervlak_m3", "extern_m3"]].sum()
        o = o.reindex(range(1, rb.N_DEKADE + 1), fill_value=0.0)
        owser = {"ow_prec": mm(o.neerslag_m3), "ow_evap": mm(o.verdamping_m3), "ow_demand": mm(o.tekort_watervlak_m3),
                 "extern": mm(o.extern_m3)}
    else:   # no open water: all supply from surface water comes from outside the region
        z = np.zeros(rb.N_DEKADE)
        owser = {"ow_prec": z, "ow_evap": z, "ow_demand": z, "extern": mm(m3["aanvoer_opp"] + m3["aanvoer_peil"])}
    owser["afvoer_regio"] = mm(u.afvoer_regio_per_dekade().reindex(range(1, rb.N_DEKADE + 1), fill_value=0.0))
    prof = tl.groupby(["bodemtype", "landgebruik", "beheer"], sort=False)
    profiles = []
    for (b, lu, f), d in prof:
        d = d.sort_values("dekade")
        profiles.append({"id": f"{b}|{lu}|{f}", "bodemtype": b, "landgebruik": lu, "beheer": f,
                         "area_m2": float(u.profielen.loc[(u.profielen.bodemtype == b) & (u.profielen.landgebruik == lu)
                                                          & (u.profielen.beheer == f), "area_m2"].sum()),
                         "aanvoer_m3": d.water_aangevoerd_m3.to_numpy(float),
                         "afvoer_m3": d.water_afgevoerd_m3.to_numpy(float)})
    k = u.keuzes or {}
    regio = k.get("regio")
    afr = bool((k.get("afregeling") or {}).get("aan"))
    return {
        "source": f"model run {year}, calibration {'on' if afr else 'off'}",
        "meta": {"Regio": regio, "Landgebruiksscenario": k.get("landgebruik_scenario"), "Weerjaar": year,
                 "Afregeling": "aan" if afr else "uit", "Oppervlak doorgerekend (m2)": A},
        "regio": regio, "nummer": rb.region_number(regio), "scenario": k.get("landgebruik_scenario"),
        "area_m2": A, "area_excluded_m2": float(u.uitgesloten["oppervlak_m2"].sum()) if len(u.uitgesloten) else 0.0,
        "n_dekade": rb.N_DEKADE, "series": series, "series_m3": m3, "profiles": profiles, "open_water": owser,
    }


# full balance: land series summed over the profiles (m3 per dekade), from the long table of the model
FULL_LAND = ["neerslag", "epot_x_kc", "eta", "tekort_vocht", "kwel", "wegzijging", "percolatie",
             "capillaire_opstijging", "beregening", "aanvoer_opp", "aanvoer_gw", "doorspoeling",
             "afvoer_spoeling_bypass", "aanvoer_peil", "overstort2", "water_afgevoerd"]
FULL_STATES = ["voorraad1_begin", "voorraad1_einde", "voorraad2_begin", "voorraad2_einde"]
FULL_OW = ["neerslag", "kwel", "instroom_land", "extern", "verdamping", "wegzijging", "onttrekking_land", "afvoer",
           "verdamping_pot", "voorraad_begin", "voorraad_eind"]


def full_balance(u) -> dict:
    """The full water balance of a region (m3 per dekade): root zone (zone 1) and groundwater zone (zone 2) of all
    profiles together, with storages, and the open water buckets. Wegzijging of the land is stored positive here.
    Residuals per zone (waterbalance.ZONE1_TERMS / ZONE2_TERMS) and per bucket (waterbalance.ow_residual)."""
    df, _, ow, _ = wm.model_frame(u)
    idx = range(1, rb.N_DEKADE + 1)
    g = df.groupby("dekade")[[f"{c}_m3" for c in FULL_LAND + FULL_STATES]].sum().reindex(idx, fill_value=0.0)
    land = {c: g[f"{c}_m3"].to_numpy(float) for c in FULL_LAND + FULL_STATES}
    land["wegzijging"] = -land["wegzijging"]
    res = wm.waterbalance.zone_residuals(df).assign(dekade=df.dekade, a=df.oppervlak_m2 / 1000)
    rr = res.assign(r1=res.rest_zone1_mm * res.a, r2=res.rest_zone2_mm * res.a).groupby("dekade")[["r1", "r2"]].sum()
    rr = rr.reindex(idx, fill_value=0.0)
    land["residual_zone1"], land["residual_zone2"] = rr.r1.to_numpy(float), rr.r2.to_numpy(float)
    buckets = []
    if ow is not None:
        ow = ow.assign(residual=wm.waterbalance.ow_residual(ow))
        for klasse in wm.waterbalance.OW_KLASSEN:
            b = ow[ow.klasse == klasse].set_index("dekade").reindex(idx)
            if b.empty or b.oppervlak_m2.isna().all():
                continue
            area = float(b.oppervlak_m2.iloc[0])
            buckets.append({"klasse": klasse, "area_m2": area,
                            "extern_direct": bool(klasse != "peilbeheerd" or area <= 0),
                            "series": {c: b[f"{c}_m3"].fillna(0.0).to_numpy(float) for c in FULL_OW}
                            | {"residual": b.residual.fillna(0.0).to_numpy(float)}})
    return {"area_land_m2": float(u.profielen["area_m2"].sum()), "land": land, "buckets": buckets}


def full_json(full: dict) -> dict:
    """``full_balance`` with rounded lists (m3), for the app."""
    r = lambda a: [round(float(x), 1) for x in a]  # noqa: E731
    return {"area_land_m2": full["area_land_m2"], "land": {k: r(v) for k, v in full["land"].items()},
            "buckets": [{**b, "series": {k: r(v) for k, v in b["series"].items()}} for b in full["buckets"]]}


def run_entry(regio: str, jaar: int | None = None, afregeling: bool | None = None,
              rows: pd.DataFrame | None = None, name: str = "baseline") -> dict:
    """Run the model for one region (baseline, or the scenario ``rows``) -> app entry (regiobalans.region_entry),
    with the full water balance under ``full`` (the server sends it only on request)."""
    df = None if rows is None else scenario_frame(regio, rows, name)
    u = wm.run(regio, jaar, afregeling, landgebruik_df=df, scenario=name if rows is not None else wm.SCENARIO)
    year = wm.TEMPLATE_YEAR if jaar is None else int(jaar)
    entry = rb.region_entry(summary(u, year), region_names(), year=year)
    entry["full"] = full_json(full_balance(u))
    return entry


def without_full(entry: dict) -> dict:
    return {k: v for k, v in entry.items() if k != "full"}


def header(year: int) -> dict:
    """Top level of the app data (without the regions)."""
    return {"year": year, "n_dekade": rb.N_DEKADE, "map": map_data(), "open_water": rb.open_water_info(False),
            "lhm": {**rb.lhm.info()} if year == rb.lhm.YEAR else None, "model": True}


def payload(jaar: int | None = None, afregeling: bool | None = None, regions: list[str] | None = None) -> dict:
    """Baseline runs of all regions (or ``regions``) in the format of regiobalans.to_payload (standalone build)."""
    year = wm.TEMPLATE_YEAR if jaar is None else int(jaar)
    names = regions or [o["region"] for o in options()["regions"] if jaar is None or o["years"]]
    out = []
    for i, regio in enumerate(names, 1):
        print(f"  [{i}/{len(names)}] {regio}", flush=True)
        out.append(run_entry(regio, jaar, afregeling))
    out.sort(key=rb.sort_key)
    head = header(year)
    if head["lhm"]:
        head["lhm"]["n_regions"] = sum(bool(r["lhm"]) for r in out)
    return {**head, "regions": out}
