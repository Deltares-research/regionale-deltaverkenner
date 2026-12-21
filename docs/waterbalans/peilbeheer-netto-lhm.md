# Netto peilbeheer in LHM-zin (18 december 2026)

## Aanleiding
Willem (18 dec): LHM gebruikt overschot eerst om tekorten bij peilbeheer op te vullen en schrijft de daarna overblijvende afvoer als negatief bij de aanvoer voor peilbeheer weg. Dat verklaart de negatieve waarden in de LHM-reeks `vraag_peilbeheer` (negatieve dekaden in 19 van 21 regio's).

## Wat het model al deed
In het peilbeheerde open-waterbakje wordt overschot (neerslag op het watervlak, kwel, afvoer van het land) per dekade al verrekend met de vraag (verdamping, wegzijging, peilaanvulling land, beregening): alleen het saldo wordt `extern` (inlaat) of `afvoer`. Het verschil met LHM zat vooral in de rapportage: de inlaat wordt nooit negatief en de afvoer staat apart.

## Wat is toegevoegd (rapportage, geen wijziging van de rekenkern)
`openwater.peilbeheer_netto_per_dekade(openwater, tijd_lang)` (m3 per dekade):

netto = (verdamping + wegzijging - neerslag - kwel) op het peilbeheerde watervlak, niet naar 0 afgekapt, plus de peilaanvulling van het land (`aanvoer_peil` van de profielen met ' + peil').

Positief = tekort, negatief = overschot. Beregening uit oppervlaktewater zit er niet in (LHM heeft die apart). `kern()` in `runs/run_meerjarig.py` (en dus ook het scenarioscript) geeft er drie kolommen bij: `peilbeheer_netto` (jaar), `peilbeheer_netto_zomer` (dekade 10-27) en `peilbeheer_overschot` (som van de negatieve dekaden). Inlaat, afvoer, beregening en verdamping zijn ongewijzigd; `tests/test_peilbeheer_netto.py` controleert de identiteit met de bestaande open-waterkolommen en de referentiewaarden.

## Waarom niet het volledige landoverschot
Is de volledige afvoer van het land eerst tegen het peiltekort weggestreept (de reeks `wv + peilaanvulling - afvoer land`), dan komt het jaartotaal in alle regio's op -130 tot -450 mln m3 uit (D17: -272), terwijl LHM positief is (D17: +99,6). In LHM telt dus niet het volledige landoverschot mee, of het overschot is veel kleiner dan wat het model afvoert. Dat is een open punt voor de klant.

## Vergelijking met LHM, 2018, afgeregeld (cap_factor + streefpeil_fractie, zonder Cauchy)
Bestand `peilbeheer_netto_vergelijking_LHM_2018.xlsx` (per regio en per dekade, grafiek per regio).
- Correlatie per dekade (gemiddeld over de regio's met variatie): 0,46 (oude reeks: inlaat min beregening) naar 0,54 (netto). In 12 regio's beter (verschil meer dan 0,02), in 2 slechter, in de overige vrijwel gelijk.
- RMSE ongewijzigd (3,08 tegen 3,14 mln m3 per dekade); gemiddelde relatieve afwijking van het jaartotaal 1,41 naar 1,24.
- Negatieve dekaden: LHM 218, model netto 285, oude reeks 19.
- Jaartotaal dicht bij LHM (binnen ongeveer 15%): D1, D2, D4, D8, D9, D12, D17 en enkele andere; te hoog: D5, D6, D15, D20; te laag: D10, D18. In D2, D11 en D21 heeft LHM geen of weinig negatieve dekaden, het model netto wel.

## Open punten
1. Wat telt LHM precies als overschot? (watervlak alleen, ook land, welk deel); vraag voor Deltares.
2. Eén droog jaar (2018).
3. Beregeningsvraag blijft bruto; of LHM beregening uit overschot dekt is niet bekend.
