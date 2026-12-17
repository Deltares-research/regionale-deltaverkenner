import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, BarChart, Reference, Series
from openpyxl.worksheet.datavalidation import DataValidation
c=pd.read_pickle('doorlopend_alle.pkl'); o=pd.read_pickle('meerjarig_alle.pkl'); dk=pd.read_pickle('doorlopend_dekade.pkl')
regios=[f'Deelregio{i}' for i in range(1,22)]; jaren=list(range(1970,2023)); n=len(jaren)
F='Arial'; kop=PatternFill('solid',start_color='1F3A4D'); sub=PatternFill('solid',start_color='DCE6EC'); inv=PatternFill('solid',start_color='FFF2CC')
def hdr(ws,r,vals,c0=1):
    for i,t in enumerate(vals):
        x=ws.cell(r,c0+i,t); x.font=Font(name=F,bold=True,color='FFFFFF',size=10); x.fill=kop; x.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
def put(ws,r,c,v,fmt=None,b=False,color=None,fill=None):
    x=ws.cell(r,c,v); x.font=Font(name=F,size=10,bold=b,color=color)
    if fmt: x.number_format=fmt
    if fill: x.fill=fill
    return x
wb=Workbook(); w0=wb.active; w0.title='Lees mij'
MAT=[('DeltaS_land',c,'delta_s','Verandering landvoorraad over het jaar (31 dec minus 1 jan), doorlopende run, mln m3'),
     ('Begin_land',c,'begin_totaal','Landvoorraad op 1 januari (= eindvoorraad vorig jaar), mln m3'),
     ('Eind_land',c,'eind_totaal','Landvoorraad op 31 december, mln m3'),
     ('Eind_januari',c,'eind_jan_totaal','Landvoorraad op 31 januari, mln m3'),
     ('Laagste_vulling',c,'min_totaal','Laagste landvoorraad in het jaar (einde dekade), mln m3'),
     ('OW_niet_peil_eind',c,'ow_np_eind','Voorraad niet-peilbeheerd open water op 31 december, mln m3'),
     ('Beregening',c,'beregening','Beregening uit oppervlaktewater en grondwater, mln m3 per jaar'),
     ('Van_buiten',c,'totaal_van_buiten','Totaal water van buiten de regio (aanvoer GW + doorspoeling + extern), mln m3 per jaar'),
     ('Van_buiten_zomer',c,'totaal_van_buiten_zomer','Totaal water van buiten de regio, zomerhalfjaar (dekade 10-27), mln m3'),
     ('Extern',c,'extern','Extern open water (inlaat peilbeheerd bakje), mln m3 per jaar'),
     ('Extern_zomer',c,'extern_zomer','Extern open water (inlaat), zomerhalfjaar (dekade 10-27), mln m3'),
     ('Peilaanvulling',c,'peilaanvulling','Peilaanvulling land (zone 2), mln m3 per jaar'),
     ('ETa_land',c,'eta_land','Actuele verdamping land, mln m3 per jaar'),
     ('Afvoer_regio',c,'afvoer_regio','Afvoer uit de regio, mln m3 per jaar')]
rng={}
cs=wb.create_sheet('Capaciteit'); put(cs,1,1,'Bergingscapaciteit land (zone 1 + zone 2), mln m3',b=True); hdr(cs,3,['regio','zone 1','zone 2','totaal'])
for i,r in enumerate(regios):
    a=c[c.regio==r].iloc[0]; rr=4+i; put(cs,rr,1,r,b=True); put(cs,rr,2,float(a.cap_zone1),'#,##0.0'); put(cs,rr,3,float(a.cap_zone2),'#,##0.0'); put(cs,rr,4,f'=B{rr}+C{rr}','#,##0.0',b=True)
cs.column_dimensions['A'].width=16
for nm,df,k,tit in MAT:
    ws=wb.create_sheet(nm); put(ws,1,1,tit,b=True); hdr(ws,3,['jaar']+regios); p=df.pivot(index='jaar',columns='regio',values=k)
    for i,j in enumerate(jaren):
        put(ws,4+i,1,j,b=True)
        for cc,r in enumerate(regios): put(ws,4+i,2+cc,float(p.loc[j,r]),'0.0')
    ws.freeze_panes='B4'; ws.column_dimensions['A'].width=8
    for cc in range(2,23): ws.column_dimensions[L(cc)].width=12
    rng[nm]=(4,3+n)
og={r:o[o.regio==r].mean(numeric_only=True) for r in regios}
su=wb.create_sheet('Samenvatting',1)
put(su,1,1,'Doorlopende run 1970-2022 met overdracht van de watervoorraad: samenvatting per deelregio',b=True)
put(su,2,1,'Gemiddelden over 1970-2022 (mln m3 per jaar). "Onafhankelijk" = eerdere run waarin elk jaar vol begon (vaste waarden uit run_meerjarig.py, blauw).')
cols=['regio','capaciteit land (mln m3)','vulling 1 jan 1970 (% na inspelen)','gem. vulling 1 jan (%)','laagste vulling 31 jan (%)','jaar','aantal jaren 31 jan < 99%','laagste vulling in het jaar (%)','som deltaS 1970-2022 (mln m3)',
      'afvoer doorlopend','afvoer onafhankelijk','verschil afvoer (%)','ETa doorlopend','verschil ETa onafhankelijk','beregening doorlopend','verschil beregening onafhankelijk','water van buiten doorlopend','verschil van buiten onafhankelijk','OW niet-peil: hoogste eindvoorraad']
hdr(su,4,cols); su.row_dimensions[4].height=75
def R(nm,col): a,b=rng[nm]; return f"{nm}!${col}${a}:${col}${b}"
def Y(nm): a,b=rng[nm]; return f"{nm}!$A${a}:$A${b}"
for i,r in enumerate(regios):
    rr=5+i; col=L(2+i); cp=f'$B{rr}'
    put(su,rr,1,r,b=True); put(su,rr,2,f'=Capaciteit!D{4+i}','#,##0.0')
    put(su,rr,3,f'=INDEX({R("Begin_land",col)},1)/{cp}','0.0%'); put(su,rr,4,f'=AVERAGE({R("Begin_land",col)})/{cp}','0.0%')
    put(su,rr,5,f'=MIN({R("Eind_januari",col)})/{cp}','0.0%'); put(su,rr,6,f'=INDEX({Y("Eind_januari")},MATCH(MIN({R("Eind_januari",col)}),{R("Eind_januari",col)},0))','0')
    put(su,rr,7,f'=COUNTIF({R("Eind_januari",col)},"<"&(0.99*{cp}))','0'); put(su,rr,8,f'=MIN({R("Laagste_vulling",col)})/{cp}','0.0%')
    put(su,rr,9,f'=SUM({R("DeltaS_land",col)})','0.0;-0.0;0.0')
    put(su,rr,10,f'=AVERAGE({R("Afvoer_regio",col)})','0.0'); put(su,rr,11,float(og[r].afvoer_regio),'0.0',color='0000FF'); put(su,rr,12,f'=(J{rr}-K{rr})/K{rr}','0.0%')
    put(su,rr,13,f'=AVERAGE({R("ETa_land",col)})','0.0'); put(su,rr,14,f'=M{rr}-{float(og[r].eta_land):.6f}','0.0;-0.0;0.0')
    put(su,rr,15,f'=AVERAGE({R("Beregening",col)})','0.0'); put(su,rr,16,f'=O{rr}-{float(og[r].beregening):.6f}','0.0;-0.0;0.0')
    put(su,rr,17,f'=AVERAGE({R("Van_buiten",col)})','0.0'); put(su,rr,18,f'=Q{rr}-{float(og[r].totaal_van_buiten):.6f}','0.0;-0.0;0.0')
    put(su,rr,19,f'=MAX({R("OW_niet_peil_eind",col)})','0.0')
su.column_dimensions['A'].width=16
for cc in range(2,20): su.column_dimensions[L(cc)].width=14
su.freeze_panes='B5'
# Deelregio17 detail
w=wb.create_sheet('Deelregio17_jaren',2); put(w,1,1,'Deelregio17 per jaar, doorlopende run (mln m3 per jaar, tenzij anders vermeld)',b=True)
g=c[c.regio=='Deelregio17'].set_index('jaar'); gi=o[o.regio=='Deelregio17'].set_index('jaar')
cl=[('voorraad 1 jan','begin_totaal'),('voorraad 31 dec','eind_totaal'),('deltaS','delta_s'),('einde januari','eind_jan_totaal'),('laagste vulling','min_totaal'),('neerslag (mm)','neerslag_mm'),('pot. verdamping (mm)','epot_meteo_mm'),('ETa land','eta_land'),('beregening','beregening'),('peilaanvulling','peilaanvulling'),('extern open water','extern'),('totaal van buiten','totaal_van_buiten'),('afvoer regio','afvoer_regio')]
hdr(w,3,['jaar']+[x[0] for x in cl]+['afvoer onafhankelijk','verschil afvoer','capaciteit','vulling 1 jan (%)']); w.row_dimensions[3].height=45
for i,j in enumerate(jaren):
    rr=4+i; put(w,rr,1,j,b=True)
    for cc,(t,k) in enumerate(cl,2): put(w,rr,cc,float(g.loc[j,k]),'0.0')
    put(w,rr,15,float(gi.loc[j,'afvoer_regio']),'0.0',color='0000FF'); put(w,rr,16,f'=N{rr}-O{rr}','0.0;-0.0;0.0'); put(w,rr,17,'=Capaciteit!$D$20','#,##0.0'); put(w,rr,18,f'=B{rr}/Q{rr}','0.0%')
w.freeze_panes='B4'; w.column_dimensions['A'].width=8
for cc in range(2,19): w.column_dimensions[L(cc)].width=13
ch=LineChart(); ch.title='Deelregio17: landvoorraad 1 jan en 31 dec (mln m3)'; ch.height=9; ch.width=24
for cc in (2,3): ch.add_data(Reference(w,min_col=cc,min_row=3,max_row=3+n),titles_from_data=True)
ch.set_categories(Reference(w,min_col=1,min_row=4,max_row=3+n)); ch.y_axis.scaling.min=700; ch.y_axis.delete=False; ch.x_axis.delete=False
w.add_chart(ch,'T3')
# ---- Dekade_data
wd=wb.create_sheet('Dekade_data')
dd=dk.copy(); dd['rn']=dd.regio.str[9:].astype(int); dd=dd.sort_values(['rn','jaar','dekade'])
dk_cols=['regio','jaar','dekade','extern','aanvoer_gw','doorspoeling','totaal_van_buiten','beregening','peilaanvulling','afvoer_regio']
hdr(wd,1,dk_cols)
for i,row in enumerate(dd[dk_cols].itertuples(index=False),2):
    for cc,v in enumerate(row,1): put(wd,i,cc,v if cc==1 else (int(v) if cc in (2,3) else float(v)),None if cc<=3 else '0.000')
NR=1+len(dd); wd.freeze_panes='A2'; wd.column_dimensions['A'].width=14
put(wd,1,12,'Alle waarden in mln m3 per dekade; bron: doorlopende run (run_doorlopend.py).')
DR=lambda col: f"Dekade_data!${col}$2:${col}${NR}"
# ---- Grafieken
gr=wb.create_sheet('Grafieken',1)
put(gr,1,1,'Aanvoer van extern water: grafieken (kies een regio en jaren in de gele cellen)',b=True)
put(gr,2,1,'Regio',b=True); put(gr,2,2,'Deelregio17',fill=inv,b=True)
put(gr,3,1,'Jaar 1',b=True); put(gr,3,2,2018,fill=inv,b=True); put(gr,3,3,'(droog jaar, jaar van het sjabloon)')
put(gr,4,1,'Jaar 2',b=True); put(gr,4,2,1976,fill=inv,b=True); put(gr,4,3,'(droogste jaar van de reeks)')
dv=DataValidation(type='list',formula1='=Capaciteit!$A$4:$A$24',allow_blank=False); gr.add_data_validation(dv); dv.add('B2')
dv2=DataValidation(type='whole',operator='between',formula1='1970',formula2='2022'); gr.add_data_validation(dv2); dv2.add('B3'); dv2.add('B4')
mnd=['jan','feb','mrt','apr','mei','jun','jul','aug','sep','okt','nov','dec']
# tabel per dekade
T0=7
put(gr,T0-1,1,'Per dekade (mln m3 per dekade)',b=True,fill=sub)
hdr(gr,T0,['dekade','periode','extern: gemiddelde 1970-2022','extern: maximum','extern: jaar 1','extern: jaar 2','van buiten: gemiddelde','van buiten: maximum','van buiten: jaar 1','van buiten: jaar 2'])
gr.row_dimensions[T0].height=45
for dkd in range(1,37):
    rr=T0+dkd; put(gr,rr,1,dkd); put(gr,rr,2,f'{mnd[(dkd-1)//3]} {(dkd-1)%3+1}')
    for base,col in ((3,'D'),(7,'G')):
        put(gr,rr,base,f'=AVERAGEIFS({DR(col)},{DR("A")},$B$2,{DR("C")},$A{rr})','0.00')
        put(gr,rr,base+1,f'=_xlfn.MAXIFS({DR(col)},{DR("A")},$B$2,{DR("C")},$A{rr})','0.00')
        put(gr,rr,base+2,f'=SUMIFS({DR(col)},{DR("A")},$B$2,{DR("B")},$B$3,{DR("C")},$A{rr})','0.00')
        put(gr,rr,base+3,f'=SUMIFS({DR(col)},{DR("A")},$B$2,{DR("B")},$B$4,{DR("C")},$A{rr})','0.00')
# tabel per jaar
Y0=T0+39
put(gr,Y0-1,1,'Per jaar (mln m3 per jaar)',b=True,fill=sub)
hdr(gr,Y0,['jaar','water van buiten, jaar','water van buiten, zomerhalfjaar (apr-sep)','extern open water, jaar','extern open water, zomerhalfjaar']); gr.row_dimensions[Y0].height=45
def kolom(nm,rr): a,b=rng[nm]; return f"INDEX({nm}!$B${a+rr}:$V${a+rr},MATCH($B$2,{nm}!$B$3:$V$3,0))"
for i,j in enumerate(jaren):
    rr=Y0+1+i; put(gr,rr,1,j)
    for cc,nm in ((2,'Van_buiten'),(3,'Van_buiten_zomer'),(4,'Extern'),(5,'Extern_zomer')): put(gr,rr,cc,'='+kolom(nm,i),'0.0')
# tabel per regio
G0=Y0+n+3
put(gr,G0-1,1,'Per regio: water van buiten (mln m3 per jaar)',b=True,fill=sub)
hdr(gr,G0,['regio','gemiddelde 1970-2022','jaar 1','maximum 1970-2022','gemiddelde zomerhalfjaar']); gr.row_dimensions[G0].height=45
for i,r in enumerate(regios):
    rr=G0+1+i; col=L(2+i); a,b=rng['Van_buiten']; a2,b2=rng['Van_buiten_zomer']
    put(gr,rr,1,r,b=True); put(gr,rr,2,f'=AVERAGE(Van_buiten!${col}${a}:${col}${b})','0.0')
    put(gr,rr,3,f'=INDEX(Van_buiten!${col}${a}:${col}${b},MATCH($B$3,Van_buiten!$A${a}:$A${b},0))','0.0')
    put(gr,rr,4,f'=MAX(Van_buiten!${col}${a}:${col}${b})','0.0'); put(gr,rr,5,f'=AVERAGE(Van_buiten_zomer!${col}${a2}:${col}${b2})','0.0')
gr.column_dimensions['A'].width=14; gr.column_dimensions['B'].width=14
for cc in range(3,11): gr.column_dimensions[L(cc)].width=15
def lijn(titel,cols,anchor,x_title,y_title,cat_col=2,r0=T0,rows=36,w_=20,h_=8.5,bar=False):
    chrt=BarChart() if bar else LineChart(); chrt.title=titel; chrt.width=w_; chrt.height=h_
    if bar: chrt.type='col'
    for cc in cols: chrt.add_data(Reference(gr,min_col=cc,min_row=r0,max_row=r0+rows),titles_from_data=True)
    chrt.set_categories(Reference(gr,min_col=cat_col,min_row=r0+1,max_row=r0+rows)); chrt.x_axis.title=x_title; chrt.y_axis.title=y_title
    chrt.x_axis.delete=False; chrt.y_axis.delete=False
    gr.add_chart(chrt,anchor); return chrt
lijn('Inlaat uit buitenwater (extern open water) per dekade, mln m3',[3,4,5,6],'L2','dekade','mln m3 per dekade')
lijn('Totaal water van buiten de regio per dekade, mln m3',[7,8,9,10],'L20','dekade','mln m3 per dekade')
lijn('Water van buiten de regio per jaar, mln m3',[2,3],'L38','jaar','mln m3',cat_col=1,r0=Y0,rows=n)
lijn('Water van buiten per regio, mln m3 per jaar',[2,3,4],'L56','regio','mln m3 per jaar',cat_col=1,r0=G0,rows=21,bar=True,w_=26)
# lang
wl=wb.create_sheet('Alle_regios_jaren')
lk=['regio','jaar','cap_zone1','cap_zone2','begin_zone1','begin_zone2','begin_totaal','eind_zone1','eind_zone2','eind_totaal','delta_s','delta_zone1','delta_zone2','eind_jan_totaal','min_totaal','ow_np_begin','ow_np_eind','neerslag_mm','epot_meteo_mm','neerslagtekort_zomer_mm','kwel_mm','wegzijging_mm','neerslag_land','eta_land','tekort_vocht','beregening_opp','beregening_gw','beregening','peilaanvulling','extern','doorspoeling','totaal_van_buiten','afvoer_regio','verdamping_ow','beregening_zomer','extern_zomer','totaal_van_buiten_zomer']
hdr(wl,1,lk); d2=c.copy(); d2['rn']=d2.regio.str[9:].astype(int); d2=d2.sort_values(['rn','jaar'])
for i,row in enumerate(d2[lk].itertuples(index=False),2):
    for cc,v in enumerate(row,1): put(wl,i,cc,v if cc==1 else (int(v) if cc==2 else float(v)),None if cc<=2 else '0.0')
wl.freeze_panes='C2'; wl.column_dimensions['A'].width=14
for cc in range(3,38): wl.column_dimensions[L(cc)].width=13
t=['Doorlopende run 1970-2022 met overdracht van de watervoorraad, Deelregio1 t/m 21',
'Elk jaar start met de eindtoestand van het vorige jaar: de voorraad van zone 1 en zone 2 van elk landprofiel en de vulling van het niet-peilbeheerde open water. Het peilbeheerde open water heeft een constant peil. Inspelen: 1970-1979 zijn eerst eenmaal doorgerekend vanaf volledig gevulde voorraden (blad Algemeen); de eindtoestand van 1979 is de begintoestand van 1970 in de uitvoer.',
'Invoer: invoerwerkmap van 10 december 2026 (beregening_regel = 1, cap_koppeling_zone2 = 0, eigen streefpeil-waarden, open-waterparameters als placeholder), landgebruik uit blad Landgebruik (baseline, gelijk voor alle jaren), meteo, kwel en wegzijging per deelregio en jaar uit meteo_dekaden_1970_2022_deelregios.xlsx. Kampereiland ontbreekt (geen meteoreeks).',
'Grafieken: blad Grafieken bevat vier grafieken voor de aanvoer van extern water. Kies in de gele cellen B2 (regio) en B3 en B4 (twee jaren) en de grafieken en tabellen volgen. (1) inlaat uit buitenwater (extern open water) per dekade: gemiddelde, maximum en de twee gekozen jaren; (2) totaal water van buiten per dekade (extern + aanvoer GW + doorspoeling); (3) water van buiten per jaar, jaar en zomerhalfjaar; (4) water van buiten per regio: gemiddelde, gekozen jaar 1 en maximum. De tabellen onder de grafieken (blad Grafieken) rekenen op de bladen Dekade_data en de jaar x regio-bladen.',
'Bladen: Samenvatting (per regio, formules op de jaarbladen, plus vergelijking met de onafhankelijke jaren); Grafieken; Deelregio17_jaren (met grafiek); Capaciteit; jaar x regio-bladen voor voorraad en voor beregening, water van buiten (jaar en zomer), extern (jaar en zomer), peilaanvulling, ETa en afvoer; Dekade_data (inlaat, aanvoer GW, doorspoeling, beregening, peilaanvulling en afvoer per dekade, alle regio\'s en jaren); Alle_regios_jaren.',
'Eenheden: mln m3 per jaar of mln m3 (voorraad), per dekade in Dekade_data en de dekadegrafieken; percentages zijn aandeel van de landcapaciteit (zone 1 + zone 2). Zomer = dekade 10 t/m 27. De blauwe getallen in de Samenvatting en in Deelregio17_jaren zijn vaste waarden uit de eerdere run met onafhankelijke jaren.',
'Belangrijkste verschil met de onafhankelijke jaren: beregening en water van buiten veranderen nauwelijks, maar de afvoer is in regio\'s met een voorraadtekort duidelijk lager, omdat het aanvullen van de voorraad water vasthoudt (zie kolom verschil afvoer in de Samenvatting).',
'Kanttekeningen: chloride begint elk jaar zoals in blad Algemeen (alle concentraties zijn 0); de voorraad is alleen land en niet-peilbeheerd open water; streefpeil_fractie, max_capillaire_opstijging en de open-waterparameters zijn aannames; het landgebruik is gelijk voor alle jaren.']
for i,s in enumerate(t,1):
    x=w0.cell(i,1,s); x.font=Font(name=F,size=11 if i==1 else 10,bold=i==1); x.alignment=Alignment(wrap_text=True,vertical='top')
w0.column_dimensions['A'].width=140
wb.save(str(RESULTATEN/'doorlopende_run_alle_regios_1970_2022.xlsx'))
