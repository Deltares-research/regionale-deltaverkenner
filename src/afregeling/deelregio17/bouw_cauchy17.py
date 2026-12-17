import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, Reference
import kalibreer17b as B
df=pd.read_pickle('cauchy17.pkl')
F='Arial'; kop=PatternFill('solid',start_color='1F3A4D')
def hdr(ws,r,v):
    for i,t in enumerate(v,1):
        c=ws.cell(r,i,t); c.font=Font(name=F,bold=True,color='FFFFFF',size=10); c.fill=kop; c.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
def put(ws,r,c,v,fmt=None,b=False):
    x=ws.cell(r,c,v); x.font=Font(name=F,size=10,bold=b)
    if fmt: x.number_format=fmt
wb=Workbook(); w0=wb.active; w0.title='Lees mij'
w1=wb.create_sheet('Raster'); put(w1,1,1,'Deelregio17, 2018: vertraagde uitwisseling open water -> zone 2 (Cauchy), bergingscoefficient 0,1, mln m3',b=True)
put(w1,2,1,'c = weerstand in dagen (0 = oude gedrag, directe aanvulling); tau = 0,1 x c. Kolom LHM: beregening 12,95; peilbeheer zomer 129,4. Peilbeheer model = extern open water min beregening uit oppervlaktewater.')
hdr(w1,4,['c (dagen)','tau (dagen)','cap_factor','streefpeil_fractie','beregening opp.','ETa land','extern open water','peilaanvulling land','afvoer regio','peilbeheer zomer','RMSE peilbeheer per dekade (zomer)','correlatie peilbeheer (zomer)','RMSE beregening per dekade (zomer)']); w1.row_dimensions[4].height=60
for i,r in enumerate(df.itertuples(),5):
    for c,v,f in ((1,r.c_dagen,'0.0'),(2,r.c_dagen*0.1,'0.0'),(3,r.cap,'0.0'),(4,r.sp,'0.00'),(5,r.ber,'0.00'),(6,r.eta,'0.0'),(7,r.extern,'0.0'),(8,r.peilaanv,'0.0'),(9,r.afvoer,'0.0'),(10,r.peil_zomer,'0.0'),(11,r.rmse_peil_z,'0.00'),(12,r.corr_peil_z,'0.00'),(13,r.rmse_ber_z,'0.00')): put(w1,i,c,v,f)
for c in range(1,14): w1.column_dimensions[L(c)].width=15
w1.freeze_panes='A5'
def pick(c,cf,sp): return df[(df.c_dagen==c)&(df.cap==cf)&(np.isclose(df.sp,sp))].iloc[0]
v={'oud (c=0; fractie 0,8)':pick(0,1.0,0.8),'Cauchy c=475; fractie 1,0':pick(475,1.0,1.0),'Cauchy c=475; fractie 1,0; factor 2,3':pick(475,2.3,1.0),'Cauchy c=475; fractie 0,8; factor 2,3':pick(475,2.3,0.8)}
w2=wb.create_sheet('Dekade'); mnd=['jan','feb','mrt','apr','mei','jun','jul','aug','sep','okt','nov','dec']
hdr(w2,1,['dekade','periode','LHM peilbeheer']+['model peilbeheer: '+k for k in v]+['LHM beregening']+['model beregening: '+k for k in v]); w2.row_dimensions[1].height=75
for k in range(36):
    rr=2+k; put(w2,rr,1,k+1); put(w2,rr,2,f'{mnd[k//3]} {k%3+1}'); put(w2,rr,3,float(B.LP[k]),'0.00')
    for j,(n,r) in enumerate(v.items()): put(w2,rr,4+j,float(r.pe[k]),'0.00')
    put(w2,rr,8,float(B.LB[k]),'0.00')
    for j,(n,r) in enumerate(v.items()): put(w2,rr,9+j,float(r.opp[k]),'0.00')
put(w2,38,2,'Som',b=True)
for c in range(3,13): put(w2,38,c,f'=SUM({L(c)}2:{L(c)}37)','0.0',b=True)
for (cols,tt,a) in ((list(range(3,8)),'Peilbeheer per dekade, Deelregio17 2018, mln m3','N2'),(list(range(8,13)),'Beregening uit oppervlaktewater per dekade, mln m3','N20')):
    ch=LineChart(); ch.title=tt; ch.width=24; ch.height=9
    for c in cols: ch.add_data(Reference(w2,min_col=c,min_row=1,max_row=37),titles_from_data=True)
    ch.set_categories(Reference(w2,min_col=2,min_row=2,max_row=37)); ch.x_axis.delete=False; ch.y_axis.delete=False; ch.x_axis.tickLblSkip=3
    w2.add_chart(ch,a)
for c in range(1,13): w2.column_dimensions[L(c)].width=16
t=['Vertraagde uitwisseling open water -> zone 2 (Cauchy) in het model, getest op Deelregio17, 2018',
'Nieuw in de code (bodemprofielen.py en regiomodel.py): parameters peil_weerstand_dagen (c, dagen; standaard 0 = oude gedrag) en bergingscoefficient (mu, standaard 0,1), te zetten in blad Algemeen (peil_weerstand_dagen en bergingscoefficient_zone2) of als argument van draai_regio. Responstijd tau = mu x c. Per dekade wordt het deel 1 - exp(-dagen / tau) van het verschil met het streefpeil aangevuld. Alleen de richting open water -> zone 2 is vertraagd; het teveel boven smax2 gaat nog direct als overstort weg.',
'Controle: met c = 0 zijn de uitkomsten identiek aan de milestone van 11 december (referentietest OK, balansen sluiten ook met vertraging).',
'Uitkomst: met c = 475 dagen, mu = 0,1 (tau 47,5 dagen), streefpeil_fractie 1,0 en de oorspronkelijke capillaire opstijging komt het peilbeheer in het zomerhalfjaar op 125,9 mln m3 (LHM 129,4) en daalt de fout per dekade van 7,1 naar 5,4. Het streefpeil is dan gelijk aan het overstortpeil en valt als kalibratieparameter weg.',
'Beperking: de beregening blijft dan 23,9 (LHM 12,95). Verhoog je de capillaire opstijging (factor 2,3) om de beregening te treffen, dan stijgt het peilbeheer naar 220 (RMSE 9,2): de extra opstijging uit zone 2 moet weer uit het open water worden aangevuld. Beide LHM-getallen zijn dus met deze parameters niet tegelijk te treffen; dat wijst op een andere oorzaak van de te hoge beregening (Kc, kritische fractie, beregeningsregel, landgebruik) of op een te hoge ETa in het model.',
'Open vragen: (1) is 475 dagen de weerstand c of de responstijd tau (dan c = 4750 dagen bij mu = 0,1, en komt er bijna geen peilaanvulling: zie rijen c = 4750); (2) mu per bodemtype; (3) richting zone 2 -> open water; (4) of de client c per regio wil. Resultaten gelden voor één regio en één jaar.']
for i,s in enumerate(t,1):
    c=w0.cell(i,1,s); c.font=Font(name=F,size=11 if i==1 else 10,bold=i==1); c.alignment=Alignment(wrap_text=True,vertical='top')
w0.column_dimensions['A'].width=140
wb.save(str(RESULTATEN/'cauchy_Deelregio17.xlsx'))
