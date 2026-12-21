# -*- coding: utf-8 -*-
"""Test netto peilbeheer (LHM-zin): identiteit met de bestaande open-waterkolommen en ongewijzigde resultaten."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'model'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'runs'))
from pad import *
import numpy as np
import run_meerjarig as RM
from regiomodel import draai_regio
from openwater import peilbeheer_netto_per_dekade

def controle():
    u = draai_regio(RM.EXCEL, "baseline", "Deelregio17", "Deelregio17", "Deelregio17", "Deelregio17", "Deelregio17",
                    landgebruik_df=RM.LGDF, tijdreeks_pad=RM.METEO, jaar=2018, afregeling=False)
    assert u.balans_sluit() and u.balans_openwater_sluit()
    pn = peilbeheer_netto_per_dekade(u.openwater, u.tijd_lang)
    o = u.openwater[u.openwater.klasse == "peilbeheerd"].sort_values("dekade")
    land = u.tijd_lang[u.tijd_lang.beheer.str.endswith(" + peil")].groupby("dekade").aanvoer_peil_m3.sum().reindex(range(1, 37), fill_value=0.0).to_numpy()
    tekort = o.tekort_watervlak_m3.to_numpy()
    overschot = np.maximum(0.0, o.neerslag_m3.to_numpy() + o.kwel_m3.to_numpy() - o.verdamping_pot_m3.to_numpy() - o.wegzijging_m3.to_numpy())
    assert np.allclose(pn, tekort - overschot + land, atol=1e-6), "netto != tekort - overschot + peilaanvulling land"
    assert (pn < 0).any() and pn.sum() > 0
    d = RM.kern(u, "Deelregio17", 2018)
    assert abs(d["peilbeheer_netto"] - pn.sum() / 1e6) < 1e-9
    # bestaande uitkomsten ongewijzigd (referentie Deelregio17 2018, basis): beregening opp 23,922; ETa 629,305
    assert abs(d["beregening_opp"] - 23.922) < 0.001 and abs(d["eta_land"] - 629.305) < 0.001, (d["beregening_opp"], d["eta_land"])
    print("test_peilbeheer_netto OK; D17 2018 netto jaar %.2f, zomer %.2f, overschot %.2f mln m3" % (d["peilbeheer_netto"], d["peilbeheer_netto_zomer"], d["peilbeheer_overschot"]))

    # Excel-uitvoer: kolom Peilbeheer netto aanwezig en gelijk aan de functie
    from uitvoer_excel import regio_per_dekade
    rd = regio_per_dekade(u)
    assert "Peilbeheer_netto" in rd.columns and np.allclose(rd["Peilbeheer_netto"].to_numpy(), pn)
    print("test_peilbeheer_netto: Excel-kolom OK")
    return True


class TestPeilbeheerNetto(unittest.TestCase):
    def test_controle(self):
        self.assertTrue(controle())


if __name__ == "__main__":
    sys.exit(0 if controle() else 1)
