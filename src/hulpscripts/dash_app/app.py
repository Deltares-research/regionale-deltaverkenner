# -*- coding: utf-8 -*-
"""Dash-app Regionale waterbalans (niveau 3: analist, lokaal).

Start:  python app.py        (daarna http://127.0.0.1:8050)
Leest de baseline uit LandgebruiksOppervlaktes_peil.xlsx (blad Landgebruik, zes beheervormen) en de
modelparameters en tijdreeksen uit scenario_invoer_template.xlsx. Paden instellen: zie config.py.
"""
import os
import tempfile
import uuid
from collections import OrderedDict
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, callback, ctx, dash_table, dcc, html, no_update
from dash.dash_table.Format import Format, Group, Scheme

import cases
import config
import data
import rekenen
from rekenen import KOL_BASE, KOL_CHG, KOL_SCEN, BEH
from uitvoer_excel import regio_per_dekade, schrijf_uitvoer_excel

# ---- kleuren (referentiepalet dataviz: slot 1 blauw = baseline, slot 2 oranje = case) -----
C_BASE, C_CASE, C_NEUTRAAL, C_TEKST, C_RASTER = "#2a78d6", "#eb6834", "#8a8984", "#52514e", "#e6e5e1"
MAANDEN = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]

RESULTATEN = OrderedDict()      # run_id -> dict; lokale app voor één gebruiker, dus geheugen volstaat
MAX_RESULTATEN = 6


def nl(x, dec=0) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "–"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


# ---- tabelkolommen --------------------------------------------------------------------

def _num(id_, naam, editable=False):
    kol = {"id": id_, "name": naam, "type": "numeric", "editable": editable,
           "format": Format(group=Group.yes, group_delimiter=" ", scheme=Scheme.fixed, precision=0)}
    if editable:
        kol["on_change"] = {"action": "coerce", "failure": "default"}
        kol["validation"] = {"default": 0}
    return kol


def tabel_kolommen():
    kols = [{"id": "bodemtype", "name": ["", "Bodemtype"], "editable": False},
            {"id": "landgebruik", "name": ["", "Landgebruik"], "editable": False}]
    for groep, ids, edit in (("Baseline (m²)", KOL_BASE, False), ("Change (m²) – invoer", KOL_CHG, True),
                             ("Scenario = baseline + change (m²)", KOL_SCEN, False)):
        for i, k in enumerate(ids):
            kols.append(_num(k, [groep, BEH[i]], edit))
    return kols


STIJL_CELLEN = (
    [{"if": {"column_id": c}, "backgroundColor": "#f4f3ef", "color": C_TEKST} for c in KOL_BASE]
    + [{"if": {"column_id": c}, "backgroundColor": "#fffbe6"} for c in KOL_CHG]
    + [{"if": {"column_id": c, "filter_query": f"{{{c}}} != 0"}, "backgroundColor": "#ffe9a8", "fontWeight": "600"}
       for c in KOL_CHG]
    + [{"if": {"column_id": s, "filter_query": f"{{{s}}} < 0"}, "color": "#b3261e", "fontWeight": "700"}
       for s in KOL_SCEN]
)


# ---- layout --------------------------------------------------------------------------------

def _dd(id_, opties, waarde=None, **kw):
    return dcc.Dropdown(id=id_, options=opties, value=waarde, clearable=False, **kw)


def _veld(label, comp):
    return html.Div([html.Label(label), comp], className="veld")


def serve_layout():
    try:
        tabel = data.landgebruik_tabel()
        opties = data.scenario_opties()
    except Exception as e:                                          # noqa: BLE001
        return html.Div([
            html.H2("Werkmap niet te lezen"),
            html.P(f"Landgebruik: {config.LANDGEBRUIK_PAD}"), html.P(f"Invoerwerkmap: {config.EXCEL_PAD}"),
            html.Pre(f"{type(e).__name__}: {e}"),
            html.P("Stel de paden in met de omgevingsvariabelen REGIO_LANDGEBRUIK en REGIO_EXCEL (zie config.py) "
                   "en herlaad de pagina."),
        ], className="fout-pagina")

    regio_lijst = data.regios(tabel)
    r0 = regio_lijst[0]
    m0 = data.standaard_meteo(r0, opties)
    lijst = lambda blad: [{"label": n, "value": n} for n in opties[blad]]
    return html.Div([
        dcc.Store(id="store-tabelregio"), dcc.Store(id="store-laadcase"), dcc.Store(id="store-run"),
        dcc.Download(id="download-case"), dcc.Download(id="download-base"),
        html.Header([html.H1("Regionale waterbalans"),
                     html.Span(f"Landgebruik: {config.LANDGEBRUIK_PAD.name}  ·  invoer: {config.EXCEL_PAD.name}"
                               f"  ·  cases: {config.CASES_DIR}", className="sub")]),
        html.Div([
            html.Aside([
                html.H3("Regio en case"),
                _veld("Regio", _dd("dd-regio", [{"label": r, "value": r} for r in regio_lijst], r0)),
                _veld("Case laden", dcc.Dropdown(id="dd-cases", options=cases.lijst_cases(), placeholder="– kies een case –")),
                html.Div([html.Button("Laad", id="btn-laad", n_clicks=0),
                          html.Button("Nieuw (leeg)", id="btn-nieuw", n_clicks=0),
                          html.Button("Verwijder", id="btn-verwijder", n_clicks=0, className="gevaar")], className="knoppen"),
                _veld("Naam van de case", dcc.Input(id="case-naam", type="text", placeholder="bijv. bollen_beregend", debounce=False)),
                _veld("Opmerking", dcc.Textarea(id="case-opm", rows=3)),
                html.H3("Meteo en kwel/wegzijging"),
                _veld("Neerslag", _dd("dd-neerslag", lijst("Neerslag"), m0["neerslag"])),
                _veld("Potentiële verdamping", _dd("dd-potverdamping", lijst("Potverdamping"), m0["potverdamping"])),
                _veld("Kwel", _dd("dd-kwel", lijst("Kwel"), m0["kwel"])),
                _veld("Wegzijging", _dd("dd-wegzijging", lijst("Wegzijging"), m0["wegzijging"])),
                dcc.Checklist(id="chk-schrik", options=[{"label": " Schrikkeljaar", "value": "ja"}], value=[]),
                html.Div(id="msg-invoer", className="melding"),
                html.Div([html.Button("Bewaar case", id="btn-bewaar", n_clicks=0),
                          html.Button("Draai baseline + case", id="btn-draai", n_clicks=0, className="primair")],
                         className="knoppen"),
                html.Div(id="msg-cases", className="melding"),
                dcc.Loading(html.Div(id="msg-draai", className="melding"), type="dot"),
            ], className="zijbalk"),
            html.Main([
                dcc.Tabs(id="tabs", value="tab-invoer", children=[
                    dcc.Tab(label="Landgebruik (change)", value="tab-invoer", children=[
                        html.P("Vul bij Change in hoeveel m² erbij (+) of af (−) gaat per landgebruik en beheervorm "
                               "(zes beheervormen: de drie basisvormen elk zonder en met peilbeheer). "
                               "Per bodemtype moet de som van de change 0 zijn en geen scenariocel mag negatief worden.",
                               className="uitleg"),
                        html.Div(id="controle-paneel"),
                        dash_table.DataTable(
                            id="tabel", columns=tabel_kolommen(), data=[], editable=True,
                            merge_duplicate_headers=True, filter_action="native", fixed_rows={"headers": True},
                            style_table={"height": "560px", "overflowY": "auto", "overflowX": "auto"},
                            style_cell={"fontFamily": "inherit", "fontSize": "13px", "padding": "4px 8px",
                                        "minWidth": "105px", "textAlign": "right"},
                            style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "left", "minWidth": "150px"}
                                                    for c in ("bodemtype", "landgebruik")],
                            style_header={"fontWeight": "700", "backgroundColor": "#eeede8", "textAlign": "center",
                                          "whiteSpace": "normal", "height": "auto"},
                            style_data_conditional=STIJL_CELLEN,
                        ),
                    ]),
                    dcc.Tab(label="Resultaten", value="tab-resultaten", children=[
                        dcc.Loading(html.Div(id="res-inhoud", children=[
                            html.P("Nog niet gedraaid. Kies links een case en klik op 'Draai baseline + case'.",
                                   className="uitleg")]), type="dot"),
                    ]),
                ]),
            ], className="hoofd"),
        ], className="rooster"),
    ], className="app")


# ---- app --------------------------------------------------------------------------------------

app = Dash(__name__, title="Regionale waterbalans", suppress_callback_exceptions=True)
app.layout = serve_layout
server = app.server


def _meteo_uit(n, p, k, w):
    return {"neerslag": n, "potverdamping": p, "kwel": k, "wegzijging": w}


def _baseline_regio(tabel, regio):
    return tabel[(tabel["scenario"] == config.BASELINE) & (tabel["regio"] == regio)]


# ---- tabel vullen (regio gewijzigd / nieuw / case laden) ------------------------------------

@callback(
    Output("tabel", "data"), Output("store-tabelregio", "data"),
    Output("case-naam", "value"), Output("case-opm", "value"),
    Output("dd-neerslag", "value"), Output("dd-potverdamping", "value"),
    Output("dd-kwel", "value"), Output("dd-wegzijging", "value"),
    Output("chk-schrik", "value"), Output("msg-invoer", "children"),
    Input("dd-regio", "value"), Input("store-laadcase", "data"), Input("btn-nieuw", "n_clicks"),
    State("store-tabelregio", "data"),
)
def vul_tabel(regio, laadcase, _n_nieuw, tabelregio):
    tabel = data.landgebruik_tabel()
    opties = data.scenario_opties()
    wide = rekenen.maak_wide(_baseline_regio(tabel, regio))
    getriggerd = set(ctx.triggered_prop_ids) if ctx.triggered_prop_ids else set()

    if "store-laadcase.data" in getriggerd and laadcase:
        case = laadcase["case"]
        if case["regio"] != regio:                       # regiowissel is onderweg; die vult daarna opnieuw
            return no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update
        try:
            wide = rekenen.pas_wijzigingen_toe(wide, case["wijzigingen"])
        except rekenen.InvoerFout as e:
            return no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update, \
                html.Span(f"Case niet geladen: {e}", className="fout")
        standaard = data.standaard_meteo(regio, opties)
        meteo, notities = {}, []
        for sl, blad in (("neerslag", "Neerslag"), ("potverdamping", "Potverdamping"),
                         ("kwel", "Kwel"), ("wegzijging", "Wegzijging")):
            keuze = case["meteo"].get(sl)
            if keuze in opties[blad]:
                meteo[sl] = keuze
            else:
                meteo[sl] = standaard[sl]
                notities.append(f"{blad} '{keuze}' bestaat niet meer in de werkmap; vervangen door '{standaard[sl]}'")
        melding = html.Span(f"Case '{case['naam']}' geladen" + (" – let op: " + "; ".join(notities) if notities else "")
                            + ".", className="waarschuwing" if notities else "ok")
        return (wide.to_dict("records"), regio, case["naam"], case.get("opmerking", ""),
                meteo["neerslag"], meteo["potverdamping"], meteo["kwel"], meteo["wegzijging"],
                ["ja"] if case.get("schrikkeljaar") else [], melding)

    if "btn-nieuw.n_clicks" in getriggerd:
        std = data.standaard_meteo(regio, opties)
        return (wide.to_dict("records"), regio, "", "", std["neerslag"], std["potverdamping"],
                no_update, no_update, [], html.Span("Lege case (change = 0).", className="ok"))

    if tabelregio == regio and getriggerd:               # niets nieuws voor deze regio
        return (no_update,) * 10

    std = data.standaard_meteo(regio, opties)            # regio gewijzigd of eerste keer laden
    melding = (html.Span(f"Regio {regio}: change-tabel gereset, meteo ingesteld op {std['neerslag']}.", className="ok")
               if tabelregio and tabelregio != regio else "")
    return (wide.to_dict("records"), regio, no_update, no_update, std["neerslag"], std["potverdamping"],
            no_update, no_update, no_update, melding)


# ---- scenario-kolommen bijwerken na bewerking ----------------------------------------------

@callback(Output("tabel", "data", allow_duplicate=True),
          Input("tabel", "data_timestamp"), State("tabel", "data"), prevent_initial_call=True)
def herbereken_scenario(_ts, records):
    if not records:
        return no_update
    return rekenen.bereken_scenario(pd.DataFrame(records)).to_dict("records")


# ---- controlepaneel ----------------------------------------------------------------------------

@callback(Output("controle-paneel", "children"), Output("btn-draai", "disabled"), Input("tabel", "data"))
def toon_controles(records):
    if not records:
        return "", True
    c = rekenen.controleer(pd.DataFrame(records))
    ok = rekenen.alles_ok(c)
    rijen = []
    for r in c.itertuples(index=False):
        rijen.append(html.Tr([
            html.Td(r.bodemtype),
            html.Td(nl(r.som_change_m2), className="num"),
            html.Td("✔ som is 0" if r.som_ok else "✖ som moet 0 zijn", className="ok" if r.som_ok else "fout"),
            html.Td(nl(r.min_scenario_m2), className="num"),
            html.Td("✔" if r.min_ok else f"✖ negatief bij {r.min_waar}", className="ok" if r.min_ok else "fout"),
            html.Td(nl(r.n_gewijzigd), className="num"),
        ]))
    kop = html.Thead(html.Tr([html.Th(t) for t in ("Bodemtype", "Som change (m²)", "Controle som",
                                                   "Kleinste scenariocel (m²)", "Controle negatief", "Cellen gewijzigd")]))
    status = html.Div("Alle controles OK – je kunt draaien." if ok else "Controles niet OK – corrigeer de change voordat je draait.",
                      className="ok status" if ok else "fout status")
    return html.Div([status, html.Table([kop, html.Tbody(rijen)], className="controle")]), not ok


# ---- cases bewaren / verwijderen --------------------------------------------------------------

@callback(
    Output("dd-cases", "options"), Output("dd-cases", "value"), Output("msg-cases", "children"),
    Input("btn-bewaar", "n_clicks"), Input("btn-verwijder", "n_clicks"),
    State("case-naam", "value"), State("case-opm", "value"), State("dd-regio", "value"),
    State("dd-neerslag", "value"), State("dd-potverdamping", "value"), State("dd-kwel", "value"),
    State("dd-wegzijging", "value"), State("chk-schrik", "value"), State("tabel", "data"),
    State("dd-cases", "value"), prevent_initial_call=True,
)
def beheer_cases(_b, _v, naam, opm, regio, n, p, k, w, schrik, records, gekozen):
    try:
        if ctx.triggered_id == "btn-verwijder":
            if not gekozen:
                return no_update, no_update, html.Span("Kies eerst een case om te verwijderen.", className="waarschuwing")
            cases.verwijder_case(gekozen)
            return cases.lijst_cases(), None, html.Span(f"Case '{gekozen}' verwijderd.", className="ok")
        wide = rekenen.wide_uit_records(records)
        pad = cases.bewaar_case(naam, regio, _meteo_uit(n, p, k, w), bool(schrik),
                                rekenen.wijzigingen_uit_wide(wide), opm or "")
        extra = "" if rekenen.alles_ok(rekenen.controleer(wide)) else " (let op: de controles zijn nog niet OK)"
        return cases.lijst_cases(), pad.name, html.Span(f"Case bewaard als {pad.name}{extra}.",
                                                       className="ok" if not extra else "waarschuwing")
    except (cases.CaseFout, rekenen.InvoerFout) as e:
        return no_update, no_update, html.Span(str(e), className="fout")


@callback(Output("store-laadcase", "data"), Output("dd-regio", "value", allow_duplicate=True),
          Output("msg-cases", "children", allow_duplicate=True),
          Input("btn-laad", "n_clicks"), State("dd-cases", "value"), prevent_initial_call=True)
def laad_case(_n, bestand):
    if not bestand:
        return no_update, no_update, html.Span("Kies eerst een case om te laden.", className="waarschuwing")
    try:
        case = cases.laad_case(bestand)
    except cases.CaseFout as e:
        return no_update, no_update, html.Span(str(e), className="fout")
    if case["regio"] not in data.regios(data.landgebruik_tabel()):
        return no_update, no_update, html.Span(f"Regio '{case['regio']}' staat niet in de tabel Landgebruik.", className="fout")
    return {"case": case, "n": uuid.uuid4().hex}, case["regio"], ""


# ---- draaien ---------------------------------------------------------------------------------

@callback(
    Output("store-run", "data"), Output("tabs", "value"), Output("msg-draai", "children"),
    Input("btn-draai", "n_clicks"),
    State("dd-regio", "value"), State("case-naam", "value"), State("dd-neerslag", "value"),
    State("dd-potverdamping", "value"), State("dd-kwel", "value"), State("dd-wegzijging", "value"),
    State("chk-schrik", "value"), State("tabel", "data"), prevent_initial_call=True,
)
def draai(_n, regio, naam, n, p, k, w, schrik, records):
    try:
        naam = cases.controleer_naam(naam)
        wide = rekenen.wide_uit_records(records)
        c = rekenen.controleer(wide)
        if not rekenen.alles_ok(c):
            raise rekenen.InvoerFout("De controles zijn niet OK (zie tabblad Landgebruik).")
        meteo = _meteo_uit(n, p, k, w)
        if not all(meteo.values()):
            raise rekenen.InvoerFout("Kies een neerslag-, verdampings-, kwel- en wegzijgingsscenario.")
        u_base, u_case = rekenen.draai_baseline_en_case(config.EXCEL_PAD, data.landgebruik_tabel(), regio, naam,
                                                        wide, meteo, bool(schrik))
    except (cases.CaseFout, rekenen.InvoerFout) as e:
        return no_update, no_update, html.Span(str(e), className="fout")
    except Exception as e:                                          # noqa: BLE001  (modelfouten tonen, niet crashen)
        return no_update, no_update, html.Span(f"Doorrekenen mislukt: {type(e).__name__}: {e}", className="fout")
    run_id = uuid.uuid4().hex
    RESULTATEN[run_id] = {"base": u_base, "case": u_case, "regio": regio, "naam": naam, "meteo": meteo,
                          "schrikkeljaar": bool(schrik), "excluded_case": u_case.uitgesloten}
    while len(RESULTATEN) > MAX_RESULTATEN:
        RESULTATEN.popitem(last=False)
    return run_id, "tab-resultaten", html.Span(f"Klaar: {len(u_case.profielen)} profielen in de case.", className="ok")


# ---- resultaten tonen --------------------------------------------------------------------------

def _figuur(titel, y_titel):
    fig = go.Figure()
    fig.update_layout(
        title=dict(text=titel, x=0, font=dict(size=15, color="#0b0b0b")),
        margin=dict(l=60, r=20, t=50, b=40), height=330, hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=C_TEKST, size=12),
        legend=dict(orientation="h", y=-0.2, x=0),
        yaxis=dict(title=y_titel, gridcolor=C_RASTER, zeroline=False),
        xaxis=dict(tickmode="array", tickvals=[2 + 3 * i for i in range(12)], ticktext=MAANDEN,
                   showgrid=False, range=[0.5, 36.5]),
    )
    return fig


def _lijn(fig, x, y, naam, kleur, dash=None, width=2.5):
    fig.add_trace(go.Scatter(x=x, y=y, name=naam, mode="lines", line=dict(color=kleur, width=width, dash=dash),
                             hovertemplate="%{y:,.2f}"))


def maak_figuren(r):
    ub, uc = r["base"], r["case"]
    rb, rc = regio_per_dekade(ub), regio_per_dekade(uc)
    x = rb["dekade"]

    f1 = _figuur("Neerslag, verdamping (gewogen over doorgerekende profielen)", "mm per dekade")
    f1.add_trace(go.Bar(x=x, y=rb["Prec"], name="Neerslag", marker_color="#cfd6e0", hovertemplate="%{y:,.1f}"))
    _lijn(f1, x, rb["EPot_meteo"], "EPot (meteo)", C_NEUTRAAL, dash="dash", width=1.8)
    _lijn(f1, x, rb["EAct"], "EAct baseline", C_BASE)
    _lijn(f1, x, rc["EAct"], f"EAct {r['naam']}", C_CASE)

    pb, pc = rekenen.per_dekade(ub), rekenen.per_dekade(uc)
    f2 = _figuur("Afvoer van de regio (na open water)", "mln m³ per dekade")
    _lijn(f2, pb.index, pb["afvoer_regio_m3"] / 1e6, "Baseline", C_BASE)
    _lijn(f2, pc.index, pc["afvoer_regio_m3"] / 1e6, r["naam"], C_CASE)

    f3 = _figuur("Aanvoer uit oppervlakte- en grondwater (beregening + peilbeheer)", "mln m³ per dekade")
    _lijn(f3, pb.index, pb["water_aangevoerd_m3"] / 1e6, "Baseline", C_BASE)
    _lijn(f3, pc.index, pc["water_aangevoerd_m3"] / 1e6, r["naam"], C_CASE)
    return f1, f2, f3


def _tabel(id_, df, kolommen, **kw):
    return dash_table.DataTable(
        id=id_, data=df.to_dict("records"), columns=kolommen, page_action="none",
        style_cell={"fontFamily": "inherit", "fontSize": "13px", "padding": "4px 10px", "textAlign": "right"},
        style_cell_conditional=[{"if": {"column_id": kolommen[0]["id"]}, "textAlign": "left"}],
        style_header={"fontWeight": "700", "backgroundColor": "#eeede8"}, **kw)


def _num_kol(id_, naam, dec=2):
    return {"id": id_, "name": naam, "type": "numeric",
            "format": Format(group=Group.yes, group_delimiter=" ", decimal_delimiter=",", scheme=Scheme.fixed, precision=dec)}


@callback(Output("res-inhoud", "children"), Input("store-run", "data"), prevent_initial_call=True)
def toon_resultaten(run_id):
    r = RESULTATEN.get(run_id)
    if not r:
        return html.P("Resultaat niet (meer) beschikbaar; draai opnieuw.", className="uitleg")
    ub, uc = r["base"], r["case"]
    m = r["meteo"]
    vergelijk = rekenen.vergelijk_kengetallen(ub, uc)

    def sluit(u):
        return "✔" if u.balans_sluit() else "✖"
    kop = html.Div([
        html.H3(f"Regio {r['regio']} – case '{r['naam']}' tegenover baseline"),
        html.P(f"Neerslag {m['neerslag']} · EPot {m['potverdamping']} · kwel {m['kwel']} · wegzijging {m['wegzijging']}"
               + (" · schrikkeljaar" if r["schrikkeljaar"] else "")),
        html.P([
            f"Profielen: baseline {len(ub.profielen)}, case {len(uc.profielen)}. "
            f"Doorgerekend: {nl(uc.profielen['area_m2'].sum() / 1e6, 1)} km². "
            f"Uitgesloten (open water, verhard, glas): {nl(uc.uitgesloten['oppervlak_m2'].sum() / 1e6, 1)} km². ",
            html.Span(f"Balans sluit: baseline {sluit(ub)}, case {sluit(uc)}.",
                      className="ok" if ub.balans_sluit() and uc.balans_sluit() else "fout")]),
    ])
    f1, f2, f3 = maak_figuren(r)
    kpi = _tabel("kpi", vergelijk, [
        {"id": "Kengetal", "name": "Jaartotaal"}, {"id": "Eenheid", "name": "Eenheid"},
        _num_kol("Baseline", "Baseline"), _num_kol("Case", "Case"), _num_kol("Verschil", "Verschil"),
        _num_kol("Verschil %", "Verschil %", 1)],
        style_data_conditional=[{"if": {"column_id": "Eenheid"}, "textAlign": "left", "color": C_TEKST}])
    return html.Div([
        kop, kpi,
        html.Div([dcc.Graph(figure=f1, config={"displaylogo": False}), dcc.Graph(figure=f2, config={"displaylogo": False}),
                  dcc.Graph(figure=f3, config={"displaylogo": False})], className="grafieken"),
        html.H3("Per groep"),
        html.Div([html.Label("Groeperen op"),
                  dcc.Dropdown(id="dd-groep", clearable=False, value="landgebruik",
                               options=[{"label": "Landgebruik", "value": "landgebruik"},
                                        {"label": "Bodemtype", "value": "bodemtype"},
                                        {"label": "Beheervorm", "value": "beheer"}])], className="veld smal"),
        html.Div(id="groep-tabel"),
        html.H3("Uitvoer"),
        html.Div([html.Button("Download Excel – case", id="btn-xlsx-case", n_clicks=0),
                  html.Button("Download Excel – baseline", id="btn-xlsx-base", n_clicks=0)], className="knoppen rij"),
    ])


@callback(Output("groep-tabel", "children"), Input("dd-groep", "value"), State("store-run", "data"))
def toon_groep(groep, run_id):
    r = RESULTATEN.get(run_id)
    if not r or not groep:
        return ""
    df = rekenen.per_groep(r["base"], r["case"], groep)
    kolommen = [{"id": groep, "name": groep.capitalize()}] + [_num_kol(c, c, 2) for c in df.columns[1:]]
    return _tabel("groep-data", df, kolommen, style_table={"overflowX": "auto"})


def _download(run_id, welke):
    r = RESULTATEN.get(run_id)
    if not r:
        return no_update
    u = r[welke]
    scen = config.BASELINE if welke == "base" else r["naam"]
    pad = Path(tempfile.mkdtemp()) / f"uitvoer_{cases.slug(scen)}_{r['regio']}.xlsx"
    schrijf_uitvoer_excel(u, str(pad))
    return dcc.send_file(str(pad))


@callback(Output("download-case", "data"), Input("btn-xlsx-case", "n_clicks"), State("store-run", "data"),
          prevent_initial_call=True)
def dl_case(n, run_id):
    return _download(run_id, "case") if n else no_update


@callback(Output("download-base", "data"), Input("btn-xlsx-base", "n_clicks"), State("store-run", "data"),
          prevent_initial_call=True)
def dl_base(n, run_id):
    return _download(run_id, "base") if n else no_update


if __name__ == "__main__":
    poort = int(os.environ.get("REGIO_POORT", "8050"))
    print(f"Landgebruik   : {config.LANDGEBRUIK_PAD}\nInvoerwerkmap : {config.EXCEL_PAD}\n"
          f"Modelmap      : {config.MODEL_DIR}\nCases         : {config.CASES_DIR}")
    app.run(host="127.0.0.1", port=poort, debug=False)
