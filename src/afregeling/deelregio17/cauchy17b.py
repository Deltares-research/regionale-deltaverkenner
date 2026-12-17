import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd, itertools
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM, kalibreer17b as B
def run(par):
    c,cf,sp,sf=par
    u=draai_regio(RM.EXCEL,"baseline","Deelregio17","Deelregio17","Deelregio17","Deelregio17","Deelregio17",landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,
                  cap_factor=cf,smax2_factor=sf,streefpeil_fractie_override=sp,peil_weerstand_dagen=c,bergingscoefficient=0.1)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,k: df.groupby("dekade")[k].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); ext=g(ow,'extern_m3'); pe=ext-opp; Z=B.Z
    return dict(c=c,cap=cf,sp=sp,smax2f=sf,ber=opp.sum(),eta=g(tl,'eta_m3').sum(),extern=ext.sum(),peilaanv=g(tl,'aanvoer_peil_m3').sum(),afvoer=g(ow,'afvoer_m3').sum(),
        peil_zomer=pe[Z].sum(),rmse_peil_z=float(np.sqrt(np.mean((pe[Z]-B.LP[Z])**2))),corr_peil_z=float(np.corrcoef(pe[Z],B.LP[Z])[0,1]) if pe[Z].std()>0 else np.nan,opp=opp,pe=pe)
if __name__=="__main__":
    cs=[0,50,100,200,300,475,700,950,1500,2500,4750]; sps=[round(v,3) for v in np.arange(0.5,1.0001,0.025)]
    grid=list(itertools.product(cs,[2.3],sps,[1.0]))+[(475,2.3,0.8,1.0),(475,2.3,0.9,2.0),(475,2.3,0.7,1.5)]
    with Pool(2) as p: res=p.map(run,grid)
    df=pd.DataFrame(res); df.to_pickle('cauchy17b.pkl')
    pd.set_option('display.width',200)
    d=df[df.smax2f==1.0].drop(columns=['opp','pe'])
    print('beregening altijd',d.ber.round(2).unique())
    for c in cs:
        s=d[d.c==c]; i=s.rmse_peil_z.idxmin(); j=(s.peil_zomer-129.4).abs().idxmin()
        print(f"c={c:5}: beste RMSE sp={s.loc[i,'sp']:.3f} peil={s.loc[i,'peil_zomer']:.1f} rmse={s.loc[i,'rmse_peil_z']:.2f} corr={s.loc[i,'corr_peil_z']:.2f} | totaal-match sp={s.loc[j,'sp']:.3f} peil={s.loc[j,'peil_zomer']:.1f} rmse={s.loc[j,'rmse_peil_z']:.2f} corr={s.loc[j,'corr_peil_z']:.2f}")
    print(df[df.smax2f!=1.0].drop(columns=['opp','pe']).round(2).to_string())
    print(df[(df.c==475)&(df.smax2f==1.0)&(df.sp.isin([0.7,0.8,0.9]))].drop(columns=['opp','pe']).round(2).to_string())
