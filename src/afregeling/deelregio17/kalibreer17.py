import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd, re, calendar, itertools
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM
D=str(LHM)+os.sep
dagen=[]
for mo in range(1,13):
    n=calendar.monthrange(2018,mo)[1]; dagen+=[10,10,n-20]
dagen=np.array(dagen)
x=pd.read_csv(D+'VraagTekort_dec2018_reg17_m3s.csv',index_col=0); x.columns=[re.sub('17$','',k) for k in x.columns]
LHM=(x.vraag_beregening.to_numpy()*dagen*86400/1e6)
def run(par):
    cf,sf,sp=par
    u=draai_regio(RM.EXCEL,"baseline","Deelregio17","Deelregio17","Deelregio17","Deelregio17","Deelregio17",landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,
                  cap_factor=cf,smax2_factor=sf,streefpeil_fractie_override=sp)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,c: df.groupby("dekade")[c].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); gw=g(tl,'aanvoer_gw_m3'); eta=g(tl,'eta_m3').sum(); ext=g(ow,'extern_m3'); pa=g(tl,'aanvoer_peil_m3'); afv=g(ow,'afvoer_m3').sum()
    z=slice(9,27)
    return dict(cap_factor=cf,smax2_factor=sf,streefpeil=sp,ber_opp=opp.sum(),ber_opp_zomer=opp[z].sum(),ber_gw=gw.sum(),eta=eta,extern=ext.sum(),peilaanv=pa.sum(),afvoer=afv,
        rmse=float(np.sqrt(np.mean((opp-LHM)**2))),corr=float(np.corrcoef(opp,LHM)[0,1]) if opp.std()>0 else np.nan,opp=opp)
if __name__=="__main__":
    grid=list(itertools.product([1,1.5,2,3,4,6],[1,1.5,2,3],[None,0.4,0.6,0.8,1.0]))
    with Pool(2) as p: res=p.map(run,grid)
    df=pd.DataFrame(res); df.to_pickle('kal17_grid.pkl')
    pd.set_option('display.width',220)
    print('LHM opp totaal',LHM.sum())
    print(df.drop(columns='opp').round(2).sort_values('rmse').head(25).to_string())
