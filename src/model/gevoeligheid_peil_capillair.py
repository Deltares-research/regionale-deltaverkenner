# -*- coding: utf-8 -*-
"""
Gevoeligheidsanalyse peilbeheer x capillaire opstijging  ->  zelfstandige Excel-werkmap.

Cases:   streefpeil_fractie (voor alle '+ peil'-beheervormen tegelijk)  x  factor op max_capillaire_opstijging
         uit blad Bodem (1,0 = zoals ingevoerd), plus referentiecases met de eigen streefpeil_fractie's uit blad Beheer.
Uitvoer: hoeveel water van buiten de regio komt (extern/inlaat open water, aanvoer GW, doorspoeling) en de
         actuele verdamping, voor het volledige jaar en het zomerhalfjaar (apr-sep = dekaden 10-27).

De Excel-invoer wordt NIET aangepast: de factor en de streefpeil_fractie gaan als argument naar draai_regio
(cap_factor, streefpeil_fractie_override). Elke case in de werkmap is hiermee na te bouwen (zie blad Reproduceren).
De Staring-koppeling (cap_koppeling_zone2) moet uit staan; het script weigert anders te rekenen.

Gebruik (Spyder):  pas de instellingen hieronder aan en run het bestand.
"""
import hashlib
import platform
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

import regiomodel
from regiomodel import draai_regio, dagen_per_dekade

# ----------------------------------------------------------------------------- instellingen
_DATA = Path(__file__).resolve().parents[2] / "data"
EXCEL_PAD = str(_DATA / "3-input" / "scenario_invoer_template.xlsx")              # invoerwerkmap (blad Bodem, Beheer, Algemeen, ...)
LANDGEBRUIK_PAD = str(_DATA / "3-input" / "LandgebruiksOppervlaktes_peil.xlsx")   # blad Landgebruik (baseline, alle regio's)
LANDGEBRUIK_BLAD = "Landgebruik"
LANDGEBRUIK_SCENARIO = "baseline"
REGIO = "Deelregio17"
SCEN_NEERSLAG = SCEN_POTVERDAMPING = SCEN_KWEL = SCEN_WEGZIJGING = "Deelregio17"
EENHEID_NEERSLAG = EENHEID_POTVERDAMPING = "mm/dag"
EENHEID_KWEL = EENHEID_WEGZIJGING = "mm/dekade"
SCHRIKKELJAAR = False
FRACTIES = [0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0]
CAP_FACTOREN = [1.0, 1.2, 1.5]
ZOMER_START_DEKADE, ZOMER_EIND_DEKADE = 10, 27             # apr t/m sep (dekade 1 = 1e dekade januari)
UITVOER_PAD = str(_DATA / "4-output" / "runs" / f"gevoeligheid_peil_capillair_{REGIO}.xlsx")
# -----------------------------------------------------------------------------

FONT = "Arial"
KOP = PatternFill("solid", start_color="DDEBF7")
BLAUW = Font(name=FONT, color="0000FF")
MAANDEN = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]

# kolommen van blad Dekade_uitvoer (m3 per dekade): (sleutel, kopnaam)
DEKADE_KOLOMMEN = [
    ("neerslag_land", "Neerslag land"), ("eta_land", "ETa land"), ("epot_gewas", "Epot x Kc land (potentieel)"),
    ("tekort_vocht", "Tekort vocht (vraag niet gedekt)"), ("aanvoer_opp", "Aanvoer opp (beregening)"),
    ("aanvoer_peil", "Peilaanvulling land (zone 2)"), ("aanvoer_gw", "Aanvoer GW (beregening)"), ("doorspoeling", "Doorspoeling"),
    ("afvoer_land", "Afvoer uit land"), ("ow_neerslag", "Open water: neerslag"), ("ow_kwel", "Open water: kwel"),
    ("ow_instroom_land", "Open water: instroom uit land"), ("ow_verdamping", "Open water: verdamping"),
    ("ow_wegzijging", "Open water: wegzijging"), ("ow_onttrekking", "Open water: onttrekking voor land"),
    ("ow_extern", "Open water: extern (inlaat/tekort)"), ("afvoer_regio", "Afvoer regio"),
]


# ============================================================================= rekenen
def bestandsinfo(pad):
    p = Path(pad)
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    return p.name, h[:16], datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


def lees_invoer():
    t = {s: pd.read_excel(EXCEL_PAD, sheet_name=s) for s in ("Bodem", "Beheer", "Algemeen", "Gewas")}
    alg = t["Algemeen"].set_index("parameter")["waarde"]
    if float(alg.get("cap_koppeling_zone2", 0) or 0) == 1:
        raise RuntimeError("cap_koppeling_zone2 staat op 1 in blad Algemeen. Deze analyse hoort bij de vaste "
                           "capillaire opstijging: zet de schakelaar op 0 of verwijder de rij.")
    return t


def case_lijst():
    cases = []
    n = 0
    for factor in CAP_FACTOREN:
        for f in FRACTIES:
            n += 1
            cases.append(dict(case=f"G{n:02d}", groep="raster", fractie=f, factor=factor))
    for i, factor in enumerate(CAP_FACTOREN, 1):
        cases.append(dict(case=f"R{i}", groep="referentie (eigen Beheer-waarden)", fractie=None, factor=factor))
    return cases


def draai_case(case, lg):
    u = draai_regio(EXCEL_PAD, LANDGEBRUIK_SCENARIO, REGIO, SCEN_NEERSLAG, SCEN_POTVERDAMPING, SCEN_KWEL,
                    SCEN_WEGZIJGING, EENHEID_NEERSLAG, EENHEID_POTVERDAMPING, EENHEID_KWEL, EENHEID_WEGZIJGING,
                    SCHRIKKELJAAR, landgebruik_df=lg, cap_factor=case["factor"],
                    streefpeil_fractie_override=case["fractie"],
                    afregeling=False)   # de cases varieren dezelfde parameters als de afregeling; met afregeling aan zou
                                        # cap_factor 1,0 (= "niet opgegeven") stil door de afgeregelde factor worden vervangen
    idx = pd.RangeIndex(1, 37, name="dekade")
    tl = u.tijd_lang.groupby("dekade").sum(numeric_only=True).reindex(idx, fill_value=0.0)
    epot = sum(o.results["epot_potentieel"].values * o.area_m2 / 1000.0 for o in u.profielobjecten.values())
    spoel = sum(o.results["doorspoeling"].values * o.area_m2 / 1000.0 for o in u.profielobjecten.values())
    ow = (u.openwater.groupby("dekade").sum(numeric_only=True).reindex(idx, fill_value=0.0)
          if u.openwater is not None else pd.DataFrame(0.0, index=idx, columns=["neerslag_m3"]))
    g = lambda c: ow[c].to_numpy(float) if c in ow else np.zeros(36)
    uit = pd.DataFrame({
        "neerslag_land": tl["neerslag_m3"].to_numpy(), "eta_land": tl["eta_m3"].to_numpy(), "epot_gewas": epot,
        "tekort_vocht": tl["tekort_vocht_m3"].to_numpy(), "aanvoer_opp": tl["aanvoer_opp_m3"].to_numpy(),
        "aanvoer_peil": tl["aanvoer_peil_m3"].to_numpy(), "aanvoer_gw": tl["aanvoer_gw_m3"].to_numpy(),
        "doorspoeling": spoel, "afvoer_land": tl["water_afgevoerd_m3"].to_numpy(),
        "ow_neerslag": g("neerslag_m3"), "ow_kwel": g("kwel_m3"), "ow_instroom_land": g("instroom_land_m3"),
        "ow_verdamping": g("verdamping_m3"), "ow_wegzijging": g("wegzijging_m3"),
        "ow_onttrekking": g("onttrekking_land_m3"), "ow_extern": g("extern_m3"),
        "afvoer_regio": u.afvoer_regio_per_dekade().reindex(idx, fill_value=0.0).to_numpy(),
    }, index=idx)
    controle = dict(balans_land=bool(u.balans_sluit()), balans_ow=bool(u.balans_openwater_sluit()),
                    max_residu_ow=float(u.openwater["balans_residu_m3"].abs().max()) if u.openwater is not None else 0.0)
    return uit, controle, u


# ============================================================================= werkmap
def kop(ws, rij, waarden, kol=1):
    for j, w in enumerate(waarden):
        c = ws.cell(rij, kol + j, w)
        c.font = Font(name=FONT, bold=True)
        c.fill = KOP
        c.alignment = Alignment(wrap_text=True, vertical="center")


def zet(ws, rij, kol, waarde, vet=False, kleur=None, fmt=None, wrap=False):
    c = ws.cell(rij, kol, waarde)
    c.font = Font(name=FONT, bold=vet, color=kleur)
    if fmt:
        c.number_format = fmt
    if wrap:
        c.alignment = Alignment(wrap_text=True, vertical="top")
    return c


def bouw_werkmap(cases, data, controles, invoer, runinfo):
    wb = Workbook()
    wl = wb.active
    wl.title = "Lees mij"
    wp = wb.create_sheet("Parameters")
    wc = wb.create_sheet("Cases")
    wy = wb.create_sheet("Resultaten_jaar")
    wz = wb.create_sheet("Resultaten_zomer")
    wm = wb.create_sheet("Matrices")
    wg = wb.create_sheet("Grafieken")
    wd = wb.create_sheet("Dekade_uitvoer")
    wk = wb.create_sheet("Controle")
    wr = wb.create_sheet("Reproduceren")
    n_c = len(cases)

    # ---------------------------------------------------------------- Parameters
    r = 1
    zet(wp, r, 1, f"Parameters en bronbestanden van deze analyse ({REGIO})", vet=True); r += 2
    zet(wp, r, 1, "A. Zomerhalfjaar (aanpasbaar, blauw)", vet=True); r += 1
    kop(wp, r, ["onderdeel", "waarde", "toelichting"]); r += 1
    r_zs = r
    zet(wp, r, 1, "eerste dekade zomerhalfjaar"); zet(wp, r, 2, ZOMER_START_DEKADE, kleur="0000FF")
    zet(wp, r, 3, "dekade 10 = eerste dekade van april (zie tabel hieronder)"); r += 1
    r_ze = r
    zet(wp, r, 1, "laatste dekade zomerhalfjaar"); zet(wp, r, 2, ZOMER_EIND_DEKADE, kleur="0000FF")
    zet(wp, r, 3, "dekade 27 = laatste dekade van september"); r += 1
    zet(wp, r, 1, "maand -> dekaden"); r += 1
    for m in range(12):
        zet(wp, r, 1, MAANDEN[m]); zet(wp, r, 2, f"dekade {3*m+1} t/m {3*m+3}"); r += 1
    ZS, ZE = f"Parameters!$B${r_zs}", f"Parameters!$B${r_ze}"
    r += 1

    zet(wp, r, 1, "B. Bestanden en versies", vet=True); r += 1
    kop(wp, r, ["bestand", "sha256 (eerste 16 tekens)", "laatst gewijzigd", "rol"]); r += 1
    for rol, pad in (("invoerwerkmap", EXCEL_PAD), ("landgebruikstabel", LANDGEBRUIK_PAD),
                     ("regiomodel.py", regiomodel.__file__), ("bodemprofielen.py", Path(regiomodel.__file__).with_name("bodemprofielen.py")),
                     ("openwater.py", Path(regiomodel.__file__).with_name("openwater.py"))):
        nm, h, mt = bestandsinfo(pad)
        zet(wp, r, 1, nm); zet(wp, r, 2, h); zet(wp, r, 3, mt); zet(wp, r, 4, rol); r += 1
    zet(wp, r, 1, "python / pandas / numpy"); zet(wp, r, 2, f"{platform.python_version()} / {pd.__version__} / {np.__version__}"); r += 1
    zet(wp, r, 1, "gemaakt op"); zet(wp, r, 2, datetime.now().strftime("%Y-%m-%d %H:%M")); r += 2

    zet(wp, r, 1, "C. Argumenten van draai_regio (voor alle cases gelijk)", vet=True); r += 1
    kop(wp, r, ["argument", "waarde"]); r += 1
    for k, v in (("landgebruik_scenario", LANDGEBRUIK_SCENARIO), ("regio", REGIO), ("scen_neerslag", SCEN_NEERSLAG),
                 ("scen_potverdamping", SCEN_POTVERDAMPING), ("scen_kwel", SCEN_KWEL), ("scen_wegzijging", SCEN_WEGZIJGING),
                 ("eenheid_neerslag", EENHEID_NEERSLAG), ("eenheid_potverdamping", EENHEID_POTVERDAMPING),
                 ("eenheid_kwel", EENHEID_KWEL), ("eenheid_wegzijging", EENHEID_WEGZIJGING), ("schrikkeljaar", SCHRIKKELJAAR), ("afregeling", False),
                 ("landgebruik_df", f"blad {LANDGEBRUIK_BLAD} uit {Path(LANDGEBRUIK_PAD).name}")):
        zet(wp, r, 1, k); zet(wp, r, 2, str(v)); r += 1
    r += 1

    zet(wp, r, 1, "D. Blad Bodem (max. capillaire opstijging = vaste bovengrens, mm per dekade; Staring-koppeling uit)", vet=True); r += 1
    bodem = invoer["Bodem"]
    kop(wp, r, ["bodemtype", "beschikbaar vocht (mm/m)", "smax2 (mm)", "max cap. opstijging (mm/dekade)"]); r += 1
    bodem_rij = {}
    for _, b in bodem.iterrows():
        bodem_rij[b["bodemtype"]] = r
        zet(wp, r, 1, b["bodemtype"]); zet(wp, r, 2, float(b["beschikbaar_vocht_mm_per_m"]))
        zet(wp, r, 3, float(b["smax2_mm"])); zet(wp, r, 4, float(b["max_capillaire_opstijging_mm_dekade"])); r += 1
    r += 1

    zet(wp, r, 1, "E. Blad Beheer (streefpeil_fractie zoals in de invoerwerkmap; in de rastercases vervangen door de rasterwaarde)", vet=True); r += 1
    kop(wp, r, ["beheer", "streefpeil_fractie", "chloride peilwater (mg/l)", "chloride beregeningswater (mg/l)", "doorspoeling_cap (mm/dekade)"]); r += 1
    for _, b in invoer["Beheer"].iterrows():
        zet(wp, r, 1, b["beheer"])
        for j, k in enumerate(("streefpeil_fractie", "chloride_peilwater_mg_per_l", "chloride_beregeningswater_mg_per_l",
                               "doorspoeling_cap_mm_dekade")):
            zet(wp, r, 2 + j, b[k] if not isinstance(b[k], (np.floating, np.integer)) else float(b[k]))
        r += 1
    r += 1

    zet(wp, r, 1, "F. Blad Algemeen", vet=True); r += 1
    kop(wp, r, ["parameter", "waarde", "eenheid", "betekenis"]); r += 1
    for _, a in invoer["Algemeen"].iterrows():
        zet(wp, r, 1, a["parameter"]); zet(wp, r, 2, a["waarde"] if not isinstance(a["waarde"], np.generic) else float(a["waarde"]))
        zet(wp, r, 3, "" if pd.isna(a.get("eenheid")) else a["eenheid"]); zet(wp, r, 4, "" if pd.isna(a.get("betekenis")) else a["betekenis"]); r += 1
    zet(wp, r, 1, "Let op: cap_koppeling_zone2 moet 0 zijn. cap_exponent en zone2_dikte_m gelden alleen bij de Staring-koppeling; "
                  "cap_plafond_mm_dekade en cap_h1_m worden bij schakelaar 0 niet gebruikt.", wrap=False); r += 2

    zet(wp, r, 1, "G. Oppervlakken in de regio (km2) per beheervorm en bodemtype (uit de landgebruikstabel)", vet=True); r += 1
    return wb, wp, wc, wy, wz, wm, wg, wd, wk, wr, dict(r=r, ZS=ZS, ZE=ZE, bodem_rij=bodem_rij, n_c=n_c)


def vul_oppervlak(wp, r, lg):
    sel = lg[(lg["scenario"] == LANDGEBRUIK_SCENARIO) & (lg["regio"] == REGIO)]
    pv = sel.pivot_table(index="beheer", columns="bodemtype", values="oppervlak_m2", aggfunc="sum", fill_value=0.0) / 1e6
    kop(wp, r, ["beheer"] + list(pv.columns) + ["totaal"]); r += 1
    for b, rij in pv.iterrows():
        zet(wp, r, 1, b)
        for j, v in enumerate(rij):
            zet(wp, r, 2 + j, round(float(v), 3), fmt="#,##0.0")
        zet(wp, r, 2 + len(rij), round(float(rij.sum()), 3), fmt="#,##0.0"); r += 1
    zet(wp, r, 1, "Open water en uitgesloten landgebruik (verhard, glas) staan in de tabel als aparte landgebruiken; open water volgt uit blad Gewas (rekenwijze 'open water').")
    r += 1
    ow = sel[sel["landgebruik"] == "Open water"].groupby("beheer")["oppervlak_m2"].sum() / 1e6
    zet(wp, r, 1, "Open water (km2) per beheervorm:", vet=True); r += 1
    for b, v in ow.items():
        if v > 0:
            zet(wp, r, 1, b); zet(wp, r, 2, round(float(v), 3), fmt="#,##0.0"); r += 1
    return r + 1


def main():
    invoer = lees_invoer()
    lg = pd.read_excel(LANDGEBRUIK_PAD, sheet_name=LANDGEBRUIK_BLAD)
    cases = case_lijst()
    n_c = len(cases)
    data, controles = {}, {}
    for c in cases:
        data[c["case"]], controles[c["case"]], u = draai_case(c, lg)
        if not (controles[c["case"]]["balans_land"] and controles[c["case"]]["balans_ow"]):
            raise RuntimeError(f"Balans sluit niet in case {c['case']}")
    # klimaattotalen van de gebruikte reeksen (uit de laatste run; gelijk voor alle cases)
    tr = u.tijdreeksen
    wb, wp, wc, wy, wz, wm, wg, wd, wk, wr, ctx = bouw_werkmap(cases, data, controles, invoer, None)
    wl = wb["Lees mij"]
    r = vul_oppervlak(wp, ctx["r"], lg)
    ZS, ZE, bodem_rij = ctx["ZS"], ctx["ZE"], ctx["bodem_rij"]

    zet(wp, r, 1, "H. Gebruikte tijdreeksen (mm, regio-gemiddelde)", vet=True); r += 1
    kop(wp, r, ["reeks", "jaar (mm)", "zomerhalfjaar apr-sep (mm)", "winterhalfjaar (mm)"]); r += 1
    zm = slice(ZOMER_START_DEKADE - 1, ZOMER_EIND_DEKADE)
    for naam, ser in (("neerslag", tr["neerslag_mm"]), ("potentiele verdamping (Makkink, meteo)", tr["epot_meteo_mm"]),
                      ("kwel", tr["kwel_mm"]), ("wegzijging", tr["wegzijging_mm"])):
        v = ser.to_numpy(float)
        zet(wp, r, 1, naam); zet(wp, r, 2, round(float(v.sum()), 1)); zet(wp, r, 3, round(float(v[zm].sum()), 1))
        zet(wp, r, 4, round(float(v.sum() - v[zm].sum()), 1)); r += 1
    wp.column_dimensions["A"].width = 52
    for col in "BCDE":
        wp.column_dimensions[col].width = 26

    # ---------------------------------------------------------------- Dekade_uitvoer
    kop(wd, 1, ["case", "dekade", "periode"] + [k for _, k in DEKADE_KOLOMMEN])
    rij = 2
    for c in cases:
        d = data[c["case"]]
        for dek in range(1, 37):
            zet(wd, rij, 1, c["case"]); zet(wd, rij, 2, dek)
            zet(wd, rij, 3, f'=IF(AND(B{rij}>={ZS},B{rij}<={ZE}),"zomer","winter")')
            for j, (k, _) in enumerate(DEKADE_KOLOMMEN):
                zet(wd, rij, 4 + j, round(float(d[k].iloc[dek - 1]), 3), fmt="#,##0")
            rij += 1
    laatste = rij - 1
    wd.freeze_panes = "D2"
    wd.column_dimensions["A"].width = 8
    for j in range(len(DEKADE_KOLOMMEN)):
        wd.column_dimensions[L(4 + j)].width = 18
    wd.row_dimensions[1].height = 45
    DK = {k: L(4 + j) for j, (k, _) in enumerate(DEKADE_KOLOMMEN)}
    rng = lambda col: f"Dekade_uitvoer!${col}$2:${col}${laatste}"
    CASE_RNG, PER_RNG = rng("A"), rng("C")

    # ---------------------------------------------------------------- Cases
    kop(wc, 1, ["case", "groep", "streefpeil_fractie (alle '+ peil')", "factor op max. cap. opstijging"]
        + [f"max cap. {b} (mm/dekade)" for b in bodem_rij] + ["python-argumenten (naast de vaste argumenten, zie Parameters C)"])
    for i, c in enumerate(cases):
        rr = 2 + i
        zet(wc, rr, 1, c["case"]); zet(wc, rr, 2, c["groep"])
        if c["fractie"] is None:
            zet(wc, rr, 3, "uit blad Beheer (0,6 / 0,8 / 0,8)")
        else:
            zet(wc, rr, 3, c["fractie"], kleur="0000FF")
        zet(wc, rr, 4, c["factor"], kleur="0000FF")
        for j, b in enumerate(bodem_rij):
            zet(wc, rr, 5 + j, f"=Parameters!$D${bodem_rij[b]}*$D{rr}", fmt="0.0")
        arg = f"cap_factor={c['factor']}, streefpeil_fractie_override={c['fractie']}"
        zet(wc, rr, 5 + len(bodem_rij), arg)
    wc.column_dimensions["A"].width = 8; wc.column_dimensions["B"].width = 32; wc.column_dimensions["C"].width = 30
    wc.column_dimensions["D"].width = 20
    for j in range(len(bodem_rij) + 1):
        wc.column_dimensions[L(5 + j)].width = 22
    wc.column_dimensions[L(5 + len(bodem_rij))].width = 70
    wc.row_dimensions[1].height = 45
    wc.freeze_panes = "A2"

    # ---------------------------------------------------------------- Resultaten
    kolommen = [  # (kop, formule-sjabloon met {s} = SUMIFS-fragment per dekade-kolom; /1e6)
        ("Extern open water (inlaat/tekort)", "{ow_extern}"), ("Aanvoer GW (beregening)", "{aanvoer_gw}"),
        ("Doorspoeling", "{doorspoeling}"), ("TOTAAL van buiten de regio", "SUM"),
        ("Peilaanvulling land, zone 2 (uit oppervlaktewater)", "{aanvoer_peil}"), ("Aanvoer opp (beregening)", "{aanvoer_opp}"),
        ("ETa land", "{eta_land}"), ("Verdamping open water", "{ow_verdamping}"), ("Actuele verdamping totaal", "SUM2"),
        ("Epot x Kc land (potentieel)", "{epot_gewas}"), ("ETa / potentieel land (%)", "RATIO"),
        ("Tekort vocht land", "{tekort_vocht}"), ("Afvoer uit land", "{afvoer_land}"), ("Afvoer regio", "{afvoer_regio}"),
    ]

    def resultaten(ws, titel, zomer):
        zet(ws, 1, 1, titel, vet=True)
        kop(ws, 3, ["case", "groep", "streefpeil_fractie", "factor cap."] + [k for k, _ in kolommen])
        ws.row_dimensions[3].height = 60
        for i, c in enumerate(cases):
            rr = 4 + i
            zet(ws, rr, 1, f"=Cases!A{2+i}"); zet(ws, rr, 2, f"=Cases!B{2+i}")
            zet(ws, rr, 3, f"=Cases!C{2+i}", fmt="0.00"); zet(ws, rr, 4, f"=Cases!D{2+i}", fmt="0.0")
            for j, (kopnaam, sj) in enumerate(kolommen):
                col = 5 + j
                if sj.startswith("{"):
                    k = sj.strip("{}")
                    crit = f'{CASE_RNG},$A{rr}' + (f',{PER_RNG},"zomer"' if zomer else "")
                    f = f"=SUMIFS({rng(DK[k])},{crit})/1000000"
                elif sj == "SUM":
                    f = f"={L(5)}{rr}+{L(6)}{rr}+{L(7)}{rr}"
                elif sj == "SUM2":
                    f = f"={L(11)}{rr}+{L(12)}{rr}"
                else:
                    f = f"=IF({L(14)}{rr}=0,0,{L(11)}{rr}/{L(14)}{rr}*100)"
                zet(ws, rr, col, f, fmt="0.0" if sj != "RATIO" else "0.0",
                    vet=(sj in ("SUM", "SUM2", "RATIO")))
        ws.freeze_panes = "E4"
        ws.column_dimensions["A"].width = 8; ws.column_dimensions["B"].width = 32
        ws.column_dimensions["C"].width = 28; ws.column_dimensions["D"].width = 12
        for j in range(len(kolommen)):
            ws.column_dimensions[L(5 + j)].width = 17
        zet(ws, 4 + n_c + 1, 1, "Alle waarden in mln m3 (behalve de verhouding in %). Formules sommeren blad Dekade_uitvoer.")
    resultaten(wy, f"Resultaten volledig jaar ({REGIO}), mln m3", False)
    resultaten(wz, f"Resultaten zomerhalfjaar ({REGIO}), mln m3 (dekaden volgens Parameters A)", True)
    COL = {k: L(5 + j) for j, (k, _) in enumerate(kolommen)}
    ex_tot, ex_ow, eta_l, eta_t, ratio, eta_ep = (COL["TOTAAL van buiten de regio"], COL["Extern open water (inlaat/tekort)"],
                                                  COL["ETa land"], COL["Actuele verdamping totaal"],
                                                  COL["ETa / potentieel land (%)"], COL["Epot x Kc land (potentieel)"])

    # ---------------------------------------------------------------- Matrices
    r0 = 1
    zet(wm, r0, 1, "Matrices: kolommen = streefpeil_fractie (alle '+ peil'-beheervormen), rijen = factor op max. capillaire opstijging", vet=True)
    zet(wm, r0 + 1, 1, "Waarden in mln m3 per periode (ratio in %). Formules halen de waarden uit Resultaten_jaar en Resultaten_zomer.")
    blokken = [("A. Totaal water van buiten de regio (extern + aanvoer GW + doorspoeling)", ex_tot, "0.0", False),
               ("B. Extern open water (inlaat / tekort)", ex_ow, "0.0", False),
               ("C. Actuele verdamping land (ETa)", eta_l, "0.0", False),
               ("D. ETa land als % van potentieel (Epot x Kc)", ratio, "0.0", False),
               ("E. ETa land: verschil met factor 1,0 bij dezelfde fractie", eta_l, "0.0", True)]
    rr = 4
    blok_pos = {}
    for titel, col, fmt, delta in blokken:
        zet(wm, rr, 1, titel, vet=True)
        for pj, (per, ws_res) in enumerate((("volledig jaar", "Resultaten_jaar"), ("zomerhalfjaar", "Resultaten_zomer"))):
            c0 = 1 + pj * (len(FRACTIES) + 3)
            zet(wm, rr + 1, c0, per, vet=True)
            kop(wm, rr + 2, ["factor \\ fractie"] + FRACTIES, kol=c0)
            for k, fct in enumerate(CAP_FACTOREN):
                zet(wm, rr + 3 + k, c0, fct, vet=True, fmt="0.0")
                for j, f in enumerate(FRACTIES):
                    kolL = L(c0 + 1 + j)
                    base = (f"SUMIFS({ws_res}!${col}$4:${col}${3+n_c},{ws_res}!$C$4:$C${3+n_c},{kolL}${rr+2},"
                            f"{ws_res}!$D$4:$D${3+n_c},$" + L(c0) + f"{rr+3+k})")
                    if delta:
                        ref = (f"SUMIFS({ws_res}!${col}$4:${col}${3+n_c},{ws_res}!$C$4:$C${3+n_c},{kolL}${rr+2},"
                               f"{ws_res}!$D$4:$D${3+n_c},$" + L(c0) + f"${rr+3})")
                        f_ = f"={base}-{ref}"
                    else:
                        f_ = f"={base}"
                    zet(wm, rr + 3 + k, c0 + 1 + j, f_, fmt=fmt)
            blok_pos[(titel[:1], pj)] = (rr + 2, c0)
        rr += 3 + len(CAP_FACTOREN) + 2
    zet(wm, rr, 1, "Referentiecases (eigen waarden uit blad Beheer: 0,6 niet beheerd + peil, 0,8 beregend_opp + peil, 0,8 beregend_gw + peil) staan in Resultaten_jaar en Resultaten_zomer (R1-R3).")
    wm.column_dimensions["A"].width = 18
    for j in range(2, 2 * (len(FRACTIES) + 3) + 2):
        wm.column_dimensions[L(j)].width = 9.5

    # ---------------------------------------------------------------- Grafieken
    zet(wg, 1, 1, "Grafieken (zomerhalfjaar): lijnen = factor op max. capillaire opstijging, x = streefpeil_fractie", vet=True)

    def grafiek(titel, letter, ytitel, anchor):
        hdr_row, c0 = blok_pos[(letter, 1)]
        ch = LineChart(); ch.title = titel; ch.y_axis.title = ytitel; ch.x_axis.title = "streefpeil_fractie"
        ch.height, ch.width = 8.5, 16
        for k in range(len(CAP_FACTOREN)):
            ref = Reference(wm, min_col=c0, max_col=c0 + len(FRACTIES), min_row=hdr_row + 1 + k)
            ch.add_data(ref, from_rows=True, titles_from_data=True)
        ch.set_categories(Reference(wm, min_col=c0 + 1, max_col=c0 + len(FRACTIES), min_row=hdr_row))
        for serie in ch.series:
            serie.smooth = False
        ch.x_axis.delete = False; ch.y_axis.delete = False
        wg.add_chart(ch, anchor)
    grafiek("Water van buiten de regio, zomerhalfjaar (mln m3)", "A", "mln m3", "A3")
    grafiek("Actuele verdamping land (ETa), zomerhalfjaar (mln m3)", "C", "mln m3", "A22")
    grafiek("ETa land als % van potentieel, zomerhalfjaar", "D", "%", "A41")

    # ---------------------------------------------------------------- Controle
    kop(wk, 1, ["case", "python: totaal van buiten (jaar)", "werkmap", "verschil", "python: ETa land (jaar)", "werkmap", "verschil",
                "python: ETa land (zomer)", "werkmap", "verschil", "balans land sluit", "balans open water sluit", "max residu open water (m3)"])
    wk.row_dimensions[1].height = 45
    zm_idx = np.arange(ZOMER_START_DEKADE - 1, ZOMER_EIND_DEKADE)
    for i, c in enumerate(cases):
        d = data[c["case"]]; rr = 2 + i
        tot_py = (d["ow_extern"].sum() + d["aanvoer_gw"].sum() + d["doorspoeling"].sum()) / 1e6
        eta_py = d["eta_land"].sum() / 1e6
        etaz_py = d["eta_land"].to_numpy()[zm_idx].sum() / 1e6
        zet(wk, rr, 1, c["case"])
        zet(wk, rr, 2, round(float(tot_py), 4), fmt="0.000"); zet(wk, rr, 3, f"=Resultaten_jaar!{ex_tot}{4+i}", fmt="0.000")
        zet(wk, rr, 4, f"=ROUND(C{rr}-B{rr},3)", fmt="0.000")
        zet(wk, rr, 5, round(float(eta_py), 4), fmt="0.000"); zet(wk, rr, 6, f"=Resultaten_jaar!{eta_l}{4+i}", fmt="0.000")
        zet(wk, rr, 7, f"=ROUND(F{rr}-E{rr},3)", fmt="0.000")
        zet(wk, rr, 8, round(float(etaz_py), 4), fmt="0.000"); zet(wk, rr, 9, f"=Resultaten_zomer!{eta_l}{4+i}", fmt="0.000")
        zet(wk, rr, 10, f"=ROUND(I{rr}-H{rr},3)", fmt="0.000")
        zet(wk, rr, 11, "ja" if controles[c["case"]]["balans_land"] else "NEE")
        zet(wk, rr, 12, "ja" if controles[c["case"]]["balans_ow"] else "NEE")
        zet(wk, rr, 13, controles[c["case"]]["max_residu_ow"], fmt="0.000000")
    rr = 2 + n_c + 1
    zet(wk, rr, 1, "Alle verschillen 0 en alle balansen ja?", vet=True)
    zet(wk, rr, 4, f'=IF(AND(SUMPRODUCT(ABS(D2:D{1+n_c}))=0,SUMPRODUCT(ABS(G2:G{1+n_c}))=0,SUMPRODUCT(ABS(J2:J{1+n_c}))=0,'
                   f'COUNTIF(K2:L{1+n_c},"NEE")=0),"OK","CONTROLEER")', vet=True)
    zet(wk, rr + 1, 1, "De kolommen 'python' zijn vaste waarden uit de run; de kolommen 'werkmap' zijn formules op blad Dekade_uitvoer.")
    for j in range(1, 14):
        wk.column_dimensions[L(j)].width = 20

    # ---------------------------------------------------------------- Reproduceren
    regels = [
        "Elke case is na te bouwen met draai_regio (regiomodel.py). De Excel-invoer hoeft niet te worden aangepast.",
        "",
        "Vaste argumenten: zie blad Parameters, onderdeel C. Per case komen er twee argumenten bij (blad Cases):",
        "   cap_factor                   factor op max_capillaire_opstijging_mm_dekade van alle bodemtypen (blad Bodem)",
        "   streefpeil_fractie_override  vervangt streefpeil_fractie van alle '+ peil'-beheervormen (None = waarden uit blad Beheer)",
        "",
        "Voorbeeld (case G05: fractie 0,8, factor 1,0):",
        "",
        "   import pandas as pd",
        "   from regiomodel import draai_regio",
        f"   lg = pd.read_excel('{Path(LANDGEBRUIK_PAD).name}', sheet_name='{LANDGEBRUIK_BLAD}')",
        f"   u = draai_regio('{Path(EXCEL_PAD).name}', '{LANDGEBRUIK_SCENARIO}', '{REGIO}', '{SCEN_NEERSLAG}', '{SCEN_POTVERDAMPING}',",
        f"                   '{SCEN_KWEL}', '{SCEN_WEGZIJGING}', landgebruik_df=lg,",
        "                   cap_factor=1.0, streefpeil_fractie_override=0.8, afregeling=False)",
        "   t = u.tijd_lang                       # per profiel per dekade, m3",
        "   print(t['eta_m3'].sum() / 1e6)        # ETa land, mln m3 per jaar",
        "   print(u.openwater['extern_m3'].sum() / 1e6)   # extern open water, mln m3 per jaar",
        "",
        "Hele werkmap opnieuw maken: zet de paden bovenaan in gevoeligheid_peil_capillair.py goed en run het bestand.",
        "Dezelfde uitkomst verwacht je alleen met dezelfde bestanden en code: vergelijk de sha256-waarden in Parameters, onderdeel B.",
        "Het script weigert te rekenen als cap_koppeling_zone2 op 1 staat in blad Algemeen.",
        "",
        "Hoe de werkmap rekent: blad Dekade_uitvoer bevat per case en dekade de waarden in m3 uit de run; de bladen Resultaten_* en Matrices zijn formules daarop.",
    ]
    for i, t in enumerate(regels, 1):
        zet(wr, i, 1, t)
    wr.column_dimensions["A"].width = 140

    # ---------------------------------------------------------------- Lees mij
    tekst = [
        ("Gevoeligheid peilbeheer x capillaire opstijging", True),
        (f"Regio {REGIO}, landgebruikscenario {LANDGEBRUIK_SCENARIO}, meteo/kwel/wegzijging-scenario '{SCEN_NEERSLAG}'. Gemaakt op {datetime.now().strftime('%Y-%m-%d')}.", False),
        ("", False),
        ("Vraag", True),
        ("Hoeveel water moet van buiten de regio komen en wat is het effect op de actuele verdamping, als de streefpeil_fractie en de maximale capillaire opstijging variëren?", False),
        ("", False),
        ("Cases", True),
        (f"Raster: streefpeil_fractie {', '.join(str(f).replace('.', ',') for f in FRACTIES)} (voor alle '+ peil'-beheervormen tegelijk) x factor op max_capillaire_opstijging "
         f"{', '.join(str(f).replace('.', ',') for f in CAP_FACTOREN)} (1,0 = waarden uit blad Bodem: zand/leem/moer/veen 10, klei en zavel 5 mm per dekade). Dit zijn {len(FRACTIES) * len(CAP_FACTOREN)} cases (G01-G{len(FRACTIES) * len(CAP_FACTOREN)}).", False),
        ("Referentiecases R1-R3: de eigen streefpeil_fractie's uit blad Beheer (0,6 niet beheerd + peil; 0,8 beregend_opp + peil; 0,8 beregend_gw + peil), met dezelfde drie factoren.", False),
        ("De Staring-koppeling van de capillaire opstijging staat uit (cap_koppeling_zone2 = 0); de opstijging is een vaste bovengrens per bodemtype.", False),
        ("", False),
        ("Perioden", True),
        ("Volledig jaar = dekade 1-36. Zomerhalfjaar = april t/m september = dekade 10-27 (18 dekaden). De grenzen staan als aanpasbare cellen op blad Parameters (A); alles rekent mee.", False),
        ("", False),
        ("Definities (alle volumes in mln m3 per periode)", True),
        ("Extern open water = water dat het open water van buiten de regio inlaat of dat ontbreekt voor de onttrekking (peilbeheerd + niet-peilbeheerd). Dit is de post 'extern' in de regiobalans.", False),
        ("TOTAAL van buiten de regio = extern open water + aanvoer GW (beregening uit grondwater) + doorspoeling. Aanvoer peil en aanvoer opp komen uit oppervlaktewater van binnen de regio (via het open water) en tellen dus niet mee.", False),
        ("Peilaanvulling land (zone 2) = water dat de peilprofielen uit oppervlaktewater halen om zone 2 op streefpeil te houden; het is een vraag aan het open water, geen aanvoer van buiten.", False),
        ("ETa land = werkelijke gewasverdamping van de landprofielen. Verdamping open water = Makkink x ow_verdampingsfactor (beperkt als het niet-peilbeheerde bakje leegloopt). Actuele verdamping totaal = beide.", False),
        ("ETa / potentieel = ETa land gedeeld door Epot x Kc van het land (het deel dat niet door vochttekort wordt beperkt).", False),
        ("", False),
        ("Bladen", True),
        ("Parameters: bronbestanden met versies, argumenten, invoerwaarden (Bodem, Beheer, Algemeen), oppervlakken, klimaattotalen.   Cases: de cases met de effectieve capillaire waarden.", False),
        ("Resultaten_jaar / Resultaten_zomer: alle uitkomsten per case.   Matrices: de tabellen fractie x factor.   Grafieken: zomerhalfjaar.   Dekade_uitvoer: de ruwe waarden per dekade.", False),
        ("Controle: vergelijking met de Python-uitvoer en de waterbalans (moet OK zijn).   Reproduceren: hoe je een case in Python opnieuw draait.", False),
        ("", False),
        ("Kanttekeningen", True),
        ("De streefpeil_fractie is een fractie van smax2, geen echte peilhoogte. De open-waterparameters (ow_verdampingsfactor, ow_diepte_niet_peil_mm) zijn placeholders.", False),
        (f"In {REGIO} staat een deel van het oppervlak onder een '+ peil'-beheervorm (zie Parameters G); de uniforme streefpeil_fractie werkt alleen door in die profielen.", False),
        ("Een deel van de extra peilaanvoer wordt via de overstort van zone 2 weer afgevoerd en een deel blijft als voorraad staan; de aanvoer is dus geen verlies door verdamping.", False),
    ]
    for i, (t, vet) in enumerate(tekst, 1):
        zet(wl, i, 1, t, vet=vet, wrap=True)
    wl.column_dimensions["A"].width = 150

    Path(UITVOER_PAD).parent.mkdir(parents=True, exist_ok=True)
    wb.save(UITVOER_PAD)
    return UITVOER_PAD, data, controles


if __name__ == "__main__":
    pad, data, controles = main()
    print("Geschreven:", pad)
