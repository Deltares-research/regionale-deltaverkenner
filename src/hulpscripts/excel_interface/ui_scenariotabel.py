# Nieuw blad Landgebruik_scenario: platte tabel (zelfde indeling als Landgebruik), scenario 'case1', regio volgt Landgebruik_UI!A1,
# oppervlak_m2 uit de scenarioblokken (kolommen N:P, rijen s+3..s+19).
import sys, copy
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.comments import Comment

BRON = sys.argv[1] if len(sys.argv) > 1 else "LandgebruiksOppervlaktes_change.xlsx"
DOEL = sys.argv[2] if len(sys.argv) > 2 else "LandgebruiksOppervlaktes_case1.xlsx"
SCENARIO = "case1"
STARTS = [2, 24, 46, 68, 90]
BEHEER_KOL = ["N", "O", "P"]                       # niet beheerd, beregend_opp, beregend_gw in het scenarioblok

wb = openpyxl.load_workbook(BRON)
u = wb["Landgebruik_UI"]; base = wb["Landgebruik"]
ws = wb.create_sheet("Landgebruik_scenario", index=wb.sheetnames.index("Landgebruik") + 1)

# kopregel en kolombreedtes zoals het basisblad
for k in range(1, 7):
    src = base.cell(row=1, column=k); dst = ws.cell(row=1, column=k)
    dst.value = src.value; dst._style = copy.copy(src._style)
for naam, kl in zip("ABCDEF", "ABCDEF"):
    if base.column_dimensions[kl].width:
        ws.column_dimensions[kl].width = base.column_dimensions[kl].width
ws.freeze_panes = "A2"

r_uit = 2
for s in STARTS:
    for j in range(17):                              # landgebruiken
        r_ui = s + 3 + j
        for kol in BEHEER_KOL:                       # beheervormen
            ws.cell(row=r_uit, column=1).value = SCENARIO
            ws.cell(row=r_uit, column=2).value = "=Landgebruik_UI!$A$1"
            ws.cell(row=r_uit, column=3).value = f'=TRIM(MID(Landgebruik_UI!$B${s},FIND(":",Landgebruik_UI!$B${s})+1,50))'
            ws.cell(row=r_uit, column=4).value = f"=Landgebruik_UI!$A${r_ui}"
            ws.cell(row=r_uit, column=5).value = f"=Landgebruik_UI!{kol}${s+2}"
            ws.cell(row=r_uit, column=6).value = f"=Landgebruik_UI!{kol}{r_ui}"
            for k in range(1, 7):
                c = ws.cell(row=r_uit, column=k); c._style = copy.copy(base.cell(row=2, column=k)._style)
            r_uit += 1
laatste = r_uit - 1
tab = Table(displayName="tbl_landgebruik_scenario", ref=f"A1:F{laatste}")
tab.tableStyleInfo = copy.copy(base.tables["tbl_landgebruik3"].tableStyleInfo)
ws.add_table(tab)
ws["A1"].comment = Comment("Volledige platte tabel voor scenario case1 (incl. nullen). Regio volgt Landgebruik_UI!A1; "
                           "oppervlak_m2 komt uit de scenarioblokken (baseline + change). Alleen formules, niet handmatig wijzigen.", "Claude")
wb.save(DOEL)
print("klaar", DOEL, "rijen:", laatste - 1)
