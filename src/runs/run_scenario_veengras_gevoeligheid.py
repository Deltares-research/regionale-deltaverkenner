# -*- coding: utf-8 -*-
"""Gevoeligheid van het veengras-scenario voor de capillaire koppeling (cap_koppeling_zone2 = 1, Staring-tabel).

Standaard (cap_koppeling_zone2 = 0) is de capillaire opstijging een vast plafond per dekade, onafhankelijk van de vulling van zone 2;
dan kan het wegvallen van peilbeheer de verdamping niet raken. Met de koppeling hangt de opstijging af van de afstand tot het grondwater
(de vulling van zone 2) en kan het land bij een lege zone 2 tekort krijgen. Er wordt een tijdelijke kopie van de invoerwerkmap gemaakt in data/2-interim/
(de oorspronkelijke wordt niet gewijzigd) met blad CapOpstijging (uit CapOpstijging_Staring.xlsx) en de schakelaars aan.
Draai: python src/runs/run_scenario_veengras_gevoeligheid.py <pad naar CapOpstijging_Staring.xlsx> [jaar ...]   (standaard 2018)"""
import os, sys, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd, openpyxl
from multiprocessing import Pool
import run_scenario_veengras as S

PLAFONDS = [20, 30, 50]

def werkmap_pad(plafond):   # ook in de processen van Pool (Windows start die zonder de variabelen uit __main__)
    return str(WERK / f"template_cap{plafond}.xlsx")

def maak_werkmap(cap_pad, plafond):
    uit = werkmap_pad(plafond); shutil.copy(S.EXCEL, uit)
    wb = openpyxl.load_workbook(uit)
    ws = wb["Algemeen"]
    rijen = {ws.cell(r, 1).value: r for r in range(2, ws.max_row + 1)}
    def zet(naam, waarde):
        if naam in rijen: ws.cell(rijen[naam], 2).value = waarde
        else:
            r = ws.max_row + 1; ws.cell(r, 1).value = naam; ws.cell(r, 2).value = waarde; rijen[naam] = r
    zet("cap_koppeling_zone2", 1); zet("zone2_dikte_m", 2.0); zet("cap_plafond_mm_dekade", float(plafond))
    t = pd.read_excel(cap_pad, sheet_name="CapOpstijging").iloc[:, :6]
    cs = wb.create_sheet("CapOpstijging")
    cs.append(list(t.columns))
    for rij in t.itertuples(index=False): cs.append(list(rij))
    wb.save(uit); return uit

def taak(a):
    plafond, scen, jaar = a
    S.EXCEL = werkmap_pad(plafond)
    return plafond, S.een((scen, jaar, False))

if __name__ == "__main__":
    cap_pad = sys.argv[1]; jaren = [int(x) for x in sys.argv[2:]] or [2018]
    for p in PLAFONDS: maak_werkmap(cap_pad, p)
    taken = [(p, s, j) for p in PLAFONDS for j in jaren for s in ["baseline", "br_beide", "pl_veen", "pl_moer", "pl_beide"]]
    with Pool(min(4, os.cpu_count() or 1)) as pool: res = pool.map(taak, taken, chunksize=1)
    fouten = [r for r in res if "fout" in r[1]]; print("fouten:", len(fouten), fouten[:2])
    k = pd.DataFrame([dict(r[1]["kern"], plafond=r[0]) for r in res if "fout" not in r[1]])
    b = pd.concat([r[1]["bodem"].assign(plafond=r[0]) for r in res if "fout" not in r[1]], ignore_index=True)
    pd.to_pickle(dict(kern=k, bodem=b), WERK / f"scenario_veengras_gevoeligheid_{'_'.join(map(str, jaren))}.pkl")
    print("klaar")
