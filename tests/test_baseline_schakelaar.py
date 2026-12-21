# -*- coding: utf-8 -*-
"""Regressietest: de baselinescripts (afregeling UIT) mogen niet afhangen van de schakelaar
`afregeling_gebruiken` in blad Algemeen van de invoerwerkmap.
Zonder `afregeling=False` in de baselinescripts gaf schakelaar = 1 de fout
`ValueError: Worksheet named 'Regio_afregeling' not found` (zie CHANGELOG v1.1).
Draai vanuit een willekeurige map:  python tests/test_baseline_schakelaar.py
Exit-code 0 als run_meerjarig.een_jaar() draait en Deelregio4 (2018, afregeling uit) 34,06 mln m3 beregening geeft."""
import os, sys, unittest
HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "src", "model")); sys.path.insert(0, os.path.join(HIER, "..", "src", "runs"))
import run_meerjarig as RM

def controle():
    d = RM.een_jaar("Deelregio4", 2018)
    ref = 34.059
    print(f"Deelregio4 2018 beregening {d['beregening']:.3f}  ref {ref:.3f}")
    ok = abs(d["beregening"] - ref) < 0.01
    print("OK" if ok else "AFWIJKING")
    return ok


class TestBaselineSchakelaar(unittest.TestCase):
    def test_controle(self):
        self.assertTrue(controle())


if __name__ == "__main__":
    sys.exit(0 if controle() else 1)
