"""
Onbeheerd en beheerd bodemprofiel -- twee concrete profielklassen, elk met
TWEE onderling verbonden bodemreservoirs (wortelzone + grondwaterzone).

Vereenvoudiging t.o.v. de volledige architectuurschets
(soilprofile_boezem_architectuur_schets.py), bewust en voorlopig:

1. Precies twee concrete klassen i.p.v. een data-gedreven profieltabel:
   OnbeheerdProfiel (natuurlijke cyclus, geen ingrepen) en BeheerdProfiel
   (beregening tot veldcapaciteit + doorspoeling tot onder de kritische
   grens). Gedeeld gedrag staat in BodemProfielBase; de twee concrete
   klassen verschillen alleen in twee kleine hook-methoden (_beregening,
   _doorspoeling) -- template-method-patroon.
2. De kritische chlorideconcentratie (drempel) komt uit het gewas, niet uit
   de bodem -- vandaar dat dit een constructieparameter van BeheerdProfiel
   is (bedoeld om buiten deze klas, via de gewasmix, te worden opgezocht;
   zie de docstring bij BeheerdProfiel), niet iets dat uit BodemParameters
   of soil_type komt.

TWEE bodemreservoirs (herzien na gebruikersfeedback -- de eerdere versie van
dit bestand had ten onrechte maar één reservoir):

- **Zone 1 (wortelzone)**: ontvangt neerslag en (bij BeheerdProfiel)
  beregening, levert gewasverdamping, percoleert naar zone 2 bij
  overschrijding van Smax1.
- **Zone 2 (grondwater)**: ontvangt zone 1's percolatie en kwel/wegzijging
  (als twee gescheiden reeksen, zie onderaan), levert capillaire opstijging
  terug naar zone 1 bij een tekort daar, stort over zodra Smax2 wordt
  overschreden -- dié overstort (plus de hieronder genoemde bypass) is wat
  het profiel als geheel verlaat.

Dit volgt dezelfde structuur als het Excel-model se zone 1/zone 2-koppeling
(zie het projectdocument "wortelzone-model-deelgebied-koppeling.md", secties
"Twee zones + boezem" en "Zoutbalans afgemaakt: zone 2 + boezem"), met
dezelfde truc om de koppeling in één pass oplosbaar te houden zonder
solver/iteratie: de capillaire-opstijgingslimiet wordt begrensd door zone
2's voorraad aan het BEGIN van de dekade (= vorige dekade se eindstand, dus
al bekend), niet door een nog te berekenen eindstand van zone 2 in dezelfde
dekade. Zie de docstring bij BodemProfielBase voor het volledige mechanisme,
inclusief waarom de spoeling-geïnduceerde extra overstort uit zone 1 zone 2
bewust overslaat (bypass, net als in het Excel-model).

De boezem zelf (de aggregatie over meerdere profielen) hoort niet bij deze
klassen -- zie het projectdocument "python-soilprofile-boezem-architectuur.md".

**Bugfix: ETa werd niet begrensd tot het beschikbare water -- gevonden 10
nov 2026 bij het testen met (realistischer) Excel-invoer.** Zodra zone 1
volledig uitdroogt (voorraad1_voor_ks < gevraagde ETa, bv. bij hoge
potentiële verdamping t.o.v. een kleine wortelzone), telde de balans-check
voorheen de volle, ongemaskeerde ETa-vraag mee als "verdampt water" --
alsof er meer water verdampt dan er daadwerkelijk is. Dat liet de
waterbalans van zone 1 stilletjes lekken (gevonden doordat `balans_sluit()`
`False` gaf bij realistische Excel-invoer, terwijl alle eerdere synthetische
testdata dit scenario toevallig nooit raakte). Opgelost door ETa te
begrenzen tot wat beschikbaar is (`eta = min(eta_gevraagd, voorraad1_voor_ks)`)
en het verschil apart bij te houden als `tekort_vocht` -- zelfde onderscheid
als de kolommen ETa/Tekort in het Excel-model. Zie de docstring bij de
Ks/ETa-stap in `run()` voor de details, en de regressietest in de zelftest.

**Oppervlak (area_m2, in m^2) -- toegevoegd 10 nov 2026 als area_ha, sinds 18 nov 2026 in m^2 omdat de client het oppervlak zo aanlevert:** elk profiel
kent nu zijn eigen oppervlak (`area_m2`), zodat hij zelf mm kan omrekenen
naar absolute volumes/massa's (m^3, mg) via `uitvoer_absoluut()`, in plaats
van die omrekening pas bij de latere Boezem-aggregatiestap te doen. Dit is
dezelfde `area_m2`-eigenschap die de architectuurschets
(`soilprofile_boezem_architectuur_schets.py`) al op `ProfileSpec` had staan
-- deze klassen trekken dat nu naar zich toe in plaats van het aan de nog
te bouwen Boezem-klasse over te laten.

**Kwel en wegzijging als twee gescheiden reeksen -- toegevoegd 10 nov 2026,
op verzoek:** eerder nam deze code één genette `kwel_wegzijging`-reeks aan
(positief=kwel, negatief=wegzijging) en koos per dekade op basis van het
NETTO teken welke concentratie gold. Dat is fysisch onjuist zodra kwel en
wegzijging in dezelfde dekade allebei een reële, afzonderlijke grootte
hebben (bv. kwel=5 mm/wegzijging=-5 mm, netto 0): er komt dan wél degelijk
5 mm zout kwelwater binnen EN verlaat onafhankelijk 5 mm water tegen zone
2's eigen concentratie -- die twee zoutvrachten vallen niet tegen elkaar
weg, zelfs als het NETTO watervolume wél 0 is. Vandaar nu twee aparte
constructieparameters, `kwel` (>= 0) en `wegzijging` (<= 0, al negatief --
zelfde conventie als de LHM-bronkolom "Wegzijging_som_mmdecade" in het
Excel-model), elk met zijn eigen vrachtformule; zie BodemProfielBase se
docstring voor de formules.

Nog open (bewust niet in deze klassen besloten): of de concentratie van het
beregeningswater een vaste, extern gegeven waarde is, of dynamisch uit de
boezem moet komen (zie het projectdocument
"python-soilprofile-boezem-architectuur.md", sectie over de boezem->profiel-
stroom). Hier is het een vaste constructieparameter -- eenvoudig te
vervangen door een per-dekade invoerreeks zodra die vraag beantwoord is,
zonder de rest van de klasse te raken.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import numpy as np
import pandas as pd

N_DEKADEN = 36
VOORRAAD_VANGRAIL = 0.1  # zelfde MAX(voorraad, 0.1)-conventie als het Excel-model


@dataclass
class ProfielUitvoer:
    """
    Het volledige, bewust kleine interface-contract naar de buitenwereld
    (straks: Boezem). Beide klassen leveren dit in exact dezelfde vorm --
    ook OnbeheerdProfiel, waar water_aangevoerd per definitie overal 0 is,
    zodat downstream-code (bv. een Boezem-aggregator) nooit per profieltype
    hoeft te onderscheiden welke velden er wel/niet zijn.

    Alle series zijn mm/mg per m^2 van DIT profiel se eigen oppervlak --
    nog niet omgezet naar absolute volumes/massa's (dat gebeurt, net als in
    de architectuurschets, bij de aggregatiestap naar een Boezem toe).

    water_afgevoerd_mm is wat het PROFIEL ALS GEHEEL verlaat (zone 2's
    overstort plus de spoeling-bypass-overstort uit zone 1), niet alleen
    wat zone 1 verlaat -- zie BodemProfielBase se docstring.
    """
    water_afgevoerd_mm: pd.Series      # overtollig water dat het profiel verlaat (richting boezem)
    water_aangevoerd_mm: pd.Series     # via beregening toegevoegd water, totaal (0 voor onbeheerd)
    zout_afgevoerd: pd.Series          # vracht in water_afgevoerd (mg/m^2)
    # Bron van het aangevoerde water: de som van beide = water_aangevoerd_mm.
    # Onbeheerd: beide 0. Beregend_opp: alles in opp; beregend_gw: alles in gw.
    aanvoer_opp_mm: pd.Series = None   # uit oppervlaktewater
    aanvoer_gw_mm: pd.Series = None    # uit grondwater
    # Peilbeheer: water uit oppervlaktewater dat zone 2 aanvult tot het streefpeil. NIET in aanvoer_opp_mm
    # (dat is alleen beregening); water_aangevoerd_mm = beregening + aanvoer_peil_mm.
    aanvoer_peil_mm: pd.Series = None


@dataclass
class ProfielUitvoerAbsoluut:
    """
    Dezelfde drie grootheden als ProfielUitvoer, maar omgerekend naar
    ABSOLUTE eenheden met behulp van dit profiel se eigen `area_m2` --
    m^3 water per dekade, mg zout per dekade (totaal, niet meer per m^2).

    Dit is exact het contract dat de architectuurschets al tussen SoilProfile
    en Boezem afsprak ("deze twee reeksen zijn absoluut... zodat Boezem ze
    bij aggregatie gewoon kan optellen") -- nu beschikbaar als methode op het
    profiel zelf, zie `BodemProfielBase.uitvoer_absoluut()`.
    """
    water_afgevoerd_m3: pd.Series
    water_aangevoerd_m3: pd.Series
    zout_afgevoerd_mg: pd.Series
    aanvoer_opp_m3: pd.Series = None   # uit oppervlaktewater (m^3 per dekade)
    aanvoer_gw_m3: pd.Series = None    # uit grondwater (m^3 per dekade)
    aanvoer_peil_m3: pd.Series = None  # peilbeheer, uit oppervlaktewater (m^3 per dekade)


class BodemProfielBase:
    """
    Gedeelde mechanica voor twee onderling verbonden bodemreservoirs: de
    wortelzone (zone 1) en de grondwaterzone (zone 2), met percolatie
    (zone 1 -> zone 2, bij overschrijding van Smax1) en capillaire
    opstijging (zone 2 -> zone 1, bij een tekort in zone 1) ertussen --
    dezelfde twee-bakjes-structuur als het Excel-model.

    **Waarom dit zonder solver/iteratie in één pass oplosbaar blijft:** de
    capillaire-opstijgingslimiet wordt begrensd door zone 2 se voorraad aan
    het BEGIN van de dekade (dus de eindstand van de vórige dekade, al
    bekend op het moment dat deze dekade wordt doorgerekend), niet door een
    nog te berekenen eindstand van zone 2 in dezelfde dekade. Dat is precies
    "Optie B" uit het Excel-ontwerp (zie
    wortelzone-model-deelgebied-koppeling.md, sectie "Twee-zones voorstel:
    impliciete vs. expliciete koppeling") -- een gewone downstream-
    boekhoudkundige afhankelijkheid, geen wederzijdse/circulaire.

    **Kwel en wegzijging stromen bij zone 2 binnen**, niet bij zone 1 --
    fysisch de juiste plek (het grondwaterpakket), en consistent met hoe het
    Excel-model dit doet sinds de twee-zones-uitbreiding. Ze worden als TWEE
    GESCHEIDEN reeksen aangeleverd (`kwel` >= 0, `wegzijging` <= 0), niet als
    één genet saldo, omdat ze elk hun eigen zoutvracht-formule hebben en die
    vrachten niet tegen elkaar wegvallen zelfs als het netto watervolume wél
    (bijna) nul is: `kwel` komt binnen tegen de externe parameter
    "chloride_kwelwater" (`vracht_kwel = kwel * chloride_kwelwater`),
    `wegzijging` verlaat zone 2 tegen zone 2's EIGEN (begin-van-de-dekade)
    concentratie (`vracht_wegzijging = wegzijging * clb2`, en omdat
    `wegzijging` al negatief is, vermindert dit de massa correct). Het zout
    dat via capillaire opstijging de wortelzone instroomt gebruikt om
    dezelfde reden ook zone 2 se eigen concentratie, niet de
    kwelwater-parameter rechtstreeks -- fysisch correcter (opstijgend water
    komt uit het grondwater zelf omhoog, niet rechtstreeks uit de kwelbron),
    en dezelfde correctie die het Excel-model bij het afmaken van de
    zoutbalans kreeg.

    **De boezem hoort niet bij deze klasse** -- dat is een aparte
    aggregatiestap over meerdere profielen (zie het projectdocument
    "python-soilprofile-boezem-architectuur.md"). Wat een SoilProfile aan de
    buitenwereld doorgeeft (`water_afgevoerd_mm`/`zout_afgevoerd`) is daarom
    NIET alleen zone 2's overstort: het Excel-model laat de spoeling-
    geïnduceerde extra overstort uit zone 1 (wanneer beregening +
    doorspoeling de wortelzone tijdelijk boven Smax1 duwen) bewust NIET via
    zone 2 lopen maar rechtstreeks het profiel verlaten ("bypass") -- dus
    `water_afgevoerd_mm` = zone 2's overstort + die bypass-overstort uit
    zone 1. Alleen zone 2's overstort tellen zou deze bypass-stroom
    onterecht laten verdwijnen uit de massabalans.

    Subklassen bepalen alleen *of* en *hoeveel* er wordt beregend en
    doorgespoeld, via twee hook-methoden; de boekhouding zelf (massabalans
    per zone, vangrails, "dekade 0"-seeding) staat hier één keer, niet dubbel
    in twee klassen.

    Niet bedoeld om direct te instantiëren -- gebruik OnbeheerdProfiel of
    BeheerdProfiel.
    """

    bron_aanvoer = None   # alleen BeheerdProfiel zet 'opp' of 'gw'; onbeheerd: geen aanvoer
    peilbeheer = False    # True bij de *Peil*-klassen (zone 2 wordt op streefpeil gehouden)

    def __init__(
        self,
        profiel_id: str,
        area_m2: float,                   # oppervlak van dit profiel (m^2) -- voor mm->m^3/mg-omrekening
        smax1: float,                     # veldcapaciteit wortelzone (mm)
        kritische_fractie: float,        # -> kritische grens zone1 = smax1 * kritische_fractie
        s0_1: float,                      # beginvoorraad zone1 ("dekade 0")
        c0_1: float,                      # beginconcentratie Cl- zone1 ("dekade 0")
        smax2: float,                     # bergingscapaciteit grondwaterzone (mm)
        s0_2: float,                      # beginvoorraad zone2 ("dekade 0")
        c0_2: float,                      # beginconcentratie Cl- zone2 ("dekade 0")
        max_capillaire_opstijging: float,  # mm per dekade, bovengrens (vóór de K2-begrenzing)
        kc_vector: np.ndarray,            # 36 gewogen Kc-waarden, al opgezocht uit gewasmix
        kwel: pd.Series,                  # 36 dekaden, mm, >= 0; stroomt bij zone2 binnen
        wegzijging: pd.Series,            # 36 dekaden, mm, <= 0 (al negatief); verlaat zone2
        chloride_kwelwater: float,        # mg/l, concentratie van de kwelcomponent (zone2-instroom)
        chloride_neerslag: float,         # mg/l
    ):
        if area_m2 <= 0:
            raise ValueError(f"area_m2 moet positief zijn, kreeg {area_m2}")
        if len(kc_vector) != N_DEKADEN:
            raise ValueError(f"kc_vector moet {N_DEKADEN} waarden hebben, kreeg {len(kc_vector)}")
        if len(kwel) != N_DEKADEN:
            raise ValueError(f"kwel moet {N_DEKADEN} waarden hebben, kreeg {len(kwel)}")
        if len(wegzijging) != N_DEKADEN:
            raise ValueError(f"wegzijging moet {N_DEKADEN} waarden hebben, kreeg {len(wegzijging)}")

        self.profiel_id = profiel_id
        self.area_m2 = area_m2
        self.smax1 = smax1
        self.kritische_grens1 = smax1 * kritische_fractie
        self.s0_1 = s0_1
        self.c0_1 = c0_1
        self.smax2 = smax2
        self.s0_2 = s0_2
        self.c0_2 = c0_2
        self.max_capillaire_opstijging = max_capillaire_opstijging
        self.kc_vector = np.asarray(kc_vector, dtype=float)
        self.kwel = pd.Series(kwel).reset_index(drop=True)
        self.wegzijging = pd.Series(wegzijging).reset_index(drop=True)
        self.chloride_kwelwater = chloride_kwelwater
        self.chloride_neerslag = chloride_neerslag

        self.results: Optional[pd.DataFrame] = None   # alle interne states/fluxes, bevraagbaar
        self._cap_koppeling = None   # None = vaste max_capillaire_opstijging (oude gedrag)

    def zet_capillaire_koppeling(self, afstand_cm, flux_mm_dekade, dikte_zone2_m: float,
                                 plafond_mm_dekade: float) -> None:
        """Maak de maximale capillaire opstijging afhankelijk van de vulling van zone 2 (ontwerp 2 dec 2026).

        Zone 2 staat model voor de grondwaterstand: de afstand d van het grondwater tot de onderkant van de
        wortelzone is (1 - vulling) x dikte_zone2_m, met vulling = voorraad zone 2 (begin dekade) / smax2.
        De maximale flux bij die afstand komt uit een tabel (blad CapOpstijging), berekend uit de Staringreeks
        (stationaire flux Mualem-van Genuchten, zie staring/bouw_staring_capillair.py):

            max opstijging = min(plafond, tabel(d))     [mm per dekade, log-lineair geinterpoleerd]

        De bestaande begrenzing door het tekort in zone 1 en de voorraad van zone 2 blijft gelden. Zonder aanroep
        van deze methode blijft max_capillaire_opstijging een vaste waarde (identiek aan het oude model).
        """
        afstand = np.asarray(afstand_cm, dtype=float)
        flux = np.asarray(flux_mm_dekade, dtype=float)
        if len(afstand) < 2 or len(afstand) != len(flux) or np.any(np.diff(afstand) <= 0):
            raise ValueError("Capillaire koppeling: afstand_cm moet oplopen en even lang zijn als de fluxkolom.")
        if np.any(flux <= 0) or dikte_zone2_m <= 0 or plafond_mm_dekade < 0:
            raise ValueError("Capillaire koppeling: fluxen en dikte_zone2_m moeten > 0 zijn, plafond_mm_dekade >= 0.")
        self._cap_koppeling = dict(afstand=afstand, logflux=np.log(flux), dikte=float(dikte_zone2_m),
                                   plafond=float(plafond_mm_dekade))

    def _max_opstijging(self, voorraad2_begin: float) -> float:
        """Bovengrens van de capillaire opstijging (mm per dekade), vóór de begrenzing door de voorraad van zone 2."""
        k = self._cap_koppeling
        if k is None:
            return self.max_capillaire_opstijging
        vulling = min(1.0, max(0.0, voorraad2_begin / self.smax2)) if self.smax2 > 0 else 0.0
        d_cm = (1.0 - vulling) * k["dikte"] * 100.0
        return min(k["plafond"], float(np.exp(np.interp(d_cm, k["afstand"], k["logflux"]))))

    # -- hooks, door subklassen te overschrijven -----------------------------

    def _beregening(self, voorraad_voor_interventie: float, eta_pot: float = 0.0) -> float:
        """Hoeveel water (mm) wordt deze dekade toegevoegd aan ZONE 1, vóór
        de Ks/ETa-stap? eta_pot = potentiële gewasverdamping van deze dekade
        (epot x kc, mm). Default: geen beregening (onbeheerd)."""
        return 0.0

    def _doorspoeling(self, massa_voor_spoelbesluit: float, voorraad_na_verdamping: float) -> float:
        """Hoeveel spoelwater (mm) wordt deze dekade toegevoegd aan ZONE 1
        om de concentratie terug te brengen? Default: geen doorspoeling
        (onbeheerd)."""
        return 0.0

    def _chloride_beregeningswater(self) -> float:
        """Concentratie (mg/l) van het beregeningswater, alleen gebruikt als
        _beregening() > 0 teruggeeft. Default: n.v.t."""
        return 0.0

    def _chloride_spoelwater(self) -> float:
        """Concentratie (mg/l) van het spoelwater, alleen gebruikt als
        _doorspoeling() > 0 teruggeeft. Default: n.v.t."""
        return 0.0

    def _peil_aanvulling(self, voorraad2_na_aanvoer: float) -> float:
        """Peilbeheer-hook voor ZONE 2: hoeveel water (mm, >= 0) wordt deze
        dekade aan zone 2 toegevoegd, nadat percolatie, kwel, capillaire
        opstijging en wegzijging zijn verwerkt, maar voor de overstort?
        Default: niets (geen peilbeheer)."""
        return 0.0

    def _chloride_peilwater(self) -> float:
        """Concentratie (mg/l) van het peilbeheerwater, alleen gebruikt als
        _peil_aanvulling() > 0 teruggeeft. Default: n.v.t."""
        return 0.0

    # -- kernlus --------------------------------------------------------------

    def run(self, precipitation: pd.Series, epot: pd.Series) -> pd.DataFrame:
        """
        precipitation/epot: 36 dekaden, mm resp. mm (potentiële referentie-
        verdamping) -- Region-eigen, hier als argument meegegeven, niet op
        self opgeslagen (kwel/wegzijging staan wél op self, want profiel-
        eigen -- zelfde onderscheid als in de architectuurschets).

        "Dekade 0": s0_1/c0_1/s0_2/c0_2 zijn de zaai-waarden; de 36 echte
        dekaden gebruiken vanaf dekade 1 steeds de vorige dekade se
        eindstand -- zelfde patroon als de dekade-0-rij in het Excel-model,
        nu als array-index 0 i.p.v. een losse rij.
        """
        p = pd.Series(precipitation).reset_index(drop=True).values
        e_pot = pd.Series(epot).reset_index(drop=True).values
        kwel_arr = self.kwel.values
        wegzijging_arr = self.wegzijging.values

        # arrays met index 0 = "dekade 0", 1..36 = echte dekaden
        voorraad1_begin = np.empty(N_DEKADEN + 1)
        voorraad1_begin[0] = self.s0_1
        cl1_begin = np.empty(N_DEKADEN + 1)
        cl1_begin[0] = self.c0_1
        voorraad2_begin = np.empty(N_DEKADEN + 1)
        voorraad2_begin[0] = self.s0_2
        cl2_begin = np.empty(N_DEKADEN + 1)
        cl2_begin[0] = self.c0_2
        # Zoutmassa wordt expliciet doorgegeven (v1.3): met alleen de concentratie raakt zout kwijt als de voorraad aan het
        # einde van een dekade onder de vangrail (0,1 mm) komt, omdat concentratie = massa / max(voorraad, 0,1).
        massa1_begin_arr = np.empty(N_DEKADEN + 1)
        massa1_begin_arr[0] = self.s0_1 * self.c0_1
        massa2_begin_arr = np.empty(N_DEKADEN + 1)
        massa2_begin_arr[0] = self.s0_2 * self.c0_2

        kolommen = [
            "neerslag", "epot_potentieel", "kwel", "wegzijging",
            "percolatie", "capillaire_opstijging", "beregening",
            "ks", "eta", "tekort_vocht", "doorspoeling", "afvoer_spoeling_bypass",
            "voorraad1_einde", "cl1_einde",
            "aanvoer_peil", "overstort2", "voorraad2_einde", "cl2_einde",
            "water_afgevoerd_totaal", "zout_afgevoerd_totaal",
            "massa1_einde", "massa2_einde",
        ]
        data = {k: np.zeros(N_DEKADEN) for k in kolommen}

        for i in range(N_DEKADEN):          # i=0 .. 35  <->  dekade 1 .. 36
            vb1 = voorraad1_begin[i]
            clb1 = cl1_begin[i]
            massa1_begin = massa1_begin_arr[i]
            vb2 = voorraad2_begin[i]
            clb2 = cl2_begin[i]
            massa2_begin = massa2_begin_arr[i]

            neerslag_i = p[i]
            kwel_i = kwel_arr[i]
            wegzijging_i = wegzijging_arr[i]
            kc_i = self.kc_vector[i]

            # --- zone 1: neerslag -------------------------------------------
            voorraad1_na_neerslag = vb1 + neerslag_i
            massa1_na_neerslag = massa1_begin + neerslag_i * self.chloride_neerslag

            # --- zone 1: percolatie (natuurlijke overstort naar zone 2) ----
            percolatie = max(0.0, voorraad1_na_neerslag - self.smax1)
            voorraad1_na_percolatie = min(voorraad1_na_neerslag, self.smax1)
            cl1_bij_percolatie = massa1_na_neerslag / max(voorraad1_na_neerslag, VOORRAAD_VANGRAIL)
            vracht_percolatie = percolatie * cl1_bij_percolatie
            massa1_na_percolatie = massa1_na_neerslag - vracht_percolatie

            # --- capillaire opstijging (zone2 -> zone1), begrensd door
            #     zone2 se BEGIN-voorraad (vb2, al bekend -- geen circulariteit) ---
            tekort1 = max(0.0, self.smax1 - voorraad1_na_percolatie)
            capmax = min(self._max_opstijging(vb2), vb2)
            opstijging = min(tekort1, capmax)
            vracht_opstijging = opstijging * clb2    # zone2's eigen begin-concentratie
            voorraad1_na_opstijging = voorraad1_na_percolatie + opstijging
            massa1_na_opstijging = massa1_na_percolatie + vracht_opstijging

            # --- beregening (hook), vóór Ks -----------------------------
            beregening = self._beregening(voorraad1_na_opstijging, e_pot[i] * kc_i)
            voorraad1_voor_ks = min(self.smax1, voorraad1_na_opstijging + beregening)
            vracht_beregening = beregening * self._chloride_beregeningswater()
            massa1_voor_ks = massa1_na_opstijging + vracht_beregening

            # --- vochtstress (Ks) en gewasverdamping (ETa) -----------------
            if self.kritische_grens1 == 0:
                ks = 1.0
            else:
                ks = min(1.0, max(0.0, voorraad1_voor_ks / self.kritische_grens1))
            eta_gevraagd = e_pot[i] * kc_i * ks
            # ETa wordt begrensd tot wat er daadwerkelijk beschikbaar is --
            # zonder deze begrenzing zou de wortelzone bij volledige
            # uitdroging méér water "verdampen" dan er is, een stille lek in
            # de waterbalans (gevonden bij het testen met echte Excel-invoer,
            # waar dit scenario -- in tegenstelling tot de vlakke testdata
            # hiervoor -- daadwerkelijk voorkwam). "tekort" is het verschil
            # (de vraag die niet ingevuld kon worden) en wordt apart
            # bijgehouden, puur informatief -- zelfde onderscheid als de
            # kolommen ETa/Tekort in het Excel-model.
            eta = min(eta_gevraagd, voorraad1_voor_ks)
            tekort_vocht = eta_gevraagd - eta   # LET OP: andere grootheid dan tekort1 hierboven (capillaire-opstijgingsbehoefte)
            voorraad1_na_verdamping = voorraad1_voor_ks - eta
            # ETa voert geen zout af (zuiver water) -> massa1_voor_ks blijft staan

            # --- doorspoeling (hook), ná ETa --------------------------------
            doorspoeling = self._doorspoeling(massa1_voor_ks, voorraad1_na_verdamping)
            vracht_spoelwater = doorspoeling * self._chloride_spoelwater()
            massa1_voor_spoelafvoer = massa1_voor_ks + vracht_spoelwater
            voorraad1_voor_spoelafvoer = voorraad1_na_verdamping + doorspoeling

            # extra afvoer door spoeling: verlaat het PROFIEL rechtstreeks,
            # bypassed zone 2 (zelfde ontwerp als het Excel-model)
            afvoer_spoeling_bypass = max(0.0, voorraad1_voor_spoelafvoer - self.smax1)
            voorraad1_einde = min(voorraad1_voor_spoelafvoer, self.smax1)
            cl1_einde = massa1_voor_spoelafvoer / max(voorraad1_voor_spoelafvoer, VOORRAAD_VANGRAIL)
            vracht_afvoer_spoeling_bypass = afvoer_spoeling_bypass * cl1_einde

            # --- zone 2: netto percolatie in (gross percolatie - gross
            #     opstijging eruit) + kwel (in) + wegzijging (uit) -----------
            # Kwel en wegzijging worden BEWUST niet eerst genet voordat de
            # zoutvracht wordt bepaald: elke stroom heeft zijn eigen
            # concentratie (kwel komt van buiten, wegzijging verlaat zone 2
            # tegen zone 2's eigen concentratie), en die twee vrachten vallen
            # niet tegen elkaar weg zelfs als het netto watervolume wél
            # (bijna) nul is -- zie de docstring hierboven.
            netto_percolatie_water = percolatie - opstijging
            voorraad2_na_aanvoer = vb2 + netto_percolatie_water + kwel_i + wegzijging_i
            vracht_kwel = kwel_i * self.chloride_kwelwater
            vracht_wegzijging = wegzijging_i * clb2   # wegzijging_i <= 0: vermindert massa2 correct
            # massabehoud door direct hergebruik van zone 1's eigen vrachten:
            massa2_na_aanvoer = (massa2_begin + vracht_percolatie - vracht_opstijging
                                  + vracht_kwel + vracht_wegzijging)

            # --- peilbeheer (hook): zone 2 aanvullen tot het streefpeil --------
            # Water uit oppervlaktewater, met de concentratie van dat water; de
            # aanvulling komt vóór de overstort, zodat zone 2 daarna nooit onder
            # het streefpeil ligt.
            self._dekade_i = i                       # voor een dekade-afhankelijke peilaanvulling (vertraging)
            aanvoer_peil = self._peil_aanvulling(voorraad2_na_aanvoer)
            voorraad2_na_aanvoer += aanvoer_peil
            massa2_na_aanvoer += aanvoer_peil * self._chloride_peilwater()

            overstort2 = max(0.0, voorraad2_na_aanvoer - self.smax2)
            voorraad2_einde = min(voorraad2_na_aanvoer, self.smax2)
            cl2_bij_overstort = massa2_na_aanvoer / max(voorraad2_na_aanvoer, VOORRAAD_VANGRAIL)
            vracht_overstort2 = overstort2 * cl2_bij_overstort
            cl2_einde = (massa2_na_aanvoer - vracht_overstort2) / max(voorraad2_einde, VOORRAAD_VANGRAIL)

            # --- wat het profiel als geheel verlaat (richting boezem) ------
            water_afgevoerd_totaal = overstort2 + afvoer_spoeling_bypass
            zout_afgevoerd_totaal = vracht_overstort2 + vracht_afvoer_spoeling_bypass

            data["neerslag"][i] = neerslag_i
            data["epot_potentieel"][i] = e_pot[i] * kc_i
            data["kwel"][i] = kwel_i
            data["wegzijging"][i] = wegzijging_i
            data["percolatie"][i] = percolatie
            data["capillaire_opstijging"][i] = opstijging
            data["beregening"][i] = beregening
            data["ks"][i] = ks
            data["eta"][i] = eta
            data["tekort_vocht"][i] = tekort_vocht
            data["doorspoeling"][i] = doorspoeling
            data["afvoer_spoeling_bypass"][i] = afvoer_spoeling_bypass
            data["voorraad1_einde"][i] = voorraad1_einde
            data["cl1_einde"][i] = cl1_einde
            data["aanvoer_peil"][i] = aanvoer_peil
            data["overstort2"][i] = overstort2
            data["voorraad2_einde"][i] = voorraad2_einde
            data["cl2_einde"][i] = cl2_einde
            data["water_afgevoerd_totaal"][i] = water_afgevoerd_totaal
            data["zout_afgevoerd_totaal"][i] = zout_afgevoerd_totaal

            voorraad1_begin[i + 1] = voorraad1_einde
            cl1_begin[i + 1] = cl1_einde
            voorraad2_begin[i + 1] = voorraad2_einde
            cl2_begin[i + 1] = cl2_einde
            massa1_begin_arr[i + 1] = massa1_voor_spoelafvoer - vracht_afvoer_spoeling_bypass
            massa2_begin_arr[i + 1] = massa2_na_aanvoer - vracht_overstort2
            data["massa1_einde"][i] = massa1_begin_arr[i + 1]      # mg/m2
            data["massa2_einde"][i] = massa2_begin_arr[i + 1]

        df = pd.DataFrame(data, index=pd.RangeIndex(1, N_DEKADEN + 1, name="dekade"))
        # Bron van het aangevoerde water (berekening zelf verandert niet)
        df["aanvoer_opp"] = df["beregening"] if self.bron_aanvoer == "opp" else 0.0
        df["aanvoer_gw"] = df["beregening"] if self.bron_aanvoer == "gw" else 0.0
        self.results = df
        return df

    def uitvoer(self) -> ProfielUitvoer:
        """Het vaste, kleine interface-contract -- zie ProfielUitvoer."""
        if self.results is None:
            raise RuntimeError("run() moet eerst aangeroepen zijn")
        return ProfielUitvoer(
            water_afgevoerd_mm=self.results["water_afgevoerd_totaal"],
            water_aangevoerd_mm=self.results["beregening"] + self.results["aanvoer_peil"],
            zout_afgevoerd=self.results["zout_afgevoerd_totaal"],
            aanvoer_opp_mm=self.results["aanvoer_opp"],
            aanvoer_gw_mm=self.results["aanvoer_gw"],
            aanvoer_peil_mm=self.results["aanvoer_peil"],
        )

    def uitvoer_absoluut(self) -> ProfielUitvoerAbsoluut:
        """Zelfde drie grootheden als uitvoer(), omgerekend naar absolute
        eenheden met dit profiel se eigen area_m2 -- zie ProfielUitvoerAbsoluut.
        1 mm over area_m2 = area_m2 / 1000 m^3 (1 mm = 1 l/m^2 = 0.001 m^3/m^2)."""
        u = self.uitvoer()
        factor_volume = self.area_m2 / 1000.0   # mm -> m^3
        return ProfielUitvoerAbsoluut(
            water_afgevoerd_m3=u.water_afgevoerd_mm * factor_volume,
            water_aangevoerd_m3=u.water_aangevoerd_mm * factor_volume,
            zout_afgevoerd_mg=u.zout_afgevoerd * self.area_m2,
            aanvoer_opp_m3=u.aanvoer_opp_mm * factor_volume,
            aanvoer_gw_m3=u.aanvoer_gw_mm * factor_volume,
            aanvoer_peil_m3=u.aanvoer_peil_mm * factor_volume,
        )

    def balans_sluit_zone1(self, decimalen: int = 1) -> bool:
        """IN (neerslag + beregening + doorspoeling + capillaire opstijging)
        - UIT (ETa + percolatie + afvoer_spoeling_bypass) = delta-voorraad1."""
        df = self.results
        in_ = (df["neerslag"].sum() + df["beregening"].sum()
               + df["doorspoeling"].sum() + df["capillaire_opstijging"].sum())
        uit = df["eta"].sum() + df["percolatie"].sum() + df["afvoer_spoeling_bypass"].sum()
        delta = df["voorraad1_einde"].iloc[-1] - self.s0_1
        return round(in_ - uit - delta, decimalen) == 0

    def balans_sluit_zone2(self, decimalen: int = 1) -> bool:
        """IN (percolatie + kwel + aanvoer_peil) - UIT (capillaire opstijging + overstort2
        + |wegzijging|) = delta-voorraad2. wegzijging is al negatief
        opgeslagen (LHM-conventie), dus "+ |wegzijging|" wordt hieronder als
        "- df['wegzijging'].sum()" geschreven -- voor een negatief getal is
        dat precies hetzelfde als de absolute waarde optellen."""
        df = self.results
        in_ = df["percolatie"].sum() + df["kwel"].sum() + df["aanvoer_peil"].sum()
        uit = df["capillaire_opstijging"].sum() + df["overstort2"].sum() - df["wegzijging"].sum()
        delta = df["voorraad2_einde"].iloc[-1] - self.s0_2
        return round(in_ - uit - delta, decimalen) == 0

    def balans_sluit(self, decimalen: int = 1) -> bool:
        """Beide zones moeten afzonderlijk sluiten -- zelfde opzet als de
        drie aparte checks in het Excel-model (fouten blijven toewijsbaar
        aan één specifiek reservoir i.p.v. te verdwijnen in een optelsom)."""
        return self.balans_sluit_zone1(decimalen) and self.balans_sluit_zone2(decimalen)


class OnbeheerdProfiel(BodemProfielBase):
    """
    De natuurlijke cyclus: neerslag, gewasverdamping, kwel en wegzijging (bij
    zone 2, als twee gescheiden reeksen), percolatie/capillaire opstijging
    tussen de twee zones -- geen beregening, geen doorspoeling.
    Chlorideconcentratie mag ongeremd oplopen (zelfde regime als
    doorspoeling_cap=0 in het Excel-model).

    Geen extra constructieparameters t.o.v. BodemProfielBase: de twee
    hook-methoden geven simpelweg de default (0.0) terug.
    """
    pass


class BeheerdProfiel(BodemProfielBase):
    """
    Volledig beheerd profiel: beregening houdt de wortelzone maximaal op
    veldcapaciteit (geen vochtstress, Ks=1 op elk moment dat er voldoende
    beregeningswater is); doorspoeling houdt de chlorideconcentratie onder
    de kritische grens. Beide ingrepen werken op ZONE 1 (de wortelzone) --
    zone 2 en de koppeling ertussen werken identiek aan OnbeheerdProfiel.

    kritische_chloride_drempel komt van het GEWAS, niet van de bodem -- dit
    is dus bedoeld als een waarde die de aanroeper al heeft opgezocht/
    berekend uit de gewasmix (bv. een gewogen gemiddelde of het minimum van
    de zouttolerantie van de aanwezige gewassen), net zoals kc_vector al
    vooraf uit de gewasmix is opgezocht. Deze klasse rekent er alleen mee,
    en weet niets van gewasmix of een crop-tolerantietabel.
    """

    def __init__(
        self,
        profiel_id: str,
        area_m2: float,
        smax1: float,
        kritische_fractie: float,
        s0_1: float,
        c0_1: float,
        smax2: float,
        s0_2: float,
        c0_2: float,
        max_capillaire_opstijging: float,
        kc_vector: np.ndarray,
        kwel: pd.Series,
        wegzijging: pd.Series,
        chloride_kwelwater: float,
        chloride_neerslag: float,
        kritische_chloride_drempel: float,
        chloride_beregeningswater: float,
        chloride_spoelwater: float,
        doorspoeling_cap: float = float("inf"),
        bron_aanvoer: str = "opp",
        beregening_regel: str = "veldcapaciteit",
    ):
        if beregening_regel not in ("veldcapaciteit", "behoefte"):
            raise ValueError(f"beregening_regel moet 'veldcapaciteit' of 'behoefte' zijn, niet {beregening_regel!r}")
        if bron_aanvoer not in ("opp", "gw"):
            raise ValueError(f"bron_aanvoer moet 'opp' of 'gw' zijn, niet {bron_aanvoer!r}")
        super().__init__(
            profiel_id, area_m2, smax1, kritische_fractie, s0_1, c0_1,
            smax2, s0_2, c0_2, max_capillaire_opstijging,
            kc_vector, kwel, wegzijging, chloride_kwelwater, chloride_neerslag,
        )
        self.kritische_chloride_drempel = kritische_chloride_drempel
        self.chloride_beregeningswater = chloride_beregeningswater
        self.chloride_spoelwater = chloride_spoelwater
        self.doorspoeling_cap = doorspoeling_cap
        self.bron_aanvoer = bron_aanvoer   # 'opp' = beregend_opp, 'gw' = beregend_gw
        self.beregening_regel = beregening_regel

    def _beregening(self, voorraad_voor_interventie: float, eta_pot: float = 0.0) -> float:
        """Twee regels (schakelaar beregening_regel):
        'veldcapaciteit' (oorspronkelijk): top zone 1 elke dekade aan tot smax1.
        'behoefte': alleen genoeg om geen vochtstress te krijgen en de potentiële
            verdamping van deze dekade te dekken: doelvoorraad =
            min(smax1, max(kritische grens, eta_pot)). Een vochtiger wortelzone
            dan nodig laat neerslag sneller percoleren en afvoeren, en dat telt
            niet mee als beregeningsvraag."""
        if self.beregening_regel == "behoefte":
            doel = min(self.smax1, max(self.kritische_grens1, eta_pot))
            return max(0.0, doel - voorraad_voor_interventie)
        return max(0.0, self.smax1 - voorraad_voor_interventie)

    def _doorspoeling(self, massa_voor_spoelbesluit: float, voorraad_na_verdamping: float) -> float:
        """Precies genoeg spoelwater om de concentratie tot de drempel te
        mengen, begrensd door doorspoeling_cap -- zelfde formule als de
        "Doorspoeling expliciet begrensbaar"-uitbreiding in het Excel-model."""
        cl = massa_voor_spoelbesluit / max(voorraad_na_verdamping, VOORRAAD_VANGRAIL)
        if cl <= self.kritische_chloride_drempel:
            return 0.0
        drempel = self.kritische_chloride_drempel
        benodigd = max(0.0, (massa_voor_spoelbesluit - drempel * voorraad_na_verdamping)
                        / (drempel - self.chloride_spoelwater))
        return min(benodigd, self.doorspoeling_cap)

    def _chloride_beregeningswater(self) -> float:
        return self.chloride_beregeningswater

    def _chloride_spoelwater(self) -> float:
        return self.chloride_spoelwater


# ----------------------------------------------------------------------------
# Peilbeheer: zone 2 wordt op (of nabij) maximum gehouden
# ----------------------------------------------------------------------------

class _PeilbeheerMixin:
    """
    Peilbeheer (ontwerp 29 nov 2026): de grondwaterzone (zone 2) wordt elke
    dekade aangevuld tot het streefpeil, zodat zij niet uitdroogt. Het
    streefpeil is `streefpeil_fractie` x smax2 (standaard 1,0 = maximaal vol).
    Het aangevulde water komt uit oppervlaktewater met concentratie
    `chloride_peilwater` (mg/l) en wordt als aparte flux `aanvoer_peil`
    bijgehouden (niet in aanvoer_opp, dat is alleen beregening).

    Zone 1 krijgt hierbij niets rechtstreeks: het profiel profiteert alleen via
    capillaire opstijging (begrensd door max_capillaire_opstijging).

    Te combineren met elk profieltype door deze mixin vooraan te zetten
    (zie OnbeheerdPeilProfiel en BeheerdPeilProfiel); de rekenkern en de
    bestaande klassen veranderen niet.
    """

    peilbeheer = True

    def __init__(self, *args, streefpeil_fractie: float = 1.0, chloride_peilwater: float = 0.0, **kwargs):
        if not (0.0 < streefpeil_fractie <= 1.0):
            raise ValueError(f"streefpeil_fractie moet in (0, 1] liggen, kreeg {streefpeil_fractie}")
        if chloride_peilwater < 0:
            raise ValueError(f"chloride_peilwater moet >= 0 zijn, kreeg {chloride_peilwater}")
        super().__init__(*args, **kwargs)
        self.streefpeil_fractie = float(streefpeil_fractie)
        self.chloride_peilwater = float(chloride_peilwater)

    def zet_peil_vertraging(self, weerstand_dagen: float, bergingscoefficient: float, dagen_per_dekade) -> None:
        """Uitwisseling open water -> zone 2 als Cauchy-randvoorwaarde (ontwerp 11 dec 2026).

        flux = (peil open water - grondwaterstand) / c, met c = weerstand_dagen. Omdat een verandering van de
        voorraad van zone 2 een verandering van de grondwaterstand van 1/bergingscoefficient meters per meter water
        betekent, is de responstijd tau = bergingscoefficient x weerstand_dagen. Per dekade (lengte dt dagen) wordt dan
        het deel 1 - exp(-dt / tau) van het verschil met het streefpeil aangevuld in plaats van alles. Een weerstand
        van 0 (standaard) geeft het oude gedrag: volledige aanvulling tot het streefpeil elke dekade.
        Alleen de richting open water -> zone 2 is vertraagd; het teveel boven smax2 gaat nog steeds direct als
        overstort weg."""
        if weerstand_dagen < 0:
            raise ValueError(f"weerstand_dagen moet >= 0 zijn, kreeg {weerstand_dagen}")
        if weerstand_dagen == 0:
            self._peil_relaxatie = None
            return
        if bergingscoefficient <= 0:
            raise ValueError(f"bergingscoefficient moet > 0 zijn, kreeg {bergingscoefficient}")
        tau = float(bergingscoefficient) * float(weerstand_dagen)
        self._peil_relaxatie = 1.0 - np.exp(-np.asarray(dagen_per_dekade, dtype=float) / tau)

    def _peil_aanvulling(self, voorraad2_na_aanvoer: float) -> float:
        tekort = max(0.0, self.streefpeil_fractie * self.smax2 - voorraad2_na_aanvoer)
        rel = getattr(self, "_peil_relaxatie", None)
        return tekort if rel is None else tekort * float(rel[getattr(self, "_dekade_i", 0)])

    def _chloride_peilwater(self) -> float:
        return self.chloride_peilwater


class OnbeheerdPeilProfiel(_PeilbeheerMixin, OnbeheerdProfiel):
    """Niet beregend, wel peilbeheer (beheervorm 'niet beheerd + peil')."""


class BeheerdPeilProfiel(_PeilbeheerMixin, BeheerdProfiel):
    """Beregening (opp of gw) en peilbeheer (beheervormen 'beregend_opp + peil' en 'beregend_gw + peil')."""
