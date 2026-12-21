# -*- coding: utf-8 -*-
"""Doorlopende run 1970-2022 per deelregio met overdracht van de watervoorraad.

Elk jaar start met de eindtoestand van het vorige jaar:
  - land: voorraad zone 1 en zone 2 per profiel (begin_voorraad)
  - open water: vulling van het niet-peilbeheerde bakje (begin_ow_niet_peil_fractie); het peilbeheerde bakje heeft een constant peil
Spin-up: 1970-1979 worden eerst eenmaal doorgerekend vanaf de beginvoorraden uit blad Algemeen (volledig gevuld); de eindtoestand van 1979
is de begintoestand van 1970 in de eigenlijke run. (Chloride begint elk jaar zoals in blad Algemeen; alle concentraties zijn 0.)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import sys, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
from openwater import lees_openwater_parameters
import run_meerjarig as RM
import run_voorraad as RV
EXCEL, LG, METEO = RM.EXCEL, RM.LG, RM.METEO
LGDF = RM.LGDF
JAREN = list(range(1970, 2023)); SPINUP = list(range(1970, 1980))

def eindtoestand(u, par):
    land = {pid: (p.results["voorraad1_einde"].iloc[35], p.results["voorraad2_einde"].iloc[35]) for pid, p in u.profielobjecten.items()}
    frac = 0.0
    if u.openwater is not None:
        o = u.openwater[u.openwater.klasse == "niet peilbeheerd"].sort_values("dekade")
        if len(o) and o["oppervlak_m2"].iloc[0] > 0:
            smax = par["diepte_niet_peil_mm"] * o["oppervlak_m2"].iloc[0] / 1000.0
            frac = float(o["voorraad_eind_m3"].iloc[-1] / smax) if smax > 0 else 0.0
    return land, frac

def ow_voorraad(u):
    if u.openwater is None: return 0.0, 0.0, 0.0
    o = u.openwater[u.openwater.klasse == "niet peilbeheerd"].sort_values("dekade")
    if not len(o): return 0.0, 0.0, 0.0
    return float(o.voorraad_begin_m3.iloc[0]) / 1e6, float(o.voorraad_eind_m3.iloc[-1]) / 1e6, float(o.oppervlak_m2.iloc[0])

def per_dekade(u, r, jaar):
    """Per dekade (36 rijen), mln m3: extern open water, aanvoer GW, doorspoeling, beregening, peilaanvulling, afvoer regio."""
    tl, ow = u.tijd_lang, u.openwater
    g = lambda df, c: df.groupby("dekade")[c].sum().reindex(range(1, 37), fill_value=0.0).to_numpy() / 1e6
    spoel = np.zeros(36)
    for o in u.profielobjecten.values(): spoel += o.results["doorspoeling"].to_numpy()[:36] * o.area_m2 / 1000.0 / 1e6
    extern = g(ow, "extern_m3") if ow is not None else np.zeros(36)
    afv = g(ow, "afvoer_m3") if ow is not None else g(tl, "water_afgevoerd_m3")
    gw = g(tl, "aanvoer_gw_m3")
    return pd.DataFrame(dict(regio=r, jaar=jaar, dekade=range(1, 37), extern=extern, aanvoer_gw=gw, doorspoeling=spoel,
        totaal_van_buiten=extern + gw + spoel, beregening=g(tl, "aanvoer_opp_m3") + gw, peilaanvulling=g(tl, "aanvoer_peil_m3"), afvoer_regio=afv))


def regio(r):
    par = lees_openwater_parameters(EXCEL)
    land, frac = None, None
    def stap(j):
        nonlocal land, frac
        u = draai_regio(EXCEL, "baseline", r, r, r, r, r, landgebruik_df=LGDF, tijdreeks_pad=METEO, jaar=j,
                        begin_voorraad=land, begin_ow_niet_peil_fractie=frac, afregeling=False)
        assert u.balans_sluit() and u.balans_openwater_sluit(), (r, j)
        return u
    for j in SPINUP:
        land, frac = eindtoestand(stap(j), par)
    rows = []; dek = []
    for j in JAREN:
        u = stap(j)
        dek.append(per_dekade(u, r, j))
        row = RM.kern(u, r, j)
        row.update({k: v for k, v in RV.metrics(u, r, j, "C").items() if k not in ("regio", "jaar")})
        b, e, opp = ow_voorraad(u); row.update(ow_np_begin=b, ow_np_eind=e, ow_np_delta=e - b, ow_np_opp_m2=opp)
        rows.append(row)
        land, frac = eindtoestand(u, par)
    pd.DataFrame(rows).to_pickle(f"doorlopend/{r}.pkl"); pd.concat(dek, ignore_index=True).to_pickle(f"doorlopend/dek_{r}.pkl")
    print(r, flush=True); return r

if __name__ == "__main__":
    os.makedirs("doorlopend", exist_ok=True)
    regios = sorted([x for x in LGDF.regio.unique() if x.startswith("Deelregio")], key=lambda x: int(x[9:]))
    if len(sys.argv) > 1: regios = sys.argv[1:]
    with Pool(min(2, os.cpu_count() or 1)) as p: p.map(regio, regios)
