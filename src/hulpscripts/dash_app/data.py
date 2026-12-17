# -*- coding: utf-8 -*-
"""Inlezen van de basisdata (met cache op wijzigingstijd).

  - de tabel Landgebruik (baseline van alle regio's) uit de werkmap LandgebruiksOppervlaktes_peil.xlsx
  - de scenario-opties voor meteo, kwel en wegzijging uit de invoerwerkmap (scenario_invoer_template.xlsx)
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd

import config
from regiomodel import beschikbare_scenarios

TIJDREEKS_BLADEN = ("Neerslag", "Potverdamping", "Kwel", "Wegzijging")


def _mtime(pad) -> float:
    return Path(pad).stat().st_mtime


@lru_cache(maxsize=4)
def _lees_landgebruik(pad: str, mtime: float) -> pd.DataFrame:
    lg = pd.read_excel(pad, sheet_name="Landgebruik")
    if "oppervlak_m2" not in lg.columns:
        raise KeyError("Blad Landgebruik heeft geen kolom 'oppervlak_m2'.")
    lg["oppervlak_m2"] = pd.to_numeric(lg["oppervlak_m2"], errors="coerce")
    if lg["oppervlak_m2"].isna().any():
        raise ValueError("Blad Landgebruik bevat lege of niet-numerieke oppervlakken. "
                         "(Formules? Open en sla het bestand eerst op in Excel.)")
    onbekend = sorted(set(lg["beheer"]) - set(config.BEHEERVORMEN))
    if onbekend:
        raise ValueError(f"Blad Landgebruik bevat onbekende beheervorm(en) {onbekend}; "
                         f"verwacht: {config.BEHEERVORMEN}.")
    return lg


def landgebruik_tabel(pad=None) -> pd.DataFrame:
    """Hele platte tabel Landgebruik (kopie, zodat aanroepers hem mogen wijzigen)."""
    pad = str(pad or config.LANDGEBRUIK_PAD)
    return _lees_landgebruik(pad, _mtime(pad)).copy()


@lru_cache(maxsize=4)
def _scenario_opties(pad: str, mtime: float) -> dict:
    return {blad: beschikbare_scenarios(pad, blad) for blad in TIJDREEKS_BLADEN}


def scenario_opties(pad=None) -> dict:
    """{'Neerslag': [...], 'Potverdamping': [...], 'Kwel': [...], 'Wegzijging': [...]}"""
    pad = str(pad or config.EXCEL_PAD)
    return _scenario_opties(pad, _mtime(pad))


def regios(tabel: pd.DataFrame) -> list:
    return list(dict.fromkeys(tabel["regio"]))


def standaard_meteo(regio: str, opties: dict) -> dict:
    """Standaard meteo- en kwelkeuze voor een regio.
    Volgorde: kolom met de regionaam, dan config.METEO_UITZONDERING, dan de eerste kolom
    (voor kwel/wegzijging dus 'Basis' als er geen regiokolom is)."""
    def kies(blad):
        namen = opties[blad]
        for kandidaat in (regio, config.METEO_UITZONDERING.get(regio)):
            if kandidaat in namen:
                return kandidaat
        return namen[0] if namen else None
    return {"neerslag": kies("Neerslag"), "potverdamping": kies("Potverdamping"),
            "kwel": kies("Kwel"), "wegzijging": kies("Wegzijging")}
