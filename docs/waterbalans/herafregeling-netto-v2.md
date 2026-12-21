# Herafregeling v2 op de netto LHM-reeks (21 december 2026)

## Aanleiding
Sinds v1.2 rapporteert het model het peilbeheer ook als netto reeks (`openwater.peilbeheer_netto_per_dekade`, zie `peilbeheer-netto-lhm.md`), in dezelfde zin als de LHM-reeks `vraag_peilbeheer` (negatief bij overschot). De afregeling v1 (11 december) was bepaald op een modelreeks die nooit negatief wordt (inlaat minus beregening uit oppervlaktewater). Set v2 stemt het streefpeil af op de netto reeks.

## Wat is gedaan
- cap_factor overgenomen uit v1 (beregening hangt niet van het peilbeheer af; de beregeningstotalen zijn ongewijzigd).
- Streefpeil_fractie opnieuw bepaald: model-peilbeheer (netto reeks, zomer, dekade 10-27) gelijk aan LHM vraag_peilbeheer zomer. Raster 0,05 tot 1,0 voor elke c in (0, 475, 1500), daarna bisectie binnen het rasterinterval tot het zomertotaal binnen 0,3% van LHM ligt. v1 gebruikte alleen lineaire interpolatie op het raster, wat bij de knik rond 0,5 tot ongeveer 10% afwijking kon geven.
- Keuze van c met dezelfde regel als v1: LHM-zomertotaal binnen 3%, RMSE per dekade minstens 10% lager, correlatie niet meer dan 0,05 slechter, of anders het totaal niet haalbaar.
- Test: `python tests/test_afregeling.py` (set v2) reproduceert voor alle regio's beregening (jaar) en netto peilbeheer (zomer) uit blad Resultaat_2018 van `invoer/afregeling_v2_LHM2018_netto.xlsx`.
- Scripts: `afregeling/herafregeling_netto.py` (raster), `herafregeling_basis.py` (basis zonder afregeling), `herafregeling_selectie.py` (streefpeil en bisectie), `herafregeling_bouw.py` (keuzeregel en tabel), `herafregeling_werkmap.py` (afregelbestand en vergelijkingswerkmap).

## Uitkomst
- c ongewijzigd: 1500 dagen voor Deelregio 3, 4, 5, 9, 10, 17; 475 voor Deelregio 14; overig 0.
- Streefpeil_fractie (v1 naar v2): D1 0,710/0,706; D2 0,658/0,655; D3 0,619/0,620; D4 0,757/0,707; D5 0,176/0,181; D6 0,245/0,208; D7 0,557/0,566; D8 0,623/0,627; D9 0,799/0,795; D10 0,963/0,966; D11 0,050/0,264; D12 0,710/0,710; D14 0,900/0,902; D15 0,578/0,581; D16 0,570/0,588; D17 0,990/0,997; D18 0,927/0,932; D20 0,667/0,669; D21 0,512/0,522. Deelregio13 geen afregeling, Deelregio19 n.v.t.
- Groot verschil (meer dan 0,02): Deelregio 4, 6 en 11 (Deelregio11 zit niet meer op de ondergrens 0,05).
- De v1-waarden, gemeten in de netto reeks, missen het LHM-zomertotaal met meer dan 3% in Deelregio 4 (+17%), 6 (+38%), 7 (-4%), 11 (-18%), 16 (-21%), 17 (-3%) en 21 (-10%); voor 7, 17 en 21 komt dat deels door de grovere oplosmethode in v1. Met v2 zit elke afgeregelde regio binnen 0,3%.
- Het verloop per dekade verbetert niet: gemiddelde RMSE 3,56 (v1) tegen 3,58 (v2), gemiddelde correlatie 0,40 tegen 0,39. De afregeling stuurt alleen op het zomertotaal. Negatieve dekaden: LHM 218, model 258 (alle regio's).
- ETa-stijging t.o.v. basis (cap_factor 1, standaard streefpeil): 6 tot 27%, ongewijzigd.

## Beperkingen
Eén droog jaar (2018); geen ETa-controle tegen LHM; effectief en niet fysisch. De netto reeks van het model telt het watervlak en de peilaanvulling van het land mee, niet de afvoer van het land; wat LHM precies als overschot telt is niet bekend (vraag voor Deltares).
Het scenariovoorbeeld Deelregio17, de zoutvoorbeeldrun en de meerjarige resultaten zijn niet opnieuw doorgerekend met v2.
