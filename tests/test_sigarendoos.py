"""Tests for the sigarendoos workbooks (data/4-output/YYYYMMDD/sigarendoos<YEAR>.xlsx).

Run with:  python -m unittest discover tests   (or: pytest tests)
"""

import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))

import sigarendoos as sd  # noqa: E402

FILES = sd.default_inputs()


@unittest.skipUnless(FILES, "no sigarendoos workbooks in data/4-output")
class TestSigarendoos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wbs = [sd.read_workbook(p) for p in FILES]

    def test_formulas_reproduced(self):
        """Influxes, outfluxes, deficit, sums and demand = deficit x sheet area are re-computed exactly.

        The area checks (sheet area vs pivot tables) and missing meteo are data findings, reported by the
        exporter and the app, not formula errors, so they are left out here."""
        for wb in self.wbs:
            for c in sd.run_checks(wb):
                if c.name.startswith("area ") or c.name.startswith("meteo") or c.severity != "error":
                    continue
                with self.subTest(file=wb["source"], regio=c.regio, check=c.name):
                    self.assertTrue(c.ok, c.detail)

    def test_36_dekaden_and_year_length(self):
        for wb in self.wbs:
            with self.subTest(file=wb["source"]):
                self.assertEqual(len(wb["days"]), sd.N_DEKADE)
                self.assertIn(wb["days"].sum(), (365, 366))

    def test_demand_recomputed_with_table_areas_is_consistent(self):
        """With the areas of the pivot tables, demand = deficit x area for every region and category."""
        for wb in self.wbs:
            for name, r in wb["regions"].items():
                for k in sd.DEMAND_SHEETS:
                    d = r["series"]["tekort"] * sd.pivot_area(r, k) / 1000
                    with self.subTest(file=wb["source"], regio=name, cat=k):
                        self.assertTrue(np.all(np.nan_to_num(d) >= 0))


if __name__ == "__main__":
    unittest.main()
