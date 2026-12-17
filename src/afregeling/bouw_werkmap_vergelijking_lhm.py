import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import pandas as pd, numpy as np, re, calendar
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.worksheet.datavalidation import DataValidation
D=str(LHM)+os.sep
dagen=[]
for mo in range(1,13):
    n=calendar.monthrange(2018,mo)[1]; dagen+=[10,10,n-20]
dagen=np.array(dagen); mnd=['jan','feb','mrt','apr','mei','jun','jul','aug','sep','okt','nov','dec']
m=pd.read_pickle('model2018_dekade.pkl')
F='Arial'; kop=PatternFill('solid',start_color='1F3A4D'); inv=PatternFill('solid',start_color='FFF2CC'); sub=PatternFill('solid',start_color='DCE6EC')
def hdr(ws,r,vals,c0=1):
    for i,t in enumerate(vals):
        x=ws.cell(r,c0+i,t); x.font=Font(name=F,bold=True,color='FFFFFF',size=10); x.fill=kop; x.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
def put(ws,r,c,v,fmt=None,b=False,fill=None):
    x=ws.cell(r,c,v); x.font=Font(name=F,size=10,bold=b)
    if fmt: x.number_format=fmt
    if fill: x.fill=fill
    return x
wb=Workbook(); w0=wb.active; w0.title='Lees mij'
wd=wb.create_sheet('Dekade_data')
hdr(wd,1,['regio','dekade','maand','LHM vraag peilbeheer','LHM vraag beregening','model extern open water (inlaat)','model beregening uit oppervlaktewater','model beregening uit grondwater','model peilaanvulling land (zone 2)','model peilbeheer (= extern - beregening opp.)','LHM peilbeheer + beregening']); wd.row_dimensions[1].height=60
r=2
for i in range(1,22):
    x=pd.read_csv(D+f'VraagTekort_dec2018_reg{i}_m3s.csv',index_col=0); x.columns=[re.sub(str(i)+'$','',k) for k in x.columns]
    xs=x.mul(dagen*86400,axis=0)/1e6
    mm=m[m.regio==f'Deelregio{i}'].reset_index(drop=True)
    for k in range(36):
        put(wd,r,1,f'Deelregio{i}',b=True); put(wd,r,2,k+1); put(wd,r,3,f'{mnd[k//3]} {k%3+1}')
        put(wd,r,4,float(xs.vraag_peilbeheer[k]),'0.000'); put(wd,r,5,float(xs.vraag_beregening[k]),'0.000')
        put(wd,r,6,float(mm.extern[k]),'0.000'); put(wd,r,7,float(mm.ber_opp[k]),'0.000'); put(wd,r,8,float(mm.ber_gw[k]),'0.000'); put(wd,r,9,float(mm.peilaanvulling[k]),'0.000')
        put(wd,r,10,f'=F{r}-G{r}','0.000'); put(wd,r,11,f'=D{r}+E{r}','0.000'); r+=1
NR=r-1; wd.freeze_panes='D2'; wd.column_dimensions['A'].width=14
for c in range(4,12): wd.column_dimensions[L(c)].width=17
R=lambda col: f'Dekade_data!${col}$2:${col}${NR}'
def vergelijk(name,titel,zomer):
    ws=wb.create_sheet(name); put(ws,1,1,titel,b=True); put(ws,2,1,'Alle bedragen in mln m3. Model: basecase met meteo 2018, beregening_regel 1. Verhoudingen model / LHM; 1,0 betekent gelijk.')
    hdr(ws,4,['regio','LHM vraag beregening','model beregening uit oppervlaktewater','verhouding model / LHM','model beregening totaal (opp + grondwater)','LHM vraag peilbeheer','model peilbeheer (extern - beregening opp.)','verhouding model / LHM','LHM peilbeheer + beregening','model extern open water (inlaat)','verhouding model / LHM','model peilaanvulling land (informatief)','correlatie per dekade: beregening','correlatie per dekade: peilbeheer'])
    ws.row_dimensions[4].height=75
    crit=(f',{R("B")},">=10",{R("B")},"<=27"' if zomer else '')
    for i in range(1,22):
        rr=4+i; put(ws,rr,1,f'Deelregio{i}',b=True)
        s=lambda col: f'=SUMIFS({R(col)},{R("A")},$A{rr}{crit})'
        put(ws,rr,2,s('E'),'#,##0.0'); put(ws,rr,3,s('G'),'#,##0.0'); put(ws,rr,4,f'=IF(B{rr}>=0.5,C{rr}/B{rr},"")','0.0')
        put(ws,rr,5,f'=SUMIFS({R("G")},{R("A")},$A{rr}{crit})+SUMIFS({R("H")},{R("A")},$A{rr}{crit})','#,##0.0')
        put(ws,rr,6,s('D'),'#,##0.0'); put(ws,rr,7,s('J'),'#,##0.0'); put(ws,rr,8,f'=IF(F{rr}>=0.5,G{rr}/F{rr},"")','0.0')
        put(ws,rr,9,s('K'),'#,##0.0'); put(ws,rr,10,s('F'),'#,##0.0'); put(ws,rr,11,f'=IF(I{rr}>=0.5,J{rr}/I{rr},"")','0.0'); put(ws,rr,12,s('I'),'#,##0.0')
        a=2+36*(i-1); b=a+35
        if zomer: a+=9; b=2+36*(i-1)+26
        put(ws,rr,13,f'=IFERROR(CORREL(Dekade_data!$E${a}:$E${b},Dekade_data!$G${a}:$G${b}),"")','0.00')
        put(ws,rr,14,f'=IFERROR(CORREL(Dekade_data!$D${a}:$D${b},Dekade_data!$J${a}:$J${b}),"")','0.00')
    put(ws,26,1,'Totaal',b=True)
    for c in (2,3,5,6,7,9,10,12): put(ws,26,c,f'=SUM({L(c)}5:{L(c)}25)','#,##0.0',b=True)
    put(ws,26,4,'=C26/B26','0.0',b=True); put(ws,26,8,'=G26/F26','0.0',b=True); put(ws,26,11,'=J26/I26','0.0',b=True)
    ws.column_dimensions['A'].width=14
    for c in range(2,15): ws.column_dimensions[L(c)].width=15
    ws.freeze_panes='B5'; return ws
vj=vergelijk('Vergelijking_jaar','Vergelijking LHM-vraag en model, 2018, hele jaar (dekade 1-36)',False)
vz=vergelijk('Vergelijking_zomer','Vergelijking LHM-vraag en model, 2018, zomerhalfjaar (dekade 10-27)',True)
for ws,tag in ((vz,'zomer'),):
    for (c1,c2,tt,a) in ((2,3,'Beregening zomerhalfjaar 2018, mln m3','P4'),(6,7,'Peilbeheer zomerhalfjaar 2018, mln m3','P22')):
        ch=BarChart(); ch.type='col'; ch.title=tt; ch.width=24; ch.height=8.5
        for c in (c1,c2): ch.add_data(Reference(ws,min_col=c,min_row=4,max_row=25),titles_from_data=True)
        ch.set_categories(Reference(ws,min_col=1,min_row=5,max_row=25)); ch.x_axis.delete=False; ch.y_axis.delete=False
        ws.add_chart(ch,a)
gr=wb.create_sheet('Grafieken',1); put(gr,1,1,'Per dekade: LHM-vraag tegen model (kies de regio in de gele cel)',b=True)
put(gr,2,1,'Regio',b=True); put(gr,2,2,'Deelregio17',fill=inv,b=True)
dv=DataValidation(type='list',formula1='=Vergelijking_jaar!$A$5:$A$25',allow_blank=False); gr.add_data_validation(dv); dv.add('B2')
hdr(gr,4,['dekade','periode','LHM beregening','model beregening opp.','LHM peilbeheer','model peilbeheer (extern - ber. opp.)','model extern open water (inlaat)']); gr.row_dimensions[4].height=45
for k in range(1,37):
    rr=4+k; put(gr,rr,1,k); put(gr,rr,2,f'{mnd[(k-1)//3]} {(k-1)%3+1}')
    for c,col in ((3,'E'),(4,'G'),(5,'D'),(6,'J'),(7,'F')):
        put(gr,rr,c,f'=SUMIFS({R(col)},{R("A")},$B$2,{R("B")},$A{rr})','0.00')
for (cols,tt,a) in (((3,4),'Beregening per dekade, mln m3','I2'),((5,6,7),'Peilbeheer per dekade, mln m3 (LHM kan negatief zijn: netto afvoer)','I20')):
    ch=LineChart(); ch.title=tt; ch.width=22; ch.height=8.5
    for c in cols: ch.add_data(Reference(gr,min_col=c,min_row=4,max_row=40),titles_from_data=True)
    ch.set_categories(Reference(gr,min_col=2,min_row=5,max_row=40)); ch.x_axis.delete=False; ch.y_axis.delete=False; ch.x_axis.title='dekade'; ch.y_axis.title='mln m3 per dekade'
    gr.add_chart(ch,a)
gr.column_dimensions['A'].width=10
for c in range(2,8): gr.column_dimensions[L(c)].width=17

from openpyxl.chart import Series
ba=wb.create_sheet('Beregening_alle_regios',2)
put(ba,1,1,'Beregening per dekade, mln m3 per dekade, 2018: LHM-vraag (blauw) tegen model, beregening uit oppervlaktewater (rood), alle deelregio\'s',b=True)
put(ba,2,1,'Elke grafiek leest rechtstreeks uit blad Dekade_data. Eén regio groot en te kiezen met de keuzelijst: zie blad Grafieken (cel B2).')
for i in range(1,22):
    a=2+36*(i-1); b=a+35
    ch=LineChart(); ch.title=f'Deelregio{i}'; ch.width=13; ch.height=6.5
    for col,t,kl in ((5,'LHM','1F77B4'),(7,'model','D62728')):
        se=Series(Reference(wd,min_col=col,min_row=a,max_row=b),title=t); se.graphicalProperties.line.solidFill=kl; se.graphicalProperties.line.width=19000; se.smooth=False
        ch.series.append(se)
    ch.set_categories(Reference(wd,min_col=2,min_row=a,max_row=b)); ch.x_axis.delete=False; ch.y_axis.delete=False
    ch.x_axis.tickLblSkip=6; ch.legend.position='b'
    ba.add_chart(ch,f"{'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[((i-1)%3)*8]}{4+((i-1)//3)*14}")

t=['Vergelijking vraag naar water: LHM-kalibratiedata en ons model, 2018, voor peilbeheer en beregening',
'LHM: VraagTekort_dec2018_reg1..21_m3s.csv, kolommen vraag_peilbeheer en vraag_beregening, omgerekend van m3/s naar mln m3 per dekade (zie watertekort_uitgesplitst_LHM_2018_alleen_vraag.xlsx). Model: basecase 2018 (meteo uit meteo_dekaden_1970_2022_deelregios.xlsx, invoerwerkmap van 10 december met beregening_regel = 1, eigen streefpeil-waarden, open-waterparameters placeholders). De doorspoeling is bewust buiten de vergelijking gelaten.',
'Koppeling van de begrippen (mijn aanname, graag toetsen): LHM-beregening = beregening uit oppervlaktewater in het model (aanvoer_opp); beregening uit grondwater is geen vraag aan oppervlaktewater en staat apart. De inlaat (extern open water) van het model bevat alles wat het peilbeheerde open water van buiten haalt: de verdamping/het tekort van het watervlak, de peilaanvulling van het land en de onttrekking voor beregening uit oppervlaktewater. Het modelpeilbeheer is daarom extern min beregening uit oppervlaktewater. Daarnaast staat de som (LHM peilbeheer + LHM beregening) tegen de volledige inlaat.',
'Verschil in tekens: de LHM-vraag naar peilbeheer is per dekade netto en kan negatief zijn (winter: water afvoeren); het model heeft alleen een inlaat (nooit negatief). Over het jaar worden de negatieve en positieve dekaden bij LHM tegen elkaar weggestreept. Het zomerhalfjaar (blad Vergelijking_zomer) is daarom de zuiverste vergelijking voor peilbeheer.',
'Bladen: Beregening_alle_regios (21 kleine grafieken, beregening per dekade LHM tegen model); Vergelijking_jaar en Vergelijking_zomer (per regio, formules op Dekade_data; met correlatie van het verloop per dekade en grafieken); Grafieken (per dekade, kies een regio in cel B2); Dekade_data (alle waarden per regio en dekade).',
'Resultaten in het kort (zie bladen voor de details): (1) Beregening: het model komt per regio 1,4 tot 6 keer hoger uit dan de LHM-vraag (totaal 325 tegen 142 mln m3 uit oppervlaktewater), het verloop in de tijd klopt redelijk (correlatie 0,6 tot 0,9); Deelregio14, 10, 17 en 11 zitten het dichtst bij (factor 1,5 tot 2). (2) Peilbeheer in het zomerhalfjaar: LHM is in veel regio\'s veel groter dan het model (Deelregio17: 129 tegen 33; Deelregio18: 249 tegen 39; Deelregio8: 138 tegen 22), maar in Deelregio5 (44 tegen 128) en 6 (10 tegen 26) is het model juist hoger. De verhoudingen lopen sterk uiteen, dus er is geen eenvoudige schaalfactor. (3) Het model telt de peilaanvulling van het land (zone 2) mee in de inlaat; voor Deelregio5, 2, 3 en 9 is dat het grootste deel.',
'Beperkingen: het model is niet gekalibreerd; de open-waterparameters, streefpeil_fractie en max_capillaire_opstijging zijn schattingen. LHM-vraag bevat ook de vraag van het stedelijk gebied en andere functies die het model niet kent. Deelregio13 en 19 hebben vrijwel geen LHM-vraag. De gebruikte modelrun is de onafhankelijke run 2018 (begin vol); voor 2018 is het jaarresultaat identiek aan de doorlopende run.']
for i,s in enumerate(t,1):
    x=w0.cell(i,1,s); x.font=Font(name=F,size=11 if i==1 else 10,bold=i==1); x.alignment=Alignment(wrap_text=True,vertical='top')
w0.column_dimensions['A'].width=140
wb.save(str(RESULTATEN/'vergelijking_LHM_model_2018.xlsx'))
