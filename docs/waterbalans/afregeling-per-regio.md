# Afregeling per regio (blad Regio_afregeling), 11 december 2026

## Besluit
De afregeling op de LHM-vraag van 2018 komt als apart blad `Regio_afregeling` in de invoerwerkmap, één rij per deelregio. De globale bladen Bodem en Beheer blijven ongewijzigd (ongecalibreerde basis blijft reproduceerbaar). Keuze Willem: één streefpeil_fractie per regio (voor alle '+ peil'-beheervormen), dus geen behoud van de verhouding 0,6 / 0,8.

## Blad Regio_afregeling
Kolommen: `regio | afregelset | cap_factor | streefpeil_fractie | smax2_factor | peil_weerstand_dagen | bergingscoefficient_zone2 | toelichting`. Lege cel of `n.v.t.` = geen afregeling voor die parameter (standaardgedrag). Eén rij per regio; dubbele regio's geven een foutmelding; waarden buiten bereik ook.

Rij voor blad Algemeen (schakelaar):
`afregeling_gebruiken | 0 | - | 1 = waarden per regio uit blad Regio_afregeling gebruiken; 0 of rij ontbreekt = standaardwaarden uit de invoerwerkmap.`

## Code
- `regiomodel.lees_afregeling(pad, regio)` leest en valideert de rij.
- `draai_regio(..., afregeling=None, afregeling_pad=None)`: `afregeling` True/False vervangt de schakelaar in Algemeen; `afregeling_pad` = bestand met het blad (standaard dezelfde werkmap). Expliciet meegegeven argumenten (cap_factor != 1, smax2_factor != 1, streefpeil_fractie_override, peil_weerstand_dagen, bergingscoefficient) gaan voor op de tabel. Geen rij voor de regio: waarschuwing en standaardwaarden.
- De toegepaste waarden staan in `uitvoer.keuzes["afregeling"]` en in blad Lees mij van beide Excel-uitvoerbestanden.
- Standaard (afregeling uit) is het gedrag ongewijzigd: referentietest Deelregio17 2018 geeft dezelfde uitkomsten (beregening opp 23,922; ETa 629,305).

## Afregelset v1_LHM2018 (bestand afregeling_v1_LHM2018.xlsx)
Waarden uit `beste_afregeling_per_deelregio_2018.xlsx` (zie ook `claude/cauchy-uitwisseling-open-water-zone2.md`). Keuzeregel vertraging: c = 475 of 1500 alleen als het LHM-zomertotaal binnen 3% gehaald wordt, RMSE per dekade minstens 10% lager en correlatie niet meer dan 0,05 slechter, of als zonder vertraging het LHM-totaal niet gehaald werd. Cauchy aan voor Deelregio 3, 4, 5, 9, 10, 17 (c = 1500) en 14 (c = 475).
Deelregio13: geen afregeling (rij blanco; LHM heeft geen beregening en geen peilbeheer). Deelregio19: streefpeil_fractie n.v.t. (geen peilgebied). Deelregio11: streefpeil_fractie op de ondergrens 0,05.
Test (test_afregeling.py): met afregeling=True reproduceert het model voor alle 20 regio's de afregelresultaten (beregening jaar en peilbeheer zomer 2018); balansen sluiten. Kleine opmerking: bij Deelregio5 geeft de Cauchy-run 3,21 mln m3 beregening tegen 3,19 zonder vertraging.

## Beperkingen
Eén droog jaar (2018), geen ETa-controle tegen LHM (ETa gemiddeld +16% t.o.v. de basis), de afregeling is effectief en niet fysisch. Open bij de client: 475 dagen = c of tau, definitie LHM-peilbeheer.

## Aanvulling 21 december 2026 (v1.5): set v2_LHM2018_netto
Het model-peilbeheer in de afregeling is vervangen door de netto reeks (`openwater.peilbeheer_netto_per_dekade`), in dezelfde zin als de LHM-reeks `vraag_peilbeheer`. De streefpeil_fractie en de keuze voor de vertraging zijn opnieuw bepaald (bestand `invoer/afregeling_v2_LHM2018_netto.xlsx`, afregelset `v2_LHM2018_netto`); de cap_factor is gelijk aan v1. Zie `herafregeling-netto-v2.md`. De set v1 blijft beschikbaar voor reproductie van eerdere uitkomsten.
