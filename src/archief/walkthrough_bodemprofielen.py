# -*- coding: utf-8 -*-
"""
Rustig instappunt op bodemprofielen.py -- bedoeld om CEL VOOR CEL te
doorlopen in Spyder (elke "# %%" is een apart te runnen blok: cursor erin
zetten, Ctrl+Enter op Windows/Linux of Cmd+Enter op macOS).

Zet dit bestand in dezelfde map als bodemprofielen.py voordat je begint.

Volg de cellen op volgorde. Na elke cel: kijk in het Variable Explorer-
paneel (rechtsboven in Spyder, standaard al open) naar de nieuwe variabelen
die zijn ontstaan -- vooral 'df' is de moeite waard om te dubbelklikken,
dat opent 'm als een tabel die je kunt doorbladeren.
"""

# %% Cel 1 -- imports
# Niets spannends: numpy/pandas voor de rekenkant, matplotlib om straks te
# kunnen plotten. Als een van deze drie ontbreekt in je conda env, installeer
# ze eerst (conda install numpy pandas matplotlib, of pip install ...).
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Zorg dat Python in DEZE map zoekt, ongeacht wat Spyder's working directory
# toevallig is (die kan na een kernel-restart terugspringen naar Spyder's
# eigen default) -- __file__ is het pad van dit script zelf, dus dit werkt
# altijd, op elke machine, zonder dat je Spyder's instellingen moet aanpassen.
try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    # Alleen relevant als je deze regels los in de console plakt i.p.v. het
    # bestand zelf te runnen -- dan bestaat __file__ niet. In dat geval: pas
    # het pad hieronder handmatig aan naar de map met bodemprofielen.py.
    # os.chdir(r"C:\pad\naar\jouw\map")
    pass
print("Working directory gezet op:", os.getcwd())

from bodemprofielen import OnbeheerdProfiel, BeheerdProfiel, N_DEKADEN

print("N_DEKADEN =", N_DEKADEN)   # 36 -- één waarde per dekade, een heel jaar

# %% Cel 2 -- de simpelste mogelijke invoer die je kunt bedenken
# Geen echte LHM-data, geen Excel-import -- gewoon vlakke/simpele reeksen,
# zodat je straks het EFFECT van elke parameter kunt zien zonder dat ruis in
# echte data het beeld vertroebelt. Dit is precies zoals je in Spyder zelf
# met een paar getallen zou experimenteren.

# Elke dekade 10 mm neerslag, geen enkele dekade potentiële verdamping extra:
precipitation = pd.Series(np.full(N_DEKADEN, 10.0))
epot = pd.Series(np.full(N_DEKADEN, 8.0))

# Kc (gewasfactor) ook maar vlak op 1.0 -- je gewasmix-opzoekstap komt later,
# nu even niet relevant. Als pd.Series i.p.v. een kale numpy-array, puur
# zodat hij in de Variable Explorer net zo'n handige tabel-view krijgt als
# precipitation/epot/kwel/wegzijging hieronder -- BodemProfielBase zet 'm
# intern toch om naar een array (np.asarray(...)), dus dit verandert niets
# aan de berekening zelf:
kc_vector = pd.Series(np.full(N_DEKADEN, 1.0))

# Kwel en wegzijging als TWEE GESCHEIDEN reeksen (niet één genet saldo!) --
# eerste helft van het jaar een beetje kwel (zone 2 krijgt er +1 mm/dekade
# bij), tweede helft een beetje wegzijging (zone 2 verliest -1 mm/dekade).
# kwel is altijd >= 0, wegzijging is altijd <= 0 (al negatief, zelfde
# conventie als de LHM-bronkolom "Wegzijging_som_mmdecade"). Dit stroomt bij
# ZONE 2 (de grondwaterzone) binnen, niet bij zone 1 (de wortelzone).
kwel = pd.Series([1.0] * 18 + [0.0] * 18)
wegzijging = pd.Series([0.0] * 18 + [-1.0] * 18)

print(precipitation.head())
print(kwel.describe())
print(wegzijging.describe())

# %% Cel 3 -- een OnbeheerdProfiel bouwen
# Dit is de natuurlijke-cyclus-klasse: geen beregening, geen doorspoeling.
# Alle argumenten hieronder komen 1-op-1 terug in BodemProfielBase.__init__
# -- kijk ze gerust na in bodemprofielen.py terwijl je dit leest.
profiel = OnbeheerdProfiel(
    profiel_id="mijn_eerste_profiel",
    area_m2=500_000.0,         # oppervlak van dit profiel (m^2; = 50 ha) -- voor mm->m^3/mg-omrekening
    smax1=50.0,                # veldcapaciteit wortelzone (mm)
    kritische_fractie=0.5,     # kritische grens = smax1 * 0.5 = 25 mm
    s0_1=30.0,                 # beginvoorraad wortelzone
    c0_1=100.0,                # beginconcentratie Cl- wortelzone (mg/l)
    smax2=200.0,               # bergingscapaciteit grondwaterzone (mm)
    s0_2=100.0,                # beginvoorraad grondwaterzone
    c0_2=200.0,                # beginconcentratie Cl- grondwaterzone (mg/l)
    max_capillaire_opstijging=3.0,  # mm per dekade, bovengrens
    kc_vector=kc_vector,
    kwel=kwel,
    wegzijging=wegzijging,
    chloride_kwelwater=300.0,   # mg/l -- concentratie van kwelwater (voedt zone 2)
    chloride_neerslag=5.0,      # mg/l -- neerslag is bijna zoutvrij
)
print(profiel)   # toont alleen het object zelf; de interessante inhoud komt na run()

# %% Cel 4 -- de simulatie draaien
# .run() rekent alle 36 dekaden door en geeft een pandas DataFrame terug --
# precies hetzelfde object staat ook in profiel.results.
df = profiel.run(precipitation, epot)

# Dubbelklik nu op 'df' in het Variable Explorer-paneel in Spyder: dat opent
# een tabel-view waarin je per dekade (rij) elke tussenkolom kunt zien.
print(df.columns.tolist())
print(df.head())

# %% Cel 5 -- klopt de boekhouding?
# Twee aparte checks (één per bodemreservoir) + een gecombineerde. Dit is het
# eerste wat je altijd zou moeten checken na een wijziging: als dit False
# teruggeeft, is er ergens een rekenfout/aanname-mismatch, en heeft verder
# kijken naar de uitkomsten weinig zin totdat dit weer True is.
print("Zone 1 (wortelzone) balans sluit: ", profiel.balans_sluit_zone1())
print("Zone 2 (grondwater)  balans sluit: ", profiel.balans_sluit_zone2())
print("Allebei samen:                     ", profiel.balans_sluit())

# %% Cel 6 -- de drie uitvoerreeksen die naar een Boezem zouden gaan (intensief: mm/mg per m^2)
uitvoer = profiel.uitvoer()
print("Water aangevoerd (beregening), jaartotaal:", uitvoer.water_aangevoerd_mm.sum(), "mm")
print("Water afgevoerd (naar boezem), jaartotaal: ", uitvoer.water_afgevoerd_mm.sum(), "mm")
print("Zout afgevoerd, jaartotaal:                ", uitvoer.zout_afgevoerd.sum(), "mg/m^2")

# %% Cel 7 -- dezelfde uitvoer, maar dan ABSOLUUT (m^3, mg) met area_m2
# uitvoer_absoluut() gebruikt het oppervlak dat je in Cel 3 hebt meegegeven
# om van mm/mg-per-m^2 (intensief, onafhankelijk van hoe groot het profiel
# is) om te rekenen naar m^3/mg (totaal, voor DIT profiel). Dit is wat je
# straks aan een Boezem zou doorgeven, die meerdere profielen optelt.
uitvoer_abs = profiel.uitvoer_absoluut()
print("area_m2:", profiel.area_m2)
print("Water afgevoerd (naar boezem), jaartotaal: ", uitvoer_abs.water_afgevoerd_m3.sum(), "m^3")
print("Zout afgevoerd, jaartotaal:                ", uitvoer_abs.zout_afgevoerd_mg.sum(), "mg")
# Probeer het zelf: verdubbel area_m2 in Cel 3 naar 1_000_000.0, run Cel 3 t/m 7
# opnieuw, en kijk of water_afgevoerd_m3 ook precies verdubbelt (de mm-versie
# in Cel 6 verandert dan NIET, want die is per-m^2 en dus onafhankelijk van
# het oppervlak -- dat is precies het punt van intensief vs. absoluut).

# %% Cel 8 -- plot de waterbalans van beide zones naast elkaar
# Dit is de snelste manier om intuitie te krijgen: zie je het verwachte
# seizoenspatroon (zone 1 vult/loopt leeg met neerslag/verdamping, zone 2
# bouwt langzaam op en stort een keer over)?
fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)

axes[0].plot(df.index, df["voorraad1_einde"], label="voorraad zone 1 (wortelzone)")
axes[0].axhline(profiel.smax1, color="grey", linestyle="--", label="Smax1")
axes[0].axhline(profiel.kritische_grens1, color="orange", linestyle=":", label="kritische grens")
axes[0].set_ylabel("mm")
axes[0].legend()
axes[0].set_title("Zone 1")

axes[1].plot(df.index, df["voorraad2_einde"], label="voorraad zone 2 (grondwater)", color="tab:green")
axes[1].bar(df.index, df["overstort2"], label="overstort naar boezem", color="tab:red", alpha=0.5)
axes[1].axhline(profiel.smax2, color="grey", linestyle="--", label="Smax2")
axes[1].set_ylabel("mm")
axes[1].set_xlabel("dekade")
axes[1].legend()
axes[1].set_title("Zone 2")

fig.tight_layout()
plt.show()

# %% Cel 9 -- nu hetzelfde voor BeheerdProfiel, om het verschil te zien
# Zelfde invoer als hierboven, alleen nu met de drie extra parameters die
# beregening/doorspoeling aansturen.
profiel_beheerd = BeheerdProfiel(
    profiel_id="mijn_eerste_beheerde_profiel",
    area_m2=500_000.0,
    smax1=50.0, kritische_fractie=0.5, s0_1=30.0, c0_1=100.0,
    smax2=200.0, s0_2=100.0, c0_2=200.0,
    max_capillaire_opstijging=3.0,
    kc_vector=kc_vector, kwel=kwel, wegzijging=wegzijging,
    chloride_kwelwater=300.0, chloride_neerslag=5.0,
    kritische_chloride_drempel=250.0,   # komt in het echt uit de gewasmix, zie de docstring
    chloride_beregeningswater=50.0,     # moet lager zijn dan de drempel, anders kan spoelen niet helpen
    chloride_spoelwater=50.0,
    doorspoeling_cap=float("inf"),      # onbeperkt -- zet dit bv. op 2.0 om het effect van een cap te zien
)
df_beheerd = profiel_beheerd.run(precipitation, epot)
print("Balans sluit (beheerd):", profiel_beheerd.balans_sluit())

fig, ax = plt.subplots(figsize=(9, 3))
ax.plot(df.index, df["voorraad1_einde"], label="Onbeheerd, zone 1")
ax.plot(df_beheerd.index, df_beheerd["voorraad1_einde"], label="Beheerd, zone 1")
ax.axhline(profiel.kritische_grens1, color="orange", linestyle=":", label="kritische grens")
ax.set_ylabel("mm")
ax.set_xlabel("dekade")
ax.legend()
ax.set_title("Onbeheerd vs. Beheerd: wortelzone blijft bij Beheerd rond veldcapaciteit")
fig.tight_layout()
plt.show()

# %% Cel 10 -- vrij experimenteerblok
# Verander hierboven in Cel 2/3/9 bijvoorbeeld:
#   - kwel en wegzijging allebei tegelijk > 0 resp. < 0 zetten (i.p.v. na
#     elkaar, zoals nu) en kijken wat dat doet met cl2_einde -- dat is
#     precies het scenario waarbij het ertoe doet dat ze gescheiden blijven
#     (zie de sanity-check in de zelftest voor een expliciet voorbeeld)
#   - area_m2 veranderen en kijken wat er in Cel 7 (absoluut) wel/niet
#     verandert t.o.v. Cel 6 (per m^2)
#   - max_capillaire_opstijging naar 0.0 zetten en kijken wat er met zone 2's
#     overstort gebeurt
#   - doorspoeling_cap op een klein getal zetten en kijken of
#     df_beheerd["cl1_einde"] dan wél boven de drempel uitkomt
# en run Cel 4 t/m 9 opnieuw (Shift+Enter loopt een cel en springt door naar
# de volgende, handig om een hele reeks cellen snel opnieuw te doorlopen).
