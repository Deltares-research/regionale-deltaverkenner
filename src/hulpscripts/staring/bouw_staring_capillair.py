# -*- coding: utf-8 -*-
"""Bouwt blad 'CapOpstijging' (maximale capillaire opstijging als functie van de afstand tot het grondwater, per bodemtype)
uit de Staringreeks (Wosten e.a., 2001, tabel 3): stationaire flux volgens Mualem-van Genuchten, zuigspanning aan de
bovenkant 16000 cm (pF 4,2), gemiddelde over de ondergrond-bouwstenen van de bodemklasse (ongewogen).

Gebruik:  python bouw_staring_capillair.py uitvoer.xlsx
"""
import sys
import numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from staring_data import PARAMS
from staring_flux import q_max

PSI_TOP_CM = 16000.0
AFSTAND_CM = np.arange(0, 305, 5)                 # 0 t/m 300 cm, stap 5 cm
DAGEN_DEKADE = 10.0
# bodemklasse -> ondergrondbouwstenen (indeling uit bodemparameters-nederlandse-bodemtypen.md)
KLASSEN = {"Zand": ["O1", "O2", "O3", "O4"],
           "Klei en zavel": ["O8", "O9", "O10", "O11", "O12", "O13"],
           "Leem": ["O14", "O15"],
           "Moer": ["O18"],
           "Veen": ["O16", "O17"]}
PLAFOND_MM_DEKADE = 50.0                           # alleen ter begrenzing bij d -> 0 (5 mm/dag, boven de piekvraag)

def curve(bouwsteen):
    """mm per dekade bij elke afstand; d = 0 krijgt de waarde bij 1 cm (flux gaat naar oneindig)."""
    uit = []
    for d in AFSTAND_CM:
        q = q_max(max(d, 1.0), PSI_TOP_CM, PARAMS[bouwsteen])       # cm/d
        uit.append(q * 10.0 * DAGEN_DEKADE)                           # cm/d -> mm/dekade
    return np.array(uit)

def bereken():
    per_steen = {b: curve(b) for k in KLASSEN.values() for b in k}
    klasse = {k: np.mean([per_steen[b] for b in bs], axis=0) for k, bs in KLASSEN.items()}
    return per_steen, klasse

def schrijf(pad):
    per_steen, klasse = bereken()
    wb = Workbook(); ws = wb.active; ws.title = "CapOpstijging"
    kop = ["afstand_cm"] + list(KLASSEN)
    ws.append(kop)
    for i, d in enumerate(AFSTAND_CM):
        ws.append([int(d)] + [round(float(min(klasse[k][i], 1e9)), 3) for k in KLASSEN])
    for c in ws[1]: c.font = Font(name="Arial", bold=True); c.fill = PatternFill("solid", start_color="DDEBF7")
    ws.column_dimensions["A"].width = 12
    for col in "BCDEF": ws.column_dimensions[col].width = 16
    ws["H1"] = "Maximale capillaire opstijging (mm per dekade) bij afstand tot het grondwater (cm), berekend uit de Staringreeks."
    ws["H2"] = ("Methode: stationaire flux Mualem-van Genuchten, zuigspanning 16000 cm aan de bovenkant, "
                "gemiddelde van de ondergrond-bouwstenen per bodemklasse (zie blad Toelichting). Niet kalibreren: "
                "overschrijf alleen met nieuwe bronwaarden.")
    ws2 = wb.create_sheet("Toelichting")
    regels = [
        "Bron: Wosten, J.H.M., Veerman, G.J., De Groot, W.J.M. en Stolte, J. (2001). Waterretentie- en doorlatendheidskarakteristieken van boven- en ondergronden in Nederland: de Staringreeks. Alterra-rapport 153. https://edepot.wur.nl/43272 (tabel 3: parameters per bouwsteen).",
        "Berekening: voor een afstand d tussen grondwater en de onderkant van de wortelzone en een zuigspanning psi aan die onderkant geldt bij stationaire stroming d = integraal van dpsi / (1 + Q/K(psi)) van 0 tot psi. Daaruit volgt de maximale flux Q.",
        f"Zuigspanning aan de bovenkant: {PSI_TOP_CM:.0f} cm (pF 4,2, de droogste toestand in tabel 4 van het rapport); dat geeft de maximale flux. De werkelijke opstijging wordt in het model verder begrensd door het tekort in zone 1 en de voorraad van zone 2.",
        "Controle: de berekende kritieke z-afstand voor 1 mm/dag wijkt in 40 vergeleken punten (B1, B3, B5, B9, B12, B13, B16, O1, O4, O10, O14, O16, O17, O18; 100, 1000 en 16000 cm) hooguit 5% af van tabel 4 van het rapport (meestal minder dan 2%).",
        "Bodemklassen: Zand = O1-O4; Klei en zavel = O8-O13; Leem = O14-O15; Moer = O18; Veen = O16-O17 (eigen indeling, zoals in bodemparameters-nederlandse-bodemtypen.md). Grof zand (O5), keileem (O6) en beekleem (O7) zitten niet in de klassen. Gemiddelde ongewogen.",
        f"Bij een afstand van 0 cm gaat de flux naar oneindig; de waarde bij 1 cm wordt gebruikt en het model begrenst op cap_plafond_mm_dekade (standaard {PLAFOND_MM_DEKADE:.0f} mm per dekade, boven de piekvraag; geen kalibratieparameter).",
        "Beperking: een homogeen profiel. Dunne lagen en heterogeniteit kunnen de opstijging verstoren (rapport, par. 5.3). De afstand tot het grondwater volgt in het model uit de vulling van zone 2 en is een benadering.",
    ]
    for r in regels: ws2.append([r])
    ws2.column_dimensions["A"].width = 160
    for row in ws2.iter_rows():
        for c in row: c.alignment = Alignment(wrap_text=True, vertical="top"); c.font = Font(name="Arial")
    # bouwstenen
    ws3 = wb.create_sheet("Per_bouwsteen")
    ws3.append(["afstand_cm"] + list(per_steen))
    for i, d in enumerate(AFSTAND_CM):
        ws3.append([int(d)] + [round(float(per_steen[b][i]), 3) for b in per_steen])
    wb.save(pad)
    return klasse

if __name__ == "__main__":
    klasse = schrijf(sys.argv[1] if len(sys.argv) > 1 else "CapOpstijging_Staring.xlsx")
    df = pd.DataFrame(klasse, index=AFSTAND_CM)
    print(df.loc[[5, 25, 50, 75, 100, 150, 200, 300]].round(1).to_string())
