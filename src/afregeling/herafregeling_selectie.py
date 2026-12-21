# -*- coding: utf-8 -*-
"""Fase 2 herafregeling v2: uit het raster per (regio, c) het streefpeil dat het LHM-zomertotaal (netto reeks, dekade 10-27) haalt,
nog één run op dat punt, en de keuzeregel voor de vertraging (zelfde regel als v1). Uitvoer: data/2-interim/herafregeling_v2.pkl"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from multiprocessing import Pool
import kalibreer_alle as K
import herafregeling_netto as H
Z=K.Z; SPS=np.array(H.SPS)
R=pd.read_pickle(str(WERK/'herafregeling_raster.pkl'))
V1=H.V1
def sp_doel(pz,tp):
    gev=(pz.max()-pz.min())>0.02*max(1.0,abs(tp))
    if not gev: return None,'geen gevoeligheid voor streefpeil (geen peilgebied of geen peilaanvulling)'
    if tp<=pz.min(): return float(SPS[0]),'LHM-peilbeheer lager dan het model bij laagste fractie'
    if tp>=pz.max(): return float(SPS[-1]),'LHM-peilbeheer hoger dan het model bij fractie 1,0'
    k=np.where((pz[:-1]-tp)*(pz[1:]-tp)<=0)[0][0]
    return (float(SPS[k]+(tp-pz[k])/(pz[k+1]-pz[k])*0.05) if pz[k+1]!=pz[k] else float(SPS[k])),''
def raster(i,c):
    x=R[(R.i==i)&(R.c==c)&R.sp.notna()]; x=x[x.sp.isin(H.SPS)].drop_duplicates('sp').sort_values('sp')
    return np.array([n[Z].sum() for n in x.net])
def plan():
    taken=[]; info={}
    for i in range(1,22):
        if i==13: continue
        LB,LP=K.lhm(i); tp=LP[Z].sum()
        for c in (0,475,1500):
            sp,opm=sp_doel(raster(i,c),tp); info[(i,c)]=(sp,opm)
            taken.append((i,c,None if sp is None else round(sp,6)))
    return taken,info
def verfijn(par):
    """Bisectie binnen het rasterinterval rond sp (monotoon stijgend in 1 - fractie? nee: pz stijgt met sp) tot het zomertotaal binnen 0,3% van LHM ligt."""
    i,c,sp=par
    if sp is None: return H.run(par)
    LB,LP=K.lhm(i); tp=LP[Z].sum()
    if sp<=SPS[0]+1e-9 or sp>=SPS[-1]-1e-9: return H.run((i,c,round(sp,6)))
    lo=float(SPS[SPS<=sp+1e-9].max()); hi=float(SPS[SPS>sp+1e-9].min()) if (SPS>sp+1e-9).any() else lo
    x=H.run((i,c,round(sp,6))); best=x
    for _ in range(8):
        pz=x['net'][Z].sum()
        if abs(pz-tp)<=0.003*max(tp,1): break
        if pz<tp: lo=sp
        else: hi=sp
        sp=0.5*(lo+hi); x=H.run((i,c,round(sp,6)))
        if abs(x['net'][Z].sum()-tp)<abs(best['net'][Z].sum()-tp): best=x
    return best
if __name__=="__main__":
    taken,info=plan()
    with Pool(2) as p: res=p.map(verfijn,taken)
    pd.to_pickle(dict(runs=res,info=info),str(WERK/'herafregeling_v2.pkl')); print('klaar',len(res))
