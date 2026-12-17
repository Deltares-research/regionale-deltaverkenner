# -*- coding: utf-8 -*-
"""Stationaire capillaire opstijging uit het grondwater volgens Mualem-van Genuchten (Staringreeks).

Stationaire opwaartse flux Q (cm/d) door een homogene laag, grondwaterstand op z=0, zuigspanning psi (cm) = -h:
    z(psi_top; Q) = integraal_0^psi_top  dpsi / (1 + Q / K(psi))
z is de kritieke z-afstand uit tabel 4 van het rapport (hoogte boven het grondwater waarop psi_top bereikt wordt bij flux Q).
Hier omgekeerd: voor een afstand d en een zuigspanning psi_top aan de bovenkant: welke maximale flux Q hoort erbij.
"""
import numpy as np
from scipy.optimize import brentq

def K_rel(psi, par):
    tr, ts, ks, a, lam, n = par
    m = 1.0 - 1.0 / n
    se = (1.0 + (a * np.asarray(psi, float)) ** n) ** (-m)
    return ks * se ** lam * (1.0 - (1.0 - se ** (1.0 / m)) ** m) ** 2

def z_afstand(Q_cm_d, psi_top, par, npts=4000):
    psi = np.concatenate(([0.0], np.geomspace(1e-3, psi_top, npts)))
    f = 1.0 / (1.0 + Q_cm_d / np.maximum(K_rel(psi, par), 1e-300))
    return float(np.trapezoid(f, psi)) if hasattr(np, "trapezoid") else float(np.trapz(f, psi))

def q_max(d_cm, psi_top, par):
    """Maximale stationaire flux (cm/d) bij afstand d_cm (cm) tussen grondwater en bovenkant, zuigspanning psi_top."""
    if d_cm >= psi_top:
        return 0.0
    g = lambda lq: z_afstand(10.0 ** lq, psi_top, par) - d_cm
    return 10.0 ** brentq(g, -8, 6, xtol=1e-6)
