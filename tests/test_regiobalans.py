"""Consistency tests for the regional summary output (uitvoer_<scenario>_<Deelregio>.xlsx).

Run with:  python -m unittest discover tests   (or: pytest tests)
"""

import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))

import regiobalans as rb  # noqa: E402

FILES = sorted(p for p in rb.DEFAULT_INPUT_DIR.glob("uitvoer_*.xlsx") if rb.is_summary_file(p))


@unittest.skipUnless(FILES, "no summary output in data/4-output")
class TestSummaryOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {p.name: rb.read_summary(p) for p in FILES}

    def test_all_checks_pass(self):
        for name, r in self.data.items():
            for c in rb.run_checks(r):
                with self.subTest(file=name, check=c.name):
                    self.assertTrue(c.ok, f"{c.name}: {c.detail}")

    def test_storage_change_closes_balance(self):
        """ins - outs - dS = 0 by construction; and dS is finite."""
        for name, r in self.data.items():
            s = r["series"]
            ds = rb.storage_change(s)
            ins = sum(s[k] for k in rb.BALANCE_IN)
            outs = sum(s[k] for k in rb.BALANCE_OUT) - s["wegzijging"]
            with self.subTest(file=name):
                self.assertTrue(np.isfinite(ds).all())
                np.testing.assert_allclose(ins - outs - ds, 0, atol=1e-9)

    def test_check_detects_inconsistency(self):
        """The check must fail if a profile's supply is perturbed."""
        r = next(r for r in self.data.values() if r["profiles"])
        r = {**r, "profiles": [dict(p) for p in r["profiles"]]}
        r["profiles"][0]["aanvoer_m3"] = r["profiles"][0]["aanvoer_m3"] + 1000.0
        failed = {c.name for c in rb.run_checks(r) if not c.ok}
        self.assertTrue(any("supply" in n for n in failed), failed)


class TestStorageChangeDefinition(unittest.TestCase):
    """On the full output the implied dS must equal the modelled storage change of zone 1 + 2."""

    FULL = sorted(rb.DEFAULT_INPUT_DIR.glob("uitvoer_volledig_*.xlsx"))

    @unittest.skipUnless(FULL, "no full output in data/4-output")
    def test_against_full_output(self):
        import waterbalance as wb
        for p in self.FULL:
            df, _ = wb.read_output(p)
            g = df.groupby("dekade")[[c for c in df if c.endswith("_m3")]].sum()
            ds_model = (g.voorraad1_einde_m3 + g.voorraad2_einde_m3 - g.voorraad1_begin_m3 - g.voorraad2_begin_m3).to_numpy()
            # summary terms rebuilt from the full output (flushing passes through the surface water only)
            s = {"prec": g.neerslag_m3, "aanvoer_opp": g.aanvoer_opp_m3, "aanvoer_gw": g.aanvoer_gw_m3,
                 "aanvoer_peil": 0 * g.neerslag_m3, "kwel": g.kwel_m3, "wegzijging": g.wegzijging_m3,
                 "eact": g.eta_m3, "afvoer": g.overstort2_m3}
            s = {k: v.to_numpy() for k, v in s.items()}
            with self.subTest(file=p.name):
                np.testing.assert_allclose(rb.storage_change(s), ds_model, atol=1e-3 * np.abs(ds_model).max())


if __name__ == "__main__":
    unittest.main()
