# -*- coding: utf-8 -*-
"""
Open water als eigen bakje in de regionale waterbalans (ontwerp 1 dec 2026).

Per regio twee open-waterreservoirs, elk met het oppervlak (m2) van de rijen met landgebruik 'Open water'
in de Landgebruik-tabel:

  * peilbeheerd      : beheervormen met het achtervoegsel ' + peil'
  * niet-peilbeheerd : alle andere beheervormen

Koppeling met het land (eenrichtingsverkeer, na het doorrekenen van de landprofielen):
  * De afvoer van de landprofielen stroomt naar het open water van dezelfde soort: profielen met
    ' + peil' naar het peilbeheerde open water, de overige naar het niet-peilbeheerde.
  * De aanvoer uit oppervlaktewater (beregening 'beregend_opp' en peilaanvulling 'aanvoer_peil') wordt
    onttrokken aan het open water van dezelfde soort. Beregening uit grondwater ('beregend_gw') niet.
  * Er is GEEN terugkoppeling naar de landprofielen: de beregening wordt niet beperkt als het open water
    leeg is. Wat het open water niet kan leveren, staat als 'extern' (water van buiten de regio).

Balans per dekade (alles in m3; mm x oppervlak / 1000):
  IN  = neerslag op open water + kwel + afvoer van het land
  UIT = verdamping + wegzijging + onttrekking voor het land + afvoer (overstort) + verandering voorraad

  Niet-peilbeheerd : voorraad 0..smax (smax = diepte_niet_peil_mm x oppervlak). Volgorde in de dekade:
                     voorraad + IN -> onttrekking voor het land (tekort = extern) -> verdamping (beperkt tot wat er
                     is: de verdamping is de verliesterm) -> wegzijging (idem) -> overstort boven smax.
                     Het bakje kan dus leeglopen.
  Peilbeheerd      : de voorraad blijft constant (peil op niveau). Verdamping, wegzijging en onttrekking gaan
                     altijd volledig door. Is het saldo positief, dan is het de afvoer; is het negatief, dan komt
                     het tekort als inlaat uit extern water.
  Oppervlak 0      : geen open water van die soort; de landafvoer gaat ongewijzigd door en de aanvoer is extern
                     (dus precies het gedrag van voor de invoering van het open water). Met de schakelaar
                     ow_fallback_andere_klasse = 1 (blad Algemeen) gebruikt dat land het open water van de andere soort.

Verdamping open water = potentiele verdamping (Makkink) x ow_verdampingsfactor (blad Algemeen).
Chloride in het open water wordt in deze eerste versie niet bijgehouden.
"""
import numpy as np
import pandas as pd

KLASSEN = ("peilbeheerd", "niet peilbeheerd")
BLAD_OPENWATER = "OpenWater"
OPENWATER_PARAMETERS = ("verdampingsfactor", "diepte_niet_peil_mm", "s0_niet_peil_fractie")
REKENWIJZE_OPENWATER = "open water"

KOLOMMEN = ["klasse", "dekade", "oppervlak_m2", "neerslag_m3", "kwel_m3", "instroom_land_m3",
            "verdamping_pot_m3", "verdamping_m3", "wegzijging_m3", "onttrekking_land_m3",
            "extern_m3", "afvoer_m3", "voorraad_begin_m3", "voorraad_eind_m3", "balans_residu_m3",
            "tekort_watervlak_m3"]


def lees_openwater_parameters(excel_pad: str) -> dict:
    """Open-waterparameters uit blad Algemeen (kolommen parameter | waarde), rijen
    ow_verdampingsfactor, ow_diepte_niet_peil_mm en ow_s0_niet_peil_fractie.
    Bestaat er een blad OpenWater (oudere werkwijze, rijen zonder ow_-voorvoegsel), dan geldt dat blad."""
    namen = pd.ExcelFile(excel_pad).sheet_names
    if BLAD_OPENWATER in namen:
        df, voorvoegsel, blad = pd.read_excel(excel_pad, sheet_name=BLAD_OPENWATER), "", BLAD_OPENWATER
    else:
        df, voorvoegsel, blad = pd.read_excel(excel_pad, sheet_name="Algemeen"), "ow_", "Algemeen"
    par = df.set_index("parameter")["waarde"]
    ontbreekt = [voorvoegsel + p for p in OPENWATER_PARAMETERS if voorvoegsel + p not in par.index]
    if ontbreekt:
        raise KeyError(
            f"Er is open water in de landgebruikstabel, maar blad {blad} mist de parameter(s) {ontbreekt}. "
            f"Voeg ze toe als rijen (kolommen parameter | waarde) en zet in blad Gewas de rekenwijze van "
            f"'Open water' op '{REKENWIJZE_OPENWATER}'.")
    uit = {}
    for p in OPENWATER_PARAMETERS:
        try:
            uit[p] = float(par[voorvoegsel + p])
        except (TypeError, ValueError):
            raise ValueError(f"Blad {blad}, parameter '{voorvoegsel + p}' moet een getal zijn, "
                             f"staat {par[voorvoegsel + p]!r}.") from None
    if uit["verdampingsfactor"] < 0 or uit["diepte_niet_peil_mm"] < 0 or not 0 <= uit["s0_niet_peil_fractie"] <= 1:
        raise ValueError(f"Blad {blad}: verdampingsfactor en diepte moeten >= 0 zijn, "
                         "s0_niet_peil_fractie tussen 0 en 1.")
    return uit


def _reken_klasse(klasse, oppervlak_m2, par, neerslag_mm, epot_mm, kwel_mm, wegzijging_mm,
                  instroom_m3, vraag_m3):
    """Eén klasse over 36 dekaden. Alle invoer in numpy-arrays; retourneert DataFrame (KOLOMMEN)."""
    n = len(neerslag_mm)
    f = oppervlak_m2 / 1000.0
    P = neerslag_mm * f
    K = kwel_mm * f
    Epot = epot_mm * par["verdampingsfactor"] * f
    W = -wegzijging_mm * f                         # positief getal (uitstroom)
    rij = {k: np.zeros(n) for k in KOLOMMEN if k not in ("klasse", "dekade", "oppervlak_m2")}
    # tekort_watervlak_m3 = max(0, potentiële verdamping + wegzijging - neerslag - kwel) per dekade: wat het watervlak
    # ZELF tekort komt, zonder land (geen onttrekking, geen afvoer van het land, geen berging). Bij het peilbeheerde
    # bakje is dit de "sigarendoos-berekening" van de peilhandhaving.
    if oppervlak_m2 > 0:
        rij["tekort_watervlak_m3"] = np.maximum(0.0, Epot + W - P - K)
    if oppervlak_m2 <= 0:
        # geen open water: land-afvoer gaat door, aanvoer is extern
        rij["instroom_land_m3"] = instroom_m3.copy()
        rij["afvoer_m3"] = instroom_m3.copy()
        rij["extern_m3"] = vraag_m3.copy()
    elif klasse == "peilbeheerd":
        s = 0.0                                    # voorraad constant = streefpeil; hier als verschil t.o.v. streefpeil (0)
        saldo = P + K + instroom_m3 - Epot - W - vraag_m3
        rij.update(neerslag_m3=P, kwel_m3=K, instroom_land_m3=instroom_m3.copy(), verdamping_pot_m3=Epot,
                   verdamping_m3=Epot.copy(), wegzijging_m3=W, onttrekking_land_m3=vraag_m3.copy(),
                   extern_m3=np.maximum(0.0, -saldo), afvoer_m3=np.maximum(0.0, saldo))
        rij["voorraad_begin_m3"] = np.full(n, s)
        rij["voorraad_eind_m3"] = np.full(n, s)
    else:
        smax = par["diepte_niet_peil_mm"] * f
        v = par["s0_niet_peil_fractie"] * smax
        for t in range(n):
            rij["voorraad_begin_m3"][t] = v
            beschikbaar = v + P[t] + K[t] + instroom_m3[t]
            u = min(vraag_m3[t], beschikbaar)
            beschikbaar -= u
            e = min(Epot[t], beschikbaar)
            beschikbaar -= e
            w = min(W[t], beschikbaar)
            beschikbaar -= w
            over = max(0.0, beschikbaar - smax)
            v = beschikbaar - over
            rij["neerslag_m3"][t], rij["kwel_m3"][t], rij["instroom_land_m3"][t] = P[t], K[t], instroom_m3[t]
            rij["verdamping_pot_m3"][t], rij["verdamping_m3"][t], rij["wegzijging_m3"][t] = Epot[t], e, w
            rij["onttrekking_land_m3"][t] = u
            rij["extern_m3"][t] = vraag_m3[t] - u
            rij["afvoer_m3"][t] = over
            rij["voorraad_eind_m3"][t] = v
    # balans: IN + begin = UIT + eind   (extern gaat rechtstreeks naar het land en telt dus niet mee)
    inn = rij["neerslag_m3"] + rij["kwel_m3"] + rij["instroom_land_m3"]
    uit = rij["verdamping_m3"] + rij["wegzijging_m3"] + rij["onttrekking_land_m3"] + rij["afvoer_m3"]
    if klasse == "peilbeheerd" and oppervlak_m2 > 0:
        inn = inn + rij["extern_m3"]               # inlaat vult het peilbeheerde bakje aan
    if oppervlak_m2 <= 0:
        rij["balans_residu_m3"] = np.zeros(n)
    else:
        rij["balans_residu_m3"] = inn + rij["voorraad_begin_m3"] - uit - rij["voorraad_eind_m3"]
    df = pd.DataFrame(rij)
    df.insert(0, "oppervlak_m2", oppervlak_m2)
    df.insert(0, "dekade", np.arange(1, n + 1))
    df.insert(0, "klasse", klasse)
    return df[KOLOMMEN]


def reken_openwater(par, oppervlakken, tijd_lang, neerslag, epot, kwel, wegzijging, fallback_andere_klasse=False):
    """Reken beide open-waterbakjes van één regio.

    par          : dict uit lees_openwater_parameters
    oppervlakken : {'peilbeheerd': m2, 'niet peilbeheerd': m2}
    tijd_lang    : RegioUitvoer.tijd_lang (kolom 'beheer' bepaalt de klasse van het land-profiel)
    neerslag, epot, kwel, wegzijging : pd.Series, mm per dekade (36)
    """
    uit = []
    peil_masker = tijd_lang["beheer"].str.endswith(" + peil")
    stromen = {}
    for klasse in KLASSEN:
        deel = tijd_lang[peil_masker] if klasse == "peilbeheerd" else tijd_lang[~peil_masker]
        per_dekade = deel.groupby("dekade")[["water_afgevoerd_m3", "aanvoer_opp_m3", "aanvoer_peil_m3"]].sum()
        per_dekade = per_dekade.reindex(range(1, len(neerslag) + 1), fill_value=0.0)
        stromen[klasse] = (per_dekade["water_afgevoerd_m3"].to_numpy(float),
                           (per_dekade["aanvoer_opp_m3"] + per_dekade["aanvoer_peil_m3"]).to_numpy(float))
    if fallback_andere_klasse:
        # Heeft een soort geen eigen open water maar de andere soort wel, dan gebruikt het land van die soort het
        # open water van de andere soort (afvoer erin, onttrekking eruit) in plaats van rechtstreeks extern.
        opp = {k: float(oppervlakken.get(k, 0.0)) for k in KLASSEN}
        for k, anders in (("peilbeheerd", "niet peilbeheerd"), ("niet peilbeheerd", "peilbeheerd")):
            if opp[k] <= 0 and opp[anders] > 0:
                stromen[anders] = (stromen[anders][0] + stromen[k][0], stromen[anders][1] + stromen[k][1])
                stromen[k] = (np.zeros_like(stromen[k][0]), np.zeros_like(stromen[k][1]))
    for klasse in KLASSEN:
        instroom, vraag = stromen[klasse]
        uit.append(_reken_klasse(klasse, float(oppervlakken.get(klasse, 0.0)), par,
                                 neerslag.to_numpy(float), epot.to_numpy(float),
                                 kwel.to_numpy(float), wegzijging.to_numpy(float), instroom, vraag))
    return pd.concat(uit, ignore_index=True)


def peilbeheer_netto_per_dekade(openwater, tijd_lang, n_dekaden=36):
    """Netto peilbeheer per dekade in m3, in de zin van de LHM-reeks `vraag_peilbeheer` (toegevoegd 18 dec 2026).

    netto = (verdamping + wegzijging - neerslag - kwel) op het peilbeheerde watervlak, NIET naar 0 afgekapt,
            + peilaanvulling van het land (aanvoer_peil van de profielen met ' + peil').
    Positief = tekort (vraag aan water van buiten of uit overschot), negatief = overschot dat overblijft nadat het
    tekort is gedekt. Het is een rapportagegrootheid: het model rekent verder zoals voorheen (de inlaat `extern` en
    de `afvoer` van het open water veranderen niet) en de afvoer van het land telt hier niet mee. Beregening uit
    oppervlaktewater zit er niet in (die staat apart, net als in LHM). Zonder peilbeheerd open water blijft alleen
    de peilaanvulling van het land over.
    Retourneert een numpy-array met n_dekaden waarden."""
    dekaden = range(1, n_dekaden + 1)
    land = (tijd_lang[tijd_lang["beheer"].str.endswith(" + peil")].groupby("dekade")["aanvoer_peil_m3"].sum()
            .reindex(dekaden, fill_value=0.0).to_numpy(float))
    water = np.zeros(n_dekaden)
    if openwater is not None:
        o = openwater[openwater["klasse"] == "peilbeheerd"].sort_values("dekade")
        if len(o) == n_dekaden and float(o["oppervlak_m2"].iloc[0]) > 0:
            water = (o["verdamping_pot_m3"] + o["wegzijging_m3"] - o["neerslag_m3"] - o["kwel_m3"]).to_numpy(float)
    return water + land
