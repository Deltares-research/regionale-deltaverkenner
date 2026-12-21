# -*- coding: utf-8 -*-
"""Scenario veengras, doorlopende run 1970-2022 met overdracht van de watervoorraad (zoals run_doorlopend.py), Deelregio17.

Elke variant heeft zijn eigen spin-up (1970-1979 eerst eenmaal vanaf volle voorraden, daarna 1970-2022 met de eindtoestand van het vorige jaar).
De voorraad van zone 2 kan dus van jaar tot jaar leeglopen als het peilbeheer wegvalt; dat zie je niet in de run met onafhankelijke jaren.
Draai: python src/runs/run_scenario_veengras_doorlopend.py     Resultaat: data/2-interim/scenario_veengras_doorlopend.pkl"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
from openwater import lees_openwater_parameters
import run_scenario_veengras as S
from run_meerjarig import kern
from run_doorlopend import eindtoestand
JAREN = list(range(1970, 2023)); SPINUP = list(range(1970, 1980))
SCEN = ["baseline", "pl_veen", "pl_moer", "pl_beide", "br_beide"]

def keten(scen):
    par = lees_openwater_parameters(S.EXCEL); land, frac = None, None
    def stap(j):
        nonlocal land, frac
        u = draai_regio(S.EXCEL, scen, S.REGIO, S.REGIO, S.REGIO, S.REGIO, S.REGIO, landgebruik_df=S.tabel(), tijdreeks_pad=S.METEO, jaar=j,
                        afregeling=True, afregeling_pad=S.AFR, begin_voorraad=land, begin_ow_niet_peil_fractie=frac, ow_fallback=S.FALLBACK)
        assert u.balans_sluit() and u.balans_openwater_sluit(), (scen, j)
        return u
    for j in SPINUP: land, frac = eindtoestand(stap(j), par)
    rijen, bodem = [], []
    for j in JAREN:
        u = stap(j); d = kern(u, S.REGIO, j); d["scenario"] = scen
        # vulling van zone 2 (veengras): minimum en eind van het jaar als fractie van de maximale voorraad zone 2
        for naam, bt in (("veen", "Veen"), ("moer", "Moer")):
            v2 = [o.results["voorraad2_einde"].to_numpy()[:36] * o.area_m2 for k, o in u.profielobjecten.items() if f"|{bt}|Gras|" in k]
            a = [o.area_m2 for k, o in u.profielobjecten.items() if f"|{bt}|Gras|" in k]
            smax = [o.smax2 if hasattr(o, "smax2") else np.nan for k, o in u.profielobjecten.items() if f"|{bt}|Gras|" in k]
            if v2:
                tot = np.sum(v2, axis=0) / sum(a)           # mm gewogen
                d[f"vg_{naam}_zone2_min_mm"] = tot.min(); d[f"vg_{naam}_zone2_eind_mm"] = tot[-1]
        b = S.per_bodem(u); b["scenario"] = scen; b["jaar"] = j; bodem.append(b)
        rijen.append(d); land, frac = eindtoestand(u, par)
    return pd.DataFrame(rijen), pd.concat(bodem, ignore_index=True)

if __name__ == "__main__":
    with Pool(min(4, os.cpu_count() or 1)) as p: res = p.map(keten, SCEN)
    pd.to_pickle(dict(kern=pd.concat([r[0] for r in res], ignore_index=True), bodem=pd.concat([r[1] for r in res], ignore_index=True)), WERK / "scenario_veengras_doorlopend.pkl")
    print("klaar")
