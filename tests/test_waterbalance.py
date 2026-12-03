"""Water balance closure tests for the model output.

Run with:  python -m unittest discover tests   (or: pytest tests)
"""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))

import waterbalance as wb  # noqa: E402

FILES = wb.default_inputs()  # full output of the newest dated folder in data/4-output


@unittest.skipUnless(FILES, "no model output in data/4-output")
class TestModelOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {p.name: wb.read_output(p)[0] for p in FILES}

    def test_all_checks_pass(self):
        for p in FILES:
            name, df = p.name, self.data[p.name]
            for c in wb.run_checks(df, ow=wb.read_open_water(p)):
                with self.subTest(file=name, check=c.name):
                    self.assertTrue(c.ok, f"{c.name}: {c.detail}")

    def test_annual_closure_per_profile(self):
        for name, df in self.data.items():
            res = wb.zone_residuals(df).groupby("profiel")[["rest_zone1_mm", "rest_zone2_mm"]].sum()
            with self.subTest(file=name):
                self.assertLess(res.abs().to_numpy().max(), wb.TOLERANCE_MM * wb.N_DEKADE)

    def test_check_detects_broken_balance(self):
        """The check must fail if a flux is perturbed."""
        df = next(iter(self.data.values())).copy()
        df.loc[df.index[5], "percolatie_mm"] += 1.0
        failed = {c.name for c in wb.run_checks(df) if not c.ok}
        self.assertTrue(any("zone 1" in n for n in failed))
        self.assertTrue(any("zone 2" in n for n in failed))

    def test_open_water_check_detects_broken_balance(self):
        """The open water checks must fail if a bucket term is perturbed."""
        for p in FILES:
            ow = wb.read_open_water(p)
            if ow is None:
                continue
            df = self.data[p.name]
            ow = ow.copy()
            ow.loc[ow.index[3], "instroom_land_m3"] += 1000.0
            failed = {c.name for c in wb.run_checks(df, ow=ow) if not c.ok}
            self.assertTrue(any("open water closure" in n for n in failed), failed)
            self.assertTrue(any("instroom_land" in n for n in failed), failed)
            return
        self.skipTest("no output with open water")


if __name__ == "__main__":
    unittest.main()
