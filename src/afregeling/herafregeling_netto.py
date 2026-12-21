# -*- coding: utf-8 -*-
"""Herafregeling v2 (21 dec 2026): streefpeil_fractie en Cauchy-vertraging opnieuw bepaald op de NETTE LHM-reeks vraag_peilbeheer.
Model-peilbeheer = openwater.peilbeheer_netto_per_dekade (verdamping + wegzijging - neerslag - kwel op het peilbeheerde watervlak,
niet afgekapt, plus peilaanvulling land); beregening uit oppervlaktewater zit er niet in. cap_factor wordt overgenomen uit v1
(beregening hangt niet van het peilbeheer af). Raster streefpeil_fractie 0,05..1,0 stap 0,05; c in (0, 475, 1500).
Uitvoer: data/2-interim/herafregeling_raster.pkl (alle runs)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
import openwater as OW
import run_meerjarig as RM
V1=pd.read_excel(INVOER/'afregeling_v1_LHM2018.xlsx',sheet_name='Regio_afregeling').set_index('regio')
SPS=[float(x) for x in np.round(np.arange(0.05,1.0001,0.05),2)]
def run(par):
    i,c,sp=par; r=f'Deelregio{i}'
    cf=V1.loc[r,'cap_factor']; cf=1.0 if pd.isna(cf) else float(cf)
    kw=dict(cap_factor=cf,streefpeil_fractie_override=sp,afregeling=False)
    if c>0: kw.update(peil_weerstand_dagen=c,bergingscoefficient=0.1)
    u=draai_regio(RM.EXCEL,"baseline",r,r,r,r,r,landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,**kw)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,k: df.groupby("dekade")[k].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); ext=g(ow,'extern_m3') if ow is not None else np.zeros(36)
    net=OW.peilbeheer_netto_per_dekade(ow,tl)/1e6
    return dict(i=i,c=c,sp=sp,cf=cf,opp=opp,ext=ext,net=net,eta=g(tl,'eta_m3').sum(),neerslag=u.tijdreeksen.neerslag_mm.to_numpy(float)[:36],afv=g(ow,'afvoer_m3') if ow is not None else g(tl,'water_afgevoerd_m3'))
if __name__=="__main__":
    grid=[]
    for i in range(1,22):
        if i==13: grid.append((i,0,None)); continue
        grid.append((i,0,None))                      # basis (cap_factor v1, standaard streefpeil)
        for c in (0,475,1500):
            for sp in SPS: grid.append((i,c,sp))
        # v1-waarden (oude parameters) voor de vergelijking
        sp1=V1.loc[f'Deelregio{i}','streefpeil_fractie']; c1=V1.loc[f'Deelregio{i}','peil_weerstand_dagen']
        try:
            sp1=float(sp1); c1=int(float(c1)); grid.append((i,c1,round(sp1,6)))
        except Exception: pass
    print(len(grid),'runs',flush=True)
    with Pool(2) as p: res=p.map(run,grid,chunksize=4)
    pd.DataFrame(res).to_pickle(str(WERK/'herafregeling_raster.pkl')); print('klaar',flush=True)
