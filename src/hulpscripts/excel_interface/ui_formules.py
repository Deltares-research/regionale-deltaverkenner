# -*- coding: utf-8 -*-
import sys
import openpyxl
from openpyxl.styles import Font

BRON = "LandgebruiksOppervlaktes_dd.xlsx"
DOEL = sys.argv[1] if len(sys.argv) > 1 else "LandgebruiksOppervlaktes_form.xlsx"
REGIO_KEUZE = sys.argv[2] if len(sys.argv) > 2 else None
STARTS = [2, 24, 46, 68, 90]
KOLS = [("B", "niet beheerd"), ("C", "beregend_opp"), ("D", "beregend_gw")]

wb = openpyxl.load_workbook(BRON)
u = wb["Landgebruik_UI"]
if REGIO_KEUZE:
    u["A1"] = REGIO_KEUZE
for s in STARTS:
    assert str(u.cell(row=s, column=2).value).startswith("Bodemtype"), s
    assert [u.cell(row=s + 2, column=k).value for k in (2, 3, 4)] == [b for _, b in KOLS]
    scen = f"$B${s + 1}"
    bodem = f'TRIM(MID($B${s},FIND(":",$B${s})+1,50))'
    u.cell(row=s + 1, column=1).value = '="Regio: "&$A$1'
    for r in range(s + 3, s + 20):
        for kol, _ in KOLS:
            u[f"{kol}{r}"] = (f"=SUMIFS(Landgebruik!$F:$F,Landgebruik!$A:$A,{scen},Landgebruik!$B:$B,$A$1,"
                              f"Landgebruik!$C:$C,{bodem},Landgebruik!$D:$D,$A{r},Landgebruik!$E:$E,{kol}${s + 2})")
u["G2"] = '="Regio: "&$A$1&", scenario: "&$B$3'
grijs = Font(name="Arial", italic=True, color="808080")
u["G3"] = "Controle UI minus tabel (m2, moet 0 zijn):"
u["G4"] = ('=(' + "+".join(f"E{s + 20}" for s in STARTS) + ')-SUMIFS(Landgebruik!$F:$F,Landgebruik!$A:$A,$B$3,Landgebruik!$B:$B,$A$1)')
u["G4"].number_format = '#,##0;-#,##0;0'
for a in ("G2", "G3"): u[a].font = grijs
u["G4"].font = Font(name="Arial", bold=True)
wb.save(DOEL)
