# -*- coding: utf-8 -*-
"""
Volledige run: basecase Deelregio17, met de huidige beste schatting van de instellingen.

Spyder: werk de cellen (#%%) van boven naar beneden af (of draai het hele script).
De invoer komt uit data/3-input, de uitvoer gaat naar data/4-output/runs (zie src/model/pad.py).

Alle keuzes staan in cel 1. Ze worden bij elke run bewaard in een tekstbestand naast de uitvoer.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model'))
from pad import *   # paden (ROOT, INVOER, LHM, WERK, RESULTATEN); werkmap = WERK (data/2-interim)
#%% Cel 1 - Keuzes (hier staan ALLE instellingen van de run)
import os, datetime
import pandas as pd

EXCEL = str(INVOER / "scenario_invoer_template.xlsx")                  # invoerwerkmap (Bodem, Gewas, Beheer, Algemeen, tijdreeksen, ...)
LANDGEBRUIK_PAD = str(INVOER / "LandgebruiksOppervlaktes_peil.xlsx")   # bladen Landgebruik_basecase / Landgebruik_scenario
LANDGEBRUIK_SCENARIO = "baseline"                        # basecase
REGIO = "Deelregio17"                                    # moet in Landgebruik_UI (cel A1) gekozen zijn

SCEN_NEERSLAG = "Deelregio17"          # kolom in blad Neerslag
SCEN_POTVERDAMPING = "Deelregio17"     # kolom in blad Potverdamping
SCEN_KWEL = "Deelregio17"              # kolom in blad Kwel      (deelregiokolom; herkomst LHM nog te bevestigen)
SCEN_WEGZIJGING = "Deelregio17"        # kolom in blad Wegzijging (idem)

# Beregeningsregel: None = volg blad Algemeen (rij beregening_regel: 1 = behoefte, 0 = veldcapaciteit; standaard 1).
#                   Alleen invullen om de werkmap voor deze run te overschrijven:
#                   "behoefte" (aanvullen tot genoeg voor Ks=1 en potentiële verdamping)
#                   "veldcapaciteit" (oude regel: elke dekade aanvullen tot smax1)
BEREGENING_REGEL = None

EENHEID_NEERSLAG = "mm/dag"
EENHEID_POTVERDAMPING = "mm/dag"
EENHEID_KWEL = "mm/dekade"
EENHEID_WEGZIJGING = "mm/dekade"
SCHRIKKELJAAR = False

# Deze instellingen staan in blad Algemeen van de werkmap en worden daar gelezen (hier alleen ter controle getoond):
#   cap_koppeling_zone2 = 0 (vaste max. capillaire opstijging per bodemtype), ow_fallback_andere_klasse = 0,
#   s0_2_fractie, ow_verdampingsfactor, ow_diepte_niet_peil_mm, ow_s0_niet_peil_fractie, streefpeil_fractie (blad Beheer)

UITVOER_EXCEL = str(RESULTATEN / f"uitvoer_{LANDGEBRUIK_SCENARIO}_{REGIO}.xlsx")
UITVOER_VOLLEDIG = str(RESULTATEN / f"uitvoer_volledig_{LANDGEBRUIK_SCENARIO}_{REGIO}.xlsx")
KEUZES_TXT = str(RESULTATEN / f"keuzes_{LANDGEBRUIK_SCENARIO}_{REGIO}.txt")

#%% Cel 2 - Doorrekenen
from regiomodel import draai_regio
from uitvoer_excel import schrijf_uitvoer_excel
from uitvoer_volledig import schrijf_volledige_uitvoer

alg = pd.read_excel(EXCEL, sheet_name="Algemeen").set_index("parameter")["waarde"]
print("Instellingen uit blad Algemeen:")
for p in ("cap_koppeling_zone2", "cap_plafond_mm_dekade", "ow_fallback_andere_klasse", "s0_1_fractie", "s0_2_fractie",
          "kritische_fractie", "ow_verdampingsfactor", "ow_diepte_niet_peil_mm", "ow_s0_niet_peil_fractie", "beregening_regel"):
    print(f"  {p:28s} {alg.get(p, '(rij ontbreekt: standaardwaarde van de code)')}")

uitvoer = draai_regio(
    EXCEL, LANDGEBRUIK_SCENARIO, REGIO,
    scen_neerslag=SCEN_NEERSLAG, scen_potverdamping=SCEN_POTVERDAMPING,
    scen_kwel=SCEN_KWEL, scen_wegzijging=SCEN_WEGZIJGING,
    eenheid_neerslag=EENHEID_NEERSLAG, eenheid_potverdamping=EENHEID_POTVERDAMPING,
    eenheid_kwel=EENHEID_KWEL, eenheid_wegzijging=EENHEID_WEGZIJGING,
    schrikkeljaar=SCHRIKKELJAAR, landgebruik_pad=LANDGEBRUIK_PAD,
    beregening_regel_override=BEREGENING_REGEL,
    afregeling=False,   # basecase zonder afregeling, onafhankelijk van de schakelaar in de invoerwerkmap
)
print(f"\n{len(uitvoer.profielen)} profielen, {uitvoer.profielen['area_m2'].sum():,.0f} m2 doorgerekend")
print("Balans land sluit:      ", uitvoer.balans_sluit())
print("Balans open water sluit:", uitvoer.balans_openwater_sluit())
print("Niet doorgerekend (uitgesloten, m2):")
print(uitvoer.uitgesloten.groupby("landgebruik")["oppervlak_m2"].sum().round(0).to_string())

#%% Cel 3 - Kerncijfers (miljoen m3): hele jaar en zomerhalfjaar (dekade 10-27)
def kerncijfers(u, d0=1, d1=36):
    sel = lambda df: df[(df["dekade"] >= d0) & (df["dekade"] <= d1)]
    tl = sel(u.tijd_lang)
    doorspoeling = sum(p.results["doorspoeling"].loc[d0:d1].sum() * p.area_m2 / 1000 for p in u.profielobjecten.values())
    ow = sel(u.openwater) if u.openwater is not None else None
    extern = ow["extern_m3"].sum() if ow is not None else 0.0
    afvoer_regio = ow["afvoer_m3"].sum() if ow is not None else tl["water_afgevoerd_m3"].sum()
    k = {
        "neerslag land": tl["neerslag_m3"].sum(),
        "ETa land": tl["eta_m3"].sum(),
        "afvoer land (naar open water)": tl["water_afgevoerd_m3"].sum(),
        "beregening uit oppervlaktewater": tl["aanvoer_opp_m3"].sum(),
        "beregening uit grondwater": tl["aanvoer_gw_m3"].sum(),
        "peilaanvulling (uit oppervlaktewater)": tl["aanvoer_peil_m3"].sum(),
        "doorspoeling": doorspoeling,
        "inlaat/tekort extern (open water)": extern,
        "afvoer regio": afvoer_regio,
    }
    k["water van buiten (aanvoer GW + doorspoeling + extern)"] = tl["aanvoer_gw_m3"].sum() + doorspoeling + extern
    return pd.Series(k) / 1e6

kern = pd.DataFrame({"jaar": kerncijfers(uitvoer), "zomer (dek. 10-27)": kerncijfers(uitvoer, 10, 27)}).round(2)
print(kern.to_string())

#%% Cel 4 - Uitvoer wegschrijven + keuzes vastleggen
schrijf_uitvoer_excel(uitvoer, UITVOER_EXCEL)
schrijf_volledige_uitvoer(uitvoer, UITVOER_VOLLEDIG)
with open(KEUZES_TXT, "w", encoding="utf-8") as f:
    f.write(f"Run: {datetime.datetime.now():%Y-%m-%d %H:%M}\n")
    for naam in ("EXCEL", "LANDGEBRUIK_PAD", "LANDGEBRUIK_SCENARIO", "REGIO", "SCEN_NEERSLAG", "SCEN_POTVERDAMPING",
                 "SCEN_KWEL", "SCEN_WEGZIJGING", "BEREGENING_REGEL", "SCHRIKKELJAAR"):
        f.write(f"{naam} = {globals()[naam]}\n")
    f.write("Blad Algemeen:\n" + alg.to_string() + "\n")
    f.write("\nKerncijfers (mln m3):\n" + kern.to_string() + "\n")
print("Geschreven:", [os.path.abspath(p) for p in (UITVOER_EXCEL, UITVOER_VOLLEDIG, KEUZES_TXT)])
