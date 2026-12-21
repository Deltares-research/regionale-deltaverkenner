# -*- coding: utf-8 -*-
"""Schrijft de afregelset v2 (invoerformaat) en de vergelijkingswerkmap met grafieken incl. neerslag uit data/2-interim/beste_afregeling_v2.pkl."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *
import numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.worksheet.datavalidation import DataValidation
D=pd.read_pickle(str(WERK/'beste_afregeling_v2.pkl')); SET='v2_LHM2018_netto'
F='Arial'; hf=Font(name=F,bold=True,color='FFFFFF'); hfill=PatternFill('solid',fgColor='1F4E78')
thin=Side(style='thin',color='BBBBBB'); bd=Border(left=thin,right=thin,top=thin,bottom=thin)
nn=lambda v: None if (v is None or (isinstance(v,float) and np.isnan(v))) else v
# ---------- 1. afregelset v2 in invoerformaat ----------
wb=Workbook(); ws=wb.active; ws.title='Lees mij'
txt=[("Afregelset v2_LHM2018_netto: afregeling per deelregio op de LHM-vraag van 2018, peilbeheer als netto reeks",1),"",
("Wat is veranderd ten opzichte van v1_LHM2018",1),
"De streefpeil_fractie en de keuze voor de Cauchy-vertraging zijn opnieuw bepaald tegen de netto LHM-reeks vraag_peilbeheer (zomerhalfjaar, dekade 10-27). Het model-peilbeheer is nu de netto reeks openwater.peilbeheer_netto_per_dekade (verdamping + wegzijging - neerslag - kwel op het peilbeheerde watervlak, niet afgekapt, plus de peilaanvulling van het land; zonder beregening en zonder afvoer van het land). In v1 was het model-peilbeheer de inlaat minus beregening uit oppervlaktewater. De cap_factor is overgenomen uit v1: de beregening hangt niet van het peilbeheer af.",
"",("Gebruik",1),
"Zelfde als v1: kopieer blad Regio_afregeling naar de invoerwerkmap in Excel, of geef het pad van dit bestand mee als afregeling_pad. Schakelaar afregeling_gebruiken in blad Algemeen.",
"",("Kolommen van Regio_afregeling",1),
"cap_factor: factor op max_capillaire_opstijging van alle bodemtypen (ongewijzigd t.o.v. v1).",
"streefpeil_fractie: één waarde per regio voor alle '+ peil'-beheervormen; nu bepaald op de netto peilbeheerreeks.",
"smax2_factor: 1,0. peil_weerstand_dagen: 0 = geen Cauchy-vertraging, anders weerstand c (dagen); bergingscoefficient_zone2: 0,1.",
"Een lege cel of 'n.v.t.' betekent: geen afregeling voor die parameter. Dat geldt voor Deelregio13 (hele rij) en Deelregio19 (streefpeil_fractie).",
"",("Beperkingen",1),
"Eén droog jaar (2018); geen validatie op andere jaren; geen ETa-controle tegen LHM; de afregeling is effectief en niet fysisch. Open bij de client: is 475 dagen de weerstand c of de responstijd, en wat telt LHM als overschot in de netto reeks (alleen watervlak, ook land, welk deel)."]
for i,t in enumerate(txt,1):
    b=isinstance(t,tuple); c=ws.cell(i,1,t[0] if b else t); c.font=Font(name=F,bold=b); c.alignment=Alignment(wrap_text=True,vertical='top')
ws.column_dimensions['A'].width=140
w=wb.create_sheet('Regio_afregeling')
cols=['regio','afregelset','cap_factor','streefpeil_fractie','smax2_factor','peil_weerstand_dagen','bergingscoefficient_zone2','toelichting']
for j,h in enumerate(cols,1):
    c=w.cell(1,j,h); c.font=hf; c.fill=hfill; c.border=bd; c.alignment=Alignment(horizontal='center',wrap_text=True)
for i,r in D.iterrows():
    rr=2+i; d13=r.regio=='Deelregio13'; spv=nn(r.sp)
    vals=[r.regio,SET,None if d13 else float(r.cap),(None if d13 else ('n.v.t.' if spv is None else float(spv))),None if d13 else 1.0,None if d13 else float(r.c),None if d13 else 0.1,
          'Geen afregeling: LHM heeft hier geen beregening en geen peilbeheer; standaardwaarden gebruikt.' if d13 else r.reden]
    for j,v in enumerate(vals,1):
        c=w.cell(rr,j,v); c.font=Font(name=F,color='0000FF' if j in(3,4,5,6,7) else '000000'); c.border=bd
        if j in(3,4): c.number_format='0.0000'
for j,x in enumerate([14,18,11,16,12,20,24,120],1): w.column_dimensions[L(j)].width=x
w.freeze_panes='B2'
g=wb.create_sheet('Resultaat_2018')
hd=['regio','LHM beregening jaar','Model beregening jaar','LHM peilbeheer zomer (netto)','Model peilbeheer zomer (netto)','RMSE peil per dekade','Correlatie peil per dekade','RMSE zonder vertraging','ETa-verandering t.o.v. basis']
for j,h in enumerate(hd,1):
    c=g.cell(1,j,h); c.font=hf; c.fill=hfill; c.border=bd; c.alignment=Alignment(horizontal='center',wrap_text=True)
for i,r in D.iterrows():
    row=[r.regio,r.lhm_ber,r.mod_ber,r.lhm_pz,r.mod_pz,r.rmse,r['corr'],r.rmse0,r.eta_pct]
    for j,v in enumerate(row,1):
        c=g.cell(2+i,j,nn(v)); c.font=Font(name=F); c.border=bd
        if j>1: c.number_format='0.0%' if j==9 else '0.00'
g.cell(len(D)+3,1,'Eenheid: mln m3 (beregening jaar, peilbeheer zomer dekade 10-27). Voor Deelregio13 is geen afregeling toegepast.').font=Font(name=F,italic=True)
for j in range(1,10): g.column_dimensions[L(j)].width=18
wb.save(str(INVOER/'afregeling_v2_LHM2018_netto.xlsx'))

# ---------- 2. vergelijkingswerkmap met neerslag ----------
kop=PatternFill('solid',start_color='1F3A4D'); inv=PatternFill('solid',start_color='FFF2CC'); warn=PatternFill('solid',start_color='FCE4D6')
def hdr(ws,r,v,c0=1):
    for i,t in enumerate(v):
        c=ws.cell(r,c0+i,t); c.font=Font(name=F,bold=True,color='FFFFFF',size=10); c.fill=kop; c.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
def put(ws,r,c,v,fmt=None,b=False,fill=None):
    x=ws.cell(r,c,v); x.font=Font(name=F,size=10,bold=b)
    if fmt: x.number_format=fmt
    if fill: x.fill=fill
    return x
wb=Workbook(); w0=wb.active; w0.title='Lees mij'
w1=wb.create_sheet('Afregeling')
put(w1,1,1,'Afregeling per deelregio op de LHM-vraag 2018: nieuwe set v2 (netto peilbeheer) naast v1, mln m3',b=True)
put(w1,2,1,'Capillaire factor (beregening, jaar) ongewijzigd. Streefpeil_fractie en Cauchy-vertraging (c) opnieuw bepaald tegen de netto LHM-reeks vraag_peilbeheer in het zomerhalfjaar (dekade 10-27). Model-peilbeheer = netto reeks (zie Lees mij). Kolommen v1 geven de oude waarden; de modelwaarden v1 zijn hier ook als netto reeks berekend, zodat ze vergelijkbaar zijn.')
h=['regio','cap_factor','streefpeil_fractie v2','c v2 (dagen)','streefpeil_fractie v1','c v1 (dagen)','LHM beregening jaar','model beregening v2','LHM peilbeheer zomer (netto)','model zomer v2','model zomer met v1-waarden','RMSE per dekade v2','RMSE per dekade v1-waarden','correlatie v2','correlatie v1-waarden','LHM peilbeheer jaar (netto)','model jaar v2','negatieve dekaden LHM','negatieve dekaden model v2','ETa verandering v2 t.o.v. basis','verandering ten opzichte van v1','toelichting']
hdr(w1,4,h); w1.row_dimensions[4].height=75
for i,r in D.iterrows():
    rr=5+i; put(w1,rr,1,r.regio,b=True); put(w1,rr,2,float(r.cap),'0.00')
    put(w1,rr,3,'n.v.t.' if nn(r.sp) is None else float(r.sp),'0.000'); put(w1,rr,4,int(r.c),'0')
    put(w1,rr,5,'n.v.t.' if nn(r.sp1) is None else float(r.sp1),'0.000'); put(w1,rr,6,int(r.c1),'0')
    for c,v in ((7,r.lhm_ber),(8,r.mod_ber),(9,r.lhm_pz),(10,r.mod_pz),(11,r.pz1)): put(w1,rr,c,float(v),'0.0')
    for c,v in ((12,r.rmse),(13,r.rmse1),(14,r['corr']),(15,r.corr1)):
        if nn(v) is not None: put(w1,rr,c,float(v),'0.00')
    put(w1,rr,16,float(r.jaar_lhm),'0.0'); put(w1,rr,17,float(r.jaar_mod),'0.0'); put(w1,rr,18,int(r.neg_lhm),'0'); put(w1,rr,19,int(r.neg_mod),'0'); put(w1,rr,20,float(r.eta_pct),'0.0%')
    ch=[]
    if r.regio not in('Deelregio13','Deelregio19'):
        if nn(r.sp1) is not None and nn(r.sp) is not None and abs(r.sp-r.sp1)>0.02: ch.append(f'streefpeil {r.sp1:.2f} naar {r.sp:.2f}')
        if int(r.c)!=int(r.c1): ch.append(f'c {int(r.c1)} naar {int(r.c)}')
    put(w1,rr,21,'; '.join(ch) if ch else ('geen' if r.regio not in('Deelregio13','Deelregio19') else 'n.v.t.'))
    put(w1,rr,22,r.reden)
    if ch:
        for c in (21,): w1.cell(rr,c).fill=warn
for c in range(1,22): w1.column_dimensions[L(c)].width=14
w1.column_dimensions['U'].width=34; w1.column_dimensions['V'].width=80; w1.freeze_panes='B5'
# Dekade_data
w3=wb.create_sheet('Dekade_data'); mnd=['jan','feb','mrt','apr','mei','jun','jul','aug','sep','okt','nov','dec']
hdr(w3,1,['regio','dekade','periode','neerslag (mm/dekade)','LHM beregening','model beregening basis','model beregening afgeregeld (v2)','LHM peilbeheer (netto)','model peilbeheer basis (netto)','model peilbeheer afgeregeld v2 (netto)','model peilbeheer met v1-waarden (netto)']); w3.row_dimensions[1].height=60
rr=2
for i,r in D.iterrows():
    for k in range(36):
        put(w3,rr,1,r.regio); put(w3,rr,2,k+1); put(w3,rr,3,f'{mnd[k//3]} {k%3+1}')
        for c,arr in ((4,r.neerslag),(5,r.d_lhm_ber),(6,r.d_b_ber),(7,r.d_c_ber),(8,r.d_lhm_net),(9,r.d_b_net),(10,r.d_c_net),(11,r.d_v1_net)): put(w3,rr,c,float(arr[k]),'0.000')
        rr+=1
NR=rr-1; w3.freeze_panes='D2'
for c in range(1,12): w3.column_dimensions[L(c)].width=16
R=lambda col: f'Dekade_data!${col}$2:${col}${NR}'
gr=wb.create_sheet('Grafieken',1); put(gr,1,1,'Per dekade: LHM-vraag, basismodel en afgeregeld model (v2, netto peilbeheer), met neerslag (kies de regio in de gele cel)',b=True)
put(gr,2,1,'Regio',b=True); put(gr,2,2,'Deelregio12',b=True,fill=inv)
dv=DataValidation(type='list',formula1='=Afregeling!$A$5:$A$25',allow_blank=False); gr.add_data_validation(dv); dv.add('B2')
put(gr,3,1,'Capillaire factor',b=True); put(gr,3,2,'=INDEX(Afregeling!$B$5:$B$25,MATCH($B$2,Afregeling!$A$5:$A$25,0))','0.00')
put(gr,3,3,'streefpeil_fractie v2',b=True); put(gr,3,4,'=INDEX(Afregeling!$C$5:$C$25,MATCH($B$2,Afregeling!$A$5:$A$25,0))','0.000')
put(gr,3,5,'c v2',b=True); put(gr,3,6,'=INDEX(Afregeling!$D$5:$D$25,MATCH($B$2,Afregeling!$A$5:$A$25,0))','0')
hdr(gr,5,['dekade','periode','LHM beregening','model basis','model afgeregeld','LHM peilbeheer (netto)','model basis','model afgeregeld','neerslag (mm/dekade)','model met v1-waarden (netto)']); gr.row_dimensions[5].height=45
for k in range(1,37):
    rr=5+k; put(gr,rr,1,k); put(gr,rr,2,f'{mnd[(k-1)//3]} {(k-1)%3+1}')
    for c,col in ((3,'E'),(4,'F'),(5,'G'),(6,'H'),(7,'I'),(8,'J'),(9,'D'),(10,'K')): put(gr,rr,c,f'=SUMIFS({R(col)},{R("A")},$B$2,{R("B")},$A{rr})','0.000')
def combi(cols,tt,anchor,ymin=None):
    lc=LineChart(); lc.title=tt; lc.width=24; lc.height=9.5
    for c in cols: lc.add_data(Reference(gr,min_col=c,min_row=5,max_row=41),titles_from_data=True)
    lc.set_categories(Reference(gr,min_col=2,min_row=6,max_row=41)); lc.x_axis.delete=False; lc.y_axis.delete=False; lc.x_axis.tickLblSkip=3
    lc.y_axis.title='mln m3 per dekade'; lc.y_axis.crosses='min'; lc.x_axis.tickLblPos='low'
    for se in lc.series: se.smooth=False
    bc=BarChart(); bc.type='col'; bc.add_data(Reference(gr,min_col=9,min_row=5,max_row=41),titles_from_data=True)
    bc.y_axis.axId=200; bc.y_axis.scaling.orientation='maxMin'; bc.y_axis.scaling.min=0; bc.y_axis.scaling.max=140; bc.y_axis.delete=False; bc.y_axis.title='neerslag mm/dekade'; bc.y_axis.crosses='max'
    bc.series[0].graphicalProperties.solidFill='7F5FA0'; bc.series[0].graphicalProperties.line.solidFill='7F5FA0'; bc.gapWidth=60
    lc.legend.position='b'; lc+=bc; gr.add_chart(lc,anchor)
combi((3,4,5),'Beregening uit oppervlaktewater per dekade, mln m3','L2'); combi((6,7,8),'Peilbeheer (netto) per dekade, mln m3; negatief = overschot','L24')
gr.column_dimensions['B'].width=14
for c in range(3,11): gr.column_dimensions[L(c)].width=16
t=['Afregeling per deelregio op de LHM-vraag 2018, versie 2 (netto peilbeheer), met neerslag in de grafieken',
'Wat is nieuw ten opzichte van afregeling_per_deelregio_2018_met_neerslag_afvoer.xlsx (14 december): het model-peilbeheer is nu de netto reeks (openwater.peilbeheer_netto_per_dekade): verdamping + wegzijging - neerslag - kwel op het peilbeheerde watervlak, niet afgekapt (negatief = overschot), plus de peilaanvulling van het land. Beregening uit oppervlaktewater en de afvoer van het land zitten er niet in. Dat is dezelfde zin als de LHM-reeks vraag_peilbeheer, die negatief wordt als er overschot is. De afvoergrafiek van het oude bestand is vervallen: de afvoer zit nu in de netto reeks.',
'Wat is opnieuw bepaald: de streefpeil_fractie (zomertotaal, dekade 10-27, gelijk aan LHM) en de keuze voor de Cauchy-vertraging (c = 475 of 1500, dezelfde keuzeregel als in v1: LHM-totaal binnen 3%, RMSE per dekade minstens 10% lager, correlatie niet meer dan 0,05 slechter). De cap_factor (beregening) is ongewijzigd, want de beregening hangt niet van het peilbeheer af.',
'Bladen: Grafieken (regio kiezen in B2; twee grafieken met neerslag op de omgekeerde rechteras), Afregeling (v2 naast v1, met RMSE en correlatie per dekade), Dekade_data (alle waarden per regio en dekade, ook het model met de v1-waarden als netto reeks).',
'Kanttekeningen: één jaar (2018, droog); de waarden zijn effectief en niet fysisch; geen ETa-controle tegen LHM. Wat LHM precies als overschot telt (alleen watervlak, ook land, welk deel) is nog open bij Deltares; de netto reeks van het model telt de afvoer van het land niet mee.']
for i,s in enumerate(t,1):
    c=w0.cell(i,1,s); c.font=Font(name=F,size=11 if i==1 else 10,bold=i==1); c.alignment=Alignment(wrap_text=True,vertical='top')
w0.column_dimensions['A'].width=140
wb.save(str(RESULTATEN/'afregeling_per_deelregio_2018_netto_met_neerslag.xlsx'))
print('klaar')
