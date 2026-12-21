# -*- coding: utf-8 -*-
"""Scenario 'grasland op veengronden uit beheer', Deelregio17 (december 2026).

Twee varianten, apart voor Veen, Moer en beide samen (uitsplitsing naar bodemtype):
  br_*  (beregening uit):  Gras op het bodemtype: beregend_opp + peil en beregend_gw + peil -> niet beheerd + peil
                           (de beregeningsvraag verdwijnt, het peilbeheer blijft)
  pl_*  (peilbeheer uit):  Gras op het bodemtype: alle beheervormen -> niet beheerd (ook geen peilbeheer meer)
Open water blijft ongewijzigd (in Deelregio17 volledig peilbeheerd). Het totale oppervlak per bodemtype en landgebruik blijft gelijk.
Afregeling aan (set v1_LHM2018, niet opnieuw afgeregeld voor het scenario). Jaren onafhankelijk, zoals run_meerjarig.

Draai:  python src/runs/run_scenario_veengras.py [jaar ...]        (standaard 2018)
        python src/runs/run_scenario_veengras.py meerjarig          (1970-2022)
Optie:  --fallback0   open-waterkoppeling uit (land zonder eigen open water voert rechtstreeks af); standaard aan (zie toelichting)
Resultaat: data/2-interim/scenario_veengras_<tag>.pkl (kerncijfers, uitsplitsing per bodemtype, 2018 per dekade)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import time
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
from run_meerjarig import kern

EXCEL = str(INVOER / "scenario_invoer_template.xlsx"); METEO = str(INVOER / "meteo.xlsx")
LG = str(INVOER / "LandgebruiksOppervlaktes_peil.xlsx"); AFR = str(INVOER / "afregeling_v1_LHM2018.xlsx")   # bewust set v1: het scenariovoorbeeld en de testwaarden (tests/test_scenario_veengras.py) zijn met v1 berekend; zie CHANGELOG v1.5
REGIO = "Deelregio17"; LAND = "Gras"
BEREGEND = ["beregend_opp + peil", "beregend_gw + peil"]
BODEMS = {"veen": ["Veen"], "moer": ["Moer"], "beide": ["Veen", "Moer"]}
SCENARIOS = ["baseline"] + [f"{v}_{b}" for v in ("br", "pl") for b in BODEMS]
FALLBACK = "--fallback0" not in sys.argv

def maak_tabel(basis):
    """Landgebruiktabel met alle scenario's naast de ongewijzigde baseline (zelfde kolommen als het bronblad)."""
    b = basis[basis.regio == REGIO]
    delen = [b]
    for v in ("br", "pl"):
        for naam, bt in BODEMS.items():
            s = b.copy(); s["scenario"] = f"{v}_{naam}"
            m = (s.landgebruik == LAND) & s.bodemtype.isin(bt)
            if v == "br":
                s.loc[m & s.beheer.isin(BEREGEND), "beheer"] = "niet beheerd + peil"
            else:
                s.loc[m, "beheer"] = "niet beheerd"
            s = s.groupby(["scenario", "regio", "bodemtype", "landgebruik", "beheer"], as_index=False)["oppervlak_m2"].sum()
            assert abs(s.oppervlak_m2.sum() - b.oppervlak_m2.sum()) < 1e-3
            delen.append(s)
    return pd.concat(delen, ignore_index=True)

_T = None
def tabel():
    global _T
    if _T is None: _T = maak_tabel(pd.read_excel(LG, sheet_name="Landgebruik"))
    return _T

def per_bodem(u):
    """Uitsplitsing van het veengras (en het overige gras) naar bodemtype, mln m3 per jaar."""
    tl = u.tijd_lang; m = 1e6
    x = tl[tl.landgebruik == LAND].groupby(["bodemtype"])[["neerslag_m3", "eta_m3", "tekort_vocht_m3", "water_afgevoerd_m3", "aanvoer_opp_m3", "aanvoer_gw_m3", "aanvoer_peil_m3"]].sum() / m
    a = u.profielen[u.profielen.landgebruik == LAND].groupby("bodemtype")["area_m2"].sum() / 1e6
    x["area_km2"] = a
    return x.reset_index()

def een(args):
    scen, jaar, dekade = args
    try:
        u = draai_regio(EXCEL, scen, REGIO, REGIO, REGIO, REGIO, REGIO, landgebruik_df=tabel(), tijdreeks_pad=METEO, jaar=jaar,
                        afregeling=True, afregeling_pad=AFR, ow_fallback=FALLBACK)
        assert u.balans_sluit() and u.balans_openwater_sluit(), "balans sluit niet"
        d = kern(u, REGIO, jaar); d["scenario"] = scen
        pb = per_bodem(u); pb["scenario"] = scen; pb["jaar"] = jaar
        out = dict(kern=d, bodem=pb)
        if dekade:
            tl, ow = u.tijd_lang, u.openwater
            g = lambda df, c: df.groupby("dekade")[c].sum().reindex(range(1, 37), fill_value=0.0).to_numpy() / 1e6
            veen = tl[(tl.landgebruik == LAND) & tl.bodemtype.isin(["Veen", "Moer"])]
            out["dekade"] = pd.DataFrame(dict(
                dekade=range(1, 37), scenario=scen,
                extern=g(ow, "extern_m3"), afvoer_regio=g(ow, "afvoer_m3"),
                beregening=g(tl, "aanvoer_opp_m3") + g(tl, "aanvoer_gw_m3"), peil_land=g(tl, "aanvoer_peil_m3"),
                eta=g(tl, "eta_m3"), tekort_vocht=g(tl, "tekort_vocht_m3"),
                vg_eta=g(veen, "eta_m3"), vg_peil=g(veen, "aanvoer_peil_m3"), vg_beregening=g(veen, "aanvoer_opp_m3") + g(veen, "aanvoer_gw_m3"),
                vg_afvoer=g(veen, "water_afgevoerd_m3"), vg_tekort=g(veen, "tekort_vocht_m3")))
        return out
    except Exception as e:
        return dict(fout=repr(e)[:300], scen=scen, jaar=jaar)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    jaren = list(range(1970, 2023)) if args == ["meerjarig"] else [int(x) for x in args] or [2018]
    taken = [(s, j, j == 2018) for j in jaren for s in SCENARIOS]
    t = time.time()
    with Pool(min(4, os.cpu_count() or 1)) as p:
        res = p.map(een, taken, chunksize=1)
    fouten = [r for r in res if "fout" in r]
    print("klaar in", round(time.time() - t), "s; fouten:", len(fouten), fouten[:2])
    ok = [r for r in res if "fout" not in r]
    kern_df = pd.DataFrame([r["kern"] for r in ok]); bodem_df = pd.concat([r["bodem"] for r in ok], ignore_index=True)
    dek_df = pd.concat([r["dekade"] for r in ok if "dekade" in r], ignore_index=True) if any("dekade" in r for r in ok) else None
    tag = ("meerjarig" if args == ["meerjarig"] else "_".join(map(str, jaren))) + ("" if FALLBACK else "_fallback0")
    pd.to_pickle(dict(kern=kern_df, bodem=bodem_df, dekade=dek_df, fallback=FALLBACK), WERK / f"scenario_veengras_{tag}.pkl")
    print(WERK / f"scenario_veengras_{tag}.pkl")
