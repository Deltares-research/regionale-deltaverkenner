"""Water balance closure tests for the model output.

Run with:  python -m unittest discover tests   (or: pytest tests)
"""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))

import waterbalance as wb  # noqa: E402

FILES = sorted(p for p in (REPO / "data" / "4-output").glob(wb.DEFAULT_INPUT_GLOB) if not p.name.startswith("~$"))


@unittest.skipUnless(FILES, "no model output in data/4-output")
class TestModelOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {p.name: wb.read_output(p)[0] for p in FILES}

    def test_all_checks_pass(self):
        for name, df in self.data.items():
            for c in wb.run_checks(df):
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


if __name__ == "__main__":
    unittest.main()
