# Vertraagde uitwisseling open water -> zone 2 (Cauchy), 11 december 2026

## Ontwerp
- Client: Cauchy-uitwisseling (randvoorwaarde van het derde type) met een vertraging van circa 475 dagen tussen het open-waterbakje en de S2-laag; bergingscoefficient (porositeit) van laag 2 geschat op 0,1.
- Formulering: flux = (peil open water - grondwaterstand) / c, c = weerstand in dagen. Responstijd tau = mu x c = 0,1 x 475 = 47,5 dagen. Per dekade (dt dagen) vult het peilbeheer het deel 1 - exp(-dt / tau) (circa 19%) van het verschil met het streefpeil aan, in plaats van alles (oude gedrag).
- Alleen de richting open water -> zone 2 is vertraagd. Het teveel boven smax2 gaat nog direct als overstort weg; de richting zone 2 -> open water (drainage) is niet apart gemodelleerd.
- mu en c zijn niet los te onderscheiden: alleen het product telt.

## Code
- `bodemprofielen._PeilbeheerMixin.zet_peil_vertraging(weerstand_dagen, bergingscoefficient, dagen_per_dekade)`; `_peil_aanvulling` gebruikt de factor per dekade. Zonder aanroep (c = 0) is het gedrag ongewijzigd.
- `regiomodel.draai_regio(..., peil_weerstand_dagen=None, bergingscoefficient=None)`: uit blad Algemeen (`peil_weerstand_dagen`, standaard 0; `bergingscoefficient_zone2`, standaard 0,1) of als argument.
- Voor de invoerwerkmap (Willem past aan in Excel), twee rijen in blad Algemeen:
  - `peil_weerstand_dagen` | 0 | dagen | Weerstand c van de uitwisseling tussen open water en zone 2 (Cauchy). 0 = geen vertraging (zone 2 wordt elke dekade volledig tot het streefpeil aangevuld). Responstijd = bergingscoefficient_zone2 x c.
  - `bergingscoefficient_zone2` | 0,1 | - | Bergingscoefficient (drainbare porositeit) van zone 2; alleen van belang als peil_weerstand_dagen > 0.
- Referentietest van de milestone (c = 0) geeft dezelfde uitkomsten; balansen sluiten ook met vertraging.

## Resultaat Deelregio17, 2018 (bijlage cauchy_Deelregio17.xlsx)
- c = 475, mu = 0,1, streefpeil_fractie 1,0, cap_factor 1,0: peilbeheer zomer 125,9 mln m3 (LHM 129,4), RMSE per dekade 5,4 (oud: 7,1), beregening ongewijzigd 23,9 (LHM 12,95).
- cap_factor 2,3 (beregening 12,75) geeft met c = 475 en fractie 1,0 een peilbeheer van 220 (RMSE 9,2): de extra opstijging moet uit het open water worden aangevuld. Beide LHM-getallen zijn met deze parameters niet tegelijk te treffen.
- Als 475 dagen de responstijd is (c = 4750 bij mu = 0,1): bijna geen peilaanvulling (peilbeheer zomer 35 tot 68).

## Open
Betekenis van 475 dagen (c of tau), mu per bodemtype, richting zone 2 -> open water, c per regio, ETa-controle tegen LHM.

## Cauchy samen met de beregeningsafregeling (cap_factor 2,3; Deelregio17, 2018; 11 december 2026)
Beregening is 12,75 bij elke c en streefpeil (hangt alleen af van de capillaire factor). Peilbeheer zomer, LHM 129,4:
| instelling | peilbeheer zomer | RMSE per dekade | correlatie |
|---|---|---|---|
| geen vertraging, fractie 0,8 | 130,0 | 8,4 | 0,29 |
| geen vertraging, fractie 0,7 (beste verloop) | 71,5 | 5,8 | 0,75 |
| c = 475 (tau 47,5 d), fractie 0,875 (totaal-match) | 126,1 | 8,2 | 0,26 |
| c = 475, fractie 0,725 (beste verloop) | 56,6 | 7,05 | 0,64 |
| c = 1500 (tau 150 d), fractie 1,0 | 135,8 | 6,5 | 0,43 |
- De vertraging verbetert de combinatie met de hogere capillaire opstijging niet: het LHM-peilbeheer piekt eerder (juni, juli) dan het model, en een vertraagde aanvulling schuift de vraag later.
- Alleen (1 - fractie) x smax2 telt ook met vertraging (c = 475, smax2 x 2 met fractie 0,9 geeft exact dezelfde uitkomst als smax2 x 1 met fractie 0,8).
- Voor een goede peilbeheerfit met c = 475 hoort de oorspronkelijke capillaire opstijging (cap_factor 1,0), maar dan blijft de beregening 23,9.


## Cauchy voor alle deelregio's (cap_factor per regio vast uit de afregeling, 2018; 11 december 2026)
Opzet: per regio de capillaire factor uit `afregeling_per_deelregio_2018.xlsx` vastgehouden (beregening dus gelijk aan LHM), streefpeil_fractie opnieuw bepaald zodat het peilbeheer in de zomer gelijk is aan LHM, met c = 475 en c = 1500 dagen (mu = 0,1). Script: `claude/code/cauchy_alle_regios.py`.

Resultaat (20 regio's met peilbeheer, D13 uitgesloten omdat LHM daar 0 is; D19 heeft geen peilgebied):
| | zonder vertraging | c = 475 | c = 1500 |
|---|---|---|---|
| gemiddelde RMSE per dekade (mln m3) | 4,11 | 3,80 | 3,47 |
| gemiddelde correlatie per dekade | 0,28 | 0,11 | 0,16 |
| regio's met lagere RMSE dan zonder vertraging | - | 9 | 10 |
| regio's met hogere correlatie | - | 4 | 6 |
- Conclusie: de vertraging verbetert het tijdsverloop niet systematisch. De RMSE gaat in ongeveer de helft van de regio's omlaag, de correlatie gaat gemiddeld omlaag. Reden: het LHM-peilbeheer piekt eerder in het seizoen dan het model; vertraagde aanvulling schuift de vraag later.
- Wel een nuttig bijeffect: bij Deelregio5 (zonder vertraging aan de ondergrens 0,05 van de streefpeil_fractie, model te hoog) kan het LHM-totaal met vertraging wel getroffen worden (fractie 0,06 bij c = 475, 0,18 bij c = 1500), en de RMSE daalt van 9,0 naar 2,8 / 2,6. Ook D3, D4, D14 en D9 verbeteren duidelijk.
- Bij c = 1500 is de LHM-zomersom van Deelregio18 niet meer haalbaar (154,7 tegen 249,1 bij fractie 1,0); bij c = 475 wel (fractie 0,99).
- De benodigde streefpeil_fractie ligt met vertraging hoger (bijv. D17: 0,80 -> 0,88 / 0,99), tegen de kant van de bovengrens 1,0.
- Voorlopig blijft de afregeling zonder vertraging het werkpunt (afspraak met Willem).
