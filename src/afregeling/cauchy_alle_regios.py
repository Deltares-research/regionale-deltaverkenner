import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd, itertools
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM
import kalibreer_alle as K
CAL=pd.read_pickle('kalibratie_alle.pkl').set_index('regio')
def model(r,cf,sp,c):
    u=draai_regio(RM.EXCEL,"baseline",r,r,r,r,r,landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,cap_factor=cf,streefpeil_fractie_override=sp,peil_weerstand_dagen=c,bergingscoefficient=0.1)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,k: df.groupby("dekade")[k].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); ext=g(ow,'extern_m3') if ow is not None else np.zeros(36)
    return opp,ext-opp,g(tl,'eta_m3').sum()
def run(par):
    i,c=par; r=f'Deelregio{i}'; LB,LP=K.lhm(i); Z=K.Z; cf=float(CAL.loc[r,'cap_factor'])
    sps=np.round(np.arange(0.05,1.0001,0.05),2); pz=[];rm=[];co=[]
    for sp in sps:
        opp,pe,eta=model(r,cf,float(sp),c); pz.append(pe[Z].sum()); rm.append(float(np.sqrt(np.mean((pe[Z]-LP[Z])**2))))
        co.append(float(np.corrcoef(pe[Z],LP[Z])[0,1]) if pe[Z].std()>0 else np.nan)
    pz=np.array(pz); tp=LP[Z].sum()
    gev=(pz.max()-pz.min())>0.02*max(1.0,abs(tp))
    if not gev: sp_t=None
    elif tp<=pz.min(): sp_t=float(sps[0])
    elif tp>=pz.max(): sp_t=float(sps[-1])
    else:
        k=np.where((pz[:-1]-tp)*(pz[1:]-tp)<=0)[0][0]; sp_t=float(sps[k]+(tp-pz[k])/(pz[k+1]-pz[k])*0.05) if pz[k+1]!=pz[k] else float(sps[k])
    opp,pe,eta=model(r,cf,sp_t,c) if sp_t is not None else model(r,cf,None,c)
    j=int(np.nanargmin(rm))
    print(r,c,sp_t,flush=True)
    return dict(regio=r,c=c,sp_totaal=sp_t,peil_zomer=pe[Z].sum(),lhm=tp,rmse=float(np.sqrt(np.mean((pe[Z]-LP[Z])**2))),corr=float(np.corrcoef(pe[Z],LP[Z])[0,1]) if pe[Z].std()>0 else np.nan,
        sp_beste_rmse=float(sps[j]) if gev else None,beste_rmse=rm[j] if gev else np.nan,beste_rmse_peil=pz[j],beste_corr=co[j] if gev else np.nan,ber=opp.sum(),eta=eta,pe=pe)
if __name__=="__main__":
    grid=[(i,c) for c in (475,1500) for i in range(1,22)]
    with Pool(2) as p: res=p.map(run,grid)
    pd.DataFrame(res).to_pickle('cauchy_alle.pkl'); print('klaar')
