# Capillaire opstijging gekoppeld aan zone 2, uit de Staringreeks (2 december 2026)

Dit beantwoordt open punt 1 uit `peilbeheer-beheervormen-ontwerp.md` (capillaire opstijging bij peilbeheer). Besluit Willem (2 december): de maximale opstijging komt uit de Staringreeks, niet uit kalibratie, want er zijn geen kalibratiereeksen en het gaat om geaggregeerde profielen. De schakelaar staat standaard uit.

**Status (2 december 2026): geparkeerd.** De gebruikers willen eerst het effect van peilbeheer op aanvoer en afvoer zien, en de koppeling maakt van de afstand tot het grondwater een nieuwe, niet te controleren toestandsvariabele (richting een procesmodel als MetaSWAP) en verschuift de baseline (ETa +26%). Besluit: de koppeling blijft uit en wordt niet verder uitgebouwd. Peilbeheer heeft in het model geen effect op de ETa; dat is een bekende beperking. Als dat effect later nodig is, is het eenvoudigste alternatief twee vaste invoerwaarden per bodemtype voor de maximale opstijging (zonder peil en met peil), afgelezen uit de Staring-tabel op één vooraf gekozen diepte. Controle van de ETa in de baseline tegen LHM per deelregio geeft aan of meer detail nodig is.

## Aanleiding

Bij Deelregio17 gaf een andere `streefpeil_fractie` (0,4 tot 0,8) wel een andere peilaanvoer (1,1 tot 19,2 mln m³ per jaar), maar de ETa (629,4 mln m³) en de capillaire opstijging (158,8 mln m³) bleven exact gelijk. De opstijging is `min(tekort zone 1, max_capillaire_opstijging, begin-voorraad zone 2)` en zit in de droge dekaden op het vaste plafond uit blad `Bodem` (5 of 10 mm per dekade, een schatting, niet uit een bron), terwijl zone 2 nog voor 85 tot 90% gevuld is.

## Methode

Zone 2 geldt als maat voor de grondwaterstand. Met vulling = voorraad zone 2 (begin dekade) / smax2:

1. afstand tot het grondwater `d = (1 - vulling) x zone2_dikte_m` (zone 2 is 2 m dik, besluit 25 november)
2. maximale opstijging = `min(cap_plafond_mm_dekade, tabel(d, bodemtype))`, log-lineair geïnterpoleerd in blad `CapOpstijging`
3. de bestaande begrenzing door het tekort in zone 1 en de voorraad van zone 2 blijft gelden

### Hoe de tabel is berekend

Bron: Wösten e.a. (2001), Alterra-rapport 153, tabel 3 (Mualem-van Genuchten-parameters per bouwsteen), https://edepot.wur.nl/43272. Bij stationaire stroming geldt voor grondwater op z = 0 en zuigspanning ψ aan de bovenkant: `d = ∫ dψ / (1 + Q/K(ψ))` van 0 tot ψ. Daaruit volgt de maximale flux Q bij een afstand d.

- Zuigspanning aan de bovenkant 16000 cm (pF 4,2, de droogste toestand in tabel 4 van het rapport): dat geeft de maximale flux.
- Per bodemklasse het ongewogen gemiddelde over de ondergrondbouwstenen: Zand O1–O4, Klei en zavel O8–O13, Leem O14–O15, Moer O18, Veen O16–O17 (indeling uit `bodemparameters-nederlandse-bodemtypen.md`; grof zand, keileem en beekleem zitten er niet in).
- Controle: de kritieke z-afstand voor 1 mm/dag (tabel 4 van het rapport) komt in 40 vergeleken punten (14 bouwstenen, ψ = 100, 1000 en 16000 cm) binnen 5% uit (meestal binnen 2%).
- Code: `staring/staring_data.py` (tabel 3), `staring/staring_flux.py` (berekening), `staring/bouw_staring_capillair.py` (maakt het blad `CapOpstijging`).

Maximale opstijging in mm per dekade (10 mm/dekade = 1 mm/dag):

| afstand tot grondwater | Zand | Klei en zavel | Leem | Moer | Veen |
|---|---|---|---|---|---|
| 25 cm | 501 | 111 | 412 | 1093 | 78 |
| 50 cm | 129 | 43 | 182 | 409 | 31 |
| 100 cm | 21 | 14 | 73 | 131 | 11 |
| 150 cm | 6,4 | 7,0 | 40 | 62 | 5,3 |
| 200 cm | 2,7 | 4,1 | 25 | 36 | 3,1 |

De oude vaste waarden (10 en 5) komen overeen met een grondwaterstand van ongeveer 1 m onder de wortelzone. Dichterbij is de maximale flux veel hoger, dieper veel lager.

## Invoer (alles optioneel; zonder schakelaar rekent het model als voorheen)

- Blad `Algemeen`: `cap_koppeling_zone2` (1 = aan; 0 of ontbrekend = vaste `max_capillaire_opstijging`), optioneel `zone2_dikte_m` (standaard 2) en `cap_plafond_mm_dekade` (standaard 50, zie onder).
- Nieuw blad `CapOpstijging` (kolom `afstand_cm` en een kolom per bodemtype, mm per dekade). `staring/CapOpstijging_Staring.xlsx` bevat het blad; kopieer het in Excel naar de invoerwerkmap.
- Ontbreekt het blad of een bodemtype, dan volgt een duidelijke KeyError.

Code: `zet_capillaire_koppeling(...)` en `_max_opstijging(voorraad2_begin)` op de basisklasse in `bodemprofielen.py`; `regiomodel.py` leest de schakelaar en het blad.

Het plafond is geen kalibratieparameter. Het begrenst alleen de flux bij een afstand van bijna 0 en ligt met 50 mm per dekade (5 mm/dag) boven de piekvraag.

## Test (Deelregio17, nieuwe csv; alle landprofielen zijn hier '+ peil'; zelfde streefpeil_fractie voor alle peilvormen)

Schakelaar uit: identiek aan de vorige berekening en alle balansen sluiten. Met de schakelaar aan sluiten alle balansen en de open-waterbalans ook.

| koppeling | fractie | ETa | aanvoer_peil | afvoer regio | extern |
|---|---|---|---|---|---|
| uit | 0,4 | 629,4 | 1,1 | 419,6 | 71,5 |
| uit | 0,8 | 629,4 | 19,2 | 427,8 | 85,7 |
| aan | 0,4 | 792,5 | 13,8 | 313,1 | 53,4 |
| aan | 0,6 | 802,3 | 98,9 | 337,0 | 136,0 |
| aan | 0,8 | 812,9 | 252,1 | 439,7 | 286,4 |
| aan | 1,0 | 812,9 | 490,0 | 673,2 | 523,7 |

(mln m³ per jaar; potentiële gewasverdamping 812,9.)

Gevoeligheid (ETa bij fractie 0,4 en 0,8, mln m³): zone2_dikte_m 1 m geeft 812,9 en 812,9, 2 m geeft 792,5 en 812,9, 3 m geeft 765,3 en 811,0. Plafond 30, 50 en 100 mm per dekade geeft bij fractie 0,4 respectievelijk 789,5, 792,5 en 792,5.

## Wat dit betekent

- Peilbeheer heeft nu effect op de verdamping, en de ETa-tekorten verdwijnen bij een fractie van 0,8 of hoger.
- De baseline verschuift sterk: ook bij een lage fractie stijgt de ETa van 629 naar 792 mln m³ (+26%) en daalt de afvoer met ongeveer 105 mln m³. Zone 2 staat meestal bijna vol (kwel en percolatie), dus de afstand tot het grondwater is klein en de maximale opstijging hoog. Dit gebeurt in alle profielen, ook zonder peilaanvoer. Leg de baseline opnieuw vast voordat de schakelaar voor echte scenario's aan gaat, en vergelijk met LHM.
- De grootste onzekerheid is nu de omrekening van de vulling van zone 2 naar een afstand tot het grondwater (`d = (1 - vulling) x dikte`). Zone 2 is een voorraad aan beschikbaar vocht (pF 2 tot 4,2), geen grondwaterstand. Een dikte van 1 tot 3 m geeft bij een lage fractie een ETa tussen 765 en 813 mln m³. Een betere benadering deelt het tekort van zone 2 door een bergingscoëfficiënt per bodemtype (af te leiden uit θs minus θ bij pF 2 in de Staringparameters).
- De Staringreeks beschrijft een homogeen profiel; dunne lagen kunnen de opstijging verstoren (rapport, par. 5.3).
- Bij hoge fracties wordt de peilaanvoer groot, en daarmee ook de inlaat uit extern water voor het open water.

## Vervolg

1. Beslissen of de koppeling voor alle profielen geldt (huidige opzet) of alleen voor peilprofielen.
2. De afstand tot het grondwater bepalen met een bergingscoëfficiënt in plaats van `dikte x (1 - vulling)`.
3. Baseline opnieuw vastleggen en de afvoer vergelijken met LHM.
