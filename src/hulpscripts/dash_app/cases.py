# -*- coding: utf-8 -*-
"""Opslag van cases als JSON-bestand per case (geen schrijfacties in Excel).

Een case bevat alleen wat de analist zelf heeft ingesteld: regio, meteo-/kwelkeuze en de
change-waarden (alleen cellen die niet 0 zijn). De baseline blijft in de werkmap met de tabel Landgebruik;
een case is dus altijd 'baseline van dat moment + deze wijzigingen'.
"""
import json
import re
from datetime import datetime
from pathlib import Path

import config

SCHEMA_VERSIE = 1
RESERVED = {config.BASELINE}


class CaseFout(ValueError):
    pass


def slug(naam: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", naam.strip(), flags=re.UNICODE).strip("_")
    return s.lower()


def controleer_naam(naam: str) -> str:
    naam = (naam or "").strip()
    if not naam:
        raise CaseFout("Geef de case een naam.")
    if naam.lower() in RESERVED:
        raise CaseFout(f"'{naam}' is gereserveerd voor de baseline; kies een andere naam.")
    if not slug(naam):
        raise CaseFout("De casenaam moet letters of cijfers bevatten.")
    return naam


def _pad(naam: str, map_=None) -> Path:
    return Path(map_ or config.CASES_DIR) / f"{slug(naam)}.json"


def bewaar_case(naam, regio, meteo: dict, schrikkeljaar: bool, wijzigingen: list,
                opmerking: str = "", map_=None) -> Path:
    """wijzigingen: lijst dicts {bodemtype, landgebruik, beheer, delta_m2} (alleen niet-0)."""
    naam = controleer_naam(naam)
    pad = _pad(naam, map_)
    pad.parent.mkdir(parents=True, exist_ok=True)
    nu = datetime.now().isoformat(timespec="seconds")
    aangemaakt = nu
    if pad.exists():
        try:
            aangemaakt = json.loads(pad.read_text(encoding="utf-8")).get("aangemaakt", nu)
        except (OSError, ValueError):
            pass
    inhoud = {
        "schema_versie": SCHEMA_VERSIE,
        "naam": naam,
        "regio": regio,
        "meteo": dict(meteo),
        "schrikkeljaar": bool(schrikkeljaar),
        "opmerking": opmerking or "",
        "wijzigingen": [
            {"bodemtype": w["bodemtype"], "landgebruik": w["landgebruik"],
             "beheer": w["beheer"], "delta_m2": float(w["delta_m2"])}
            for w in wijzigingen
        ],
        "excel_bestand": Path(config.EXCEL_PAD).name,
        "landgebruik_bestand": Path(config.LANDGEBRUIK_PAD).name,
        "aangemaakt": aangemaakt,
        "gewijzigd": nu,
    }
    # eerst naar tijdelijk bestand, dan vervangen: een crash laat geen halve case achter
    tmp = pad.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(inhoud, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(pad)
    return pad


def laad_case(bestandsnaam_of_naam: str, map_=None) -> dict:
    pad = Path(map_ or config.CASES_DIR) / (bestandsnaam_of_naam if bestandsnaam_of_naam.endswith(".json")
                                            else f"{slug(bestandsnaam_of_naam)}.json")
    try:
        case = json.loads(pad.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CaseFout(f"Case '{bestandsnaam_of_naam}' bestaat niet (meer).")
    except ValueError as e:
        raise CaseFout(f"Case-bestand {pad.name} is geen geldige JSON: {e}")
    for sleutel in ("naam", "regio", "meteo", "wijzigingen"):
        if sleutel not in case:
            raise CaseFout(f"Case-bestand {pad.name} mist het veld '{sleutel}'.")
    return case


def lijst_cases(map_=None) -> list:
    """[{'label': 'naam (regio)', 'value': 'bestand.json'}], nieuwste eerst."""
    map_ = Path(map_ or config.CASES_DIR)
    if not map_.exists():
        return []
    items = []
    for p in map_.glob("*.json"):
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            items.append((c.get("gewijzigd", ""), {"label": f"{c['naam']}  ({c['regio']})", "value": p.name}))
        except (OSError, ValueError, KeyError):
            continue
    return [i for _, i in sorted(items, key=lambda x: x[0], reverse=True)]


def verwijder_case(bestandsnaam: str, map_=None) -> None:
    pad = Path(map_ or config.CASES_DIR) / bestandsnaam
    if pad.parent.resolve() != Path(map_ or config.CASES_DIR).resolve():
        raise CaseFout("Ongeldig bestandspad.")
    pad.unlink(missing_ok=True)
