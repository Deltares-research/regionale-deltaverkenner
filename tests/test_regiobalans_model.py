"""Land use scenarios of the regional water balance app (src/analyze/regiobalans_model.py)."""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "analyze"))
import regiobalans_model as m  # noqa: E402

KM2 = 1e6


def rows(*recs):
    return pd.DataFrame(recs, columns=["bodemtype", "landgebruik", "beheer", "oppervlak_m2"])


def area(r, soil, lu, form=None):
    sel = (r.bodemtype == soil) & (r.landgebruik == lu)
    if form:
        sel &= r.beheer == form
    return float(r.loc[sel, "oppervlak_m2"].sum())


BASE = rows(
    ("Zand", "Gras", m.NB, 40 * KM2), ("Zand", "Gras", m.OPPP, 50 * KM2), ("Zand", "Gras", m.GW, 10 * KM2),
    ("Zand", "Natuurgrasland", m.NBP, 5 * KM2),
    ("Klei", "Gras", m.NBP, 20 * KM2), ("Klei", "Mais", m.OPPP, 10 * KM2),
    ("Klei", "Natuurgrasland", m.NB, 2 * KM2),
)


class TestApplyChanges(unittest.TestCase):
    def test_target_takes_management_of_destination(self):
        r, notes = m.apply_changes(BASE, [{"soil": "Zand", "from": "Gras", "to": "Natuurgrasland", "share": 0.5}])
        self.assertEqual(notes, [])
        self.assertAlmostEqual(area(r, "Zand", "Gras"), 50 * KM2)
        self.assertAlmostEqual(area(r, "Zand", "Natuurgrasland", m.NBP), 55 * KM2)   # all level management
        self.assertAlmostEqual(area(r, "Zand", "Gras", m.OPPP), 25 * KM2)           # proportional over forms
        self.assertAlmostEqual(area(r, "Klei", "Gras"), 20 * KM2)                   # other soil untouched

    def test_target_falls_back_to_region_then_to_peil_share(self):
        r, _ = m.apply_changes(BASE, [{"soil": "Zand", "from": "Gras", "to": "Mais", "share": 0.1}])
        self.assertAlmostEqual(area(r, "Zand", "Mais", m.OPPP), 10 * KM2)           # like Mais on Klei
        r, notes = m.apply_changes(BASE, [{"soil": "Zand", "from": "Gras", "to": "Loofbos", "share": 1}])
        self.assertEqual(len(notes), 1)
        self.assertAlmostEqual(area(r, "Zand", "Loofbos", m.NBP), 50 * KM2)        # peil share kept
        self.assertAlmostEqual(area(r, "Zand", "Loofbos", m.NB), 50 * KM2)         # no sprinkling

    def test_keep_and_custom(self):
        r, _ = m.apply_changes(BASE, [{"soil": "Zand", "from": "Gras", "to": "Mais", "share": 1, "management": "keep"}])
        self.assertAlmostEqual(area(r, "Zand", "Mais", m.GW), 10 * KM2)
        c = {"soil": "", "from": "Gras", "to": "Gras", "share": 0.5, "management": "custom",
             "sprinkled": 0.5, "groundwater": 0.2, "peil": 1}
        r, _ = m.apply_changes(BASE, [c])
        # management change only: half of the grass (50 + 10 km²) to 50% sprinkled, 20% of that from groundwater
        self.assertAlmostEqual(area(r, "Zand", "Gras"), 100 * KM2)
        self.assertAlmostEqual(area(r, "Zand", "Gras", m.GWP), 50 * KM2 * 0.5 * 0.2)
        self.assertAlmostEqual(area(r, "Klei", "Gras", m.NBP), 10 * KM2 + 10 * KM2 * 0.5)

    def test_moves_are_capped_and_area_kept(self):
        ch = [{"soil": "Zand", "from": "Gras", "to": "Natuurgrasland", "share": 0.8},
              {"soil": "Zand", "from": "Gras", "to": "Mais", "share": 0.5}]
        r, notes = m.apply_changes(BASE, ch)
        self.assertAlmostEqual(area(r, "Zand", "Gras"), 0.0)
        self.assertTrue(any("earlier changes" in n for n in notes))
        for soil in ("Zand", "Klei"):
            self.assertAlmostEqual(r[r.bodemtype == soil].oppervlak_m2.sum(), BASE[BASE.bodemtype == soil].oppervlak_m2.sum())
        self.assertTrue((r.oppervlak_m2 >= 0).all())

    def test_not_sprinkled_when_not_a_soil_profile(self):
        r, _ = m.apply_changes(BASE, [{"soil": "Zand", "from": "Gras", "to": "Open water", "share": 1, "management": "keep"}])
        self.assertAlmostEqual(area(r, "Zand", "Open water", m.NBP), 50 * KM2)
        self.assertAlmostEqual(area(r, "Zand", "Open water", m.NB), 50 * KM2)

    def test_invalid_changes(self):
        for c in ({"from": "Gras", "to": "Palmbomen", "share": 1}, {"from": "Gras", "to": "Mais", "share": 2},
                  {"soil": "Veen", "from": "Gras", "to": "Mais", "share": 1},
                  {"from": "Gras", "to": "Mais", "share": 1, "management": "random"},
                  {"from": "Gras", "to": "Mais", "share": 1, "management": "custom", "peil": 1.5}):
            with self.assertRaises(ValueError):
                m.apply_changes(BASE, [c])

    def test_form_split_sums_to_one(self):
        d = m.form_split(0.3, 0.6, 0.25)
        self.assertAlmostEqual(sum(d.values()), 1.0)
        self.assertAlmostEqual(m.shares({f: d[f] * 7 for f in m.FORMS})["area_m2"], 7.0)
        s = m.shares(d)
        self.assertAlmostEqual(s["peil"], 0.3)
        self.assertAlmostEqual(s["sprinkled"], 0.6)
        self.assertAlmostEqual(s["groundwater"], 0.25)


class TestScenarioRun(unittest.TestCase):
    """Deelregio 17, 2018: grass on sand to unmanaged nature lowers the inlet from outside the region."""

    @classmethod
    def setUpClass(cls):
        cls.base = m.run_entry("Deelregio17")
        rows_, _ = m.apply_changes(m.baseline_rows("Deelregio17"), [
            {"soil": "Zand", "from": "Gras", "to": "Natuurgrasland", "share": 1, "management": "custom",
             "sprinkled": 0, "groundwater": 0, "peil": 0}])
        cls.scen = m.run_entry("Deelregio17", rows=rows_, name=m.SCENARIO)

    @staticmethod
    def total(e, key):
        return sum(e["series"][key]) * e["area_m2"] / 1000 / 1e6   # mln m3

    def test_checks_pass(self):
        for e in (self.base, self.scen):
            self.assertEqual([c["name"] for c in e["checks"] if not c["ok"]], [])

    def test_inlet_drops(self):
        self.assertEqual(self.scen["scenario"], m.SCENARIO)
        self.assertAlmostEqual(self.base["area_m2"], self.scen["area_m2"], delta=1)
        self.assertAlmostEqual(self.total(self.scen, "extern") - self.total(self.base, "extern"), -21.8, delta=0.3)   # calibration set v2 (v1: -21.5)
        self.assertLess(self.total(self.scen, "aanvoer_peil"), self.total(self.base, "aanvoer_peil"))


    def test_full_balance_closes(self):
        for e in (self.base, self.scen):
            f = e["full"]
            L = {k: np.array(v) for k, v in f["land"].items()}
            self.assertLess(abs(L["residual_zone1"]).max(), 1.0)
            self.assertLess(abs(L["residual_zone2"]).max(), 1.0)
            ow = lambda k: sum(np.array(b["series"][k]) for b in f["buckets"])  # noqa: E731
            for b in f["buckets"]:
                self.assertLess(max(abs(x) for x in b["series"]["residual"]), 1.0)
            din = L["neerslag"] + ow("neerslag") + L["kwel"] + ow("kwel") + L["aanvoer_gw"] + L["doorspoeling"] + ow("extern")
            dout = L["eta"] + ow("verdamping") + L["wegzijging"] + ow("wegzijging") + ow("afvoer")
            ds = (L["voorraad1_einde"] + L["voorraad2_einde"] - L["voorraad1_begin"] - L["voorraad2_begin"]
                  + ow("voorraad_eind") - ow("voorraad_begin"))
            self.assertLess(abs(din - dout - ds).max(), 2.0)                       # m3 per dekade (rounding)
            self.assertAlmostEqual(ow("extern").sum() / 1e6, self.total(e, "extern"), places=2)
            self.assertAlmostEqual(f["area_land_m2"], e["area_m2"], delta=1)

if __name__ == "__main__":
    unittest.main()
