# -*- coding: utf-8 -*-
"""
Schrijft de uitvoer van draai_regio() naar een Excel-bestand met bladen:

  Regio_per_dekade : Prec, EPot (meteo), EPot (crop), EAct, Kwel, Wegzijging
                     (mm/dekade, oppervlakte-gewogen over de doorgerekende
                     profielen) en Aanvoer, Afvoer (m3/dekade, som van de profielen)
  Profielen        : per profiel oppervlak (m2) en per dekade aanvoer en afvoer
                     (m3/dekade)

  Open_water       (alleen als er open water is doorgerekend) balans per dekade van het
                   peilbeheerde en het niet-peilbeheerde open water
  Extern_ontleding (idem) waar de inlaat/het tekort van het open water vandaan komt:
                   tekort van het watervlak zelf + onttrekking voor het land - verrekening

Plus een blad 'Lees mij' met de gekozen scenario's, definities en een controle.
Totaalrijen/-kolommen zijn Excel-formules, zodat het bestand klopt als je
waarden aanpast.
"""
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L

from bodemprofielen import N_DEKADEN
from openwater import peilbeheer_netto_per_dekade

FONT = "Arial"
KOP = PatternFill("solid", start_color="DDEBF7")
TOT = PatternFill("solid", start_color="F2F2F2")
RAND = Border(bottom=Side(style="thin", color="999999"))


def _afregeling_tekst(keuzes):
    a = (keuzes or {}).get("afregeling") or {}
    if not a.get("aan"):
        return "uit (standaardwaarden uit de invoerwerkmap)"
    def f(x):
        return "standaard" if x is None else f"{x:g}"
    return (f"aan, set '{a.get('afregelset', '')}': cap_factor {f(a.get('cap_factor'))}, streefpeil_fractie {f(a.get('streefpeil_fractie'))}, "
            f"smax2_factor {f(a.get('smax2_factor'))}, peil_weerstand_dagen {f(a.get('peil_weerstand_dagen'))}, "
            f"bergingscoefficient_zone2 {f(a.get('bergingscoefficient'))}")


def _kop(ws, rij, waarden, eerste_kol=1):
    for i, w in enumerate(waarden):
        c = ws.cell(row=rij, column=eerste_kol + i, value=w)
        c.font = Font(name=FONT, bold=True)
        c.fill = KOP
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = RAND


def regio_per_dekade(uitvoer) -> pd.DataFrame:
    """Regiotabel per dekade. mm/dekade = oppervlakte-gewogen over profielen."""
    pr = uitvoer.profielen
    area_m2 = pr["area_m2"].sum()
    tot = uitvoer.totaal_per_dekade()
    tr = uitvoer.tijdreeksen
    gewas = sum(o.results["epot_potentieel"].values * o.area_m2
                for o in uitvoer.profielobjecten.values()) / area_m2
    ow = uitvoer.openwater
    if ow is not None:
        afvoer_regio = uitvoer.afvoer_regio_per_dekade().reindex(range(1, N_DEKADEN + 1)).values
        extern = ow.groupby("dekade")["extern_m3"].sum().reindex(range(1, N_DEKADEN + 1)).values
    else:
        afvoer_regio = tot["water_afgevoerd_m3"].values
        extern = np.zeros(N_DEKADEN)
    return pd.DataFrame({
        "dekade": np.arange(1, N_DEKADEN + 1),
        "Prec": tr["neerslag_mm"].values,
        "EPot_meteo": tr["epot_meteo_mm"].values,
        "EPot_crop": gewas,
        "EAct": tot["eta_m3"].values * 1000.0 / area_m2,
        "Kwel": tr["kwel_mm"].values,
        "Wegzijging": tr["wegzijging_mm"].values,
        "Aanvoer_opp": tot["aanvoer_opp_m3"].values,
        "Aanvoer_GW": tot["aanvoer_gw_m3"].values,
        "Afvoer": tot["water_afgevoerd_m3"].values,
        "Aanvoer_peil": tot["aanvoer_peil_m3"].values,
        "Afvoer_regio": afvoer_regio,
        "Extern_openwater": extern,
        "Peilbeheer_netto": peilbeheer_netto_per_dekade(ow, uitvoer.tijd_lang, N_DEKADEN),
    })


OW_KOLOMMEN = [("dekade", "-"), ("neerslag_m3", "m3"), ("kwel_m3", "m3"), ("instroom_land_m3", "m3"),
               ("verdamping_pot_m3", "m3"), ("verdamping_m3", "m3"), ("wegzijging_m3", "m3"),
               ("onttrekking_land_m3", "m3"), ("extern_m3", "m3"), ("afvoer_m3", "m3"),
               ("voorraad_eind_m3", "m3"), ("balans_residu_m3", "m3"), ("tekort_watervlak_m3", "m3")]
OW_KOPPEN = ["dekade", "Neerslag", "Kwel", "Instroom land (afvoer)", "Verdamping potentieel", "Verdamping werkelijk",
             "Wegzijging", "Onttrekking voor land", "Extern (inlaat / tekort)", "Afvoer (overstort)",
             "Voorraad eind", "Balansresidu", "Tekort watervlak (alleen watervlak)"]


def _schrijf_openwater(wb, uitvoer):
    wo = wb.create_sheet("Open_water")
    ow = uitvoer.openwater
    r = 1
    for klasse in ("peilbeheerd", "niet peilbeheerd"):
        d = ow[ow["klasse"] == klasse].sort_values("dekade")
        opp = float(d["oppervlak_m2"].iloc[0])
        t = wo.cell(row=r, column=1, value=f"Open water {klasse} - oppervlak {opp:,.0f} m2")
        t.font = Font(name=FONT, bold=True, size=12)
        _kop(wo, r + 1, OW_KOPPEN)
        _kop(wo, r + 2, [e for _, e in OW_KOLOMMEN])
        eerste = r + 3
        for i, rij in enumerate(d.itertuples(index=False)):
            for j, (k, _) in enumerate(OW_KOLOMMEN):
                v = getattr(rij, k)
                c = wo.cell(row=eerste + i, column=1 + j, value=int(v) if j == 0 else float(v))
                c.font = Font(name=FONT)
                c.number_format = "0" if j == 0 else "#,##0"
        laatste = eerste + len(d) - 1
        jr = laatste + 1
        wo.cell(row=jr, column=1, value="Jaar").font = Font(name=FONT, bold=True)
        for j in range(1, len(OW_KOLOMMEN)):
            if OW_KOLOMMEN[j][0] == "voorraad_eind_m3":
                continue
            kol = L(1 + j)
            c = wo.cell(row=jr, column=1 + j, value=f"=SUM({kol}{eerste}:{kol}{laatste})")
            c.font = Font(name=FONT, bold=True)
            c.number_format = "#,##0"
        for j in range(1, len(OW_KOLOMMEN) + 1):
            wo.cell(row=jr, column=j).fill = TOT
        r = jr + 3
    wo.freeze_panes = "B1"
    wo.column_dimensions["A"].width = 10
    for j in range(2, len(OW_KOLOMMEN) + 1):
        wo.column_dimensions[L(j)].width = 17


def _schrijf_extern_ontleding(wb, uitvoer):
    """Blad Extern_ontleding: waar komt 'Extern (inlaat / tekort)' van het open water vandaan?

    Peilbeheerd bakje, per dekade:
      Tekort watervlak          = max(0, potentiele verdamping + wegzijging - neerslag - kwel) op het watervlak zelf
                                  (de 'sigarendoos'-berekening van de peilhandhaving, zonder land)
      + Beregening              = aanvoer opp van de profielen '... + peil' (onttrekking aan het open water)
      + Peilaanvulling land     = aanvoer peil van die profielen (water naar zone 2 van het land)
      + Verrekening             = Extern - de drie hierboven; negatief: overschot op het watervlak en afvoer van het land
                                  in dezelfde dekade verrekenen een deel van de vraag (op dekadebasis, geen overdracht)
      = Extern (inlaat)         uit het open-watermodel
    """
    ow = uitvoer.openwater
    tl = uitvoer.tijd_lang
    wo = wb.create_sheet("Extern_ontleding")
    dekaden = range(1, N_DEKADEN + 1)
    r = 1
    t = wo.cell(row=r, column=1, value="Ontleding van Extern (inlaat / tekort) van het open water, in m3 per dekade")
    t.font = Font(name=FONT, bold=True, size=12)
    r += 2
    for klasse, peil in (("peilbeheerd", True), ("niet peilbeheerd", False)):
        d = ow[ow["klasse"] == klasse].set_index("dekade").reindex(dekaden)
        if float(d["oppervlak_m2"].iloc[0]) <= 0:
            wo.cell(row=r, column=1, value=f"Open water {klasse}: geen oppervlak, geen ontleding.").font = Font(name=FONT, italic=True)
            r += 2
            continue
        sel = tl[tl["beheer"].str.endswith(" + peil") == peil].groupby("dekade").sum(numeric_only=True).reindex(dekaden, fill_value=0.0)
        opp = float(d["oppervlak_m2"].iloc[0])
        c = wo.cell(row=r, column=1, value=f"Open water {klasse} - oppervlak {opp:,.0f} m2")
        c.font = Font(name=FONT, bold=True, size=12)
        koppen = ["dekade", "Tekort watervlak (neerslag + kwel vs. verdamping + wegzijging)",
                  "Onttrekking beregening (aanvoer opp)", "Onttrekking peilaanvulling land (zone 2)",
                  "Verrekening binnen de dekade (overschot watervlak en afvoer land)", "Extern (inlaat / tekort)",
                  "Controle: onttrekking in open-watermodel - (beregening + peilaanvulling)"]
        _kop(wo, r + 1, koppen)
        eerste = r + 2
        for i, dk in enumerate(dekaden):
            rr = eerste + i
            waarden = [dk, float(d["tekort_watervlak_m3"].loc[dk]), float(sel["aanvoer_opp_m3"].loc[dk]),
                       float(sel["aanvoer_peil_m3"].loc[dk]), None, float(d["extern_m3"].loc[dk]),
                       float(d["onttrekking_land_m3"].loc[dk]) - float(sel["aanvoer_opp_m3"].loc[dk]) - float(sel["aanvoer_peil_m3"].loc[dk])]
            for j, v in enumerate(waarden):
                cel = wo.cell(row=rr, column=1 + j, value=v)
                cel.font = Font(name=FONT)
                cel.number_format = "0" if j == 0 else "#,##0"
            e = wo.cell(row=rr, column=5, value=f"=F{rr}-B{rr}-C{rr}-D{rr}")
            e.font = Font(name=FONT); e.number_format = "#,##0"
        laatste = eerste + N_DEKADEN - 1
        jr = laatste + 1
        wo.cell(row=jr, column=1, value="Jaar").font = Font(name=FONT, bold=True)
        for j in range(2, 8):
            kol = L(j)
            cel = wo.cell(row=jr, column=j, value=f"=SUM({kol}{eerste}:{kol}{laatste})")
            cel.font = Font(name=FONT, bold=True); cel.number_format = "#,##0"
        for j in range(1, 8):
            wo.cell(row=jr, column=j).fill = TOT
        zr = jr + 1
        wo.cell(row=zr, column=1, value="Zomerhalfjaar (dekade 10-27)").font = Font(name=FONT, bold=True)
        z0, z1 = eerste + 9, eerste + 26
        for j in range(2, 8):
            kol = L(j)
            cel = wo.cell(row=zr, column=j, value=f"=SUM({kol}{z0}:{kol}{z1})")
            cel.font = Font(name=FONT, bold=True); cel.number_format = "#,##0"
        r = zr + 3
    notitie = ["Het tekort watervlak is de berekening van de peilhandhaving van het open water alleen (watervlak, per dekade, zonder voorraad).",
               "De onttrekking voor het land (beregening uit oppervlaktewater en peilaanvulling van zone 2) komt daar bovenop.",
               "De verrekening is negatief: in dekades waarin het watervlak een overschot heeft of het land afvoert, wordt de vraag daarmee gedekt.",
               "De controlekolom moet 0 zijn; is dat niet zo, dan gebruikt het land een ander bakje (ow_fallback_andere_klasse = 1) en is de verdeling indicatief."]
    for i, tekst in enumerate(notitie):
        wo.cell(row=r + i, column=1, value=tekst).font = Font(name=FONT, italic=True, color="808080")
    wo.freeze_panes = "B1"
    wo.column_dimensions["A"].width = 30
    for j in range(2, 8):
        wo.column_dimensions[L(j)].width = 24


def schrijf_uitvoer_excel(uitvoer, pad: str) -> str:
    wb = Workbook()
    ws = wb.active
    ws.title = "Regio_per_dekade"
    rd = regio_per_dekade(uitvoer)

    # ---- blad 1: regio per dekade ----------------------------------------
    koppen = ["dekade", "Prec", "EPot (meteo)", "EPot (crop)", "EAct", "Kwel", "Wegzijging",
              "Aanvoer opp", "Aanvoer GW", "Afvoer land", "Peilaanvulling land (zone 2)", "Afvoer regio", "Extern (open water)",
              "Peilbeheer netto (LHM-zin, negatief = overschot)"]
    eenheden = ["-", "mm/dekade", "mm/dekade", "mm/dekade", "mm/dekade", "mm/dekade", "mm/dekade",
                "m3/dekade", "m3/dekade", "m3/dekade", "m3/dekade", "m3/dekade", "m3/dekade", "m3/dekade"]
    n_kol = len(koppen)
    _kop(ws, 1, koppen)
    _kop(ws, 2, eenheden)
    for i, rij in enumerate(rd.itertuples(index=False)):
        r = 3 + i
        for j, w in enumerate(rij):
            c = ws.cell(row=r, column=1 + j, value=float(w) if j else int(w))
            c.font = Font(name=FONT)
            c.number_format = "0" if j == 0 else ("#,##0" if j >= 7 else "0.00")
    eerste, laatste = 3, 2 + N_DEKADEN
    rt = laatste + 1
    ws.cell(row=rt, column=1, value="Jaar").font = Font(name=FONT, bold=True)
    for j in range(2, n_kol + 1):
        kol = L(j)
        c = ws.cell(row=rt, column=j, value=f"=SUM({kol}{eerste}:{kol}{laatste})")
        c.font = Font(name=FONT, bold=True)
        c.number_format = "#,##0" if j >= 8 else "0.0"
    for j in range(1, n_kol + 1):
        ws.cell(row=rt, column=j).fill = TOT
    ws.freeze_panes = "B3"
    ws.column_dimensions["A"].width = 8
    for j in range(2, n_kol + 1):
        ws.column_dimensions[L(j)].width = 15
    ws.row_dimensions[1].height = 22

    # ---- blad 2: profielen ---------------------------------------------------
    wp = wb.create_sheet("Profielen")
    pr = uitvoer.profielen.reset_index(drop=True)
    tl = uitvoer.tijd_lang
    aanv = tl.pivot(index="profiel_id", columns="dekade", values="water_aangevoerd_m3").reindex(pr["profiel_id"])
    afv = tl.pivot(index="profiel_id", columns="dekade", values="water_afgevoerd_m3").reindex(pr["profiel_id"])
    n_meta = 6                                        # id, bodemtype, landgebruik, beheer, m2, (leeg)
    k_oppervlak = 5
    k_jaar_aanv, k_jaar_afv = 6, 7
    k_aanv0 = 8                                       # eerste aanvoerkolom
    k_afv0 = k_aanv0 + N_DEKADEN                      # eerste afvoerkolom
    kop1 = ["profiel", "bodemtype", "landgebruik", "beheer (bron)", "oppervlak", "Aanvoer jaar", "Afvoer jaar"] \
        + [f"Aanvoer d{d}" for d in range(1, N_DEKADEN + 1)] + [f"Afvoer d{d}" for d in range(1, N_DEKADEN + 1)]
    kop2 = ["", "", "", "", "m2", "m3/jaar", "m3/jaar"] + ["m3/dekade"] * (2 * N_DEKADEN)
    _kop(wp, 1, kop1)
    _kop(wp, 2, kop2)
    for i, rij in pr.iterrows():
        r = 3 + i
        waarden = [rij["profiel_id"], rij["bodemtype"], rij["landgebruik"], rij["beheer"], float(rij["area_m2"])]
        for j, w in enumerate(waarden):
            c = wp.cell(row=r, column=1 + j, value=w)
            c.font = Font(name=FONT)
            if j == 4:
                c.number_format = "#,##0.0"
        a1, a2 = L(k_aanv0), L(k_aanv0 + N_DEKADEN - 1)
        b1, b2 = L(k_afv0), L(k_afv0 + N_DEKADEN - 1)
        wp.cell(row=r, column=k_jaar_aanv, value=f"=SUM({a1}{r}:{a2}{r})")
        wp.cell(row=r, column=k_jaar_afv, value=f"=SUM({b1}{r}:{b2}{r})")
        for d in range(N_DEKADEN):
            wp.cell(row=r, column=k_aanv0 + d, value=float(aanv.iloc[i, d]))
            wp.cell(row=r, column=k_afv0 + d, value=float(afv.iloc[i, d]))
        for k in range(k_jaar_aanv, k_afv0 + N_DEKADEN):
            c = wp.cell(row=r, column=k)
            c.font = Font(name=FONT)
            c.number_format = "#,##0"
    p_eerste, p_laatste = 3, 2 + len(pr)
    p_tot = p_laatste + 1
    wp.cell(row=p_tot, column=1, value="Totaal").font = Font(name=FONT, bold=True)
    for k in [k_oppervlak] + list(range(k_jaar_aanv, k_afv0 + N_DEKADEN)):
        kol = L(k)
        c = wp.cell(row=p_tot, column=k, value=f"=SUM({kol}{p_eerste}:{kol}{p_laatste})")
        c.font = Font(name=FONT, bold=True)
        c.number_format = "#,##0" if k == k_oppervlak else "#,##0"
    for k in range(1, k_afv0 + N_DEKADEN):
        wp.cell(row=p_tot, column=k).fill = TOT
    wp.freeze_panes = "F3"
    wp.auto_filter.ref = f"A2:{L(k_afv0 + N_DEKADEN - 1)}{p_laatste}"
    wp.column_dimensions["A"].width = 44
    wp.column_dimensions["B"].width = 14
    wp.column_dimensions["C"].width = 26
    wp.column_dimensions["D"].width = 13
    wp.column_dimensions["E"].width = 11
    for k in range(k_jaar_aanv, k_afv0 + N_DEKADEN):
        wp.column_dimensions[L(k)].width = 12

    if uitvoer.openwater is not None:
        _schrijf_openwater(wb, uitvoer)
        _schrijf_extern_ontleding(wb, uitvoer)

    # ---- blad 3: lees mij + controle -----------------------------------------
    wl = wb.create_sheet("Lees mij", 0)
    kz = uitvoer.keuzes or {}
    regels = [
        ("Uitvoer regionale waterbalans", None),
        ("", None),
        ("Landgebruiksscenario", kz.get("landgebruik_scenario", "")),
        ("Regio", kz.get("regio", "")),
        ("Scenario neerslag", kz.get("neerslag", "")),
        ("Scenario potentiele verdamping", kz.get("potverdamping", "")),
        ("Scenario kwel", kz.get("kwel", "")),
        ("Scenario wegzijging", kz.get("wegzijging", "")),
        ("Afregeling per regio", _afregeling_tekst(kz)),
        ("Aantal profielen doorgerekend", len(pr)),
        ("Oppervlak doorgerekend (m2)", float(pr["area_m2"].sum())),
        ("Oppervlak uitgesloten (m2)", float(uitvoer.uitgesloten["oppervlak_m2"].sum())),
        ("", None),
        ("Blad Regio_per_dekade", "Prec, EPot (meteo), EPot (crop = EPot x Kc), EAct, Kwel en Wegzijging in mm/dekade; "
                                  "Aanvoer opp, Aanvoer GW, Afvoer en Peilaanvulling land (zone 2) in m3/dekade."),
        ("  mm/dekade", "Prec, EPot (crop) en EAct zijn oppervlakte-gewogen gemiddelden over de doorgerekende profielen "
                         "(totaal m3 / totaal oppervlak). EPot (meteo), Kwel en Wegzijging zijn de ingevoerde reeksen."),
        ("  Wegzijging", "Negatief getal (uitstroom), zoals in de invoer."),
        ("  Aanvoer / Afvoer", "Aanvoer opp = beregening uit oppervlaktewater (beregend_opp, ook met peil); Aanvoer GW = beregening "
                              "uit grondwater (beregend_gw, ook met peil); Peilaanvulling land (zone 2) = water uit oppervlaktewater dat de grondwaterzone van het land "
                              "aanvult bij peilbeheer ('... + peil'); dit is NIET de peilhandhaving van het open water zelf (zie blad Extern_ontleding); Afvoer land = water afgevoerd uit de landprofielen. "
                              "Alle als som over de profielen. Totale aanvoer uit oppervlaktewater = Aanvoer opp + Peilaanvulling land. "
                              "Afvoer regio = afvoer uit het open water (is gelijk aan Afvoer land als er geen open water is "
                              "doorgerekend); Extern (open water) = water van buiten de regio dat nodig is omdat het open water "
                              "de aanvoer niet kan leveren (peilbeheerd: inlaat; niet peilbeheerd: tekort). "
                              "Peilbeheer netto (LHM-zin) = (verdamping + wegzijging - neerslag - kwel) op het peilbeheerde watervlak, niet naar 0 afgekapt, "
                              "plus Peilaanvulling land (zone 2); positief = tekort, negatief = overschot. Rapportagereeks voor de vergelijking met "
                              "LHM vraag_peilbeheer; de modelrekening is er niet door veranderd (zie documentatie/peilbeheer-netto-lhm.md)."),
        ("Blad Open_water", "Per open-waterbakje (peilbeheerd, niet peilbeheerd) de balans per dekade in m3: neerslag, kwel, "
                            "instroom (afvoer van de landprofielen), verdamping (potentieel = Makkink x factor, werkelijk), wegzijging, "
                            "onttrekking voor beregening/peilaanvulling van het land, extern, afvoer en voorraad. Het peilbeheerde "
                            "bakje houdt zijn peil (voorraad blijft gelijk), het niet-peilbeheerde kan leeglopen."),
        ("Blad Profielen", "Per profiel het oppervlak (m2) en per dekade aanvoer en afvoer in m3/dekade, plus jaartotalen. "
                           "De kolom beheer geeft de bron van de aanvoer (opp of GW). Filter met de pijltjes in de kopregel."),
        ("", None),
        ("Controle: totale aanvoer opp + GW + peil (Regio - Profielen), m3",
         f'=Regio_per_dekade!H{rt}+Regio_per_dekade!I{rt}+Regio_per_dekade!K{rt}-Profielen!{L(k_jaar_aanv)}{p_tot}'),
        ("Controle: afvoer land (Regio - Profielen), m3", f"=Regio_per_dekade!J{rt}-Profielen!{L(k_jaar_afv)}{p_tot}"),
    ]
    if uitvoer.openwater is not None:
        regels.append(("Controle: grootste balansresidu open water (m3 per dekade)",
                       float(uitvoer.openwater["balans_residu_m3"].abs().max())))
    for i, (a, b) in enumerate(regels, start=1):
        ca = wl.cell(row=i, column=1, value=a)
        ca.font = Font(name=FONT, bold=(i == 1 or a.startswith("Blad") or a.startswith("Controle")))
        if i == 1:
            ca.font = Font(name=FONT, bold=True, size=13)
        if b is not None:
            cb = wl.cell(row=i, column=2, value=b)
            cb.font = Font(name=FONT)
            cb.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(b, float):
                cb.number_format = "#,##0.0"
            if isinstance(b, str) and b.startswith("="):
                cb.number_format = "0.0"
        ca.alignment = Alignment(vertical="top")
    wl.column_dimensions["A"].width = 42
    wl.column_dimensions["B"].width = 90

    wb.save(pad)
    return pad
