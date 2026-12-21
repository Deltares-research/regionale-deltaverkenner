# -*- coding: utf-8 -*-
"""Basecase per jaar (1970-2022) voor alle deelregio's, onafhankelijke jaren (elk jaar start met s0_fractie)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import sys, time, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
from openwater import peilbeheer_netto_per_dekade
EXCEL = str(INVOER / "scenario_invoer_template.xlsx"); LG = str(INVOER / "LandgebruiksOppervlaktes_peil.xlsx"); METEO = str(INVOER / "meteo.xlsx")
JAREN = list(range(1970, 2023)); ZOMER = (10, 27)
LGDF = pd.read_excel(LG, sheet_name="Landgebruik")   # alle regio's, scenario baseline

def een_jaar(r, jaar):
    u = draai_regio(EXCEL, "baseline", r, r, r, r, r, landgebruik_df=LGDF, tijdreeks_pad=METEO, jaar=jaar, afregeling=False)
    assert u.balans_sluit() and u.balans_openwater_sluit(), (r, jaar)
    return kern(u, r, jaar)


def kern(u, r, jaar):
    """Kerncijfers (mln m3, jaar en zomer) van één run."""
    tl, ow, tr = u.tijd_lang, u.openwater, u.tijdreeksen
    spoel = np.zeros(36)
    for o in u.profielobjecten.values():
        spoel += o.results["doorspoeling"].to_numpy()[:36] * o.area_m2 / 1000.0
    def per_dekade(df, col):
        return df.groupby("dekade")[col].sum().reindex(range(1, 37), fill_value=0.0).to_numpy()
    d = {c: per_dekade(tl, c) for c in ("neerslag_m3", "eta_m3", "tekort_vocht_m3", "water_afgevoerd_m3", "aanvoer_opp_m3", "aanvoer_gw_m3", "aanvoer_peil_m3")}
    if ow is not None:
        d["extern"] = per_dekade(ow, "extern_m3"); d["afvoer_regio"] = per_dekade(ow, "afvoer_m3"); d["ow_verdamping"] = per_dekade(ow, "verdamping_m3")
    else:
        d["extern"] = np.zeros(36); d["afvoer_regio"] = d["water_afgevoerd_m3"]; d["ow_verdamping"] = np.zeros(36)
    d["spoel"] = spoel
    z = slice(ZOMER[0] - 1, ZOMER[1])
    # voorraad land begin/eind
    vb = sum(o.results["voorraad1"].iloc[0] * 0 for o in []) if False else None
    m = 1e6
    rij = dict(regio=r, jaar=jaar,
        neerslag_mm=tr.neerslag_mm.sum(), epot_meteo_mm=tr.epot_meteo_mm.sum(), kwel_mm=tr.kwel_mm.sum(), wegzijging_mm=tr.wegzijging_mm.sum(),
        neerslagtekort_zomer_mm=tr.epot_meteo_mm.iloc[z].sum() - tr.neerslag_mm.iloc[z].sum(),
        neerslag_land=d["neerslag_m3"].sum() / m, eta_land=d["eta_m3"].sum() / m, tekort_vocht=d["tekort_vocht_m3"].sum() / m,
        beregening_opp=d["aanvoer_opp_m3"].sum() / m, beregening_gw=d["aanvoer_gw_m3"].sum() / m, peilaanvulling=d["aanvoer_peil_m3"].sum() / m,
        extern=d["extern"].sum() / m, doorspoeling=d["spoel"].sum() / m, afvoer_regio=d["afvoer_regio"].sum() / m, verdamping_ow=d["ow_verdamping"].sum() / m,
        extern_zomer=d["extern"][z].sum() / m, beregening_zomer=(d["aanvoer_opp_m3"][z].sum() + d["aanvoer_gw_m3"][z].sum()) / m,
        peilaanvulling_zomer=d["aanvoer_peil_m3"][z].sum() / m, eta_zomer=d["eta_m3"][z].sum() / m)
    # netto peilbeheer in LHM-zin (positief = tekort, negatief = overschot); zie documentatie/peilbeheer-netto-lhm.md
    pn = peilbeheer_netto_per_dekade(ow, tl) / m
    rij.update(peilbeheer_netto=pn.sum(), peilbeheer_netto_zomer=pn[z].sum(), peilbeheer_overschot=pn[pn < 0].sum())
    rij["beregening"] = rij["beregening_opp"] + rij["beregening_gw"]
    rij["totaal_van_buiten"] = rij["beregening_gw"] + rij["doorspoeling"] + rij["extern"]
    rij["totaal_van_buiten_zomer"] = d["aanvoer_gw_m3"][z].sum() / m + d["spoel"][z].sum() / m + rij["extern_zomer"]
    return rij

def regio(r):
    t = time.time(); rows = []
    for j in JAREN:
        try: rows.append(een_jaar(r, j))
        except Exception as e: rows.append(dict(regio=r, jaar=j, fout=repr(e)[:200]))
    pd.DataFrame(rows).to_pickle(f"meerjarig/{r}.pkl"); print(r, round(time.time() - t), "s", flush=True); return r

if __name__ == "__main__":
    os.makedirs("meerjarig", exist_ok=True)
    lg = pd.read_excel(LG, sheet_name="Landgebruik")
    regios = sorted([x for x in lg.regio.unique() if x.startswith("Deelregio")], key=lambda x: int(x[9:]))
    if len(sys.argv) > 1: regios = sys.argv[1:]
    with Pool(min(4, os.cpu_count() or 1)) as p: p.map(regio, regios)
