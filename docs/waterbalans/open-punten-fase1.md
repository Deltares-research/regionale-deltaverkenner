# Geparkeerde punten na de afsluitende workshop fase 1 (18 december 2026)

Klant en eindgebruiker waren positief over de voortgang. Onderstaande punten zijn geparkeerd voor volgend jaar (fase 2). Geen van deze punten verandert de uitkomsten van de scenario-runs in v1.2.

## Peilbeheer en LHM
1. Negatieve waarden in LHM `vraag_peilbeheer`: opgelost voor de rapportage met de netto reeks (`peilbeheer_netto_per_dekade`, kolom in Excel-uitvoer, zie `peilbeheer-netto-lhm.md`). Open: wat LHM precies als overschot telt (alleen watervlak, ook land, welk deel). Vraag voor Deltares. Verrekening van het volledige landoverschot geeft jaartotalen ver van LHM (D17 -272 tegen +100 mln m3).
2. Najaar: het model heeft in oktober een hogere peilvraag dan LHM (15 van 21 regio's; som 193 tegen 60 mln m3). Het streefpeil is het hele jaar vast, er is geen zomer- en winterpeil. Test voor later: seizoensafhankelijk streefpeil (lager vanaf 1 oktober). Zie `najaar-peilbeheer-model-versus-lhm.md`.
3. LHM-meteo 2018 (neerslag en verdamping per deelregio) naast onze invoer leggen.
4. Het peilbeheerde bakje heeft geen voorraad: overschot in een dekade kan niet een volgende dekade dekken. Of dat in LHM wel kan is niet bekend.

## Model en invoer
5. Eén droog jaar (2018) in de afregeling; ETa na afregeling +6 tot +27% niet gevalideerd tegen LHM.
6. Kwel, wegzijging en open-waterparameters (verdampingsfactor, diepte niet-peilbeheerd, s0) zijn placeholders of afgeleid; herkomst en definitie bij de klant navragen.
7. 475 dagen in de Cauchy-uitwisseling: is dat weerstand c of responstijd tau?
8. Lineair gedrag van het scenario 'beheerd naar onbeheerd' (50% is de helft van het verschil met 100%) volgt uit het ontwerp: geen beperking van beregening door beschikbaar oppervlaktewater, geen terugkoppeling open water naar land. Een gekoppeld model is nodig voor niet-lineaire effecten.

## Zout
9. De zoutrun is een voorbeeld met illustratieve aannames (zie `zoutrun-voorbeeld.md`); er is geen kalibratie of validatie van chloride gedaan.
10. Hoe spoelwater in de waterbalans hoort te tellen (nu als water van buiten, niet uit het open water) en of het open water zout moet bijhouden.
