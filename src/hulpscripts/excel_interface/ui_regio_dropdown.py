# -*- coding: utf-8 -*-
import re
from copy import copy
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.formula import ArrayFormula

BRON = "LandgebruiksOppervlaktes_ui1.xlsx"
DOEL = "LandgebruiksOppervlaktes_dd.xlsx"
MAXRIJ = 50000        # bereik waarin de regio's in blad Landgebruik gezocht worden
CAP = 60              # maximaal aantal regio's in de keuzelijst

wb = openpyxl.load_workbook(BRON)
ws, u = wb["Landgebruik"], wb["Landgebruik_UI"]

# ---- Landgebruik: verouderde opmerking weg; tabel op regio sorteren (Kampereiland, Deelregio1..21) -------------
ws["H1"].value = None
rijen = [[(c.value, copy(c._style)) for c in r[:6]] for r in ws.iter_rows(min_row=2, max_row=ws.max_row)]
def sleutel(r):
    regio = r[1][0]
    return (0, 0) if regio == "Kampereiland" else (1, int(re.sub(r"\D", "", regio)))
rijen.sort(key=sleutel)                      # stabiel: volgorde binnen regio blijft gelijk
for i, r in enumerate(rijen, start=2):
    for j, (w, st) in enumerate(r):
        c = ws.cell(row=i, column=1 + j, value=w); c._style = st

# ---- Landgebruik_UI: lege rij 1 invoegen (alles een rij omlaag) --------------------------------------------
hoogtes = {r: d.height for r, d in u.row_dimensions.items() if d.height}
oude_merges = [(r.min_row, r.min_col, r.max_row, r.max_col) for r in u.merged_cells.ranges]
for rng in list(u.merged_cells.ranges):
    u.unmerge_cells(str(rng))
u.move_range("A1:G109", rows=1, cols=0, translate=True)
# let op: samenvoegen pas NA het verplaatsen, anders wist merge_cells de waarden in de doelcellen
for (r1, c1, r2, c2) in oude_merges:
    u.merge_cells(start_row=r1 + 1, start_column=c1, end_row=r2 + 1, end_column=c2)
for r in list(u.row_dimensions):
    u.row_dimensions[r].height = None
for r, h in hoogtes.items():
    u.row_dimensions[r + 1].height = h
for img in u._images:
    img.anchor._from.row += 1
u.row_dimensions[1].height = 22

# ---- Lijsten: unieke regio's uit blad Landgebruik (dynamisch) ---------------------------------------------
l = wb.create_sheet("Lijsten")
l["A1"] = "regio"
l["A1"].font = Font(name="Arial", bold=True); l["A1"].fill = PatternFill("solid", start_color="D9E1F2")
regios = []
for (rg,) in wb["Landgebruik"].iter_rows(min_row=2, min_col=2, max_col=2, values_only=True):
    if rg and rg not in regios:
        regios.append(rg)
for i, rg in enumerate(regios, start=2):          # vaste waarden: geen zware matrixformules
    l.cell(row=i, column=1).value = rg
    l.cell(row=i, column=1).font = Font(name="Arial")
l["C1"] = "Lijst van regio's uit blad Landgebruik (kolom regio). Nieuwe regio in de tabel? Zet de naam hier onder de laatste regio (maximaal 60)."
l["C1"].font = Font(name="Arial", italic=True, color="808080")
l.column_dimensions["A"].width = 20

naam = DefinedName("Regio_lijst", attr_text=f'OFFSET(Lijsten!$A$2,0,0,MAX(1,COUNTIF(Lijsten!$A$2:$A${CAP + 1},"?*")),1)')
wb.defined_names["Regio_lijst"] = naam

# ---- Dropdown in Landgebruik_UI!A1 ----------------------------------------------------------------------------
u["A1"] = "Kampereiland"
u["A1"].font = Font(name="Arial", bold=True, size=12)
u["A1"].fill = PatternFill("solid", start_color="FFFF99")
u["A1"].alignment = Alignment(horizontal="left", vertical="center")
dik = Side(style="medium", color="808080")
u["A1"].border = Border(left=dik, right=dik, top=dik, bottom=dik)
dv = DataValidation(type="list", formula1="=Regio_lijst", allow_blank=False, showDropDown=False)
dv.promptTitle = "Regio"; dv.prompt = "Kies een regio uit de lijst (komt uit blad Landgebruik)."
dv.errorTitle = "Onbekende regio"; dv.error = "Kies een regio uit de lijst."
dv.showInputMessage = True; dv.showErrorMessage = True
u.add_data_validation(dv); dv.add("A1")
wb.save(DOEL)
print("klaar")
