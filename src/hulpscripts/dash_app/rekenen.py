# -*- coding: utf-8 -*-
"""Logica tussen scherm en model: change-tabel, controles, doorrekenen, samenvatten.
Geen Dash-afhankelijkheid, zodat alles los te testen is."""
import inspect

import numpy as np
import pandas as pd

import config
from regiomodel import draai_regio

BEH = config.BEHEERVORMEN        # zes beheervormen: niet beheerd, niet beheerd + peil, beregend_opp, ...
N_BEH = len(BEH)
KOL_BASE = [f"base_{k}" for k in config.BEHEER_SLEUTEL]
KOL_CHG = [f"chg_{k}" for k in config.BEHEER_SLEUTEL]
KOL_SCEN = [f"scen_{k}" for k in config.BEHEER_SLEUTEL]
BEH_NAAR_IDX = {b: i for i, b in enumerate(BEH)}


class InvoerFout(ValueError):
    """Fout in de invoer van de gebruiker; de tekst is bedoeld voor op het scherm."""


# ---- change-tabel (breed: één rij per bodemtype x landgebruik) ----------------------

def maak_wide(baseline_regio: pd.DataFrame) -> pd.DataFrame:
    """Brede tabel voor één regio: baseline per beheervorm, change = 0, scenario = baseline.
    Volgorde van bodemtypen en landgebruiken is die van de tabel Landgebruik."""
    b = baseline_regio
    if b.empty:
        raise InvoerFout("Geen baseline-rijen voor deze regio.")
    if b.duplicated(["bodemtype", "landgebruik", "beheer"]).any():
        raise InvoerFout("Dubbele rijen in de baseline van deze regio.")
    p = b.pivot_table(index=["bodemtype", "landgebruik"], columns="beheer", values="oppervlak_m2",
                      aggfunc="sum", sort=False).reindex(columns=BEH).fillna(0.0)
    w = p.reset_index()
    w.columns = ["bodemtype", "landgebruik"] + KOL_BASE
    for k in KOL_CHG:
        w[k] = 0.0
    return bereken_scenario(w)


def bereken_scenario(wide: pd.DataFrame) -> pd.DataFrame:
    w = wide.copy()
    for k in KOL_BASE + KOL_CHG:
        w[k] = pd.to_numeric(w[k], errors="coerce").fillna(0.0)
    for s, b, c in zip(KOL_SCEN, KOL_BASE, KOL_CHG):
        w[s] = w[b] + w[c]
    return w


def wide_uit_records(records: list) -> pd.DataFrame:
    """Records uit de DataTable -> wide. Niet-numerieke invoer wordt een InvoerFout."""
    w = pd.DataFrame(records)
    for k in KOL_CHG:
        ruw = w[k]
        num = pd.to_numeric(ruw, errors="coerce")
        slecht = ruw.notna() & (ruw.astype(str).str.strip() != "") & num.isna()
        if slecht.any():
            r = w[slecht].iloc[0]
            raise InvoerFout(f"'{ruw[slecht].iloc[0]}' is geen getal ({r['bodemtype']}, {r['landgebruik']}).")
    return bereken_scenario(w)


# ---- controles -----------------------------------------------------------------------

def controleer(wide: pd.DataFrame) -> pd.DataFrame:
    """Per bodemtype: som van het change-blok (moet 0 zijn) en kleinste scenariocel (>= 0)."""
    w = bereken_scenario(wide)
    rijen = []
    for bt, g in w.groupby("bodemtype", sort=False):
        som = float(g[KOL_CHG].to_numpy().sum())
        i = np.unravel_index(np.argmin(g[KOL_SCEN].to_numpy()), (len(g), N_BEH))
        min_cel = float(g[KOL_SCEN].to_numpy()[i])
        rijen.append({
            "bodemtype": bt,
            "som_change_m2": som,
            "som_ok": abs(som) <= config.TOLERANTIE_M2,
            "min_scenario_m2": min_cel,
            "min_ok": min_cel >= -config.TOLERANTIE_M2,
            "min_waar": f"{g.iloc[i[0]]['landgebruik']} / {BEH[i[1]]}",
            "n_gewijzigd": int((g[KOL_CHG].to_numpy() != 0).sum()),
        })
    return pd.DataFrame(rijen)


def alles_ok(controle: pd.DataFrame) -> bool:
    return bool(controle["som_ok"].all() and controle["min_ok"].all())


# ---- case <-> tabel -----------------------------------------------------------------

def wijzigingen_uit_wide(wide: pd.DataFrame) -> list:
    out = []
    for r in wide.itertuples(index=False):
        for beh, k in zip(BEH, KOL_CHG):
            v = float(getattr(r, k))
            if v != 0:
                out.append({"bodemtype": r.bodemtype, "landgebruik": r.landgebruik,
                            "beheer": beh, "delta_m2": v})
    return out


def pas_wijzigingen_toe(wide: pd.DataFrame, wijzigingen: list) -> pd.DataFrame:
    """Zet de opgeslagen change-waarden in de wide-tabel van de (huidige) baseline.
    Verwijst een wijziging naar een cel die niet (meer) bestaat, dan InvoerFout."""
    w = wide.copy()
    index = {(r.bodemtype, r.landgebruik): i for i, r in enumerate(w.itertuples(index=False))}
    for x in wijzigingen:
        sleutel = (x["bodemtype"], x["landgebruik"])
        if sleutel not in index or x["beheer"] not in BEH_NAAR_IDX:
            raise InvoerFout(f"De case verwijst naar {sleutel} / {x['beheer']}, dat niet in de tabel "
                             "Landgebruik voor deze regio staat.")
        w.loc[index[sleutel], KOL_CHG[BEH_NAAR_IDX[x["beheer"]]]] += float(x["delta_m2"])
    return bereken_scenario(w)


def wide_naar_lang(wide: pd.DataFrame, regio: str, scenario: str, kolommen=KOL_SCEN) -> pd.DataFrame:
    """Terug naar de platte tabel (scenario|regio|bodemtype|landgebruik|beheer|oppervlak_m2)."""
    delen = []
    for beh, k in zip(BEH, kolommen):
        d = wide[["bodemtype", "landgebruik"]].copy()
        d["beheer"] = beh
        d["oppervlak_m2"] = wide[k].to_numpy(dtype=float)
        delen.append(d)
    lang = pd.concat(delen, ignore_index=True)
    lang.insert(0, "regio", regio)
    lang.insert(0, "scenario", scenario)
    return lang


# ---- doorrekenen --------------------------------------------------------------------

def _draai(excel_pad, scenario, regio, meteo, schrikkeljaar, lg_df):
    sleutels = dict(
        scen_neerslag=meteo["neerslag"], scen_potverdamping=meteo["potverdamping"],
        scen_kwel=meteo["kwel"], scen_wegzijging=meteo["wegzijging"],
        schrikkeljaar=bool(schrikkeljaar), **config.EENHEDEN,
    )
    if "landgebruik_df" not in inspect.signature(draai_regio).parameters:
        raise RuntimeError("regiomodel.py mist de parameter 'landgebruik_df'. "
                           "Gebruik de nieuwste regiomodel.py uit de map model/.")
    return draai_regio(str(excel_pad), scenario, regio, landgebruik_df=lg_df, **sleutels)


def draai_baseline_en_case(excel_pad, baseline_tabel, regio, case_naam, wide, meteo, schrikkeljaar):
    """Rekent baseline en case door. Geeft (RegioUitvoer baseline, RegioUitvoer case).
    Alleen de gekozen regio gaat naar het model; de werkmappen worden alleen gelezen."""
    base_regio = baseline_tabel[(baseline_tabel["scenario"] == config.BASELINE)
                                & (baseline_tabel["regio"] == regio)]
    case_lang = wide_naar_lang(wide, regio, case_naam)
    lg = pd.concat([base_regio, case_lang], ignore_index=True)
    u_case = _draai(excel_pad, case_naam, regio, meteo, schrikkeljaar, lg)
    u_base = _draai(excel_pad, config.BASELINE, regio, meteo, schrikkeljaar, lg)
    return u_base, u_case


# ---- samenvatten --------------------------------------------------------------------

KENGETALLEN = [
    # (sleutel in profielen, label, eenheid, deler t.o.v. kolom)
    ("neerslag_m3", "Neerslag", "mln m³/jaar", 1e6),
    ("eta_m3", "Actuele verdamping (EAct)", "mln m³/jaar", 1e6),
    ("afvoer_regio_m3", "Afvoer regio (na open water)", "mln m³/jaar", 1e6),
    ("water_afgevoerd_m3", "Afvoer uit landprofielen", "mln m³/jaar", 1e6),
    ("ow_verdamping_m3", "Verdamping open water", "mln m³/jaar", 1e6),
    ("ow_extern_m3", "Extern water voor open water (inlaat/tekort)", "mln m³/jaar", 1e6),
    ("aanvoer_opp_m3", "Beregening uit oppervlaktewater", "mln m³/jaar", 1e6),
    ("aanvoer_gw_m3", "Beregening uit grondwater", "mln m³/jaar", 1e6),
    ("aanvoer_peil_m3", "Aanvoer peilbeheer (oppervlaktewater)", "mln m³/jaar", 1e6),
    ("zout_afgevoerd_mg", "Chloride afgevoerd", "ton/jaar", 1e9),
]


def jaartotalen(u) -> pd.Series:
    p = u.profielen
    uit = p[[k for k, *_ in KENGETALLEN if k in p.columns]].sum()
    ow = u.openwater
    uit["afvoer_regio_m3"] = float(u.afvoer_regio_per_dekade().sum())
    uit["ow_verdamping_m3"] = float(ow["verdamping_m3"].sum()) if ow is not None else 0.0
    uit["ow_extern_m3"] = float(ow["extern_m3"].sum()) if ow is not None else 0.0
    return uit


def vergelijk_kengetallen(u_base, u_case) -> pd.DataFrame:
    b, c = jaartotalen(u_base), jaartotalen(u_case)
    rijen = []
    for k, label, eenheid, deler in KENGETALLEN:
        verschil = (c[k] - b[k]) / deler
        rijen.append({"Kengetal": label, "Eenheid": eenheid,
                      "Baseline": b[k] / deler, "Case": c[k] / deler, "Verschil": verschil,
                      "Verschil %": (c[k] / b[k] - 1) * 100 if b[k] else np.nan})
    return pd.DataFrame(rijen)


def per_groep(u_base, u_case, groep: str) -> pd.DataFrame:
    """Jaartotalen per bodemtype / landgebruik / beheer; baseline, case en verschil (mln m³)."""
    cols = ["eta_m3", "water_afgevoerd_m3", "aanvoer_opp_m3", "aanvoer_gw_m3", "aanvoer_peil_m3"]
    b = u_base.profielen.groupby(groep)[["area_m2"] + cols].sum()
    c = u_case.profielen.groupby(groep)[["area_m2"] + cols].sum()
    alle = b.index.union(c.index)
    b, c = b.reindex(alle).fillna(0.0), c.reindex(alle).fillna(0.0)
    uit = pd.DataFrame({groep: alle})
    uit["Oppervlak baseline (km²)"] = b["area_m2"].to_numpy() / 1e6
    uit["Oppervlak case (km²)"] = c["area_m2"].to_numpy() / 1e6
    for k, naam in (("eta_m3", "EAct"), ("water_afgevoerd_m3", "Afvoer land"),
                    ("aanvoer_opp_m3", "Beregening opp"), ("aanvoer_gw_m3", "Beregening gw"),
                    ("aanvoer_peil_m3", "Aanvoer peil")):
        uit[f"{naam} baseline"] = b[k].to_numpy() / 1e6
        uit[f"{naam} case"] = c[k].to_numpy() / 1e6
        uit[f"{naam} Δ"] = (c[k].to_numpy() - b[k].to_numpy()) / 1e6
    return uit.reset_index(drop=True)


def per_dekade(u) -> pd.DataFrame:
    """Regiototalen per dekade, in mln m³ (voor de grafieken)."""
    t = u.totaal_per_dekade().reset_index()
    t["dekade"] = t["dekade"].astype(int)
    t = t.set_index("dekade")
    t["afvoer_regio_m3"] = u.afvoer_regio_per_dekade().reindex(t.index).values
    return t
