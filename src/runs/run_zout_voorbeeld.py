# -*- coding: utf-8 -*-
"""Voorbeeldrun met zout (chloride), Deelregio17, rekenjaar 2018, NIET afgeregeld.

LET OP: alle chlorideconcentraties hieronder zijn ILLUSTRATIEVE aannames om te laten zien hoe de zoutberekening werkt.
Ze zijn niet gekalibreerd en niet gevalideerd; de invoerwerkmap (alle chloride op 0 mg/l) wordt niet gewijzigd.
Draai:  python src/runs/run_zout_voorbeeld.py      Resultaat: data/4-output/runs/zout_voorbeeld_Deelregio17_2018.pkl (door de uitvoerbouwer te lezen)

Drie runs: 0 zonder zout (alle concentraties 0), 1 met zout, 2 met zout en een begrenzing van de doorspoeling.
Per run per dekade (regiosom): zoutbalans (in per bron, uit, verandering voorraad, residu), concentraties, doorspoeling en water.
Zout in kg Cl-; 1 mm x 1 mg/l = 1 mg/m2."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from regiomodel import draai_regio
from run_meerjarig import EXCEL, LGDF, METEO

REGIO, JAAR = "Deelregio17", 2018
ZOUT = dict(c0_1=30, c0_2=100, chloride_neerslag=5, chloride_kwelwater=150,
            chloride_peilwater=80, chloride_beregeningswater=80, chloride_spoelwater=80)   # mg/l, illustratief
KRITISCH = 250       # mg/l, drempel uit blad Gewas (alle gewassen) -- geen aanname van deze run
RUNS = {"0 zonder zout": None, "1 met zout": dict(ZOUT), "2 met zout, doorspoeling max 25 mm/dekade": dict(ZOUT, doorspoeling_cap=25)}
N = 36

def zoutbalans(u, z):
    """Regiosom per dekade; kg Cl-. Controle: in - uit - verandering voorraad = 0."""
    z = z or {}
    cn, ck, cb, cp, cs = (z.get(k, 0.0) for k in ("chloride_neerslag", "chloride_kwelwater", "chloride_beregeningswater", "chloride_peilwater", "chloride_spoelwater"))
    kol = ["neerslag_in", "kwel_in", "beregening_in", "peilwater_in", "spoelwater_in", "afvoer_uit", "wegzijging_uit", "dM1", "dM2"]
    t = {k: np.zeros(N) for k in kol}
    water = {k: np.zeros(N) for k in ("beregening_m3", "doorspoeling_m3", "afvoer_m3", "V1_m3", "V2_m3", "M1_kg", "M2_kg", "V1b_m3", "M1b_kg")}
    for o in u.profielobjecten.values():
        r, a = o.results, o.area_m2 / 1e6                       # mg/m2 x m2 / 1e6 = kg ; mm x m2 / 1000 = m3
        g = lambda c: r[c].to_numpy()[:N]
        s1, c1 = g("voorraad1_einde"), g("cl1_einde"); s2, c2 = g("voorraad2_einde"), g("cl2_einde")
        cl2_begin = np.concatenate(([o.c0_2], c2[:-1]))
        M1, M2 = g("massa1_einde"), g("massa2_einde")
        M1_0, M2_0 = o.s0_1 * o.c0_1, o.s0_2 * o.c0_2
        t["neerslag_in"] += g("neerslag") * cn * a; t["kwel_in"] += g("kwel") * ck * a
        t["beregening_in"] += g("beregening") * cb * a
        t["peilwater_in"] += g("aanvoer_peil") * (getattr(o, "chloride_peilwater", 0.0) and cp) * a
        t["spoelwater_in"] += g("doorspoeling") * cs * a
        t["afvoer_uit"] += g("zout_afgevoerd_totaal") * a; t["wegzijging_uit"] += -g("wegzijging") * cl2_begin * a
        t["dM1"] += np.diff(np.concatenate(([M1_0], M1))) * a; t["dM2"] += np.diff(np.concatenate(([M2_0], M2))) * a
        f = o.area_m2 / 1000.0
        water["beregening_m3"] += g("beregening") * f; water["doorspoeling_m3"] += g("doorspoeling") * f; water["afvoer_m3"] += g("water_afgevoerd_totaal") * f
        if o.bron_aanvoer in ("opp", "gw"):                    # beregende profielen: daar werkt de doorspoeling
            water["V1b_m3"] += s1 * f; water["M1b_kg"] += M1 * a
        water["V1_m3"] += s1 * f; water["V2_m3"] += s2 * f; water["M1_kg"] += M1 * a; water["M2_kg"] += M2 * a
    d = pd.DataFrame({**t, **water}); d.insert(0, "dekade", np.arange(1, N + 1))
    d["zout_in"] = d[["neerslag_in", "kwel_in", "beregening_in", "peilwater_in", "spoelwater_in"]].sum(axis=1)
    d["zout_uit"] = d["afvoer_uit"] + d["wegzijging_uit"]
    d["residu"] = d["zout_in"] - d["zout_uit"] - d["dM1"] - d["dM2"]
    d["cl_zone1_mgl"] = d["M1_kg"] * 1000 / d["V1_m3"].clip(lower=1e-9) * 1.0     # kg/m3 x 1000 = mg/l
    d["cl_zone1_beregend_mgl"] = np.where(d["V1b_m3"] > 1e-6, d["M1b_kg"] * 1000 / d["V1b_m3"].clip(lower=1e-9), np.nan)
    d["cl_zone2_mgl"] = d["M2_kg"] * 1000 / d["V2_m3"].clip(lower=1e-9)
    d["cl_afvoer_mgl"] = np.where(d["afvoer_m3"] > 1e-6, d["afvoer_uit"] * 1000 / d["afvoer_m3"].clip(lower=1e-9), np.nan)
    return d

def per_beheer(u):
    rij = []
    for o in u.profielobjecten.values():
        r = o.results; beheer = o.profiel_id.split("|")[-1]
        rij.append(dict(beheer=beheer, area_km2=o.area_m2 / 1e6, doorspoeling_mm=float(r["doorspoeling"].sum()),
                        zout_afgevoerd_kg=float(r["zout_afgevoerd_totaal"].sum()) * o.area_m2 / 1e6, cl2_eind=float(r["cl2_einde"].iloc[-1]),
                        cl1_gem_beheerd=float(r["cl1_einde"].iloc[9:27].mean()), water_afgevoerd_mm=float(r["water_afgevoerd_totaal"].sum())))
    df = pd.DataFrame(rij)
    g = df.groupby("beheer").apply(lambda x: pd.Series(dict(
        area_km2=x.area_km2.sum(), doorspoeling_mm=np.average(x.doorspoeling_mm, weights=x.area_km2),
        water_afgevoerd_mm=np.average(x.water_afgevoerd_mm, weights=x.area_km2),
        zout_afgevoerd_ton=x.zout_afgevoerd_kg.sum() / 1000, cl2_eind_mgl=np.average(x.cl2_eind, weights=x.area_km2))), include_groups=False)
    return g.reset_index()

if __name__ == "__main__":
    uit = {}
    for naam, z in RUNS.items():
        u = draai_regio(EXCEL, "baseline", REGIO, REGIO, REGIO, REGIO, REGIO, landgebruik_df=LGDF, tijdreeks_pad=METEO, jaar=JAAR, afregeling=False, zout=z)
        assert u.balans_sluit() and u.balans_openwater_sluit()
        d = zoutbalans(u, z)
        tl = u.tijd_lang
        uit[naam] = dict(dekade=d, beheer=per_beheer(u), zout=z,
                         water=dict(beregening_opp=tl.aanvoer_opp_m3.sum() / 1e6, beregening_gw=tl.aanvoer_gw_m3.sum() / 1e6, peil_land=tl.aanvoer_peil_m3.sum() / 1e6,
                                    doorspoeling=d.doorspoeling_m3.sum() / 1e6, afvoer_land=tl.water_afgevoerd_m3.sum() / 1e6, extern=u.openwater.extern_m3.sum() / 1e6,
                                    afvoer_regio=u.afvoer_regio_per_dekade().sum() / 1e6, eta=tl.eta_m3.sum() / 1e6))
        print(naam, "max |residu| zoutbalans (kg):", round(float(d.residu.abs().max()), 6), "| jaar zout in/uit (ton):", round(d.zout_in.sum() / 1000, 1), round(d.zout_uit.sum() / 1000, 1))
    pd.to_pickle(dict(regio=REGIO, jaar=JAAR, kritisch=KRITISCH, runs=uit), str(RESULTATEN / f"zout_voorbeeld_{REGIO}_{JAAR}.pkl"))
    print("klaar:", RESULTATEN / f"zout_voorbeeld_{REGIO}_{JAAR}.pkl")
