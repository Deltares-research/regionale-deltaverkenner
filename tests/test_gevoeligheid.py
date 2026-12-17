"""Tests for the Deelregio17 sensitivity viewer's workbook export."""

import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "5-visualize" / "gevoeligheid_app"))
import build_standalone as viewer  # noqa: E402


@unittest.skipUnless(viewer.DEFAULT_INPUT.exists(), "sensitivity workbook not present")
class TestSensitivityViewer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = viewer.read_data(viewer.DEFAULT_INPUT)
        cls.cases = {case["id"]: case for case in cls.data["cases"]}

    def test_baseline_and_grid_results(self):
        self.assertEqual(len(self.cases), 27)
        self.assertEqual(self.data["summer"], [10, 27])
        r1 = self.cases["R1"]
        self.assertIsNone(r1["fraction"])
        self.assertAlmostEqual(r1["year"]["buiten"], 62.2692971, places=6)
        self.assertAlmostEqual(r1["year"]["beregening"], 25.330199562, places=6)
        self.assertAlmostEqual(r1["year"]["eta"], 629.435099333, places=6)
        self.assertAlmostEqual(self.cases["G08"]["year"]["peil"], 181.899, places=2)
        self.assertAlmostEqual(self.cases["G05"]["summer"]["extern"], 69.574101281, places=6)
        self.assertAlmostEqual(r1["year"]["eta_pct"], 100 * r1["year"]["eta"] / r1["year"]["epot"])

    def test_uncached_formulas_are_recomputed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "uncached.xlsx"
            wb = load_workbook(viewer.DEFAULT_INPUT)
            wb.save(path)  # openpyxl does not retain cached formula results
            wb.close()
            result = viewer.read_data(path)
            baseline = next(c for c in result["cases"] if c["id"] == "R1")
            self.assertAlmostEqual(baseline["year"]["buiten"], 62.2692971, places=6)

    def test_missing_dekade_value_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "incomplete.xlsx"
            wb = load_workbook(viewer.DEFAULT_INPUT)
            wb["Dekade_uitvoer"]["E2"] = None
            wb.save(path)
            wb.close()
            with self.assertRaisesRegex(ValueError, "Missing or non-numeric output"):
                viewer.read_data(path)

    def test_different_region_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "other-region.xlsx"
            wb = load_workbook(viewer.DEFAULT_INPUT)
            wb["Parameters"]["B34"] = "Deelregio18"
            wb.save(path)
            wb.close()
            with self.assertRaisesRegex(ValueError, "Unsupported analysis assumption"):
                viewer.read_data(path)


if __name__ == "__main__":
    unittest.main()
