# -*- coding: utf-8 -*-
"""
Scenario vanuit Excel: OnbeheerdProfiel vs. BeheerdProfiel, met invoer uit
scenario_invoer_template.xlsx (tijdreeksen, Kc-vectoren en parameters) in
plaats van de vlakke testgetallen uit de eerste walkthrough.

De vier tijdreeksen (neerslag, potentiële verdamping, kwel, wegzijging)
staan elk in een eigen blad met een kolom per scenario. In Cel 2 kies je per
categorie een scenarionaam. Neerslag en potentiële verdamping zijn meteo en
gelden voor beide profielen (later: voor de hele regio). Kwel en wegzijging
horen bij het PROFIEL: elk profiel kiest zijn eigen kwel- en wegzijgings-
scenario (zodat later bv. zandprofielen een andere kwel/wegzijging kunnen
krijgen dan kleiprofielen binnen dezelfde regio).

EENHEDEN: het model rekent intern in mm PER DEKADE. De klant levert neerslag
en potentiële verdamping aan als gemiddelde mm/DAG over de dekade, en kwel en
wegzijging als SOM in mm/dekade. In Cel 2 leg je per reeks vast in welke
eenheid de data in Excel staan (EENHEID_...); "mm/dag" wordt bij het inlezen
omgerekend naar mm/dekade (x aantal dagen van die dekade, zie
dagen_per_dekade). Het Excel-bestand zelf blijft ongewijzigd, precies zoals
aangeleverd.

Zet dit bestand, bodemprofielen.py en scenario_invoer_template.xlsx in
dezelfde map voordat je begint. Net als de vorige walkthrough: cel voor cel
doorlopen (# %%, Ctrl+Enter), en kijk na elke cel in de Variable Explorer.

VOORDAT je dit script op een echt scenario loslaat: open
scenario_invoer_template.xlsx zelf en vervang de gele placeholder-cellen
door je eigen data (zie het blad "Lees mij" in dat bestand).
"""

# %% Cel 1 -- imports + working directory
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    pass
print("Working directory gezet op:", os.getcwd())

from bodemprofielen import OnbeheerdProfiel, BeheerdProfiel, N_DEKADEN

EXCEL_PAD = "scenario_invoer_template.xlsx"

# %% Cel 2 -- scenario kiezen en de vier tijdreeksen uit Excel lezen
# >>> HIER kies je de scenario's. De namen zijn de kolomkoppen in de bladen
# >>> Neerslag / Potverdamping / Kwel / Wegzijging (hoofdlettergevoelig).
# >>> Meteo (neerslag, potverdamping): één keuze voor beide profielen.
SCEN_NEERSLAG = "Normaal"
SCEN_POTVERDAMPING = "Normaal"
# >>> Kwel en wegzijging: per PROFIEL te kiezen (staan nu op dezelfde waarde,
# >>> omdat beide profielen dezelfde fysieke locatie voorstellen).
SCEN_KWEL_ONBEHEERD = "Basis"
SCEN_WEGZIJGING_ONBEHEERD = "Basis"
SCEN_KWEL_BEHEERD = "Basis"
SCEN_WEGZIJGING_BEHEERD = "Basis"

# >>> EENHEID waarin de data in het Excel-blad staan (zoals de klant ze
# >>> aanlevert): "mm/dag" = gemiddelde per dag over de dekade (wordt hier
# >>> omgerekend naar mm/dekade), "mm/dekade" = som over de dekade (as is).
EENHEID_NEERSLAG = "mm/dag"
EENHEID_POTVERDAMPING = "mm/dag"
EENHEID_KWEL = "mm/dekade"
EENHEID_WEGZIJGING = "mm/dekade"

# >>> Aantal dagen per dekade voor de omrekening van mm/dag. Een dekade is
# >>> dag 1-10, 11-20 en de rest van de maand (8 t/m 11 dagen). Februari heeft
# >>> in een schrikkeljaar 29 dagen i.p.v. 28; zet SCHRIKKELJAAR op True als
# >>> de data een schrikkeljaar beschrijven (dekade 6 telt dan 9 dagen).
SCHRIKKELJAAR = False


def dagen_per_dekade(schrikkeljaar=False):
    """Lijst met 36 waarden: het aantal dagen van elke dekade (jan t/m dec)."""
    dagen_in_maand = [31, 29 if schrikkeljaar else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    dagen = []
    for n in dagen_in_maand:
        dagen += [10, 10, n - 20]
    return pd.Series(dagen, dtype=float)


DAGEN = dagen_per_dekade(SCHRIKKELJAAR)
assert len(DAGEN) == N_DEKADEN and DAGEN.sum() == (366 if SCHRIKKELJAAR else 365)


def beschikbare_scenarios(blad):
    """Scenarionamen (kolomkoppen behalve 'dekade') in één tijdreeksblad."""
    kop = pd.read_excel(EXCEL_PAD, sheet_name=blad, header=0, nrows=0)
    return [k for k in kop.columns if k != "dekade"]


def lees_scenario(blad, scenario, eenheid="mm/dekade"):
    """Leest één scenariokolom uit een tijdreeksblad en geeft mm PER DEKADE terug.

    eenheid: de eenheid waarin de data in Excel staan. "mm/dekade" wordt
    ongewijzigd overgenomen; "mm/dag" (gemiddelde per dag over de dekade) wordt
    vermenigvuldigd met het aantal dagen van de dekade (zie DAGEN).

    header=0: rij 1 is de kolomkop (= scenarionaam). skiprows=[1]: rij 2 (de
    "PLACEHOLDER"-notitierij) wordt overgeslagen. nrows=36: stop vóór de
    "Jaartotaal"-rij die daarna nog in het blad staat.
    """
    namen = beschikbare_scenarios(blad)
    if scenario not in namen:
        raise KeyError(
            f"Scenario '{scenario}' bestaat niet in blad '{blad}'. "
            f"Beschikbaar: {namen}"
        )
    df = pd.read_excel(EXCEL_PAD, sheet_name=blad, header=0, skiprows=[1], nrows=N_DEKADEN)
    reeks = df[scenario].astype(float)
    if eenheid == "mm/dag":
        reeks = reeks * DAGEN
    elif eenheid != "mm/dekade":
        raise ValueError(f"Onbekende eenheid '{eenheid}' voor blad '{blad}' "
                         f"(kies 'mm/dag' of 'mm/dekade').")
    reeks.name = f"{blad}:{scenario} ({eenheid} in Excel -> mm/dekade)"
    return reeks


for blad in ["Neerslag", "Potverdamping", "Kwel", "Wegzijging"]:
    print(f"{blad:14s} beschikbaar: {beschikbare_scenarios(blad)}")

precipitation = lees_scenario("Neerslag", SCEN_NEERSLAG, EENHEID_NEERSLAG)
epot = lees_scenario("Potverdamping", SCEN_POTVERDAMPING, EENHEID_POTVERDAMPING)
kwel_onbeheerd = lees_scenario("Kwel", SCEN_KWEL_ONBEHEERD, EENHEID_KWEL)
wegzijging_onbeheerd = lees_scenario("Wegzijging", SCEN_WEGZIJGING_ONBEHEERD, EENHEID_WEGZIJGING)
kwel_beheerd = lees_scenario("Kwel", SCEN_KWEL_BEHEERD, EENHEID_KWEL)
wegzijging_beheerd = lees_scenario("Wegzijging", SCEN_WEGZIJGING_BEHEERD, EENHEID_WEGZIJGING)

SCENARIO_LABEL = (f"neerslag={SCEN_NEERSLAG}, potverdamping={SCEN_POTVERDAMPING}\n"
                  f"Onbeheerd: kwel={SCEN_KWEL_ONBEHEERD}, wegzijging={SCEN_WEGZIJGING_ONBEHEERD}  |  "
                  f"Beheerd: kwel={SCEN_KWEL_BEHEERD}, wegzijging={SCEN_WEGZIJGING_BEHEERD}")
print("Gekozen scenario's:", SCENARIO_LABEL)
print("Eenheden in Excel: neerslag=%s, potverdamping=%s, kwel=%s, wegzijging=%s (alles omgerekend naar mm/dekade)"
      % (EENHEID_NEERSLAG, EENHEID_POTVERDAMPING, EENHEID_KWEL, EENHEID_WEGZIJGING))
print("Dagen in jaar (kalender voor mm/dag-omrekening): %d" % DAGEN.sum())
print("Jaartotalen na omrekening (mm/jaar): neerslag %.1f, potverdamping %.1f" % (precipitation.sum(), epot.sum()))
for naam, k, w in [("Onbeheerd", kwel_onbeheerd, wegzijging_onbeheerd),
                   ("Beheerd", kwel_beheerd, wegzijging_beheerd)]:
    print("  %-10s kwel %.1f, wegzijging %.1f" % (naam, k.sum(), w.sum()))

# Snelle sanity-check: kwel moet >= 0 zijn, wegzijging <= 0 (zie de
# docstring van BodemProfielBase voor waarom deze twee gescheiden blijven).
for k, w in [(kwel_onbeheerd, wegzijging_onbeheerd), (kwel_beheerd, wegzijging_beheerd)]:
    assert (k >= 0).all(), "Kwel-scenario bevat negatieve waarden -- klopt dat wel?"
    assert (w <= 0).all(), "Wegzijging-scenario bevat positieve waarden -- klopt dat wel?"
print("Kwel/wegzijging-tekens OK.")

# %% Cel 3 -- de twee Kc-vectoren uit Excel lezen (één per profiel)
df_kc = pd.read_excel(
    EXCEL_PAD, sheet_name="Kc_vector", header=0, skiprows=[1], nrows=N_DEKADEN,
)
print(df_kc.head())

kc_onbeheerd = df_kc["Kc_Onbeheerd"]
kc_beheerd = df_kc["Kc_Beheerd"]

# %% Cel 4 -- de parameters uit Excel lezen
# index_col=0 maakt de parameternaam de rij-index, zodat je met .loc[naam, kolom]
# één specifieke waarde kunt opvragen -- dubbelklik 'df_param' in de Variable
# Explorer om de hele tabel te zien.
df_param = pd.read_excel(EXCEL_PAD, sheet_name="Parameters", index_col=0)
print(df_param)


def p(naam, profiel_kolom):
    """Haalt één parameterwaarde op uit df_param, als gewoon float."""
    return float(df_param.loc[naam, profiel_kolom])


# %% Cel 5 -- OnbeheerdProfiel bouwen vanuit de Excel-parameters
profiel_onbeheerd = OnbeheerdProfiel(
    profiel_id="onbeheerd_uit_excel",
    area_m2=p("area_ha", "Onbeheerd") * 10_000,   # oud Parameters-blad staat in ha
    smax1=p("smax1", "Onbeheerd"),
    kritische_fractie=p("kritische_fractie", "Onbeheerd"),
    s0_1=p("s0_1", "Onbeheerd"),
    c0_1=p("c0_1", "Onbeheerd"),
    smax2=p("smax2", "Onbeheerd"),
    s0_2=p("s0_2", "Onbeheerd"),
    c0_2=p("c0_2", "Onbeheerd"),
    max_capillaire_opstijging=p("max_capillaire_opstijging", "Onbeheerd"),
    kc_vector=kc_onbeheerd,
    kwel=kwel_onbeheerd,
    wegzijging=wegzijging_onbeheerd,
    chloride_kwelwater=p("chloride_kwelwater", "Onbeheerd"),
    chloride_neerslag=p("chloride_neerslag", "Onbeheerd"),
)

# %% Cel 6 -- BeheerdProfiel bouwen vanuit de Excel-parameters
# Zelfde meteo (precipitation/epot) als hierboven; kwel/wegzijging komen uit
# de eigen profielkeuze in Cel 2 (nu dezelfde scenario's als Onbeheerd --
# bewust dezelfde fysieke locatie, alleen een ander bodembeheer).
# Alleen kc_vector verschilt al (andere gewasmix), plus de vier extra
# beregenings-/doorspoelingsparameters die alleen Beheerd gebruikt.
profiel_beheerd = BeheerdProfiel(
    profiel_id="beheerd_uit_excel",
    area_m2=p("area_ha", "Beheerd") * 10_000,   # oud Parameters-blad staat in ha
    smax1=p("smax1", "Beheerd"),
    kritische_fractie=p("kritische_fractie", "Beheerd"),
    s0_1=p("s0_1", "Beheerd"),
    c0_1=p("c0_1", "Beheerd"),
    smax2=p("smax2", "Beheerd"),
    s0_2=p("s0_2", "Beheerd"),
    c0_2=p("c0_2", "Beheerd"),
    max_capillaire_opstijging=p("max_capillaire_opstijging", "Beheerd"),
    kc_vector=kc_beheerd,
    kwel=kwel_beheerd,
    wegzijging=wegzijging_beheerd,
    chloride_kwelwater=p("chloride_kwelwater", "Beheerd"),
    chloride_neerslag=p("chloride_neerslag", "Beheerd"),
    kritische_chloride_drempel=p("kritische_chloride_drempel", "Beheerd"),
    chloride_beregeningswater=p("chloride_beregeningswater", "Beheerd"),
    chloride_spoelwater=p("chloride_spoelwater", "Beheerd"),
    doorspoeling_cap=p("doorspoeling_cap", "Beheerd"),
)

# %% Cel 7 -- beide draaien en de boekhouding checken
df_onbeheerd = profiel_onbeheerd.run(precipitation, epot)
df_beheerd = profiel_beheerd.run(precipitation, epot)

print("Onbeheerd -- balans sluit:", profiel_onbeheerd.balans_sluit(),
      "(zone1:", profiel_onbeheerd.balans_sluit_zone1(), ", zone2:", profiel_onbeheerd.balans_sluit_zone2(), ")")
print("Beheerd   -- balans sluit:", profiel_beheerd.balans_sluit(),
      "(zone1:", profiel_beheerd.balans_sluit_zone1(), ", zone2:", profiel_beheerd.balans_sluit_zone2(), ")")

# %% Cel 8 -- de twee profielen naast elkaar vergelijken (jaartotalen)
uit_onbeheerd = profiel_onbeheerd.uitvoer_absoluut()
uit_beheerd = profiel_beheerd.uitvoer_absoluut()

vergelijking = pd.DataFrame({
    "Onbeheerd": {
        "Water aangevoerd (m3/jaar)": uit_onbeheerd.water_aangevoerd_m3.sum(),
        "Water afgevoerd (m3/jaar)": uit_onbeheerd.water_afgevoerd_m3.sum(),
        "Zout afgevoerd (mg/jaar)": uit_onbeheerd.zout_afgevoerd_mg.sum(),
        "Eindconcentratie Cl- zone1 (mg/l)": df_onbeheerd["cl1_einde"].iloc[-1],
    },
    "Beheerd": {
        "Water aangevoerd (m3/jaar)": uit_beheerd.water_aangevoerd_m3.sum(),
        "Water afgevoerd (m3/jaar)": uit_beheerd.water_afgevoerd_m3.sum(),
        "Zout afgevoerd (mg/jaar)": uit_beheerd.zout_afgevoerd_mg.sum(),
        "Eindconcentratie Cl- zone1 (mg/l)": df_beheerd["cl1_einde"].iloc[-1],
    },
})
print(vergelijking)
# Dubbelklik 'vergelijking' in de Variable Explorer voor een nette tabel-view.

# %% Cel 9 -- plot: wortelzone-voorraad en Cl- -concentratie, Onbeheerd vs. Beheerd
fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)

axes[0].plot(df_onbeheerd.index, df_onbeheerd["voorraad1_einde"], label="Onbeheerd")
axes[0].plot(df_beheerd.index, df_beheerd["voorraad1_einde"], label="Beheerd")
axes[0].axhline(profiel_onbeheerd.kritische_grens1, color="orange", linestyle=":", label="kritische grens")
axes[0].axhline(profiel_onbeheerd.smax1, color="grey", linestyle="--", label="Smax1")
axes[0].set_ylabel("voorraad zone 1 (mm)")
axes[0].legend()

axes[1].plot(df_onbeheerd.index, df_onbeheerd["cl1_einde"], label="Onbeheerd")
axes[1].plot(df_beheerd.index, df_beheerd["cl1_einde"], label="Beheerd")
axes[1].axhline(profiel_beheerd.kritische_chloride_drempel, color="red", linestyle=":", label="kritische Cl--drempel (Beheerd)")
axes[1].set_ylabel("Cl- zone 1 (mg/l)")
axes[1].set_xlabel("dekade")
axes[1].legend()

fig.suptitle("Onbeheerd vs. Beheerd -- " + SCENARIO_LABEL, fontsize=9)
fig.tight_layout()
plt.show()

# %% Cel 10 -- vrij experimenteerblok
# Scenario wisselen: zet in Cel 2 bv. SCEN_NEERSLAG = "Droog" (meteo, geldt
# voor beide profielen), of geef één profiel een ander kwelscenario, bv.
# SCEN_KWEL_BEHEERD = "Hoog" -- dan zie je het effect van alleen die ene
# profielkeuze. Run daarna Cel 2 t/m 9 opnieuw (Cel 5 en 6 lezen hun invoer
# opnieuw, dus die moeten mee). Nieuw scenario toevoegen: extra kolom in het
# Excel-blad (kolomkop = naam), opslaan, Cel 2 opnieuw. Parameters wijzigen
# (bv. kritische_chloride_drempel) kan ook in Excel; Cel 4 t/m 9 opnieuw.
