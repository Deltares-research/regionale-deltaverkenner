"""LHM 4.3.3 demand reference (src/4-analyze/lhm.py)."""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "4-analyze"))
import lhm  # noqa: E402

YEARLY = lhm.LHM_DIR / "VraagTekort_jaar2018_m3jaar.csv"


@unittest.skipUnless(YEARLY.exists(), "LHM results not present in data/1-external")
class TestLHM(unittest.TestCase):
    def test_dekaden_cover_the_year(self):
        self.assertEqual(lhm.dekade_seconds(2018).sum(), 365 * 86400)

    def test_region_number(self):
        self.assertEqual(lhm.region_number("Deelregio17"), 17)
        self.assertIsNone(lhm.region_number("Kampereiland"))

    def test_all_regions_and_yearly_totals(self):
        # sprinkling and Mozart flushing reproduce the yearly file exactly with calendar dekaden
        year = pd.read_csv(YEARLY, index_col=0)
        for n in range(1, 22):
            v = lhm.read_vraag(n)
            self.assertIsNotNone(v, n)
            for k in ["beregening", "doorspoeling_mz"]:
                self.assertAlmostEqual(v[k].sum(), year.loc[f"Region{n}", lhm.VRAAG[k]], delta=1.0)
            np.testing.assert_allclose(v["totaal"], v["doorspoeling"] + v["peilbeheer"] + v["beregening"], atol=1e-3)

    def test_missing_region(self):
        self.assertIsNone(lhm.read_vraag(None))
        self.assertIsNone(lhm.read_vraag(99))


if __name__ == "__main__":
    unittest.main()
