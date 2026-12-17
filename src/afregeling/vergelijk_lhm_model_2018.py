import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM
def een(r):
    u=draai_regio(RM.EXCEL,"baseline",r,r,r,r,r,landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False)
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,c: df.groupby("dekade")[c].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    return pd.DataFrame(dict(regio=r,dekade=range(1,37),extern=g(ow,'extern_m3') if ow is not None else 0.0,
        ber_opp=g(tl,'aanvoer_opp_m3'),ber_gw=g(tl,'aanvoer_gw_m3'),peilaanvulling=g(tl,'aanvoer_peil_m3'),
        ow_verdamping=g(ow,'verdamping_m3') if ow is not None else 0.0))
if __name__=="__main__":
    regs=[f'Deelregio{i}' for i in range(1,22)]
    with Pool(2) as p: res=p.map(een,regs)
    pd.concat(res).to_pickle('model2018_dekade.pkl'); print('ok')
