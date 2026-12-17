# -*- coding: utf-8 -*-
"""Waar komt blad Regio_afregeling vandaan als afregeling_pad niet is meegegeven?"""
import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "model"))
from pad import *
import pandas as pd
from regiomodel import AFREGELING_BESTAND, draai_regio, vind_afregeling

EXCEL = INVOER / "scenario_invoer_template.xlsx"


class TestAfregelingBestand(unittest.TestCase):
    def test_los_bestand_naast_de_werkmap(self):
        self.assertEqual(Path(vind_afregeling(str(EXCEL))), INVOER / AFREGELING_BESTAND)

    def test_blad_in_de_werkmap_gaat_voor(self):
        self.assertEqual(Path(vind_afregeling(str(INVOER / AFREGELING_BESTAND))), INVOER / AFREGELING_BESTAND)

    def test_duidelijke_fout_zonder_bestand(self):
        with tempfile.TemporaryDirectory() as map_:
            kopie = shutil.copy(EXCEL, map_)
            with self.assertRaisesRegex(FileNotFoundError, "afregeling"):
                vind_afregeling(kopie)

    def test_schakelaar_in_de_werkmap_geeft_afgeregelde_run(self):
        lg = pd.read_excel(INVOER / "LandgebruiksOppervlaktes_peil.xlsx", sheet_name="Landgebruik")
        r = "Deelregio17"
        def draai(**kw):
            u = draai_regio(str(EXCEL), "baseline", r, r, r, r, r, landgebruik_df=lg, tijdreeks_pad=str(INVOER / "meteo.xlsx"), jaar=2018, **kw)
            return u.keuzes["afregeling"], u.tijd_lang["aanvoer_opp_m3"].sum()
        standaard = draai()
        self.assertTrue(standaard[0]["aan"])
        self.assertEqual(standaard, draai(afregeling=True, afregeling_pad=str(INVOER / AFREGELING_BESTAND)))


if __name__ == "__main__":
    unittest.main()
