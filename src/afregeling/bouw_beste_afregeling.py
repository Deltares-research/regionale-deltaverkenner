import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
K=pd.read_pickle('kalibratie_alle.pkl').set_index('regio'); C=pd.read_pickle('cauchy_alle.pkl')
rows=[]
for r in K.index:
    k=K.loc[r]; n=int(r.replace('Deelregio',''))
    opt={0:dict(sp=k.streefpeil,pz=k.cal_peil_zomer,rmse=k.rmse_peil_cal,corr=k.corr_peil_cal)}
    for c in (475,1500):
        x=C[(C.regio==r)&(C.c==c)].iloc[0]
        opt[c]=dict(sp=x.sp_totaal,pz=x.peil_zomer,rmse=x.rmse,corr=x['corr'])
    lhm=k.lhm_peil_zomer
    keuze=0; reden=''
    if r=='Deelregio19': reden='Geen peilgebied: streefpeil_fractie en vertraging niet van belang.'
    elif r=='Deelregio13': reden='LHM heeft hier geen beregening en geen peilbeheer; afregeling niet zinvol (controleer invoer/landgebruik).'
    else:
        base=opt[0]; best=0; bestr=base['rmse']
        for c in (475,1500):
            o=opt[c]
            if o['sp'] is None or np.isnan(o['sp']): continue
            if abs(o['pz']-lhm)>0.03*max(lhm,1): continue            # totaal niet haalbaar
            bound0 = base['sp']<=0.0501
            ok_rmse = o['rmse']<0.9*base['rmse']
            ok_corr = (np.isnan(o['corr']) or np.isnan(base['corr'])) or o['corr']>=base['corr']-0.05
            if (ok_rmse and ok_corr) or (bound0 and abs(base['pz']-lhm)>0.03*max(lhm,1) and ok_rmse):
                if o['rmse']<bestr: best=c; bestr=o['rmse']
        keuze=best
        if keuze==0:
            reden='Zonder vertraging: vertraging haalt de keuzeregel niet (RMSE niet >10% lager, of correlatie slechter, of LHM-totaal niet haalbaar).'
            if base['sp']<=0.0501: reden='Streefpeil_fractie aan ondergrens 0,05; LHM-peilbeheer ligt lager dan het model en vertraging lost dit niet op.'
        else:
            reden=f'Vertraging c={keuze} geeft RMSE {opt[keuze]["rmse"]:.2f} tegen {base["rmse"]:.2f} zonder vertraging.'
            if base['sp']<=0.0501 and abs(base['pz']-lhm)>0.03*max(lhm,1): reden+=' Zonder vertraging werd het LHM-totaal niet gehaald (ondergrens).'
    o=opt[keuze]
    rows.append(dict(n=n,regio=r,cap=float(k.cap_factor),sp=None if r in('Deelregio19',) else (float(o['sp']) if o['sp']==o['sp'] else None),c=keuze,
        lhm_ber=k.lhm_ber,mod_ber=(k.cal_ber if keuze==0 else float(C[(C.regio==r)&(C.c==keuze)].iloc[0].ber)),lhm_pz=lhm,mod_pz=o['pz'] if r!='Deelregio19' else k.cal_peil_zomer,rmse=o['rmse'],corr=o['corr'],
        rmse0=opt[0]['rmse'],eta_pct=(k.cal_eta/k.basis_eta-1),reden=reden))
D=pd.DataFrame(rows); D.to_pickle('beste_afregeling.pkl'); print(D.round(3).to_string())

wb=Workbook(); F='Arial'
hf=Font(name=F,bold=True,color='FFFFFF'); hfill=PatternFill('solid',fgColor='1F4E78')
thin=Side(style='thin',color='BBBBBB'); bd=Border(left=thin,right=thin,top=thin,bottom=thin)
ws=wb.active; ws.title='Lees mij'
txt=["Beste afregeling per deelregio (jaar 2018, LHM-vraag als referentie)",
"",
"Blad Regio_afregeling: per deelregio de waarden van de afregelparameters. Dit is het blad dat in de invoerwerkmap kan komen.",
"Blad Vergelijking: per deelregio de drie varianten (geen vertraging, c = 475, c = 1500) naast elkaar met de gekozen variant gemarkeerd.",
"",
"Parameters",
"- cap_factor: factor op max_capillaire_opstijging van alle bodemtypen (basis: Zand 10, Klei en zavel 5, Leem 10, Moer 10, Veen 10 mm/dekade). Bepaald zodat de beregening (jaar) gelijk is aan LHM. De absolute waarden staan in de kolommen rechts (formule: basis x factor).",
"- streefpeil_fractie: één waarde voor alle beheervormen met peil (in de huidige invoerwerkmap zijn dat 0,6 en 0,8 per beheervorm; de afregeling vervangt die door één waarde per regio). Bepaald zodat het peilbeheer in de zomer (dekade 10 t/m 27) gelijk is aan LHM.",
"- smax2_factor: 1,0 voor alle regio's. Alleen (1 - streefpeil_fractie) x smax2 telt, dus smax2 is niet los afregelbaar van de streefpeil_fractie.",
"- peil_weerstand_dagen (c): 0 = geen Cauchy-vertraging. Anders de weerstand c in dagen; de responstijd is bergingscoefficient_zone2 x c = 0,1 x c.",
"- bergingscoefficient_zone2: 0,1 (schatting van de client), alleen van belang als c > 0.",
"",
"Keuzeregel voor de vertraging",
"Vertraging (c = 475 of 1500 uit de test) is alleen gekozen als (a) het LHM-zomertotaal daarmee nog gehaald wordt (binnen 3%), (b) de RMSE per dekade minstens 10% lager is dan zonder vertraging en (c) de correlatie per dekade niet meer dan 0,05 slechter wordt; of als zonder vertraging het LHM-totaal niet gehaald werd (ondergrens streefpeil_fractie) en de RMSE daalt. Anders c = 0. Alleen twee waarden van c zijn getest; de optimale c kan ertussen liggen.",
"",
"Let op",
"- Eén droog jaar (2018); geen validatie op andere jaren.",
"- De totalen komen per constructie overeen met LHM; het tijdsverloop per dekade is niet gegarandeerd (zie kolommen RMSE en correlatie).",
"- De cap_factor verhoogt de verdamping (ETa) gemiddeld met 16% ten opzichte van de basis; LHM-ETa per deelregio ontbreekt nog als controle.",
"- Deelregio13: LHM heeft 0 beregening en 0 peilbeheer, de afregeling is niet zinvol. Deelregio19: geen peilgebied.",
"- Dit bestand vervangt geen invoerwerkmap; het model leest deze waarden nog niet per regio in."]
for i,t in enumerate(txt,1):
    c=ws.cell(i,1,t); c.font=Font(name=F,bold=(i in(1,6,12,15))); c.alignment=Alignment(wrap_text=True,vertical='top')
ws.column_dimensions['A'].width=130

# Regio_afregeling
w=wb.create_sheet('Regio_afregeling')
w['A1']='Basiswaarden max_capillaire_opstijging (mm/dekade)'; w['A1'].font=Font(name=F,bold=True)
bod=[('Zand',10),('Klei en zavel',5),('Leem',10),('Moer',10),('Veen',10)]
for j,(b,v) in enumerate(bod):
    w.cell(2,9+j,b).font=Font(name=F,bold=True); c=w.cell(3,9+j,v); c.font=Font(name=F,color='0000FF')
w['H3']='basis'; w['H3'].font=Font(name=F,bold=True)
hdr=['Deelregio','cap_factor','streefpeil_fractie','smax2_factor','peil_weerstand_dagen','bergingscoefficient_zone2']
hdr2=['max_cap Zand','max_cap Klei en zavel','max_cap Leem','max_cap Moer','max_cap Veen']
r0=5
heads=hdr+['']*0
w.cell(r0,1,'Deelregio'); 
cols=['Deelregio','cap_factor','streefpeil_fractie','smax2_factor','peil_weerstand_dagen (0 = uit)','bergingscoefficient_zone2']+hdr2+['LHM beregening jaar (mln m3)','Model beregening jaar','LHM peilbeheer zomer','Model peilbeheer zomer','RMSE per dekade peil','Correlatie per dekade peil','RMSE zonder vertraging','ETa-verandering t.o.v. basis','Toelichting']
for j,h in enumerate(cols,1):
    c=w.cell(r0,j,h); c.font=hf; c.fill=hfill; c.alignment=Alignment(wrap_text=True,vertical='center',horizontal='center'); c.border=bd
w.row_dimensions[r0].height=45
for i,r in D.iterrows():
    rr=r0+1+i
    vals=[r.regio,r.cap,r.sp,1.0,r.c,0.1]
    for j,v in enumerate(vals,1):
        if isinstance(v,float) and np.isnan(v): v=None
        c=w.cell(rr,j,v); c.font=Font(name=F,color='0000FF' if j>1 else '000000'); c.border=bd
    if r.sp is None or (isinstance(r.sp,float) and np.isnan(r.sp)): w.cell(rr,3,'n.v.t.').font=Font(name=F,color='0000FF')
    for j in range(5):
        c=w.cell(rr,7+j,f'=$B{rr}*{L(9+j)}$3'); c.font=Font(name=F); c.number_format='0.0'; c.border=bd
    rest=[r.lhm_ber,r.mod_ber,r.lhm_pz,r.mod_pz,r.rmse,r['corr'],r.rmse0,r.eta_pct,r.reden]
    for j,v in enumerate(rest,12):
        if isinstance(v,float) and np.isnan(v): v=None
        c=w.cell(rr,j,v); c.font=Font(name=F); c.border=bd
        c.number_format='0.0%' if j==19 else ('0.00' if j in(12,13,16,17,18) else '0.0')
    w.cell(rr,2).number_format='0.00'; w.cell(rr,3).number_format='0.00'; w.cell(rr,4).number_format='0.0'; w.cell(rr,5).number_format='0'; w.cell(rr,6).number_format='0.00'
    if r.c>0:
        for j in (5,): w.cell(rr,j).fill=PatternFill('solid',fgColor='FFF2CC')
    w.cell(rr,20).alignment=Alignment(wrap_text=False)
# wait: columns: 1..6 params, 7..11 maxcap, 12.. rest
w.column_dimensions['A'].width=14
for j in range(2,20): w.column_dimensions[L(j)].width=14
w.column_dimensions['T'].width=110
w.freeze_panes=w.cell(r0+1,2)
n_end=r0+len(D)
w.cell(n_end+2,1,'Blauwe cellen = invoerwaarden (uit de afregeling); geel = Cauchy-vertraging aan; max_cap-kolommen zijn formules (basis in rij 3 x cap_factor).').font=Font(name=F,italic=True)
for j in range(8,14): pass

# Vergelijking
v=wb.create_sheet('Vergelijking')
vh=['Deelregio','LHM peilbeheer zomer','Gekozen c',
 'c=0: streefpeil','c=0: model zomer','c=0: RMSE','c=0: corr',
 'c=475: streefpeil','c=475: model zomer','c=475: RMSE','c=475: corr',
 'c=1500: streefpeil','c=1500: model zomer','c=1500: RMSE','c=1500: corr']
for j,h in enumerate(vh,1):
    c=v.cell(1,j,h); c.font=hf; c.fill=hfill; c.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center'); c.border=bd
v.row_dimensions[1].height=32
for i,r in D.iterrows():
    k=K.loc[r.regio]; rr=2+i
    row=[r.regio,k.lhm_peil_zomer,int(r.c),k.streefpeil,k.cal_peil_zomer,k.rmse_peil_cal,k.corr_peil_cal]
    for c in (475,1500):
        x=C[(C.regio==r.regio)&(C.c==c)].iloc[0]; row+=[x.sp_totaal,x.peil_zomer,x.rmse,x['corr']]
    for j,val in enumerate(row,1):
        if isinstance(val,float) and np.isnan(val): val=None
        cc=v.cell(rr,j,val); cc.font=Font(name=F); cc.border=bd
        if j>1 and j!=3: cc.number_format='0.00' if j not in(2,5,9,13) else '0.0'
    # highlight chosen block
    blk={0:(4,7),475:(8,11),1500:(12,15)}[int(r.c)]
    for j in range(blk[0],blk[1]+1): v.cell(rr,j).fill=PatternFill('solid',fgColor='E2EFDA')
v.column_dimensions['A'].width=14
for j in range(2,16): v.column_dimensions[L(j)].width=12
v.freeze_panes='B2'
v.cell(len(D)+3,1,'Groen = gekozen variant. Leeg = niet haalbaar of niet van toepassing (geen peilgebied / LHM = 0). Model zomer en LHM in mln m3 (dekade 10 t/m 27).').font=Font(name=F,italic=True)
wb.save(str(RESULTATEN/'beste_afregeling_per_deelregio_2018.xlsx'))
