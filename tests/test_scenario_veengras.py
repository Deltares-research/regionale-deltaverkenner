# -*- coding: utf-8 -*-
"""Test scenario veengras (Deelregio17, 2018): oppervlak blijft gelijk, baseline gelijk aan een gewone run, referentiewaarden."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'model'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'runs'))
from pad import *
import pandas as pd
import run_scenario_veengras as S

def controle():
    t = S.tabel()
    tot = t.groupby("scenario")["oppervlak_m2"].sum()
    assert (tot - tot["baseline"]).abs().max() < 1e-3, "totaal oppervlak verschilt per scenario"
    g = t[(t.landgebruik == "Gras") & t.bodemtype.isin(["Veen", "Moer"]) & (t.oppervlak_m2 > 0)]
    assert not g[g.scenario == "pl_beide"].beheer.ne("niet beheerd").any(), "pl_beide: gras op veen/moer moet niet beheerd zijn"
    assert not g[g.scenario == "br_beide"].beheer.str.startswith("beregend").any(), "br_beide: geen beregend gras meer"
    res = {}
    for s in ("baseline", "br_beide", "pl_beide"):
        r = S.een((s, 2018, False)); assert "fout" not in r, r; res[s] = r["kern"]
    b, br, pl = res["baseline"], res["br_beide"], res["pl_beide"]
    assert abs(b["extern"] - 157.645) < 0.01 and abs(pl["extern"] - 118.808) < 0.01, (b["extern"], pl["extern"])
    assert abs(pl["peilaanvulling"] - b["peilaanvulling"] + 41.86) < 0.05
    assert abs(br["extern"] - b["extern"]) < 0.5 and abs(br["beregening_opp"] - b["beregening_opp"] + 0.41) < 0.02
    assert abs(pl["eta_land"] - b["eta_land"]) < 0.5
    print("test_scenario_veengras OK; D17 2018 inlaat basis %.2f, peil uit %.2f, beregening uit %.2f mln m3" % (b["extern"], pl["extern"], br["extern"]))
    return True


class TestScenarioVeengras(unittest.TestCase):
    def test_controle(self):
        self.assertTrue(controle())


if __name__ == "__main__":
    sys.exit(0 if controle() else 1)
