# Van Excel naar Python: SoilProfile / Boezem / Region-architectuur

Status: ontwerp vastgelegd (5 nov 2026), nog niet geïmplementeerd. Dit document beschrijft de architectuur voor een Python/pandas-opvolger van `wortelzone_waterbalans_model.xlsx` die moet kunnen opschalen naar veel meer profielen dan één Excel-werkmap praktisch kan dragen. Een eerste interface-schets staat in `soilprofile_boezem_architectuur_schets.py` (bij de gebruiker afgeleverd; code hoort in het bestand zelf, niet gedupliceerd in dit document — zelfde conventie als bij `water_zoutbalans_model.py`, zie `wortelzone-model-deelgebied-koppeling.md`).

## Aanleiding

Het Excel-model is per case (Case 1/Case 2) opgebouwd rond precies één bodemtype, één gewasmix en één boezem — recht uit elkaar volgend in dezelfde rekenketen (zone1 → zone2 → boezem). De volgende stap in de analyse vraagt om, per regio, apart rekenen aan **twee varianten per bodemtype** (met en zonder aanvullende irrigatie), en bij 5 bodemtypen per regio geeft dat 10 profielen die allemaal afwateren op dezelfde boezem(s). Dat is geen kwestie van nog een paar extra kolommen op 'Cases' — het vraagt om een apart werkblad per profiel, en de combinatorische groei (regio's × bodemtypen × irrigatiestatus) maakt dat op termijn niet meer behapbaar in Excel, zowel qua bladbeheer als qua flexibiliteit (bodemtypen/irrigatiestatus per regio moeten op termijn data-gedreven worden, niet een vaste vorm). Vandaar de stap naar Python.

## Eigendomshiërarchie

```
Region --(1:N)--> Boezem --(1:N)--> SoilProfile
```

Strikt genest, niets wordt gedeeld tussen takken: een `SoilProfile` hoort bij precies één `Boezem`, een `Boezem` hoort bij precies één `Region`. Eén regio kan dus meerdere boezems hebben, elk met zijn eigen subset profielen — dit is nadrukkelijk niet symmetrisch aan "meerdere regio's delen één boezem" (die mogelijkheid is expliciet uitgesloten).

## De cruciale vereenvoudiging: eenrichtings-afhankelijkheid

Een `SoilProfile` rekent volledig zelfstandig door, decade voor decade, zonder enige terugkoppeling van de boezem — exact dezelfde aanname die het Excel-model al expliciet maakte ("boezempeil-terugkoppeling naar kwel/wegzijging" staat daar bewust als bewust-buiten-scope genoteerd). Dat betekent dat er geen gezamenlijke/impliciete solver nodig is over meerdere profielen: alle profielen kunnen **eerst**, onafhankelijk van elkaar, volledig doorgerekend worden (fase 1 — in principe parallelliseerbaar of zelfs vectoriseerbaar als het aantal profielen ooit nationaal-schaal groot wordt), en pas **daarna** aggregeert elke `Boezem` de resultaten van zijn eigen profielen (fase 2). Geen circulariteit, geen iteratie.

## Wat op welk niveau hoort — de discussie en de uitkomst

Dit was het kernpunt van de ontwerpdiscussie: niet elke eigenschap die "bij een bodemtype" lijkt te horen, hoort ook op hetzelfde niveau.

- **Precipitation en EPot (meteo): op `Region`.** Gedeeld door alle boezems en profielen binnen die regio — zelfde aanname als het huidige Excel-model (één LHM-deelgebied levert één neerslag/verdampingsreeks).
- **Kwel/wegzijging: op `SoilProfile`, niet op `Region`.** Expliciete correctie tijdens de discussie op mijn aanvankelijke aanname (regionaal, zoals meteo). Fysisch ook logischer: kwel/wegzijging hangt af van lokale diepte-tot-grondwater en bodemdoorlatendheid, die per bodemtype kan verschillen binnen één regio — en het Excel-model had hier al een precedent voor, doordat de kwel/wegzijging-scenariokeuze sinds 22 okt 2026 al onafhankelijk instelbaar is van de meteo-scenariokeuze (zie `wortelzone-model-deelgebied-koppeling.md`, "Meteo- en kwel/wegzijging-scenario los instelbaar"). Dit zet die bestaande onafhankelijkheid gewoon één stap verder door.
- **Gewasmix: op `SoilProfile`.** Expliciet bevestigd dat het irrigatie- en het niet-irrigatie-profiel van hetzelfde bodemtype een verschillende gewasmix hebben (irrigatie-profiel = bewaterde gewassen, niet-irrigatie-profiel = regenafhankelijke/natuurlijke bedekking) — dus gewasmix kan niet op bodemtype-niveau blijven, laat staan op regio-niveau.
- **Bodemparameters (Smax1, Smax2, kritische fractie, max. capillaire opstijging): uit `ParameterLibrary`, opgezocht per bodemtype.** Generaliseert de bestaande BOFEK-opzoektabel (zie `reclassificatie-bofek-bodemtypen.md`) en de Gewasfactoren-tabel.
- **Chloride beregeningswater: nieuw, op `SoilProfile`, alléén relevant als `irrigation=True`.** Bewuste afwijking van het Excel-model, waar interventiewater expliciet **geen** eigen concentratie kreeg ("Zoutbalans-scope" in `wortelzone-model-deelgebied-koppeling.md` — daar als klein, bewust geaccepteerd scope-gat genoteerd). Nu irrigatie een eerste-klas as is in plaats van een incidentele interventie, is dat gat minder te verdedigen, en is besloten het wél mee te nemen.

Twee gevolgen van die laatste keuze die het de moeite waard maken dit niet als "zomaar een extra parameter" te behandelen:
1. Er komt een nieuwe vrachtterm in zone 1's zoutmassabalans (`vracht_irrigatie = interventie × c_beregeningswater`), analoog aan hoe doorspoeling al een eigen vrachtterm heeft.
2. De balans-sluit-check van een geïrrigeerd profiel moet deze term ook op de IN-kant meenemen — zonder die aanpassing zou elk geïrrigeerd profiel een correcte berekening ten onrechte als "balans sluit niet" rapporteren, puur omdat de check zelf niet is meegegroeid met de fysica. Dit is precies het patroon dat in dit project al meermalen is opgetreden (de Cases-rij-reorganisatie, de dekade-0-wijziging) — een rekenregel verandert, en een losstaande check die níet meeverandert, faalt stil of onterecht.

## Het contract tussen SoilProfile en Boezem

Een `SoilProfile` geeft, ongeacht wat er intern gebeurt (irrigatie-chloride, doorspoeling, wat dan ook), precies twee dingen door aan zijn `Boezem`: een waterflux en een zoutvracht, per dekade. `Boezem` heeft geen enkele andere kennis van een profiel nodig.

Ontwerpkeuze: deze twee reeksen zijn **absoluut** (volume in m³, massa in mg — berekend met het profiel se eigen oppervlak), niet intensief (mm, mg/m²). Daardoor kan `Boezem` ze bij aggregatie gewoon **optellen**, zonder een gewogen-gemiddelde-formule nodig te hebben — en rekent pas daarna, met zijn eigen totale oppervlak (de som van de oppervlakken van zijn eigen profielen, niet van de hele regio, want een regio kan meerdere boezems hebben), terug naar mm/concentratie voor zijn eigen waterbalans/zoutbalans. Dat is dezelfde eenheden-conventie die Smax_boezem in het Excel-model al had ("mm over het hele deelgebied"), nu alleen toegepast op het kleinere, exacte oppervlak van deze ene boezem i.p.v. de hele regio.

Let op het onderscheid tussen twee dingen die allebei "een fractie" zijn maar niets met elkaar te maken hebben: de gewasmix-fracties beschrijven de landgebruiksamenstelling *binnen* één profiel (sommeren tot 100%, gebruikt voor de Kc-weging); het profiel-oppervlak (`area_m2`, sinds 18 nov 2026 in m²) beschrijft hoe groot dit profiel is *relatief tot de andere profielen op dezelfde boezem*, gebruikt uitsluitend bij de aggregatiestap hierboven.

## Data-gedreven profielvorm

In plaats van een vaste "5 bodemtypen × 2 irrigatiestatussen"-lus wordt de volledige profielset opgebouwd uit één platte tabel — één rij per profiel (`region_id`, `boezem_id`, `soil_type`, `irrigation`, `area_m2`, `gewasmix`, `kwel_wegzijging`-bron, chlorideparameters, …). `Region`- en `Boezem`-objecten ontstaan door deze tabel te groeperen (zie `build_from_profile_table()` in de schets). Het aantal bodemtypen of irrigatiestatussen per regio is daardoor nergens in de code vastgelegd — alleen in de tabel. Op dit moment is 5×2 toevallig de werkelijke vorm, maar de architectuur legt dat nergens vast.

## Verhouding tot het bestaande Python-prototype

`water_zoutbalans_model.py` (zie `wortelzone-model-deelgebied-koppeling.md`, sectie "Python/pandas-versie") is een logisch startpunt voor de kernlus binnen `SoilProfile.run()`, maar is zelf gebouwd vóór zone 2, de boezem en de afgemaakte zoutbalans — en heeft dus geen boezem-aggregatie-concept. Het is bruikbaar als referentie voor de dekade-voor-dekade-formules van zone 1, niet als iets om direct in te wrappen.

## Twee concrete profielklassen: OnbeheerdProfiel / BeheerdProfiel (7 nov 2026)

Als eerste, direct bruikbare implementatiestap (vóór de volledige data-gedreven
profieltabel/`ParameterSpec`-aanpak hierboven) zijn twee concrete klassen
gebouwd: `OnbeheerdProfiel` (de natuurlijke cyclus, geen ingrepen) en
`BeheerdProfiel` (beregening tot veldcapaciteit + doorspoeling tot onder de
kritische grens). Bestand: `bodemprofielen.py` (bij de gebruiker afgeleverd;
code hoort in het bestand zelf, niet gedupliceerd hier).

**Template-method-ontwerp:** gedeelde mechanica staat één keer in
`BodemProfielBase`; de twee concrete klassen verschillen alleen in twee
kleine hook-methoden (`_beregening()`, `_doorspoeling()`, plus de bijbehorende
concentratie-hooks) — `OnbeheerdProfiel` erft simpelweg de default (0.0) van
elke hook, `BeheerdProfiel` overschrijft ze met de daadwerkelijke
top-up-tot-veldcapaciteit- resp. mix-tot-drempel-logica.

**Twee bodemreservoirs, niet één (gecorrigeerd na gebruikersfeedback):** een
eerste versie van dit bestand gebruikte ten onrechte maar één bodemreservoir.
Op de correctie "het moet een tweelagen model (twee bodemreservoirs) zijn" is
het herbouwd naar exact de twee-zones-structuur die het Excel-model ook
gebruikt (zie `wortelzone-model-deelgebied-koppeling.md`, secties "Twee zones
+ boezem" en "Zoutbalans afgemaakt: zone 2 + boezem"):

- **Zone 1 (wortelzone)**: ontvangt neerslag en (bij `BeheerdProfiel`)
  beregening, levert gewasverdamping, percoleert naar zone 2 zodra Smax1
  wordt overschreden.
- **Zone 2 (grondwater)**: ontvangt zone 1's percolatie én kwel/wegzijging
  (die hier binnenkomt, niet bij zone 1 — zelfde ontwerpkeuze als hierboven
  al vastgelegd voor de volledige architectuur), levert capillaire
  opstijging terug naar zone 1 bij een tekort daar, stort over zodra Smax2
  wordt overschreden.

**Circulariteit vermeden via dezelfde truc als het Excel-model ("Optie B"):**
percolatie en capillaire opstijging zouden in principe over en weer van
elkaars (nog te berekenen) eindstand afhangen binnen dezelfde dekade. Dit is
opgelost door de capillaire-opstijgingslimiet te begrenzen door zone 2 se
voorraad aan het BEGIN van de dekade (= de eindstand van de vórige dekade,
dus al bekend) in plaats van de nog te berekenen eindstand van deze dekade
zelf — een gewone downstream-boekhoudkundige afhankelijkheid, geen
wederzijdse. Daardoor blijft elke dekade in één pass oplosbaar, zonder
solver/iteratie, exact zoals bij het Excel-model.

**Chloride bij capillaire opstijging gebruikt zone 2's eigen concentratie,**
niet de "chloride kwelwater"-parameter rechtstreeks — dezelfde correctie die
het Excel-model kreeg bij het afmaken van de zoutbalans (kolom AD = Q × BF,
niet Q × kwelwater-parameter): opstijgend water komt fysiek uit het
grondwater zelf omhoog, niet rechtstreeks uit de kwelbron. De
"chloride_kwelwater"-parameter voedt dus uitsluitend zone 2's eigen
kwel-instroom.

**Wat het profiel als geheel verlaat (richting Boezem) is NIET alleen zone
2's overstort.** Net als in het Excel-model slaat de spoeling-geïnduceerde
extra overstort uit zone 1 (wanneer beregening + doorspoeling de wortelzone
tijdelijk boven Smax1 duwen) zone 2 bewust over en verlaat het profiel
rechtstreeks ("bypass") — anders zou deze stroom via zone 2 gebufferd worden,
wat niet overeenkomt met hoe het Excel-model dit modelleert. `water_afgevoerd_mm`
is dus zone 2's overstort plus deze bypass-overstort uit zone 1.

**Balans-sluit-check per zone, niet één gecombineerde** — zelfde ontwerpkeuze
als de drie aparte checks in het Excel-model: `balans_sluit_zone1()` en
`balans_sluit_zone2()` zijn onafhankelijk opvraagbaar, `balans_sluit()` geeft
`True` alleen als beide kloppen, zodat een eventuele fout toewijsbaar blijft
aan één specifiek reservoir.

**Interface ongewijzigd t.o.v. het eerdere, kleinere ontwerp:** `ProfielUitvoer`
blijft drie velden (`water_afgevoerd_mm`, `water_aangevoerd_mm`,
`zout_afgevoerd`), nu gevoed vanuit de twee-reservoirs-logica in plaats van
één reservoir. `.results` (het volledige interne DataFrame, inclusief beide
zones se tussenstappen) blijft bevraagbaar, zoals gevraagd.

**Nieuwe constructieparameter:** `max_capillaire_opstijging` (mm per dekade,
de bovengrens vóórdat de zone-2-beschikbaarheidsbegrenzing wordt toegepast) —
analoog aan de "Maximale capillaire opstijging (mm/dag)"-parameter in het
Excel-model, hier al als mm/dekade verwacht (de aanroeper rekent dit zelf om
vanuit een dagwaarde, net zoals `kc_vector` al vooraf uit de gewasmix wordt
opgezocht).

**Getest (7 nov 2026):** synthetische 36-dekaden-reeksen met wisselend
kwel/wegzijging-teken, voor beide klassen: beide zone-balansen sluiten in elk
getest scenario (inclusief een expliciete capmax=0-vs-capmax=5-vergelijking
die bevestigt dat een hogere capillaire-opstijgingslimiet zone 2's overstort
meetbaar verlaagt), `water_aangevoerd_mm` is overal 0 voor `OnbeheerdProfiel`,
en bij `BeheerdProfiel` blijft de zone-1-concentratie onder de ingestelde
drempel zodra het spoelwater zelf frisser is dan die drempel (en overschrijdt
hem bewust, met behoud van massabalans, als `doorspoeling_cap` dat niet
toelaat — zelfde "degenereert gracieus"-ontwerp als het Excel-model).

**Nog open, ongewijzigd t.o.v. eerder:** of `chloride_beregeningswater`
een vaste externe waarde is of dynamisch uit de boezem moet komen (zie de
sectie over de boezem→profiel-stroom hierboven) — nu nog een statische
constructieparameter.

## Area_ha en gescheiden kwel/wegzijging (10 nov 2026)

Na het eerste keer doorlopen van de twee-reservoirs-versie kwamen twee
correcties/aanvullingen van de gebruiker, beide direct in `bodemprofielen.py`
doorgevoerd:

**1. Elk profiel krijgt nu zijn eigen oppervlak (toen `area_ha`, sinds 18 nov 2026 `area_m2`).** Reden van de gebruiker:
dit maakt het mogelijk om mm om te rekenen naar m³/dekade. Dit is dezelfde
`area_ha`-eigenschap die al op `ProfileSpec` stond in de volledige
architectuurschets (`soilprofile_boezem_architectuur_schets.py`) — met deze
aanvulling trekken de twee concrete profielklassen die eigenschap naar
zichzelf toe, in plaats van de mm→m³-omrekening pas bij de nog te bouwen
Boezem-aggregatiestap te laten gebeuren. Nieuwe methode:
`uitvoer_absoluut()` geeft dezelfde drie grootheden als `uitvoer()`, maar nu
in m³ water / mg zout (totaal voor dít profiel) i.p.v. mm/mg per m². Nieuwe
dataclass: `ProfielUitvoerAbsoluut`. Dit is exact het contract dat de
architectuurschets al tussen SoilProfile en Boezem afsprak ("deze twee
reeksen zijn absoluut... zodat Boezem ze bij aggregatie gewoon kan
optellen") — nu al op het profiel zelf beschikbaar.

**2. Kwel en wegzijging zijn opgesplitst in twee gescheiden reeksen**
(`kwel` >= 0, `wegzijging` <= 0 — laatste al negatief, zelfde conventie als
de LHM-bronkolom "Wegzijging_som_mmdecade"), i.p.v. één genet `kwel_wegzijging`-
saldo. Reden van de gebruiker: de klant wil deze twee stromen specifiek
gescheiden houden, en dat is ook van belang voor de zoutbalans — en dat
klopt: de oude, genette aanpak kiest per dekade op basis van het NETTO teken
welke concentratie geldt, en gaat daardoor fout zodra kwel en wegzijging in
dezelfde dekade allebei een reële, afzonderlijke grootte hebben. Bijvoorbeeld
kwel=5 mm/wegzijging=-5 mm (netto 0 mm water): er komt dan wél degelijk 5 mm
zout kwelwater binnen (tegen `chloride_kwelwater`) ÉN verlaat onafhankelijk
5 mm water tegen zone 2's eigen concentratie — die twee zoutvrachten vallen
NIET tegen elkaar weg, ook al is het netto watervolume 0. De oude code zou dit
scenario, puur op basis van het nettoteken (hier 0, dus als "kwel" behandeld
of als "wegzijging", afhankelijk van hoe de 0 wordt geïnterpreteerd), ten
onrechte als één enkele vrachtstroom hebben berekend i.p.v. twee.

Dit is bevestigd met een expliciete sanity-check (zie de zelftest): twee
scenario's met identieke NETTO kwel/wegzijging (allebei 0 over het hele jaar)
— één met kwel=2/wegzijging=-2 elke dekade (bruto allebei actief), één met
kwel=0/wegzijging=0 (bruto ook niks) — geven een duidelijk verschillende
eindconcentratie in zone 2 (147,7 vs. 111,5 mg/l in de test), precies zoals
verwacht nu de twee stromen apart hun eigen vracht krijgen.

**Geverifieerd (10 nov 2026):** beide klassen opnieuw getest met synthetische
data; beide zone-balansen sluiten in alle scenario's (inclusief het
kwel+wegzijging-gelijktijdig-actief-scenario); `uitvoer_absoluut()` geeft
handmatig nagerekende waarden exact terug (mm × area_m²/1000 voor volume,
mg/m² × area_m² voor massa); de kwel/wegzijging-scheiding-sanity-check
bevestigt het verwachte verschil tussen de twee scenario's.

## Excel als invoer + bugfix ETa-begrenzing (10 nov 2026)

Volgende stap, door de gebruiker zelf als vraag ingebracht ("is dat een
redelijke next step, of is dat een te grote stap"): Excel gebruiken als
invoer voor een vergelijking van `OnbeheerdProfiel` vs. `BeheerdProfiel`,
met de vier tijdreeksen (kwel, wegzijging, neerslag, potverdamping) én de
profielparameters uit Excel. Antwoord: het einddoel is prima haalbaar, maar
als losse stap groter dan de voorgaande (vlakke testdata → Excel inlezen +
twee profielen + parameters, alles tegelijk) — aangepakt als twee keuzes
vooraf (via `AskUserQuestion`, beide keren de aanbevolen optie gekozen):

1. **Een nieuw, klein, zelfstandig invoerbestand** (`scenario_invoer_template.xlsx`)
   i.p.v. rechtstreeks uit het grote, bestaande `wortelzone_waterbalans_model.xlsx`
   lezen — dat laatste zou de Python-code meteen laten afhangen van Excel-
   interne structuur (named ranges, LHM-lookups, Cases-kolomindeling), een
   grotere stap die bewust is uitgesteld.
2. **`area_ha` als plaatshouderwaarde** (100 ha voor beide profielen) — de
   bestaande Excel-modellen kennen geen `area_ha`-concept (Smax_boezem staat
   daar als mm over het hele deelgebied, niet als hectare), dus er was geen
   "echte" waarde om over te nemen.

### `scenario_invoer_template.xlsx` — structuur

Vier bladen, opgebouwd met de xlsx-skill (professioneel lettertype, blauwe
invoercellen, gele vulling + celcommentaar op elke placeholder-waarde, een
"Lees mij"-legenda):

- **Lees mij** — legenda en uitleg per blad (sinds 12 nov 2026 ook een
  alinea over eenheden, zie de sectie "Eenheden-conventie" hieronder).
- **Tijdreeksen** — (vervangen op 12 nov 2026 door vier scenarioblaadjes, zie
  de sectie "Tijdreeks-scenario's" hieronder; oorspronkelijk één blad met
  `neerslag_mm`, `potverdamping_mm`, `kwel_mm`, `wegzijging_mm`, 36 rijen,
  gedeeld door beide profielen).
- **Kc_vector** — `dekade`, `Kc_Onbeheerd`, `Kc_Beheerd`: PER PROFIEL een
  eigen reeks, omdat een beheerd/geïrrigeerd profiel meestal een andere
  gewasmix heeft dan een onbeheerd profiel (zelfde eerder vastgelegde
  architectuurkeuze: gewasmix is profiel-eigen, niet regio- of
  bodemtype-eigen).
- **Parameters** — alle overige constructieparameters, als rijen (met
  betekenis + eenheid) x twee kolommen (Onbeheerd/Beheerd); de vier
  Beheerd-only parameters (kritische_chloride_drempel,
  chloride_beregeningswater, chloride_spoelwater, doorspoeling_cap) staan
  voor Onbeheerd expliciet op "n.v.t." i.p.v. leeg of een geraden waarde.

Alle getallen zijn bewust eenvoudige, duidelijk-als-placeholder gelabelde
voorbeeldwaarden (ronde getallen, geen gefabriceerde precisie) — geen
nagemaakte LHM-data. `scenario_vanuit_excel.py` (los script, cel-gebaseerd
voor Spyder, zelfde conventie als `walkthrough_bodemprofielen.py`) leest de
drie databladen in met `pandas.read_excel` (`header=0, skiprows=[1]` om de
PLACEHOLDER-notitierij over te slaan, `nrows=36` om vóór de Jaartotaal-rij
te stoppen), bouwt beide profielklassen, draait ze, en vergelijkt de
jaartotalen (incl. `uitvoer_absoluut()`) en een paar kerncurves in een plot.
Het script is afhankelijk van de exacte kolomnamen in het Excel-bestand: een
oud script met het nieuwe Excel-bestand (of omgekeerd) geeft een `KeyError`.

### Bugfix: ETa niet begrensd tot beschikbaar water

Het testen met deze (realistischere, pieken-en-dalen) Excel-placeholderdata
— in plaats van de voorheen gebruikte vlakke synthetische reeksen — ving
meteen een echte bug: `balans_sluit_zone1()` gaf `False` voor het
Onbeheerd-profiel. Oorzaak: zodra zone 1 een paar dekaden achter elkaar
volledig uitdroogt (hoge potentiële verdamping t.o.v. een kleine
wortelzone — precies het soort scenario dat vlakke testdata nooit raakt),
telde de code de volle, ongemaskeerde ETa-vraag mee in de balans-check,
ook als er niet zoveel water was om daadwerkelijk te verdampen. Een stille
lek in de WATERbalans (niet alleen, zoals eerder bij het Excel-model
gevonden, in de zoutbalans via de concentratie-vangrail).

Fix: `eta = min(eta_gevraagd, voorraad1_voor_ks)` — ETa wordt begrensd tot
wat beschikbaar is — met het verschil apart bijgehouden in een nieuwe
kolom `tekort_vocht` (puur informatief, net als de kolommen ETa/Tekort in
het Excel-model). `voorraad1_na_verdamping` was numeriek al correct (de
oude `max(0.0, voorraad1_voor_ks - eta_gevraagd)`-formule gaf toevallig
dezelfde uitkomst) — alleen wat er in de balans-check werd *meegeteld* als
"verdampt water" klopte niet.

**Geverifieerd (10 nov 2026):** een nieuwe, permanente regressietest in de
zelftest (`test_bodemprofielen.py`) reproduceert dit scenario met opzet
(kleine `smax1`, hoge potentiële verdamping) en checkt expliciet dat
`balans_sluit_zone1()` `True` blijft geven zolang zone 1 meerdere dekaden
op 0 mm blijft hangen; de volledige scenario-vanuit-Excel-run (beide
profielen) sluit nu op alle balansen; alle eerdere synthetische tests
blijven ook slagen (deze bug trof toevallig geen van de eerder gebruikte
testscenario's, omdat die nooit tot volledige uitdroging leidden).

## Eenheden-conventie: mm per dekade (12 nov 2026)

Op de vraag van de gebruiker of de waarden in het blad "Tijdreeksen" mm per
dekade zijn: ja, maar dat stond nergens expliciet in het bestand (alleen
`_mm` in de kolomkoppen). Besluit: de tijdbasis hoort in het bestand zelf te
staan, niet alleen in de documentatie. Vastgelegde conventie voor
`bodemprofielen.py` en het invoerbestand:

- **Tijdreeksen (neerslag, potentiële verdamping, kwel, wegzijging)** zijn
  totalen in **mm per dekade**, niet mm/dag. In `scenario_invoer_template.xlsx`
  staat de eenheid in de notitierij en de Lees mij-uitleg van de bladen
  Neerslag/Potverdamping/Kwel/Wegzijging (de kolomkoppen zijn sinds de
  scenario-herstructurering scenarionamen; eerder op 12 nov 2026 waren het
  nog `neerslag_mm_dekade` e.d.).
  Dagwaarden moeten per dekade **opgeteld** worden (niet gemiddeld). De
  jaartotaal-rij telt 36 dekaden op tot mm/jaar. Dit sluit aan op de
  LHM-bronkolom `Wegzijging_som_mmdecade` van het bestaande Excel-model.
- **Voorraden** (`smax1`, `s0_1`, `smax2`, `s0_2`) zijn mm op een moment
  (geen flux), dus eenheid "mm".
- **Fluxlimieten** (`max_capillaire_opstijging`, `doorspoeling_cap`) zijn
  mm per dekade; in het Parameters-blad staat daarom "mm/dekade".
- **Kc** is dimensieloos; **concentraties** in mg/l; **`area_m2`** in
  vierkante meter (sinds 18 nov 2026; eerder hectare). `uitvoer_absoluut()` rekent mm om met `area_m2/1000` naar m³ per
  dekade (water) en mg/m² × `area_m2` naar mg per dekade (zout).
- De Python-code zelf rekent eenheidsloos in mm-per-dekade; de conventie
  wordt dus alleen bewaakt door de documentatie in het invoerbestand, niet
  door een eenhedencontrole in `bodemprofielen.py` of in het inleesscript.

Geverifieerd (12 nov 2026): `recalc.py` 0 fouten; `scenario_vanuit_excel.py`
draait met de hernoemde kolommen en beide profielen sluiten op zone 1 en
zone 2. De eerdere scenario-uitvoer (jaartotalen) is ongewijzigd, want alleen
labels zijn aangepast, geen waarden.

## Tijdreeks-scenario's: één blad per categorie (12 nov 2026)

De gebruiker wil met verschillende scenario's voor de tijdreeksen gaan
werken: een aparte sheet per tijdseriecategorie, met meerdere kolommen =
meerdere scenario's, en scenario's die een naam hebben waarop geselecteerd
kan worden. Dit vervangt het ene blad "Tijdreeksen" van
`scenario_invoer_template.xlsx`.

**Excel-structuur:** vier bladen — `Neerslag`, `Potverdamping`, `Kwel`,
`Wegzijging`. Elk blad: kolom A = `dekade` (1–36), daarna één kolom per
scenario; de **kolomkop is de scenarionaam** (hoofdlettergevoelig, uniek
binnen één blad). Rij 2 is een PLACEHOLDER-notitierij (overgeslagen bij het
inlezen), rij 39 een "Jaartotaal (mm/jaar)"-rij met `=SUM(...)`.
Scenarionamen mogen per blad verschillen (er is geen vast stel namen dat in
alle vier de bladen moet voorkomen). Eenheden blijven mm per dekade (zie de
eenheden-conventie hierboven); kwel >= 0, wegzijging <= 0.

**Placeholder-scenario's** (afgeleid van één eenvoudige seizoenscurve met een
factor, bewust herkenbaar niet-echt): Neerslag `Normaal`/`Droog` (×0,7)/`Nat`
(×1,3); Potverdamping `Normaal`/`Warm` (×1,25); Kwel `Basis`/`Hoog` (×2);
Wegzijging `Basis`/`Hoog` (×1,5).

**Keuze van het scenario: in het Python-script, niet in Excel** (via
`AskUserQuestion`, keuze van de gebruiker; een aanbevolen alternatief was een
selectieblad met dropdown in Excel). In Cel 2 van `scenario_vanuit_excel.py`
staan variabelen met de scenarionaam (zie de alinea over meteo per regio en
kwel/wegzijging per profiel hieronder). Hulpfuncties
`beschikbare_scenarios(blad)` en `lees_scenario(blad, scenario)` lezen de
kolom; een onbekende naam geeft een `KeyError` die de beschikbare namen
noemt. Het gekozen scenario komt in de plottitel (`SCENARIO_LABEL`).

**Meteo per regio, kwel/wegzijging per profiel (ontwerpbeslissing van de
gebruiker, 12 nov 2026):** neerslag en potentiële verdamping zijn meteo en
gelden voor alle profielen van een regio (één keuze). Kwel en wegzijging
**blijven bij het profiel horen**: er moet de mogelijkheid zijn om de
zandprofielen binnen een regio een andere kwel/wegzijgingssituatie te geven
dan de kleiprofielen. Dat bevestigt de eerdere architectuurkeuze (kwel/
wegzijging op `SoilProfile`, niet op `Region`) en vervangt een kortstondige
eerdere versie van het script waarin één scenariokeuze voor alle profielen
gold. In Cel 2 van `scenario_vanuit_excel.py` staan nu daarom twee gedeelde
variabelen (`SCEN_NEERSLAG`, `SCEN_POTVERDAMPING`) en vier per-profiel-
variabelen (`SCEN_KWEL_ONBEHEERD`, `SCEN_WEGZIJGING_ONBEHEERD`,
`SCEN_KWEL_BEHEERD`, `SCEN_WEGZIJGING_BEHEERD`), met de reeksen
`kwel_onbeheerd`, `wegzijging_onbeheerd`, `kwel_beheerd`,
`wegzijging_beheerd`. Ze staan nu op dezelfde waarde, omdat Onbeheerd en
Beheerd dezelfde fysieke locatie voorstellen. De Excel-structuur (vier
bladen met scenarionamen als kolomkop) hoefde hiervoor niet te veranderen:
een zand- en een kleiprofiel kiezen gewoon een andere scenarionaam uit
hetzelfde blad. Voor de toekomstige `Region`-klasse betekent dit: de regio
legt de meteo-scenariokeuze vast voor al haar profielen; elk profiel draagt
zijn eigen kwel/wegzijging-scenarionaam (bv. via een kolom in de
profieltabel).

**Geverifieerd (12 nov 2026):** `recalc.py` 0 fouten (9 formules); het
script draait voor verschillende scenariocombinaties, ook met voor de twee
profielen verschillende kwel/wegzijging-scenario's (bv. Onbeheerd kwel=Basis/
wegzijging=Hoog, Beheerd kwel=Hoog/wegzijging=Basis), en telkens sluiten de
zone-1- en zone-2-balans voor beide profielen; een niet-bestaande scenarionaam geeft de bedoelde
foutmelding. Alleen de structuur en het inlezen zijn gewijzigd; de rekenkern
`bodemprofielen.py` is niet aangepast.

## Aangeleverde eenheden van de klant en omrekening (13 nov 2026)

De klant levert de data aan in **verschillende eenheden per reeks** (komt uit
verschillende afdelingen van de klant; de gebruiker neemt dit nog met de klant
op): **neerslag en potentiële verdamping als gemiddelde mm/dag over de
dekade**, **kwel en wegzijging als som in mm/dekade**. De interne
rekenconventie blijft mm per dekade (zie "Eenheden-conventie" hierboven).

**Keuze: omrekenen in de code (inleesstap), niet handmatig in Excel.** Het
Excel-invoerbestand blijft daardoor precies zoals de klant het aanlevert (geen
handwerk, minder kans op fouten bij dekadelengtes). In Cel 2 van
`scenario_vanuit_excel.py` staan `EENHEID_NEERSLAG`, `EENHEID_POTVERDAMPING`
(nu `"mm/dag"`) en `EENHEID_KWEL`, `EENHEID_WEGZIJGING` (nu `"mm/dekade"`);
`lees_scenario(blad, scenario, eenheid)` vermenigvuldigt bij `"mm/dag"` met het
aantal dagen van elke dekade en geeft altijd mm/dekade terug; een onbekende
eenheid geeft een `ValueError`. Kwel/wegzijging worden niet omgerekend.

**Kalender:** `dagen_per_dekade()` — dekade 1 en 2 van elke maand tellen 10
dagen, dekade 3 de rest (8 t/m 11 dagen). Standaard een jaar zonder
schrikkeldag (365 dagen); `SCHRIKKELJAAR = True` geeft februari 29 dagen
(dekade 6 telt dan 9 dagen, 366 dagen). Dit is een aanname: de gebruiker heeft
nog niet gezegd voor welk kalenderjaar de data gelden. Bij een meerjarige
reeks of wisselende schrikkeljaren moet dit uitgebreid worden (nu één kalender
van 36 dekaden).

**Geverifieerd (13 nov 2026):** equivalentietest — dezelfde fysieke
placeholderdata als mm/dekade (referentie) en als mm/dag (gedeeld door de
dekadelengte) geven na omrekening hetzelfde resultaat (max. verschil
< 1e-14 mm), voor zowel 365 als 366 dagen; beide balansen sluiten.

**Eerste echte data in het invoerbestand (13 nov 2026):** de gebruiker heeft in
`scenario_invoer_template.xlsx` (Drive-map "Python") in de bladen Neerslag en
Potverdamping de placeholderkolommen vervangen door 21 deelregio-kolommen
(`Deelregio1` t/m `Deelregio21`) plus een kolom `Average`, beide in mm/dag
gemiddeld per dekade. Kwel, Wegzijging, Kc_vector en Parameters bevatten nog
placeholders. Gecontroleerd na inlezen via de Drive-koppeling: 36 dekaden, geen
lege of negatieve waarden; jaartotaal na omrekening neerslag 591-735 mm
(deelregio's) en potentiële verdamping 581-713 mm; `Average` is constant per
maand (bevestigd door de gebruiker op 13 nov 2026: een langjarig maandgemiddelde,
bedoeld voor het doorrekenen van normale situaties, geen gemiddelde van de 21
deelregio's; verdere definitie nu niet nodig). Het script met `SCEN_NEERSLAG` en
`SCEN_POTVERDAMPING` = `"Deelregio1"` draait; beide profielen sluiten op zone 1
en zone 2 (665 mm neerslag, 683 mm verdamping; Onbeheerd heeft dan 7 dekaden
met vochttekort). Het enige verschil tussen het script in Drive en de door
Claude aangeleverde versie zijn die twee scenarionamen.

**Landgebruikstypen met Kc in het invoerbestand (13 nov 2026):** de gebruiker
heeft in het blad `Kc_vector` de 17 landgebruikstypen met hun Kc per dekade
gezet (kolom B t/m R: Gras, Granen/wintertarwe, Mais, Aardappelen, Suikerbieten,
Zaaiuien, Bollenteelt, Natuurgrasland, Loofbos, Naaldbos, Open water, Verhard
oppervlak/kale grond, Moeras/veen, Heide / droge beplanting, Fruitkwekerijen,
Boomteelt/boomgaard, Glastuinbouw). Rij 2 bevat per type een omschrijving/LHM-
koppeling (blijft door `skiprows=[1]` overgeslagen), de legenda staat rechts in
kolom V t/m AI. Waarden: 36 dekaden, geen lege cellen, Kc tussen 0,30 en 1,30.
Dit is de Kc-tabel uit het bestaande Excel-model (bijgewerkt 26 okt 2026).
Gevolg: de eerdere kolommen `Kc_Onbeheerd`/`Kc_Beheerd` bestaan niet meer, dus
Cel 3 van `scenario_vanuit_excel.py` (`df_kc["Kc_Onbeheerd"]`) geeft nu een
`KeyError`. Volgende stap (door de gebruiker aangegeven): de gewasverdamping
opbouwen uit landgebruikstypen; per profiel moet dan een gewasmix (fractie per
type, som 100%) bepaald worden waaruit een gewogen Kc-vector volgt (zie de
architectuurkeuze dat gewasmix profiel-eigen is).

**Open / let op:**
- De placeholderwaarden in `scenario_invoer_template.xlsx` staan nog in
  mm/dekade, en de notitierijen en de rij "Jaartotaal (mm/jaar)" in de bladen
  Neerslag en Potverdamping gaan nog uit van mm/dekade; bij mm/dag-data is die
  jaartotaalrij (gewone SUM) onjuist. Aanpassen zodra de ingevulde versie van
  de gebruiker beschikbaar is (niet de gebruikersversie overschrijven).
- Het script heeft de eenheden als variabelen; of de eenheid beter in Excel
  zelf kan staan (bv. een Kalender-/eenhedenblad) is nog niet besloten.

**Werkwijze bij sync met Google Drive (13 nov 2026):** de gebruiker bewaart
Excel en scripts in een Google Drive-map (ook als lokale Drive-map op de
Mac). Via de Drive-koppeling kan Claude bestanden in die map **zoeken en
lezen**, en nieuwe bestanden aanmaken, maar het **gewijzigde bestand niet
over een bestaand Drive-bestand heen schrijven** (de koppeling kan alleen
metadata van een bestaand bestand wijzigen). Wijzigingen aan code of Excel
worden daarom in de chat aangeleverd en door de gebruiker in de Drive-map
geplaatst. De ingevulde Excel van de gebruiker is het hoofdbestand en wordt
alleen aangepast na het eerst inlezen van de actuele versie.

## Parallelle profielen per landgebruik x bodemtype x beheer (13 nov 2026)

**Ontwerpwijziging (gebruiker):** geen gewasmix per profiel meer, maar een
parallel profiel voor elke combinatie van **landgebruikstype, bodemtype en
beheervorm** (niet beheerd / beheerd). Het oppervlak (m²; toen ha) per profiel
beschrijft de gewassamenstelling van de regio. Reden: je kunt dan per gewas
beheer toekennen ("de bollen gaan we beheren, de natuur blijft onbeheerd") en
elk gewas ziet zijn eigen vochtverloop. De gewasmix-fracties en de gewogen
Kc-weging vervallen daarmee (zie de eerdere architectuurkeuze "gewasmix op
`SoilProfile`": een profiel heeft nu precies één gewas). Beoordeling door
Claude: fysisch beter (vochtstress Ks is niet-lineair, een gemiddelde Kc
middelt dat weg), past bij de profieltabel en bij de absolute uitvoer
(`area_m2`, `uitvoer_absoluut()` optellen); aantal profielen (voorbeeld: 163
per regio) is voor de rekentijd geen probleem, het werk zit in de invoer.

**Besluiten (13 nov 2026):**
- **Platte tabel is de database; de gebruikersinterface wordt er los omheen
  gebouwd** door de gebruiker. Kolommen: `scenario`, `regio`, `bodemtype`,
  `landgebruik`, `beheer`, `oppervlak_m2` (toen `oppervlak_ha`); één rij per profiel met oppervlak
  > 0. Meerdere landgebruiksscenario's via de kolom `scenario` (voorbeeld:
  `baseline` en `bollen_beheerd`).
- **Wortelzone:** `smax1 = beschikbaar vocht van de bodem (mm/m) x worteldiepte
  van het gewas (m)`. Bodemeigenschap en gewaseigenschap zijn dus gescheiden
  invoer; de beginvoorraad s0_1 wordt een fractie van smax1.
- **Gewasparameters:** worteldiepte en kritische chlorideconcentratie per
  landgebruikstype (naast de Kc per dekade).
- **Vier typen:** Open water, Verhard oppervlak/kale grond en Glastuinbouw
  worden **niet doorgerekend** (blijven wel in de tabel, kolom `rekenwijze` =
  `uitgesloten`); Moeras/veen rekent als gewoon bodemprofiel mee (gebruiker
  koos de aanbevolen optie).
- **Aanlevering stap 1:** als losse werkmap, zodat het hoofdbestand en de UI
  van de gebruiker niet overschreven worden.

**Stap 1 (geleverd): `invoer_datamodel_stap1.xlsx`**, bladen: `Lees mij`,
`Landgebruik` (tabel `tbl_landgebruik`, 322 rijen: 163 baseline + 159
`bollen_beheerd`, met dropdowns), `Bodem` (beschikbaar vocht, smax2, max.
capillaire opstijging), `Gewas` (rekenwijze, worteldiepte, kritische chloride),
`Beheer` (chloride beregenings-/spoelwater, doorspoeling_cap), `Algemeen`
(kritische fractie, beginfracties, beginconcentraties, kwel-/neerslag-
concentratie), `Wortelzone_berekend` (smax1-matrix, formules) en `Controle`.
Verificatie: tabel (baseline) komt exact overeen met de totalen per bodemtype en
beheer uit het oorspronkelijke blokken-blad (verschil 0); het
bollen-scenario behoudt het totale oppervlak (81.740 ha); `recalc.py` 0 fouten.
Aannames: oppervlak toen in ha (nu m², zie 18 nov 2026), regio `Deelregio1` voor alle rijen (komt overeen
met de meteokolommen), rijen met 0 ha niet opgenomen, waarden in Bodem en Gewas
(beschikbaar vocht, worteldiepte, kritische chloride) zijn placeholders; de
overige parameters zijn overgenomen uit het bestaande Parameters-blad (stand
13 nov 2026, zoutconcentraties op 0). Kc per dekade blijft in `Kc_vector` van
het hoofdbestand. Placeholdergevolg: smax1 kan groter worden dan smax2 (bv.
Veen x Loofbos = 450 mm tegen smax2 = 300 mm); daarvoor zijn echte waarden nodig.

**Stap 2 (opgeleverd 13 nov 2026): `regiomodel.py` + `scenario_regio.py`.**
`draai_regio(excel, landgebruik_scenario, regio, scen_neerslag, scen_potverdamping,
scen_kwel, scen_wegzijging, eenheden..., schrikkeljaar)` leest de tabellen
(Landgebruik, Bodem, Gewas, Beheer, Algemeen, Kc_vector, tijdreeksbladen), zet mm/dag
om naar mm/dekade, bouwt per rij met oppervlak > 0 en rekenwijze `bodemprofiel` een
`OnbeheerdProfiel` (beheer = "niet beheerd") of `BeheerdProfiel` ("beheerd"), met
smax1 = beschikbaar vocht (mm/m) x worteldiepte (m), s0_1 = fractie x smax1,
s0_2 = fractie x smax2 en de Kc-kolom met de naam van het landgebruik. Rijen met
rekenwijze `uitgesloten` worden overgeslagen en als oppervlak gerapporteerd.
Resultaat (`RegioUitvoer`): `profielen` (een rij per profiel: meta, jaartotalen in
m3/mg, balanscheck), `tijd_lang` (profiel x dekade, absolute eenheden),
`uitgesloten`, `profielobjecten` en `totaal_per_dekade(groeperen_op=[...])`.
Validatie: ongeldige invoer geeft een duidelijke fout (onbekende bodem/gewas/beheer,
dubbele rijen, oppervlak <= 0, kwel < 0, wegzijging > 0, ontbrekende Kc-kolom).
Test op de Excel van de gebruiker (Deelregio1, kwel/wegzijging "Basis"): baseline =
133 profielen, 65.345 ha gerekend, 16.395 ha uitgesloten (Open water 5.639,
Verhard 6.927, Glastuinbouw 3.828), alle balansen sluiten; bollen_beheerd = 129
profielen, balansen sluiten; een profiel via de module is identiek aan een
handmatig opgebouwde klasse (allclose); aggregatie = som van de profielen;
bollen beheren geeft +5,5 mln m3 ETa en +7,2 mln m3 aanvoer ten opzichte van baseline.
Nog open: kwel en wegzijging nu een scenario voor alle profielen (per bodemtype
toewijzen met controle op regionale totalen), wat "beheerd" voor natuur betekent,
regio-klasse en Boezem-aggregatie, en de oude Cel 3 van `scenario_vanuit_excel.py`
(Kc_Onbeheerd/Kc_Beheerd) is vervallen; het blad Parameters is niet meer nodig.

**Beginvoorraad zone 1 (13 nov 2026):** `s0_1_fractie` in blad Algemeen van 0,6 naar 1,0
(beginvoorraad zone 1 = smax1) voor zowel beheerde als niet-beheerde profielen, omdat een
beheerd profiel anders in dekade 1 de wortelzone aanvult (7,2 mln m3 "aanvoer" in januari
= startvulling, geen beregening). Effect (baseline, Deelregio1): aanvoer 84,5 -> 77,3 mln
m3/jaar, geen aanvoer meer in dekade 1; afvoer 56,3 -> 76,8 mln m3/jaar (extra startwater
verlaat het profiel); EAct ongewijzigd (525 mm). Zone 2 (`s0_2_fractie` 0,5) blijft ongewijzigd.
Er is geen codewijziging nodig; het zit in de invoertabel.

**Beregening gesplitst naar bron (18 nov 2026):** de beheervorm "beheerd" is vervangen door twee
vormen, `beregend_opp` (oppervlaktewater) en `beregend_gw` (grondwater), naast `niet beheerd`.
De rekenkern is ongewijzigd (zelfde BeheerdProfiel); alleen de bron van het aangevoerde water is
een label (`bron_aanvoer` = "opp"/"gw") en de aanvoer wordt apart gerapporteerd
(`aanvoer_opp_mm/_m3`, `aanvoer_gw_mm/_m3`; som = `water_aangevoerd`). Blad Beheer heeft een rij
per bron met eigen chloride beregenings-/spoelwater en doorspoeling_cap; Landgebruik en
Landgebruik_UI hebben de kolommen niet beheerd | beregend_opp | beregend_gw. De bestaande
beheerde oppervlakte is 50/50 gesplitst (placeholder). Verificatie: ETa, afvoer en totale aanvoer
zijn identiek aan de situatie voor de splitsing (342,8 / 56,3 / 84,5 mln m3, baseline), opp + gw =
totaal, alle balansen sluiten. Excel-uitvoer: Aanvoer opp en Aanvoer GW als aparte kolommen.

## Oppervlak in m² (18 nov 2026)

De client levert de landgebruiksklassen aan in **m²**. Besluiten van de gebruiker: de kolom in
blad Landgebruik heet voortaan `oppervlak_m2` (geen ha-kolom meer toegestaan), de uitvoer toont het
oppervlak ook in m², en de aanlevering blijft de platte tabel (één rij per scenario, regio,
bodemtype, landgebruik en beheer).

Aanpassingen: in `bodemprofielen.py` heet de constructorparameter `area_m2` (was `area_ha`;
`area_m2` is nu een gewoon attribuut en de omrekening `ha x 10.000` is verdwenen);
`regiomodel.py` leest `oppervlak_m2`, geeft `area_m2` door en rapporteert uitgesloten oppervlak in m²;
heeft het bestand nog een kolom `oppervlak_ha` of geen `oppervlak_m2`, dan stopt `draai_regio` met een
duidelijke foutmelding zodat ha en m² nooit verward worden; `uitvoer_excel.py` en `scenario_regio.py`
tonen oppervlakken in m² (inclusief controlecellen en kolomkoppen); `walkthrough_bodemprofielen.py`
gebruikt `area_m2`; het oude `scenario_vanuit_excel.py` rekent het ha-getal uit het verouderde
Parameters-blad om. `soilprofile_boezem_architectuur_schets.py` is een historische schets en is niet
aangepast (zijn `ProfileSpec.area_ha` is daar nog hectare).

Verificatie (baseline, Deelregio1, placeholderdata x 10.000): 201 profielen, 653.449.730 m²
doorgerekend (163.947.872 m² uitgesloten), alle balansen sluiten, en ETa (525 mm), afvoer
(56,3 mln m³) en aanvoer opp/gw (42,3 / 42,3 mln m³) zijn identiek aan de berekening in ha. Een
bestand met de oude kolom `oppervlak_ha` geeft de verwachte foutmelding. Eerdere secties in dit
document noemen nog ha; die zijn historisch (met een verwijzing hierheen).

## Echte landgebruiksdata Kampereiland (19 nov 2026)

De client leverde `LandgebruiksOppervlaktes.xlsx` met de oppervlakken (m²) voor Deelregio 17 en voor
het pilotgebied Kampereiland, in een brede vorm (kolom per bodemtype x landgebruik, drie rijen
GW / Opp / Niet beregend). Die komen overeen met de beheervormen `beregend_gw`, `beregend_opp` en
`niet beheerd`. Voor de pilot zijn de bladen `Landgebruik` (platte tabel) en `Landgebruik_UI` in dat
bestand gevuld met de Kampereiland-data, regio `Kampereiland`, met twee scenario's: `baseline` en
`scenario`. Voorlopig zijn beide scenario's gelijk; het scenario wordt later aangepast. De twee bladen
worden later in het scenariotemplate gekopieerd. De bronbladen van de client blijven ongewijzigd in het bestand.

Conventies bij de omzetting: bodemtypen met hoofdletter (Zand, Klei en zavel, Leem, Moer, Veen),
rijen met 0 m² niet opgenomen (66 rijen = 33 per scenario), totaal 134.375.000 m² per scenario
(118.062.500 niet beheerd, 15.937.500 beregend_opp, 375.000 beregend_gw). Kampereiland heeft geen leem.
`Landgebruik_UI` heeft nu 10 blokken (5 bodemtypen x 2 scenario's); de totalen zijn formules.
Test (placeholderparameters, meteo Deelregio17 als aanname): 28 profielen, alle balansen sluiten,
130.437.500 m² doorgerekend, 3.937.500 m² uitgesloten (Open water 2.812.500; Glastuinbouw 1.125.000).
Open punten: welke meteokolom bij Kampereiland hoort, en hoe `scenario` van `baseline` gaat verschillen.

## Landgebruik: volledige tabel met nullen, gekoppeld aan de UI (19 nov 2026)

Besluit (gebruiker, onderhoudbaarheid): de tabel in blad `Landgebruik` bevat de **volledige grid**, dus
ook rijen met 0 m², en wordt gemaakt vanuit `Landgebruik_UI`; wijzigingen in de UI moeten
doorwerken in de tabel. Zo heeft elke combinatie van scenario, bodemtype, landgebruik en beheer een
vaste rij. Voor Kampereiland: 2 scenario's x 5 bodemtypen x 17 landgebruiken x 3 beheervormen =
510 rijen (444 met 0 m²). De kolom `oppervlak_m2` bevat per rij een formule naar de bijbehorende
cel in `Landgebruik_UI` (bv. `=Landgebruik_UI!B4`); de overige kolommen zijn vaste sleutels. Invoer
doe je dus in de UI, niet in de tabel. Vereist dat de blokken van de UI op dezelfde plek blijven.

Code: `draai_regio` slaat rijen met oppervlak precies 0 over en telt ze
(`RegioUitvoer.rijen_nul_overgeslagen`, getoond in `scenario_regio.py`). Negatief, leeg of geen getal
blijft een fout, met een hint dat een bestand met formules eerst in Excel moet zijn opgeslagen
(zodat de berekende waarden erin staan). Verificatie: de 66 rijen > 0 zijn identiek aan de vorige
tabel; de modeluitkomsten zijn ongewijzigd (28 profielen per scenario, balansen sluiten, 222 nulrijen per
scenario overgeslagen); negatieve en lege cellen geven de verwachte foutmelding.

**Excel-foutmelding bij `LandgebruiksOppervlaktes.xlsx` (19 nov 2026) -- oorzaak en oplossing.** Excel
meldde "We found a problem with some content". Oorzaak: het bestand bevat externe koppelingen (naar
`wortelzone_waterbalans_model.xlsx`, via benoemde bereiken `LHM_*` en `Bodem_tabel`). openpyxl schrijft
die onderdelen opnieuw weg en laat daarbij een relatie weg, zodat `externalLink1/2.xml` verwijst
naar een `rId1` die niet meer bestaat. Oplossing: na het opslaan worden de vier externe-koppelingsonderdelen
(`externalLink1/2.xml` en hun `.rels`) uit het oorspronkelijke bestand teruggezet, en een controle
(`check_rels.py`) vergelijkt alle verwijzingen tussen onderdelen. Ook is het verouderde commentaar op
`Landgebruik!A1` (noemde ha en `bollen_beheerd`) vervangen. Praktische regel: bestanden van de gebruiker
met externe koppelingen niet blind met openpyxl opslaan, maar altijd deze controle draaien.

## Deelregio17 toegevoegd aan Landgebruik (19 nov 2026)

Het landgebruik van Deelregio17 (bronblad `Reg17OppHoofdcategorieen_m2`, zelfde brede vorm als
Kampereiland) is toegevoegd aan `LandgebruiksOppervlaktes.xlsx`, op dezelfde manier als Kampereiland:
`Landgebruik_UI` heeft 10 extra blokken (5 bodemtypen x 2 scenario's, rijen 221-440), en blad
`Landgebruik` heeft 510 extra rijen (volledige grid) onder de bestaande, met in kolom `oppervlak_m2` een
formule naar de bijbehorende UI-cel. De UI-blokken hebben nu in kolom A een label `Regio: ...`. Scenario's
`baseline` en `scenario` zijn voor Deelregio17 voorlopig gelijk. Aanpak voor meer regio's: nog eens 10 blokken
(offset 220 rijen per regio) en 510 tabelrijen, of per regio een eigen UI-blad.

Totalen: Deelregio17 1.187.562.500 m2 per scenario (Kampereiland 134.375.000 m2); Deelregio17 heeft
geen leem. Controle: de 255 rijen per scenario komen exact overeen met het bronblad, de Kampereiland-rijen zijn
ongewijzigd, UI-totalen kloppen. Modeltest (placeholderparameters; meteo-aanname Deelregio17): Deelregio17 =
65 profielen, 1.063.250.000 m2 doorgerekend, 124.312.500 m2 uitgesloten, balansen sluiten; `REGIO = "DeelregioXX"`
(onbekend) geeft een foutmelding met de beschikbare regio's. Het bestand is na het opslaan weer
gecontroleerd op ontbrekende interne verwijzingen (zie hierboven: externe koppelingen).

## Baseline-landgebruik van alle regio's uit de csv-bestanden (20 nov 2026)

De client levert per regio een csv (`Reg1...Reg21OppHoofdcategorieen_m2.csv`, plus `Kampereiland_...`) in
map `Output`; elk bestand heeft één kopregel met kolomnamen als `gras_oppm2_1` en `granen_oppm2_bod1`
en drie rijen GW / Opp / Niet beregend. De rijen met bodemtype en landgebruik ontbreken in de csv's
(de gebruiker voegde ze met de hand toe in de twee eerder geimporteerde bladen). Aanpak: de koppeling
kolomnaam -> (bodemtype, landgebruik) is afgeleid uit die handmatig gelabelde bladen
(bod1=veen, bod2=moer, bod3=zand, bod4=klei en zavel, bod5=leem; 17 landgebruiken per bodemtype) en
gecontroleerd op identiteit in Kampereiland en Reg17; daarna is elke csv op kolomNAAM (niet op positie)
omgezet, nadat is vastgesteld dat alle 22 bestanden dezelfde kopregel en rijvolgorde hebben.
Controle: de csv's van Reg17 en Kampereiland zijn gelijk aan de bladen in de spreadsheet.

Resultaat: blad `Landgebruik` van `LandgebruiksOppervlaktes.xlsx` heeft 6.120 rijen: de eerdere 1.020 rijen
(Kampereiland en Deelregio17, baseline en scenario, met formules naar `Landgebruik_UI`, ongewijzigd) plus 20 x 255
rijen baseline voor Deelregio1-16 en 18-21 (volledige grid, met nullen, als waarden; regionaam `DeelregioN` =
meteokolomnaam). Nog niet gekoppeld aan `Landgebruik_UI`; die wordt vanuit deze tabel opgebouwd.
Totaal 30.497 km2 voor Deelregio1-21 (zonder Kampereiland), geen negatieve, lege of dubbele rijen.
Modeltest per regio (baseline, eigen meteokolom, kwel/wegzijging 'Basis', placeholderparameters):
alle 22 regio's draaien, alle balansen sluiten (28 tot 104 profielen per regio; ~18 s totaal).
Script: `importeer_landgebruik_csv.py`.

**Scenario-rijen verwijderd uit `Landgebruik` (20 nov 2026).** Op verzoek van de gebruiker bevat de tabel nu alleen
scenario `baseline`: de 510 rijen met scenario `scenario` (Kampereiland en Deelregio17) zijn verwijderd. Resultaat:
5.610 rijen = 22 regio's x 255 (volledige grid, met nullen); de baseline-rijen zijn ongewijzigd, geen dubbele of lege
rijen. In `Landgebruik_UI` staan de blokken voor scenario `scenario` nog (Kampereiland rij 111-220, Deelregio17 rij
331-440), maar de tabel verwijst er niet meer naar. Echte scenario's komen later.

**Tabel `Landgebruik` is de bron (20 nov 2026).** Besluit van de gebruiker: de formules naar `Landgebruik_UI`
voor Kampereiland en Deelregio17 zijn vervangen door vaste waarden (510 cellen, de waarden zijn identiek). Blad
`Landgebruik` bevat nu geen enkele formule: 5.610 rijen (22 regio's x 255, alleen baseline) met de oppervlakten uit
de csv-bestanden van de client; de tabel is de basis-database. Dit draait het eerdere ontwerp om (UI -> tabel): de UI wordt
later vanuit de tabel opgebouwd. Tot die tijd is `Landgebruik_UI` voor Kampereiland en Deelregio17 een losse kopie
zonder koppeling met de tabel; wijzigingen daar werken niet door.

**`Landgebruik_UI` teruggebracht tot Kampereiland baseline (20 nov 2026).** Als start voor het bouwen van de
gebruikersinterface voor scenario-ontwikkeling zijn de tweede regio (Deelregio17) en de blokken voor scenario `scenario`
uit `Landgebruik_UI` verwijderd. Het blad heeft nu 5 blokken (Zand, Klei en zavel, Leem, Moer, Veen) voor regio
Kampereiland, scenario baseline (rij 1-110; kolommen niet beheerd | beregend_opp | beregend_gw | totaal; label `Regio: Kampereiland`
in kolom A). Controle: alle 255 cellen zijn gelijk aan de tabel `Landgebruik`, totaal 134.375.000 m2. De tabel `Landgebruik`
(5.610 rijen, alleen baseline, zonder formules) is ongewijzigd en blijft de bron.

**Regio-keuzelijst in `Landgebruik_UI` (20 nov 2026).** Op verzoek is rij 1 van `Landgebruik_UI` leeg gemaakt (de blokken
staan nu op rij 2-110) en bevat cel A1 een dropdownlijst voor de regio (standaard Kampereiland). De lijst komt uit blad
`Landgebruik`: een nieuw blad `Lijsten` haalt met matrixformules de unieke waarden uit kolom `regio` (bereik B2:B50000,
maximaal 60 regio's, in volgorde van voorkomen) en de benoemde naam `Regio_lijst` (een OFFSET die meegroeit met het aantal
regio's) is de bron van de validatie. Een nieuwe regio in `Landgebruik` verschijnt dus vanzelf in de lijst. Het
blad `Landgebruik` is daarvoor op regio gesorteerd (Kampereiland, Deelregio1 t/m 21; inhoud ongewijzigd, 5.610 rijen) en de
verouderde opmerking in `Landgebruik!H1` (noemde nog formules naar de UI) is verwijderd. Let op: de blokken tonen nog
steeds vaste waarden voor Kampereiland; de keuze in A1 stuurt ze nog niet aan. Dat is de volgende stap (formules die per
blok de tabel raadplegen op regio en scenario). Bij kopieren naar het scenariotemplate moeten `Lijsten` en de naam
`Regio_lijst` mee.

**Blokken in `Landgebruik_UI` volgen de regio-keuze (21 nov 2026).** De waarden in de 5 blokken zijn nu formules die de tabel
`Landgebruik` raadplegen: `=SUMIFS(Landgebruik!F:F; scenario; regio; bodemtype; landgebruik; beheer)` met regio uit
`$A$1` (de dropdown), scenario uit de scenariocel van het blok, bodemtype uit de blokkop (tekst na de dubbele punt),
landgebruik uit kolom A van de rij en beheervorm uit de kopcel van de kolom. Het label `Regio: ...` in kolom A en de
notitie in G2 volgen de keuze. Cel G4 is een controle (totaal van de UI min het tabeltotaal voor regio en scenario; moet 0 zijn)
en vangt namen op die niet in de tabel voorkomen. Test: Kampereiland geeft dezelfde 255 waarden als de vorige vaste waarden;
Deelregio1, 13 en 17 komen cel voor cel overeen met de tabel, controlecel 0. De blokken zijn weergave (alleen lezen);
scenario-invoer volgt in de volgende stap. Fout hersteld: in de vorige versie waren de kopcellen `beregend_opp`, `beregend_gw`
en `totaal` in alle 5 blokken verdwenen doordat het samenvoegen van cellen vóór het verplaatsen van de rij de waarden wiste;
nu na het verplaatsen gedaan en gecontroleerd.

**Prestatie: regio-keuzelijst als vaste waarden (20 nov 2026).** De eerste versie van de keuzelijst gebruikte 60 matrixformules
(unieke waarden uit `Landgebruik!B2:B50000` via COUNTIF/MATCH); het openen van het bestand duurde daardoor ca. 15 minuten.
Nu staat de lijst in blad `Lijsten` als vaste waarden (22 regio's); herberekenen kost ca. 2,5 s (was 29 s in LibreOffice).
Gevolg: een nieuwe regio in de tabel moet ook onder aan `Lijsten` worden bijgezet (maximaal 60). Regel voor dit model:
geen matrixformules over bereiken van duizenden rijen; SUMIFS en vaste lijsten zijn goedkoop.

**Change-blok naast elk baselineblok (20 nov 2026).** Naast elk van de 5 baselineblokken (per bodemtype) staat een invoerblok
`change` (kolommen G:K, zelfde indeling: landgebruik x niet beheerd / beregend_opp / beregend_gw, in m2). Positief = toename,
negatief = afname. Het baselineblok is alleen lezen (SUMIFS op de tabel), het changeblok is invoer (blauw, gele vulling,
alleen getallen toegestaan). Doel: nieuw scenario = baseline + change, zonder dat er oppervlak bijkomt of verdwijnt,
alleen anders toegewezen. Controles per blok: (1) som van het changeblok = 0 (cel K in de totaalrij; G{s} toont OK/FOUT),
(2) baseline + change < 0 in geen enkele cel (G{s+1}). G1 geeft de status voor alle vijf de blokken samen. De oude
controle (UI minus tabel) staat nu in E1. De change-waarden zitten niet aan een regio vast: wisselen van regio in A1 laat
ze staan (het kopje van het blok noemt de regio waarvoor ze gelden). Nog open: hoe baseline + change als scenario in de
tabel `Landgebruik` terechtkomt (macro of aparte tabel).

**Scenarioblok = baseline + change (20 nov 2026).** Naast het change-blok (G:K) staat per bodemtype een scenarioblok (M:Q, zelfde
indeling) met formules `=baseline + change` per cel (m2). Alleen lezen. Negatieve waarden worden rood; het totaal per blok is
gelijk aan het baselinetotaal zolang de som van het changeblok 0 is. De afbeeldingen zijn zes kolommen naar rechts verschoven (kolom S).
Open: de scenariowaarden als rijen met scenario 'scenario' naar de tabel `Landgebruik` brengen.

**Blad `Landgebruik_scenario` (20 nov 2026).** Platte tabel met dezelfde kolommen als `Landgebruik`
(scenario | regio | bodemtype | landgebruik | beheer | oppervlak_m2), 255 rijen inclusief nullen, scenario `case1`, in dezelfde volgorde
als de basistabel. Alles zijn directe celverwijzingen naar `Landgebruik_UI`: regio = A1, bodemtype uit de blokkop, landgebruik uit kolom A,
beheer uit de kop van het scenarioblok en oppervlak uit de scenarioblokken (N:P). Het blad bevat dus steeds het scenario voor de in A1
gekozen regio. Test: met change-waarden verschilt case1 alleen in de gewijzigde cellen van de baseline en blijft het totaal gelijk;
`draai_regio(..., "case1", "Kampereiland", ...)` draait zonder fouten en alle balansen sluiten. Nog open: case1-rijen als waarden aan
`Landgebruik` toevoegen (nu handmatig kopieren) en meerdere regio's/cases bewaren.

## Ontwerpnotitie: een extra profieltype toevoegen (18 nov 2026)

Aanleiding: in overleg met de eindgebruiker is een mogelijk derde profieltype genoemd, met een
iets andere berekeningswijze. De beschrijving is er nog niet; er is bewust niets voor gebouwd.
De huidige opzet kan het opvangen, op drie niveaus:

1. **Rekenklassen.** Een nieuw type wordt een nieuwe subklasse van `BodemProfielBase`
   (template method). De gedeelde mechanica (twee reservoirs, percolatie, ETa met begrenzing,
   balanscheck) blijft in de basisklasse; een afwijkende rekenwijze komt in de methoden die de
   subklasse overschrijft (zoals `_beregening`, `_doorspoeling` en de chloride-hooks bij
   `BeheerdProfiel`). Verandert de structuur zelf (andere reservoirs of een andere lus), dan past
   de gedeelde lus niet en krijgt het type een eigen basisklasse die hetzelfde uitvoercontract levert.
2. **Uitvoercontract.** Elk profiel levert `ProfielUitvoer` / `ProfielUitvoerAbsoluut`
   (afvoer, aanvoer opp en gw, zout; mm resp. m3 en mg). Regio-optelling en Excel-uitvoer hoeven
   het type niet te kennen. Brengt het nieuwe type een nieuwe waterstroom mee, dan is dat een extra
   veld in het contract en een extra kolom in de Excel-uitvoer (zo is ook de splitsing in
   `aanvoer_opp` / `aanvoer_gw` gedaan).
3. **Invoer.** Het type komt als nieuwe waarde in de kolom `beheer` van blad Landgebruik, met
   eigen parameters. Blad Beheer heeft nu vaste kolommen die bij beregenen horen (chloride
   beregeningswater, chloride spoelwater, doorspoeling_cap); heeft het nieuwe type andere
   parameters, dan krijgt het eigen kolommen of een eigen blad. Ook `Landgebruik_UI` krijgt dan
   een kolom erbij.

**Aanpassing in `regiomodel.py` bij het derde type:** de keuze van klasse per beheerwaarde staat nu
als vaste if/elif in `draai_regio` (met `NIET_BEHEERD` en `BRON_PER_BEHEER`). Bij een derde type
wordt dat een registertabel (beheernaam -> klasse + parameters), zodat een nieuw type één regel is.
Dat is pas zinvol als de beschrijving er is, zodat het ontwerp aansluit op wat het type nodig heeft.

**Checklist zodra de beschrijving binnen is:** (a) past de rekenwijze in de hooks van
`BodemProfielBase` of is een eigen basisklasse nodig; (b) welke parameters heeft het type en waar
horen ze in de invoer; (c) levert het nieuwe waterstromen of zoutvrachten die in het uitvoercontract
moeten; (d) welke validatie en balanscheck horen erbij; (e) invoerbladen, `Landgebruik_UI` en
Excel-uitvoer aanpassen; (f) test: profiel afzonderlijk tegenover handberekening, en regiototaal =
som van de profielen.

## Nog te doen

- De per-dekade-lussen in `SoilProfile.run()` en `Boezem.run()` zijn in de schets bewust weggelaten (`...`) — dit is een interface-schets, geen geverifieerde implementatie. Uitwerken op basis van de bestaande Excel-formules (kolommen K–BM voor zone1/zone2, AY–BU voor boezem), inclusief de nieuwe irrigatie-vrachtterm en de bijpassende balans-sluit-check.
- `ProfileSpec`, `ChlorideParameters` e.d. als dataclasses: velden-lijst is een eerste aanname, nog niet gevalideerd tegen de daadwerkelijke brondata-structuur (BOFEK-tabel, gewasfactoren-tabel, kwel/wegzijging-bronnen per profiel).
- Validatie: elk profiel afzonderlijk doorrekenen en vergelijken met het equivalente Excel-scenario (1 bodemtype, 1 irrigatiestatus, 1 boezem) om te bevestigen dat de Python-kernlus en de Excel-rekenketen numeriek overeenkomen, vóórdat de nieuwe multi-profiel/multi-boezem-aggregatie vertrouwd wordt.
- Performance: bij een klein aantal profielen is een Python-lus per profiel prima; mocht het aantal profielen landelijk groot worden, dan laat de architectuur (profielen zijn onderling onafhankelijk) toe om de kernlus te vectoriseren over een `[profiel, dekade]`-array i.p.v. één profiel per keer — een latere implementatiekeuze, geen wijziging aan deze klassenindeling.
- Brondata-aansluiting: hoe de profieltabel, de kwel/wegzijging-bronnen per profiel en de BOFEK/gewasfactoren-tabellen precies worden ingelezen (bestandsformaat, locatie) is nog niet vastgelegd.
