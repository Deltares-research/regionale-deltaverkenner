# -*- coding: utf-8 -*-
"""Voegt het baseline-landgebruik van alle overige regio's (csv) als platte tabel toe aan blad Landgebruik."""
import csv, glob, re
from copy import copy
import openpyxl
from openpyxl.styles import Font

BASIS = "LandgebruiksOppervlaktes_dr17_fix.xlsx"
DOEL = "LandgebruiksOppervlaktes_alle.xlsx"
BODEM_NAAM = {"zand": "Zand", "klei en zavel": "Klei en zavel", "leem": "Leem", "moer": "Moer", "veen": "Veen"}
BODEM_VOLGORDE = ["Zand", "Klei en zavel", "Leem", "Moer", "Veen"]
BEHEER_BRON = {"Niet beregend": "niet beheerd", "Opp": "beregend_opp", "GW": "beregend_gw"}
BEHEER_VOLGORDE = ["niet beheerd", "beregend_opp", "beregend_gw"]
AL_AANWEZIG = {"Kampereiland", "Reg17"}          # al geimporteerd (en in Landgebruik)

wb = openpyxl.load_workbook(BASIS, data_only=True)       # alleen om te lezen (mapping, controle)
ws_in = wb["Reg17OppHoofdcategorieen_m2"]
mapping = {ws_in.cell(row=1, column=c).value: (BODEM_NAAM[ws_in.cell(row=2, column=c).value], ws_in.cell(row=3, column=c).value)
           for c in range(3, 88)}
assert len(mapping) == 85
gebruik_volgorde = list(dict.fromkeys(g for _, g in mapping.values()))

def lees_csv(pad):
    rows = list(csv.reader(open(pad, encoding="utf-8-sig")))
    kop = rows[0][2:]
    assert kop == list(mapping), pad
    assert [r[0] for r in rows[1:]] == ["GW", "Opp", "Niet beregend"], pad
    data = {}
    for r in rows[1:]:
        for naam, w in zip(kop, r[2:]):
            b, g = mapping[naam]
            val = float(w)
            assert val >= 0, (pad, naam, w)
            data[(b, g, BEHEER_BRON[r[0]])] = val
    return data

def regionaam(bestand):
    m = re.match(r"Reg(\d+)Opp", bestand)
    return f"Deelregio{m.group(1)}" if m else bestand.split("_")[0]

csvs = {}
for f in glob.glob("csv_in/*.csv"):
    sleutel = f.split("/")[-1].split("Opp")[0].rstrip("_")
    csvs[sleutel] = lees_csv(f)

# controle: csv == de al geimporteerde (met de hand van labels voorziene) bladen
for sleutel, blad in (("Reg17", "Reg17OppHoofdcategorieen_m2"), ("Kampereiland", "Kampereiland_OppHoofdcategoriee")):
    ws = wb[blad]
    tot_blad = sum(float(ws.cell(row=r, column=c).value) for r in (4, 5, 6) for c in range(3, 88))
    assert abs(tot_blad - sum(csvs[sleutel].values())) < 1e-6, sleutel
    for c in range(3, 88):
        b, g = mapping[ws.cell(row=1, column=c).value]
        for r in (4, 5, 6):
            assert abs(float(ws.cell(row=r, column=c).value) - csvs[sleutel][(b, g, BEHEER_BRON[ws.cell(row=r, column=1).value])]) < 1e-6
print("CSV Reg17 en Kampereiland == bladen in de spreadsheet: OK")

# ---- tabel uitbreiden ---------------------------------------------------------
wb = openpyxl.load_workbook(BASIS)
ws = wb["Landgebruik"]
stijl = [copy(c._style) for c in ws[2][:6]]
nieuwe = sorted((k for k in csvs if k not in AL_AANWEZIG), key=lambda k: int(re.sub(r"\D", "", k)))
assert len(nieuwe) == 20, nieuwe
rij = ws.max_row + 1
assert rij == 1022
blauw = Font(name="Arial", color="FF0000FF")
samenvatting = []
for k in nieuwe:
    regio = regionaam(k + "Opp")
    data = csvs[k]; n0 = rij
    for b in BODEM_VOLGORDE:
        for g in gebruik_volgorde:
            for bh in BEHEER_VOLGORDE:
                vals = ["baseline", regio, b, g, bh, data[(b, g, bh)]]
                for j, w in enumerate(vals):
                    c = ws.cell(row=rij, column=1 + j, value=w); c._style = copy(stijl[j])
                    if j == 5:
                        c.font = blauw; c.number_format = "#,##0"
                rij += 1
    samenvatting.append((regio, rij - n0, sum(data.values())))
t = ws.tables["tbl_landgebruik3"]
t.ref = f"A1:F{rij - 1}"
if t.autoFilter is not None:
    t.autoFilter.ref = t.ref
from openpyxl.comments import Comment
c = Comment("Volledige grid (ook rijen met 0 m2). Eenheid: m2. Regio's Kampereiland en Deelregio17 (baseline en scenario): "
            "kolom oppervlak_m2 = formule naar Landgebruik_UI. Deelregio1 t/m 21 (baseline): waarden uit de csv-bestanden "
            "(map Output), nog niet gekoppeld aan Landgebruik_UI. Het model slaat rijen met 0 over.", "Claude")
c.width, c.height = 340, 150
ws["A1"].comment = c
wb.save(DOEL)
print("rijen in tabel:", rij - 2)
for r in samenvatting: print(r)
