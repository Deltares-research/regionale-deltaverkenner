"""Tests for the water balances of the peil x capillary-rise sensitivity analysis (all regions).

Run with:  python -m unittest discover tests   (or: pytest tests)
"""

import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))

import gevoeligheid_balans as gb  # noqa: E402

FOLDER = gb.latest_folder()


@unittest.skipUnless(FOLDER, "no sensitivity workbooks in data/4-output")
class TestGevoeligheidBalans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        srcs = gb.workbook_sources(FOLDER)
        cls.ov = gb.read_overview(FOLDER)
        seep = gb.regiobalans_seepage()
        cls.regions = {}
        for region in ["Deelregio17", "Deelregio6", "Deelregio19"]:
            if region in srcs:
                rw = gb.read_region(region, *srcs[region])
                rw["x"] = gb.build_region(rw, cls.ov, seep)
                cls.regions[region] = rw

    def test_checks_pass(self):
        for rw in self.regions.values():
            bad = [c for c in rw["checks"] if not c.ok and c.severity == "error"]
            self.assertFalse(bad, [f"{c.regio}: {c.name} - {c.detail}" for c in bad])

    def test_grid(self):
        rw = self.regions["Deelregio17"]
        self.assertEqual(len(rw["cases"]), 27)
        self.assertEqual(rw["fractions"], [0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0])
        self.assertEqual(rw["factors"], [1.0, 1.2, 1.5])
        self.assertEqual(rw["own"], {"niet beheerd + peil": 0.6, "beregend_opp + peil": 0.8, "beregend_gw + peil": 0.8})

    def test_land_storage_deelregio17(self):
        """The accompanying note: in the base case the land storage falls by 14.3 Mm3 over the year."""
        rw = self.regions["Deelregio17"]
        x = rw["x"]
        ds = gb.land_storage(rw["cases"]["R1"]["m3"], x["kwel_m3"], x["wegz_m3"]).sum() / 1e6
        self.assertAlmostEqual(ds, -14.3, delta=0.06)

    def test_region_balance_closes(self):
        """Region in - out = storage land + storage open water (exchange land <-> open water cancels)."""
        for rw in self.regions.values():
            x = rw["x"]
            for c in rw["cases"].values():
                m = c["m3"]
                ds_land = gb.land_storage(m, x["kwel_m3"], x["wegz_m3"])
                ds_ow = (m["ow_p"] + m["ow_kwel"] + m["afv_land"] + m["extern"] - m["ow_e"] - m["ow_wegz"]
                         - m["ber_opp"] - m["peil"] - m["door"] - m["afv_regio"])
                region = (m["p"] + m["ow_p"] + x["kwel_m3"] + m["ow_kwel"] + m["extern"] + m["ber_gw"]
                          - m["eta"] - m["ow_e"] - x["wegz_m3"] - m["ow_wegz"] - m["afv_regio"])
                np.testing.assert_allclose(region, ds_land + ds_ow, atol=1.0)

    def test_open_water_storage_bounded(self):
        """With the land's intake as outflow, the open water storage is that of the bucket without level management."""
        rw = self.regions["Deelregio6"]
        mx = rw["x"]["ow_np_max_m3"]
        for c in rw["cases"].values():
            m = c["m3"]
            s = np.cumsum(m["ow_p"] + m["ow_kwel"] + m["afv_land"] + m["extern"] - m["ow_e"] - m["ow_wegz"]
                          - m["ber_opp"] - m["peil"] - m["door"] - m["afv_regio"])
            self.assertGreaterEqual(s.min(), -10)
            self.assertLessEqual(s.max(), mx + 10)

    def test_no_level_management_no_effect(self):
        """Deelregio19 has no '+ peil' land or open water: streefpeil_fractie changes nothing."""
        rw = self.regions.get("Deelregio19")
        if rw is None:
            self.skipTest("Deelregio19 not delivered")
        f10 = [c for c in rw["cases"].values() if c["factor"] == 1.0]
        ext = {round(float(c["m3"]["extern"].sum()), 3) for c in f10}
        self.assertEqual(ext, {0.0})


if __name__ == "__main__":
    unittest.main()
