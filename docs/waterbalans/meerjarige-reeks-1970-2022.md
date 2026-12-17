# Meerjarige meteoreeks 1970-2022 en basecase per jaar (10 dec 2026)

## Bron en bestand
- Map Output_100jarigereeks_Station&Satellietdata (Regionale Waterbalans/Data): per jaar 1970-2022 vijf csv's (Neerslag_mean_mmdag, RefVerdamp_mean_mmdag, Kwel_som_mmdecade, Wegzijging_som_mmdecade; ook Temp en ZoutlastKwel), 36 dekaden, Deelregio1-21.
- meteo_dekaden_1970_2022_deelregios.xlsx: de vier tijdreeksbladen in sjabloonopzet (kolommen dekade, jaar, datum_einde_dekade, Deelregio1-21; 1908 rijen). 2018 komt overeen met scenario_invoer_template.xlsx (neerslag: verschil max 0,005 mm/dag door afronding in het sjabloon).
- Ontbrekend in de bron: neerslag 20 juni 2017 (dekade 17) voor Deelregio16, 20 en 21; opgevuld met de mediaan van de andere deelregio's (0,108 mm/dag), geel gemarkeerd.
- Niet in de reeks: Kampereiland, Basis, Hoog, Average.

## Code
- regiomodel.draai_regio heeft nu `tijdreeks_pad` en `jaar`: leest het blok van 36 dekaden van dat jaar uit het meerjarige bestand en zet schrikkeljaar automatisch (calendar.isleap). Ontbrekende waarden in een reeks geven een ValueError. Zonder deze argumenten werkt het model als voorheen.
- run_meerjarig.py: basecase per jaar en regio (Pool), schrijft meerjarig/<regio>.pkl met kerncijfers (jaar en zomer).
- Jaren zijn onafhankelijk (elk jaar start met s0_fractie = 1, geen overdracht van het vorige jaar, geen inspeelperiode).

## Resultaat (basecase, regel 1, eigen streefpeil-waarden; werkmap meerjarig_basecase_alle_regios_1970_2022.xlsx)
- Deelregio17: beregening gemiddeld 7,5 mln m3 per jaar (P10 0,5; P90 14,0; max 29,6 in 1976); 2018: 25,3. Water van buiten gemiddeld 31,2 (2018: 62,3).
- 2018 ligt voor vrijwel alle deelregio's op het 96e-98e percentiel (beregening en water van buiten); factor 2018 / gemiddelde 3 tot 5 voor beregening.
- Gemiddeld over de regio's heeft na 1976 (neerslagtekort zomer 313 mm) 2018 het grootste tekort (269 mm).

## Landvoorraad begin en eind van het jaar (deltaS), 10 dec 2026
- `draai_regio(..., begin_voorraad={profiel_id: (s0_1, s0_2)})` laat een profiel met een eigen beginvoorraad starten (voor aaneengesloten meerjarige runs). `run_voorraad.py` draait per regio en jaar twee varianten: A onafhankelijke jaren (begin vol) en B aaneengesloten (eindvoorraad per profiel wordt beginvoorraad).
- Werkmap landvoorraad_deltaS_alle_regios_1970_2022.xlsx: begin, eind, verandering, vulling op 31 jan en laagste vulling per jaar en regio, plus samenvatting.
- Deelregio17 (capaciteit land 986,8 mln m3): in de meeste jaren is de bodem op 31 dec en 31 jan vrijwel vol (verandering rond -1 mln m3 bij onafhankelijke jaren). Na zeer droge jaren niet: 1971 -45,3 (vulling 95,4% op 31 dec), 1995 -44,7, 2018 -14,3, 1975 -17,6, 1976 -22,1. In de aaneengesloten run vult de voorraad in het volgende jaar aan (1972 +33,1), maar op 31 jan van 1972 is de vulling 97,3%.
- Grote verschillen tussen regio's: Deelregio1 (veel niet beheerd, kwel 105 en wegzijging -261 mm/jaar) is op 31 jan in 32 van de 53 jaren minder dan 99% gevuld (laagste 57,8% in 1977; na 2018 en 2022 66-75%); Deelregio6, 19, 5 en 4 idem in 17 tot 32 jaren. Deelregio10, 7, 8 en 20 zijn altijd vrijwel vol (0 jaren onder 99% op 31 jan).
- Het herstel is geen inspeeleffect: de regio's lopen in natte jaren (1994-1998) weer op tot circa 100%.

## Doorlopende run met overdracht van de voorraad (10 dec 2026)
- `draai_regio(..., begin_ow_niet_peil_fractie=...)` zet de beginvulling van het niet-peilbeheerde open water (naast `begin_voorraad` voor het land). `run_doorlopend.py`: per regio 1970-1979 eerst eenmaal inspelen vanaf volle voorraden, daarna 1970-2022 doorlopend; elk jaar start met de eindtoestand van het vorige (land per profiel, niet-peilbeheerd open water; chloride niet, alle concentraties zijn 0). `run_meerjarig.py` heeft nu `kern(u, regio, jaar)` voor de kerncijfers.
- Werkmap doorlopende_run_alle_regios_1970_2022.xlsx (alle kerncijfers per jaar en regio, voorraad begin/eind/deltaS, vergelijking met onafhankelijke jaren).
- Beregening en water van buiten veranderen nauwelijks ten opzichte van onafhankelijke jaren (Deelregio17: 7,5 en 31,3 mln m3 per jaar gemiddeld; ETa gelijk). De afvoer is lager waar de voorraad niet elk jaar volledig aanvult: Deelregio1 -18,7% (413 versus 508 mln m3 per jaar), Deelregio19 -9,4%, Deelregio6 -8,8%, Deelregio4 -3,2%, Deelregio5 -5,1%. Onafhankelijke jaren overschatten de afvoer in die regio's omdat elk jaar met een volle bodem begint.
- Deelregio1: 31 jan-vulling minimaal 57,6% (1977), 33 van 53 jaren onder 99%; ETa 3 mln m3 per jaar lager (-0,25%).
- Niet-peilbeheerd open water: hoogste eindvoorraad 12,4 mln m3 (Deelregio6); Deelregio17 heeft geen niet-peilbeheerd bakje.

## Grafieken aanvoer extern water in de doorlopende werkmap (10 dec 2026)
- `run_doorlopend.py` schrijft nu ook per dekade (`per_dekade(u, r, jaar)`, 36 rijen per regio en jaar, mln m3: extern, aanvoer_gw, doorspoeling, totaal_van_buiten, beregening, peilaanvulling, afvoer_regio) naar doorlopend/dek_<regio>.pkl. De jaarcijfers zijn ongewijzigd; de som van de dekaden is gelijk aan de jaarwaarde (verschil circa 1e-14).
- `bouw_werkmap_doorlopend.py` bouwt de werkmap. Nieuw: blad Grafieken met vier grafieken (inlaat extern open water per dekade; totaal water van buiten per dekade; water van buiten per jaar, jaar en zomerhalfjaar; water van buiten per regio). Keuzecellen: B2 regio (lijst), B3 en B4 twee jaren (standaard 2018 en 1976). De tabellen onder de grafieken rekenen met AVERAGEIFS, MAXIFS en SUMIFS op blad Dekade_data (40068 rijen) en met INDEX/MATCH op de jaar x regio-bladen (nieuw: Van_buiten_zomer, Extern, Extern_zomer).
- Controle: Deelregio17 gemiddelde inlaat in dekade 20 en maximum komen overeen met pandas; 2018 water van buiten 62,3 en gemiddeld 31,3 mln m3; recalc 0 fouten (1121 formules).
- Let op: bij de grafieken is de inlaat (extern) van het peilbeheerde bakje bedoeld; peilaanvulling land staat apart in de Samenvatting en in de jaar x regio-bladen.
