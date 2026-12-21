# -*- coding: utf-8 -*-
"""
Regionale waterbalans: draai alle parallelle profielen van een regio.

Spyder: werk de cellen (#%%) van boven naar beneden af.
Staat in model/ naast regiomodel.py enz.; invoer komt uit data/3-input, uitvoer gaat naar data/4-output/runs.
"""
#%% Cel 1 - Imports en werkmap
import os
import matplotlib.pyplot as plt
import pandas as pd

try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    pass
print("Working directory gezet op:", os.getcwd())

from regiomodel import draai_regio, beschikbare_scenarios, lees_tijdreeks, dagen_per_dekade
from bodemprofielen import N_DEKADEN
from uitvoer_excel import schrijf_uitvoer_excel
from uitvoer_volledig import schrijf_volledige_uitvoer

#%% Cel 2 - Keuzes (hier pas je scenario's aan)
EXCEL = "../../data/3-input/scenario_invoer_template.xlsx"      # relatief aan de map src/model/

LANDGEBRUIK_PAD = "../../data/3-input/LandgebruiksOppervlaktes_peil.xlsx"   # bladen Landgebruik_basecase en Landgebruik_scenario
LANDGEBRUIK_SCENARIO = "baseline"            # "baseline" (basecase) of "scenario"
AFREGELING = True                           # True = afregeling per regio gebruiken (blad Regio_afregeling, zie afregeling_v2_LHM2018_netto.xlsx)
AFREGELING_PAD = "../../data/3-input/afregeling_v2_LHM2018_netto.xlsx"   # bestand met blad Regio_afregeling (v1.5: set v2, netto peilbeheer; de oude set v1 staat er nog naast); None = dezelfde werkmap als EXCEL
REGIO = "Deelregio17"

SCEN_NEERSLAG = "Deelregio17"                 # kolomnaam in blad Neerslag
SCEN_POTVERDAMPING = "Deelregio17"            # kolomnaam in blad Potverdamping
SCEN_KWEL = "Deelregio17"                          # kolomnaam in blad Kwel
SCEN_WEGZIJGING = "Deelregio17"                    # kolomnaam in blad Wegzijging

# Eenheden zoals in het Excel-bestand (de code zet alles om naar mm/dekade)
EENHEID_NEERSLAG = "mm/dag"
EENHEID_POTVERDAMPING = "mm/dag"
EENHEID_KWEL = "mm/dekade"
EENHEID_WEGZIJGING = "mm/dekade"
SCHRIKKELJAAR = False

#%% Cel 3 - Beschikbare scenario's (ter controle)
for blad in ("Neerslag", "Potverdamping", "Kwel", "Wegzijging"):
    print(blad, "->", beschikbare_scenarios(EXCEL, blad))

#%% Cel 4 - Doorrekenen
uitvoer = draai_regio(
    EXCEL, LANDGEBRUIK_SCENARIO, REGIO,
    scen_neerslag=SCEN_NEERSLAG, scen_potverdamping=SCEN_POTVERDAMPING,
    scen_kwel=SCEN_KWEL, scen_wegzijging=SCEN_WEGZIJGING,
    eenheid_neerslag=EENHEID_NEERSLAG, eenheid_potverdamping=EENHEID_POTVERDAMPING,
    eenheid_kwel=EENHEID_KWEL, eenheid_wegzijging=EENHEID_WEGZIJGING,
    schrikkeljaar=SCHRIKKELJAAR, landgebruik_pad=LANDGEBRUIK_PAD,
    afregeling=AFREGELING, afregeling_pad=AFREGELING_PAD,
)
print(f"{len(uitvoer.profielen)} profielen doorgerekend, "
      f"{uitvoer.profielen['area_m2'].sum():,.0f} m2")
print("Alle balansen sluiten:", uitvoer.balans_sluit())
print(f"Rijen met 0 m2 overgeslagen: {uitvoer.rijen_nul_overgeslagen}")
print("Niet doorgerekend (uitgesloten):")
print(uitvoer.uitgesloten.groupby("landgebruik")["oppervlak_m2"].sum().round(0))

#%% Cel 4b - Overzicht regio: neerslag, EPot (meteo) en ETa in mm/dag
# ETa is oppervlakte-gewogen over alle doorgerekende profielen:
# totaal m3 / totaal oppervlak (de uitgesloten landgebruiken tellen niet mee).
dagen = dagen_per_dekade(SCHRIKKELJAAR)
neerslag_mm_dag = lees_tijdreeks(EXCEL, "Neerslag", SCEN_NEERSLAG, EENHEID_NEERSLAG, dagen) / dagen
epot_mm_dag = lees_tijdreeks(EXCEL, "Potverdamping", SCEN_POTVERDAMPING, EENHEID_POTVERDAMPING, dagen) / dagen

area_m2 = uitvoer.profielen["area_m2"].sum()
eta_m3 = uitvoer.totaal_per_dekade()["eta_m3"]
eta_mm_dag = eta_m3.reset_index(drop=True) * 1000 / area_m2 / dagen

# Gewasverdamping (EPot x Kc): oppervlakte-gewogen gemiddelde van de profielen
gewas_mm_dekade = sum(o.results["epot_potentieel"].values * o.area_m2
                      for o in uitvoer.profielobjecten.values()) / area_m2
gewas_mm_dag = pd.Series(gewas_mm_dekade) / dagen.values

aantal = uitvoer.profielen.groupby("beheer").size()
print(f"Profielen doorgerekend: {len(uitvoer.profielen)} "
      f"({', '.join(f'{k}: {v}' for k, v in aantal.items())})")
print(f"Oppervlak doorgerekend: {area_m2:,.0f} m2")
print(f"Per jaar: neerslag {(neerslag_mm_dag * dagen).sum():.0f} mm, "
      f"EPot {(epot_mm_dag * dagen).sum():.0f} mm, EPot x Kc {(gewas_mm_dag * dagen).sum():.0f} mm, ETa {(eta_mm_dag * dagen).sum():.0f} mm")

x = range(1, N_DEKADEN + 1)
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.bar(x, neerslag_mm_dag.values, color="tab:blue", alpha=0.45, label="Neerslag (meteo)")
ax.plot(x, epot_mm_dag.values, color="tab:orange", lw=2, label="EPot (meteo)")
ax.plot(x, gewas_mm_dag.values, color="tab:red", lw=2, ls="--", label="Gewasverdamping EPot x Kc (gewogen)")
ax.plot(x, eta_mm_dag.values, color="tab:green", lw=2, label="ETa (alle profielen, gewogen)")
ax.set_xlabel("dekade")
ax.set_ylabel("mm/dag")
ax.set_title(f"Regio {REGIO} - scenario {LANDGEBRUIK_SCENARIO}")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=False)
plt.tight_layout()
plt.show()

#%% Cel 5 - Jaartotalen per beheervorm en per bodemtype (miljoen m3)
jaar = uitvoer.profielen
kolommen = ["neerslag_m3", "eta_m3", "water_afgevoerd_m3", "aanvoer_opp_m3", "aanvoer_gw_m3", "aanvoer_peil_m3"]
print((jaar.groupby("beheer")[kolommen].sum() / 1e6).round(2))
print((jaar.groupby("bodemtype")[kolommen].sum() / 1e6).round(2))
print((jaar.groupby("landgebruik")[kolommen + ["area_m2"]].sum()
       .assign(**{k: lambda d, k=k: d[k] / 1e6 for k in kolommen})).round(2))

#%% Cel 6 - Regiototaal per dekade (alle profielen opgeteld)
totaal = uitvoer.totaal_per_dekade()
per_beheer = uitvoer.totaal_per_dekade(["beheer"])

fig, ax = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
(totaal[["neerslag_m3", "eta_m3"]] / 1e6).plot(ax=ax[0])
ax[0].set_ylabel("miljoen m3 per dekade")
ax[0].set_title(f"Regio {REGIO} - scenario {LANDGEBRUIK_SCENARIO}")
(per_beheer["water_afgevoerd_m3"].unstack("beheer") / 1e6).plot(ax=ax[1])
ax[1].set_ylabel("water afgevoerd (mln m3/dekade)")
ax[1].set_xlabel("dekade")
plt.tight_layout()
plt.show()

#%% Cel 7 - Inspecteer één profiel (alle kolommen van de oorspronkelijke klasse)
profiel_id = list(uitvoer.profielobjecten)[0]
print(profiel_id)
uitvoer.profielobjecten[profiel_id].results.head(12)

#%% Cel 8 - Vergelijk basecase (baseline) en scenario
vergelijk = {}
for sc in ("baseline", "scenario"):
    u = draai_regio(EXCEL, sc, REGIO, SCEN_NEERSLAG, SCEN_POTVERDAMPING, SCEN_KWEL, SCEN_WEGZIJGING,
                    EENHEID_NEERSLAG, EENHEID_POTVERDAMPING, EENHEID_KWEL, EENHEID_WEGZIJGING, SCHRIKKELJAAR,
                    landgebruik_pad=LANDGEBRUIK_PAD, afregeling=AFREGELING, afregeling_pad=AFREGELING_PAD)
    vergelijk[sc] = u.profielen[kolommen].sum() / 1e6
print(pd.DataFrame(vergelijk).assign(verschil=lambda d: d["scenario"] - d["baseline"]).round(2))

#%% Cel 9 - Excel-uitvoer (twee bladen: regio per dekade, en per profiel)
os.makedirs("../../data/4-output/runs", exist_ok=True)
UITVOER_EXCEL = f"../../data/4-output/runs/uitvoer_{LANDGEBRUIK_SCENARIO}_{REGIO}.xlsx"
schrijf_uitvoer_excel(uitvoer, UITVOER_EXCEL)
print("Excel geschreven:", os.path.abspath(UITVOER_EXCEL))

#%% Cel 10 - Volledige uitvoer: alle voorraden (zone 1 en 2) en fluxen per profiel per dekade
# Lange tabel (profielen x 36 dekaden) in mm en m3, regiototaal, balanscontrole en kolomuitleg.
UITVOER_VOLLEDIG = f"../../data/4-output/runs/uitvoer_volledig_{LANDGEBRUIK_SCENARIO}_{REGIO}.xlsx"
schrijf_volledige_uitvoer(uitvoer, UITVOER_VOLLEDIG)
print("Volledige uitvoer geschreven:", os.path.abspath(UITVOER_VOLLEDIG))
