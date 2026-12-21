# -*- coding: utf-8 -*-
"""Test van de afregeling per regio (afregeling AAN, jaar 2018), voor set v2_LHM2018_netto (standaard) en de oude set v1_LHM2018.
Voor elke regio met een afregeling moeten beregening (jaar) en peilbeheer (zomer, dekade 10-27) overeenkomen met de waarden in
blad Resultaat_2018 van het afregelbestand (tolerantie 0,05 mln m3); balansen moeten sluiten.
Peilbeheer = de netto reeks (openwater.peilbeheer_netto_per_dekade) bij set v2, en inlaat minus beregening uit oppervlaktewater bij set v1.
Deelregio13 (blanco rij) en Deelregio19 (geen peilgebied) worden alleen op balansen en standaardgedrag gecontroleerd.
Draai:  python tests/test_afregeling.py [v1|v2]   (standaard v2; unittest controleert beide sets)"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "model"))
from pad import *
import warnings
import numpy as np, pandas as pd
from regiomodel import draai_regio
from openwater import peilbeheer_netto_per_dekade

BESTAND = {"v1": "afregeling_v1_LHM2018.xlsx", "v2": "afregeling_v2_LHM2018_netto.xlsx"}
KOL_PZ = {"v1": "Model peilbeheer zomer", "v2": "Model peilbeheer zomer (netto)"}

def controle(set_="v2"):
    EXCEL = str(INVOER / "scenario_invoer_template.xlsx"); METEO = str(INVOER / "meteo.xlsx"); AFR = str(INVOER / BESTAND[set_]); kol = KOL_PZ[set_]
    lg = pd.read_excel(INVOER / "LandgebruiksOppervlaktes_peil.xlsx", sheet_name="Landgebruik")
    verwacht = pd.read_excel(AFR, sheet_name="Resultaat_2018").dropna(subset=["Model beregening jaar"]).set_index("regio")
    Z = slice(9, 27)
    def g(df, k):
        return df.groupby("dekade")[k].sum().reindex(range(1, 37), fill_value=0.0).to_numpy() / 1e6
    fouten = 0
    for reg in [f"Deelregio{i}" for i in range(1, 22)]:
        with warnings.catch_warnings(record=True):
            u = draai_regio(EXCEL, "baseline", reg, reg, reg, reg, reg, landgebruik_df=lg, tijdreeks_pad=METEO, jaar=2018,
                            afregeling=True, afregeling_pad=AFR)
        tl, ow = u.tijd_lang, u.openwater
        opp = g(tl, "aanvoer_opp_m3"); ext = g(ow, "extern_m3") if ow is not None else np.zeros(36)
        ber = opp.sum()
        pz = (ext - opp)[Z].sum() if set_ == "v1" else (peilbeheer_netto_per_dekade(ow, tl) / 1e6)[Z].sum()
        ok = u.balans_sluit() and u.balans_openwater_sluit()
        if reg in ("Deelregio13", "Deelregio19"):
            print(f"{reg:12s} beregening {ber:7.3f}  peilbeheer zomer {pz:8.2f}  (geen toets op waarden)  balans {'ok' if ok else 'FOUT'}")
        else:
            ok &= abs(ber - verwacht.loc[reg, "Model beregening jaar"]) < 0.05 and abs(pz - verwacht.loc[reg, kol]) < 0.05
            print(f"{reg:12s} beregening {ber:7.3f} (verwacht {verwacht.loc[reg, 'Model beregening jaar']:7.3f})  peilbeheer zomer {pz:8.2f} (verwacht {verwacht.loc[reg, kol]:8.2f})  {'ok' if ok else 'AFWIJKING'}")
        fouten += (not ok)
    print(f"set {set_}:", "OK" if fouten == 0 else f"{fouten} afwijking(en)")
    return fouten == 0


class TestAfregeling(unittest.TestCase):
    def test_set_v1(self):
        self.assertTrue(controle("v1"))

    def test_set_v2(self):
        self.assertTrue(controle("v2"))


if __name__ == "__main__":
    set_ = sys.argv[1] if len(sys.argv) > 1 else "v2"
    if set_ not in BESTAND:
        sys.exit("gebruik: python tests/test_afregeling.py [v1|v2]")
    sys.exit(0 if controle(set_) else 1)
