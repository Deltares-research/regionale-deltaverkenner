# Voegt naast elk baseline-blok een invoerblok 'change' toe (G:K) met controles. Leest/schrijft via argumenten.
import sys, copy
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation

BRON = sys.argv[1] if len(sys.argv) > 1 else "LandgebruiksOppervlaktes_form.xlsx"
DOEL = sys.argv[2] if len(sys.argv) > 2 else "LandgebruiksOppervlaktes_change.xlsx"
STARTS = [2, 24, 46, 68, 90]
wb = openpyxl.load_workbook(BRON)
u = wb["Landgebruik_UI"]

def kopieer_stijl(van, naar):
    naar._style = copy.copy(van._style)

rood = PatternFill("solid", start_color="FFC7CE", end_color="FFC7CE")
groen = PatternFill("solid", start_color="C6EFCE", end_color="C6EFCE")
invoer = PatternFill("solid", start_color="FFF2CC", end_color="FFF2CC")
blauw = Font(name="Arial", color="0000FF")
GRIJS = Font(name="Arial", italic=True, color="808080")

# 1. Oude losse notities/controle uit G2:G4 naar rij 1 (E1 = zelfde controleformule als G4 was)
controle = u["G4"].value
for c in ("G2", "G3", "G4"):
    u[c].value = None
u["C1"] = "Controle UI minus tabel (m2, moet 0 zijn):"; u["C1"].font = GRIJS
u["E1"] = controle; u["E1"].font = Font(name="Arial", bold=True); u["E1"].number_format = "#,##0;-#,##0;0"
u["E1"].alignment = Alignment(horizontal="right")

for im in u._images:
    im.anchor._from.col += 6

# 2. Kolombreedtes voor het change-blok
for k, w in {"G": 25.8, "H": 15.8, "I": 15.8, "J": 15.8, "K": 15.8, "L": 3, "M": 25.8, "N": 15.8, "O": 15.8, "P": 15.8, "Q": 15.8, "R": 3}.items():
    u.column_dimensions[k].width = w

tot_cellen = []; neg_cellen = []
for s in STARTS:
    d0, d1, tr = s + 3, s + 19, s + 20           # data eerste/laatste rij, totaalrij
    # stijlen kopieren uit het baseline-blok (kolom A->G, B..E -> H..K)
    for r in range(s, tr + 1):
        kopieer_stijl(u.cell(row=r, column=1), u.cell(row=r, column=7))
        for k in range(2, 6):
            kopieer_stijl(u.cell(row=r, column=k), u.cell(row=r, column=k + 6))
    # titel en onderkop
    u.cell(row=s, column=8).value = f"=B{s}"
    u.cell(row=s + 1, column=8).value = '="Change "&$A$1&" (m2; + toename, - afname)"'
    u.merge_cells(start_row=s, start_column=8, end_row=s, end_column=11)
    u.merge_cells(start_row=s + 1, start_column=8, end_row=s + 1, end_column=11)
    u.cell(row=s, column=8).fill = PatternFill("solid", start_color="FF4F81BD", end_color="FF4F81BD")
    for k, t in zip(range(8, 12), ("niet beheerd", "beregend_opp", "beregend_gw", "totaal")):
        u.cell(row=s + 2, column=k).value = t
    # rijen: label, invoer, totaal per rij
    for r in range(d0, d1 + 1):
        u.cell(row=r, column=7).value = f"=$A{r}"
        for k in (8, 9, 10):
            c = u.cell(row=r, column=k)
            c.fill = invoer; c.font = blauw; c.number_format = "#,##0;-#,##0;0"
        u.cell(row=r, column=11).value = f"=SUM(H{r}:J{r})"
        u.cell(row=r, column=11).number_format = "#,##0;-#,##0;0"
    # totaalrij
    u.cell(row=tr, column=7).value = "totaal"
    for k, kl in zip(range(8, 12), "HIJK"):
        u.cell(row=tr, column=k).value = f"=SUM({kl}{d0}:{kl}{d1})"
        u.cell(row=tr, column=k).number_format = "#,##0;-#,##0;0"
    # ---- scenario-blok (M:Q) = baseline + change ----
    for r in range(s, tr + 1):
        kopieer_stijl(u.cell(row=r, column=1), u.cell(row=r, column=13))
        for k in range(2, 6):
            kopieer_stijl(u.cell(row=r, column=k), u.cell(row=r, column=k + 12))
    u.cell(row=s, column=14).value = f"=B{s}"
    u.cell(row=s + 1, column=14).value = '="Scenario "&$A$1&" (m2) = baseline + change"'
    u.merge_cells(start_row=s, start_column=14, end_row=s, end_column=17)
    u.merge_cells(start_row=s + 1, start_column=14, end_row=s + 1, end_column=17)
    u.cell(row=s, column=14).fill = PatternFill("solid", start_color="FF77933C", end_color="FF77933C")
    for k, t in zip(range(14, 18), ("niet beheerd", "beregend_opp", "beregend_gw", "totaal")):
        u.cell(row=s + 2, column=k).value = t
    for r in range(d0, d1 + 1):
        u.cell(row=r, column=13).value = f"=$A{r}"
        for kb, kc, ks in zip("BCD", "HIJ", (14, 15, 16)):
            c = u.cell(row=r, column=ks); c.value = f"={kb}{r}+{kc}{r}"; c.number_format = "#,##0;-#,##0;0"
        u.cell(row=r, column=17).value = f"=SUM(N{r}:P{r})"; u.cell(row=r, column=17).number_format = "#,##0;-#,##0;0"
    u.cell(row=tr, column=13).value = "totaal"
    for k, kl in zip(range(14, 18), "NOPQ"):
        u.cell(row=tr, column=k).value = f"=SUM({kl}{d0}:{kl}{d1})"
        u.cell(row=tr, column=k).number_format = "#,##0;-#,##0;0"
    u.conditional_formatting.add(f"N{d0}:P{d1}", CellIsRule(operator="lessThan", formula=["-0.005"], fill=rood))
    # controles: som = 0 (in G{s}) en geen negatief gebied (in G{s+1})
    u.cell(row=s, column=7).value = f'=IF(ROUND(K{tr},2)=0,"OK: som change = 0","FOUT: som change = "&TEXT(K{tr},"#,##0")&" m2")'
    u.cell(row=s + 1, column=7).value = (f'=IF(SUMPRODUCT(--((B{d0}:D{d1}+H{d0}:J{d1})<-0.005))=0,"OK: geen negatieve oppervlakte",'
                                         f'"FOUT: "&SUMPRODUCT(--((B{d0}:D{d1}+H{d0}:J{d1})<-0.005))&" cel(len) onder 0")')
    for r in (s, s + 1):
        u.cell(row=r, column=7).font = Font(name="Arial", bold=True, size=9)
        u.cell(row=r, column=7).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        u.conditional_formatting.add(f"G{r}", FormulaRule(formula=[f'LEFT($G${r},2)="OK"'], fill=groen))
        u.conditional_formatting.add(f"G{r}", FormulaRule(formula=[f'LEFT($G${r},5)="FOUT:"'], fill=rood))
    u.conditional_formatting.add(f"K{tr}", CellIsRule(operator="notEqual", formula=["0"], fill=rood))
    tot_cellen.append(f"K{tr}"); neg_cellen.append(f"G{s+1}")

# 3. Invoercontrole: alleen getallen in de change-cellen
dv = DataValidation(type="decimal", operator="between", formula1="-1000000000000", formula2="1000000000000",
                    allow_blank=True, showErrorMessage=True, errorTitle="Alleen getallen",
                    error="Vul een getal in (m2): positief voor toename, negatief voor afname.")
for s in STARTS:
    dv.add(f"H{s+3}:J{s+19}")
u.add_data_validation(dv)

# 4. Overall-status in G1
alles_som = "+".join(f"ABS(ROUND({c},2))" for c in tot_cellen)
alles_neg = ",".join(f'LEFT({c},2)="OK"' for c in neg_cellen)
u["G1"] = f'=IF(AND({alles_som}=0,{alles_neg}),"Change: alle controles OK","Change: controleer de blokken")'
u["G1"].font = Font(name="Arial", bold=True)
u.conditional_formatting.add("G1", FormulaRule(formula=['LEFT($G$1,13)="Change: alle "'], fill=groen))
u.conditional_formatting.add("G1", FormulaRule(formula=['LEFT($G$1,12)="Change: con"'], fill=rood))
wb.save(DOEL)
print("klaar", DOEL)
