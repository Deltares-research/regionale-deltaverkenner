# Open water: routering naar de andere soort (schakelaar ow_fallback_andere_klasse, 3 december 2026)

Aanvulling op `claude/open-water-ontwerp.md`. Standaard voedt het land van een soort (met of zonder ' + peil') alleen het open-waterbakje van dezelfde soort. Bestaat dat bakje niet (oppervlak 0), dan gaat de landafvoer rechtstreeks de regio uit en telt de beregening uit oppervlaktewater volledig als water van buiten. Daardoor laat een scenario waarin alleen het land van beheervorm wisselt (en al het open water peilbeheerd blijft) bijna geen effect zien.

## Schakelaar
Nieuwe rij in blad `Algemeen`: `ow_fallback_andere_klasse` (0 of 1, standaard 0 als de rij ontbreekt). Bij 1 gebruikt het land van een soort zonder eigen open water het bakje van de andere soort (afvoer erin, onttrekking eruit), mits dat bakje oppervlak heeft. Bij 0 is het gedrag identiek aan voorheen (getest: reeksen van basecase en scenario Deelregio17 verschillen 0,0).

## Code
`openwater.py`: `reken_openwater(..., fallback_andere_klasse=False)`; `regiomodel.py` leest de schakelaar uit `alg`.

## Gevolg voor de duiding
Zie `claude/gevoeligheid-beheerwissel-deelregio17.md`: met de schakelaar aan heeft scenario B (alleen land) wel effect op het water van buiten (met capillaire koppeling), omdat de peilaanvulling van het land dan van het peilbeheerde bakje afhangt. Zonder capillaire koppeling blijft dat effect vrijwel nul.
