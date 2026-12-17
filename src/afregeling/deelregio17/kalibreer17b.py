import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd, re, itertools
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM, kalibreer17 as K
x=pd.read_csv(K.D+'VraagTekort_dec2018_reg17_m3s.csv',index_col=0); x.columns=[re.sub('17$','',k) for k in x.columns]
LB=K.LHM; LP=x.vraag_peilbeheer.to_numpy()*K.dagen*86400/1e6
Z=slice(9,27)
def run(par):
    cf,sp=par
    u=draai_regio(RM.EXCEL,"baseline","Deelregio17","Deelregio17","Deelregio17","Deelregio17","Deelregio17",landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,cap_factor=cf,smax2_factor=1.0,streefpeil_fractie_override=sp)
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,c: df.groupby("dekade")[c].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); ext=g(ow,'extern_m3'); pe=ext-opp
    return dict(cap=cf,sp=sp,ber=opp.sum(),peil_zomer=pe[Z].sum(),peil_jaar=pe.sum(),eta=g(tl,'eta_m3').sum(),
        rmse_ber_z=float(np.sqrt(np.mean((opp[Z]-LB[Z])**2))),rmse_peil_z=float(np.sqrt(np.mean((pe[Z]-LP[Z])**2))),
        corr_peil_z=float(np.corrcoef(pe[Z],LP[Z])[0,1]) if pe[Z].std()>0 else np.nan, corr_ber_z=float(np.corrcoef(opp[Z],LB[Z])[0,1]),
        opp=opp,pe=pe)
if __name__=="__main__":
    grid=list(itertools.product([1.0,1.5,2.0,2.3,2.6,3.0,3.5,4.0],[round(v,2) for v in np.arange(0.5,1.001,0.025)]))
    with Pool(2) as p: res=p.map(run,grid)
    df=pd.DataFrame(res); df.to_pickle('kal17b.pkl')
    d=df.drop(columns=['opp','pe']); 
    pd.set_option('display.width',220)
    print('LHM ber',LB.sum(),'LHM peil zomer',LP[Z].sum(),'jaar',LP.sum())
    d['score']=d.rmse_ber_z/d.rmse_ber_z.max()+d.rmse_peil_z/d.rmse_peil_z.max()
    print(d.sort_values('score').head(12).round(2).to_string())
    print(d[d.sp.isin([0.6,0.8])&d.cap.isin([1.0,2.3])].round(2).to_string())
