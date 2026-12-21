# -*- coding: utf-8 -*-
"""Test zoutbalans: zout blijft behouden (in - uit - verandering voorraad = 0) en zonder zout verandert niets aan het water."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'model'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'runs'))
from pad import *
import numpy as np
import run_zout_voorbeeld as Z
from regiomodel import draai_regio

def controle():
    def run(z):
        return draai_regio(Z.EXCEL, "baseline", "Deelregio17", "Deelregio17", "Deelregio17", "Deelregio17", "Deelregio17",
                           landgebruik_df=Z.LGDF, tijdreeks_pad=Z.METEO, jaar=2018, afregeling=False, zout=z)

    u0 = run(None)
    u1 = run(Z.ZOUT)
    for naam, u, z in (("zonder zout", u0, None), ("met zout", u1, Z.ZOUT)):
        assert u.balans_sluit() and u.balans_openwater_sluit(), naam
        d = Z.zoutbalans(u, z)
        assert d.residu.abs().max() < 1e-3, (naam, d.residu.abs().max())      # kg Cl-
        # zonder zout is er geen doorspoeling en geen zoutafvoer
    assert u0.tijd_lang.zout_afgevoerd_mg.sum() == 0.0
    assert u1.tijd_lang.zout_afgevoerd_mg.sum() > 0.0
    # eta en neerslag veranderen niet door zout (wel de beregening via doorspoeling)
    assert abs(u0.tijd_lang.eta_m3.sum() - u1.tijd_lang.eta_m3.sum()) < 1.0
    print("test_zout_balans OK; max residu zout (kg): %.2e" % Z.zoutbalans(u1, Z.ZOUT).residu.abs().max())
    return True


class TestZoutBalans(unittest.TestCase):
    def test_controle(self):
        self.assertTrue(controle())


if __name__ == "__main__":
    sys.exit(0 if controle() else 1)
