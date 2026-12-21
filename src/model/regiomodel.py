# -*- coding: utf-8 -*-
"""
Regiomodel: bouwt uit de platte invoertabellen (Excel) per rij een bodemprofiel
(Onbeheerd-, Beheerd-, OnbeheerdPeil- of BeheerdPeilProfiel uit bodemprofielen.py), rekent ze allemaal
door en telt de uitkomsten op.

Uitgangspunt (ontwerp 13 nov 2026): geen gewasmix per profiel, maar een
parallel profiel voor elke combinatie van landgebruik x bodemtype x beheer. Het
oppervlak (m2) per profiel beschrijft de gewassamenstelling van de regio. Elk
profiel heeft dus precies één gewas (= één Kc-kolom).

Invoer uit het Excel-bestand (bladnamen):
  Landgebruik   platte tabel: scenario | regio | bodemtype | landgebruik | beheer | oppervlak_m2
               (mag de volledige grid bevatten; rijen met 0 m2 worden overgeslagen)
               Alternatief: geef landgebruik_pad op (LandgebruiksOppervlaktes_peil.xlsx); dan worden de
               bladen Landgebruik_basecase (scenario 'baseline') en Landgebruik_scenario (scenario
               'scenario') gelezen. Beide bladen bevatten alleen de regio die in Landgebruik_UI is gekozen.
  Bodem         per bodemtype: beschikbaar vocht (mm/m), smax2, max. capillaire opstijging
  Gewas         per landgebruik: rekenwijze (bodemprofiel/uitgesloten), worteldiepte (m),
                kritische chloride (mg/l)
  Beheer        per beheervorm: chloride beregenings-/spoelwater, doorspoeling_cap; voor de
                peil-vormen: chloride_peilwater_mg_per_l en streefpeil_fractie (zie hieronder)
  Algemeen      parameters voor alle profielen (fracties, beginconcentraties, ...)
  Kc_vector     Kc per dekade, één kolom per landgebruik (kolomnaam = landgebruik)
  Neerslag, Potverdamping, Kwel, Wegzijging
                tijdreeksen, kolom per scenario (zie lees_tijdreeks)

Wortelzone: smax1 = beschikbaar vocht (mm/m) x worteldiepte (m); beginvoorraad
s0_1 = s0_1_fractie x smax1 en s0_2 = s0_2_fractie x smax2.

Eenheden: het model rekent in mm PER DEKADE. Reeksen die in Excel in mm/dag
(gemiddelde over de dekade) staan, worden bij het inlezen vermenigvuldigd met
het aantal dagen van de dekade (zie dagen_per_dekade).

Rekenwijze 'uitgesloten' (Verhard oppervlak/kale grond, Glastuinbouw): die rijen worden NIET
doorgerekend; hun oppervlak wordt wel gerapporteerd (RegioUitvoer.uitgesloten).
Rekenwijze 'open water' (landgebruik Open water): twee bakjes per regio (peilbeheerd en niet
peilbeheerd), gekoppeld aan de afvoer en aanvoer van het land; zie openwater.py en blad OpenWater.

Nu nog één kwel- en één wegzijgingsscenario voor alle profielen van de regio;
kwel/wegzijging per bodemtype is een voorziene uitbreiding (hoort bij het
profiel, niet bij de regio).
"""
import calendar
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from openwater import (reken_openwater, lees_openwater_parameters, REKENWIJZE_OPENWATER)
from bodemprofielen import (OnbeheerdProfiel, BeheerdProfiel, OnbeheerdPeilProfiel, BeheerdPeilProfiel,
                            N_DEKADEN)

BLADEN_LANDGEBRUIK = "Landgebruik"
BLAD_BASECASE = "Landgebruik_basecase"      # scenario 'baseline'
BLAD_SCENARIO = "Landgebruik_scenario"      # scenario 'scenario'
LANDGEBRUIK_KOLOMMEN = ["scenario", "regio", "bodemtype", "landgebruik", "beheer", "oppervlak_m2"]


def lees_landgebruik_peil(landgebruik_pad: str) -> pd.DataFrame:
    """Lees de bladen Landgebruik_basecase en Landgebruik_scenario uit LandgebruiksOppervlaktes_peil.xlsx
    en voeg ze samen tot een tabel met de kolommen van blad Landgebruik.

    De bladen bevatten formules naar Landgebruik_UI en bevatten één regio (de regio die in cel A1 van
    Landgebruik_UI is gekozen). Excel (of LibreOffice) moet het bestand na de laatste wijziging hebben
    opgeslagen, anders ontbreken de berekende waarden."""
    delen = []
    for blad in (BLAD_BASECASE, BLAD_SCENARIO):
        df = pd.read_excel(landgebruik_pad, sheet_name=blad)
        ontbreekt = [k for k in LANDGEBRUIK_KOLOMMEN if k not in df.columns]
        if ontbreekt:
            raise KeyError(f"Blad {blad} mist de kolom(men) {ontbreekt}.")
        df = df[LANDGEBRUIK_KOLOMMEN]
        if df[LANDGEBRUIK_KOLOMMEN].isna().any().any():
            raise ValueError(f"Blad {blad} bevat lege cellen: de formules hebben geen opgeslagen waarde. "
                             "Open het bestand in Excel, laat het doorrekenen en sla het op.")
        delen.append(df)
    lg = pd.concat(delen, ignore_index=True)
    return lg


# Beheervormen in de kolom 'beheer' van blad Landgebruik en in blad Beheer.
# Beregende profielen rekenen identiek; alleen de bron van het aangevoerde
# water verschilt (oppervlaktewater of grondwater) en wordt apart gerapporteerd.
NIET_BEHEERD = "niet beheerd"
BRON_PER_BEHEER = {"beregend_opp": "opp", "beregend_gw": "gw"}
EENHEDEN = ("mm/dag", "mm/dekade")

# Peilbeheer (zone 2 op streefpeil houden) kan bij elke basisvorm: zes beheervormen in totaal.
#   niet beheerd | beregend_opp | beregend_gw   en elk met het achtervoegsel " + peil".
# Beregeningsparameters (chloride beregenings-/spoelwater, doorspoeling_cap) komen uit de eigen rij van de
# beheervorm; staat daar geen getal (n.v.t./leeg), dan uit de rij van de basisvorm (terugval).
# chloride_peilwater_mg_per_l en streefpeil_fractie komen uit de rij van de peil-vorm zelf.
PEIL_SUFFIX = " + peil"
BASIS_BEHEERVORMEN = [NIET_BEHEERD] + list(BRON_PER_BEHEER)
BEHEERVORMEN = [b + s for b in BASIS_BEHEERVORMEN for s in ("", PEIL_SUFFIX)]


def ontleed_beheer(naam: str):
    """'beregend_opp + peil' -> ('beregend_opp', True); 'niet beheerd' -> ('niet beheerd', False)."""
    peil = naam.endswith(PEIL_SUFFIX)
    basis = naam[: -len(PEIL_SUFFIX)] if peil else naam
    return basis, peil


def dagen_per_dekade(schrikkeljaar: bool = False) -> pd.Series:
    """36 waarden: het aantal dagen van elke dekade (jan t/m dec)."""
    dagen_in_maand = [31, 29 if schrikkeljaar else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    dagen = []
    for n in dagen_in_maand:
        dagen += [10, 10, n - 20]
    return pd.Series(dagen, dtype=float)


def beschikbare_scenarios(excel_pad: str, blad: str) -> list:
    """Scenarionamen (kolomkoppen behalve 'dekade') in een tijdreeksblad."""
    kop = pd.read_excel(excel_pad, sheet_name=blad, header=0, nrows=0)
    return [k for k in kop.columns if k != "dekade"]


@lru_cache(maxsize=16)
def _lees_meerjarig(excel_pad: str, blad: str) -> pd.DataFrame:
    """Meerjarig tijdreeksblad (kolommen dekade, jaar, ..., één kolom per regio) één keer inlezen."""
    df = pd.read_excel(excel_pad, sheet_name=blad, header=0, skiprows=[1])
    if "jaar" not in df.columns:
        raise KeyError(f"Blad '{blad}' in {excel_pad} heeft geen kolom 'jaar': geen meerjarig bestand.")
    return df


def lees_tijdreeks(excel_pad: str, blad: str, scenario: str, eenheid: str,
                   dagen: pd.Series, jaar: Optional[int] = None) -> pd.Series:
    """Eén scenariokolom uit een tijdreeksblad, altijd als mm PER DEKADE.

    eenheid 'mm/dag' (gemiddelde per dag over de dekade) wordt vermenigvuldigd
    met het aantal dagen per dekade; 'mm/dekade' (som) blijft ongewijzigd.
    Rij 2 (notitierij) wordt overgeslagen, nrows=36 stopt vóór een eventuele
    totaalrij.
    """
    if eenheid not in EENHEDEN:
        raise ValueError(f"Onbekende eenheid '{eenheid}' voor blad '{blad}' (kies uit {EENHEDEN}).")
    namen = beschikbare_scenarios(excel_pad, blad)
    if scenario not in namen:
        raise KeyError(f"Scenario '{scenario}' bestaat niet in blad '{blad}'. Beschikbaar: {namen}")
    if jaar is None:
        df = pd.read_excel(excel_pad, sheet_name=blad, header=0, skiprows=[1], nrows=N_DEKADEN)
    else:
        # meerjarig bestand (kolommen dekade, jaar, ...): blok van 36 dekaden van het gekozen jaar
        alles = _lees_meerjarig(str(excel_pad), blad)
        df = alles[alles["jaar"] == jaar].sort_values("dekade").reset_index(drop=True)
        if len(df) != N_DEKADEN:
            raise ValueError(f"Blad '{blad}': jaar {jaar} heeft {len(df)} dekaden (verwacht {N_DEKADEN}).")
    reeks = df[scenario].astype(float)
    if reeks.isna().any():
        raise ValueError(f"Blad '{blad}', scenario '{scenario}': ontbrekende waarden in de tijdreeks.")
    if eenheid == "mm/dag":
        reeks = reeks * dagen
    reeks.name = f"{blad}:{scenario}"
    return reeks


@dataclass
class RegioUitvoer:
    """Resultaat van draai_regio().

    profielen   : één rij per doorgerekend profiel (meta, parameters, jaartotalen, balanscheck)
    tijd_lang   : lange tabel, één rij per profiel per dekade, in absolute eenheden
                  (m3 per dekade, mg per dekade); groeperen/optellen naar wens
    uitgesloten : oppervlak (m2) van rijen met rekenwijze 'uitgesloten', per landgebruik
    profielobjecten : {profiel_id: profielobject} voor detailinspectie (.results)
    tijdreeksen : meteo en kwel/wegzijging zoals gebruikt, mm per dekade (index dekade 1..36)
    keuzes      : dict met de gekozen scenario's (voor documentatie in de Excel-uitvoer)
    rijen_nul_overgeslagen : aantal rijen met 0 m2 dat is overgeslagen (de tabel mag de volledige grid bevatten)
    openwater   : None (geen open water in deze run) of lange tabel, per klasse (peilbeheerd / niet peilbeheerd)
                  en dekade, zie openwater.py; de regio-afvoer is dan de afvoer uit het open water
    """
    profielen: pd.DataFrame
    tijd_lang: pd.DataFrame
    uitgesloten: pd.DataFrame
    profielobjecten: dict
    tijdreeksen: Optional[pd.DataFrame] = None
    keuzes: Optional[dict] = None
    rijen_nul_overgeslagen: int = 0      # rijen met oppervlak 0 m2 in blad Landgebruik
    openwater: Optional[pd.DataFrame] = None

    def afvoer_regio_per_dekade(self) -> pd.Series:
        """Afvoer van de regio (m3 per dekade, index dekade 1..36): de afvoer uit het open water als dat is
        doorgerekend, anders de som van de profielafvoer."""
        if self.openwater is not None:
            return self.openwater.groupby("dekade")["afvoer_m3"].sum()
        return self.tijd_lang.groupby("dekade")["water_afgevoerd_m3"].sum()

    def balans_openwater_sluit(self, tol: float = 1e-6) -> bool:
        return True if self.openwater is None else bool(self.openwater["balans_residu_m3"].abs().max() < tol)

    def totaal_per_dekade(self, groeperen_op: Optional[list] = None) -> pd.DataFrame:
        """Tel de absolute tijdreeksen op over alle profielen (of per groep, bv.
        ['beheer'] of ['bodemtype', 'landgebruik'])."""
        waarden = ["neerslag_m3", "eta_m3", "tekort_vocht_m3", "water_afgevoerd_m3",
                   "water_aangevoerd_m3", "aanvoer_opp_m3", "aanvoer_gw_m3", "aanvoer_peil_m3", "zout_afgevoerd_mg"]
        sleutels = (groeperen_op or []) + ["dekade"]
        return self.tijd_lang.groupby(sleutels, sort=False)[waarden].sum()

    def balans_sluit(self) -> bool:
        return bool(self.profielen["balans_sluit"].all())


def _getal(rij, kolom, beheer):
    try:
        return float(rij[kolom])
    except (TypeError, ValueError):
        raise ValueError(f"Blad Beheer, rij '{beheer}': kolom '{kolom}' moet een getal zijn, staat {rij[kolom]!r}.") from None


def _beregeningsparameter(beheer, beheer_naam, basis, kolom):
    """Beregeningsparameter voor een beregende beheervorm.

    Eerst de eigen rij in blad Beheer (bv. 'beregend_opp + peil'); staat daar geen getal (n.v.t. of leeg),
    dan de rij van de basisvorm ('beregend_opp'). Voor de basisvorm zelf moet het een getal zijn."""
    eigen = beheer.loc[beheer_naam, kolom]
    try:
        if not pd.isna(eigen):
            return float(eigen)
    except (TypeError, ValueError):
        pass
    if beheer_naam == basis or basis not in beheer.index:
        raise ValueError(f"Blad Beheer, rij '{beheer_naam}': kolom '{kolom}' moet een getal zijn, staat {eigen!r}"
                         + ("" if beheer_naam == basis else f" (en rij '{basis}' ontbreekt om op terug te vallen)") + ".")
    return _getal(beheer.loc[basis], kolom, basis)


AFREGELING_BLAD = "Regio_afregeling"
AFREGELING_BESTAND = "afregeling_v2_LHM2018_netto.xlsx"   # naast de invoerwerkmap; gebruikt als het blad daar niet in staat
AFREGELING_KOLOMMEN = ("cap_factor", "streefpeil_fractie", "smax2_factor", "peil_weerstand_dagen", "bergingscoefficient_zone2")


def vind_afregeling(excel_pad: str) -> str:
    """Bestand met blad Regio_afregeling: de invoerwerkmap zelf, anders AFREGELING_BESTAND in dezelfde map."""
    with pd.ExcelFile(excel_pad) as werkmap:
        if AFREGELING_BLAD in werkmap.sheet_names:
            return str(excel_pad)
    los = Path(excel_pad).with_name(AFREGELING_BESTAND)
    if los.exists():
        return str(los)
    raise FileNotFoundError(f"Afregeling staat aan, maar {Path(excel_pad).name} heeft geen blad {AFREGELING_BLAD} en {los} bestaat niet. "
                            "Geef afregeling_pad mee, of zet de afregeling uit (afregeling=False of afregeling_gebruiken = 0).")


def lees_afregeling(pad: str, regio: str) -> dict:
    """Lees de afregelwaarden van één regio uit blad Regio_afregeling.

    Blad: één rij per regio, kolommen regio | afregelset | cap_factor | streefpeil_fractie | smax2_factor |
    peil_weerstand_dagen | bergingscoefficient_zone2 | toelichting (kolommen na de eerste zeven zijn vrij).
    Een lege of niet-numerieke cel (bijvoorbeeld 'n.v.t.') betekent: geen afregeling voor die parameter
    (standaard gedrag van het model). Geeft {} terug als de regio geen rij heeft; de aanroeper waarschuwt dan.
    Geeft anders een dict met de numerieke waarden en 'afregelset' (tekst, mag leeg zijn).
    """
    tabel = pd.read_excel(pad, sheet_name=AFREGELING_BLAD)
    tabel.columns = [str(c).strip() for c in tabel.columns]
    for kolom in ("regio",) + AFREGELING_KOLOMMEN:
        if kolom not in tabel.columns:
            raise KeyError(f"Blad {AFREGELING_BLAD} in {pad} mist de kolom '{kolom}'.")
    tabel = tabel.dropna(subset=["regio"])
    tabel["regio"] = tabel["regio"].astype(str).str.strip()
    if tabel["regio"].duplicated().any():
        dubbel = sorted(tabel.loc[tabel["regio"].duplicated(), "regio"].unique())
        raise ValueError(f"Blad {AFREGELING_BLAD}: regio {dubbel} komt meer dan één keer voor.")
    rij = tabel[tabel["regio"] == regio]
    if rij.empty:
        return {}
    rij = rij.iloc[0]
    uit = {"afregelset": "" if "afregelset" not in tabel.columns or pd.isna(rij.get("afregelset")) else str(rij["afregelset"])}
    grenzen = {"cap_factor": (0.0, None), "streefpeil_fractie": (0.0, 1.0), "smax2_factor": (0.0, None),
               "peil_weerstand_dagen": (-1.0, None), "bergingscoefficient_zone2": (0.0, None)}
    for kolom in AFREGELING_KOLOMMEN:
        w = pd.to_numeric(rij[kolom], errors="coerce")
        if pd.isna(w):
            continue
        w = float(w)
        lo, hi = grenzen[kolom]
        if kolom == "peil_weerstand_dagen":
            ok = w >= 0
        elif kolom == "streefpeil_fractie":
            ok = 0.0 < w <= 1.0
        else:
            ok = w > 0
        if not ok:
            raise ValueError(f"Blad {AFREGELING_BLAD}, regio {regio}: ongeldige waarde {w} voor {kolom}.")
        uit[kolom] = w
    return uit



ZOUT_SLEUTELS = ("c0_1", "c0_2", "chloride_kwelwater", "chloride_neerslag", "chloride_beregeningswater", "chloride_spoelwater",
                "chloride_peilwater", "doorspoeling_cap", "kritische_chloride")


def draai_regio(
    excel_pad: str,
    landgebruik_scenario: str,
    regio: str,
    scen_neerslag: str,
    scen_potverdamping: str,
    scen_kwel: str,
    scen_wegzijging: str,
    eenheid_neerslag: str = "mm/dag",
    eenheid_potverdamping: str = "mm/dag",
    eenheid_kwel: str = "mm/dekade",
    eenheid_wegzijging: str = "mm/dekade",
    schrikkeljaar: bool = False,
    landgebruik_df=None,
    landgebruik_pad: Optional[str] = None,
    cap_factor: float = 1.0,
    smax2_factor: float = 1.0,
    peil_weerstand_dagen: Optional[float] = None,
    kritische_fractie_override: Optional[float] = None,
    kc_factor: float = 1.0,
    bergingscoefficient: Optional[float] = None,
    streefpeil_fractie_override: Optional[float] = None,
    beregening_regel_override: Optional[str] = None,
    tijdreeks_pad: Optional[str] = None,
    jaar: Optional[int] = None,
    begin_voorraad: Optional[dict] = None,
    begin_ow_niet_peil_fractie: Optional[float] = None,
    afregeling: Optional[bool] = None,
    afregeling_pad: Optional[str] = None,
    zout: Optional[dict] = None,
    ow_fallback: Optional[bool] = None,
) -> RegioUitvoer:
    """Bouw alle profielen van één regio en landgebruiksscenario, reken ze door
    en geef de uitkomsten terug.

    ow_fallback : optioneel True/False; overschrijft de schakelaar ow_fallback_andere_klasse uit blad Algemeen (standaard None = zoals in de werkmap, 0).
           Bij True gebruikt land van een soort zonder eigen open water het open-waterbakje van de andere soort
           (zie documentatie/open-water-routering-fallback.md).
    zout : optioneel dict met chlorideparameters die de waarden uit de invoerwerkmap vervangen (standaard None = ongewijzigd).
           Sleutels (alle optioneel): c0_1, c0_2, chloride_kwelwater, chloride_neerslag (mg/l, blad Algemeen),
           chloride_beregeningswater, chloride_spoelwater (mg/l, blad Beheer), chloride_peilwater (mg/l, blad Beheer, peilvormen),
           doorspoeling_cap (mm/dekade, blad Beheer), kritische_chloride (mg/l, blad Gewas, alle gewassen).
           Bedoeld voor de zoutvoorbeeldrun (runs/run_zout_voorbeeld.py); een onbekende sleutel geeft een fout.

    Voor gevoeligheidsanalyses (de Excel-invoer blijft ongewijzigd; standaard geen effect):
      cap_factor                  : vermenigvuldigt max_capillaire_opstijging_mm_dekade van alle bodemtypen
      kritische_fractie_override  : vervangt kritische_fractie uit blad Algemeen (kritische grens zone 1 = smax1 x fractie); voor kalibratie
      kc_factor                   : vermenigvuldigt alle Kc-waarden (blad Kc_vector); voor kalibratie, standaard 1,0
      peil_weerstand_dagen        : weerstand c (dagen) van de uitwisseling open water -> zone 2 (Cauchy); vervangt `peil_weerstand_dagen` uit blad Algemeen;
                                    0 = geen vertraging (oude gedrag, standaard als de parameter niet in blad Algemeen staat)
      bergingscoefficient         : bergingscoefficient mu van zone 2 (-); vervangt `bergingscoefficient_zone2` uit blad Algemeen (standaard 0,1).
                                    De responstijd is tau = mu x c; per dekade wordt het deel 1 - exp(-dagen/tau) van het verschil met het streefpeil aangevuld
      smax2_factor                : vermenigvuldigt smax2_mm (bergingscapaciteit zone 2) van alle bodemtypen (standaard 1,0; voor kalibratie)
      beregening_regel_override : 'veldcapaciteit' of 'behoefte'; vervangt de schakelaar beregening_regel (blad Algemeen, 0/1)
      streefpeil_fractie_override : vervangt streefpeil_fractie van alle '+ peil'-beheervormen

    Afregeling per regio (optioneel; standaard uit):
      afregeling      : True/False; vervangt de schakelaar `afregeling_gebruiken` (blad Algemeen, 0/1; standaard 0 als de rij ontbreekt).
                        Bij aan worden uit blad Regio_afregeling de waarden van deze regio gelezen: cap_factor, streefpeil_fractie
                        (één waarde voor alle '+ peil'-beheervormen), smax2_factor, peil_weerstand_dagen en bergingscoefficient_zone2.
                        Lege cellen of 'n.v.t.' laten het standaardgedrag. Een expliciet meegegeven argument (cap_factor != 1,
                        smax2_factor != 1, streefpeil_fractie_override, peil_weerstand_dagen, bergingscoefficient) gaat voor op de tabel.
      afregeling_pad  : bestand met blad Regio_afregeling; standaard de werkmap excel_pad, of als het blad daar ontbreekt
                        AFREGELING_BESTAND (set v2) in dezelfde map (zie vind_afregeling)

    Meerjarige meteo (optioneel):
      tijdreeks_pad : Excel-bestand met de vier tijdreeksbladen in meerjarig formaat (kolommen dekade, jaar, datum, regio's);
                      standaard dezelfde werkmap als excel_pad
      jaar          : jaar waarvan het blok van 36 dekaden wordt gelezen; zet ook schrikkeljaar automatisch (calendar.isleap)
      begin_voorraad: {profiel_id: (s0_1, s0_2)} in mm; vervangt de beginvoorraden uit blad Algemeen voor die profielen
                      (voor aaneengesloten meerjarige runs: eindvoorraad van het vorige jaar). Chloride begint zoals in blad Algemeen.
      begin_ow_niet_peil_fractie : beginvulling van het niet-peilbeheerde open water als fractie van de maximale voorraad (0..1);
                      vervangt ow_s0_niet_peil_fractie uit blad Algemeen (eindvulling van het vorige jaar in een doorlopende run)
    """
    if zout:
        onbekend = [k_ for k_ in zout if k_ not in ZOUT_SLEUTELS]
        if onbekend:
            raise ValueError(f"onbekende zoutsleutel(s) {onbekend}; toegestaan: {ZOUT_SLEUTELS}")
    if kritische_fractie_override is not None and not (0.0 <= kritische_fractie_override <= 1.0):
        raise ValueError(f"kritische_fractie_override moet in [0, 1] liggen, kreeg {kritische_fractie_override}")
    if kc_factor <= 0:
        raise ValueError(f"kc_factor moet > 0 zijn, kreeg {kc_factor}")
    if smax2_factor <= 0:
        raise ValueError(f"smax2_factor moet > 0 zijn, kreeg {smax2_factor}")
    if cap_factor <= 0:
        raise ValueError(f"cap_factor moet > 0 zijn, kreeg {cap_factor}")
    if streefpeil_fractie_override is not None and not (0.0 < streefpeil_fractie_override <= 1.0):
        raise ValueError(f"streefpeil_fractie_override moet in (0, 1] liggen, kreeg {streefpeil_fractie_override}")
    if jaar is not None:
        schrikkeljaar = calendar.isleap(int(jaar))
    tpad = tijdreeks_pad if tijdreeks_pad is not None else excel_pad
    dagen = dagen_per_dekade(schrikkeljaar)

    # --- tabellen --------------------------------------------------------
    # landgebruik_df (optioneel): tabel met dezelfde kolommen als blad Landgebruik; als die is
    # meegegeven wordt blad Landgebruik in het Excel-bestand niet gelezen (gebruikt door de Dash-app).
    # landgebruik_pad (optioneel): LandgebruiksOppervlaktes_peil.xlsx; dan komen de basecase uit blad
    # Landgebruik_basecase (scenario 'baseline') en het scenario uit blad Landgebruik_scenario (scenario 'scenario').
    if landgebruik_df is not None:
        lg = landgebruik_df.copy()
    elif landgebruik_pad is not None:
        lg = lees_landgebruik_peil(landgebruik_pad)
    else:
        lg = pd.read_excel(excel_pad, sheet_name=BLADEN_LANDGEBRUIK)
    bodem = pd.read_excel(excel_pad, sheet_name="Bodem").set_index("bodemtype")
    gewas = pd.read_excel(excel_pad, sheet_name="Gewas").set_index("landgebruik")
    beheer = pd.read_excel(excel_pad, sheet_name="Beheer").set_index("beheer")
    alg = pd.read_excel(excel_pad, sheet_name="Algemeen").assign(parameter=lambda d: d["parameter"].astype(str).str.strip()).set_index("parameter")["waarde"]  # spaties rond parameternamen negeren
    kc = pd.read_excel(excel_pad, sheet_name="Kc_vector", header=0, skiprows=[1], nrows=N_DEKADEN)

    # --- afregeling per regio (blad Regio_afregeling), alleen als de schakelaar aan staat ---------------
    afr_aan = (float(alg.get("afregeling_gebruiken", 0) or 0) == 1) if afregeling is None else bool(afregeling)
    afr_toegepast = {"aan": afr_aan}
    if afr_aan:
        afr = lees_afregeling(str(afregeling_pad if afregeling_pad is not None else vind_afregeling(excel_pad)), regio)
        if not afr:
            import warnings
            warnings.warn(f"afregeling staat aan, maar blad {AFREGELING_BLAD} heeft geen rij voor {regio}: standaardwaarden gebruikt.")
        afr_toegepast["afregelset"] = afr.get("afregelset", "")
        if cap_factor == 1.0 and "cap_factor" in afr:
            cap_factor = afr["cap_factor"]
        if smax2_factor == 1.0 and "smax2_factor" in afr:
            smax2_factor = afr["smax2_factor"]
        if streefpeil_fractie_override is None and "streefpeil_fractie" in afr:
            streefpeil_fractie_override = afr["streefpeil_fractie"]
        if peil_weerstand_dagen is None and "peil_weerstand_dagen" in afr:
            peil_weerstand_dagen = afr["peil_weerstand_dagen"]
        if bergingscoefficient is None and "bergingscoefficient_zone2" in afr:
            bergingscoefficient = afr["bergingscoefficient_zone2"]
    afr_toegepast.update(cap_factor=cap_factor, smax2_factor=smax2_factor, streefpeil_fractie=streefpeil_fractie_override,
                         peil_weerstand_dagen=peil_weerstand_dagen, bergingscoefficient=bergingscoefficient)

    if "oppervlak_ha" in lg.columns or "oppervlak_m2" not in lg.columns:
        raise KeyError("Blad Landgebruik moet de kolom 'oppervlak_m2' hebben (oppervlak in m2). "
                       "De oude kolom 'oppervlak_ha' (hectare) wordt niet meer gelezen, om verwarring "
                       "tussen ha en m2 te voorkomen.")
    scenarios = sorted(lg["scenario"].unique())
    if landgebruik_scenario not in scenarios:
        raise KeyError(f"Landgebruiksscenario '{landgebruik_scenario}' niet in tabel. Beschikbaar: {scenarios}")
    regios = sorted(lg["regio"].unique())
    if regio not in regios:
        extra = (" De bladen Landgebruik_basecase en Landgebruik_scenario bevatten alleen de regio die in "
                 "Landgebruik_UI (cel A1) is gekozen; kies die regio daar en sla het bestand op."
                 if landgebruik_pad is not None else "")
        raise KeyError(f"Regio '{regio}' niet in tabel. Beschikbaar: {regios}.{extra}")
    sel = lg[(lg["scenario"] == landgebruik_scenario) & (lg["regio"] == regio)].copy()
    if sel.empty:
        raise ValueError(f"Geen rijen voor scenario '{landgebruik_scenario}' en regio '{regio}'.")

    # --- validatie: alles wat in de tabel staat moet opzoekbaar zijn -------
    for kolom, tabel, naam in (("bodemtype", bodem, "Bodem"), ("landgebruik", gewas, "Gewas"), ("beheer", beheer, "Beheer")):
        ontbreekt = sorted(set(sel[kolom]) - set(tabel.index))
        if ontbreekt:
            raise KeyError(f"{kolom} {ontbreekt} komt voor in Landgebruik maar niet in blad {naam}.")
    onbekend = sorted(b for b in set(sel["beheer"]) if ontleed_beheer(b)[0] not in BASIS_BEHEERVORMEN)
    if onbekend:
        raise ValueError(f"Onbekende beheervorm(en) {onbekend}; geldig zijn {BEHEERVORMEN}.")
    if any(ontleed_beheer(b)[1] for b in set(sel["beheer"])):
        for kol in ("chloride_peilwater_mg_per_l", "streefpeil_fractie"):
            if kol not in beheer.columns:
                raise KeyError(f"Blad Beheer mist de kolom '{kol}', nodig voor de peil-beheervormen.")
    sleutels = ["scenario", "regio", "bodemtype", "landgebruik", "beheer"]
    if sel.duplicated(sleutels).any():
        raise ValueError("Dubbele rijen in Landgebruik (zelfde scenario/regio/bodemtype/landgebruik/beheer).")
    # Oppervlak: de tabel mag de VOLLEDIGE grid bevatten, dus ook rijen met 0 m2; die worden
    # overgeslagen (en geteld). Negatief, leeg of geen getal blijft een fout.
    opp = pd.to_numeric(sel["oppervlak_m2"], errors="coerce")
    fout = sel[opp.isna() | (opp < 0)]
    if not fout.empty:
        voorbeeld = fout[["bodemtype", "landgebruik", "beheer", "oppervlak_m2"]].head(5).to_string(index=False)
        raise ValueError(
            f"oppervlak_m2 moet een getal >= 0 zijn; {len(fout)} rij(en) zijn negatief, leeg of geen getal:\n{voorbeeld}\n"
            "(Staan er formules in blad Landgebruik? Open en sla het bestand dan eerst op in Excel, "
            "zodat de berekende waarden zijn opgeslagen.)")
    sel["oppervlak_m2"] = opp
    n_nul = int((opp == 0).sum())
    sel = sel[opp > 0]
    if sel.empty:
        raise ValueError(f"Alle rijen voor scenario '{landgebruik_scenario}' en regio '{regio}' hebben oppervlak 0.")

    # --- tijdreeksen ---------------------------------------------------------
    precipitation = lees_tijdreeks(tpad, "Neerslag", scen_neerslag, eenheid_neerslag, dagen, jaar)
    epot = lees_tijdreeks(tpad, "Potverdamping", scen_potverdamping, eenheid_potverdamping, dagen, jaar)
    kwel = lees_tijdreeks(tpad, "Kwel", scen_kwel, eenheid_kwel, dagen, jaar)
    wegzijging = lees_tijdreeks(tpad, "Wegzijging", scen_wegzijging, eenheid_wegzijging, dagen, jaar)
    if not (kwel >= 0).all():
        raise ValueError("Kwel-scenario bevat negatieve waarden (kwel moet >= 0 zijn).")
    if not (wegzijging <= 0).all():
        raise ValueError("Wegzijging-scenario bevat positieve waarden (wegzijging moet <= 0 zijn).")

    # --- vertraagde uitwisseling open water -> zone 2 (Cauchy): weerstand c en bergingscoefficient mu ---
    peil_c = float(alg.get("peil_weerstand_dagen", 0) or 0) if peil_weerstand_dagen is None else float(peil_weerstand_dagen)
    peil_mu = float(alg.get("bergingscoefficient_zone2", 0.1) or 0.1) if bergingscoefficient is None else float(bergingscoefficient)
    if peil_c < 0:
        raise ValueError(f"peil_weerstand_dagen moet >= 0 zijn, kreeg {peil_c}")
    if peil_c > 0 and peil_mu <= 0:
        raise ValueError(f"bergingscoefficient moet > 0 zijn, kreeg {peil_mu}")

    # --- optionele koppeling capillaire opstijging aan de vulling van zone 2 ---
    # Schakelaar cap_koppeling_zone2 (blad Algemeen, 1 = aan). Tabel in blad CapOpstijging: kolom afstand_cm en
    # per bodemtype de maximale opstijging (mm per dekade), uit de Staringreeks (staring/bouw_staring_capillair.py).
    cap_koppeling = None
    if float(alg.get("cap_koppeling_zone2", 0) or 0) == 1:
        if "CapOpstijging" not in pd.ExcelFile(excel_pad).sheet_names:
            raise KeyError("cap_koppeling_zone2 = 1 vraagt een blad CapOpstijging (kolom afstand_cm en een kolom per "
                           "bodemtype, mm per dekade). Maak het met staring/bouw_staring_capillair.py.")
        cap_tabel = pd.read_excel(excel_pad, sheet_name="CapOpstijging")
        ontbreekt = [t for t in bodem.index if t not in cap_tabel.columns]
        if "afstand_cm" not in cap_tabel.columns or ontbreekt:
            raise KeyError(f"Blad CapOpstijging mist de kolom(men) {['afstand_cm'] * ('afstand_cm' not in cap_tabel.columns) + ontbreekt}.")
        cap_koppeling = dict(tabel=cap_tabel, dikte=float(alg.get("zone2_dikte_m", 2.0)),
                             plafond=float(alg.get("cap_plafond_mm_dekade", 50.0)))

    # --- beregeningsregel (blad Algemeen: beregening_regel, 0 = tot veldcapaciteit, 1 = alleen behoefte) ---
    if beregening_regel_override is not None:
        beregening_regel = beregening_regel_override
    else:
        beregening_regel = "behoefte" if float(alg.get("beregening_regel", 0) or 0) == 1 else "veldcapaciteit"

    # --- profielen bouwen en draaien -----------------------------------------
    uitgesloten_rijen = []
    openwater_opp = {"peilbeheerd": 0.0, "niet peilbeheerd": 0.0}
    openwater_gevonden = False
    meta_rijen = []
    lang = []
    objecten = {}

    for rij in sel.itertuples(index=False):
        g = gewas.loc[rij.landgebruik]
        if g["rekenwijze"] == REKENWIJZE_OPENWATER:
            openwater_gevonden = True
            openwater_opp["peilbeheerd" if ontleed_beheer(rij.beheer)[1] else "niet peilbeheerd"] += float(rij.oppervlak_m2)
            continue
        if g["rekenwijze"] == "uitgesloten":
            uitgesloten_rijen.append((rij.landgebruik, rij.beheer, rij.oppervlak_m2))
            continue
        if rij.landgebruik not in kc.columns:
            raise KeyError(f"Landgebruik '{rij.landgebruik}' heeft geen kolom in blad Kc_vector.")
        b = bodem.loc[rij.bodemtype]
        worteldiepte = float(g["worteldiepte_m"])
        smax1 = float(b["beschikbaar_vocht_mm_per_m"]) * worteldiepte
        smax2 = float(b["smax2_mm"]) * smax2_factor
        profiel_id = f"{rij.scenario}|{rij.regio}|{rij.bodemtype}|{rij.landgebruik}|{rij.beheer}"
        s0_override = (begin_voorraad or {}).get(profiel_id)

        zv = lambda k, d: float(zout[k]) if (zout and k in zout) else d
        gemeenschappelijk = dict(
            profiel_id=profiel_id,
            area_m2=float(rij.oppervlak_m2),
            smax1=smax1,
            kritische_fractie=(float(alg["kritische_fractie"]) if kritische_fractie_override is None else float(kritische_fractie_override)),
            s0_1=float(alg["s0_1_fractie"]) * smax1 if s0_override is None else float(s0_override[0]),
            c0_1=zv("c0_1", float(alg["c0_1"])),
            smax2=smax2,
            s0_2=float(alg["s0_2_fractie"]) * smax2 if s0_override is None else float(s0_override[1]),
            c0_2=zv("c0_2", float(alg["c0_2"])),
            max_capillaire_opstijging=float(b["max_capillaire_opstijging_mm_dekade"]) * cap_factor,
            kc_vector=kc[rij.landgebruik].astype(float) * kc_factor,
            kwel=kwel,
            wegzijging=wegzijging,
            chloride_kwelwater=zv("chloride_kwelwater", float(alg["chloride_kwelwater"])),
            chloride_neerslag=zv("chloride_neerslag", float(alg["chloride_neerslag"])),
        )
        basis, peil = ontleed_beheer(rij.beheer)
        extra = {}
        if peil:
            h_peil = beheer.loc[rij.beheer]
            extra = dict(streefpeil_fractie=(streefpeil_fractie_override if streefpeil_fractie_override is not None
                                             else _getal(h_peil, "streefpeil_fractie", rij.beheer)),
                         chloride_peilwater=zv("chloride_peilwater", _getal(h_peil, "chloride_peilwater_mg_per_l", rij.beheer)))
        if basis in BRON_PER_BEHEER:
            klasse = BeheerdPeilProfiel if peil else BeheerdProfiel
            profiel = klasse(
                bron_aanvoer=BRON_PER_BEHEER[basis],
                kritische_chloride_drempel=zv("kritische_chloride", float(g["kritische_chloride_mg_per_l"])),
                chloride_beregeningswater=zv("chloride_beregeningswater", _beregeningsparameter(beheer, rij.beheer, basis, "chloride_beregeningswater_mg_per_l")),
                chloride_spoelwater=zv("chloride_spoelwater", _beregeningsparameter(beheer, rij.beheer, basis, "chloride_spoelwater_mg_per_l")),
                doorspoeling_cap=zv("doorspoeling_cap", _beregeningsparameter(beheer, rij.beheer, basis, "doorspoeling_cap_mm_dekade")),
                beregening_regel=beregening_regel,
                **extra, **gemeenschappelijk,
            )
        else:                                     # niet beheerd (basis gevalideerd)
            klasse = OnbeheerdPeilProfiel if peil else OnbeheerdProfiel
            profiel = klasse(**extra, **gemeenschappelijk)

        if peil and peil_c > 0:
            profiel.zet_peil_vertraging(peil_c, peil_mu, dagen.to_numpy())
        if cap_koppeling:
            profiel.zet_capillaire_koppeling(
                afstand_cm=cap_koppeling["tabel"]["afstand_cm"].to_numpy(float),
                flux_mm_dekade=cap_koppeling["tabel"][rij.bodemtype].to_numpy(float),
                dikte_zone2_m=cap_koppeling["dikte"], plafond_mm_dekade=cap_koppeling["plafond"])
        df = profiel.run(precipitation, epot)
        abs_ = profiel.uitvoer_absoluut()
        f_m3 = profiel.area_m2 / 1000.0          # mm -> m3
        tl = pd.DataFrame({
            "dekade": df.index,
            "neerslag_m3": df["neerslag"].values * f_m3,
            "eta_m3": df["eta"].values * f_m3,
            "tekort_vocht_m3": df["tekort_vocht"].values * f_m3,
            "water_afgevoerd_m3": abs_.water_afgevoerd_m3.values,
            "water_aangevoerd_m3": abs_.water_aangevoerd_m3.values,
            "aanvoer_opp_m3": abs_.aanvoer_opp_m3.values,
            "aanvoer_gw_m3": abs_.aanvoer_gw_m3.values,
            "aanvoer_peil_m3": abs_.aanvoer_peil_m3.values,
            "zout_afgevoerd_mg": abs_.zout_afgevoerd_mg.values,
        })
        meta ={"profiel_id": profiel_id, "scenario": rij.scenario, "regio": rij.regio,
                "bodemtype": rij.bodemtype, "landgebruik": rij.landgebruik, "beheer": rij.beheer}
        for k, v in reversed(list(meta.items())):
            tl.insert(0, k, v)
        lang.append(tl)
        objecten[profiel_id] = profiel

        meta_rijen.append({
            **meta,
            "area_m2": float(rij.oppervlak_m2),
            "smax1_mm": smax1, "worteldiepte_m": worteldiepte,
            "neerslag_m3": tl["neerslag_m3"].sum(), "eta_m3": tl["eta_m3"].sum(),
            "water_afgevoerd_m3": tl["water_afgevoerd_m3"].sum(),
            "water_aangevoerd_m3": tl["water_aangevoerd_m3"].sum(),
            "aanvoer_opp_m3": tl["aanvoer_opp_m3"].sum(),
            "aanvoer_gw_m3": tl["aanvoer_gw_m3"].sum(),
            "aanvoer_peil_m3": tl["aanvoer_peil_m3"].sum(),
            "peilbeheer": bool(peil),
            "zout_afgevoerd_mg": tl["zout_afgevoerd_mg"].sum(),
            "dekaden_vochttekort": int((df["tekort_vocht"] > 1e-9).sum()),
            "balans_sluit": bool(profiel.balans_sluit()),
        })

    if not meta_rijen:
        raise ValueError("Geen enkel profiel om door te rekenen (alles uitgesloten?).")
    tijd_lang = pd.concat(lang, ignore_index=True)
    openwater = None
    if openwater_gevonden:
        ow_par = dict(lees_openwater_parameters(excel_pad))
        if begin_ow_niet_peil_fractie is not None:
            ow_par["s0_niet_peil_fractie"] = float(min(1.0, max(0.0, begin_ow_niet_peil_fractie)))
        openwater = reken_openwater(ow_par, openwater_opp, tijd_lang,
                                    precipitation, epot, kwel, wegzijging,
                                    fallback_andere_klasse=(bool(ow_fallback) if ow_fallback is not None else float(alg.get("ow_fallback_andere_klasse", 0) or 0) == 1))
    uitgesloten = (pd.DataFrame(uitgesloten_rijen, columns=["landgebruik", "beheer", "oppervlak_m2"])
                   if uitgesloten_rijen else pd.DataFrame(columns=["landgebruik", "beheer", "oppervlak_m2"]))
    return RegioUitvoer(
        profielen=pd.DataFrame(meta_rijen),
        tijd_lang=tijd_lang,
        uitgesloten=uitgesloten,
        profielobjecten=objecten,
        tijdreeksen=pd.DataFrame({
            "neerslag_mm": precipitation.values, "epot_meteo_mm": epot.values,
            "kwel_mm": kwel.values, "wegzijging_mm": wegzijging.values,
        }, index=pd.RangeIndex(1, N_DEKADEN + 1, name="dekade")),
        rijen_nul_overgeslagen=n_nul,
        openwater=openwater,
        keuzes={"landgebruik_scenario": landgebruik_scenario, "regio": regio,
                "neerslag": scen_neerslag, "potverdamping": scen_potverdamping,
                "kwel": scen_kwel, "wegzijging": scen_wegzijging,
                "afregeling": afr_toegepast, "zout": dict(zout) if zout else None},
    )
