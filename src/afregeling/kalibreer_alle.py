# -*- coding: utf-8 -*-
"""Afregeling per deelregio (2018, zonder Cauchy-vertraging, smax2 x 1): capillaire factor op de beregening (LHM-vraag beregening, jaar),
streefpeil_fractie (alle peilvormen gelijk) op het peilbeheer in het zomerhalfjaar (LHM vraag_peilbeheer, dekade 10-27; model = extern - beregening uit oppervlaktewater)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import sys, re, calendar, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from regiomodel import draai_regio
import run_meerjarig as RM
D=str(LHM)+os.sep
dagen=[]
for mo in range(1,13):
    n=calendar.monthrange(2018,mo)[1]; dagen+=[10,10,n-20]
dagen=np.array(dagen); Z=slice(9,27)
def lhm(i):
    x=pd.read_csv(D+f'VraagTekort_dec2018_reg{i}_m3s.csv',index_col=0); x.columns=[re.sub(str(i)+'$','',k) for k in x.columns]
    return x.vraag_beregening.to_numpy()*dagen*86400/1e6, x.vraag_peilbeheer.to_numpy()*dagen*86400/1e6
def model(r,cf,sp):
    u=draai_regio(RM.EXCEL,"baseline",r,r,r,r,r,landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,cap_factor=cf,streefpeil_fractie_override=sp)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,k: df.groupby("dekade")[k].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    opp=g(tl,'aanvoer_opp_m3'); ext=g(ow,'extern_m3') if ow is not None else np.zeros(36)
    return dict(opp=opp,gw=g(tl,'aanvoer_gw_m3'),pe=ext-opp,ext=ext,pa=g(tl,'aanvoer_peil_m3'),eta=g(tl,'eta_m3'),afv=g(ow,'afvoer_m3') if ow is not None else g(tl,'water_afgevoerd_m3'))
def calibreer(i):
    r=f'Deelregio{i}'; LB,LP=lhm(i)
    basis=model(r,1.0,None)
    out=dict(regio=r,lhm_ber=LB.sum(),lhm_peil_zomer=LP[Z].sum(),lhm_peil_jaar=LP.sum(),basis_ber=basis['opp'].sum(),basis_eta=basis['eta'].sum(),basis_peil_zomer=basis['pe'][Z].sum(),
             basis_extern=basis['ext'].sum())
    # 1) capillaire factor op de beregening (jaar), log-bisectie 1..8; beregening neemt af met de factor
    tgt=LB.sum(); lo,hi=1.0,8.0
    b_lo=basis['opp'].sum(); b_hi=model(r,hi,None)['opp'].sum()
    if b_lo<=tgt: cf=1.0; opm='model zit al op of onder LHM bij factor 1'
    elif b_hi>tgt: cf=hi; opm=f'LHM-beregening niet bereikt bij factor {hi:g}'
    else:
        for _ in range(14):
            mid=np.sqrt(lo*hi); v=model(r,mid,None)['opp'].sum()
            if v>tgt: lo=mid
            else: hi=mid
        cf=np.sqrt(lo*hi); opm=''
    # 2) streefpeil_fractie op het zomerpeilbeheer (alle peilvormen gelijk), raster 0,05..1,0 + lineaire interpolatie
    sps=np.round(np.arange(0.05,1.0001,0.05),2); pz=[]
    for sp in sps: pz.append(model(r,cf,float(sp))['pe'][Z].sum())
    pz=np.array(pz); tp=LP[Z].sum()
    gevoelig=(pz.max()-pz.min())>0.02*max(1.0,abs(tp))
    if not gevoelig: sp_opt=None; opm2='geen gevoeligheid voor streefpeil (geen peilgebied of geen peilaanvulling)'
    elif tp<=pz.min(): sp_opt=float(sps[0]); opm2='LHM-peilbeheer lager dan het model bij laagste fractie'
    elif tp>=pz.max(): sp_opt=float(sps[-1]); opm2='LHM-peilbeheer hoger dan het model bij fractie 1,0'
    else:
        k=np.where((pz[:-1]-tp)*(pz[1:]-tp)<=0)[0][0]
        sp_opt=float(sps[k]+(tp-pz[k])/(pz[k+1]-pz[k])*0.05) if pz[k+1]!=pz[k] else float(sps[k]); opm2=''
    cal=model(r,cf,sp_opt)
    corr=lambda a,b: float(np.corrcoef(a,b)[0,1]) if a.std()>0 and b.std()>0 else np.nan
    out.update(cap_factor=cf,streefpeil=sp_opt,opm_cap=opm,opm_peil=opm2,cal_ber=cal['opp'].sum(),cal_eta=cal['eta'].sum(),cal_peil_zomer=cal['pe'][Z].sum(),cal_peil_jaar=cal['pe'].sum(),
        cal_extern=cal['ext'].sum(),cal_peilaanv=cal['pa'].sum(),cal_afvoer=cal['afv'].sum(),basis_afvoer=basis['afv'].sum(),
        rmse_ber_basis=float(np.sqrt(np.mean((basis['opp'][Z]-LB[Z])**2))),rmse_ber_cal=float(np.sqrt(np.mean((cal['opp'][Z]-LB[Z])**2))),
        rmse_peil_basis=float(np.sqrt(np.mean((basis['pe'][Z]-LP[Z])**2))),rmse_peil_cal=float(np.sqrt(np.mean((cal['pe'][Z]-LP[Z])**2))),
        corr_ber_cal=corr(cal['opp'][Z],LB[Z]),corr_peil_basis=corr(basis['pe'][Z],LP[Z]),corr_peil_cal=corr(cal['pe'][Z],LP[Z]),
        dek_lhm_ber=LB,dek_lhm_peil=LP,dek_basis_ber=basis['opp'],dek_basis_peil=basis['pe'],dek_cal_ber=cal['opp'],dek_cal_peil=cal['pe'])
    print(r,round(cf,2),sp_opt,flush=True); return out
if __name__=="__main__":
    with Pool(2) as p: res=p.map(calibreer,range(1,22))
    pd.DataFrame(res).to_pickle('kalibratie_alle.pkl'); print('klaar')
