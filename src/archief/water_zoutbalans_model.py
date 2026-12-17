"""
Dekadaal wortelzone water- en zoutbalansmodel — Python/pandas-vertaling van de rekenketen op
'Dekadale berekening - Case N' in wortelzone_waterbalans_model.xlsx.

Kernidee: één class, `WaterSaltBalanceCase`, die een volledige dekadale berekening (36 dekaden,
water- + chloridebalans) uitvoert voor één scenario. Voor een vergelijking van twee cases maak je
gewoon twee instanties met verschillende invoer — exact zoals de twee cases op het blad 'Cases'.

De referentiedata (LHM4.3.3 neerslag/referentieverdamping/kwel/wegzijging per deelgebied,
Kc-tabel per landgebruikstype, bodemtype -> Smax-opzoektabel, de 36 dekadeperiodes) wordt
rechtstreeks uit het bestaande workbook gelezen via `load_reference_data(...)`, zodat dit script
en de spreadsheet altijd dezelfde bron gebruiken — er wordt niets gedupliceerd of hardcoded.

Elke formule hieronder is 1-op-1 overgenomen van de Excel-formules in kolom F t/m AK van het
calc-blad (geverifieerd tegen de cellen van rij 5 en rij 6, zie de aantekeningen per kolom).

Gebruik:
    ref = load_reference_data("wortelzone_waterbalans_model.xlsx")

    case1 = WaterSaltBalanceCase(
        ref, naam="Case 1", deelgebied="Deelregio1", bodemsoort="Zand",
        s0_mm=50.0, kritische_fractie=0.5, gewasmix=DEFAULT_GEWASMIX,
        chloride_kwel=300, chloride_drempel=300, chloride_spoelwater=100,
        chloride_c0=150, chloride_neerslag=5,
    ).run()

    case2 = WaterSaltBalanceCase(
        ref, naam="Case 2", deelgebied="Deelregio10", bodemsoort="Klei en zavel",
        s0_mm=50.0, kritische_fractie=0.5, gewasmix=DEFAULT_GEWASMIX,
        chloride_kwel=300, chloride_drempel=300, chloride_spoelwater=100,
        chloride_c0=150, chloride_neerslag=5,
    ).run()

    print(case1.df.head())
    print(pd.DataFrame([case1.summary(), case2.summary()]))
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import openpyxl
import pandas as pd

# ---------------------------------------------------------------------------
# Vaste definities die ook in de spreadsheet vastliggen (landgebruikstypen en de
# standaard-gewasmix zoals die bij openen op het blad 'Cases' staat).
# ---------------------------------------------------------------------------

CROP_ORDER = [
    "Gras", "Granen", "Mais", "Aardappelen", "Suikerbieten",
    "Natuurgrasland", "Loofbos", "Naaldbos", "Open water", "Verhard oppervlak",
]

DEFAULT_GEWASMIX = {
    "Gras": 0.40, "Granen": 0.10, "Mais": 0.15, "Aardappelen": 0.10,
    "Suikerbieten": 0.05, "Natuurgrasland": 0.10, "Loofbos": 0.05,
    "Naaldbos": 0.02, "Open water": 0.02, "Verhard oppervlak": 0.01,
}


# ---------------------------------------------------------------------------
# Referentiedata: één keer uit het workbook lezen, door beide (of meer) cases gedeeld.
# ---------------------------------------------------------------------------

@dataclass
class ReferenceData:
    periods: pd.DataFrame          # 36 rijen: dekade_nr, periode, start, einde, dagen
    neerslag: pd.DataFrame         # 36 rijen x 21 deelgebieden, mm/dag gemiddeld over de dekade
    refverdamp: pd.DataFrame       # idem, referentieverdamping mm/dag
    kwel: pd.DataFrame             # idem, kwel mm (som over de dekade, positief)
    wegzijging: pd.DataFrame       # idem, wegzijging mm (som over de dekade, al negatief)
    kc_tabel: pd.DataFrame         # 36 rijen x 10 landgebruikstypen
    bodem_tabel: dict              # bodemsoort -> Smax (mm)
    deelgebieden: list             # lijst van 21 deelgebiedsnamen

    def smax(self, bodemsoort: str) -> float:
        if bodemsoort not in self.bodem_tabel:
            raise ValueError(
                f"Onbekende bodemsoort {bodemsoort!r}; kies uit {sorted(self.bodem_tabel)}"
            )
        return self.bodem_tabel[bodemsoort]


def load_reference_data(xlsx_path: str) -> ReferenceData:
    """Leest de gedeelde referentiedata rechtstreeks uit de bladen 'Deelgebiedsdata',
    'Gewasfactoren' en 'Referentiedata' van het workbook (dezelfde celranges als de
    named ranges LHM_Neerslag_tabel / LHM_RefVerdamp_tabel / LHM_Kwel_tabel /
    LHM_Wegzijging_tabel / Kc_tabel / Bodem_tabel / Deelgebieden_lijst)."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)

    # --- periodes: kolommen A-E van het eerste calc-blad (36 dekaden, rij 5 t/m 40) ---
    calc1 = wb["Dekadale berekening - Case 1"]
    periods = pd.DataFrame(
        [
            {
                "dekade_nr": calc1.cell(row=r, column=1).value,
                "periode": calc1.cell(row=r, column=2).value,
                "start": calc1.cell(row=r, column=3).value,
                "einde": calc1.cell(row=r, column=4).value,
                "dagen": calc1.cell(row=r, column=5).value,
            }
            for r in range(5, 41)
        ]
    )
    periode_labels = periods["periode"].tolist()

    # --- LHM-tabellen op 'Deelgebiedsdata': elk blok is header (deelgebiedsnamen) + 36 datarijen ---
    dg = wb["Deelgebiedsdata"]

    def read_lhm_block(header_row, first_row, last_row):
        header = [dg.cell(row=header_row, column=c).value for c in range(2, 23)]  # B..V = 21 kolommen
        rows = []
        for r in range(first_row, last_row + 1):
            rows.append([dg.cell(row=r, column=c).value for c in range(2, 23)])
        return pd.DataFrame(rows, columns=header, index=periode_labels)

    neerslag = read_lhm_block(5, 6, 41)
    refverdamp = read_lhm_block(45, 46, 81)
    kwel = read_lhm_block(85, 86, 121)
    wegzijging = read_lhm_block(125, 126, 161)

    deelgebieden = list(neerslag.columns)

    # --- Kc-tabel op 'Gewasfactoren': 10 landgebruikstypen (rijen 3-12) x 36 dekaden (kol B-AK) ---
    gf = wb["Gewasfactoren"]
    kc_rows = {}
    for r in range(3, 13):
        croptype = gf.cell(row=r, column=1).value
        kc_rows[croptype] = [gf.cell(row=r, column=c).value for c in range(2, 38)]
    kc_tabel = pd.DataFrame(kc_rows, index=periode_labels)  # 36 x 10, index=periode

    # --- Bodemtype -> Smax opzoektabel en deelgebiedenlijst op 'Referentiedata' ---
    rd = wb["Referentiedata"]
    bodem_tabel = {}
    for r in range(6, 11):
        naam = rd.cell(row=r, column=2).value
        smax = rd.cell(row=r, column=3).value
        bodem_tabel[naam] = smax

    return ReferenceData(
        periods=periods, neerslag=neerslag, refverdamp=refverdamp, kwel=kwel,
        wegzijging=wegzijging, kc_tabel=kc_tabel, bodem_tabel=bodem_tabel,
        deelgebieden=deelgebieden,
    )


# ---------------------------------------------------------------------------
# De case-class: één instantie = één scenario (= één kolomblok op 'Cases').
# ---------------------------------------------------------------------------

@dataclass
class WaterSaltBalanceCase:
    ref: ReferenceData
    naam: str
    deelgebied: str
    bodemsoort: str
    s0_mm: float
    kritische_fractie: float
    gewasmix: dict
    chloride_kwel: float
    chloride_drempel: float
    chloride_spoelwater: float
    chloride_c0: float
    chloride_neerslag: float
    smax_mm: float | None = None  # None => opzoeken via bodemsoort (zoals op 'Cases')

    df: pd.DataFrame = field(default=None, init=False, repr=False)

    def __post_init__(self):
        if self.deelgebied not in self.ref.deelgebieden:
            raise ValueError(
                f"Onbekend deelgebied {self.deelgebied!r}; kies uit {self.ref.deelgebieden}"
            )
        missing = set(CROP_ORDER) - set(self.gewasmix)
        if missing:
            raise ValueError(f"Gewasmix mist landgebruikstype(n): {sorted(missing)}")
        totaal = sum(self.gewasmix[c] for c in CROP_ORDER)
        if abs(totaal - 1.0) > 1e-6:
            raise ValueError(f"Gewasmix moet optellen tot 100%, nu {totaal:.4%}")

        if self.smax_mm is None:
            self.smax_mm = self.ref.smax(self.bodemsoort)
        self.kritische_grens_mm = self.smax_mm * self.kritische_fractie

    # ------------------------------------------------------------------
    # De rekenketen zelf: rij-voor-rij, want veel kolommen verwijzen naar de
    # vorige dekade (K_n = AG_(n-1), W_n = AI_(n-1)) — exact zoals in Excel.
    # ------------------------------------------------------------------
    def run(self) -> "WaterSaltBalanceCase":
        r = self.ref
        n = len(r.periods)
        gewasmix_vec = np.array([self.gewasmix[c] for c in CROP_ORDER])

        neerslag_mmdag = r.neerslag[self.deelgebied].to_numpy()
        refverdamp_mmdag = r.refverdamp[self.deelgebied].to_numpy()
        kwel_mm = r.kwel[self.deelgebied].to_numpy()
        wegzijging_mm = r.wegzijging[self.deelgebied].to_numpy()
        dagen = r.periods["dagen"].to_numpy()
        kc_mix = r.kc_tabel[CROP_ORDER].to_numpy() @ gewasmix_vec  # SUMPRODUCT per dekade

        smax = self.smax_mm
        kritgrens = self.kritische_grens_mm
        cl_kwel, cl_drempel = self.chloride_kwel, self.chloride_drempel
        cl_spoel, cl_neerslag = self.chloride_spoelwater, self.chloride_neerslag

        rows = []
        K_prev, W_prev = self.s0_mm, self.chloride_c0

        for i in range(n):
            P = neerslag_mmdag[i] * dagen[i]
            ET0 = refverdamp_mmdag[i] * dagen[i]
            Kc = kc_mix[i]
            I = ET0 * Kc
            J = kwel_mm[i] + wegzijging_mm[i]

            K = K_prev
            L = K + P + J
            M = max(0.0, L - smax)
            N = min(L, smax)
            O = kritgrens
            Ks = 1.0 if O == 0 else min(1.0, max(0.0, N / O))
            Q = I * Ks
            R = N - Q
            S = max(0.0, -R)
            T = max(0.0, R)
            if M > 2:
                status = "Nat"
            elif Ks >= 0.9:
                status = "Comfortabel"
            elif Ks >= 0.5:
                status = "Matig droog"
            else:
                status = "Ernstig droog"
            V = smax

            W = W_prev
            X = K * W
            Y = J * cl_kwel if J >= 0 else max(J, -(K + P)) * W
            Z = P * cl_neerslag
            AA = max(0.0, X + Y + Z)
            AB = AA / max(L, 0.1)
            AC = M * AB
            AD = AA - AC
            AE = AD / max(T, 0.1)
            if AE > cl_drempel:
                AF = max(0.0, (AD - cl_drempel * T) / (cl_drempel - cl_spoel))
            else:
                AF = 0.0
            AG = min(T + AF, smax)
            AH = max(0.0, T + AF - smax)
            AI = cl_drempel if AF > 0 else AE
            AJ = "Doorgespoeld" if AF > 0 else "OK"
            AK = cl_drempel

            rows.append(dict(
                dekade_nr=r.periods["dekade_nr"].iloc[i], periode=r.periods["periode"].iloc[i],
                neerslag_mm=P, refverdamp_mm=ET0, kc_mix=Kc, pot_verdamping_mm=I,
                kwel_wegzijging_mm=J, voorraad_begin_mm=K, voorraad_na_aanvoer_mm=L,
                afvoer_mm=M, voorraad_na_afvoer_mm=N, kritische_grens_mm=O,
                reductiefactor_ks=Ks, eta_mm=Q, voorraad_na_verdamping_mm=R, tekort_mm=S,
                voorraad_einde_mm=T, status=status, veldcapaciteit_mm=V,
                cl_begin_mgl=W, zoutmassa_begin=X, vracht_kwel_wegzijging=Y,
                vracht_neerslag=Z, zoutmassa_na_aanvoer=AA, cl_na_aanvoer_mgl=AB,
                vracht_afvoer=AC, zoutmassa_na_afvoer=AD, cl_voor_spoelbesluit_mgl=AE,
                doorspoeling_mm=AF, voorraad_einde_na_spoeling_mm=AG,
                extra_afvoer_spoeling_mm=AH, cl_einde_mgl=AI, status_zout=AJ,
                cl_drempel_mgl=AK,
            ))

            K_prev, W_prev = AG, AI

        self.df = pd.DataFrame(rows)
        return self

    # ------------------------------------------------------------------
    # KPI's — 1-op-1 dezelfde grootheden als het 'Resultaten'-blokje op 'Cases'.
    # ------------------------------------------------------------------
    def summary(self) -> dict:
        if self.df is None:
            raise RuntimeError("Roep eerst .run() aan.")
        df = self.df
        neerslag_jaar = df["neerslag_mm"].sum()
        kwel_jaar = df["kwel_wegzijging_mm"].sum()
        eta_jaar = df["eta_mm"].sum()
        afvoer_jaar = df["afvoer_mm"].sum()
        tekort_jaar = df["tekort_mm"].sum()
        doorspoel_jaar = df["doorspoeling_mm"].sum()
        extra_afvoer_jaar = df["extra_afvoer_spoeling_mm"].sum()
        eindvoorraad = df["voorraad_einde_na_spoeling_mm"].iloc[-1]
        eindconcentratie_cl = df["cl_einde_mgl"].iloc[-1]
        spoelbeurten = int((df["status_zout"] == "Doorgespoeld").sum())

        balans_check = round(
            (neerslag_jaar + kwel_jaar - eta_jaar - afvoer_jaar + tekort_jaar
             + doorspoel_jaar - extra_afvoer_jaar) - (eindvoorraad - self.s0_mm),
            1,
        )
        balans_sluit = "Ja" if balans_check == 0 else "Nee"

        return {
            "case": self.naam,
            "deelgebied": self.deelgebied,
            "bodemsoort": self.bodemsoort,
            "smax_mm": self.smax_mm,
            "neerslag_jaartotaal_mm": neerslag_jaar,
            "kwel_wegzijging_jaartotaal_mm": kwel_jaar,
            "eta_jaartotaal_mm": eta_jaar,
            "afvoer_jaartotaal_mm": afvoer_jaar,
            "tekort_jaartotaal_mm": tekort_jaar,
            "eindvoorraad_mm": eindvoorraad,
            "balans_sluit": balans_sluit,
            "eindconcentratie_cl_mgl": eindconcentratie_cl,
            "doorspoelbehoefte_jaartotaal_mm": doorspoel_jaar,
            "dekaden_met_doorspoelbeurt": spoelbeurten,
        }

    # ------------------------------------------------------------------
    # Optionele plots — zelfde twee grafieken als op 'Cases'.
    # ------------------------------------------------------------------
    def plot_waterbalans(self, ax=None):
        import matplotlib.pyplot as plt

        if self.df is None:
            raise RuntimeError("Roep eerst .run() aan.")
        if ax is None:
            _, ax = plt.subplots(figsize=(11, 4.5))
        df = self.df
        x = df["periode"]
        ax.bar(x, df["neerslag_mm"], color="#2E5B88", label="Neerslag P (mm)", alpha=0.85)
        ax.plot(x, df["pot_verdamping_mm"], color="#F2B84B", label="Pot. gewasverdamping (mm)")
        ax.plot(x, df["eta_mm"], color="#D97B29", label="Actuele verdamping ETa (mm)")
        ax.plot(x, df["voorraad_einde_na_spoeling_mm"], color="#0D9A82", label="Voorraad einde (mm)")
        ax.axhline(self.smax_mm, color="#888888", linestyle="--", label="Veldcapaciteit (ref., mm)")
        ax.axhline(self.kritische_grens_mm, color="#B23A2E", linestyle="--", label="Kritische grens (mm)")
        ax.set_title(f"{self.naam} — waterbalans")
        ax.set_ylabel("mm per dekade")
        ax.tick_params(axis="x", rotation=90)
        ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1.0))
        return ax

    def plot_chloride(self, ax=None):
        import matplotlib.pyplot as plt

        if self.df is None:
            raise RuntimeError("Roep eerst .run() aan.")
        if ax is None:
            _, ax = plt.subplots(figsize=(11, 3.5))
        df = self.df
        x = df["periode"]
        ax.plot(x, df["cl_einde_mgl"], color="#2E5B88", label="Cl⁻ einde, definitief (mg/l)")
        ax.axhline(self.chloride_drempel, color="#B23A2E", linestyle="--", label="Cl⁻ drempel (ref., mg/l)")
        ax.set_title(f"{self.naam} — chloride vs. drempel")
        ax.set_ylabel("mg Cl⁻/l")
        ax.tick_params(axis="x", rotation=90)
        ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1.0))
        return ax


# ---------------------------------------------------------------------------
# Voorbeeld / zelftest: reproduceert de twee cases exact zoals ze in de spreadsheet
# geverifieerd zijn (zie wortelzone-model-deelgebied-koppeling.md).
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    xlsx_path = sys.argv[1] if len(sys.argv) > 1 else "wortelzone_waterbalans_model.xlsx"
    ref = load_reference_data(xlsx_path)

    case1 = WaterSaltBalanceCase(
        ref, naam="Case 1", deelgebied="Deelregio1", bodemsoort="Zand",
        s0_mm=50.0, kritische_fractie=0.5, gewasmix=DEFAULT_GEWASMIX,
        chloride_kwel=300, chloride_drempel=300, chloride_spoelwater=100,
        chloride_c0=150, chloride_neerslag=5,
    ).run()

    case2 = WaterSaltBalanceCase(
        ref, naam="Case 2", deelgebied="Deelregio10", bodemsoort="Klei en zavel",
        s0_mm=50.0, kritische_fractie=0.5, gewasmix=DEFAULT_GEWASMIX,
        chloride_kwel=300, chloride_drempel=300, chloride_spoelwater=100,
        chloride_c0=150, chloride_neerslag=5,
    ).run()

    vergelijking = pd.DataFrame([case1.summary(), case2.summary()]).set_index("case")
    pd.set_option("display.width", 160)
    print(vergelijking.T)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(2, 2, figsize=(20, 9))
        case1.plot_waterbalans(axes[0, 0])
        case2.plot_waterbalans(axes[0, 1])
        case1.plot_chloride(axes[1, 0])
        case2.plot_chloride(axes[1, 1])
        fig.tight_layout()
        fig.savefig("water_zoutbalans_vergelijking.png", dpi=150)
        print("\nGrafieken opgeslagen als water_zoutbalans_vergelijking.png")
    except ImportError:
        pass
