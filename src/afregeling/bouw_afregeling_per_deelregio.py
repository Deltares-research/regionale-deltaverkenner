import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.worksheet.datavalidation import DataValidation
d=pd.read_pickle('kalibratie_alle.pkl'); d['rn']=d.regio.str[9:].astype(int); d=d.sort_values('rn').reset_index(drop=True)
F='Arial'; kop=PatternFill('solid',start_color='1F3A4D'); inv=PatternFill('solid',start_color='FFF2CC'); warn=PatternFill('solid',start_color='FCE4D6')
def hdr(ws,r,v,c0=1):
    for i,t in enumerate(v):
        c=ws.cell(r,c0+i,t); c.font=Font(name=F,bold=True,color='FFFFFF',size=10); c.fill=kop; c.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
def put(ws,r,c,v,fmt=None,b=False,fill=None):
    x=ws.cell(r,c,v); x.font=Font(name=F,size=10,bold=b)
    if fmt: x.number_format=fmt
    if fill: x.fill=fill
    return x
wb=Workbook(); w0=wb.active; w0.title='Lees mij'
# Afregeling
w1=wb.create_sheet('Afregeling'); put(w1,1,1,'Afregeling per deelregio op de LHM-vraag 2018 (zonder Cauchy-vertraging, smax2 ongewijzigd), mln m3',b=True)
put(w1,2,1,'Capillaire factor: zo gekozen dat de beregening uit oppervlaktewater (jaar) gelijk is aan de LHM-vraag naar beregening. Streefpeil_fractie (alle peilvormen gelijk): zo gekozen dat het peilbeheer in het zomerhalfjaar (dekade 10-27; model = extern open water min beregening) gelijk is aan de LHM-vraag naar peilbeheer.')
h=['regio','capillaire factor','streefpeil_fractie','LHM beregening','model beregening basis','model beregening afgeregeld','ETa basis','ETa afgeregeld','ETa verandering %','LHM peilbeheer zomer','model peilbeheer zomer basis','model peilbeheer zomer afgeregeld','RMSE peilbeheer per dekade basis','RMSE peilbeheer per dekade afgeregeld','correlatie peilbeheer basis','correlatie peilbeheer afgeregeld','correlatie beregening afgeregeld','afvoer basis','afvoer afgeregeld','opmerking']
hdr(w1,4,h); w1.row_dimensions[4].height=75
for i,r in d.iterrows():
    rr=5+i; put(w1,rr,1,r.regio,b=True)
    put(w1,rr,2,float(r.cap_factor),'0.00'); 
    if r.streefpeil is not None and not (isinstance(r.streefpeil,float) and np.isnan(r.streefpeil)): put(w1,rr,3,float(r.streefpeil),'0.00')
    else: put(w1,rr,3,'n.v.t.')
    vals=[(4,r.lhm_ber),(5,r.basis_ber),(6,r.cal_ber),(7,r.basis_eta),(8,r.cal_eta)]
    for c,v in vals: put(w1,rr,c,float(v),'0.00' if c<7 else '0.0')
    put(w1,rr,9,f'=H{rr}/G{rr}-1','0.0%')
    for c,v in ((10,r.lhm_peil_zomer),(11,r.basis_peil_zomer),(12,r.cal_peil_zomer)): put(w1,rr,c,float(v),'0.0')
    for c,v in ((13,r.rmse_peil_basis),(14,r.rmse_peil_cal),(15,r.corr_peil_basis),(16,r.corr_peil_cal),(17,r.corr_ber_cal)):
        if not (isinstance(v,float) and np.isnan(v)): put(w1,rr,c,float(v),'0.00')
    put(w1,rr,18,float(r.basis_afvoer),'0.0'); put(w1,rr,19,float(r.cal_afvoer),'0.0')
    opm='; '.join(x for x in (r.opm_cap,r.opm_peil) if x)
    if r.regio=='Deelregio13': opm=(opm+'; ' if opm else '')+'LHM-beregening en -peilbeheer zijn 0 terwijl het model wel vraag rekent'
    put(w1,rr,20,opm)
    if abs(r.cal_eta/r.basis_eta-1)>0.15 or opm: 
        for c in (9,20): w1.cell(rr,c).fill=warn
for c in range(1,20): w1.column_dimensions[L(c)].width=14
w1.column_dimensions['T'].width=70; w1.freeze_panes='B5'
# Invoerwaarden
w2=wb.create_sheet('Invoerwaarden'); put(w2,1,1,'Resulterende invoerwaarden per deelregio (afgeleid van blad Afregeling)',b=True)
put(w2,2,1,'max_capillaire_opstijging_mm_dekade per bodemtype = huidige waarde in blad Bodem x capillaire factor. Let op: in de huidige invoerwerkmap is blad Bodem voor alle regio\'s gelijk; per regio verschillende waarden vragen een regio-afhankelijke tabel.')
base={'Zand':10,'Klei en zavel':5,'Leem':10,'Moer':10,'Veen':10}
hdr(w2,4,['regio','capillaire factor','streefpeil_fractie (alle peilvormen)']+[f'max opstijging {k} (nu {v})' for k,v in base.items()]); w2.row_dimensions[4].height=60
for i,r in d.iterrows():
    rr=5+i; put(w2,rr,1,r.regio,b=True); put(w2,rr,2,f'=Afregeling!B{rr}','0.00'); put(w2,rr,3,f'=Afregeling!C{rr}','0.00')
    for j,(k,v) in enumerate(base.items()): put(w2,rr,4+j,f'={v}*B{rr}','0.0')
for c in range(1,9): w2.column_dimensions[L(c)].width=18
# Dekade_data
w3=wb.create_sheet('Dekade_data'); mnd=['jan','feb','mrt','apr','mei','jun','jul','aug','sep','okt','nov','dec']
hdr(w3,1,['regio','dekade','periode','LHM beregening','model beregening basis','model beregening afgeregeld','LHM peilbeheer','model peilbeheer basis','model peilbeheer afgeregeld']); w3.row_dimensions[1].height=45
rr=2
for i,r in d.iterrows():
    for k in range(36):
        put(w3,rr,1,r.regio); put(w3,rr,2,k+1); put(w3,rr,3,f'{mnd[k//3]} {k%3+1}')
        for c,arr in ((4,r.dek_lhm_ber),(5,r.dek_basis_ber),(6,r.dek_cal_ber),(7,r.dek_lhm_peil),(8,r.dek_basis_peil),(9,r.dek_cal_peil)): put(w3,rr,c,float(arr[k]),'0.000')
        rr+=1
NR=rr-1; w3.freeze_panes='D2'
for c in range(1,10): w3.column_dimensions[L(c)].width=16
R=lambda col: f'Dekade_data!${col}$2:${col}${NR}'
# Grafieken
gr=wb.create_sheet('Grafieken',1); put(gr,1,1,'Per dekade: LHM-vraag, basismodel en afgeregeld model (kies de regio in de gele cel)',b=True)
put(gr,2,1,'Regio',b=True); put(gr,2,2,'Deelregio17',b=True,fill=inv)
dv=DataValidation(type='list',formula1='=Afregeling!$A$5:$A$25',allow_blank=False); gr.add_data_validation(dv); dv.add('B2')
put(gr,3,1,'Capillaire factor',b=True); put(gr,3,2,'=INDEX(Afregeling!$B$5:$B$25,MATCH($B$2,Afregeling!$A$5:$A$25,0))','0.00')
put(gr,3,3,'streefpeil_fractie',b=True); put(gr,3,4,'=INDEX(Afregeling!$C$5:$C$25,MATCH($B$2,Afregeling!$A$5:$A$25,0))','0.00')
hdr(gr,5,['dekade','periode','LHM beregening','model basis','model afgeregeld','LHM peilbeheer','model basis','model afgeregeld']); gr.row_dimensions[5].height=40
for k in range(1,37):
    rr=5+k; put(gr,rr,1,k); put(gr,rr,2,f'{mnd[(k-1)//3]} {(k-1)%3+1}')
    for c,col in ((3,'D'),(4,'E'),(5,'F'),(6,'G'),(7,'H'),(8,'I')): put(gr,rr,c,f'=SUMIFS({R(col)},{R("A")},$B$2,{R("B")},$A{rr})','0.000')
for (cols,tt,a) in (((3,4,5),'Beregening uit oppervlaktewater per dekade, mln m3','J2'),((6,7,8),'Peilbeheer per dekade, mln m3','J20')):
    ch=LineChart(); ch.title=tt; ch.width=22; ch.height=8.5
    for c in cols: ch.add_data(Reference(gr,min_col=c,min_row=5,max_row=41),titles_from_data=True)
    ch.set_categories(Reference(gr,min_col=2,min_row=6,max_row=41)); ch.x_axis.delete=False; ch.y_axis.delete=False; ch.x_axis.tickLblSkip=3
    gr.add_chart(ch,a)
gr.column_dimensions['B'].width=14
for c in range(3,9): gr.column_dimensions[L(c)].width=16
# staafgrafiek parameters
ba=BarChart(); ba.type='col'; ba.title='Capillaire factor per deelregio'; ba.width=22; ba.height=7
ba.add_data(Reference(w1,min_col=2,min_row=4,max_row=25),titles_from_data=True); ba.set_categories(Reference(w1,min_col=1,min_row=5,max_row=25)); ba.x_axis.delete=False; ba.y_axis.delete=False; ba.legend=None
w1.add_chart(ba,'V4')
t=['Afregeling per deelregio op de LHM-vraag 2018 (beregening en peilbeheer)',
'Methode: per deelregio twee parameters, onderling na elkaar bepaald. (1) Capillaire factor (vermenigvuldigt max_capillaire_opstijging van alle bodemtypen; bereik 1 tot 8): zo dat de beregening uit oppervlaktewater over het jaar gelijk is aan de LHM-vraag naar beregening (bisectie). (2) streefpeil_fractie voor alle peilvormen gelijk (raster 0,05 tot 1,0 met lineaire interpolatie): zo dat het peilbeheer in het zomerhalfjaar (model: extern open water min beregening uit oppervlaktewater) gelijk is aan de LHM-vraag naar peilbeheer. smax2 en de Cauchy-vertraging blijven ongewijzigd (vertraging uit); smax2 is niet los van de fractie af te regelen.',
'Bronnen: LHM-vraag uit VraagTekort_dec2018_reg*_m3s.csv (alleen vraag_beregening en vraag_peilbeheer); model: basecase met meteo 2018, invoerwerkmap van 10 december (beregening_regel 1), landgebruik uit blad Landgebruik.',
'Wat de uitkomsten zeggen: de totalen kloppen per constructie (beregening jaar en peilbeheer zomer vallen samen met LHM, behalve waar de grens van de zoekruimte is bereikt: zie kolom opmerking). De ETa stijgt in alle regio\'s door de hogere capillaire opstijging, met 6 tot 30% (gemiddeld circa 16%); Deelregio13, 21, 16, 20, 8 en 7 zitten boven de 20%. De correlatie van het peilbeheer per dekade verbetert in 8 van de 20 regio\'s en verslechtert in de rest; de RMSE verbetert in 10 van de 21 regio\'s (zie kolommen correlatie basis en afgeregeld); het zomertotaal passen betekent dus niet dat het verloop in de tijd klopt.',
'Bijzondere gevallen: Deelregio5 en 11: ook bij de laagste streefpeil_fractie (0,05) is het model-peilbeheer hoger dan LHM, het model-peilbeheer wordt dan waarschijnlijk vooral bepaald door de open-waterverdamping en het tekort van het watervlak. Deelregio13: LHM heeft geen beregening en geen peilbeheer; de capillaire factor loopt op tot 5,7 zonder dat de beregening 0 wordt. Deelregio19: geen peilgebied in het model, dus alleen de capillaire factor.',
'Kanttekeningen: één jaar (2018, een droog jaar); de factoren zijn jaar- en regiospecifiek en niet gevalideerd op andere jaren. Ze corrigeren mogelijk andere verschillen (Kc, landgebruik, definitie van de LHM-vraag). De ETa van LHM per deelregio ontbreekt nog. De huidige invoerwerkmap heeft één blad Bodem en één streefpeil_fractie voor alle regio\'s: per-regio-waarden vragen een nieuwe tabel in de invoer (voorstel: blad Regio_afregeling met capillaire factor en streefpeil_fractie per regio).']
for i,s in enumerate(t,1):
    c=w0.cell(i,1,s); c.font=Font(name=F,size=11 if i==1 else 10,bold=i==1); c.alignment=Alignment(wrap_text=True,vertical='top')
w0.column_dimensions['A'].width=140
wb.save(str(RESULTATEN/'afregeling_per_deelregio_2018.xlsx'))
