# -*- coding: utf-8 -*-
"""
Volledige uitvoer van draai_regio(): alle voorraden (zone 1 en 2) en alle fluxen van elk profiel per dekade.

Bladen:
  Lees mij           keuzes, oppervlak, gebruiksaanwijzing
  Profiel_per_dekade LANGE tabel, één rij per profiel per dekade (profielen x 36 dekaden). Voorraden en fluxen in mm,
                     daarachter dezelfde grootheden in m3 (formules: mm x oppervlak / 1000). Filter of maak een
                     draaitabel per bodemtype, landgebruik of beheer (sommeer de m3-kolommen, niet de mm-kolommen).
  Regio_totaal       per dekade de som over alle profielen in m3 (SUMIFS op de lange tabel) + jaartotaal / eindstand;
                     met open water ook de open-waterposten en extern (SUMIFS op blad Open_water)
  Open_water         (alleen als er open water is doorgerekend) lange tabel per open-waterbakje (peilbeheerd, niet
                     peilbeheerd) en dekade, in m3: neerslag, kwel, instroom van het land, verdamping, wegzijging,
                     onttrekking voor het land, extern (inlaat/tekort), afvoer, voorraad
  Regiobalans        jaarbalans van het land (profielen) en van de hele regio inclusief open water, met voorraad-
                     verandering en residu, plus de totale aanvoer van buiten de regio
  Balanscontrole     per profiel: sluit de waterbalans van zone 1 en zone 2 (formules op de lange tabel)
  Kolomuitleg        eenheid en betekenis van elke kolom

Gebruik:  schrijf_volledige_uitvoer(uitvoer, "uitvoer_volledig_baseline_Deelregio17.xlsx")
met `uitvoer` het resultaat van regiomodel.draai_regio(...).
"""
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.table import Table, TableStyleInfo

N_DEKADEN = 36
FONT = "Arial"
RAND = Border(bottom=Side(style="thin", color="999999"))
GROEP_KLEUR = {"id": "DDEBF7", "voorraad": "FFF2CC", "flux": "E2EFDA", "overig": "EDEDED", "m3": "FCE4D6"}

# (kolomnaam in results, kopnaam, eenheid, uitleg)
VOORRADEN = [
    ("voorraad1_begin", "voorraad1_begin_mm", "mm", "Voorraad zone 1 (wortelzone) aan het begin van de dekade (dekade 1: beginvoorraad s0_1)."),
    ("voorraad1_einde", "voorraad1_einde_mm", "mm", "Voorraad zone 1 (wortelzone) aan het einde van de dekade (s1)."),
    ("voorraad2_begin", "voorraad2_begin_mm", "mm", "Voorraad zone 2 (grondwaterzone) aan het begin van de dekade (dekade 1: beginvoorraad s0_2)."),
    ("voorraad2_einde", "voorraad2_einde_mm", "mm", "Voorraad zone 2 (grondwaterzone) aan het einde van de dekade (s2)."),
]
FLUXEN = [
    ("neerslag", "neerslag_mm", "Neerslag op het profiel (zone 1)."),
    ("epot_potentieel", "epot_x_kc_mm", "Potentiele gewasverdamping: EPot (meteo) x Kc van het gewas."),
    ("eta", "eta_mm", "Werkelijke verdamping (ETa) uit zone 1."),
    ("kwel", "kwel_mm", "Kwel, instroom in zone 2 (positief)."),
    ("wegzijging", "wegzijging_mm", "Wegzijging uit zone 2 (negatief opgeslagen, LHM-conventie)."),
    ("percolatie", "percolatie_mm", "Water dat na de neerslag boven smax1 uitkomt en van zone 1 naar zone 2 stroomt."),
    ("capillaire_opstijging", "capillaire_opstijging_mm", "Opstijging van zone 2 naar zone 1 bij een vochttekort in zone 1, begrensd door max. opstijging en de voorraad van zone 2."),
    ("beregening", "beregening_mm", "Aangevoerd water naar zone 1 (alleen beheerde profielen; aanvulling tot smax1, voor de verdamping)."),
    ("aanvoer_opp", "aanvoer_opp_mm", "Deel van de beregening dat uit oppervlaktewater komt (beheer beregend_opp)."),
    ("aanvoer_gw", "aanvoer_gw_mm", "Deel van de beregening dat uit grondwater komt (beheer beregend_gw)."),
    ("doorspoeling", "doorspoeling_mm", "Extra water in zone 1 na de verdamping voor het doorspoelen van zout (alleen beheerde profielen)."),
    ("afvoer_spoeling_bypass", "afvoer_spoeling_bypass_mm", "Water boven smax1 na de doorspoeling; verlaat het profiel rechtstreeks en omzeilt zone 2."),
    ("aanvoer_peil", "aanvoer_peil_mm", "Peilaanvulling land: water uit oppervlaktewater dat zone 2 (grondwaterzone van het land) aanvult tot het streefpeil (alleen profielen met '+ peil'). Niet de peilhandhaving van het open water zelf."),
    ("overstort2", "overstort2_mm", "Overstort van zone 2 als die boven smax2 komt."),
    ("water_afgevoerd_totaal", "water_afgevoerd_mm", "Wat het profiel als geheel verlaat richting boezem: overstort2 + afvoer_spoeling_bypass."),
]
OVERIG = [
    ("ks", "ks", "-", "Vochtstressfactor (0-1): voorraad zone 1 (na neerslag, opstijging en beregening) gedeeld door de kritische grens (kritische_fractie x smax1), maximaal 1."),
    ("tekort_vocht", "tekort_vocht_mm", "mm", "Verdampingsvraag (EPot x Kc x ks) die niet gedekt kon worden omdat de voorraad in zone 1 op was."),
    ("cl1_einde", "cl1_einde_mg_l", "mg/l", "Chlorideconcentratie zone 1 aan het einde van de dekade."),
    ("cl2_einde", "cl2_einde_mg_l", "mg/l", "Chlorideconcentratie zone 2 aan het einde van de dekade."),
    ("zout_afgevoerd_totaal", "zout_afgevoerd_mg_m2", "mg/m2", "Chloridevracht die het profiel verlaat (water_afgevoerd x concentratie), per m2."),
]
# kolommen waarvoor ook een m3-versie komt (mm x oppervlak / 1000)
M3_KOLOMMEN = [k for _, k, *_ in VOORRADEN] + [k for _, k, _ in FLUXEN] + ["tekort_vocht_mm"]


def _afregeling_tekst(keuzes):
    a = (keuzes or {}).get("afregeling") or {}
    if not a.get("aan"):
        return "uit (standaardwaarden uit de invoerwerkmap)"
    def f(x):
        return "standaard" if x is None else f"{x:g}"
    return (f"aan, set '{a.get('afregelset', '')}': cap_factor {f(a.get('cap_factor'))}, streefpeil_fractie {f(a.get('streefpeil_fractie'))}, "
            f"smax2_factor {f(a.get('smax2_factor'))}, peil_weerstand_dagen {f(a.get('peil_weerstand_dagen'))}, "
            f"bergingscoefficient_zone2 {f(a.get('bergingscoefficient'))}")


def k_is_int(naam):
    return naam == "dekade"


def _lang_tabel(uitvoer) -> pd.DataFrame:
    rijen = []
    for pid, prof in uitvoer.profielobjecten.items():
        df = prof.results.copy()
        df["voorraad1_begin"] = np.concatenate(([prof.s0_1], df["voorraad1_einde"].values[:-1]))
        df["voorraad2_begin"] = np.concatenate(([prof.s0_2], df["voorraad2_einde"].values[:-1]))
        scen, regio, bodem, gebruik, beheer = pid.split("|")
        df.insert(0, "dekade", df.index)
        df.insert(0, "oppervlak_m2", prof.area_m2)
        df.insert(0, "beheer", beheer); df.insert(0, "landgebruik", gebruik); df.insert(0, "bodemtype", bodem)
        df.insert(0, "profiel", f"{bodem}|{gebruik}|{beheer}")
        rijen.append(df.reset_index(drop=True))
    return pd.concat(rijen, ignore_index=True)


def schrijf_volledige_uitvoer(uitvoer, pad: str) -> str:
    lang = _lang_tabel(uitvoer)
    n = len(lang)
    pr = uitvoer.profielen
    wb = Workbook()

    # ---------------------------------------------------------------- Profiel_per_dekade
    ws = wb.active; ws.title = "Profiel_per_dekade"
    kolommen = [("profiel", "id"), ("bodemtype", "id"), ("landgebruik", "id"), ("beheer", "id"),
                ("oppervlak_m2", "id"), ("dekade", "id")]
    kolommen += [(k, "voorraad") for _, k, *_ in VOORRADEN]
    kolommen += [(k, "flux") for _, k, _ in FLUXEN]
    kolommen += [(k, "overig") for _, k, *_ in OVERIG]
    n_mm_blok = len(kolommen)
    kolommen += [(k.replace("_mm", "_m3"), "m3") for k in M3_KOLOMMEN]
    kolommen += [("zout_afgevoerd_kg", "m3")]
    pos = {k: i + 1 for i, (k, _) in enumerate(kolommen)}      # kolomnaam -> kolomnummer

    for i, (k, groep) in enumerate(kolommen, start=1):
        c = ws.cell(row=1, column=i, value=k)
        c.font = Font(name=FONT, bold=True)
        c.fill = PatternFill("solid", start_color=GROEP_KLEUR[groep])
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = RAND
    ws.row_dimensions[1].height = 42

    bron = {"voorraad1_begin_mm": "voorraad1_begin", "voorraad1_einde_mm": "voorraad1_einde",
            "voorraad2_begin_mm": "voorraad2_begin", "voorraad2_einde_mm": "voorraad2_einde"}
    bron.update({k: b for b, k, _ in FLUXEN}); bron.update({k: b for b, k, *_ in OVERIG})
    bron.update({"oppervlak_m2": "oppervlak_m2", "dekade": "dekade", "profiel": "profiel",
                 "bodemtype": "bodemtype", "landgebruik": "landgebruik", "beheer": "beheer"})
    mm_kolommen = [k for k, _ in kolommen[:n_mm_blok]]
    waarden = lang[[bron[k] for k in mm_kolommen]].to_numpy(dtype=object)
    f_area = L(pos["oppervlak_m2"])
    for r in range(n):
        rij = r + 2
        for j, v in enumerate(waarden[r], start=1):
            ws.cell(row=rij, column=j, value=v.item() if hasattr(v, "item") else v)
        for kol_m3 in M3_KOLOMMEN:
            ws.cell(row=rij, column=pos[kol_m3.replace("_mm", "_m3")],
                    value=f"={L(pos[kol_m3])}{rij}*${f_area}{rij}/1000")
        ws.cell(row=rij, column=pos["zout_afgevoerd_kg"],
                value=f"={L(pos['zout_afgevoerd_mg_m2'])}{rij}*${f_area}{rij}/1000000")
    laatste = n + 1
    for i, (k, groep) in enumerate(kolommen, start=1):
        fmt = "#,##0" if (k.endswith("_m3") or k in ("oppervlak_m2", "zout_afgevoerd_kg")) else (
            "0" if k == "dekade" else ("0.000" if k == "ks" else "0.0"))
        if groep == "id" and k not in ("oppervlak_m2", "dekade"):
            continue
        for rij in range(2, laatste + 1):
            c = ws.cell(row=rij, column=i); c.number_format = fmt; c.font = Font(name=FONT)
    for rij in range(2, laatste + 1):
        for j in range(1, 5):
            ws.cell(row=rij, column=j).font = Font(name=FONT)
    for i, (k, g) in enumerate(kolommen, start=1):
        ws.column_dimensions[L(i)].width = 38 if k == "profiel" else (16 if g == "id" else 14)
    ws.freeze_panes = ws.cell(row=2, column=7)
    tab = Table(displayName="tbl_profiel_per_dekade", ref=f"A1:{L(len(kolommen))}{laatste}")
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
    ws.add_table(tab)

    def rng(kolnaam):          # absolute kolomverwijzing in de lange tabel
        c = L(pos[kolnaam]); return f"Profiel_per_dekade!${c}$2:${c}${laatste}"

    # ---------------------------------------------------------------- Open_water (lange tabel)
    ow = uitvoer.openwater
    ow_aan = ow is not None
    OWK = ["klasse", "dekade", "oppervlak_m2", "neerslag_m3", "kwel_m3", "instroom_land_m3", "verdamping_pot_m3",
           "verdamping_m3", "wegzijging_m3", "onttrekking_land_m3", "extern_m3", "afvoer_m3", "voorraad_begin_m3",
           "voorraad_eind_m3", "balans_residu_m3", "tekort_watervlak_m3"]
    if ow_aan:
        wo = wb.create_sheet("Open_water")
        for i, k in enumerate(OWK, start=1):
            c = wo.cell(row=1, column=i, value=k); c.font = Font(name=FONT, bold=True)
            c.fill = PatternFill("solid", start_color=GROEP_KLEUR["id" if i <= 3 else "m3"])
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); c.border = RAND
        wo.row_dimensions[1].height = 42
        for r, rij_ in enumerate(ow[OWK].itertuples(index=False), start=2):
            for j, v in enumerate(rij_, start=1):
                c = wo.cell(row=r, column=j, value=(int(v) if k_is_int(OWK[j - 1]) else (v if j == 1 else float(v))))
                c.font = Font(name=FONT)
                if j >= 3: c.number_format = "#,##0"
        ow_laatste = len(ow) + 1
        for i in range(1, len(OWK) + 1):
            wo.column_dimensions[L(i)].width = 22 if i == 1 else 16
        wo.freeze_panes = "D2"

        def owr(k):
            c = L(OWK.index(k) + 1); return f"Open_water!${c}$2:${c}${ow_laatste}"

    # ---------------------------------------------------------------- Regio_totaal
    wr = wb.create_sheet("Regio_totaal")
    wr["A1"] = ("Som over alle doorgerekende profielen (m3 per dekade; voorraden: m3 aan het einde van de dekade). "
                "Alle waarden zijn SUMIFS op blad Profiel_per_dekade.")
    wr["A1"].font = Font(name=FONT, italic=True, color="808080")
    totaal_kol = [("voorraad1_einde_m3", "voorraad zone 1 einde (m3)", "voorraad"),
                  ("voorraad2_einde_m3", "voorraad zone 2 einde (m3)", "voorraad")]
    totaal_kol += [(k.replace("_mm", "_m3"), k.replace("_mm", "").replace("_", " ") + " (m3)", "flux") for _, k, _ in FLUXEN]
    totaal_kol += [("tekort_vocht_m3", "tekort vocht (m3)", "flux"), ("zout_afgevoerd_kg", "zout afgevoerd (kg)", "flux")]
    n_land_kol = len(totaal_kol)
    if ow_aan:      # (naam in Open_water, kop, 'voorraad' of 'flux')
        totaal_kol += [("ow:neerslag_m3", "open water neerslag (m3)", "m3"), ("ow:kwel_m3", "open water kwel (m3)", "m3"),
                       ("ow:instroom_land_m3", "open water instroom van het land (m3)", "m3"),
                       ("ow:verdamping_m3", "open water verdamping (m3)", "m3"),
                       ("ow:wegzijging_m3", "open water wegzijging (m3)", "m3"),
                       ("ow:onttrekking_land_m3", "open water onttrekking voor het land (m3)", "m3"),
                       ("ow:extern_m3", "EXTERN: inlaat / tekort open water (m3)", "m3"),
                       ("ow:afvoer_m3", "AFVOER REGIO uit open water (m3)", "m3"),
                       ("ow:voorraad_eind_m3", "open water voorraad einde (m3)", "voorraad")]
    kop = ["dekade"] + [t for _, t, _ in totaal_kol]
    for i, k in enumerate(kop, start=1):
        c = wr.cell(row=3, column=i, value=k)
        c.font = Font(name=FONT, bold=True)
        c.fill = PatternFill("solid", start_color=GROEP_KLEUR["id" if i == 1 else totaal_kol[i - 2][2]])
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); c.border = RAND
    wr.row_dimensions[3].height = 42
    for d in range(1, N_DEKADEN + 1):
        rij = 3 + d
        wr.cell(row=rij, column=1, value=d).font = Font(name=FONT)
        for i, (k, _, _) in enumerate(totaal_kol, start=2):
            if k.startswith("ow:"):
                f_ = f"=SUMIFS({owr(k[3:])},{owr('dekade')},$A{rij})"
            else:
                f_ = f"=SUMIFS({rng(k)},{rng('dekade')},$A{rij})"
            c = wr.cell(row=rij, column=i, value=f_)
            c.number_format = "#,##0"; c.font = Font(name=FONT)
    jr = 3 + N_DEKADEN + 1
    wr.cell(row=jr, column=1, value="jaar").font = Font(name=FONT, bold=True)
    for i, (k, _, groep) in enumerate(totaal_kol, start=2):
        col = L(i)
        f = f"={col}{3 + N_DEKADEN}" if groep == "voorraad" else f"=SUM({col}4:{col}{3 + N_DEKADEN})"
        c = wr.cell(row=jr, column=i, value=f)
        c.number_format = "#,##0"; c.font = Font(name=FONT, bold=True); c.fill = PatternFill("solid", start_color="F2F2F2")
    wr.cell(row=jr + 1, column=1, value="Jaarrij: voorraden = eindstand dekade 36; fluxen = som over 36 dekaden.").font = Font(name=FONT, italic=True, color="808080")
    wr.column_dimensions["A"].width = 10
    for i in range(2, len(kop) + 1):
        wr.column_dimensions[L(i)].width = 17
    wr.freeze_panes = "B4"

    # ---------------------------------------------------------------- Regiobalans
    wg = wb.create_sheet("Regiobalans")
    col_of = {k: L(i) for i, (k, _, _) in enumerate(totaal_kol, start=2)}
    def jaar(k):  return f"Regio_totaal!${col_of[k]}${jr}"
    begin1 = f"SUMIFS({rng('voorraad1_begin_m3')},{rng('dekade')},1)"
    begin2 = f"SUMIFS({rng('voorraad2_begin_m3')},{rng('dekade')},1)"
    def kopje(r, tekst):
        c = wg.cell(row=r, column=1, value=tekst); c.font = Font(name=FONT, bold=True, size=12)
        for j in (1, 2, 3):
            wg.cell(row=r, column=j).fill = PatternFill("solid", start_color=GROEP_KLEUR["id"])
    def regel(r, tekst, formule, vet=False, uitleg=None):
        a = wg.cell(row=r, column=1, value=tekst); a.font = Font(name=FONT, bold=vet)
        b = wg.cell(row=r, column=2, value=formule); b.font = Font(name=FONT, bold=vet); b.number_format = "#,##0;-#,##0;0"
        if uitleg:
            u = wg.cell(row=r, column=3, value=uitleg); u.font = Font(name=FONT, italic=True, color="808080")
    wg["A1"] = "Jaarbalans in m3 (som over 36 dekaden). Alle waarden zijn formules op Regio_totaal en Profiel_per_dekade."
    wg["A1"].font = Font(name=FONT, italic=True, color="808080")
    r = 3
    kopje(r, "A. Land (alle profielen, zonder open water)"); r += 1
    a0 = r
    regel(r, "neerslag", f"={jaar('neerslag_m3')}"); r += 1
    regel(r, "kwel", f"={jaar('kwel_m3')}"); r += 1
    regel(r, "aanvoer opp (beregening uit oppervlaktewater)", f"={jaar('aanvoer_opp_m3')}"); r += 1
    regel(r, "aanvoer GW (beregening uit grondwater)", f"={jaar('aanvoer_gw_m3')}"); r += 1
    regel(r, "peilaanvulling land, zone 2 (uit oppervlaktewater)", f"={jaar('aanvoer_peil_m3')}",
          uitleg="water naar de grondwaterzone van het land; NIET de peilhandhaving van het open water (zie blok E)"); r += 1
    regel(r, "doorspoeling", f"={jaar('doorspoeling_m3')}", uitleg="0 als de zoutberekening uit staat"); r += 1
    a1 = r - 1
    regel(r, "INSTROOM land", f"=SUM(B{a0}:B{a1})", vet=True); r_in_land = r; r += 1
    b0 = r
    regel(r, "ETa (werkelijke verdamping)", f"={jaar('eta_m3')}"); r += 1
    regel(r, "wegzijging", f"=-{jaar('wegzijging_m3')}", uitleg="wegzijging staat in de uitvoer negatief; hier als positieve uitstroom"); r += 1
    regel(r, "afvoer uit het land (water afgevoerd)", f"={jaar('water_afgevoerd_m3')}"); r += 1
    b1 = r - 1
    regel(r, "UITSTROOM land", f"=SUM(B{b0}:B{b1})", vet=True); r_uit_land = r; r += 1
    regel(r, "verandering voorraad zone 1 + zone 2 (eind - begin)",
          f"={jaar('voorraad1_einde_m3')}+{jaar('voorraad2_einde_m3')}-({begin1}+{begin2})"); r_ds_land = r; r += 1
    regel(r, "RESIDU land (instroom - uitstroom - voorraadverandering)", f"=B{r_in_land}-B{r_uit_land}-B{r_ds_land}", vet=True,
          uitleg="moet 0 zijn"); r_res_land = r; r += 2

    if ow_aan:
        kopje(r, "B. Totale regio (land + open water)"); r += 1
        c0 = r
        regel(r, "neerslag op land", f"={jaar('neerslag_m3')}"); r += 1
        regel(r, "neerslag op open water", f"={jaar('ow:neerslag_m3')}"); r += 1
        regel(r, "kwel op land", f"={jaar('kwel_m3')}"); r += 1
        regel(r, "kwel op open water", f"={jaar('ow:kwel_m3')}"); r += 1
        regel(r, "aanvoer GW (beregening uit grondwater)", f"={jaar('aanvoer_gw_m3')}"); r += 1
        regel(r, "doorspoeling", f"={jaar('doorspoeling_m3')}", uitleg="0 als de zoutberekening uit staat"); r += 1
        regel(r, "EXTERN (inlaat / tekort open water)", f"={jaar('ow:extern_m3')}",
              uitleg="aanvoer opp en peilaanvulling land komen uit het open water en staan hier dus NIET apart"); r += 1
        c1 = r - 1
        regel(r, "INSTROOM regio", f"=SUM(B{c0}:B{c1})", vet=True); r_in = r; r += 1
        d0 = r
        regel(r, "ETa land", f"={jaar('eta_m3')}"); r += 1
        regel(r, "verdamping open water", f"={jaar('ow:verdamping_m3')}"); r += 1
        regel(r, "wegzijging land", f"=-{jaar('wegzijging_m3')}"); r += 1
        regel(r, "wegzijging open water", f"={jaar('ow:wegzijging_m3')}"); r += 1
        regel(r, "AFVOER REGIO (uit open water)", f"={jaar('ow:afvoer_m3')}"); r += 1
        d1 = r - 1
        regel(r, "UITSTROOM regio", f"=SUM(B{d0}:B{d1})", vet=True); r_uit = r; r += 1
        regel(r, "verandering voorraad land (zone 1 + zone 2)", f"=B{r_ds_land}"); r_ds1 = r; r += 1
        regel(r, "verandering voorraad open water",
              f"={jaar('ow:voorraad_eind_m3')}-SUMIFS({owr('voorraad_begin_m3')},{owr('dekade')},1)",
              uitleg="peilbeheerd: 0 (peil constant); niet peilbeheerd: eind - begin"); r_ds2 = r; r += 1
        regel(r, "RESIDU regio (instroom - uitstroom - voorraadverandering)", f"=B{r_in}-B{r_uit}-B{r_ds1}-B{r_ds2}", vet=True,
              uitleg="moet 0 zijn"); r_res = r; r += 1
        regel(r, "grootste balansresidu open water per dekade en bakje",
              f"=MAX(MAX({owr('balans_residu_m3')}),-MIN({owr('balans_residu_m3')}))", uitleg="moet 0 zijn"); r_res_ow = r; r += 2

        kopje(r, "C. Totaal water van buiten de regio"); r += 1
        e0 = r
        regel(r, "aanvoer GW (beregening uit grondwater)", f"={jaar('aanvoer_gw_m3')}"); r += 1
        regel(r, "extern (inlaat / tekort open water)", f"={jaar('ow:extern_m3')}"); r += 1
        regel(r, "doorspoeling", f"={jaar('doorspoeling_m3')}"); r += 1
        regel(r, "TOTAAL van buiten de regio", f"=SUM(B{e0}:B{r - 1})", vet=True); r += 2

        kopje(r, "D. Interne overdracht land <-> open water (geen instroom van buiten)"); r += 1
        regel(r, "afvoer uit het land naar het open water", f"={jaar('ow:instroom_land_m3')}"); r += 1
        regel(r, "onttrekking uit het open water voor het land (aanvoer opp + peilaanvulling land)", f"={jaar('ow:onttrekking_land_m3')}"); r += 1
        regel(r, "controle: aanvoer opp + peilaanvulling land - onttrekking open water",
              f"={jaar('aanvoer_opp_m3')}+{jaar('aanvoer_peil_m3')}-{jaar('ow:onttrekking_land_m3')}", uitleg="moet 0 zijn"); r += 1
        regel(r, "controle: afvoer land - instroom open water", f"={jaar('water_afgevoerd_m3')}-{jaar('ow:instroom_land_m3')}",
              uitleg="moet 0 zijn"); r += 1
        r += 1
        kopje(r, "E. Ontleding van EXTERN voor het peilbeheerde open water"); r += 1
        kl = f'{owr("klasse")},"peilbeheerd"'
        f0 = r
        regel(r, "tekort watervlak (neerslag + kwel vs. potentiele verdamping + wegzijging)",
              f"=SUMIFS({owr('tekort_watervlak_m3')},{kl})",
              uitleg="de sigarendoos-berekening: alleen het watervlak, per dekade"); r_tw = r; r += 1
        regel(r, "+ onttrekking beregening uit oppervlaktewater (profielen '+ peil')",
              f'=SUMIFS({rng("aanvoer_opp_m3")},{rng("beheer")},"* + peil")'); r += 1
        regel(r, "+ onttrekking peilaanvulling land, zone 2 (profielen '+ peil')",
              f'=SUMIFS({rng("aanvoer_peil_m3")},{rng("beheer")},"* + peil")'); r += 1
        regel(r, "+ verrekening binnen de dekade (overschot watervlak en afvoer land)", None,
              uitleg="negatief; = extern - de drie regels hierboven"); r_vr = r; r += 1
        regel(r, "EXTERN peilbeheerd open water (inlaat), som van bovenstaande", f"=SUMIFS({owr('extern_m3')},{kl})", vet=True); r_ex = r; r += 1
        wg.cell(row=r_vr, column=2, value=f"=B{r_ex}-B{r_tw}-B{r_tw + 1}-B{r_tw + 2}").number_format = "#,##0;-#,##0;0"
        wg.cell(row=r_vr, column=2).font = Font(name=FONT)
        regel(r, "controle: onttrekking peilbeheerd bakje - (beregening + peilaanvulling land)",
              f"=SUMIFS({owr('onttrekking_land_m3')},{kl})-B{r_tw + 1}-B{r_tw + 2}",
              uitleg="moet 0 zijn; anders gebruikt het land een ander bakje (ow_fallback_andere_klasse = 1)"); r += 1
        resultaat = f'=IF(AND(ABS(B{r_res_land})<1,ABS(B{r_res})<1,B{r_res_ow}<1),"ja","NEE")'
    else:
        wg.cell(row=r, column=1, value="Er is geen open water doorgerekend; zie blok A voor de balans van het land.").font = Font(name=FONT, italic=True)
        resultaat = f'=IF(ABS(B{r_res_land})<1,"ja","NEE")'
    r += 1
    regel(r, "Alle regiobalansen sluiten (tolerantie 1 m3)", resultaat, vet=True); r_ok = r
    wg.column_dimensions["A"].width = 72; wg.column_dimensions["B"].width = 18; wg.column_dimensions["C"].width = 80
    regiobalans_ok = r_ok

    # ---------------------------------------------------------------- Balanscontrole
    wbc = wb.create_sheet("Balanscontrole")
    wbc["A1"] = ("Per profiel over het hele jaar, in mm. Zone 1: neerslag + beregening + doorspoeling + capillaire opstijging "
                 "- (ETa + percolatie + afvoer_spoeling_bypass) - verandering voorraad zone 1. Zone 2: percolatie + kwel + aanvoer_peil "
                 "- (capillaire opstijging + overstort2 - wegzijging) - verandering voorraad zone 2 (wegzijging is negatief opgeslagen). "
                 "Rest = 0 betekent: de balans sluit.")
    wbc["A1"].font = Font(name=FONT, italic=True, color="808080"); wbc["A1"].alignment = Alignment(wrap_text=True, vertical="top")
    wbc.merge_cells("A1:H1"); wbc.row_dimensions[1].height = 62
    kopb = ["profiel", "oppervlak_m2", "rest zone 1 (mm)", "rest zone 2 (mm)", "sluit zone 1", "sluit zone 2", "sluit totaal"]
    for i, k in enumerate(kopb, start=1):
        c = wbc.cell(row=3, column=i, value=k); c.font = Font(name=FONT, bold=True)
        c.fill = PatternFill("solid", start_color=GROEP_KLEUR["id"]); c.alignment = Alignment(horizontal="center", wrap_text=True); c.border = RAND
    profielen = list(dict.fromkeys(lang["profiel"]))
    A = rng("profiel")
    def som(k, a):  return f"SUMIFS({rng(k)},{A},{a})"
    def stand(k, a, d): return f"SUMIFS({rng(k)},{A},{a},{rng('dekade')},{d})"
    for i, p in enumerate(profielen):
        rij = 4 + i
        wbc.cell(row=rij, column=1, value=p)
        wbc.cell(row=rij, column=2, value=f"=SUMIFS({rng('oppervlak_m2')},{A},$A{rij},{rng('dekade')},1)")
        z1 = (f"={som('neerslag_mm', f'$A{rij}')}+{som('beregening_mm', f'$A{rij}')}+{som('doorspoeling_mm', f'$A{rij}')}"
              f"+{som('capillaire_opstijging_mm', f'$A{rij}')}-({som('eta_mm', f'$A{rij}')}+{som('percolatie_mm', f'$A{rij}')}"
              f"+{som('afvoer_spoeling_bypass_mm', f'$A{rij}')})-({stand('voorraad1_einde_mm', f'$A{rij}', N_DEKADEN)}"
              f"-{stand('voorraad1_begin_mm', f'$A{rij}', 1)})")
        z2 = (f"={som('percolatie_mm', f'$A{rij}')}+{som('kwel_mm', f'$A{rij}')}+{som('aanvoer_peil_mm', f'$A{rij}')}-({som('capillaire_opstijging_mm', f'$A{rij}')}"
              f"+{som('overstort2_mm', f'$A{rij}')}-{som('wegzijging_mm', f'$A{rij}')})-({stand('voorraad2_einde_mm', f'$A{rij}', N_DEKADEN)}"
              f"-{stand('voorraad2_begin_mm', f'$A{rij}', 1)})")
        wbc.cell(row=rij, column=3, value=z1); wbc.cell(row=rij, column=4, value=z2)
        wbc.cell(row=rij, column=5, value=f'=IF(ABS(C{rij})<0.05,"ja","NEE")')
        wbc.cell(row=rij, column=6, value=f'=IF(ABS(D{rij})<0.05,"ja","NEE")')
        wbc.cell(row=rij, column=7, value=f'=IF(AND(E{rij}="ja",F{rij}="ja"),"ja","NEE")')
        for j in range(1, 8):
            c = wbc.cell(row=rij, column=j); c.font = Font(name=FONT)
            if j == 2: c.number_format = "#,##0"
            if j in (3, 4): c.number_format = "0.000"
    eind = 3 + len(profielen)
    wbc.cell(row=eind + 2, column=1, value="Alle profielen sluiten:").font = Font(name=FONT, bold=True)
    wbc.cell(row=eind + 2, column=2, value=f'=IF(COUNTIF(G4:G{eind},"NEE")=0,"ja","NEE")').font = Font(name=FONT, bold=True)
    wbc.column_dimensions["A"].width = 52
    for j in "BCDEFG": wbc.column_dimensions[j].width = 16
    wbc.freeze_panes = "B4"

    # ---------------------------------------------------------------- Kolomuitleg
    wu = wb.create_sheet("Kolomuitleg")
    for i, k in enumerate(["kolom (blad Profiel_per_dekade)", "eenheid", "betekenis"], start=1):
        c = wu.cell(row=1, column=i, value=k); c.font = Font(name=FONT, bold=True)
        c.fill = PatternFill("solid", start_color=GROEP_KLEUR["id"]); c.border = RAND
    uitleg = [("profiel", "-", "Sleutel: bodemtype|landgebruik|beheer. Elk profiel heeft precies een gewas en een beheervorm."),
              ("bodemtype / landgebruik / beheer", "-", "Beheer: niet beheerd, beregend_opp (beregening uit oppervlaktewater) of beregend_gw (uit grondwater), elk eventueel met '+ peil' (peilbeheer: zone 2 op streefpeil gehouden)."),
              ("oppervlak_m2", "m2", "Oppervlak van dit profiel in de regio."),
              ("dekade", "-", "1 t/m 36 (10-daagse perioden van het jaar).")]
    uitleg += [(k, e, t) for _, k, e, t in VOORRADEN]
    uitleg += [(k, "mm per dekade", t) for _, k, t in FLUXEN]
    uitleg += [(k, e, t) for _, k, e, t in OVERIG]
    uitleg += [("..._m3 (zelfde naam als de mm-kolom)", "m3", "Is mm x oppervlak_m2 / 1000. Voorraden: m3 aan het begin/einde van de dekade; fluxen: m3 per dekade. Gebruik deze kolommen om op te tellen."),
               ("zout_afgevoerd_kg", "kg", "Is zout_afgevoerd_mg_m2 x oppervlak_m2 / 1.000.000.")]
    if ow_aan:
        uitleg += [("Open_water: instroom_land_m3", "m3", "Afvoer van de landprofielen die naar dit open-waterbakje stroomt (profielen met '+ peil' naar het peilbeheerde bakje, de overige naar het niet-peilbeheerde)."),
                   ("Open_water: onttrekking_land_m3", "m3", "Wat het bakje levert aan het land: aanvoer opp + peilaanvulling land (aanvoer_peil) van de bijbehorende profielen."),
                   ("Open_water: extern_m3", "m3", "Water van buiten de regio. Peilbeheerd: inlaat om het peil te houden. Niet peilbeheerd: wat het bakje niet kon leveren aan het land."),
                   ("Open_water: tekort_watervlak_m3", "m3", "max(0, potentiele verdamping + wegzijging - neerslag - kwel) op het watervlak zelf: wat het open water zonder land tekort komt (de sigarendoos-berekening van de peilhandhaving). Zonder berging en per dekade."),
                   ("Open_water: afvoer_m3", "m3", "Wat het bakje verlaat naar de regio-afvoer (peilbeheerd: positief saldo; niet peilbeheerd: overstort boven de maximale berging)."),
                   ("Open_water: verdamping_m3", "m3", "Werkelijke verdamping open water; het niet-peilbeheerde bakje kan leeglopen, dan is deze kleiner dan verdamping_pot_m3 (Makkink x factor).")]
    for r, (a, b, c_) in enumerate(uitleg, start=2):
        for j, v in enumerate((a, b, c_), start=1):
            c = wu.cell(row=r, column=j, value=v); c.font = Font(name=FONT); c.alignment = Alignment(wrap_text=True, vertical="top")
    wu.column_dimensions["A"].width = 38; wu.column_dimensions["B"].width = 16; wu.column_dimensions["C"].width = 110

    # ---------------------------------------------------------------- Lees mij (eerste blad)
    wl = wb.create_sheet("Lees mij", 0)
    k = uitvoer.keuzes or {}
    regels = [("Volledige uitvoer van het regiomodel", None),
              ("Landgebruiksscenario", k.get("landgebruik_scenario")), ("Regio", k.get("regio")),
              ("Neerslag-scenario", k.get("neerslag")), ("Potentiele verdamping-scenario", k.get("potverdamping")),
              ("Kwel-scenario", k.get("kwel")), ("Wegzijging-scenario", k.get("wegzijging")),
              ("Afregeling per regio", _afregeling_tekst(k)),
              ("Aantal doorgerekende profielen", len(profielen)),
              ("Oppervlak doorgerekend (m2)", float(pr["area_m2"].sum())),
              ("Rijen in de lange tabel", n),
              ("Alle balansen sluiten (profielen)", "=Balanscontrole!B%d" % (eind + 2)),
              ("Alle regiobalansen sluiten", "=Regiobalans!B%d" % regiobalans_ok),
              (None, None),
              ("Bladen", None),
              ("Profiel_per_dekade", "Lange tabel: alle voorraden (zone 1 en 2) en fluxen per profiel per dekade, in mm en in m3."),
              ("Regio_totaal", "Som over alle profielen per dekade (m3), met jaartotaal / eindstand; bij open water ook de open-waterposten en extern."),
              ("Open_water", "Per open-waterbakje (peilbeheerd, niet peilbeheerd) en dekade de balans in m3 (alleen als er open water is doorgerekend)."),
              ("Regiobalans", "Jaarbalans van het land en van de hele regio inclusief open water, met voorraadverandering, residu en totaal water van buiten de regio."),
              ("Balanscontrole", "Waterbalans van zone 1 en zone 2 per profiel."),
              ("Kolomuitleg", "Eenheid en betekenis van elke kolom."),
              (None, None),
              ("Let op", "Landgebruiken met rekenwijze 'uitgesloten' (verhard oppervlak/kale grond, glastuinbouw) zijn niet doorgerekend en staan niet in deze uitvoer. Open water staat in de bladen Open_water, Regio_totaal (laatste kolommen) en Regiobalans, niet in Profiel_per_dekade."),
              ("Opmerking", "Optellen over profielen kan alleen met de m3-kolommen (of met het oppervlak als gewicht); de mm-kolommen zijn per profiel.")]
    for r, (a, b) in enumerate(regels, start=1):
        if a: wl.cell(row=r, column=1, value=a).font = Font(name=FONT, bold=(b is None or r == 1))
        if b is not None:
            c = wl.cell(row=r, column=2, value=b); c.font = Font(name=FONT)
            if isinstance(b, (int, float)): c.number_format = "#,##0"
    wl["A1"].font = Font(name=FONT, bold=True, size=14)
    wl.column_dimensions["A"].width = 34; wl.column_dimensions["B"].width = 120
    wb.save(pad)
    return pad
