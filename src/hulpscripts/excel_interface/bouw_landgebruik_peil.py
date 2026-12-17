# -*- coding: utf-8 -*-
"""Bouwt LandgebruiksOppervlaktes_peil.xlsx uit de 44 peil0/peil1 csv-bestanden (zes beheervormen)."""
import csv, json, re, sys, os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment

SP = os.path.dirname(os.path.abspath(__file__))
CSV_NIEUW = "/mnt/user-data/uploads/Bodem_Gewassen_Peil_Oppervlak--Output/"
CSV_OUD = SP + "/csv_in/"
UIT = sys.argv[1] if len(sys.argv) > 1 else SP + "/LandgebruiksOppervlaktes_peil.xlsx"

mapping = json.load(open(SP + "/mapping.json"))                  # (kolomnaam, bodem, landgebruik)
BODEM_NAAM = {"zand": "Zand", "klei en zavel": "Klei en zavel", "leem": "Leem", "moer": "Moer", "veen": "Veen"}
BODEMTYPEN = ["Zand", "Klei en zavel", "Leem", "Moer", "Veen"]
GEBRUIKEN = list(dict.fromkeys(g for _, _, g in mapping))
assert len(mapping) == 85 and len(GEBRUIKEN) == 17
kol2 = {k: (BODEM_NAAM[b], g) for k, b, g in mapping}
BEHEERVORMEN = ["niet beheerd", "niet beheerd + peil", "beregend_opp", "beregend_opp + peil",
                "beregend_gw", "beregend_gw + peil"]
BRON = {("Niet beregend", "peil0"): "niet beheerd", ("Niet beregend", "peil1"): "niet beheerd + peil",
        ("Opp", "peil0"): "beregend_opp", ("Opp", "peil1"): "beregend_opp + peil",
        ("GW", "peil0"): "beregend_gw", ("GW", "peil1"): "beregend_gw + peil"}
REGIOS_BRON = ["Kampereiland"] + [f"Reg{i}" for i in range(1, 22)]
def regionaam(b): return b if b == "Kampereiland" else "Deelregio" + b[3:]
REGIOS = [regionaam(b) for b in REGIOS_BRON]

def lees(pad):
    rows = list(csv.reader(open(pad, encoding="utf-8-sig")))
    kop = rows[0][2:]
    assert kop == [m[0] for m in mapping], pad
    assert [r[0] for r in rows[1:]] == ["GW", "Opp", "Niet beregend"], pad
    d = {}
    for r in rows[1:]:
        assert len(r) == 87, pad
        for k, w in zip(kop, r[2:]):
            v = float(w); assert v >= 0, (pad, k, w)
            d[(r[0], k)] = v
    return d

data, tot_csv, tot_oud = {}, {}, {}
for b, regio in zip(REGIOS_BRON, REGIOS):
    for p in ("peil0", "peil1"):
        d = lees(f"{CSV_NIEUW}{b}_OppHoofdcategorieen_{p}_m2.csv")
        for (rij, k), v in d.items():
            bodem, geb = kol2[k]
            key = (regio, bodem, geb, BRON[(rij, p)])
            assert key not in data
            data[key] = v
        for rij in ("GW", "Opp", "Niet beregend"):
            tot_csv[(regio, p, rij)] = sum(v for (r, _), v in d.items() if r == rij)
    oud = CSV_OUD + (f"{b}_OppHoofdcategorieen_m2.csv" if b == "Kampereiland" else f"{b}OppHoofdcategorieen_m2.csv")
    tot_oud[regio] = sum(float(x) for r in list(csv.reader(open(oud, encoding="utf-8-sig")))[1:] for x in r[2:])
assert len(data) == 22 * 510, len(data)
_v = {r: sum(v for (rr, p, _), v in tot_csv.items() if rr == r) / tot_oud[r] * 100 - 100 for r in REGIOS}
VERSCHIL_MIN, VERSCHIL_MAX = min(_v.values()), max(_v.values())
VERSCHIL_TOT = sum(sum(v for (rr, p, _), v in tot_csv.items() if rr == r) for r in REGIOS) / sum(tot_oud.values()) * 100 - 100

# ------------------------------------------------------------------ stijl
ARIAL = "Arial"
f_norm = Font(name=ARIAL, size=10); f_bold = Font(name=ARIAL, size=10, bold=True)
f_wit = Font(name=ARIAL, size=10, bold=True, color="FFFFFFFF")
f_inv = Font(name=ARIAL, size=10, color="FF0000FF")
f_klein = Font(name=ARIAL, size=9, italic=True, color="FF595959")
f_titel = Font(name=ARIAL, size=14, bold=True)
vul_kop = PatternFill("solid", fgColor="FF1F3864"); vul_kop2 = PatternFill("solid", fgColor="FF2F5597")
vul_tot = PatternFill("solid", fgColor="FFD9E1F2"); vul_inv = PatternFill("solid", fgColor="FFFFF2CC")
vul_scen = PatternFill("solid", fgColor="FFE2EFDA"); vul_peil = PatternFill("solid", fgColor="FFDDEBF7")
dun = Side(style="thin", color="FFBFBFBF"); rand = Border(top=dun, bottom=dun, left=dun, right=dun)
GETAL = '#,##0;[Red]-#,##0;"-"'

wb = openpyxl.Workbook()

# ------------------------------------------------------------------ Lees mij
wl = wb.active; wl.title = "Lees mij"
regels = [
 ("Landgebruik en oppervlaktes met peilbeheer", f_titel),
 ("Bron: 44 csv-bestanden in de map Bodem_Gewassen_Peil_Oppervlak/Output (Kampereiland en Reg1 t/m Reg21, elk een peil0- en een peil1-bestand).", f_norm),
 ("", f_norm),
 ("Opbouw", f_bold),
 ("peil0 = oppervlak zonder peilbeheer, peil1 = oppervlak met peilbeheer. Samen vormen ze het oppervlak van de regio.", f_norm),
 ("Beheerrijen uit de csv: 'Niet beregend' -> niet beheerd, 'Opp' -> beregend_opp, 'GW' -> beregend_gw. Peil1 krijgt het achtervoegsel ' + peil'.", f_norm),
 ("Zes beheervormen: niet beheerd, niet beheerd + peil, beregend_opp, beregend_opp + peil, beregend_gw, beregend_gw + peil.", f_norm),
 ("Bodemtypen: bod1 = veen, bod2 = moer, bod3 = zand, bod4 = klei en zavel, bod5 = leem (zoals in de eerdere import; kolomnamen zijn ongewijzigd).", f_norm),
 ("", f_norm),
 ("Bladen", f_bold),
 ("Landgebruik: platte tabel (scenario, regio, bodemtype, landgebruik, beheer, oppervlak_m2), 22 regio's x 510 rijen = 11.220 rijen, scenario 'baseline'. Vaste waarden in m2, inclusief nullen.", f_norm),
 ("Landgebruik_UI: kies de regio in cel A1. Per bodemtype een blok Baseline (formules), Change (invoer, blauw op geel) en Scenario (baseline + change).", f_norm),
 ("Landgebruik_scenario: platte tabel van het scenario 'scenario' voor de gekozen regio, in dezelfde indeling als Landgebruik (formules naar het scenarioblok).", f_norm),
 ("Landgebruik_basecase: platte tabel van de baseline (basecase) voor de gekozen regio, zelfde indeling als Landgebruik_scenario (formules naar het baselineblok). Samen met Landgebruik_scenario de twee tabellen voor een modelrun.", f_norm),
 ("Import_controle: totalen per regio uit de csv's (peil0, peil1), vergelijking met de oude csv's (zonder peil) en met de tabel Landgebruik.", f_norm),
 ("Lijsten: regio's, bodemtypen, landgebruiken en beheervormen.", f_norm),
 ("", f_norm),
 ("Let op", f_bold),
 (f"Het totale oppervlak in deze csv's wijkt af van de oudere csv's zonder peilonderscheid: totaal {VERSCHIL_TOT:+.1f}%, per regio van {VERSCHIL_MIN:+.1f}% tot {VERSCHIL_MAX:+.1f}% (zie Import_controle). Het verschil zit vooral in Gras en Open water (meer) en in Heide en Verhard (minder); Deelregio13 is veel kleiner. Navraag bij de aanleverende partij wordt aanbevolen.", f_norm),
 ("Het model leest geen formulecellen zonder opgeslagen waarde. Dit bestand is in LibreOffice doorgerekend zodat de formules een waarde hebben. Het model gebruikt de tabel Landgebruik (vaste waarden).", f_norm),
 ("Voor beheer met ' + peil' moet in het blad Beheer van de invoerwerkmap een rij per peil-beheervorm staan en de kolommen chloride_peilwater_mg_per_l en streefpeil_fractie (zie het ontwerpdocument peilbeheer).", f_norm),
]
for i, (t, f) in enumerate(regels, 1):
    c = wl.cell(i, 1, t); c.font = f; c.alignment = Alignment(wrap_text=True, vertical="top")
wl.column_dimensions["A"].width = 150

# ------------------------------------------------------------------ Landgebruik
ws = wb.create_sheet("Landgebruik")
kop = ["scenario", "regio", "bodemtype", "landgebruik", "beheer", "oppervlak_m2"]
ws.append(kop)
for c in ws[1]: c.font = f_wit; c.fill = vul_kop; c.alignment = Alignment(horizontal="center")
for regio in REGIOS:
    for b in BODEMTYPEN:
        for g in GEBRUIKEN:
            for bh in BEHEERVORMEN:
                ws.append(["baseline", regio, b, g, bh, data[(regio, b, g, bh)]])
n_last = ws.max_row
for row in ws.iter_rows(min_row=2, max_row=n_last):
    for c in row: c.font = f_norm
    row[5].font = f_inv; row[5].number_format = "#,##0"
for col, w in zip("ABCDEF", (12, 16, 15, 30, 22, 16)): ws.column_dimensions[col].width = w
t = Table(displayName="tbl_landgebruik", ref=f"A1:F{n_last}")
t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
ws.add_table(t); ws.freeze_panes = "A2"
ws["A1"].comment = Comment("Volledige grid inclusief rijen met 0 m2 (het model slaat nullen over). Eenheid: m2. "
                           "Bron: csv-bestanden peil0/peil1; peil1 = beheer met ' + peil'.", "Claude")

# ------------------------------------------------------------------ Lijsten
wi = wb.create_sheet("Lijsten")
wi["A1"], wi["B1"], wi["C1"], wi["D1"] = "regio", "bodemtype", "landgebruik", "beheer"
for i, r in enumerate(REGIOS, 2): wi.cell(i, 1, r)
for i, r in enumerate(BODEMTYPEN, 2): wi.cell(i, 2, r)
for i, r in enumerate(GEBRUIKEN, 2): wi.cell(i, 3, r)
for i, r in enumerate(BEHEERVORMEN, 2): wi.cell(i, 4, r)
for row in wi.iter_rows():
    for c in row: c.font = f_norm
for c in wi[1]: c.font = f_wit; c.fill = vul_kop
for col, w in zip("ABCD", (16, 16, 30, 22)): wi.column_dimensions[col].width = w
wb.defined_names["Regio_lijst"] = DefinedName("Regio_lijst", attr_text=f"Lijsten!$A$2:$A${1 + len(REGIOS)}")

# ------------------------------------------------------------------ Landgebruik_UI
ui = wb.create_sheet("Landgebruik_UI")
NB = len(BEHEERVORMEN)                       # 6
BL, CH, SC = 1, 10, 19                       # eerste kolom (label) van baseline, change, scenario
def col(start, j): return L(start + 1 + j)   # kolomletter van beheer j in blok
def tot(start): return L(start + 1 + NB)
STARTS = [2 + 22 * i for i in range(5)]      # titelrij per bodemtype
FIRST, LAST = 3, 3 + len(GEBRUIKEN) - 1      # offsets t.o.v. s: data s+3 .. s+19
ui["A1"] = REGIOS[REGIOS_BRON.index("Kampereiland")]
ui["A1"].font = Font(name=ARIAL, size=12, bold=True); ui["A1"].fill = vul_inv; ui["A1"].border = rand
dv = DataValidation(type="list", formula1="=Regio_lijst", allow_blank=False, showErrorMessage=True,
                    errorTitle="Onbekende regio", error="Kies een regio uit de lijst.",
                    promptTitle="Regio", prompt="Kies een regio uit de lijst.", showInputMessage=True)
ui.add_data_validation(dv); dv.add("A1")
ui["B1"] = "<- kies regio"; ui["B1"].font = f_klein
s_ = STARTS
ui[f"{tot(BL)}1"] = ("=(" + "+".join(f"{tot(BL)}{s + 20}" for s in s_) + ")-SUMIFS(Landgebruik!$F:$F,Landgebruik!$A:$A,$B$3,Landgebruik!$B:$B,$A$1)")
ui[f"{L(BL+3)}1"] = "Controle UI minus tabel (m2, moet 0 zijn):"
ui[f"{L(BL+3)}1"].font = f_klein; ui[f"{L(BL+3)}1"].alignment = Alignment(horizontal="right")
ui[f"{tot(BL)}1"].number_format = GETAL
ch_lab = L(CH)
cond_ok = " ,".join(f'LEFT({ch_lab}{s + 1},2)="OK"' for s in s_)
ui[f"{ch_lab}1"] = ('=IF(AND(' + "+".join(f"ABS(ROUND({tot(CH)}{s + 20},2))" for s in s_) + '=0,'
                    + ",".join(f'LEFT({ch_lab}{s},2)="OK"' for s in s_) + ',' +
                    ",".join(f'LEFT({ch_lab}{s + 1},2)="OK"' for s in s_) + '),"Change: alle controles OK","Change: controleer de blokken")')
# (controles per blok: titelrij = som, titelrij+1 = negatief)
for s in s_:
    # titel, scenario-/regiorij, kopregel
    for st, naam in ((BL, "baseline"), (CH, "change"), (SC, "scenario")):
        a, z = L(st + 1), tot(st)
        ui.merge_cells(f"{a}{s}:{z}{s}"); ui.merge_cells(f"{a}{s + 1}:{z}{s + 1}")
    bodem_nr = s_.index(s)
    ui[f"{L(BL+1)}{s}"] = f"Bodemtype {bodem_nr + 1}: {BODEMTYPEN[bodem_nr]}"
    ui[f"{L(CH+1)}{s}"] = f"={L(BL+1)}{s}"; ui[f"{L(SC+1)}{s}"] = f"={L(BL+1)}{s}"
    ui[f"A{s + 1}"] = '="Regio: "&$A$1'
    ui[f"{L(BL+1)}{s + 1}"] = "baseline" if s == s_[0] else None
    ui[f"{L(BL+1)}{s + 1}"] = "baseline"
    ui[f"{L(CH+1)}{s + 1}"] = '="Change "&$A$1&" (m2; + toename, - afname)"'
    ui[f"{L(SC+1)}{s + 1}"] = '="Scenario "&$A$1&" (m2) = baseline + change"'
    # controles in de labelkolom van het change-blok
    d0, d1 = s + FIRST, s + LAST
    rng_b = f"{col(BL,0)}{d0}:{col(BL,NB-1)}{d1}"; rng_c = f"{col(CH,0)}{d0}:{col(CH,NB-1)}{d1}"
    ui[f"{ch_lab}{s}"] = f'=IF(ROUND({tot(CH)}{s + 20},2)=0,"OK: som change = 0","FOUT: som change = "&TEXT({tot(CH)}{s + 20},"#,##0")&" m2")'
    ui[f"{ch_lab}{s + 1}"] = (f'=IF(SUMPRODUCT(--(({rng_b}+{rng_c})<-0.005))=0,"OK: geen negatieve oppervlakte",'
                              f'"FOUT: "&SUMPRODUCT(--(({rng_b}+{rng_c})<-0.005))&" cel(len) onder 0")')
    for r in (s, s + 1):
        ui[f"{ch_lab}{r}"].font = f_bold
    # kop
    kr = s + 2
    for st in (BL, CH, SC):
        for j, bh in enumerate(BEHEERVORMEN):
            ui[f"{col(st, j)}{kr}"] = bh if st == BL else f"={col(BL, j)}{kr}"
        ui[f"{tot(st)}{kr}"] = "totaal"
        if st != BL: ui[f"{L(st)}{kr}"] = None
    # data
    for i, g in enumerate(GEBRUIKEN):
        r = s + FIRST + i
        ui[f"A{r}"] = g
        ui[f"{L(CH)}{r}"] = f"=$A{r}"; ui[f"{L(SC)}{r}"] = f"=$A{r}"
        for j in range(NB):
            cb, cc, cs = col(BL, j), col(CH, j), col(SC, j)
            ui[f"{cb}{r}"] = (f"=SUMIFS(Landgebruik!$F:$F,Landgebruik!$A:$A,${L(BL+1)}${s + 1},Landgebruik!$B:$B,$A$1,"
                              f"Landgebruik!$C:$C,TRIM(MID(${L(BL+1)}${s},FIND(\":\",${L(BL+1)}${s})+1,50)),"
                              f"Landgebruik!$D:$D,$A{r},Landgebruik!$E:$E,{cb}${kr})")
            ui[f"{cc}{r}"] = None
            ui[f"{cs}{r}"] = f"={cb}{r}+{cc}{r}"
        for st in (BL, CH, SC):
            ui[f"{tot(st)}{r}"] = f"=SUM({col(st,0)}{r}:{col(st,NB-1)}{r})"
    tr = s + 20
    ui[f"A{tr}"] = "Totaal"; ui[f"{L(CH)}{tr}"] = "totaal"; ui[f"{L(SC)}{tr}"] = "totaal"
    for st in (BL, CH, SC):
        for j in range(NB + 1):
            c = L(st + 1 + j)
            ui[f"{c}{tr}"] = f"=SUM({c}{s + FIRST}:{c}{s + LAST})"
    # opmaak
    for st in (BL, CH, SC):
        a, z = L(st + 1), tot(st)
        ui[f"{a}{s}"].font = f_wit; ui[f"{a}{s}"].fill = vul_kop; ui[f"{a}{s}"].alignment = Alignment(horizontal="center")
        ui[f"{a}{s + 1}"].font = f_bold; ui[f"{a}{s + 1}"].alignment = Alignment(horizontal="center")
        for j in range(NB + 1):
            c = ui[f"{L(st + 1 + j)}{kr}"]
            c.font = f_wit; c.fill = vul_kop2 if (j % 2 == 0 or j == NB) else vul_kop
            if j < NB and "+ peil" in BEHEERVORMEN[j]: c.fill = PatternFill("solid", fgColor="FF2E75B6")
            c.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")
        ui.row_dimensions[kr].height = 28
        for i in range(len(GEBRUIKEN)):
            r = s + FIRST + i
            lab = ui[f"{L(st)}{r}"]; lab.font = f_norm
            for j in range(NB + 1):
                c = ui[f"{L(st + 1 + j)}{r}"]
                c.number_format = GETAL; c.border = rand
                c.font = f_bold if j == NB else (f_inv if st == CH else f_norm)
                if st == CH and j < NB: c.fill = vul_inv
                elif st == SC and j < NB: c.fill = vul_scen
                elif j == NB: c.fill = vul_tot
        for j in range(NB + 1):
            c = ui[f"{L(st + 1 + j)}{tr}"]; c.font = f_bold; c.fill = vul_tot; c.number_format = GETAL; c.border = rand
        ui[f"{L(st)}{tr}"].font = f_bold
    ui[f"A{tr}"].font = f_bold
    # voorwaardelijke opmaak: negatief scenario / som change <> 0
    red = PatternFill("solid", bgColor="FFFFC7CE")
    ui.conditional_formatting.add(f"{col(SC,0)}{d0}:{col(SC,NB-1)}{d1}",
                                  FormulaRule(formula=[f"{col(SC,0)}{d0}<-0.005"], fill=red, font=Font(name=ARIAL, color="FF9C0006")))
    ui.conditional_formatting.add(f"{ch_lab}{s}:{ch_lab}{s + 1}",
                                  FormulaRule(formula=[f'LEFT({ch_lab}{s},4)="FOUT"'], fill=red))
    ui.conditional_formatting.add(f"{tot(CH)}{tr}", FormulaRule(formula=[f"ABS({tot(CH)}{tr})>0.005"], fill=red))
# data validatie change-invoer
dvc = DataValidation(type="decimal", operator="between", formula1="-1000000000000", formula2="1000000000000",
                     showErrorMessage=True, errorTitle="Alleen getallen",
                     error="Vul een getal in (m2): positief voor toename, negatief voor afname.")
ui.add_data_validation(dvc)
for s in s_:
    dvc.add(f"{col(CH,0)}{s + FIRST}:{col(CH,NB-1)}{s + LAST}")
ui[f"{L(BL+3)}1"].alignment = Alignment(horizontal="right")
ui["A1"].alignment = Alignment(horizontal="left")
ui.column_dimensions["A"].width = 28
ui.column_dimensions[L(CH)].width = 30
ui.column_dimensions[L(SC)].width = 28
for st in (BL, CH, SC):
    for j in range(NB + 1): ui.column_dimensions[L(st + 1 + j)].width = 13.5
for c in (L(CH - 1), L(SC - 1)): ui.column_dimensions[c].width = 3
ui.sheet_view.zoomScale = 85
ui.freeze_panes = "B2"

# ------------------------------------------------------------------ Landgebruik_scenario
sc = wb.create_sheet("Landgebruik_scenario")
sc.append(kop)
for c in sc[1]: c.font = f_wit; c.fill = vul_kop; c.alignment = Alignment(horizontal="center")
r_out = 2
for bi, b in enumerate(BODEMTYPEN):
    s = s_[bi]
    for i, g in enumerate(GEBRUIKEN):
        for j, bh in enumerate(BEHEERVORMEN):
            sc.append(["scenario", "=Landgebruik_UI!$A$1", b, g, bh, f"=Landgebruik_UI!{col(SC, j)}{s + FIRST + i}"])
for row in sc.iter_rows(min_row=2):
    for c in row: c.font = f_norm
    row[5].number_format = "#,##0"
for c, w in zip("ABCDEF", (12, 16, 15, 30, 22, 16)): sc.column_dimensions[c].width = w
ts = Table(displayName="tbl_landgebruik_scenario", ref=f"A1:F{sc.max_row}")
ts.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
sc.add_table(ts); sc.freeze_panes = "A2"

# ------------------------------------------------------------------ Landgebruik_basecase
bc = wb.create_sheet("Landgebruik_basecase")
bc.append(kop)
for c in bc[1]: c.font = f_wit; c.fill = vul_kop; c.alignment = Alignment(horizontal="center")
for bi, b in enumerate(BODEMTYPEN):
    s = s_[bi]
    for i, g in enumerate(GEBRUIKEN):
        for j, bh in enumerate(BEHEERVORMEN):
            bc.append(["baseline", "=Landgebruik_UI!$A$1", b, g, bh, f"=Landgebruik_UI!{col(BL, j)}{s + FIRST + i}"])
for row in bc.iter_rows(min_row=2):
    for c in row: c.font = f_norm
    row[5].number_format = "#,##0"
for c, w in zip("ABCDEF", (12, 16, 15, 30, 22, 16)): bc.column_dimensions[c].width = w
tb = Table(displayName="tbl_landgebruik_basecase", ref=f"A1:F{bc.max_row}")
tb.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
bc.add_table(tb); bc.freeze_panes = "A2"

# ------------------------------------------------------------------ Import_controle
ic = wb.create_sheet("Import_controle")
koppen = ["regio", "peil0 Niet beregend", "peil0 Opp", "peil0 GW", "peil1 Niet beregend", "peil1 Opp", "peil1 GW",
          "totaal csv (peil0+peil1)", "totaal oude csv (zonder peil)", "verschil nieuw t.o.v. oud (%)",
          "aandeel met peilbeheer (%)", "totaal in tabel Landgebruik", "controle tabel - csv (m2, moet 0 zijn)"]
for j, k in enumerate(koppen, 1):
    c = ic.cell(1, j, k); c.font = f_wit; c.fill = vul_kop; c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
ic.row_dimensions[1].height = 42
for i, regio in enumerate(REGIOS, 2):
    ic.cell(i, 1, regio)
    for j, (p, r) in enumerate([("peil0", "Niet beregend"), ("peil0", "Opp"), ("peil0", "GW"),
                                ("peil1", "Niet beregend"), ("peil1", "Opp"), ("peil1", "GW")], 2):
        ic.cell(i, j, tot_csv[(regio, p, r)])
    ic.cell(i, 8, f"=SUM(B{i}:G{i})")
    ic.cell(i, 9, tot_oud[regio])
    ic.cell(i, 10, f"=H{i}/I{i}-1")
    ic.cell(i, 11, f"=IF(H{i}=0,0,SUM(E{i}:G{i})/H{i})")
    ic.cell(i, 12, f"=SUMIFS(Landgebruik!$F:$F,Landgebruik!$B:$B,$A{i})")
    ic.cell(i, 13, f"=L{i}-H{i}")
n = 1 + len(REGIOS)
ic.cell(n + 1, 1, "Totaal")
for j in (2, 3, 4, 5, 6, 7, 8, 9, 12, 13):
    ic.cell(n + 1, j, f"=SUM({L(j)}2:{L(j)}{n})")
ic.cell(n + 1, 10, f"=H{n + 1}/I{n + 1}-1"); ic.cell(n + 1, 11, f"=SUM(E{n + 1}:G{n + 1})/H{n + 1}")
for row in ic.iter_rows(min_row=2, max_row=n + 1):
    for c in row: c.font = f_norm
    for c in row[1:9] + row[11:13]: c.number_format = "#,##0"
    row[9].number_format = "0.0%"; row[10].number_format = "0.0%"
for c in ic[n + 1]: c.font = f_bold; c.fill = vul_tot
ic.column_dimensions["A"].width = 16
for j in range(2, 14): ic.column_dimensions[L(j)].width = 17
ic.cell(n + 3, 1, "Eenheid: m2. De oude csv's zijn de bestanden uit de map Bodem_Gewassen_Oppervlak/Output (zonder peilonderscheid). "
                  "Kolom J toont het verschil van de nieuwe csv's ten opzichte van de oude (positief = nieuwe csv's hebben meer oppervlak).").font = f_klein
ic.freeze_panes = "B2"

# volgorde bladen
wb._sheets = [wb[n] for n in ["Lees mij", "Landgebruik_UI", "Landgebruik", "Landgebruik_scenario", "Landgebruik_basecase", "Import_controle", "Lijsten"]]
wb.active = 1
wb.save(UIT)
print("opgeslagen", UIT, "rijen", n_last - 1, "scenario", sc.max_row - 1)
