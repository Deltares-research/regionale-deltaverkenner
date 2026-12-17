import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd, itertools
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM, kalibreer17b as B
def run(par):
    cf,kf,kc,regel=par
    u=draai_regio(RM.EXCEL,"baseline","Deelregio17","Deelregio17","Deelregio17","Deelregio17","Deelregio17",landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,
                  cap_factor=cf,kritische_fractie_override=kf,kc_factor=kc,beregening_regel_override=regel,streefpeil_fractie_override=1.0,peil_weerstand_dagen=475,bergingscoefficient=0.1)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,k: df.groupby("dekade")[k].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); ext=g(ow,'extern_m3'); pe=ext-opp; Z=B.Z
    return dict(cap=cf,kritisch=kf,kc=kc,regel=regel,ber=opp.sum(),eta=g(tl,'eta_m3').sum(),tekort_vocht=g(tl,'tekort_vocht_m3').sum(),peil_zomer=pe[Z].sum(),
        rmse_ber_z=float(np.sqrt(np.mean((opp[Z]-B.LB[Z])**2))),corr_ber_z=float(np.corrcoef(opp[Z],B.LB[Z])[0,1]) if opp[Z].std()>0 else np.nan,
        rmse_peil_z=float(np.sqrt(np.mean((pe[Z]-B.LP[Z])**2))),opp=opp,pe=pe)
if __name__=="__main__":
    grid=list(itertools.product([1.0,1.5,2.0,2.5],[0.5,0.4,0.3,0.2,0.1],[1.0,0.9,0.8],['behoefte'])) + list(itertools.product([1.0],[0.5],[1.0],['veldcapaciteit']))
    with Pool(2) as p: res=p.map(run,grid)
    df=pd.DataFrame(res); df.to_pickle('kritisch17.pkl')
    pd.set_option('display.width',220)
    print(df.drop(columns=['opp','pe']).round(2).to_string())
