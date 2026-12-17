"""
Architectuurschets: SoilProfile / Boezem / Region klassen voor de regionale
waterbalans, als Python/pandas-opvolger van het Excel-model
(wortelzone_waterbalans_model.xlsx).

Dit is een ONTWERP-schets, geen werkende implementatie: method bodies
tonen de kernlogica waar die de architectuur verduidelijkt, maar zijn niet
getest en missen randgevallen-afhandeling (bv. de MAX(voorraad,0.1)-vangrail-
subtiliteiten uit het Excel-model). Zie het bijbehorende projectdocument
("python-soilprofile-boezem-architectuur.md") voor de volledige toelichting,
de discussie die tot deze opzet leidde, en openstaande vervolgstappen.

Eigendomshiërarchie (strikt genest, niets gedeeld tussen takken):

    Region --(1:N)--> Boezem --(1:N)--> SoilProfile

Eenrichtings-afhankelijkheid: een SoilProfile rekent volledig zelfstandig
door (geen boezempeil-terugkoppeling, zelfde aanname als het Excel-model).
Dat betekent: fase 1 = alle SoilProfile.run() onafhankelijk van elkaar
(in principe parallelliseerbaar/vectoriseerbaar als het aantal profielen
ooit groot wordt), fase 2 = Boezem.run() per boezem, gevoed door de
al-berekende boundary-outputs van fase 1.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import numpy as np
import pandas as pd


N_DECADES = 36  # vast per jaar, net als in het Excel-model


# ---------------------------------------------------------------------------
# Parameter-datastructuren
# ---------------------------------------------------------------------------

class InterventieStrategie(Enum):
    GEEN = "geen"
    BOVEN_KRITIEKE_GRENS = "boven_kritieke_grens"
    OP_MAXIMUM = "op_maximum"


@dataclass
class BodemParameters:
    """Uit ParameterLibrary, per bodemtype (BOFEK-hoofdklasse)."""
    smax1: float          # veldcapaciteit wortelzone (mm)
    smax2: float          # bergingscapaciteit grondwaterzone (mm)
    kritische_fractie: float
    max_capillaire_opstijging: float  # mm/dag


@dataclass
class ChlorideParameters:
    """Per profiel; c_beregeningswater alleen relevant als irrigation=True.
    Dit is de ene bewuste afwijking t.o.v. het Excel-model: daar kreeg
    interventiewater expliciet GEEN eigen concentratie (zie "Zoutbalans-
    scope" in wortelzone-model-deelgebied-koppeling.md); hier wel."""
    c0_zone1: float
    c0_zone2: float
    drempel: float
    c_kwelwater: float
    c_spoelwater: float
    c_neerslag: float
    c_beregeningswater: Optional[float] = None


@dataclass
class ProfileSpec:
    """
    Eén rij uit de profieltabel — vervangt de vaste "5 bodemtypen x 2
    irrigatiestatussen"-aanname volledig. Hoeveel profielen een boezem of
    regio heeft, volgt puur uit hoeveel rijen er in de tabel staan, zie
    build_from_profile_table() onderaan.
    """
    profile_id: str
    region_id: str
    boezem_id: str
    soil_type: str
    irrigation: bool
    area_ha: float
    gewasmix: dict[str, float]          # landgebruikstype -> fractie, som=1.0
    kwel_wegzijging: pd.Series          # 36 dekaden, mm — PROFIEL-eigen, niet regionaal
    chloride: ChlorideParameters
    s0_zone1: float
    s0_zone2: float
    interventie_strategie: InterventieStrategie = InterventieStrategie.GEEN
    doorspoeling_cap: float = float("inf")


# ---------------------------------------------------------------------------
# SoilProfile
# ---------------------------------------------------------------------------

@dataclass
class ProfileBoundaryOutput:
    """
    Het volledige contract tussen SoilProfile en Boezem — en meer niet.
    Beide reeksen zijn ABSOLUUT (volume resp. massa, niet mm of mg/m²),
    berekend met dit profiel se EIGEN oppervlak. Daardoor kan Boezem ze
    zonder gewogen-gemiddelde-formule gewoon optellen, en pas daarna, met
    zijn eigen totale oppervlak, teruggerekenen naar mm/concentratie.
    Boezem heeft geen enkele andere kennis van een SoilProfile nodig dan
    dit object (plus area_ha, voor de noemer van die terugrekening).
    """
    water_volume_m3: pd.Series   # 36 dekaden
    salt_mass_mg: pd.Series      # 36 dekaden


class SoilProfile:
    """
    Eén bodemtype x irrigatiestatus-profiel: zone1 (wortelzone) + zone2
    (grondwaterzone), inclusief volledige chloridebalans. Correspondeert
    met kolommen K-BM van het huidige Excel-rekenblad, MINUS de
    boezem-eigen kolommen (AY-BU) — die horen nu bij Boezem, niet hier.
    """

    def __init__(self, spec: ProfileSpec, bodem: BodemParameters):
        self.spec = spec
        self.bodem = bodem
        self.results: Optional[pd.DataFrame] = None

    def run(self, precipitation: pd.Series, epot: pd.Series,
            kc_vector: np.ndarray) -> pd.DataFrame:
        """
        precipitation/epot: Region-eigen, hier als ARGUMENT meegegeven
        (niet op self opgeslagen) — dat is precies het verschil met
        kwel_wegzijging, die wél op self.spec staat omdat die profiel-eigen
        is. kc_vector: 36 gewogen Kc-waarden, voorberekend door
        ParameterLibrary.get_kc_vector() uit self.spec.gewasmix.

        Retourneert een DataFrame met alle interne kolommen (zone1 + zone2,
        water + zout) en bewaart hem op self.results, zodat
        self.boundary_output() 'm later kan uitlezen.
        """
        s = self.spec
        b = self.bodem
        df = pd.DataFrame(index=range(1, N_DECADES + 1))

        df["neerslag"] = precipitation.values
        df["epot_pot"] = epot.values * kc_vector
        df["kwel_wegzijging"] = s.kwel_wegzijging.values

        # --- Zone 1 (wortelzone): percolatie, capillaire opstijging, Ks/ETa ---
        # (kernlogica identiek aan Excel K-AT; "dekade 0" als seed-waarde
        # i.p.v. een losse rij-1-uitzonderingsformule — zelfde patroon als
        # het Excel-model sinds 1 nov 2026, zie het project-doc
        # "Dekade 0 — initiële waarden als losse rij" voor de aanleiding.)
        voorraad1 = np.empty(N_DECADES + 1)
        voorraad1[0] = s.s0_zone1          # "dekade 0"
        cl1 = np.empty(N_DECADES + 1)
        cl1[0] = s.chloride.c0_zone1

        interventie = np.zeros(N_DECADES)
        doorspoeling = np.zeros(N_DECADES)
        percolatie_naar_zone2 = np.zeros(N_DECADES)
        vracht_percolatie = np.zeros(N_DECADES)
        # ... (volledige per-dekade lus hier bewust weggelaten — zie
        # water_zoutbalans_model.py voor de uitgewerkte Excel-equivalente
        # formules per stap. Dit is een architectuurschets, geen
        # geverifieerde implementatie.)

        # --- Irrigatie-chloridevracht: NIEUW t.o.v. het Excel-model ---
        if s.irrigation and s.chloride.c_beregeningswater is not None:
            vracht_irrigatie = interventie * s.chloride.c_beregeningswater
        else:
            vracht_irrigatie = np.zeros(N_DECADES)
        # ^ deze term moet zowel de zoutmassa-balans van zone1 voeden als
        # de bijbehorende term op de IN-kant van de balans-sluit-check
        # (self.balans_sluit() onderaan) — anders rapporteert elk
        # geïrrigeerd profiel straks ten onrechte "Nee".

        # --- Zone 2 (grondwaterzone): analoog, gevoed door percolatie +
        #     dit profiel se EIGEN kwel_wegzijging ---
        voorraad2 = np.empty(N_DECADES + 1)
        voorraad2[0] = s.s0_zone2
        cl2 = np.empty(N_DECADES + 1)
        cl2[0] = s.chloride.c0_zone2

        overstort_naar_boezem = np.zeros(N_DECADES)       # mm, dit profiel se eigen opp.
        vracht_overstort = np.zeros(N_DECADES)             # mg/m², idem
        extra_afvoer_spoeling = np.zeros(N_DECADES)        # mm
        vracht_afvoer_spoeling = np.zeros(N_DECADES)       # mg/m²
        # ... (idem, lus weggelaten)

        df["overstort_naar_boezem_mm"] = overstort_naar_boezem
        df["extra_afvoer_spoeling_mm"] = extra_afvoer_spoeling
        df["vracht_overstort"] = vracht_overstort
        df["vracht_afvoer_spoeling"] = vracht_afvoer_spoeling

        self.results = df
        return df

    def boundary_output(self) -> ProfileBoundaryOutput:
        """Zet de interne mm / mg-per-m² kolommen om naar absolute
        volumes/massa's met dit profiel se eigen oppervlak — het enige dat
        Boezem ooit van een SoilProfile te zien krijgt."""
        if self.results is None:
            raise RuntimeError("run() moet eerst aangeroepen zijn")
        area_m2 = self.spec.area_ha * 10_000
        df = self.results
        water_mm = df["overstort_naar_boezem_mm"] + df["extra_afvoer_spoeling_mm"]
        salt_mg_per_m2 = df["vracht_overstort"] + df["vracht_afvoer_spoeling"]
        return ProfileBoundaryOutput(
            water_volume_m3=water_mm / 1000 * area_m2,
            salt_mass_mg=salt_mg_per_m2 * area_m2,
        )

    def balans_sluit(self) -> bool:
        """Zelfde telescoping-sum-bewijs als in het Excel-model (IN - UIT =
        delta-voorraad, opgeteld over het jaar), nu inclusief de
        irrigatie-vrachtterm wanneer irrigation=True."""
        ...


# ---------------------------------------------------------------------------
# Boezem
# ---------------------------------------------------------------------------

class Boezem:
    """
    Eén gedeeld oppervlaktewater/boezem-compartiment. Eigendom van precies
    één Region; bevat een of meer SoilProfile-instanties die NOOIT door een
    andere Boezem gedeeld worden. Draait pas ná fase 1 (alle profielen al
    gerund), en kent zelf geen bodemfysica — alleen aggregatie + eigen
    waterbalans/zoutbalans, exact zoals het huidige Excel-boezemblok
    (AY-BU), nu gevoed door N bronnen i.p.v. 1.
    """

    def __init__(self, boezem_id: str, smax_boezem_mm: float, s0_boezem: float,
                 c0_boezem: float):
        self.boezem_id = boezem_id
        self.smax_boezem_mm = smax_boezem_mm   # mm over DIT boezem se eigen opp.
        self.s0_boezem = s0_boezem
        self.c0_boezem = c0_boezem
        self.profiles: list[SoilProfile] = []
        self.results: Optional[pd.DataFrame] = None

    def add_profile(self, profile: SoilProfile) -> None:
        self.profiles.append(profile)

    @property
    def total_area_m2(self) -> float:
        return sum(p.spec.area_ha for p in self.profiles) * 10_000

    def run(self) -> pd.DataFrame:
        """
        Aggregeert de boundary-outputs van alle profielen (plain optellen,
        want al absoluut — zie ProfileBoundaryOutput), rekent terug naar
        mm/concentratie met dit boezem se eigen totale oppervlak, en draait
        dezelfde waterbalans/zoutbalans-logica als het huidige Excel-boezem-
        blok.
        """
        outputs = [p.boundary_output() for p in self.profiles]
        total_water_m3 = sum(o.water_volume_m3 for o in outputs)
        total_salt_mg = sum(o.salt_mass_mg for o in outputs)

        instroom_mm = total_water_m3 / self.total_area_m2 * 1000
        instroom_concentratie = total_salt_mg / total_water_m3.replace(0, np.nan)

        voorraad = np.empty(N_DECADES + 1)
        voorraad[0] = self.s0_boezem
        cl = np.empty(N_DECADES + 1)
        cl[0] = self.c0_boezem
        uitwatering = np.zeros(N_DECADES)
        vracht_uitwatering = np.zeros(N_DECADES)
        # ... (lus weggelaten — identiek aan Excel AZ-BU, nu met
        # instroom_mm / instroom_concentratie als bron i.p.v. AW/BK)

        df = pd.DataFrame({
            "instroom_mm": instroom_mm,
            "uitwatering_mm": uitwatering,
            "vracht_uitwatering": vracht_uitwatering,
        }, index=range(1, N_DECADES + 1))
        self.results = df
        return df


# ---------------------------------------------------------------------------
# Region + ParameterLibrary + orchestratie
# ---------------------------------------------------------------------------

@dataclass
class Region:
    """Precipitation/epot zijn hier Region-eigen en gedeeld door alle
    boezems/profielen eronder — in tegenstelling tot kwel_wegzijging, die
    profiel-eigen is (zie ProfileSpec)."""
    region_id: str
    precipitation: pd.Series   # 36 dekaden
    epot: pd.Series
    boezems: dict[str, Boezem] = field(default_factory=dict)
    _param_library: Optional["ParameterLibrary"] = None

    def run(self) -> None:
        for boezem in self.boezems.values():
            for profile in boezem.profiles:
                kc_vector = self._param_library.get_kc_vector(profile.spec.gewasmix)
                profile.run(self.precipitation, self.epot, kc_vector)
        for boezem in self.boezems.values():
            boezem.run()


class ParameterLibrary:
    """Laadt de BOFEK-bodemtabel + gewasfactoren-tabel uit externe
    bestanden — generaliseert het huidige Referentiedata/Gewasfactoren-
    paar. Geen enkel getal wordt in SoilProfile/Boezem hardgecodeerd."""

    def __init__(self, bofek_path: str, crop_factor_path: str):
        self._bofek = pd.read_csv(bofek_path, index_col="soil_type")
        self._crop_factors = pd.read_csv(crop_factor_path, index_col="landgebruik")

    def get_bodem_parameters(self, soil_type: str) -> BodemParameters:
        row = self._bofek.loc[soil_type]
        return BodemParameters(
            smax1=row["smax1"], smax2=row["smax2"],
            kritische_fractie=row["kritische_fractie"],
            max_capillaire_opstijging=row["max_cap_opstijging"],
        )

    def get_kc_vector(self, gewasmix: dict[str, float]) -> np.ndarray:
        """Gewogen Kc per dekade — zelfde SUMPRODUCT-logica als Excel-
        kolom H, nu als vector-operatie i.p.v. 36x een los SUMPRODUCT."""
        kc = np.zeros(N_DECADES)
        for landgebruik, fractie in gewasmix.items():
            kc += fractie * self._crop_factors.loc[landgebruik].values
        return kc


def build_from_profile_table(
    table: pd.DataFrame,
    regions_meteo: dict[str, tuple[pd.Series, pd.Series]],
    param_library: ParameterLibrary,
) -> dict[str, Region]:
    """
    Bouwt de volledige Region/Boezem/SoilProfile-boom uit één platte tabel
    (één rij per profiel, kolommen ~ ProfileSpec) + een per-regio
    meteo-lookup. Dit is het ENIGE punt waar een vaste "5 bodemtypen x 2
    irrigatiestatussen"-aanname zou kunnen binnensluipen als je 'm
    hardcodeert — hier komt de profielvorm volledig uit `table`, dus een
    regio met 2 of met 15 profielen kost geen enkele codewijziging.
    """
    regions: dict[str, Region] = {}
    for region_id, group in table.groupby("region_id"):
        precip, epot = regions_meteo[region_id]
        region = Region(region_id=region_id, precipitation=precip, epot=epot,
                         _param_library=param_library)
        for boezem_id, bgroup in group.groupby("boezem_id"):
            first = bgroup.iloc[0]
            boezem = Boezem(
                boezem_id=boezem_id,
                smax_boezem_mm=first["smax_boezem_mm"],
                s0_boezem=first["s0_boezem"],
                c0_boezem=first["c0_boezem"],
            )
            for _, row in bgroup.iterrows():
                spec = ProfileSpec(
                    profile_id=row["profile_id"], region_id=region_id,
                    boezem_id=boezem_id, soil_type=row["soil_type"],
                    irrigation=row["irrigation"], area_ha=row["area_ha"],
                    gewasmix=row["gewasmix"], kwel_wegzijging=row["kwel_wegzijging"],
                    chloride=row["chloride"], s0_zone1=row["s0_zone1"],
                    s0_zone2=row["s0_zone2"],
                )   # zie ProfileSpec-docstring voor de volledige velden-lijst
                bodem = param_library.get_bodem_parameters(spec.soil_type)
                boezem.add_profile(SoilProfile(spec, bodem))
            region.boezems[boezem_id] = boezem
        regions[region_id] = region
    return regions
