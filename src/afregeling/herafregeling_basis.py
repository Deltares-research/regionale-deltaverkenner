import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
import openwater as OW
import run_meerjarig as RM
def run(i):
    r=f'Deelregio{i}'
    u=draai_regio(RM.EXCEL,"baseline",r,r,r,r,r,landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,k: df.groupby("dekade")[k].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    return dict(i=i,opp=g(tl,'aanvoer_opp_m3'),net=OW.peilbeheer_netto_per_dekade(ow,tl)/1e6,eta=g(tl,'eta_m3').sum(),neerslag=u.tijdreeksen.neerslag_mm.to_numpy(float)[:36])
if __name__=="__main__":
    with Pool(2) as p: res=p.map(run,range(1,22))
    pd.to_pickle({r['i']:r for r in res},str(WERK/'herafregeling_basis.pkl')); print('klaar')
