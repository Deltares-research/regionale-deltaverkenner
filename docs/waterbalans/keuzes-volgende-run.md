# Keuzes die vastliggen vóór de volgende run (12 nov 2026)

Doel: elke run moet reproduceerbaar zijn uit een vaste lijst keuzes. Per keuze: waar hij staat, wat nu geldt, wat open is.
(Stand 12 november / 3 december 2026; sindsdien zijn de afregeling per regio en de Cauchy-vertraging toegevoegd, zie afregeling-per-regio.md.)

| # | Keuze | Waar | Nu | Open / voorstel |
|---|---|---|---|---|
| 1 | Beregeningsregel | blad Algemeen `beregening_regel` (0 = tot veldcapaciteit, 1 = alleen behoefte) | rij ontbreekt in de werkmap, dus 0 (sinds 10 dec: 1 in de gebruikte werkmap) | Met client afstemmen. Client-opmerking pleit voor 1. |
| 2 | Bron kwel en wegzijging | `scen_kwel`, `scen_wegzijging` (kolomnaam in de bladen Kwel en Wegzijging) | Runs beheerwissel: Basis (placeholder). Peil/capillair-analyse: Deelregio17. | Bevestigen dat de deelregiokolommen LHM-cijfers zijn; dan overal de deelregiokolom. |
| 3 | Kwel/wegzijging voor open water | `openwater.py` | zelfde mm als het land | Eigen reeks of aanpassing na LHM-tussenresultaten. |
| 4 | Capillaire koppeling zone 2 | blad Algemeen `cap_koppeling_zone2` (0/1), `cap_plafond_mm_dekade` (50), `zone2_dikte_m` | 0 | Plafond kalibreren met LHM, of vervangen door twee vaste waarden per bodemtype (zonder/met peil). |
| 5 | Routering open water | blad Algemeen `ow_fallback_andere_klasse` (0/1) | 0 | Kiezen en vastleggen; heeft effect bij regio's zonder eigen peil- of niet-peilbakje. |
| 6 | Parameters open water | blad OpenWater / Algemeen: `ow_verdampingsfactor`, `ow_diepte_niet_peil_mm`, `ow_s0_niet_peil_fractie` | placeholders (1,0; 300; 0,0) | Echte waarden of bevestigen. |
| 7 | Streefpeil | blad Beheer `streefpeil_fractie` | 0,6 / 0,8 / 0,8 (met afregeling: één waarde per regio) | Is een fractie van smax2, geen peilhoogte. Bevestigen. |
| 8 | Beginvoorraad zone 2 | blad Algemeen `s0_2_fractie` | 1 (vol) | Vertekent éénjaarsvergelijkingen via voorraadverandering. Voorstel: één inspeeljaar, of rapporteer ook de gecorrigeerde waarde (water van buiten min voorraadverandering). |
| 9 | Meteo | `scen_neerslag`, `scen_potverdamping` | kolom Deelregio17 | Vastleggen welk jaar of welke reeks dit is. |
| 10 | Landgebruiksoppervlakken | `LandgebruiksOppervlaktes_peil.xlsx` (bladen basecase en scenario) | csv-oppervlakken wijken af van de oude (Deelregio13 -47%) | Vraag aan de leverancier. |
| 11 | Rapportageperiode | uitvoer | jaar en zomerhalfjaar (dekade 10-27) | Vastleggen welke de hoofdgrootheid is: water van buiten, jaar of zomer. |

Per run vastleggen: bovenstaande keuzes, versie van `regiomodel.py` en `bodemprofielen.py`, en de invoerwerkmap (naam en datum).

Reeds vastgelegd: capillair naar open water bestaat niet; open water heeft wel kwel en wegzijging (beslissing 12 nov 2026). De Dash-app blijft buiten beschouwing tot het model stabiel is.
