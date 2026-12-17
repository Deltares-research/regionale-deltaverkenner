# Index: documenten in het Claude-project die niet in deze map staan

Deze map bevat een momentopname (11 december 2026) van de modelgerichte documenten. Het Claude-project "Regionale waterbalans Nederland"
blijft de leidende bron: wijzigingen in documenten worden daar bijgehouden. De onderstaande oudere achtergronddocumenten (september-november 2026)
horen bij het eerdere Excel-model en het conceptueel ontwerp en zijn bewust niet gekopieerd; ze staan alleen in het project.

| Project-pad | Inhoud |
|---|---|
| `claude/wortelzone-model-deelgebied-koppeling.md` | Excel-model `wortelzone_waterbalans_model.xlsx` (twee cases, twee zones + boezem, zoutbalans), koppeling aan deelgebied en bodemsoort; Python/pandas-equivalent. Voorganger van het huidige regiomodel. |
| `claude/dekadale-data-massage-temp-refverdamp-makkink.md` | LHM4.3.3-data 2018 (temperatuur, referentieverdamping), Makkink-benadering, LHM- en KNMI-verdampingsdefinities. |
| `claude/synthetische-dekadale-neerslag-makkink.md` | Synthetische testreeks, gewasfactoren (Feddes), zoutbalans-mechanisme, KNMI-klimaatnormalen 1991-2020. |
| `claude/reclassificatie-bofek-bodemtypen.md` | QGIS-methode: BOFEK-codes naar vijf hoofdklassen en kruistabel per deelregio. (Let op: noemt nog 12 deelregio's; moet 21 zijn.) |
| `claude/doelgroepen-en-gebruikersniveaus.md` | Vier gebruikersniveaus (stakeholdersessie, expert, analist, modelintegrator) en implicaties voor de interface. |

De notebooks/scripts van die eerdere fase (`water_zoutbalans_model.py` e.d.) staan in `archief/`.
