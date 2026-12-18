"""The water balance inspector runs the model directly (src/analyze/waterbalance_model.py).

Checks that a direct model run gives the same table as the full Excel output of the same run, and that the
closure checks pass.

Run with:  python -m unittest discover tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "analyze"))

import waterbalance as wb  # noqa: E402
import waterbalance_model as wm  # noqa: E402
import uitvoer_volledig  # noqa: E402  (src/model, on the path through waterbalance_model)


class TestWaterbalanceModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.uitvoer = wm.run("Kampereiland")
        cls.df, cls.meta, cls.ow, cls.crit = wm.model_frame(cls.uitvoer)

    def test_same_as_excel_output(self):
        """The direct run equals the full Excel output of the same run, read the old way."""
        with tempfile.TemporaryDirectory() as tmp:
            pad = Path(tmp) / "uitvoer_volledig_baseline_Kampereiland.xlsx"
            uitvoer_volledig.schrijf_volledige_uitvoer(self.uitvoer, str(pad))
            xl, meta = wb.read_output(pad)
            ow = wb.read_open_water(pad)
        self.assertEqual(list(xl.profiel), list(self.df.profiel))
        self.assertEqual(list(xl.dekade), list(self.df.dekade))
        for c in [f"{c}_mm" for c in wb.FLUXES + wb.STATES] + ["ks"]:
            with self.subTest(column=c):
                np.testing.assert_allclose(self.df[c].to_numpy(float), xl[c].to_numpy(float), atol=1e-9)
        self.assertEqual(meta["Regio"], self.meta["Regio"])
        for c in [f"{c}_m3" for c in wb.OW_SERIES]:
            with self.subTest(column=c):
                np.testing.assert_allclose(self.ow[c].to_numpy(float), ow[c].to_numpy(float), atol=1e-3)

    def test_checks_pass(self):
        failed = [c.name for c in wb.run_checks(self.df, ow=self.ow) if not c.ok]
        self.assertEqual(failed, [])

    def test_critical_fraction(self):
        """The exact critical fraction from the model matches the one derived from the output."""
        derived = wb.critical_fraction(self.df)
        for pid, f in self.crit.items():
            with self.subTest(profile=pid):
                self.assertAlmostEqual(f, derived[pid], places=6)

    def test_open_water_shortage_niet_peilbeheerd(self):
        """When the niet peilbeheerd bucket cannot supply the land, extern goes directly to the land: the open
        water checks must still pass (Deelregio5 2018 has such dekaden)."""
        df, _, ow, _ = wm.model_frame(wm.run("Deelregio5"))
        niet = ow[ow.klasse == "niet peilbeheerd"]
        self.assertGreater((niet.extern_m3 > 1).sum(), 0, "test region has no shortage any more: pick another")
        failed = [c.name for c in wb.run_checks(df, ow=ow) if not c.ok and "open water" in c.name]
        self.assertEqual(failed, [])

    def test_payload_lhm_only_for_2018(self):
        p = wm.payload("Deelregio17")
        self.assertEqual(p["year"], 2018)
        self.assertIsNotNone(p["lhm"])
        self.assertTrue(all(c["ok"] for c in p["checks"]))
        p = wm.payload("Deelregio17", jaar=1976, afregeling=False)
        self.assertEqual(p["year"], 1976)
        self.assertIsNone(p["lhm"])
        self.assertFalse(p["model"]["afregeling"])


if __name__ == "__main__":
    unittest.main()
