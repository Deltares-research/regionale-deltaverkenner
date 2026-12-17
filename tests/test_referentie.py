# -*- coding: utf-8 -*-
"""Referentietest (afregeling UIT): Deelregio17, basecase met meteo 2018 (onafhankelijk jaar).
Draai vanuit een willekeurige map:  python tests/test_referentie.py   (invoer uit data/3-input)
Geeft exit-code 0 als alle zes kerncijfers binnen 0,01 mln m3 van de referentie liggen."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "model"))
from pad import *
import pandas as pd
from regiomodel import draai_regio

def controle():
    lg = pd.read_excel(INVOER / "LandgebruiksOppervlaktes_peil.xlsx", sheet_name="Landgebruik")
    r = "Deelregio17"
    u = draai_regio(str(INVOER / "scenario_invoer_template.xlsx"), "baseline", r, r, r, r, r, landgebruik_df=lg,
                    tijdreeks_pad=str(INVOER / "meteo.xlsx"), jaar=2018, afregeling=False)
    assert u.keuzes["afregeling"]["aan"] is False, "afregeling hoort uit te staan in deze test"
    assert u.balans_sluit() and u.balans_openwater_sluit()
    g = lambda df, c: df[c].sum() / 1e6
    tl, ow = u.tijd_lang, u.openwater
    res = dict(beregening_opp=g(tl, "aanvoer_opp_m3"), beregening_gw=g(tl, "aanvoer_gw_m3"), peilaanvulling=g(tl, "aanvoer_peil_m3"),
               eta_land=g(tl, "eta_m3"), extern=g(ow, "extern_m3"), afvoer_regio=g(ow, "afvoer_m3"))
    REF = dict(beregening_opp=23.922, beregening_gw=1.420, peilaanvulling=5.511, eta_land=629.305, extern=60.881, afvoer_regio=408.556)
    ok = True
    for k, v in REF.items():
        d = res[k] - v; ok &= abs(d) < 0.01
        print(f"{k:16s} {res[k]:9.3f}  ref {v:9.3f}  verschil {d:+.4f}")
    print("OK" if ok else "AFWIJKING")
    return ok


class TestReferentie(unittest.TestCase):
    def test_controle(self):
        self.assertTrue(controle())


if __name__ == "__main__":
    sys.exit(0 if controle() else 1)
