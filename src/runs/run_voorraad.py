# -*- coding: utf-8 -*-
"""Landvoorraad (zone 1 + zone 2) begin en eind van elk jaar, 1970-2022, per deelregio.
A = onafhankelijke jaren (elk jaar start met s0_fractie uit blad Algemeen, zoals in run_meerjarig.py)
B = aaneengesloten: eindvoorraad per profiel van het vorige jaar is de beginvoorraad van het volgende jaar."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import sys, os, time
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
EXCEL = str(INVOER / "scenario_invoer_template.xlsx"); LG = str(INVOER / "LandgebruiksOppervlaktes_peil.xlsx"); METEO = str(INVOER / "meteo.xlsx")
JAREN = list(range(1970, 2023)); LGDF = pd.read_excel(LG, sheet_name="Landgebruik")
M = 1e6

def metrics(u, r, jaar, modus):
    cap1 = cap2 = cap2p = doel2p = b1 = b2 = b2p = e1 = e2 = e2p = 0.0
    S = np.zeros(36); S1 = np.zeros(36); S2p = np.zeros(36)
    for pid, p in u.profielobjecten.items():
        f = p.area_m2 / 1000.0; res = p.results; peil = pid.endswith("+ peil")
        v1 = res["voorraad1_einde"].to_numpy()[:36]; v2 = res["voorraad2_einde"].to_numpy()[:36]
        cap1 += p.smax1 * f; cap2 += p.smax2 * f
        b1 += p.s0_1 * f; b2 += p.s0_2 * f; e1 += v1[-1] * f; e2 += v2[-1] * f
        S += (v1 + v2) * f; S1 += v1 * f
        if peil:
            cap2p += p.smax2 * f; doel2p += p.streefpeil_fractie * p.smax2 * f; b2p += p.s0_2 * f; e2p += v2[-1] * f; S2p += v2 * f
    imin = int(S.argmin())
    return dict(regio=r, jaar=jaar, modus=modus, cap_zone1=cap1 / M, cap_zone2=cap2 / M, cap_zone2_peil=cap2p / M, doel_zone2_peil=doel2p / M,
                begin_zone1=b1 / M, begin_zone2=b2 / M, eind_zone1=e1 / M, eind_zone2=e2 / M,
                begin_totaal=(b1 + b2) / M, eind_totaal=(e1 + e2) / M, delta_s=(e1 + e2 - b1 - b2) / M,
                delta_zone1=(e1 - b1) / M, delta_zone2=(e2 - b2) / M, delta_zone2_peil=(e2p - b2p) / M,
                eind_jan_totaal=S[2] / M, eind_mrt_totaal=S[8] / M, min_totaal=S[imin] / M, dekade_min=imin + 1,
                eind_zone2_peil=e2p / M, begin_zone2_peil=b2p / M)

def regio(r):
    rows = []; vorig = None
    for j in JAREN:
        kw = dict(landgebruik_df=LGDF, tijdreeks_pad=METEO, jaar=j)
        uA = draai_regio(EXCEL, "baseline", r, r, r, r, r, **kw, afregeling=False); rows.append(metrics(uA, r, j, "A"))
        uB = draai_regio(EXCEL, "baseline", r, r, r, r, r, begin_voorraad=vorig, **kw, afregeling=False); rows.append(metrics(uB, r, j, "B"))
        assert uB.balans_sluit() and uB.balans_openwater_sluit()
        vorig = {pid: (p.results["voorraad1_einde"].iloc[35], p.results["voorraad2_einde"].iloc[35]) for pid, p in uB.profielobjecten.items()}
    pd.DataFrame(rows).to_pickle(f"voorraad/{r}.pkl"); print(r, flush=True); return r

if __name__ == "__main__":
    os.makedirs("voorraad", exist_ok=True)
    regios = sorted([x for x in LGDF.regio.unique() if x.startswith("Deelregio")], key=lambda x: int(x[9:]))
    if len(sys.argv) > 1: regios = sys.argv[1:]
    with Pool(min(2, os.cpu_count() or 1)) as p: p.map(regio, regios)
