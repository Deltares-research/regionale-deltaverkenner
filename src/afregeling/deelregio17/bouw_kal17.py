import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import numpy as np, pandas as pd, re, itertools
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, Reference, Series
from regiomodel import draai_regio
import run_meerjarig as RM, kalibreer17 as K
x=pd.read_csv(K.D+'VraagTekort_dec2018_reg17_m3s.csv',index_col=0); x.columns=[re.sub('17$','',k) for k in x.columns]
LB=K.LHM; LP=x.vraag_peilbeheer.to_numpy()*K.dagen*86400/1e6
def rn(cf,sf,sp):
    u=draai_regio(RM.EXCEL,"baseline","Deelregio17","Deelregio17","Deelregio17","Deelregio17","Deelregio17",landgebruik_df=RM.LGDF,tijdreeks_pad=RM.METEO,jaar=2018,afregeling=False,cap_factor=cf,smax2_factor=sf,streefpeil_fractie_override=sp)
    tl,ow=u.tijd_lang,u.openwater
    g=lambda df,c: df.groupby("dekade")[c].sum().reindex(range(1,37),fill_value=0.0).to_numpy()/1e6
    return dict(opp=g(tl,'aanvoer_opp_m3'),gw=g(tl,'aanvoer_gw_m3'),ext=g(ow,'extern_m3'),pa=g(tl,'aanvoer_peil_m3'),eta=g(tl,'eta_m3'),afv=g(ow,'afvoer_m3'))
basis=rn(1,1,None); cal=rn(2.3,1,0.8)
fijn=pd.read_pickle('kal17_fijn.pkl')
F='Arial'; kop=PatternFill('solid',start_color='1F3A4D')
def hdr(ws,r,v):
    for i,t in enumerate(v,1):
        c=ws.cell(r,i,t); c.font=Font(name=F,bold=True,color='FFFFFF',size=10); c.fill=kop; c.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
def put(ws,r,c,v,fmt=None,b=False):
    x=ws.cell(r,c,v); x.font=Font(name=F,size=10,bold=b)
    if fmt: x.number_format=fmt
wb=Workbook(); w0=wb.active; w0.title='Lees mij'
# Gevoeligheid cap
w1=wb.create_sheet('Capillair_factor'); put(w1,1,1,'Deelregio17, 2018: effect van de factor op max_capillaire_opstijging (smax2 en streefpeil ongewijzigd), mln m3',b=True)
hdr(w1,3,['cap_factor','beregening uit oppervlaktewater','verschil met LHM (12,95)','beregening uit grondwater','ETa land','extern open water','peilaanvulling land','afvoer regio','RMSE per dekade beregening (mln m3)','correlatie per dekade'])
w1.row_dimensions[3].height=48
for i,r in enumerate(fijn.itertuples(),4):
    for c,v,f in ((1,r.cap_factor,'0.0'),(2,r.ber_opp,'0.00'),(3,f'=B{i}-12.95','0.00;-0.00'),(4,r.ber_gw,'0.00'),(5,r.eta,'0.0'),(6,r.extern,'0.0'),(7,r.peilaanv,'0.0'),(8,r.afvoer,'0.0'),(9,r.rmse,'0.00'),(10,r.corr,'0.00')): put(w1,i,c,v,f)
# grid peil
import kalibreer17 as K2
w2=wb.create_sheet('Streefpeil_smax2'); put(w2,1,1,'Deelregio17, 2018, cap_factor 2,3: effect van streefpeil_fractie (alle peilprofielen gelijk) en smax2_factor op het peilbeheer, mln m3',b=True)
put(w2,2,1,'Beregening is bij alle combinaties 12,75: streefpeil en smax2 hebben geen invloed op de beregening. Alleen (1 - streefpeil) x smax2 telt, zie Lees mij.')
hdr(w2,4,['smax2_factor','streefpeil_fractie','beregening opp.','extern open water','model peilbeheer jaar (extern - beregening)','model peilbeheer zomer (dekade 10-27)','LHM peilbeheer zomer','peilaanvulling land','(1 - streefpeil) x smax2_factor','correlatie per dekade','RMSE per dekade'])
w2.row_dimensions[4].height=60
r0=5
for sf,sp in itertools.product([1.0,1.5,2.0],[None,0.7,0.8,0.9,0.95,1.0]):
    d=rn(2.3,sf,sp); pe=d['ext']-d['opp']
    for c,v,f in ((1,sf,'0.0'),(2,sp if sp is not None else 'basis (0,6/0,8)','0.00'),(3,d['opp'].sum(),'0.00'),(4,d['ext'].sum(),'0.0'),(5,pe.sum(),'0.0'),(6,pe[9:27].sum(),'0.0'),(7,LP[9:27].sum(),'0.0'),(8,d['pa'].sum(),'0.0'),(9,(1-sp)*sf if sp is not None else None,'0.00'),(10,float(np.corrcoef(pe,LP)[0,1]),'0.00'),(11,float(np.sqrt(np.mean((pe-LP)**2))),'0.00')):
        if v is not None: put(w2,r0,c,v,f)
    r0+=1
# dekade
w3=wb.create_sheet('Dekade_Deelregio17'); mnd=['jan','feb','mrt','apr','mei','jun','jul','aug','sep','okt','nov','dec']
hdr(w3,1,['dekade','periode','LHM beregening','model basis: beregening opp.','model gekalibreerd: beregening opp.','LHM peilbeheer','model basis: peilbeheer','model gekalibreerd: peilbeheer','model basis: ETa land','model gekalibreerd: ETa land'])
w3.row_dimensions[1].height=60
for k in range(36):
    rr=2+k; put(w3,rr,1,k+1); put(w3,rr,2,f'{mnd[k//3]} {k%3+1}')
    for c,v in ((3,LB[k]),(4,basis['opp'][k]),(5,cal['opp'][k]),(6,LP[k]),(7,basis['ext'][k]-basis['opp'][k]),(8,cal['ext'][k]-cal['opp'][k]),(9,basis['eta'][k]),(10,cal['eta'][k])): put(w3,rr,c,float(v),'0.00')
put(w3,39,2,'Som',b=True)
for c in range(3,11): put(w3,39,c,f'=SUM({L(c)}2:{L(c)}37)','0.0',b=True)
for (cols,tt,a) in (((3,4,5),'Beregening uit oppervlaktewater per dekade, Deelregio17 2018, mln m3','L2'),((6,7,8),'Peilbeheer per dekade, Deelregio17 2018, mln m3','L20')):
    ch=LineChart(); ch.title=tt; ch.width=22; ch.height=8.5
    for c in cols: ch.add_data(Reference(w3,min_col=c,min_row=1,max_row=37),titles_from_data=True)
    ch.set_categories(Reference(w3,min_col=2,min_row=2,max_row=37)); ch.x_axis.delete=False; ch.y_axis.delete=False; ch.x_axis.tickLblSkip=3
    w3.add_chart(ch,a)
w3.column_dimensions['B'].width=10
for w in (w1,w2,w3):
    for c in range(1,12): w.column_dimensions[L(c)].width=16
t=['Afregelen van Deelregio17 op de LHM-vraag naar beregening (2018)',
'Doel: de beregeningsvraag uit oppervlaktewater van het model (basis 23,9 mln m3) in de buurt van de LHM-vraag brengen (12,95 mln m3). Parameters: max_capillaire_opstijging (via een factor op alle bodemtypen), streefpeil_fractie en smax2 (via een factor op alle bodemtypen). Nieuw in regiomodel.draai_regio: argument smax2_factor (standaard 1,0).',
'Bevinding 1: de beregening hangt in dit model alleen af van de maximale capillaire opstijging. Met een factor 2,3 (10 naar 23 mm per dekade voor zand, leem, moer en veen; 5 naar 11,5 voor klei en zavel) komt de beregening op 12,75 mln m3. Zie blad Capillair_factor.',
'Bevinding 2: streefpeil_fractie en smax2 veranderen de beregening niet (12,75 bij elke combinatie), omdat zone 2 van de peilprofielen in de beregeningsperiode altijd genoeg water bevat voor de opstijging. Ze werken wel op het peilbeheer (extern open water, peilaanvulling). Bovendien zijn ze niet los te kalibreren: alleen (1 - streefpeil_fractie) x smax2, de ruimte onder de overstort, telt. Zie blad Streefpeil_smax2.',
'Bevinding 3: met cap_factor 2,3 en streefpeil_fractie 0,8 voor alle peilprofielen (smax2 ongewijzigd) komt ook het peilbeheer in het zomerhalfjaar op 130,0 mln m3 tegen 129,4 volgens LHM. Dat is een toevallig mooie overeenkomst: het peilbeheer reageert zeer sterk op de fractie (0,7 geeft 71, 0,9 geeft 212), en het verloop per dekade komt matig overeen (correlatie 0,55 tegen 0,87 bij het basismodel).',
'Kanttekeningen: (a) alleen 2018 en alleen Deelregio17; geen validatie op een ander jaar of regio. (b) Een hogere opstijging verhoogt ook de ETa: 629 naar 720 mln m3 (+14%); of dat klopt kan alleen met LHM-verdamping worden getoetst. (c) De LHM-beregeningsvraag is niet noodzakelijk hetzelfde begrip als de beregening uit oppervlaktewater van het model. (d) Een factor 2,3 op de capillaire opstijging is een grote correctie; het kan zijn dat andere oorzaken meespelen (Kc-waarden, kritische fractie, beregeningsregel, landgebruiksverdeling) en dat de factor die compenseert.',
'Gekalibreerde instelling (voorstel, nog niet in de invoerwerkmap): cap_factor 2,3; streefpeil_fractie 0,8 voor alle peilprofielen; smax2 ongewijzigd. Bladen: Capillair_factor, Streefpeil_smax2, Dekade_Deelregio17 (met grafieken).']
for i,s in enumerate(t,1):
    c=w0.cell(i,1,s); c.font=Font(name=F,size=11 if i==1 else 10,bold=i==1); c.alignment=Alignment(wrap_text=True,vertical='top')
w0.column_dimensions['A'].width=140
wb.save(str(RESULTATEN/'kalibratie_beregening_Deelregio17.xlsx'))
print('basis',basis['opp'].sum(),'cal',cal['opp'].sum(), 'eta',basis['eta'].sum(),cal['eta'].sum(),'peil zomer cal',(cal['ext']-cal['opp'])[9:27].sum(),'corr beregening cal',np.corrcoef(cal['opp'],LB)[0,1],'corr peil cal',np.corrcoef(cal['ext']-cal['opp'],LP)[0,1],'basis',np.corrcoef(basis['ext']-basis['opp'],LP)[0,1])
