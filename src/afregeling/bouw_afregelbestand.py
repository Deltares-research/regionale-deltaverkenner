import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
import pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
D=pd.read_pickle('beste_afregeling.pkl'); SET='v1_LHM2018'
F='Arial'; hf=Font(name=F,bold=True,color='FFFFFF'); hfill=PatternFill('solid',fgColor='1F4E78')
thin=Side(style='thin',color='BBBBBB'); bd=Border(left=thin,right=thin,top=thin,bottom=thin)
wb=Workbook(); ws=wb.active; ws.title='Lees mij'
txt=[("Afregelset v1_LHM2018: afregeling per deelregio van het regiomodel op de LHM-vraag van 2018",1),
"",
("Gebruik",1),
"1. Kopieer blad Regio_afregeling naar de invoerwerkmap (scenario_invoer_template.xlsx) in Excel (Verplaats of kopieer > naar werkmap), of bewaar dit bestand en geef het pad mee als afregeling_pad.",
"2. Voeg in blad Algemeen de rij toe:  afregeling_gebruiken | 0 | - | 1 = afregelwaarden per regio uit blad Regio_afregeling gebruiken; 0 of rij ontbreekt = standaardwaarden uit de invoerwerkmap.",
"3. Aanroep:  draai_regio(..., afregeling=True) of laat de schakelaar in Algemeen op 1 staan. Een expliciet meegegeven argument (cap_factor, smax2_factor, streefpeil_fractie_override, peil_weerstand_dagen, bergingscoefficient) gaat voor op de tabel.",
"4. De uitvoer (Lees mij) toont of de afregeling aan stond en welke waarden zijn toegepast.",
"",
("Kolommen van Regio_afregeling",1),
"cap_factor: factor op max_capillaire_opstijging van alle bodemtypen (basis Zand 10, Klei en zavel 5, Leem 10, Moer 10, Veen 10 mm/dekade); bepaald zodat de beregening (jaar) gelijk is aan LHM.",
"streefpeil_fractie: één waarde per regio voor alle '+ peil'-beheervormen; vervangt dan de waarden in blad Beheer (0,6 / 0,8). Bepaald zodat het peilbeheer in de zomer (dekade 10-27) gelijk is aan LHM.",
"smax2_factor: 1,0 (smax2 en streefpeil_fractie zijn niet los afregelbaar: alleen (1 - fractie) x smax2 telt).",
"peil_weerstand_dagen: 0 = geen Cauchy-vertraging; anders weerstand c (dagen); responstijd = bergingscoefficient_zone2 x c.",
"bergingscoefficient_zone2: 0,1 (schatting van de client).",
"Een lege cel of 'n.v.t.' betekent: geen afregeling voor die parameter (standaardgedrag). Dat geldt voor Deelregio13 (hele rij) en Deelregio19 (streefpeil_fractie).",
"",
("Basis van de afregeling",1),
"Jaar 2018 (droog), LHM-vraag (Watertekort_uitgesplitst). Keuzeregel voor de vertraging: zie beste_afregeling_per_deelregio_2018.xlsx.",
"Beperkingen: één jaar, geen validatie op andere jaren, geen ETa-controle tegen LHM; de afregeling is effectief (compenseert verschillen in definities), niet fysisch.",
"Open punten bij de client: is 475 dagen de weerstand c of de responstijd, en wat is LHM-peilbeheer precies.",
"Deelregio13: LHM heeft geen beregening en geen peilbeheer; afregeling niet toegepast. Deelregio11: streefpeil_fractie op de ondergrens 0,05."]
for i,t in enumerate(txt,1):
    b=isinstance(t,tuple); c=ws.cell(i,1,t[0] if b else t); c.font=Font(name=F,bold=b); c.alignment=Alignment(wrap_text=True,vertical='top')
ws.column_dimensions['A'].width=140

w=wb.create_sheet('Regio_afregeling')
cols=['regio','afregelset','cap_factor','streefpeil_fractie','smax2_factor','peil_weerstand_dagen','bergingscoefficient_zone2','toelichting']
for j,h in enumerate(cols,1):
    c=w.cell(1,j,h); c.font=hf; c.fill=hfill; c.border=bd; c.alignment=Alignment(horizontal='center',wrap_text=True)
for i,r in D.iterrows():
    rr=2+i; d13=r.regio=='Deelregio13'
    sp=None if (r.sp is None or (isinstance(r.sp,float) and np.isnan(r.sp))) else float(r.sp)
    vals=[r.regio,SET,None if d13 else float(r.cap),'n.v.t.' if (sp is None and not d13) else (None if d13 else sp),None if d13 else 1.0,None if d13 else float(r.c),None if d13 else 0.1,r.reden]
    if d13: vals[7]='Geen afregeling: LHM heeft hier geen beregening en geen peilbeheer; standaardwaarden gebruikt.'
    for j,v in enumerate(vals,1):
        c=w.cell(rr,j,v); c.font=Font(name=F,color='0000FF' if j in(3,4,5,6,7) else '000000'); c.border=bd
        if j in(3,4): c.number_format='0.0000'
widths=[14,14,11,16,12,20,24,120]
for j,x in enumerate(widths,1): w.column_dimensions[chr(64+j)].width=x
w.freeze_panes='B2'

g=wb.create_sheet('Resultaat_2018')
hd=['regio','LHM beregening jaar','Model beregening jaar','LHM peilbeheer zomer','Model peilbeheer zomer','RMSE peil per dekade','Correlatie peil per dekade','RMSE zonder vertraging','ETa-verandering t.o.v. basis']
for j,h in enumerate(hd,1):
    c=g.cell(1,j,h); c.font=hf; c.fill=hfill; c.border=bd; c.alignment=Alignment(horizontal='center',wrap_text=True)
for i,r in D.iterrows():
    row=[r.regio,r.lhm_ber,r.mod_ber,r.lhm_pz,r.mod_pz,r.rmse,r['corr'],r.rmse0,r.eta_pct]
    for j,v in enumerate(row,1):
        if isinstance(v,float) and np.isnan(v): v=None
        c=g.cell(2+i,j,v); c.font=Font(name=F); c.border=bd
        if j>1: c.number_format='0.0%' if j==9 else '0.00'
g.cell(len(D)+3,1,'Eenheid: mln m3 (beregening jaar, peilbeheer zomer dekade 10-27). Voor Deelregio13 is geen afregeling toegepast; de waarden zijn die van de (niet gebruikte) kalibratie.').font=Font(name=F,italic=True)
for j in range(1,10): g.column_dimensions[chr(64+j)].width=18
wb.save(str(INVOER/'afregeling_v1_LHM2018.xlsx'))
