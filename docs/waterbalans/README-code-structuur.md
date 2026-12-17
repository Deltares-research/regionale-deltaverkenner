# Regionale waterbalans Nederland – code (opgeschoond, 3 december 2026)

> Dit document beschrijft de mapindeling van de oorspronkelijke oplevering. De huidige plek van de bestanden staat in [README.md](README.md).

Twee-reservoirs bodemwatermodel (profielen per landgebruik × bodemtype × beheervorm, zes beheervormen),
opgeteld per regio, met open-water-bakjes. Eenheden: mm per dekade, m³ = mm × m² / 1000.

## Indeling

```
model/          alles wat je nodig hebt om te rekenen (zet hier ook je Excel-werkmappen)
hulpscripts/    optioneel: staring/, excel_interface/, dash_app/
archief/        oud of eenmalig; niet nodig, bewaard ter referentie
```

### model/ (één map, onderling afhankelijk)

| Bestand | Rol |
|---|---|
| `bodemprofielen.py` | Profielklassen (zone 1 en 2, peilbeheer, optionele Staring-koppeling) |
| `regiomodel.py` | `draai_regio(...)`: Excel inlezen, profielen bouwen, optellen per regio |
| `openwater.py` | Open-water-bakjes (peilbeheerd / niet-peilbeheerd) |
| `uitvoer_excel.py` | Standaard Excel-uitvoer (regio per dekade, per profiel) |
| `uitvoer_volledig.py` | Volledige uitvoer: alle voorraden en fluxen per profiel per dekade |
| `scenario_regio.py` | Spyder-script (cellen met `# %%`): regio kiezen, draaien, plots, Excel-uitvoer |
| `gevoeligheid_peil_capillair.py` | Gevoeligheidsmatrix streefpeil_fractie × capillaire factor (alleen met `cap_koppeling_zone2` = 0) |

Invoer die naast de scripts verwacht wordt (naam instelbaar bovenin `scenario_regio.py`):
`scenario_invoer_template.xlsx` (Bodem, Gewas, Beheer, Algemeen, Kc_vector, tijdreeksen) en
`LandgebruiksOppervlaktes_peil.xlsx` (blad Landgebruik, zes beheervormen).
Open `scenario_regio.py` in Spyder met als werkmap `model/`.

Let op: de bladen `Landgebruik_basecase` en `Landgebruik_scenario` bevatten alleen de regio die in
`Landgebruik_UI` (cel A1) is gekozen. Voor een andere regio: kies die daar, of geef met `landgebruik_df`
de volledige tabel `Landgebruik` mee (zoals de Dash-app en het gevoeligheidsscript doen).

### hulpscripts/

- `staring/` – Staring-tabellen en stationaire flux (Mualem–van Genuchten), bouwt het blad `CapOpstijging`.
  Alleen nodig als de koppeling capillaire opstijging ↔ vulling zone 2 weer wordt aangezet (nu geparkeerd,
  zie het project-document `capillaire-opstijging-koppeling-zone2.md`). Vereist `scipy`.
- `excel_interface/` – `bouw_landgebruik_peil.py` zet de peil0/peil1-csv's om in `LandgebruiksOppervlaktes_peil.xlsx`
  (nodig bij nieuwe csv's). `ui_*.py` en `check_rels.py` bouwden de Excel-interface (change-blokken, regio-dropdown);
  naslag, niet voor dagelijks gebruik.
- `dash_app/` – Dash-app (zes beheervormen, cases als JSON). Start met `python app.py` in die map; zoekt het
  model standaard in `../../model`. Aanpasbaar met de omgevingsvariabelen `REGIO_MODEL_DIR`, `REGIO_EXCEL`,
  `REGIO_LANDGEBRUIK`, `REGIO_CASES_DIR`. Nog niet opnieuw getest met de nieuwste `regiomodel.py`.

### archief/

Vervangen of eenmalig: `importeer_landgebruik_csv.py` (drie beheervormen, vervangen door `bouw_landgebruik_peil.py`),
`scenario_vanuit_excel.py`, `walkthrough_bodemprofielen.py` (uitleg voor Spyder), `water_zoutbalans_model.py` (eerste
Python-vertaling van het Excel-model), `soilprofile_boezem_architectuur_schets.py` (ontwerpschets),
`maak_teksten_invoerwerkmap.py` (eenmalig). `patch_regiomodel.py` is vervallen: `regiomodel.py` heeft de
parameter `landgebruik_df` al.

## Bekende beperkingen

- Met `cap_koppeling_zone2` = 0 heeft peilbeheer geen effect op de actuele verdamping (vaste capillaire plafond).
- Open-water-parameters (`ow_verdampingsfactor`, `ow_diepte_niet_peil_mm`) zijn placeholders; chloride wordt in open water niet bijgehouden.
- Kwel en wegzijging zijn nog placeholderwaarden; koppeling regio → meteo ontbreekt (Dash: tijdelijke koppeling in `config.py`).
