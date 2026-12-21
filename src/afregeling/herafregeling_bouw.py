# -*- coding: utf-8 -*-
"""Fase 3 herafregeling v2: keuzeregel, tabel D2, afregelbestand (invoer) en vergelijkingswerkmap met grafieken inclusief neerslag.
Leest herafregeling_raster.pkl, herafregeling_basis.pkl en herafregeling_v2.pkl uit data/2-interim en schrijft daar beste_afregeling_v2.pkl;
herafregeling_werkmap.py maakt daarvan data/3-input/afregeling_v2_LHM2018_netto.xlsx en de vergelijkingswerkmap."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.worksheet.datavalidation import DataValidation
import kalibreer_alle as K
import herafregeling_netto as H
Z=K.Z
R=pd.read_pickle(str(WERK/'herafregeling_raster.pkl')); P=pd.read_pickle(str(WERK/'herafregeling_v2.pkl'))
runs2={(r['i'],r['c']):r for r in P['runs']}; info=P['info']
V1=H.V1
B0=pd.read_pickle(str(WERK/'herafregeling_basis.pkl'))
def basis(i): return B0[i]
def v1run(i):
    r0=R[(R.i==i)&(R.c==0)&R.sp.isna()].iloc[0]
    r=f'Deelregio{i}'; sp1=V1.loc[r,'streefpeil_fractie']; c1=V1.loc[r,'peil_weerstand_dagen']
    try:
        sp1=round(float(sp1),6); c1=int(float(c1))
        x=R[(R.i==i)&(R.c==c1)&(R.sp.round(6)==sp1)]
        return x.iloc[-1],sp1,c1
    except Exception:
        return r0,None,0
rmse=lambda a,b: float(np.sqrt(np.mean((a[Z]-b[Z])**2)))
corr=lambda a,b: float(np.corrcoef(a[Z],b[Z])[0,1]) if a[Z].std()>0 and b[Z].std()>0 else np.nan
rows=[]
for i in range(1,22):
    r=f'Deelregio{i}'; LB,LP=K.lhm(i); lhm=LP[Z].sum(); b=basis(i); v1,sp1,c1=v1run(i)
    cap=float(V1.loc[r,'cap_factor']) if i!=13 else 1.0
    opt={}
    for c in (0,475,1500):
        x=runs2.get((i,c))
        if x is None: continue
        opt[c]=dict(sp=x['sp'],pz=x['net'][Z].sum(),rmse=rmse(x['net'],LP),corr=corr(x['net'],LP),run=x,opm=info[(i,c)][1])
    keuze=0; reden=''
    if i==13: reden='LHM heeft hier geen beregening en geen peilbeheer; afregeling niet zinvol (controleer invoer/landgebruik).'
    elif i==19: reden='Geen peilgebied: streefpeil_fractie en vertraging niet van belang.'
    else:
        base=opt[0]; bestr=base['rmse']; bound0=(base['sp'] is not None) and base['sp']<=0.0501
        for c in (475,1500):
            o=opt[c]
            if o['sp'] is None: continue
            if abs(o['pz']-lhm)>0.03*max(lhm,1): continue
            ok_rmse=o['rmse']<0.9*base['rmse']
            ok_corr=(np.isnan(o['corr']) or np.isnan(base['corr'])) or o['corr']>=base['corr']-0.05
            if (ok_rmse and ok_corr) or (bound0 and abs(base['pz']-lhm)>0.03*max(lhm,1) and ok_rmse):
                if o['rmse']<bestr: keuze=c; bestr=o['rmse']
        if keuze==0:
            reden='Zonder vertraging: vertraging haalt de keuzeregel niet (RMSE niet >10% lager, of correlatie slechter, of LHM-totaal niet haalbaar).'
            if bound0: reden='Streefpeil_fractie aan ondergrens 0,05; LHM-peilbeheer ligt lager dan het model en vertraging lost dit niet op.'
        else:
            reden=f'Vertraging c={keuze} geeft RMSE {opt[keuze]["rmse"]:.2f} tegen {base["rmse"]:.2f} zonder vertraging.'
            if bound0 and abs(base['pz']-lhm)>0.03*max(lhm,1): reden+=' Zonder vertraging werd het LHM-totaal niet gehaald (ondergrens).'
    if i==13: cal=dict(b); sp=None; pz=b['net'][Z].sum()
    elif i==19: cal=opt[0]['run']; sp=None; pz=cal['net'][Z].sum()
    else:
        o=opt[keuze]; cal=o['run']; sp=o['sp']; pz=o['pz']
    afg_beperkt = (sp is not None) and (sp<=0.0501 or sp>=0.9999)
    if afg_beperkt and 'ondergrens' not in reden and 'bovengrens' not in reden and i not in (13,19):
        reden+=(' Streefpeil_fractie aan de ondergrens 0,05.' if sp<=0.0501 else ' Streefpeil_fractie aan de bovengrens 1,0.')
    rows.append(dict(n=i,regio=r,cap=cap,sp=sp,c=keuze if i not in(13,19) else 0,lhm_ber=LB.sum(),mod_ber=float(cal['opp'].sum()),lhm_pz=lhm,mod_pz=float(pz),
        rmse=rmse(cal['net'],LP),corr=corr(cal['net'],LP),rmse0=(opt[0]['rmse'] if opt else np.nan),eta_pct=float(cal['eta']/b['eta']-1),reden=reden,
        sp1=sp1,c1=c1,pz1=float(v1['net'][Z].sum()),rmse1=rmse(v1['net'],LP),corr1=corr(v1['net'],LP),
        d_lhm_ber=LB,d_lhm_net=LP,d_b_ber=b['opp'],d_b_net=b['net'],d_c_ber=cal['opp'],d_c_net=cal['net'],d_v1_net=v1['net'],neerslag=b['neerslag'],
        jaar_lhm=LP.sum(),jaar_mod=float(cal['net'].sum()),jaar_v1=float(v1['net'].sum()),neg_lhm=int((LP<0).sum()),neg_mod=int((cal['net']<0).sum()),neg_v1=int((v1['net']<0).sum())))
D=pd.DataFrame(rows); D.to_pickle(str(WERK/'beste_afregeling_v2.pkl'))
print(D[['n','cap','sp','c','sp1','c1','lhm_pz','mod_pz','pz1','rmse','rmse1','corr','corr1','eta_pct']].round(3).to_string())
