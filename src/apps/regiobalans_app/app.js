'use strict';
/* Regional water balance - static app, no dependencies.
   Model mode (served by serve.py): the server runs the model (api/regions, api/scenario; src/analyze/regiobalans_model.py)
   and the Land use change tab builds and runs land use scenarios.
   Otherwise: data/5-visualization/regiobalans/regiobalans.json (or the data embedded by build_standalone.py), written by
   src/analyze/regiobalans.py from the summary output (uitvoer_<scenario>_<Deelregio>.xlsx), with the map of the
   deelregios (ZW_deelregios.shp). */

const DATA_URL = new URLSearchParams(location.search).get('data') || '../../../data/5-visualization/regiobalans/regiobalans.json';
const ND = 36;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ROMAN = ['I', 'II', 'III'];
const dekLabel = d => `${MONTHS[Math.floor((d - 1) / 3)]} ${ROMAN[(d - 1) % 3]}`;
const ALL = 'all';
/* days per dekade: days 1-10, 11-20 and 21-end of each month, so the third dekade has 8-11 days */
let NDAYS = [], CUMDAYS = [];
function setYear(y) {
  NDAYS = [];
  for (let m = 0; m < 12; m++) NDAYS.push(10, 10, new Date(y, m + 1, 0).getDate() - 20);
  let t = 0;
  CUMDAYS = NDAYS.map(n => (t += n));
}
setYear(2018);

/* term catalogue. Colours are CSS vars --c-<key>. All values are positive magnitudes except the
   derived signed terms (ds, net_afvoer, sto). */
const FLUX = {
  prec: { label: 'Precipitation', col: 'Prec' },
  aanvoer_opp: { label: 'Irrigation from surface water', short: 'Irrigation (sw)', col: 'Aanvoer opp' },
  aanvoer_gw: { label: 'Irrigation from groundwater', short: 'Irrigation (gw)', col: 'Aanvoer GW', note: 'External source: not withdrawn from the groundwater zone.' },
  aanvoer_peil: { label: 'Water level management supply (peil)', short: 'Peil supply', col: 'Aanvoer peil', note: 'Surface water that replenishes the groundwater zone under water level management (management "… + peil").' },
  kwel: { label: 'Upward seepage (kwel)', short: 'Kwel', col: 'Kwel', note: 'Input series of the region.' },
  eact: { label: 'Actual evapotranspiration', short: 'ETa', col: 'EAct' },
  afvoer: { label: 'Discharge to surface water', short: 'Discharge', col: 'Afvoer' },
  wegz: { label: 'Downward seepage (wegzijging)', short: 'Wegzijging', col: '−Wegzijging', note: 'Input series of the region (stored negative).' },
  epot: { label: 'Potential evaporation (meteo)', short: 'Epot', col: 'EPot (meteo)' },
  epot_crop: { label: 'Potential crop ET (Epot × Kc)', short: 'Epot × Kc', col: 'EPot (crop)' },
  deficit: { label: 'ET deficit (Epot × Kc − ETa)', short: 'ET deficit' },
  sw_supply: { label: 'Supply from surface water (irrigation + peil)', short: 'Surface water supply' },
  supply: { label: 'Total supply (irrigation sw + gw + peil)', short: 'Total supply' },
  afvoer_net: { label: 'Net discharge to surface water', short: 'Net discharge', signed: true },
  // PRELIMINARY open water estimate (exporter: OW_FRACTION), until the model provides open water terms
  ow_prec: { label: 'Precipitation on open water (prelim. estimate)', short: 'P open water*', est: true },
  ow_evap: { label: 'Open water evaporation (prelim. estimate)', short: 'E open water*', est: true },
  ow_demand: { label: 'Level management demand for open water evaporation, max(0, E − P) (prelim. estimate)', short: 'Open water demand*', est: true },
  sw_net: { label: 'Net discharge incl. open water, discharge + P − E − supply (prelim. estimate)', short: 'Net discharge incl. open water*', signed: true, est: true },
  ds: { label: 'Storage change soil column (ΔS = in − out)', short: 'ΔS', signed: true },
  // model runs only: the open water of the region (two buckets)
  extern: { label: 'Inlet from outside the region (extern)', short: 'Inlet from outside', note: 'Inlet that keeps the level of the peilbeheerd open water, plus the supply the niet peilbeheerd open water could not deliver.' },
  afvoer_regio: { label: 'Discharge out of the region (after the open water)', short: 'Out of region' },
  // LHM 4.3.3 water demand of the deelregio (reference, exporter: lhm.py); only the demand (vraag) is compared
  lhm_beregening: { label: 'LHM demand: sprinkling (vraag_beregening)', short: 'LHM sprinkling', col: 'LHM vraag_beregening', note: 'Sprinkling from surface water; LHM sprinkling from groundwater is not a surface water demand.' },
  lhm_peilbeheer: { label: 'LHM demand: level management (vraag_peilbeheer, net)', short: 'LHM level management', col: 'LHM vraag_peilbeheer', signed: true, note: 'Net term: negative in dekaden with a surplus.' },
  lhm_doorspoeling: { label: 'LHM demand: flushing (vraag_doorspoeling)', short: 'LHM flushing', col: 'LHM vraag_doorspoeling', note: 'Mozart + district model flushing.' },
  lhm_totaal: { label: 'LHM demand: total (vraag_Totaal)', short: 'LHM total demand', col: 'LHM vraag_Totaal', signed: true },
  // the regional model's counterparts
  rdv_beregening: { label: 'Model demand: sprinkling from surface water (Aanvoer opp)', short: 'Model sprinkling (sw)' },
  rdv_peilbeheer: { label: 'Model demand: level management, peil supply + open water (open water prelim. estimate)', short: 'Model level management*', est: true },
  rdv_doorspoeling: { label: 'Model demand: flushing (not in the summary output)', short: 'Model flushing' },
  rdv_totaal: { label: 'Model demand on surface water: sprinkling + level management (open water prelim. estimate)', short: 'Model total demand*', est: true },
  dif_beregening: { label: 'Sprinkling demand: model − LHM', short: 'Δ sprinkling (model − LHM)', signed: true },
  dif_peilbeheer: { label: 'Level management demand: model − LHM (open water prelim. estimate)', short: 'Δ level management* (model − LHM)', signed: true, est: true },
  dif_totaal: { label: 'Total demand: model − LHM (open water prelim. estimate)', short: 'Δ total demand* (model − LHM)', signed: true, est: true },
};
/* demand categories compared with LHM: model terms (stacked) and the LHM series */
const LHM_CATS = {
  totaal: { label: 'Total', rdv: ['aanvoer_opp', 'aanvoer_peil', 'ow_demand'] },
  beregening: { label: 'Sprinkling', rdv: ['aanvoer_opp'] },
  peilbeheer: { label: 'Level management', rdv: ['aanvoer_peil', 'ow_demand'] },
  doorspoeling: { label: 'Flushing', rdv: [] },
};
const IN = ['prec', 'aanvoer_opp', 'aanvoer_gw', 'aanvoer_peil', 'kwel'];
const OUT = ['eact', 'afvoer', 'wegz'];
const SW_IN = ['aanvoer_opp', 'aanvoer_peil'];
const col = k => `var(--c-${k})`;
const fname = k => FLUX[k]?.label ?? k;
const fshort = k => FLUX[k]?.short ?? fname(k);
const isEst = k => !!FLUX[k]?.est;
const owNote = () => S.data?.open_water?.note ?? 'Open water terms: preliminary estimate, not model output.';
/* quantities for the map and the compare tab */
const QUANT = ['sw_supply', 'extern', 'afvoer_regio', 'supply', 'ow_demand', 'ow_evap', 'sw_net', 'aanvoer_peil', 'aanvoer_opp', 'aanvoer_gw', 'afvoer', 'afvoer_net', 'ds', 'deficit',
  'eact', 'epot_crop', 'prec', 'kwel', 'wegz',
  'lhm_totaal', 'lhm_beregening', 'lhm_peilbeheer', 'lhm_doorspoeling', 'rdv_totaal', 'dif_totaal', 'dif_beregening', 'dif_peilbeheer'];

const S = {
  data: null, scen: null, regions: [], unit: 'mm', sel: ALL, dek: 19, year: true, cum: false, tab: 'region', timer: null,
  mapVar: 'sw_supply', cmpVar: 'sw_supply', lhmCat: 'totaal', filters: { bodemtype: '', landgebruik: '', beheer: '' }, prof: null,
  sortCmp: { k: null, dir: -1 }, sortProf: { k: 'supply', dir: -1 },
  model: null, loadingAll: false, lu: {}, luSoil: '', full: false,
  chg: { list: [], preview: null, result: null, ranKey: null, error: null, busy: false },
};
/* a region's key: its number for a deelregio, else its name (Kampereiland) */
const rkey = r => r.nummer ?? r.regio;
const parseKey = x => /^\d+$/.test(String(x)) ? +x : x;
const $ = id => document.getElementById(id);
const sum = a => a.reduce((x, y) => x + y, 0);

/* ------------------------------------------------------------------ data */
// The standalone build (build_standalone.py) embeds the JSON in window.RB_DATA; otherwise fetch it.
async function getData() {
  if (window.RB_DATA) return window.RB_DATA;
  const r = await fetch(DATA_URL);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}

async function init() {
  S.model = await getOptions();
  if (S.model) return initModel();
  try {
    S.data = await getData();
  } catch (e) {
    document.querySelector('main').innerHTML = `<div class="card"><h3>No data found</h3><p>Could not load
      <code>${esc(DATA_URL)}</code> (${esc(e.message)}). Run <code>python src/apps/regiobalans_app/serve.py</code>
      from the repository root (it exports the model output and serves this page).</p></div>`;
    return;
  }
  setYear(S.data.year ?? 2018);
  const scens = fillScenarios();
  $('scenario').onchange = () => setScenario($('scenario').value);
  setupData();
  wireControls();
  const h = location.hash.slice(1);
  if (['region', 'compare', 'profiles', 'checks'].includes(h)) setTab(h, false);   // (static data: no change tab)
  // optional URL parameters: ?scenario=baseline&regio=17&unit=m3
  const q = new URLSearchParams(location.search);
  const sc = scens.includes(q.get('scenario')) ? q.get('scenario') : scens[0];
  $('scenario').value = sc;
  if (q.get('regio')) S.sel = parseKey(q.get('regio'));
  if (['mm', 'mmd', 'm3', 'm3s'].includes(q.get('unit'))) $('unit-seg').querySelector(`[data-unit="${q.get('unit')}"]`).click();
  setScenario(sc);
}

/* scenario options from the data; returns them */
function fillScenarios() {
  const scens = [...new Set(S.data.regions.map(r => r.scenario))];
  const cur = $('scenario').value;
  $('scenario').innerHTML = scens.map(s => `<option>${esc(s)}</option>`).join('');
  if (scens.includes(cur)) $('scenario').value = cur;
  return scens;
}
/* after (re)loading data: open water labels, map and compare quantities */
function setupData() {
  setOwMode(S.data.open_water?.estimate !== false);
  const opts = QUANT.filter(k => S.data.open_water?.estimate === false || !['extern', 'afvoer_regio'].includes(k))
    .map(k => `<option value="${k}">${esc(fshort(k))}</option>`).join('');
  $('map-var').innerHTML = opts; $('map-var').value = S.mapVar;
  $('cmp-var').innerHTML = opts; $('cmp-var').value = S.cmpVar;
  $('ow-note').innerHTML = `<span class="ico">⚠</span><b>Open water is a preliminary estimate</b> (marked * and dashed): ${esc(owNote())} Not model output; to be replaced by the model results.`;
  $('ow-pill').title = owNote();
}
/* The open water terms are a provisional estimate in the exported Excel output, model results in model mode. */
function setOwMode(est) {
  for (const f of Object.values(FLUX)) {
    if (f._label === undefined) { f._label = f.label; f._short = f.short; f._est = !!f.est; }
    f.est = est && f._est;
    f.label = est ? f._label : f._label.replace(/ \((open water )?prelim\. estimate\)/, '');
    if (f._short !== undefined) f.short = est ? f._short : f._short.replace('*', '');
  }
  if (!est) {
    FLUX.ow_demand.label = 'Open water deficit, max(0, E + wegzijging − P − kwel) per dekade';
    FLUX.ow_demand.short = 'Open water deficit';
    FLUX.ow_evap.label = 'Open water evaporation';
    FLUX.ow_prec.label = 'Precipitation on open water';
  }
  $('ow-pill').hidden = !est;
  $('ow-note').hidden = !est;
}

function setScenario(sc) {
  S.scen = sc;
  S.regions = S.data.regions.filter(r => r.scenario === sc);
  S.views = {};
  if (S.sel !== ALL && !S.regions.some(r => rkey(r) === S.sel) && S.tab !== 'change') S.sel = ALL;
  const np = sum(S.regions.map(r => r.n_profiles)), A = sum(S.regions.map(r => r.area_m2));
  $('dataset-meta').textContent = `${S.model ? `model run ${S.data.year} · calibration ${$('run-afr').checked ? 'on' : 'off'} · ` : ''}scenario ${sc} · ${S.data.year ?? 2018} · ${S.regions.length} region${S.regions.length === 1 ? '' : 's'}${S.loadingAll ? ' (computing the others…)' : ''} · ${np} profiles · ${fmtKm2(A)} computed`;
  const nFail = sum(S.regions.map(r => r.checks.filter(c => !c.ok).length));
  $('global-status').className = `status-pill ${nFail ? 'bad' : 'ok'}`;
  $('global-status').innerHTML = `<span class="ico">${nFail ? '✗' : '✓'}</span>${nFail ? `${nFail} check(s) failed` : 'All consistency checks pass'}`;
  $('global-status').title = 'See the Checks tab';
  resetFilters();
  renderAll();
}

const regionsOf = sel => sel === ALL ? S.regions : S.regions.filter(r => rkey(r) === sel);
const regionName = r => `${r.nummer ?? ''} · ${r.naam}`;

/** Aggregate regions: area-weighted mean over the computed area (mm) or sum (m3). */
function buildView(regs, unit = S.unit) {
  const key = regs.map(r => `${r.scenario}:${rkey(r)}`).join(',') + '|' + (volUnit(unit) ? 'm3' : 'mm');
  if (S.views[key]) return S.views[key];
  const A = sum(regs.map(r => r.area_m2));
  const v = { area: A, n: regs.length, s: {} };
  const acc = k => {
    const out = new Array(ND).fill(0);
    for (const r of regs) for (let i = 0; i < ND; i++) out[i] += r.series[k][i] * r.area_m2;
    return out.map(x => volUnit(unit) ? x / 1000 : x / A);
  };
  for (const k of Object.keys(regs[0].series)) v.s[k] = acc(k);
  const s = v.s, map = f => s.prec.map((_, i) => f(i));
  s.wegz = s.wegzijging.map(x => -x);
  s.deficit = map(i => s.epot_crop[i] - s.eact[i]);
  s.sw_supply = map(i => s.aanvoer_opp[i] + s.aanvoer_peil[i]);
  s.supply = map(i => s.sw_supply[i] + s.aanvoer_gw[i]);
  s.afvoer_net = map(i => s.afvoer[i] - s.sw_supply[i]);
  for (const k of ['ow_prec', 'ow_evap', 'ow_demand', 'extern', 'afvoer_regio']) if (!s[k]) s[k] = new Array(ND).fill(0);
  s.sw_net = map(i => s.afvoer_net[i] + s.ow_prec[i] - s.ow_evap[i]);
  s.ds = map(i => sum(IN.map(k => s[k][i])) - sum(OUT.map(k => s[k][i])));
  // comparison with the LHM demand
  for (const c of Object.keys(LHM_CATS)) {
    if (!s['lhm_' + c]) s['lhm_' + c] = new Array(ND).fill(0);
    s['rdv_' + c] = map(i => sum(LHM_CATS[c].rdv.map(k => s[k][i])));
    s['dif_' + c] = map(i => s['rdv_' + c][i] - s['lhm_' + c][i]);
  }
  let t = 0;
  s.sto = s.ds.map(x => (t += x)); // storage relative to 1 January, end of dekade
  return (S.views[key] = v);
}

/* the period shown in the diagram, tables, map and compare tab, as dekade indices [i0, i1] */
const period = () => S.year ? [0, ND - 1] : S.cum ? [0, S.dek - 1] : [S.dek - 1, S.dek - 1];
function periodLabel(long = false) {
  if (S.year) return long ? 'the whole year' : 'year';
  if (S.cum) return S.dek === 1 ? `${dekLabel(1)} (dekade 1)` : `${dekLabel(1)} – ${dekLabel(S.dek)} (dekade 1–${S.dek})`;
  return `${dekLabel(S.dek)} (dekade ${S.dek})`;
}
const sumRange = f => { const [a, b] = period(); let t = 0; for (let i = a; i <= b; i++) t += f(i); return t; };
const periodDays = () => sumRange(i => NDAYS[i]);
/* rate units: mm/d divides by the days of the period, m3/s by its seconds; storages are never rates */
const perDay = () => S.unit === 'mmd' || S.unit === 'm3s';
const secs = () => S.unit === 'm3s' ? 86400 : 1;
const rateP = x => perDay() ? x / (periodDays() * secs()) : x;
const periodVal = (v, k) => rateP(sumRange(i => v.s[k][i]));
const stoAt = (v, i) => i < 0 ? 0 : v.s.sto[i];
const periodSto = v => { const [a, b] = period(); return { b: stoAt(v, a - 1), e: stoAt(v, b) }; };
const cumul = arr => { if (!S.cum) return arr; let t = 0; return arr.map(x => (t += x)); };
const toChart = arr => { const c = cumul(arr); return perDay() ? c.map((x, i) => x / ((S.cum ? CUMDAYS[i] : NDAYS[i]) * secs())) : c; };
const active = (v, k) => v.s[k].some(x => Math.abs(x) > 1e-12);

/* ------------------------------------------------------------- formatting */
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const volUnit = u => u === 'm3' || u === 'm3s';
const isVol = () => volUnit(S.unit);
const unitLbl = () => ({ mm: 'mm', m3: 'm³', mmd: 'mm/d', m3s: 'm³/s' })[S.unit];
const baseUnit = () => isVol() ? 'm3' : 'mm';
const stoLbl = () => isVol() ? 'm³' : 'mm';
const fmtKm2 = a => `${Math.round(a / 1e6).toLocaleString('en-US')} km²`;
function fmt(x, unit = S.unit) {
  if (!Number.isFinite(x)) return '–';
  const a = Math.abs(x);
  if (unit === 'm3s') return (a >= 100 ? x.toFixed(0) : a >= 10 ? x.toFixed(1) : a >= 1 ? x.toFixed(2) : a >= 0.01 ? x.toFixed(3) : x === 0 ? '0' : x.toPrecision(2)).replace(/^-(0\.0+)$/, '$1');
  if (unit === 'mmd') return (a >= 10 ? x.toFixed(1) : a >= 1 ? x.toFixed(2) : x.toFixed(3)).replace(/^-(0\.0+)$/, '$1');
  if (unit === 'mm') return (a >= 1000 ? x.toFixed(0) : a >= 100 ? x.toFixed(1) : x.toFixed(2)).replace(/^-(0\.0+)$/, '$1');
  if (a >= 1e9) return (x / 1e9).toFixed(2) + 'G';
  if (a >= 1e6) return (x / 1e6).toFixed(2) + 'M';
  if (a >= 1e3) return (x / 1e3).toFixed(1) + 'k';
  return x.toFixed(0);
}
const fmtU = x => `${fmt(x)} ${unitLbl()}`;
const fmtS = x => `${fmt(x, baseUnit())} ${stoLbl()}`;
const sgn = x => x > 0 ? '+' : '';
function axisFmt(t) {
  const a = Math.abs(t);
  if (a === 0) return '0';
  if (a < 1e-3) return t.toExponential(0);
  if (a >= 1e9) return +(t / 1e9).toPrecision(3) + 'G';
  if (a >= 1e6) return +(t / 1e6).toPrecision(3) + 'M';
  if (a >= 1e4) return +(t / 1e3).toPrecision(3) + 'K';
  return String(+t.toPrecision(6));
}

/* ------------------------------------------------------------- svg helpers */
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs = {}, parent, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
const st = (e, s) => { Object.assign(e.style, s); return e; };
function niceScale(lo, hi, n = 5) {
  if (lo === hi) { const d = Math.abs(lo) || 1; lo -= d * 0.5; hi += d * 0.5; }
  const raw = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(raw)), r = raw / mag;
  const step = (r >= 7.5 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1) * mag;
  const min = Math.floor(lo / step + 1e-9) * step, max = Math.ceil(hi / step - 1e-9) * step;
  const ticks = [];
  for (let t = min; t <= max + step * 1e-6; t += step) ticks.push(+t.toPrecision(12));
  return { min, max, ticks };
}
function barPath(x, y, w, h, round) {
  const r = Math.min(4, h, w / 2);
  if (round === 'top') return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  if (round === 'bottom') return `M${x},${y}H${x + w}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x + r}Q${x},${y + h} ${x},${y + h - r}Z`;
  if (round === 'right') return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
  if (round === 'left') return `M${x + w},${y}H${x + r}Q${x},${y} ${x},${y + r}V${y + h - r}Q${x},${y + h} ${x + r},${y + h}H${x + w}Z`;
  return `M${x},${y}h${w}v${h}h${-w}Z`;
}

/* tooltip */
const tip = $('tooltip');
function showTip(html, ev) {
  tip.innerHTML = html; tip.classList.add('show');
  const r = tip.getBoundingClientRect(), p = 14;
  let x = ev.clientX + p, y = ev.clientY + p;
  if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - p;
  if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - p;
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
const hideTip = () => tip.classList.remove('show');
const swatch = (c, kind = 'sw') => `<span class="${kind}" style="${kind.startsWith('ln') ? 'border-color' : 'background'}:${c}"></span>`;
const estSwatch = c => `<span class="sw est" style="background:${c};outline-color:${c}"></span>`;

function legend(id, items, inactive = []) {
  $(id).innerHTML = items.map(it => `<span class="k${it.est ? ' est-k' : ''}">${it.est && !it.kind ? estSwatch(it.color) : swatch(it.color, it.kind || 'sw')}${esc(it.label)}</span>`).join('')
    + (inactive.length ? `<span class="k muted">Zero in this selection: ${inactive.map(fshort).join(', ')}</span>` : '');
}

/**
 * Time chart over 36 dekaden. cfg: {pos, neg: [{label,color,values}] stacked bars,
 * lines: [{label,color,values,dash}], dots: [{label,color,values}], domain, yfmt, height, zero, tipFmt, state}
 */
function timeChart(host, cfg) {
  host.innerHTML = '';
  const W = Math.max(360, host.clientWidth || 600), H = cfg.height || 220;
  const m = { l: 56, r: 12, t: 10, b: 24 };
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': cfg.aria || '' }, host);
  const iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / ND;
  const X = i => m.l + i * bw, XC = i => m.l + (i + 0.5) * bw;
  const pos = cfg.pos || [], neg = cfg.neg || [], lines = cfg.lines || [], dots = cfg.dots || [];
  let lo = Infinity, hi = -Infinity;
  const upd = x => { if (Number.isFinite(x)) { lo = Math.min(lo, x); hi = Math.max(hi, x); } };
  if (pos.length || neg.length || cfg.zero) upd(0);
  if (pos.length || neg.length) for (let i = 0; i < ND; i++) {
    upd(sum(pos.map(q => Math.max(0, q.values[i]))));
    upd(-sum(neg.map(q => Math.max(0, q.values[i]))));
  }
  lines.forEach(s => s.values.forEach(upd)); dots.forEach(s => s.values.forEach(upd));
  if (cfg.domain) [lo, hi] = cfg.domain;
  const sc = niceScale(lo, hi, cfg.nticks || 5);
  const Y = x => m.t + ih - (x - sc.min) / (sc.max - sc.min) * ih;
  const yf = cfg.yfmt || axisFmt;

  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) {
    el('line', { x1: m.l, x2: W - m.r, y1: Y(t), y2: Y(t) }, g);
    el('text', { x: m.l - 6, y: Y(t) + 3.5, 'text-anchor': 'end' }, tk, yf(t));
  }
  if (!S.year) el('rect', { class: 'cur-band', x: X(S.dek - 1), y: m.t, width: bw, height: ih }, svg);

  // stacked bars with 2px surface gaps and rounded outer ends
  const barW = Math.min(24, Math.max(1, bw - 2)), off = (bw - barW) / 2;
  const stack = (series, dir) => {
    for (let i = 0; i < ND; i++) {
      const segs = series.map(s => ({ s, v: Math.max(0, s.values[i]) })).filter(o => o.v > 0);
      let cum = 0;
      segs.forEach((o, j) => {
        let p0 = Y(dir * cum), p1 = Y(dir * (cum + o.v));
        cum += o.v;
        if (j > 0) p0 += dir > 0 ? -2 : 2;
        const h = dir > 0 ? p0 - p1 : p1 - p0;
        if (h <= 0.4) return;
        const last = j === segs.length - 1;
        const bp = el('path', { d: barPath(X(i) + off, dir > 0 ? p1 : p0, barW, h, last ? (dir > 0 ? 'top' : 'bottom') : null) }, svg);
        bp.style.fill = o.s.color;
        if (o.s.est) st(bp, { fillOpacity: 0.4, stroke: o.s.color, strokeWidth: 1, strokeDasharray: '3 2' });
      });
    }
  };
  stack(pos, 1); stack(neg, -1);
  if (sc.min <= 0 && sc.max >= 0) el('line', { class: 'base', x1: m.l, x2: W - m.r, y1: Y(0), y2: Y(0) }, svg);

  for (const s of lines) {
    const d = s.values.map((x, i) => `${i ? 'L' : 'M'}${XC(i)},${Y(x)}`).join('');
    const p = el('path', { d, fill: 'none', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, svg);
    p.style.stroke = s.color;
    if (s.dash) p.setAttribute('stroke-dasharray', '5 4');
    if (!S.year && !s.dash) {
      const c = el('circle', { cx: XC(S.dek - 1), cy: Y(s.values[S.dek - 1]), r: 4, 'stroke-width': 2 }, svg);
      c.style.fill = s.color; c.style.stroke = 'var(--surface-1)';
    }
  }
  for (const s of dots) s.values.forEach((x, i) => {
    const c = el('circle', { cx: XC(i), cy: Y(x), r: 4, 'stroke-width': 2 }, svg);
    c.style.fill = s.color; c.style.stroke = 'var(--surface-1)';
  });

  const xa = el('g', { class: 'tick' }, svg);
  MONTHS.forEach((mo, k) => {
    if (W < 560 && k % 2) return;
    el('text', { x: XC(k * 3 + 1), y: H - 6, 'text-anchor': 'middle' }, xa, mo);
  });

  // hover layer: crosshair + tooltip; click selects the dekade
  const hl = el('line', { class: 'hover-line', y1: m.t, y2: m.t + ih, visibility: 'hidden' }, svg);
  const ov = el('g', {}, svg);
  const tf = cfg.tipFmt || fmtU;
  for (let i = 0; i < ND; i++) {
    const r = el('rect', { x: X(i), y: m.t, width: bw, height: ih, fill: 'transparent', style: 'cursor:pointer' }, ov);
    r.addEventListener('mousemove', ev => {
      hl.setAttribute('x1', XC(i)); hl.setAttribute('x2', XC(i)); hl.setAttribute('visibility', 'visible');
      const row = (s, sign = '', kind = 'sw') => `<tr><td>${swatch(s.color, kind)}</td><td>${esc(s.label)}</td><td class="v">${sign}${tf(s.values[i])}</td></tr>`;
      const cumHdr = S.cum && !cfg.state && i > 0;
      let h = `<div class="tt-h">${cumHdr ? `${dekLabel(1)} – ` : ''}${dekLabel(i + 1)} <span class="muted">(${cumHdr ? `cumulative, dekade 1–${i + 1}, ${CUMDAYS[i]} days` : `dekade ${i + 1}, ${NDAYS[i]} days`})</span></div><table>`;
      h += pos.map(s => row(s, '+')).join('') + neg.map(s => row(s, '−')).join('');
      h += lines.map(s => row(s, '', s.dash ? 'ln dash' : 'ln')).join('') + dots.map(s => row(s, '', 'dot')).join('');
      h += '</table><div class="muted small">Click to show this dekade</div>';
      showTip(h, ev);
    });
    r.addEventListener('mouseleave', () => { hl.setAttribute('visibility', 'hidden'); hideTip(); });
    r.addEventListener('click', () => { S.year = false; $('year-mode').checked = false; setDek(i + 1); });
  }
}

/**
 * Horizontal bar chart. items: [{label, value, color, sel, onClick, tip}]. Negative values go left of zero.
 */
function hbarChart(host, items, opts = {}) {
  host.innerHTML = '';
  if (!items.length) { host.innerHTML = '<p class="muted small">Nothing to show.</p>'; return; }
  const W = Math.max(360, host.clientWidth || 600), rowH = opts.rowH || 22, lw = opts.labelW || Math.min(260, W * 0.38);
  const m = { l: lw, r: 70, t: 4, b: 20 }, H = m.t + m.b + rowH * items.length;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, class: 'hbar', role: 'img', 'aria-label': opts.aria || '' }, host);
  const lo = Math.min(0, ...items.map(d => d.value)), hi = Math.max(0, ...items.map(d => d.value));
  const sc = niceScale(lo, hi, 4);
  const X = x => m.l + (x - sc.min) / (sc.max - sc.min) * (W - m.l - m.r);
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) {
    el('line', { x1: X(t), x2: X(t), y1: m.t, y2: H - m.b }, g);
    el('text', { x: X(t), y: H - 5, 'text-anchor': 'middle' }, tk, axisFmt(t));
  }
  items.forEach((d, j) => {
    const y = m.t + j * rowH, gr = el('g', { class: 'row', style: d.onClick ? 'cursor:pointer' : '' }, svg);
    el('rect', { class: 'hit', x: 0, y, width: W, height: rowH, fill: 'transparent' }, gr);
    const lab = el('text', { x: m.l - 8, y: y + rowH / 2 + 4, 'text-anchor': 'end' }, gr, d.label);
    if (d.sel) st(lab, { fill: 'var(--text-primary)', fontWeight: 600 });
    const x0 = X(0), x1 = X(d.value), bh = Math.max(4, rowH - 8);
    const w = Math.abs(x1 - x0);
    if (w > 0.4) st(el('path', { d: barPath(Math.min(x0, x1), y + (rowH - bh) / 2, w, bh, d.value >= 0 ? 'right' : 'left') }, gr), { fill: d.color });
    el('text', { class: 'v', x: Math.max(x0, x1) + 6, y: y + rowH / 2 + 4 }, gr, opts.fmt ? opts.fmt(d.value) : fmt(d.value));
    if (d.tip) {
      gr.addEventListener('mousemove', ev => showTip(d.tip, ev));
      gr.addEventListener('mouseleave', hideTip);
    }
    if (d.onClick) gr.addEventListener('click', d.onClick);
  });
  el('line', { class: 'base', x1: X(0), x2: X(0), y1: m.t, y2: H - m.b }, svg);
}

/* ------------------------------------------------------------------- map */
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, t) => { const A = hex(a), B = hex(b); return `rgb(${A.map((x, i) => Math.round(x + (B[i] - x) * t)).join(',')})`; };
function ramp(stops, t) {
  t = Math.max(0, Math.min(1, t));
  const f = t * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(f));
  return mix(stops[i], stops[i + 1], f - i);
}
const dark = () => matchMedia('(prefers-color-scheme: dark)').matches;
// sequential blue (near zero recedes towards the surface) and diverging red - grey - blue
const SEQ = () => dark() ? ['#1f3550', '#1b64be', '#519ced', '#b6d5f8'] : ['#e3effd', '#84b9f3', '#257de0', '#0e3d7e'];
const DIV_NEG = () => dark() ? ['#383838', '#a83a3b', '#f5aaa9'] : ['#efefef', '#ec4647', '#9f2a2b'];
const DIV_POS = () => dark() ? ['#383838', '#2370cd', '#9dc8f7'] : ['#efefef', '#338ced', '#0f4a96'];
function colorScale(vals, signed) {
  if (signed) {
    const m = Math.max(...vals.map(Math.abs)) || 1;
    return { f: x => x < 0 ? ramp(DIV_NEG(), -x / m) : ramp(DIV_POS(), x / m), lo: -m, hi: m, signed };
  }
  const m = Math.max(...vals, 0) || 1;
  return { f: x => ramp(SEQ(), x / m), lo: 0, hi: m, signed };
}

function regionValue(r, k) { return periodVal(buildView([r]), k); }

function renderMap() {
  if (!S.regions.length) return;
  const host = $('map');
  host.innerHTML = '';
  const M = S.data.map;
  const k = S.mapVar;
  const vals = new Map(S.regions.map(r => [rkey(r), regionValue(r, k)]));
  const cs = colorScale([...vals.values()], !!FLUX[k].signed);
  if (M) {
    const svg = el('svg', { viewBox: `0 0 ${M.width} ${M.height}`, role: 'img', 'aria-label': `Map of the deelregio's coloured by ${fname(k)}` }, host);
    const fs = M.width / 26;
    for (const g of M.regions) {
      const v = vals.get(g.nummer), r = S.regions.find(q => q.nummer === g.nummer);
      const p = el('path', { d: g.path, class: 'reg' + (S.sel === g.nummer ? ' sel' : ''), 'fill-rule': 'evenodd' }, svg);
      p.style.fill = v === undefined ? 'var(--map-none)' : cs.f(v);
      p.addEventListener('mousemove', ev => showTip(`<div class="tt-h">${esc(g.nummer)} · ${esc(g.naam)}</div>
        ${r ? `<div>${esc(fname(k))}: <b>${fmtU(v)}</b></div><div class="muted small">${esc(periodLabel(true))} · computed ${fmtKm2(r.area_m2)} of ${g.area_km2.toLocaleString('en-US')} km² mapped</div>`
          : '<div class="muted">No output for this region</div>'}<div class="muted small">Click to select</div>`, ev));
      p.addEventListener('mouseleave', hideTip);
      p.addEventListener('click', () => selectRegion(S.sel === g.nummer && S.tab !== 'change' ? ALL : g.nummer));
    }
    // selected outline on top
    const sel = M.regions.find(g => g.nummer === S.sel);
    if (sel) el('path', { d: sel.path, class: 'reg sel', fill: 'none', 'pointer-events': 'none' }, svg);
    for (const g of M.regions) el('text', { x: g.label[0], y: g.label[1], 'text-anchor': 'middle', 'dominant-baseline': 'middle', style: `font-size:${fs}px;stroke-width:${fs / 4}px` }, svg, g.nummer);
    $('map-note').textContent = `${isEst(k) ? '⚠ PRELIMINARY ESTIMATE: ' : ''}${fname(k)} · ${periodLabel(true)}. Click a region to select it, again for all regions.${S.loadingAll ? ' Computing the other regions…' : ''}`;
  } else {
    $('map-note').textContent = 'No map: ZW_deelregios.shp was not found on export.';
  }
  const stops = cs.signed ? [...DIV_NEG()].reverse().concat(DIV_POS().slice(1)) : SEQ();
  $('map-legend').innerHTML = `<div class="bar" style="background:linear-gradient(90deg,${stops.join(',')})"></div>
    <div class="ends"><span>${fmt(cs.lo)}</span>${cs.signed ? '<span>0</span>' : ''}<span>${fmt(cs.hi)} ${unitLbl()}</span></div>`;

  // region list with the map value
  const all = buildView(S.regions);
  $('region-list').innerHTML = `<li class="agg${S.sel === ALL ? ' sel' : ''}" data-n="${ALL}"><span></span><span>All regions</span><span class="a">${fmt(periodVal(all, k))}</span></li>`
    + S.regions.map(r => `<li class="${S.sel === rkey(r) ? 'sel' : ''}" data-n="${esc(rkey(r))}" title="${esc(r.source)}">
      <span class="n">${r.nummer ?? ''}</span><span>${esc(r.naam)}</span><span class="a">${fmt(vals.get(rkey(r)))}</span></li>`).join('');
  $('region-list').querySelectorAll('li').forEach(li => li.onclick = () => selectRegion(li.dataset.n === ALL ? ALL : parseKey(li.dataset.n)));
}

function selectRegion(n) {
  if (S.tab === 'change' && n === ALL) return;   // the land use change tab works on one region
  S.sel = n; S.prof = null;
  resetFilters();
  if (S.tab === 'change') S.chg.preview = null;
  renderAll();
}

/* -------------------------------------------------------- conceptual figure */
function bez(p0, p1, p2, p3, n = 24) {
  const out = [];
  for (let k = 0; k <= n; k++) {
    const t = k / n, u = 1 - t;
    out.push([u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
      u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]]);
  }
  return out;
}
const G = { cx0: 290, cx1: 620, surf: 150, zmid: 285, zb: 450, aq0: 470, aq1: 552, sw0: 700, sw1: 870 };
const ARROWS = [
  { k: 'prec', pts: [[380, 14], [380, G.surf - 2]], lab: [360, 44, 'end'] },
  { k: 'eact', pts: [[450, G.surf - 2], [450, 14]], lab: [470, 44, 'start'], ghost: 'epot_crop' },
  { k: 'aanvoer_gw', pts: [[250, G.aq0 + 20], [250, 95], ...bez([250, 95], [250, 40], [320, 45], [325, G.surf - 2]).slice(1)], lab: [240, 30, 'end'], pipe: true },
  { k: 'aanvoer_opp', pts: bez([760, G.surf + 30], [760, 60], [565, 70], [555, G.surf - 2]), lab: [548, 100, 'end'] },
  // peil: surface water into the groundwater zone; discharge: groundwater zone to surface water
  { k: 'aanvoer_peil', pts: [[G.sw0 - 2, 335], [G.cx1 + 2, 335]], lab: [(G.cx1 + G.sw0) / 2, 302, 'middle'] },
  { k: 'afvoer', pts: [[G.cx1 + 2, 410], [G.sw0 - 2, 410]], lab: [(G.cx1 + G.sw0) / 2, 377, 'middle'] },
  // preliminary open water estimate: precipitation onto and evaporation from the surface water
  { k: 'ow_prec', pts: [[800, 14], [800, G.surf + 3]], lab: [792, 30, 'end'] },
  { k: 'ow_evap', pts: [[842, G.surf + 3], [842, 14]], lab: [852, 30, 'start'] },
  { k: 'kwel', pts: [[390, G.aq1 - 4], [390, G.zb + 2]], lab: [378, 505, 'end'] },
  { k: 'wegz', pts: [[470, G.zb + 2], [470, G.aq1 - 4]], lab: [482, 505, 'start'] },
];

function drawConcept(v) {
  const host = $('concept');
  host.innerHTML = '';
  const svg = el('svg', { viewBox: '0 0 960 560', role: 'img', 'aria-label': 'Conceptual regional water balance' }, host);
  const per = periodLabel();

  // arrow width reference: largest single dekade, or the largest annual total for multi-dekade sums;
  // in mm/d the largest dekade rate
  const keys = ARROWS.map(a => a.k).concat('epot_crop');
  let ref = 0;
  if (perDay()) keys.forEach(k => v.s[k].forEach((x, i) => { ref = Math.max(ref, Math.abs(x) / (NDAYS[i] * secs())); }));
  else if (S.year || S.cum) keys.forEach(k => { ref = Math.max(ref, Math.abs(sum(v.s[k]))); });
  else keys.forEach(k => v.s[k].forEach(x => { ref = Math.max(ref, Math.abs(x)); }));
  const width = x => x <= 0 || ref <= 0 ? 0 : 2 + 16 * x / ref;

  // --- landscape: aquifer, surface water, soil column
  st(el('rect', { x: G.cx0, y: G.aq0, width: G.sw1 - G.cx0, height: G.aq1 - G.aq0, rx: 6 }, svg), { fill: 'var(--aquifer)' });
  el('text', { x: G.sw1 - 8, y: G.aq1 - 10, 'text-anchor': 'end', class: 'lbl' }, svg, 'Deep groundwater / regional aquifer');
  const swx = (G.sw0 + G.sw1) / 2;
  st(el('rect', { x: G.sw0, y: G.surf + 5, width: G.sw1 - G.sw0, height: G.zb - G.surf - 5, rx: 8 }, svg), { fill: 'var(--water)' });
  el('text', { x: swx, y: 210, 'text-anchor': 'middle', class: 'zone-t' }, svg, 'Surface water');
  const sup = periodVal(v, 'sw_supply'), dis = periodVal(v, 'afvoer'), owd = periodVal(v, 'ow_demand'), swn = periodVal(v, 'sw_net');
  [['supply (irr. + peil)', fmtU(sup), 236], ['discharged into it', fmtU(dis), 270],
    ['open water demand*', fmtU(owd), 304, true], ['net discharge incl. open water*', sgn(swn) + fmtU(swn), 338, true]]
    .forEach(([l, val, y, est]) => {
      el('text', { x: swx, y, 'text-anchor': 'middle', class: est ? 'lbl est' : 'lbl' }, svg, l);
      el('text', { x: swx, y: y + 14, 'text-anchor': 'middle', class: est ? 'val est' : 'val' }, svg, val);
    });
  // preliminary-estimate badge in the surface water box
  const bg = el('g', { class: 'flux' }, svg);
  st(el('rect', { x: G.sw0 + 8, y: 396, width: G.sw1 - G.sw0 - 16, height: 40, rx: 6 }, bg), { fill: 'var(--est-bg)', stroke: 'var(--est)', strokeDasharray: '4 3' });
  el('text', { x: swx, y: 412, 'text-anchor': 'middle', class: 'est-t' }, bg, '⚠ * open water:');
  el('text', { x: swx, y: 427, 'text-anchor': 'middle', class: 'est-t' }, bg, 'preliminary estimate');
  bg.addEventListener('mousemove', ev => showTip(`<div class="tt-h">⚠ Preliminary estimate</div><div>${esc(owNote())}</div>
    <div class="muted small">Not model output. To be replaced by the model's open water terms.</div>`, ev));
  bg.addEventListener('mouseleave', hideTip);

  st(el('rect', { x: G.cx0, y: G.surf, width: G.cx1 - G.cx0, height: G.zmid - G.surf, rx: 4 }, svg), { fill: 'var(--soil1)' });
  st(el('rect', { x: G.cx0, y: G.zmid, width: G.cx1 - G.cx0, height: G.zb - G.zmid, rx: 4 }, svg), { fill: 'var(--soil2)' });
  el('line', { class: 'divider', x1: G.cx0, x2: G.cx1, y1: G.zmid, y2: G.zmid }, svg);
  el('text', { x: G.cx1 - 10, y: G.surf + 22, 'text-anchor': 'end', class: 'lbl' }, svg, 'root zone');
  el('text', { x: G.cx1 - 10, y: G.zmid + 22, 'text-anchor': 'end', class: 'lbl' }, svg, 'groundwater zone');
  st(el('line', { x1: G.cx0 - 50, x2: G.sw0, y1: G.surf, y2: G.surf, 'stroke-width': 2 }, svg), { stroke: 'var(--axis)' });

  // soil column panel: ΔS (the closing term) and the storage relative to 1 January
  const ti = sum(IN.map(k => periodVal(v, k))), to = sum(OUT.map(k => periodVal(v, k))), ds = ti - to;
  const sto = periodSto(v);
  const sp0 = el('g', { class: 'flux' }, svg), px = 230, py = 292;
  [['Soil column', 'zone-t'], ['root + groundwater zone', 'lbl'], [`ΔS ${sgn(ds)}${fmtU(ds)}`, 'val'],
    [`storage vs 1 Jan: ${sgn(sto.e)}${fmtS(sto.e)}`, 'lbl']]
    .forEach(([t, c], i) => el('text', { x: px, y: py + i * 16, 'text-anchor': 'end', class: c }, sp0, t));
  el('rect', { x: 20, y: py - 14, width: px - 16, height: 70, fill: 'transparent' }, sp0);
  sp0.addEventListener('mousemove', ev => showTip(`<div class="tt-h">Soil column · ${per}</div><table>
    <tr><td>Total in (P + irrigation + peil + kwel)</td><td class="v">+${fmtU(ti)}</td></tr>
    <tr><td>Total out (ETa + discharge + wegzijging)</td><td class="v">−${fmtU(to)}</td></tr>
    <tr><td><b>ΔS = in − out</b></td><td class="v">${sgn(ds)}${fmtU(ds)}</td></tr>
    <tr><td>Storage relative to 1 January, start → end</td><td class="v">${fmtS(sto.b)} → ${fmtS(sto.e)}</td></tr></table>
    <div class="muted small">The summary output holds no storages: ΔS is computed from the fluxes.</div>`, ev));
  sp0.addEventListener('mouseleave', hideTip);

  // crop stress panel: Epot·Kc split into ETa | deficit; vegetation wilts with the relative ET
  const pot = periodVal(v, 'epot_crop'), eta = periodVal(v, 'eact'), def = periodVal(v, 'deficit');
  const rel = pot > 1e-12 ? Math.max(0, Math.min(1, eta / pot)) : null;
  const kv = rel ?? 1, vh = 4 + 6 * kv;
  const vcol = `color-mix(in oklab, var(--c-eact) ${Math.round(100 * kv)}%, var(--c-aanvoer_gw))`;
  for (let x = G.cx0 + 8; x < G.cx1; x += 16) st(el('path', { d: `M${x},${G.surf} l-3,${-vh * 0.8} M${x},${G.surf} l0,${-vh} M${x},${G.surf} l3,${-vh * 0.8}`, 'stroke-width': 1.2, fill: 'none' }, svg), { stroke: vcol, opacity: 0.7 });
  const sp = el('g', { class: 'flux' }, svg), bx0 = 16, bw = 180, by = 88;
  el('text', { x: bx0, y: 80, class: 'zone-t' }, sp, 'Crop water stress');
  if (pot > 1e-12) {
    let x = bx0;
    for (const [val, c] of [[eta, col('eact')], [def, col('deficit')]]) {
      const w = bw * Math.max(0, val) / pot;
      if (w > 0.5) st(el('rect', { x, y: by, width: Math.max(0, w - 2), height: 12, rx: 3 }, sp), { fill: c });
      x += w;
    }
  } else st(el('rect', { x: bx0, y: by, width: bw, height: 12, rx: 3, 'stroke-dasharray': '3 3', fill: 'none' }, sp), { stroke: 'var(--muted)' });
  el('text', { x: bx0, y: by + 28, class: 'val' }, sp, rel == null ? 'no potential ET' : `ETa ${Math.round(100 * rel)}% of potential`);
  el('text', { x: bx0, y: by + 43, class: 'lbl' }, sp, `ET deficit −${fmtU(def)}`);
  el('rect', { x: bx0 - 4, y: 64, width: bw + 8, height: 72, fill: 'transparent' }, sp);
  sp.addEventListener('mousemove', ev => showTip(`<div class="tt-h">Crop water stress · ${per}</div><table>
    <tr><td>${swatch(col('eact'))}Actual ETa</td><td class="v">${fmtU(eta)}</td></tr>
    <tr><td>${swatch(col('deficit'))}ET deficit (Epot × Kc − ETa)</td><td class="v">${fmtU(def)}</td></tr>
    <tr><td>Potential crop ET (Epot × Kc), full bar</td><td class="v">${fmtU(pot)}</td></tr>
    <tr><td>Potential evaporation (meteo)</td><td class="v">${fmtU(periodVal(v, 'epot'))}</td></tr></table>
    <div class="muted small">Vegetation colour and height follow ETa / (Epot × Kc).</div>`, ev));
  sp.addEventListener('mouseleave', hideTip);

  // --- arrows
  for (const a of ARROWS) {
    const val = periodVal(v, a.k), w = width(val), pts = a.pts;
    const gA = el('g', { class: 'flux' }, svg);
    if (a.pipe) st(el('path', { d: 'M' + pts.slice(0, 2).map(p => p.join(',')).join('L'), 'stroke-width': w + 8, fill: 'none', 'stroke-linecap': 'round' }, gA), { stroke: 'var(--axis)' });
    if (a.ghost) {
      const gw = width(periodVal(v, a.ghost));
      if (gw > 0) st(el('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), 'stroke-width': gw, fill: 'none', 'stroke-dasharray': '3 3' }, gA), { stroke: col(a.k), opacity: 0.3 });
    }
    if (w === 0) {
      el('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), class: 'zero', fill: 'none', 'stroke-width': 1.2 }, gA);
    } else {
      const [qx, qy] = pts[pts.length - 2], [tx, ty] = pts[pts.length - 1];
      const len = Math.hypot(tx - qx, ty - qy) || 1, ux = (tx - qx) / len, uy = (ty - qy) / len;
      const L = Math.max(10, w * 1.2 + 6), hw = Math.max(7, w * 0.9 + 4);
      const body = pts.slice(0, -1).concat([[tx - ux * L * 0.7, ty - uy * L * 0.7]]);
      const ap = st(el('path', { d: 'M' + body.map(p => p.join(',')).join('L'), 'stroke-width': w, fill: 'none', 'stroke-linejoin': 'round' }, gA), { stroke: col(a.k) });
      if (isEst(a.k)) st(ap, { strokeDasharray: `${Math.max(4, w * 0.6)} ${Math.max(3, w * 0.4)}`, opacity: 0.75 });
      const bx = tx - ux * L, byy = ty - uy * L;
      st(el('polygon', { points: `${tx},${ty} ${bx - uy * hw},${byy + ux * hw} ${bx + uy * hw},${byy - ux * hw}` }, gA), { fill: col(a.k) });
    }
    el('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), 'stroke-width': Math.max(w, 6) + 12, stroke: 'transparent', fill: 'none' }, gA);
    const [lx, ly, an] = a.lab;
    el('text', { x: lx, y: ly, 'text-anchor': an, class: isEst(a.k) ? 'lbl est' : 'lbl' }, gA, fshort(a.k));
    el('text', { x: lx, y: ly + 15, 'text-anchor': an, class: isEst(a.k) ? 'val est' : 'val' }, gA, fmtU(val));
    if (isEst(a.k)) el('text', { x: lx, y: ly + 30, 'text-anchor': an, class: 'est-t' }, gA, '⚠ prelim. estimate');
    if (a.ghost) el('text', { x: lx, y: ly + 30, 'text-anchor': an, class: 'lbl' }, gA, `pot. ${fmtU(periodVal(v, a.ghost))}`);
    gA.addEventListener('mousemove', ev => showTip(`<div class="tt-h">${esc(fname(a.k))}</div>
      ${isEst(a.k) ? `<div class="est-t">⚠ Preliminary estimate, not model output</div><div class="muted small">${esc(owNote())}</div>` : ''}
      <div><span class="muted">column</span> ${esc(FLUX[a.k].col ?? 'estimate')}${perDay() ? ` ÷ ${periodDays()} days${secs() > 1 ? ' × 86400 s' : ''}` : ''}</div>
      <div><span class="muted">${per}</span> <b>${fmtU(val)}</b></div>
      ${a.ghost ? `<div><span class="muted">${esc(fname(a.ghost))}</span> ${fmtU(periodVal(v, a.ghost))}</div>` : ''}
      ${FLUX[a.k].note ? `<div class="muted small">${esc(FLUX[a.k].note)}</div>` : ''}`, ev));
    gA.addEventListener('mouseleave', hideTip);
  }
  $('concept-note').textContent = per;
}

/* ------------------------------------------------------------ balance table */
function balanceTable(v) {
  const row = (k, sign = '') => {
    const x = periodVal(v, k);
    const cls = [Math.abs(x) < 1e-12 ? 'muted' : '', isEst(k) ? 'est-row' : ''].filter(Boolean).join(' ');
    return `<tr${cls ? ` class="${cls}"` : ''}><td>${isEst(k) ? estSwatch(col(k)) : swatch(col(k))}${esc(fname(k))} <span class="muted small">${esc(FLUX[k].col ?? '')}</span></td><td>${sign}${fmt(x)}</td></tr>`;
  };
  const ti = sum(IN.map(k => periodVal(v, k))), to = sum(OUT.map(k => periodVal(v, k)));
  const sto = periodSto(v), pot = periodVal(v, 'epot_crop'), eta = periodVal(v, 'eact');
  const sup = periodVal(v, 'sw_supply'), dis = periodVal(v, 'afvoer'), tot = periodVal(v, 'supply');
  const head = perDay() ? `${unitLbl()} <span class="muted small">(÷ ${periodDays()} d)</span>` : unitLbl();
  $('balance-table').innerHTML = `<table class="bal"><thead><tr><th>Term</th><th>${head}</th></tr></thead><tbody>
    <tr class="zone"><td colspan="2">Soil column (root zone + groundwater zone)</td></tr>
    ${IN.map(k => row(k, '+')).join('')}<tr class="sum"><td>Total in</td><td>${fmt(ti)}</td></tr>
    ${OUT.map(k => row(k, '−')).join('')}<tr class="sum"><td>Total out</td><td>${fmt(to)}</td></tr>
    <tr class="sum"><td>${swatch('var(--c-ds)')}ΔS = in − out</td><td>${sgn(ti - to)}${fmt(ti - to)}</td></tr>
    <tr><td>Storage vs 1 January, start → end${perDay() ? ` <span class="muted small">(${stoLbl()})</span>` : ''}</td><td>${fmt(sto.b, baseUnit())} → ${fmt(sto.e, baseUnit())}</td></tr>
    <tr class="zone"><td colspan="2">Water demand</td></tr>
    ${row('aanvoer_opp')}${row('aanvoer_peil')}
    <tr class="sum"><td>From surface water (irrigation + peil)</td><td>${fmt(sup)}</td></tr>
    ${row('aanvoer_gw')}
    <tr class="sum"><td>Total supply</td><td>${fmt(tot)}</td></tr>
    <tr class="zone"><td colspan="2">Exchange with surface water</td></tr>
    <tr><td>Supplied from it (irrigation + peil)</td><td>${fmt(sup)}</td></tr>
    ${row('afvoer')}
    <tr class="sum"><td>Net discharge (discharge − supply)</td><td>${sgn(dis - sup)}${fmt(dis - sup)}</td></tr>
    ${S.data.open_water?.estimate === false ? `<tr class="zone"><td colspan="2" style="white-space:normal">Open water (model)
      <div class="muted small" style="font-weight:400">${esc(owNote())}</div></td></tr>
    ${row('ow_prec', '+')}${row('ow_evap', '−')}${row('ow_demand')}
    <tr class="sum"><td>${swatch(col('extern'))}${esc(fname('extern'))}</td><td>${fmt(periodVal(v, 'extern'))}</td></tr>
    <tr class="sum"><td>${swatch(col('afvoer_regio'))}${esc(fname('afvoer_regio'))}</td><td>${fmt(periodVal(v, 'afvoer_regio'))}</td></tr>`
    : `<tr class="zone est-row"><td colspan="2" style="white-space:normal">Open water <span class="est-badge">⚠ preliminary estimate</span>
      <div class="muted small" style="font-weight:400">${esc(owNote())}</div></td></tr>
    ${row('ow_prec', '+')}${row('ow_evap', '−')}
    <tr class="est-row"><td>Evaporation surplus E − P</td><td>${sgn(periodVal(v, 'ow_evap') - periodVal(v, 'ow_prec'))}${fmt(periodVal(v, 'ow_evap') - periodVal(v, 'ow_prec'))}</td></tr>
    <tr class="sum est-row"><td>${estSwatch(col('ow_demand'))}Demand for level management, Σ max(0, E − P) per dekade</td><td>${fmt(periodVal(v, 'ow_demand'))}</td></tr>
    <tr class="sum est-row"><td>Net discharge incl. open water (discharge + P − E − supply)</td><td>${sgn(periodVal(v, 'sw_net'))}${fmt(periodVal(v, 'sw_net'))}</td></tr>`}
    <tr class="zone"><td colspan="2">Evapotranspiration</td></tr>
    ${row('epot')}${row('epot_crop')}${row('eact')}
    <tr class="sum"><td>${swatch(col('deficit'))}ET deficit (Epot × Kc − ETa)</td><td>${fmt(pot - eta)}</td></tr>
    <tr><td>ETa / (Epot × Kc)</td><td>${pot > 1e-12 ? Math.round(100 * eta / pot) + '%' : '–'}</td></tr>
    </tbody></table>`;
  $('bal-period').textContent = periodLabel(true);
}

/* --------------------------------------------------------------- region tab */
function renderRegion() {
  const regs = regionsOf(S.sel);
  const v = buildView(regs);
  if (S.sel === ALL) {
    $('region-title').textContent = `All ${regs.length} deelregio's (${isVol() ? 'sum' : 'area-weighted mean'})`;
    $('region-sub').textContent = `${fmtKm2(v.area)} computed · ${sum(regs.map(r => r.n_profiles))} profiles · ${fmtKm2(sum(regs.map(r => r.area_excluded_m2)))} excluded (paved/bare, glasshouses)`;
  } else {
    const r = regs[0];
    $('region-title').textContent = r.nummer == null ? r.naam : `Deelregio ${regionName(r)}`;
    $('region-sub').textContent = `${fmtKm2(r.area_m2)} computed · ${r.n_profiles} profiles · ${fmtKm2(r.area_excluded_m2)} excluded (paved/bare, glasshouses) · ${r.source}`;
  }

  safe('conceptual figure', () => drawConcept(v));
  safe('balance table', () => balanceTable(v));

  const mk = k => ({ key: k, label: fname(k), color: col(k), values: toChart(v.s[k]), est: isEst(k) });
  const lg = (k, pre = '') => ({ label: `${pre}${fname(k)}`, color: col(k), est: isEst(k) });
  const ai = IN.filter(k => active(v, k)), ao = OUT.filter(k => active(v, k));
  const dsS = { label: S.cum ? 'ΔS since 1 January' : 'ΔS', color: 'var(--c-ds)', values: toChart(v.s.ds) };
  legend('lg-bal', [...ai.map(k => ({ label: `+ ${fname(k)}`, color: col(k) })), ...ao.map(k => ({ label: `− ${fname(k)}`, color: col(k) })),
    { label: dsS.label, color: dsS.color, kind: 'dot' }], [...IN, ...OUT].filter(k => !active(v, k)));
  timeChart($('ch-bal'), { pos: ai.map(mk), neg: ao.map(mk), dots: [dsS], height: 270 });

  const DEM = ['aanvoer_opp', 'aanvoer_peil', 'aanvoer_gw', 'ow_demand'];
  const ad = DEM.filter(k => active(v, k));
  legend('lg-dem', ad.map(k => lg(k)), DEM.filter(k => !active(v, k)));
  timeChart($('ch-dem'), { pos: ad.map(mk), height: 230, zero: true });

  const SWI = [...SW_IN, 'ow_evap'], si = SWI.filter(k => active(v, k));
  const net = { label: 'Net discharge (discharge − supply)', color: 'var(--c-ds)', values: toChart(v.s.afvoer_net) };
  const net2 = { label: S.data.open_water?.estimate === false ? 'Discharge out of the region (after the open water)' : 'Net discharge incl. open water (prelim. estimate)',
    color: col('ow_evap'), values: toChart(S.data.open_water?.estimate === false ? v.s.afvoer_regio : v.s.sw_net), dash: true };
  legend('lg-sw', [lg('afvoer', '+ '), lg('ow_prec', '+ '), ...si.map(k => lg(k, '− ')),
    { label: net.label, color: net.color, kind: 'ln' }, { label: net2.label, color: net2.color, kind: 'ln dash' }], SWI.filter(k => !active(v, k)));
  timeChart($('ch-sw'), { pos: [mk('afvoer'), mk('ow_prec')], neg: si.map(mk), lines: [net, net2], height: 260, zero: true });

  const et = [
    { label: fname('epot'), color: col('epot'), values: toChart(v.s.epot), dash: true },
    { label: fname('epot_crop'), color: col('epot_crop'), values: toChart(v.s.epot_crop), dash: true },
    { label: fname('eact'), color: col('eact'), values: toChart(v.s.eact) },
  ];
  const def = { label: fname('deficit'), color: col('deficit'), values: toChart(v.s.deficit) };
  legend('lg-et', [{ ...et[0], kind: 'ln dash' }, { ...et[1], kind: 'ln dash' }, { ...et[2], kind: 'ln' }, def]);
  timeChart($('ch-et'), { lines: et, pos: [def], height: 230 });

  timeChart($('ch-sto'), { lines: [{ label: 'Storage relative to 1 January, end of dekade', color: col('storage'), values: v.s.sto }], zero: true, height: 230, state: true, tipFmt: fmtS });

  safe('LHM comparison', () => lhmCompare(v, regs));
  safe('full balance', renderFull);
  dataTable(v);
}

/* ------------------------------------------------ full water balance (model) */
/* On request: the root zone (zone 1) and groundwater zone (zone 2) of all profiles, with storages, and the open
   water buckets, from the model run (server: POST api/full; in the standalone build already in the data).
   Series in m3 per dekade; mm over the computed land area, as elsewhere in this app. */
const FB = {
  neerslag: { label: 'Precipitation', color: col('neerslag') },
  aanvoer_opp: { label: 'Sprinkling from surface water', color: col('aanvoer_opp') },
  aanvoer_gw: { label: 'Sprinkling from groundwater', color: col('aanvoer_gw') },
  capillaire_opstijging: { label: 'Capillary rise (zone 2 → 1)', color: col('capillaire_opstijging') },
  eta: { label: 'Actual evapotranspiration (ETa)', color: col('eta') },
  percolatie: { label: 'Percolation (zone 1 → 2)', color: col('zone1') },
  kwel: { label: 'Upward seepage (kwel)', color: col('kwel') },
  aanvoer_peil: { label: 'Level management supply (peil)', color: col('aanvoer_peil') },
  wegzijging: { label: 'Downward seepage (wegzijging)', color: col('wegzijging') },
  overstort2: { label: 'Discharge to open water (overflow zone 2)', color: col('overstort2') },
  doorspoeling: { label: 'Flushing supply (doorspoeling)', color: col('doorspoeling') },
  afvoer_spoeling_bypass: { label: 'Flushing bypass to open water', color: col('afvoer_spoeling_bypass') },
};
const Z1_IN = ['neerslag', 'aanvoer_opp', 'aanvoer_gw', 'capillaire_opstijging'], Z1_OUT = ['eta', 'percolatie'];
const Z2_IN = ['percolatie', 'kwel', 'aanvoer_peil'], Z2_OUT = ['capillaire_opstijging', 'wegzijging', 'overstort2'];
const FOW = {
  neerslag: { label: 'Precipitation on open water', color: col('ow_prec') },
  kwel: { label: 'Kwel into open water', color: col('kwel') },
  instroom_land: { label: 'Discharge from the land', color: col('overstort2') },
  extern_in: { label: 'Inlet from outside the region', color: 'var(--c-extern)' },
  verdamping: { label: 'Open water evaporation', color: col('ow_evap') },
  wegzijging: { label: 'Wegzijging from open water', color: col('wegzijging') },
  onttrekking_land: { label: 'Supply to the land (sprinkling sw + peil)', color: col('aanvoer_opp') },
  afvoer: { label: 'Discharge out of the region', color: 'var(--c-afvoer_regio)' },
};
const FOW_IN = ['neerslag', 'kwel', 'instroom_land', 'extern_in'], FOW_OUT = ['verdamping', 'wegzijging', 'onttrekking_land', 'afvoer'];
const zeros = () => new Array(ND).fill(0);
const addTo = (a, b) => { for (let i = 0; i < ND; i++) a[i] += b[i]; return a; };
const isZero = a => a.every(x => Math.abs(x) < 1e-9);

/** Sum the full balance of regions (m3); buckets by class. extern is split: into the bucket, or directly to the land. */
function fullOf(regs) {
  const land = {}, buckets = {};
  let aLand = 0;
  for (const r of regs) {
    const f = r.full;
    aLand += f.area_land_m2;
    for (const [k, a] of Object.entries(f.land)) addTo(land[k] ??= zeros(), a);
    for (const b of f.buckets) {
      const t = buckets[b.klasse] ??= { klasse: b.klasse, area_m2: 0, s: { extern_in: zeros(), extern_direct: zeros() } };
      t.area_m2 += b.area_m2;
      for (const [k, a] of Object.entries(b.series)) if (k !== 'extern') addTo(t.s[k] ??= zeros(), a);
      addTo(b.extern_direct ? t.s.extern_direct : t.s.extern_in, b.series.extern);
    }
  }
  const B = ['peilbeheerd', 'niet peilbeheerd'].map(k => buckets[k]).filter(Boolean)
    .filter(b => b.area_m2 > 0 || Object.values(b.s).some(a => !isZero(a)));
  return { aLand, land, buckets: B };
}

/** Convert a full balance (m3) to the current unit: m3, or mm over the computed land area. */
function fullIn(F) {
  const cv = a => isVol() ? a.slice() : a.map(x => x / F.aLand * 1000);
  const L = Object.fromEntries(Object.entries(F.land).map(([k, a]) => [k, cv(a)]));
  const B = F.buckets.map(b => ({ ...b, s: Object.fromEntries(Object.entries(b.s).map(([k, a]) => [k, cv(a)])) }));
  const ow = k => B.reduce((t, b) => addTo(t, b.s[k] || zeros()), zeros());
  const map = f => L.neerslag.map((_, i) => f(i));
  const R = {   // the region as a whole: exchange with outside the region only
    in: {
      neerslag_land: { label: 'Precipitation on land', color: col('neerslag'), v: L.neerslag },
      neerslag_ow: { label: 'Precipitation on open water', color: col('ow_prec'), v: ow('neerslag'), ow: true },
      kwel_land: { label: 'Kwel on land', color: col('kwel'), v: L.kwel },
      kwel_ow: { label: 'Kwel into open water', color: col('kwel'), v: ow('kwel'), ow: true },
      aanvoer_gw: { label: 'Sprinkling from groundwater', color: col('aanvoer_gw'), v: L.aanvoer_gw },
      doorspoeling: { label: 'Flushing supply (doorspoeling)', color: col('doorspoeling'), v: L.doorspoeling },
      extern: { label: 'Inlet from outside the region (extern)', color: 'var(--c-extern)', v: map(i => ow('extern_in')[i] + ow('extern_direct')[i]) },
    },
    out: {
      eta: { label: 'ETa land', color: col('eta'), v: L.eta },
      verdamping_ow: { label: 'Open water evaporation', color: col('ow_evap'), v: ow('verdamping') },
      wegz_land: { label: 'Wegzijging land', color: col('wegzijging'), v: L.wegzijging },
      wegz_ow: { label: 'Wegzijging open water', color: col('wegzijging'), v: ow('wegzijging'), ow: true },
      afvoer: { label: 'Discharge out of the region', color: 'var(--c-afvoer_regio)', v: ow('afvoer') },
    },
    dsLand: map(i => L.voorraad1_einde[i] - L.voorraad1_begin[i] + L.voorraad2_einde[i] - L.voorraad2_begin[i]),
    dsOw: map(i => (ow('voorraad_eind')[i] || 0) - (ow('voorraad_begin')[i] || 0)),
  };
  // open water part of a term: lighter shade of the land colour
  for (const t of [...Object.values(R.in), ...Object.values(R.out)]) if (t.ow) t.color = `color-mix(in oklab, ${t.color} 55%, var(--surface-1))`;
  R.res = map(i => sum(Object.values(R.in).map(t => t.v[i])) - sum(Object.values(R.out).map(t => t.v[i])) - R.dsLand[i] - R.dsOw[i]);
  return { L, B, R, ow };
}

/* the regions in view whose full balance still has to be fetched; scenario entries carry the request (r.req) */
let fullToken = 0;
async function ensureFull(regs) {
  const need = regs.filter(r => !r.full && !r.fullErr);
  if (!need.length || !S.model) return;
  const tok = ++fullToken;
  $('full-status').textContent = `Computing the full water balance of ${need.length} region${need.length === 1 ? '' : 's'}…`;
  try {
    const base = need.filter(r => !r.req), scen = need.filter(r => r.req);
    const jobs = [];
    if (base.length) jobs.push(api('full', { ...runSettings(), regio: base.map(r => r.regio) }).then(d => base.forEach(r => { r.full = d.full[r.regio]; })));
    for (const r of scen) jobs.push(api('full', r.req).then(d => { r.full = d.full[r.regio]; }));
    await Promise.all(jobs);
  } catch (e) {
    need.forEach(r => { if (!r.full) r.fullErr = e.message; });
  }
  if (tok === fullToken && S.tab === 'region') safe('full balance', renderFull);
}

function renderFull() {
  const regs = regionsOf(S.sel);
  const btn = $('full-btn');
  btn.textContent = S.full ? 'Hide' : 'Show full water balance';
  $('full-body').hidden = true;
  $('full-status').textContent = '';
  if (!S.full) return;
  const missing = regs.filter(r => !r.full);
  if (missing.length) {
    const err = missing.find(r => r.fullErr);
    if (err) { $('full-status').textContent = `Could not compute the full water balance: ${err.fullErr}`; return; }
    if (!S.model) {
      $('full-status').textContent = 'Not available: the summary output holds no zone storages or open water buckets. Start the app with the model (python src/apps/regiobalans_app/serve.py, without --excel).';
      return;
    }
    ensureFull(regs);
    return;
  }
  $('full-body').hidden = false;
  const F = fullOf(regs), { L, B, R } = fullIn(F);
  const pv = a => rateP(sumRange(i => a[i]));
  const [p0, p1] = period();
  const stoV = (a, i) => fmt(a[i], baseUnit());
  const head = perDay() ? `${unitLbl()} <span class="muted small">(÷ ${periodDays()} d)</span>` : unitLbl();
  // tolerance: the data are rounded to 0.1 m3; allow 1 m3 per region and dekade, in the current unit
  const tol = rateP(regs.length * (p1 - p0 + 1) * (isVol() ? 1 : 1000 / F.aLand));
  const resCell = x => { const ok = Math.abs(x) <= tol + 1e-12;
    return `<span class="stat ${ok ? 'ok' : 'bad'}"><span class="ico">${ok ? '✓' : '✗'}</span>${fmt(x)}</span>`; };
  const km2 = a => `${(a / 1e6).toFixed(1)} km²`;
  $('full-sub').innerHTML = `${regs.length === 1 ? esc(regs[0].source) : `Model runs of ${regs.length} regions`} · land ${km2(F.aLand)} computed · open water ${B.map(b => `${esc(b.klasse)} ${km2(b.area_m2)}`).join(', ') || 'none'}.
    ${isVol() ? '' : 'mm = per m² of the computed land area (as in the rest of this tab), also for the open water.'}`;
  document.querySelectorAll('.full-period').forEach(e => { e.textContent = periodLabel(true); });

  // --- land: zone 1 and zone 2
  const row = (k, sign, a = L[k], lbl = FB[k].label, c = FB[k].color) => { const x = pv(a);
    return `<tr${Math.abs(x) < 1e-12 ? ' class="muted"' : ''}><td>${swatch(c)}${esc(lbl)}</td><td>${sign}${fmt(x)}</td></tr>`; };
  const zone = (name, ins, outs, z) => {
    const ti = sum(ins.map(k => pv(L[k]))), to = sum(outs.map(k => pv(L[k])));
    const sb = L[`voorraad${z}_begin`][p0], se = L[`voorraad${z}_einde`][p1];
    return `<tr class="zone"><td colspan="2">${name}</td></tr>
      ${ins.map(k => row(k, '+')).join('')}<tr class="sum"><td>Total in</td><td>${fmt(ti)}</td></tr>
      ${outs.map(k => row(k, '−')).join('')}<tr class="sum"><td>Total out</td><td>${fmt(to)}</td></tr>
      <tr><td>${swatch(col('storage'))}Storage start → end <span class="muted small">(${stoLbl()})</span></td><td>${fmt(sb, baseUnit())} → ${fmt(se, baseUnit())}</td></tr>
      <tr><td>ΔS</td><td>${sgn(se - sb)}${fmt(rateP(se - sb))}</td></tr>
      <tr class="sum"><td>Residual (in − out − ΔS)</td><td>${resCell(pv(L[`residual_zone${z}`]))}</td></tr>`;
  };
  const flush = !isZero(L.doorspoeling) || !isZero(L.afvoer_spoeling_bypass);
  $('full-land').innerHTML = `<table class="bal"><thead><tr><th>Land (${regs.length === 1 ? '' : 'all regions, '}all profiles)</th><th>${head}</th></tr></thead><tbody>
    ${zone('Zone 1 · root zone', Z1_IN, Z1_OUT, 1)}
    ${zone('Zone 2 · groundwater zone', Z2_IN, Z2_OUT, 2)}
    ${flush ? `<tr class="zone"><td colspan="2">Flushing (passes the root zone)</td></tr>${row('doorspoeling', '+')}${row('afvoer_spoeling_bypass', '−')}` : ''}
    <tr class="zone"><td colspan="2">Evapotranspiration</td></tr>
    ${row('epot_x_kc', '', L.epot_x_kc, 'Potential crop ET (Epot × Kc)', col('epot_crop'))}${row('eta', '', L.eta)}
    ${row('tekort_vocht', '', L.tekort_vocht, 'ET deficit: no water left in the root zone', col('deficit'))}
    </tbody></table>`;

  // --- open water: one column per bucket
  const bRow = (k, sign) => `<tr${B.every(b => Math.abs(pv(b.s[k])) < 1e-12) ? ' class="muted"' : ''}><td>${swatch(FOW[k].color)}${esc(FOW[k].label)}</td>${B.map(b => `<td>${sign}${fmt(pv(b.s[k]))}</td>`).join('')}</tr>`;
  const bSum = (ks, lbl) => `<tr class="sum"><td>${lbl}</td>${B.map(b => `<td>${fmt(sum(ks.map(k => pv(b.s[k]))))}</td>`).join('')}</tr>`;
  $('full-ow').innerHTML = !B.length ? '<p class="muted">No open water in this region.</p>'
    : `<table class="bal"><thead><tr><th>Open water (${head})</th>${B.map(b => `<th>${esc(b.klasse)}<div class="muted small">${km2(b.area_m2)}</div></th>`).join('')}</tr></thead><tbody>
    ${FOW_IN.map(k => bRow(k, '+')).join('')}${bSum(FOW_IN, 'Total in')}
    ${FOW_OUT.map(k => bRow(k, '−')).join('')}${bSum(FOW_OUT, 'Total out')}
    <tr><td>${swatch(col('storage'))}Storage start → end <span class="muted small">(${stoLbl()})</span></td>${B.map(b => `<td>${stoV(b.s.voorraad_begin, p0)} → ${stoV(b.s.voorraad_eind, p1)}</td>`).join('')}</tr>
    <tr class="sum"><td>Residual (in − out − ΔS)</td>${B.map(b => `<td>${resCell(pv(b.s.residual))}</td>`).join('')}</tr>
    <tr><td class="muted" style="white-space:normal">Shortage the bucket could not deliver: from outside the region directly to the land (not through the bucket)</td>${B.map(b => `<td class="muted">${fmt(pv(b.s.extern_direct))}</td>`).join('')}</tr>
    <tr><td class="muted">Potential open water evaporation</td>${B.map(b => `<td class="muted">${fmt(pv(b.s.verdamping_pot))}</td>`).join('')}</tr>
    </tbody></table>
    <div class="muted small">The peilbeheerd bucket keeps a constant level: the inlet makes up what it lacks. The niet peilbeheerd bucket has storage; what it cannot deliver comes from outside the region directly.</div>`;

  // --- the region as a whole
  const ins = Object.entries(R.in).filter(([k, t]) => k !== 'doorspoeling' || flush).map(([, t]) => t), outs = Object.values(R.out);
  const rr = (t, sign) => { const x = pv(t.v); return `<tr${Math.abs(x) < 1e-12 ? ' class="muted"' : ''}><td>${swatch(t.color)}${esc(t.label)}</td><td>${sign}${fmt(x)}</td></tr>`; };
  const dl = pv(R.dsLand), dw = pv(R.dsOw);
  const toLand = sum(B.map(b => pv(b.s.onttrekking_land) + pv(b.s.extern_direct)));
  $('full-region').innerHTML = `<table class="bal"><thead><tr><th>Whole region: land + open water</th><th>${head}</th></tr></thead><tbody>
    <tr class="zone"><td colspan="2">In from outside the region</td></tr>${ins.map(t => rr(t, '+')).join('')}
    <tr class="sum"><td>Total in</td><td>${fmt(sum(ins.map(t => pv(t.v))))}</td></tr>
    <tr class="zone"><td colspan="2">Out of the region</td></tr>${outs.map(t => rr(t, '−')).join('')}
    <tr class="sum"><td>Total out</td><td>${fmt(sum(outs.map(t => pv(t.v))))}</td></tr>
    <tr class="zone"><td colspan="2">Storage change</td></tr>
    <tr><td>ΔS land (zone 1 + zone 2)</td><td>${sgn(dl)}${fmt(dl)}</td></tr>
    <tr><td>ΔS open water</td><td>${sgn(dw)}${fmt(dw)}</td></tr>
    <tr class="sum"><td>Residual (in − out − ΔS)</td><td>${resCell(pv(R.res))}</td></tr>
    <tr class="zone"><td colspan="2">Within the region <span class="muted small">(not in the region balance)</span></td></tr>
    <tr><td>${swatch(col('overstort2'))}Land → open water <span class="muted small">overflow zone 2 + flushing bypass</span></td><td>${fmt(pv(L.water_afgevoerd))}</td></tr>
    <tr><td>${swatch(col('aanvoer_opp'))}Surface water → land <span class="muted small">sprinkling sw + peil</span></td><td>${fmt(toLand)}</td></tr>
    </tbody></table>`;

  // --- charts
  const act = a => !isZero(a);
  const ser = (lbl, c, a) => ({ label: lbl, color: c, values: toChart(a) });
  const zoneChart = (id, ins, outs, z) => {
    const ai = ins.filter(k => act(L[k])), ao = outs.filter(k => act(L[k]));
    const ds = L[`voorraad${z}_einde`].map((x, i) => x - L[`voorraad${z}_begin`][i]);
    const dsS = { label: S.cum ? 'ΔS since 1 January' : 'ΔS', color: 'var(--c-ds)', values: toChart(ds) };
    legend(`lg-${id}`, [...ai.map(k => ({ label: `+ ${FB[k].label}`, color: FB[k].color })), ...ao.map(k => ({ label: `− ${FB[k].label}`, color: FB[k].color })),
      { label: dsS.label, color: dsS.color, kind: 'dot' }], [...ins, ...outs].filter(k => !act(L[k])).map(k => FB[k].label));
    timeChart($(`ch-${id}`), { pos: ai.map(k => ser(FB[k].label, FB[k].color, L[k])), neg: ao.map(k => ser(FB[k].label, FB[k].color, L[k])), dots: [dsS], height: 240 });
  };
  zoneChart('z1', Z1_IN, Z1_OUT, 1);
  zoneChart('z2', Z2_IN, Z2_OUT, 2);
  const ri = ins.filter(t => act(t.v)), ro = outs.filter(t => act(t.v));
  const dsR = { label: S.cum ? 'ΔS land + open water since 1 January' : 'ΔS land + open water', color: 'var(--c-ds)', values: toChart(R.dsLand.map((x, i) => x + R.dsOw[i])) };
  legend('lg-freg', [...ri.map(t => ({ label: `+ ${t.label}`, color: t.color })), ...ro.map(t => ({ label: `− ${t.label}`, color: t.color })), { label: dsR.label, color: dsR.color, kind: 'dot' }]);
  timeChart($('ch-freg'), { pos: ri.map(t => ser(t.label, t.color, t.v)), neg: ro.map(t => ser(t.label, t.color, t.v)), dots: [dsR], height: 260 });
  const sto = [
    { label: 'Zone 1 · root zone', color: col('zone1'), values: L.voorraad1_einde },
    { label: 'Zone 2 · groundwater zone', color: col('zone2'), values: L.voorraad2_einde },
    ...B.filter(b => b.area_m2 > 0).map(b => ({ label: `Open water ${b.klasse}`, color: col('ow_evap'), values: b.s.voorraad_eind, dash: b.klasse === 'peilbeheerd' })),
  ];
  legend('lg-fsto', sto.map(s => ({ label: s.label, color: s.color, kind: s.dash ? 'ln dash' : 'ln' })));
  timeChart($('ch-fsto'), { lines: sto, height: 240, state: true, tipFmt: fmtS, zero: true });
}

/* ------------------------------------------------- comparison with LHM demand */
const lhmNote = () => S.data?.lhm?.note ?? '';
function lhmCompare(v, regs) {
  const card = $('lhm-card');
  card.hidden = !S.data.lhm;
  if (!S.data.lhm) return;
  const miss = regs.filter(r => !r.lhm);
  $('lhm-sub').textContent = `${S.data.lhm.source}.${miss.length ? ` No LHM data for ${miss.map(r => r.nummer).join(', ')} (counted as 0).` : ''}`
    + ` ${isVol() ? '' : 'mm = LHM volume per m² of the computed area of the model, so the volumes compare.'}`;
  document.querySelectorAll('.lhm-period').forEach(e => { e.textContent = periodLabel(true); });
  const pv = k => periodVal(v, k);
  const ratio = (a, b) => Math.abs(b) > 1e-9 ? `${Math.round(100 * a / b)}%` : '–';
  const line = (lbl, a, b, cls = '', est = false) => `<tr class="${cls}${est ? ' est-row' : ''}"><td>${lbl}</td><td>${a == null ? '<span class="muted">–</span>' : fmt(a)}</td>
    <td>${b == null ? '<span class="muted">–</span>' : fmt(b)}</td><td>${a == null || b == null ? '' : sgn(a - b) + fmt(a - b)}</td><td>${a == null || b == null ? '' : ratio(a, b)}</td></tr>`;
  const head = perDay() ? `${unitLbl()} <span class="muted small">(÷ ${periodDays()} d)</span>` : unitLbl();
  $('lhm-table').innerHTML = `<table class="bal cmp"><thead><tr><th>Demand (${head})</th><th>Model</th><th>LHM</th><th>Model − LHM</th><th>Model / LHM</th></tr></thead><tbody>
    ${line(`${swatch(col('aanvoer_opp'))}Sprinkling from surface water <span class="muted small">Aanvoer opp · vraag_beregening</span>`, pv('rdv_beregening'), pv('lhm_beregening'))}
    ${line(`${swatch(col('aanvoer_peil'))}Level management <span class="muted small">peil + open water* · vraag_peilbeheer (net)</span>`, pv('rdv_peilbeheer'), pv('lhm_peilbeheer'), '', true)}
    ${line('<span class="indent">peil supply to the groundwater zone (Aanvoer peil)</span>', pv('aanvoer_peil'), null, 'muted')}
    ${line('<span class="indent">open water demand max(0, E − P)*</span>', pv('ow_demand'), null, 'muted', true)}
    ${line(`${swatch(col('lhm_doorspoeling'))}Flushing <span class="muted small">not in the summary output · vraag_doorspoeling</span>`, null, pv('lhm_doorspoeling'))}
    ${line('<b>Total demand on surface water</b> <span class="muted small">vraag_Totaal</span>', pv('rdv_totaal'), pv('lhm_totaal'), 'sum', true)}
    ${line(`${swatch(col('aanvoer_gw'))}Sprinkling from groundwater <span class="muted small">not a surface water demand in LHM</span>`, pv('aanvoer_gw'), null, 'muted')}
    </tbody></table>`;

  const c = S.lhmCat, cat = LHM_CATS[c];
  const bars = cat.rdv.filter(k => active(v, k)).map(k => ({ label: `Model: ${fname(k)}`, color: col(k), values: toChart(v.s[k]), est: isEst(k) }));
  const ref = { label: fname('lhm_' + c), color: 'var(--c-lhm)', values: toChart(v.s['lhm_' + c]) };
  const tot = { label: `Model: ${fname('rdv_' + c)}`, color: 'var(--c-ds)', values: toChart(v.s['rdv_' + c]), dash: true };
  legend('lg-lhm', [...bars, { label: ref.label, color: ref.color, kind: 'ln' }, ...(bars.length > 1 ? [{ label: 'Model: sum', color: tot.color, kind: 'ln dash' }] : [])],
    c === 'doorspoeling' ? ['rdv_doorspoeling'] : cat.rdv.filter(k => !active(v, k)));
  timeChart($('ch-lhm'), { pos: bars, lines: [ref, ...(bars.length > 1 ? [{ ...tot, label: 'Model: sum' }] : [])], height: 250, zero: true });
}

/* per deelregio: model and LHM side by side for the chosen category */
function lhmCompareRegions() {
  const card = $('lhm-cmp-card');
  card.hidden = !S.data.lhm;
  if (!S.data.lhm) return;
  const c = S.lhmCat;
  $('lhm-cmp-title').textContent = `${LHM_CATS[c].label} demand per deelregio: model and LHM · ${periodLabel(true)}`;
  const mainCol = { totaal: col('sw_supply'), beregening: col('aanvoer_opp'), peilbeheer: col('aanvoer_peil'), doorspoeling: col('lhm_doorspoeling') }[c];
  const rows = S.regions.map(r => ({ r, a: regionValue(r, 'rdv_' + c), b: regionValue(r, 'lhm_' + c) })).sort((x, y) => Math.max(y.a, y.b) - Math.max(x.a, x.b));
  const tip = (r, a, b) => `<div class="tt-h">${esc(regionName(r))}</div><table>
    <tr><td>${swatch(mainCol)}Model</td><td class="v">${fmtU(a)}</td></tr><tr><td>${swatch('var(--c-lhm)')}LHM</td><td class="v">${fmtU(b)}</td></tr>
    <tr><td>Model − LHM</td><td class="v">${sgn(a - b)}${fmtU(a - b)}</td></tr></table><div class="muted small">${esc(periodLabel(true))} · click to open</div>`;
  const items = rows.flatMap(({ r, a, b }) => {
    const open = () => { selectRegion(rkey(r)); setTab('region'); };
    return [{ label: `${r.nummer} · ${r.naam} · model`, value: a, color: mainCol, sel: S.sel === r.nummer, tip: tip(r, a, b), onClick: open },
      { label: 'LHM', value: b, color: 'var(--c-lhm)', sel: S.sel === r.nummer, tip: tip(r, a, b), onClick: open }];
  });
  hbarChart($('ch-lhm-cmp'), items, { labelW: 300, rowH: 16 });
}

const TABLE_COLS = ['prec', 'aanvoer_opp', 'aanvoer_gw', 'aanvoer_peil', 'kwel', 'eact', 'afvoer', 'wegz', 'ds', 'sto',
  'epot', 'epot_crop', 'deficit', 'sw_supply', 'supply', 'afvoer_net', 'ow_prec', 'ow_evap', 'ow_demand', 'sw_net',
  'lhm_beregening', 'lhm_peilbeheer', 'lhm_doorspoeling', 'lhm_totaal'];
function dataRows(v) {
  // per dekade; in mm/d the fluxes (not the storage) are divided by the days of the dekade
  const conv = (c, x, i) => perDay() && c !== 'sto' ? x / (NDAYS[i] * secs()) : x;
  return v.s.prec.map((_, i) => [i + 1, dekLabel(i + 1), NDAYS[i], ...TABLE_COLS.map(c => conv(c, v.s[c][i], i))]);
}
function dataTable(v) {
  const hdr = ['dekade', 'period', 'days', ...TABLE_COLS.map(c => c === 'sto' ? `storage vs 1 Jan (${stoLbl()})` : fshort(c))];
  const estCol = j => j >= 3 && isEst(TABLE_COLS[j - 3]);
  $('data-table').innerHTML = `<table class="dt"><thead><tr>${hdr.map((h, j) => `<th class="${estCol(j) ? 'est-col' : ''}" title="${estCol(j) ? 'Preliminary estimate, not model output' : ''}">${esc(h)}</th>`).join('')}</tr></thead><tbody>`
    + dataRows(v).map(r => `<tr data-d="${r[0]}"><td>${r[0]}</td><td class="l">${r[1]}</td><td>${r[2]}</td>${r.slice(3).map((x, j) => `<td class="${isEst(TABLE_COLS[j]) ? 'est-col' : ''}">${fmt(x, TABLE_COLS[j] === 'sto' ? baseUnit() : S.unit)}</td>`).join('')}</tr>`).join('')
    + '</tbody></table>';
  $('data-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { S.year = false; $('year-mode').checked = false; setDek(+tr.dataset.d); });
}
function downloadCSV(name, header, rows) {
  const q = x => typeof x === 'string' && /[",;\n]/.test(x) ? `"${x.replace(/"/g, '""')}"` : x;
  const csv = [header, ...rows].map(r => r.map(q).join(',')).join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const unitSfx = () => ({ mm: 'mm', m3: 'm3', mmd: 'mm_d', m3s: 'm3_s' })[S.unit];
function regionCSV() {
  const v = buildView(regionsOf(S.sel));
  const hdr = ['dekade', 'period', 'days', ...TABLE_COLS.map(c => c === 'sto' ? `storage_vs_1jan_${baseUnit()}` : `${c}${isEst(c) ? '_PRELIM_ESTIMATE' : ''}_${unitSfx()}`)];
  const tag = S.sel === ALL ? 'alle_regios' : `Deelregio${S.sel}`;
  downloadCSV(`regiobalans_${S.scen}_${tag}_${unitSfx()}.csv`, hdr, dataRows(v).map(r => r.map(x => typeof x === 'number' ? +x.toPrecision(10) : x)));
}

/* -------------------------------------------------------------- compare tab */
const CMP_COLS = [...IN, ...OUT, 'ds', 'sw_supply', 'supply', 'afvoer_net', 'epot_crop', 'deficit', 'ow_prec', 'ow_evap', 'ow_demand', 'sw_net',
  'rdv_totaal', 'lhm_totaal', 'lhm_beregening', 'lhm_peilbeheer', 'lhm_doorspoeling'];
function cmpRows() {
  return S.regions.map(r => ({ r, v: CMP_COLS.map(k => regionValue(r, k)) }));
}
function renderCompare() {
  const k = S.cmpVar;
  $('cmp-title').textContent = `${isEst(k) ? '⚠ ' : ''}${fname(k)} per deelregio · ${periodLabel(true)}`;
  $('cmp-period').textContent = periodLabel(true);
  const items = S.regions.map(r => ({ r, value: regionValue(r, k) })).sort((a, b) => b.value - a.value).map(({ r, value }) => ({
    label: `${r.nummer} · ${r.naam}`, value, color: FLUX[k].signed ? (value < 0 ? 'var(--c-wegzijging)' : col('storage')) : col(k), sel: S.sel === r.nummer,
    tip: `<div class="tt-h">${esc(regionName(r))}</div><div>${esc(fname(k))}: <b>${fmtU(value)}</b></div><div class="muted small">${esc(periodLabel(true))} · click to open</div>`,
    onClick: () => { selectRegion(r.nummer); setTab('region'); },
  }));
  hbarChart($('ch-compare'), items, { labelW: 300 });
  safe('LHM per region', lhmCompareRegions);

  const rows = cmpRows();
  const all = buildView(S.regions);
  const sk = S.sortCmp;
  if (sk.k != null) rows.sort((a, b) => sk.dir * (a.v[sk.k] - b.v[sk.k]));
  const th = CMP_COLS.map((c, j) => `<th class="sort${isEst(c) ? ' est-col' : ''}" data-j="${j}" title="${esc(fname(c))}">${esc(fshort(c))}${sk.k === j ? (sk.dir < 0 ? ' ▼' : ' ▲') : ''}</th>`).join('');
  $('cmp-table').innerHTML = `<table class="dt"><thead><tr><th>Deelregio</th><th>km²</th>${th}</tr></thead><tbody>`
    + rows.map(({ r, v }) => `<tr class="${S.sel === r.nummer ? 'sel' : ''}" data-n="${r.nummer}"><td class="l">${esc(regionName(r))}</td><td>${Math.round(r.area_m2 / 1e6)}</td>${v.map((x, j) => `<td class="${isEst(CMP_COLS[j]) ? 'est-col' : ''}">${fmt(x)}</td>`).join('')}</tr>`).join('')
    + `<tr class="sel"><td class="l">All regions</td><td>${Math.round(all.area / 1e6)}</td>${CMP_COLS.map(c => `<td>${fmt(periodVal(all, c))}</td>`).join('')}</tr>`
    + '</tbody></table>';
  $('cmp-table').querySelectorAll('th.sort').forEach(h => h.onclick = () => {
    const j = +h.dataset.j;
    S.sortCmp = { k: j, dir: S.sortCmp.k === j ? -S.sortCmp.dir : -1 };
    renderCompare();
  });
  $('cmp-table').querySelectorAll('tbody tr[data-n]').forEach(tr => tr.onclick = () => { selectRegion(+tr.dataset.n); setTab('region'); });
}
function compareCSV() {
  const p = period();
  const hdr = ['nummer', 'deelregio', 'area_computed_m2', ...CMP_COLS.map(c => `${c}${isEst(c) ? '_PRELIM_ESTIMATE' : ''}_${unitSfx()}`)];
  downloadCSV(`regiobalans_${S.scen}_regios_dekade${p[0] + 1}-${p[1] + 1}_${unitSfx()}.csv`, hdr,
    cmpRows().map(({ r, v }) => [r.nummer, r.naam, r.area_m2, ...v.map(x => +x.toPrecision(10))]));
}

/* ------------------------------------------------------------- profiles tab */
const profilesOfSel = () => regionsOf(S.sel).flatMap(r => r.profiles.map(p => ({ ...p, regio: r })));
function resetFilters() {
  const profs = profilesOfSel();
  for (const f of ['bodemtype', 'landgebruik', 'beheer']) {
    const vals = [...new Set(profs.map(p => p[f]))].sort();
    $('f-' + f).innerHTML = `<option value="">All</option>` + vals.map(x => `<option>${esc(x)}</option>`).join('');
    S.filters[f] = '';
  }
  S.prof = null;
}
const filteredProfiles = () => profilesOfSel().filter(p => Object.entries(S.filters).every(([k, x]) => !x || p[k] === x));
/* aggregate profiles: mm area-weighted over the profiles' area, m3 summed */
function profView(profs) {
  const A = sum(profs.map(p => p.area_m2)), v = { area: A, s: { aanvoer: new Array(ND).fill(0), afvoer: new Array(ND).fill(0) } };
  for (const p of profs) for (let i = 0; i < ND; i++) { v.s.aanvoer[i] += p.aanvoer[i] * p.area_m2; v.s.afvoer[i] += p.afvoer[i] * p.area_m2; }
  for (const k of ['aanvoer', 'afvoer']) v.s[k] = v.s[k].map(x => isVol() ? x / 1000 : (A ? x / A : 0));
  v.s.net = v.s.afvoer.map((x, i) => x - v.s.aanvoer[i]);
  return v;
}
function renderProfiles() {
  const all = filteredProfiles();
  const regLbl = S.sel === ALL ? "all deelregio's" : `deelregio ${regionName(regionsOf(S.sel)[0])}`;
  $('prof-title').textContent = `Profiles of ${regLbl}`;
  const one = S.prof && all.find(p => p.id === S.prof);
  const sel = one ? [one] : all;
  $('prof-sel').textContent = one ? `Showing one profile (${(one.area_m2 / 1e4).toFixed(1)} ha)` : `${all.length} profiles · ${fmtKm2(sum(all.map(p => p.area_m2)))}`;
  document.querySelectorAll('.prd-lbl').forEach(e => { e.textContent = periodLabel(true); });
  $('prof-ch-title').textContent = `Supply and discharge ${S.cum ? 'cumulative from 1 January' : 'per dekade'} · ${one ? one.id.split('|').slice(2).join(' · ') : (isVol() ? 'sum of the selection' : 'area-weighted mean of the selection')}`;
  if (!sel.length) { $('ch-prof').innerHTML = '<p class="muted">No profiles match the filter.</p>'; $('prof-table').innerHTML = ''; $('ch-lu').innerHTML = ''; $('ch-mg').innerHTML = ''; return; }
  const v = profView(sel);
  const sup = { label: 'Supply (irrigation + peil)', color: col('sw_supply'), values: toChart(v.s.aanvoer) };
  const dis = { label: fname('afvoer'), color: col('afvoer'), values: toChart(v.s.afvoer) };
  const net = { label: 'Net discharge', color: 'var(--c-ds)', values: toChart(v.s.net) };
  legend('lg-prof', [{ label: `+ ${dis.label}`, color: dis.color }, { label: `− ${sup.label}`, color: sup.color }, { label: net.label, color: net.color, kind: 'ln' }]);
  timeChart($('ch-prof'), { pos: [dis], neg: [sup], lines: [net], height: 230, zero: true });

  // per group: mm = area-weighted mean over the group (intensity), m3 = sum
  const pv = p => ({ a: rateP(sumRange(i => p.aanvoer[i])), f: rateP(sumRange(i => p.afvoer[i])) });
  const vals = new Map(all.map(p => [p, pv(p)]));
  const toU = (mm, A) => isVol() ? mm * A / 1000 : mm;
  const group = (f, host) => {
    const gs = new Map();
    for (const p of all) {
      const g = gs.get(p[f]) || { A: 0, x: 0 };
      g.A += p.area_m2; g.x += vals.get(p).a * p.area_m2;
      gs.set(p[f], g);
    }
    const items = [...gs].map(([name, g]) => ({ name, A: g.A, value: isVol() ? g.x / 1000 : g.x / g.A }))
      .sort((a, b) => b.value - a.value).map(d => ({
        label: d.name, value: d.value, color: col('sw_supply'),
        tip: `<div class="tt-h">${esc(d.name)}</div><div>Supply: <b>${fmtU(d.value)}</b></div><div class="muted small">${fmtKm2(d.A)} · ${isVol() ? 'sum' : 'area-weighted mean'} · click to filter</div>`,
        onClick: () => { S.filters[f] = S.filters[f] === d.name ? '' : d.name; $('f-' + f).value = S.filters[f]; S.prof = null; renderProfiles(); },
      }));
    hbarChart(host, items, { labelW: 190, rowH: 20 });
  };
  group('landgebruik', $('ch-lu'));
  group('beheer', $('ch-mg'));

  const cols = [['area', 'ha'], ['supply', 'Supply'], ['discharge', 'Discharge'], ['net', 'Net discharge']];
  const rows = all.map(p => {
    const x = vals.get(p);
    return { p, v: { area: p.area_m2 / 1e4, supply: toU(x.a, p.area_m2), discharge: toU(x.f, p.area_m2), net: toU(x.f - x.a, p.area_m2) } };
  });
  const sk = S.sortProf;
  rows.sort((a, b) => sk.dir * (a.v[sk.k] - b.v[sk.k]));
  S.profRows = rows;
  const showReg = S.sel === ALL;
  $('prof-table').innerHTML = `<table class="dt"><thead><tr>${showReg ? '<th>Deelregio</th>' : ''}<th>Soil type</th><th>Land use</th><th>Management</th>`
    + cols.map(([k, l]) => `<th class="sort" data-k="${k}">${l}${sk.k === k ? (sk.dir < 0 ? ' ▼' : ' ▲') : ''}</th>`).join('') + '</tr></thead><tbody>'
    + rows.map(({ p, v }) => `<tr class="${S.prof === p.id ? 'sel' : ''}" data-id="${esc(p.id)}">${showReg ? `<td>${p.regio.nummer}</td>` : ''}<td class="l">${esc(p.bodemtype)}</td><td class="l">${esc(p.landgebruik)}</td><td class="l">${esc(p.beheer)}</td>
      <td>${v.area.toFixed(1)}</td><td>${fmt(v.supply)}</td><td>${fmt(v.discharge)}</td><td>${sgn(v.net)}${fmt(v.net)}</td></tr>`).join('')
    + '</tbody></table>';
  $('prof-table').querySelectorAll('th.sort').forEach(h => h.onclick = () => {
    const k = h.dataset.k;
    S.sortProf = { k, dir: S.sortProf.k === k ? -S.sortProf.dir : -1 };
    renderProfiles();
  });
  $('prof-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { S.prof = S.prof === tr.dataset.id ? null : tr.dataset.id; renderProfiles(); });
}
function profilesCSV() {
  const rows = S.profRows || [];
  downloadCSV(`regiobalans_${S.scen}_profielen_${unitSfx()}.csv`, ['profiel', 'bodemtype', 'landgebruik', 'beheer', 'area_ha', `supply_${unitSfx()}`, `discharge_${unitSfx()}`, `net_discharge_${unitSfx()}`],
    rows.map(({ p, v }) => [p.id, p.bodemtype, p.landgebruik, p.beheer, v.area, ...['supply', 'discharge', 'net'].map(k => +v[k].toPrecision(10))]));
}

/* --------------------------------------------------------------- checks tab */
function renderChecks() {
  const names = [...new Set(S.regions.flatMap(r => r.checks.map(c => c.name)))];
  $('checks-table').innerHTML = `<table class="dt"><thead><tr><th>Deelregio</th><th>Profiles</th><th title="Informational: storage change of the soil column over the year">ΔS year (mm)</th>`
    + names.map((n, j) => `<th title="${esc(n)}">${j + 1}</th>`).join('') + '</tr></thead><tbody>'
    + S.regions.map(r => {
      const ds = sum(buildView([r], 'mm').s.ds);
      return `<tr data-n="${esc(rkey(r))}"><td class="l">${esc(regionName(r))}</td><td>${r.n_profiles}</td><td>${sgn(ds)}${ds.toFixed(1)}</td>`
        + names.map(n => {
          const c = r.checks.find(q => q.name === n);
          return c ? `<td class="${c.ok ? 'ok' : 'bad'}" title="${esc(n)}: ${esc(c.detail)}"><span class="stat"><span class="ico">${c.ok ? '✓' : '✗'}</span>${esc(c.detail)}</span></td>` : '<td>–</td>';
        }).join('') + '</tr>';
    }).join('') + '</tbody></table>'
    + `<ul class="checks small">${names.map((n, j) => `<li style="grid-template-columns:24px 1fr"><b>${j + 1}</b><span>${esc(n)}</span></li>`).join('')}</ul>`;
  $('checks-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { selectRegion(parseKey(tr.dataset.n)); setTab('region'); });
}

/* ============================================================ model mode */
/* served by serve.py: the server runs the model (api/options, api/regions, api/landuse, api/apply, api/scenario) */
const API = '/api/';
async function getOptions() {
  if (window.RB_DATA || new URLSearchParams(location.search).get('data')) return null;
  try {
    const r = await fetch(API + 'options');
    if (!r.ok) return null;
    const o = await r.json();
    return Array.isArray(o.regions) && Array.isArray(o.land_uses) ? o : null;
  } catch { return null; }
}
async function api(path, body) {
  const init = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  const r = await fetch(API + path, init);
  const j = await r.json().catch(() => ({ error: `${r.status} ${r.statusText}` }));
  if (!r.ok) throw new Error(j.error || `${r.status} ${r.statusText}`);
  return j;
}
const regionNumber = name => { const m = String(name).match(/(\d+)\s*$/); return m ? +m[1] : null; };
const keyOfRegio = name => regionNumber(name) ?? name;
const regioOfKey = k => (S.model.regions.find(o => keyOfRegio(o.region) === k) || {}).region;
const yearSel = () => $('run-year').value;
const hasYears = regio => !!(S.model.regions.find(o => o.region === regio) || {}).years;
const runSettings = () => ({ jaar: yearSel() ? +yearSel() : null, afregeling: $('run-afr').checked ? 1 : 0 });
const runQuery = () => `jaar=${yearSel()}&afregeling=${$('run-afr').checked ? 1 : 0}`;
const regionOrder = (a, b) => (a.scenario === b.scenario ? 0 : a.scenario === 'baseline' ? -1 : 1)
  || ((a.nummer ?? 1e9) - (b.nummer ?? 1e9)) || String(a.regio).localeCompare(b.regio);

async function initModel() {
  document.querySelectorAll('.model-only').forEach(e => { e.hidden = false; });
  $('run-year').innerHTML = `<option value="">${S.model.template_year} (template)</option>` + S.model.years.map(y => `<option>${y}</option>`).join('');
  $('run-afr').checked = !!S.model.afregeling;
  $('scenario').onchange = () => setScenario($('scenario').value);
  const q = new URLSearchParams(location.search);
  S.sel = q.get('regio') ? parseKey(q.get('regio')) : 17;
  if (!regioOfKey(S.sel)) S.sel = 17;
  const h = location.hash.slice(1);
  setTab(['change', 'region', 'compare', 'profiles', 'checks'].includes(h) ? h : 'change', false);
  wireControls();
  wireChange();
  const reload = () => { S.chg.preview = null; loadModelData(); };
  $('run-year').onchange = reload;
  $('run-afr').onchange = reload;
  await loadModelData();
}

/* load the baseline of the selected region first, then the other regions (for the map and the compare tab) */
let loadToken = 0;
async function loadModelData() {
  const tok = ++loadToken;
  let first = regioOfKey(S.sel) || 'Deelregio17';
  if (yearSel() && !hasYears(first)) { first = 'Deelregio17'; S.sel = 17; }
  $('dataset-meta').textContent = `Running the model for ${first}…`;
  document.body.classList.add('busy');
  try {
    const d = await api(`regions?${runQuery()}&regio=${encodeURIComponent(first)}`);
    if (tok !== loadToken) return;
    S.data = { ...d, regions: d.regions };
    S.views = {};
    setYear(S.data.year);
    setupData();
    S.loadingAll = true;
    fillScenarios(); $('scenario').value = 'baseline';
    setScenario('baseline');
    if (S.chg.result) runScenario();   // settings changed: run the scenario again
  } catch (e) {
    if (tok === loadToken) $('dataset-meta').textContent = `Model run failed: ${e.message}`;
    return;
  } finally {
    if (tok === loadToken) document.body.classList.remove('busy');
  }
  const others = S.model.regions.map(o => o.region).filter(r => r !== first && (!yearSel() || hasYears(r)));
  try {
    const d = await api(`regions?${runQuery()}&regio=${others.map(encodeURIComponent).join(',')}`);
    if (tok !== loadToken) return;
    const have = new Set(S.data.regions.map(r => `${r.scenario}:${r.regio}`));
    S.data.regions = [...S.data.regions, ...d.regions.filter(r => !have.has(`${r.scenario}:${r.regio}`))].sort(regionOrder);
  } catch (e) {
    console.error('other regions', e);
  } finally {
    if (tok === loadToken) { S.loadingAll = false; S.views = {}; setScenario($('scenario').value || 'baseline'); }
  }
}

/* ===================================================== land use change tab */
const FORMS = () => S.model.forms;   // niet beheerd, niet beheerd + peil, beregend_opp, + peil, beregend_gw, + peil
const F_PEIL = [1, 3, 5], F_SPR = [2, 3, 4, 5], F_GW = [4, 5];
const sprinklable = lu => (S.model.land_uses.find(x => x.landgebruik === lu) || {}).rekenwijze === 'bodemprofiel';
const pct = x => x == null || !Number.isFinite(x) ? '–' : `${Math.round(100 * x)}%`;
const km2 = a => `${(a / 1e6).toLocaleString('en-US', { maximumFractionDigits: a < 1e7 ? 2 : 1 })} km²`;
function sharesOf(a) {
  const t = sum(a);
  if (t <= 0) return null;
  const spr = sum(F_SPR.map(i => a[i]));
  return { area: t, peil: sum(F_PEIL.map(i => a[i])) / t, sprinkled: spr / t, groundwater: spr > 0 ? sum(F_GW.map(i => a[i])) / spr : 0 };
}
/* area per form of a land use in a wide table (soil '' = all soil types) */
function formsOf(wide, lu, soil = '') {
  const a = new Array(6).fill(0);
  for (const r of wide || []) if (r.landgebruik === lu && (!soil || r.bodemtype === soil)) r.area.forEach((x, i) => { a[i] += x; });
  return a;
}
const curRegio = () => S.sel === ALL ? null : regioOfKey(S.sel);
const luBase = () => S.lu[curRegio()];
const changeBody = () => ({ regio: curRegio(), ...runSettings(), changes: S.chg.list.map(c => {
  const o = { soil: c.soil, from: c.from, to: c.to, share: c.share, management: c.management };
  if (c.management === 'custom') Object.assign(o, { sprinkled: c.sprinkled, groundwater: c.groundwater, peil: c.peil });
  return o;
}) });

async function ensureLanduse(regio) {
  if (S.lu[regio]) return S.lu[regio];
  const d = await api(`landuse?regio=${encodeURIComponent(regio)}`);
  S.lu[regio] = d.wide;
  return d.wide;
}

function newChange() {
  const base = luBase();
  const byArea = [...new Set(base.map(r => r.landgebruik))].map(lu => [lu, sum(formsOf(base, lu))]).sort((a, b) => b[1] - a[1]);
  const from = byArea.find(([lu]) => sprinklable(lu))?.[0] || byArea[0][0];
  const to = S.model.land_uses.some(x => x.landgebruik === 'Natuurgrasland') && from !== 'Natuurgrasland' ? 'Natuurgrasland' : from;
  return { soil: '', from, to, share: 0.5, management: 'target', sprinkled: 0, groundwater: 0, peil: 0 };
}
/* the current shares of the new land use (implicit management), on the soil type or else the region */
function targetShares(c) {
  const base = luBase();
  return sharesOf(formsOf(base, c.to, c.soil)) || sharesOf(formsOf(base, c.to));
}
function changeInfo(c) {
  const base = luBase(), A = sum(formsOf(base, c.from, c.soil)) * c.share;
  const where = c.soil ? `on ${c.soil}` : 'in the region';
  let mg;
  if (c.management === 'keep') {
    const s = sharesOf(formsOf(base, c.from, c.soil));
    mg = s ? `keeps its management: ${pct(s.sprinkled)} sprinkled${s.sprinkled > 0 ? ` (${pct(s.groundwater)} of it from groundwater)` : ''}, ${pct(s.peil)} level management` : '';
  } else if (c.management === 'custom') {
    mg = `${pct(c.sprinkled)} sprinkled${c.sprinkled > 0 ? ` (${pct(c.groundwater)} of it from groundwater)` : ''}, ${pct(c.peil)} level management`;
  } else {
    const s = targetShares(c);
    mg = s ? `like ${c.to} now${sharesOf(formsOf(base, c.to, c.soil)) ? '' : ' (region average: none on this soil type)'}: ${pct(s.sprinkled)} sprinkled${s.sprinkled > 0 ? ` (${pct(s.groundwater)} of it from groundwater)` : ''}, ${pct(s.peil)} level management`
      : `${c.to} does not occur in this region: the area keeps its level management, without sprinkling`;
  }
  if (!sprinklable(c.to) && c.management !== 'target') mg += ` (${c.to} is never sprinkled)`;
  return `Moves <b>${km2(A)}</b> ${esc(c.from)} ${esc(where)}${c.from === c.to ? ' (management change only)' : ''} · ${esc(mg)}`;
}

function renderChangeList() {
  const base = luBase(), soils = [...new Set(base.map(r => r.bodemtype))];
  const present = new Set(base.filter(r => sum(r.area) > 0).map(r => r.landgebruik));
  const lus = S.model.land_uses.map(x => x.landgebruik);
  const opt = (v, cur, lbl = v) => `<option value="${esc(v)}"${v === cur ? ' selected' : ''}>${esc(lbl)}</option>`;
  const num = (i, k, v, lbl, title) => `<label class="ctl" title="${esc(title)}">${lbl}<input type="number" min="0" max="100" step="1" data-i="${i}" data-k="${k}" value="${Math.round(100 * v * 10) / 10}"></label>`;
  $('chg-list').innerHTML = S.chg.list.length ? S.chg.list.map((c, i) => `<div class="chg" data-i="${i}">
    <div class="row">
      <span class="n">${i + 1}</span>
      <label class="ctl">Soil type<select data-i="${i}" data-k="soil">${opt('', c.soil, 'All soil types')}${soils.map(s => opt(s, c.soil)).join('')}</select></label>
      <label class="ctl">From<select data-i="${i}" data-k="from">${lus.filter(lu => present.has(lu) || lu === c.from).map(lu => opt(lu, c.from)).join('')}</select></label>
      <span class="arrow">→</span>
      <label class="ctl">To<select data-i="${i}" data-k="to">${lus.map(lu => opt(lu, c.to)).join('')}</select></label>
      ${num(i, 'share', c.share, 'Share %', 'Share of the baseline area of the first land use that changes')}
      <label class="ctl">Management<select data-i="${i}" data-k="management">${opt('target', c.management, 'Like the new land use')}${opt('keep', c.management, 'Keep current')}${opt('custom', c.management, 'Set explicitly')}</select></label>
      <button class="btn small del" data-del="${i}" title="Remove this change">✕</button>
    </div>
    ${c.management === 'custom' ? `<div class="custom">
      ${num(i, 'sprinkled', c.sprinkled, 'Sprinkled %', 'Share of the moved area that is sprinkled')}
      ${num(i, 'groundwater', c.groundwater, '…from groundwater %', 'Share of the sprinkled area sprinkled from groundwater (the rest from surface water)')}
      ${num(i, 'peil', c.peil, 'Level management %', 'Share of the moved area with level management (peil): its groundwater zone is topped up from the open water')}
    </div>` : ''}
    <div class="info" id="chg-info-${i}">${changeInfo(c)}</div>
  </div>`).join('') : '<p class="muted">No changes yet: the scenario equals the baseline. Add a change to start.</p>';
  $('chg-list').querySelectorAll('select').forEach(e => e.onchange = () => {
    const c = S.chg.list[+e.dataset.i], k = e.dataset.k;
    c[k] = e.value;
    if (k === 'management' && e.value === 'custom') {   // start from the current shares of the new land use
      const s = targetShares(c) || sharesOf(formsOf(luBase(), c.from, c.soil)) || { sprinkled: 0, groundwater: 0, peil: 0 };
      Object.assign(c, { sprinkled: sprinklable(c.to) ? s.sprinkled : 0, groundwater: s.groundwater, peil: s.peil });
    }
    changed(true);
  });
  $('chg-list').querySelectorAll('input[type=number]').forEach(e => e.oninput = () => {
    const c = S.chg.list[+e.dataset.i];
    const v = Math.max(0, Math.min(100, +e.value || 0));
    c[e.dataset.k] = v / 100;
    $(`chg-info-${e.dataset.i}`).innerHTML = changeInfo(c);
    changed(false);
  });
  $('chg-list').querySelectorAll('[data-del]').forEach(b => b.onclick = () => { S.chg.list.splice(+b.dataset.del, 1); changed(true); });
}

/* after an edit: re-render (structural edits), preview the scenario land use (debounced) */
let previewTimer;
function changed(rerender) {
  if (rerender) renderChangeList();
  clearTimeout(previewTimer);
  previewTimer = setTimeout(preview, 250);
  renderChangeStatus();
}
let previewToken = 0;
async function preview() {
  const tok = ++previewToken, body = changeBody();
  if (!body.regio) return;
  if (!body.changes.length) { S.chg.preview = null; S.chg.error = null; renderLuTable(); renderChangeStatus(); return; }
  try {
    const d = await api('apply', { regio: body.regio, changes: body.changes });
    if (tok !== previewToken) return;
    S.chg.preview = d; S.chg.error = null;
  } catch (e) {
    if (tok !== previewToken) return;
    S.chg.preview = null; S.chg.error = e.message;
  }
  renderLuTable(); renderChangeStatus();
}

function renderChangeStatus() {
  const notes = [...(S.chg.error ? [`⚠ ${S.chg.error}`] : []), ...((S.chg.preview || {}).notes || [])];
  $('chg-notes').innerHTML = notes.map(n => `<div>${esc(n)}</div>`).join('');
  const res = S.chg.result, stale = res && S.chg.ranKey !== JSON.stringify(changeBody());
  $('chg-stale').hidden = !stale;
  $('chg-stale').innerHTML = res && res.regio !== curRegio()
    ? `<span class="ico">⚠</span>These results are for ${esc(res.regio)}. Run again for ${esc(curRegio())}.`
    : '<span class="ico">⚠</span>The changes or settings differ from the results below. Run again to update them.';
  $('chg-run').disabled = S.chg.busy || !!S.chg.error || !curRegio();
  $('chg-run').textContent = S.chg.busy ? 'Running…' : 'Run baseline and scenario';
}

/* land use table: baseline and (with changes) scenario, per land use, on the chosen soil type */
function renderLuTable() {
  const base = luBase(), scen = S.chg.preview && S.chg.list.length ? S.chg.preview.wide : null;
  const soils = [...new Set(base.map(r => r.bodemtype))];
  if (S.luSoil && !soils.includes(S.luSoil)) S.luSoil = '';
  $('lu-soil').innerHTML = `<option value="">All</option>` + soils.map(s => `<option${s === S.luSoil ? ' selected' : ''}>${esc(s)}</option>`).join('');
  const lus = S.model.land_uses.map(x => x.landgebruik).filter(lu => sum(formsOf(base, lu, S.luSoil)) > 0 || (scen && sum(formsOf(scen, lu, S.luSoil)) > 0));
  const A = s => s ? km2(s.area).replace(' km²', '') : '0';
  const dA = (a, b) => { const d = ((b ? b.area : 0) - (a ? a.area : 0)) / 1e6; return Math.abs(d) < 0.005 ? '' : `${d > 0 ? '+' : ''}${d.toFixed(2)}`; };
  const arrow = (a, b, k) => {
    const x = a ? a[k] : null, y = b ? b[k] : null;
    if (!scen) return pct(x);
    return Math.abs((x ?? 0) - (y ?? 0)) < 0.005 || (a == null && b == null) ? pct(x ?? y) : `${pct(x)} → <b>${pct(y)}</b>`;
  };
  const rows = lus.map(lu => {
    const a = sharesOf(formsOf(base, lu, S.luSoil)), b = scen ? sharesOf(formsOf(scen, lu, S.luSoil)) : null;
    const ch = scen && (dA(a, b) || arrow(a, b, 'sprinkled').includes('→') || arrow(a, b, 'peil').includes('→'));
    const excl = !sprinklable(lu) ? ` <span class="muted small">(${(S.model.land_uses.find(x => x.landgebruik === lu) || {}).rekenwijze})</span>` : '';
    return `<tr${ch ? ' class="changed"' : ''}><td>${esc(lu)}${excl}</td><td>${A(a)}</td>${scen ? `<td>${A(b)}</td><td>${dA(a, b)}</td>` : ''}
      <td>${arrow(a, b, 'sprinkled')}</td><td>${arrow(a, b, 'groundwater')}</td><td>${arrow(a, b, 'peil')}</td></tr>`;
  });
  const tot = (w) => w ? sum(w.filter(r => !S.luSoil || r.bodemtype === S.luSoil).map(r => sum(r.area))) : 0;
  $('lu-table').innerHTML = `<table class="bal"><thead><tr><th>Land use</th><th>${scen ? 'Baseline' : 'Area'}</th>${scen ? '<th>Scenario</th><th>Δ</th>' : ''}
    <th title="Share of the area that is sprinkled">Sprinkled</th><th title="Share of the sprinkled area sprinkled from groundwater">…from gw</th><th title="Share of the area with level management (peil)">Level mgmt</th></tr></thead><tbody>
    ${rows.join('')}<tr class="sum"><td>Total</td><td>${(tot(base) / 1e6).toFixed(1)}</td>${scen ? `<td>${(tot(scen) / 1e6).toFixed(1)}</td><td></td>` : ''}<td></td><td></td><td></td></tr></tbody></table>`;
}

/* run baseline and scenario on the server */
async function runScenario() {
  const body = changeBody();
  if (!body.regio) return;
  S.chg.busy = true; renderChangeStatus();
  document.body.classList.add('busy');
  try {
    const d = await api('scenario', body);
    S.chg.result = d; S.chg.ranKey = JSON.stringify(body); S.chg.error = null;
    d.scenario.req = body;   // to ask for its full water balance
    S.chg.preview = { wide: d.wide, notes: d.notes };
    // the scenario is also shown in the Region, Compare and Profiles tabs (scenario selector)
    S.data.regions = [...S.data.regions.filter(r => r.scenario !== d.scenario.scenario), d.scenario].sort(regionOrder);
    S.views = {};
    fillScenarios();
  } catch (e) {
    S.chg.error = e.message;
  } finally {
    S.chg.busy = false;
    document.body.classList.remove('busy');
  }
  renderAll();
}

/* the results are shown as volumes (m3, or m3/s for the rate units): the computed area can change */
function withVolUnit(f) {
  const u0 = S.unit;
  S.unit = perDay() ? 'm3s' : 'm3';
  try { f(); } finally { S.unit = u0; }
}
function renderEffect() {
  const res = S.chg.result;
  $('chg-results').hidden = !res;
  if (!res) return;
  withVolUnit(() => {
    const vb = buildView([res.baseline]), vs = buildView([res.scenario]);
    document.querySelectorAll('.chg-unit').forEach(e => { e.textContent = unitLbl(); });
    const ROWS = [
      ['aanvoer_opp', 'Sprinkling from surface water'],
      ['aanvoer_peil', 'Level management supply to the land (peil)'],
      ['sw_supply', 'Demand of the land on surface water', 'sum'],
      ['ow_demand', 'Open water deficit, max(0, E + wegz − P − kwel)'],
      ['extern', 'Inlet from outside the region', 'key'],
      ['aanvoer_gw', 'Sprinkling from groundwater'],
      ['afvoer_regio', 'Discharge out of the region'],
      ['eact', 'Actual evapotranspiration, land'],
    ];
    const line = ([k, lbl, cls]) => {
      const a = periodVal(vb, k), b = periodVal(vs, k), d = b - a;
      const dc = Math.abs(d) < 1e-9 * Math.max(1, Math.abs(a)) ? '' : d > 0 ? 'up' : 'down';
      return `<tr class="${cls || ''}"><td>${swatch(col(k))}${esc(lbl)}</td><td>${fmt(a)}</td><td>${fmt(b)}</td>
        <td class="${dc}">${dc ? sgn(d) + fmt(d) : '0'}</td><td class="${dc}">${Math.abs(a) > 1e-9 && dc ? `${sgn(d)}${(100 * d / a).toFixed(1)}%` : ''}</td></tr>`;
    };
    const head = perDay() ? `${unitLbl()} <span class="muted small">(÷ ${periodDays()} d)</span>` : unitLbl();
    $('eff-table').innerHTML = `<table class="bal"><thead><tr><th>${head}</th><th>Baseline</th><th>Scenario</th><th>Δ</th><th>Δ%</th></tr></thead><tbody>
      ${ROWS.map(line).join('')}
      <tr><td class="muted">Computed land area (km²)</td><td class="muted">${(res.baseline.area_m2 / 1e6).toFixed(1)}</td><td class="muted">${(res.scenario.area_m2 / 1e6).toFixed(1)}</td><td class="muted">${sgn(res.scenario.area_m2 - res.baseline.area_m2)}${((res.scenario.area_m2 - res.baseline.area_m2) / 1e6).toFixed(2)}</td><td></td></tr>
      </tbody></table>`;

    // supply per land use: volume over the period, scenario - baseline
    const byLu = e => {
      const m = new Map();
      for (const p of e.profiles) m.set(p.landgebruik, (m.get(p.landgebruik) || 0) + rateP(sumRange(i => p.aanvoer[i])) * p.area_m2 / 1000);
      return m;
    };
    const mb = byLu(res.baseline), ms = byLu(res.scenario);
    const items = [...new Set([...mb.keys(), ...ms.keys()])].map(lu => ({ lu, a: mb.get(lu) || 0, b: ms.get(lu) || 0 }))
      .map(o => ({ ...o, d: o.b - o.a })).filter(o => Math.abs(o.d) > 1e-6 * Math.max(1, Math.abs(o.a)))
      .sort((x, y) => Math.abs(y.d) - Math.abs(x.d))
      .map(o => ({ label: o.lu, value: o.d, color: o.d > 0 ? 'var(--c-up)' : 'var(--c-down)',
        tip: `<div class="tt-h">${esc(o.lu)}</div><table><tr><td>Baseline</td><td class="v">${fmtU(o.a)}</td></tr><tr><td>Scenario</td><td class="v">${fmtU(o.b)}</td></tr>
          <tr><td>Δ</td><td class="v">${sgn(o.d)}${fmtU(o.d)}</td></tr></table><div class="muted small">Supply to the land: sprinkling (sw + gw) + level management</div>` }));
    hbarChart($('ch-eff-lu'), items, { labelW: 190, rowH: 22, fmt: x => sgn(x) + fmt(x) });

    // demand on surface water per dekade
    const ser = (v, k, lbl, color, extra = {}) => ({ label: lbl, color, values: toChart(v.s[k]), ...extra });
    const bars = [ser(vs, 'aanvoer_opp', 'Scenario: sprinkling (sw)', col('aanvoer_opp')), ser(vs, 'aanvoer_peil', 'Scenario: level management supply', col('aanvoer_peil'))];
    const lines = [ser(vb, 'sw_supply', 'Baseline: demand of the land', 'var(--c-ds)', { dash: true }),
      ser(vs, 'extern', 'Scenario: inlet from outside', col('extern')), ser(vb, 'extern', 'Baseline: inlet from outside', col('extern'), { dash: true })];
    legend('lg-eff-dem', [...bars, ...lines.map(l => ({ ...l, kind: l.dash ? 'ln dash' : 'ln' }))]);
    timeChart($('ch-eff-dem'), { pos: bars, lines, height: 250, zero: true });

    // change per dekade, split in increases (up) and decreases (down)
    const dif = k => vs.s[k].map((x, i) => x - vb.s[k][i]);
    const KS = [['aanvoer_opp', 'Sprinkling (sw)'], ['aanvoer_peil', 'Level management supply'], ['aanvoer_gw', 'Sprinkling (gw)']]
      .filter(([k]) => dif(k).some(x => Math.abs(x) > 1e-9));
    const up = KS.map(([k, l]) => ({ label: `Δ ${l}`, color: col(k), values: toChart(dif(k)).map(x => Math.max(0, x)) }));
    const dn = KS.map(([k, l]) => ({ label: `Δ ${l}`, color: col(k), values: toChart(dif(k)).map(x => Math.max(0, -x)) }));
    const dl = { label: 'Δ Inlet from outside the region', color: col('extern'), values: toChart(dif('extern')) };
    legend('lg-eff-d', [...up, { ...dl, kind: 'ln' }], KS.length ? [] : ['sw_supply']);
    timeChart($('ch-eff-d'), { pos: up, neg: dn, lines: [dl], height: 250, zero: true,
      tipFmt: x => `${fmt(x)} ${unitLbl()}` });
  });
}

function renderChange() {
  const regio = curRegio();
  $('chg-none').hidden = !!regio; $('chg-body').hidden = !regio;
  if (!regio) {
    $('chg-none').innerHTML = '<p>Select a deelregio on the map or in the list to build a land use scenario.</p>';
    return;
  }
  if (!S.lu[regio]) {
    $('chg-sub').textContent = 'Loading the land use…';
    ensureLanduse(regio).then(() => { if (curRegio() === regio) renderChange(); }).catch(e => { $('chg-sub').textContent = `Could not load the land use: ${e.message}`; });
    return;
  }
  const b = S.data.regions.find(r => r.scenario === 'baseline' && r.regio === regio);
  $('chg-title').textContent = `Land use change · ${regio}`;
  $('chg-sub').textContent = `Weather ${S.data.year}${yearSel() ? '' : ' (template)'} · calibration ${$('run-afr').checked ? 'on' : 'off'}`
    + (b ? ` · ${fmtKm2(b.area_m2)} computed, ${b.n_profiles} profiles` : '');
  document.querySelectorAll('.prd-lbl').forEach(e => { e.textContent = periodLabel(true); });
  renderChangeList();
  renderLuTable();
  renderChangeStatus();
  renderEffect();
  if (S.chg.list.length && !S.chg.preview && !S.chg.error) changed(false);
}

function wireChange() {
  $('chg-add').onclick = () => { if (luBase()) { S.chg.list.push(newChange()); changed(true); } };
  $('chg-run').onclick = runScenario;
  $('lu-soil').onchange = e => { S.luSoil = e.target.value; renderLuTable(); };
}

/* ---------------------------------------------------------------- plumbing */
function safe(what, f) {
  try { f(); } catch (e) { console.error(what, e); }
}
function renderAll() {
  if (!S.data) return;
  if (!S.regions.length && S.tab !== 'change') return;
  document.querySelectorAll('.unit-lbl').forEach(e => { e.textContent = unitLbl(); });
  document.querySelectorAll('.sto-lbl').forEach(e => { e.textContent = stoLbl(); });
  document.querySelectorAll('.per-lbl').forEach(e => { e.textContent = S.cum ? 'cumulative from 1 January' : 'per dekade'; });
  $('dekade-label').textContent = S.year ? 'Whole year (36 dekaden)' : `${S.cum ? 'Up to dekade' : 'Dekade'} ${S.dek} · ${dekLabel(S.dek)}`;
  $('dekade').disabled = S.year;
  safe('map', renderMap);
  if (S.tab === 'change') safe('land use change', renderChange);
  if (S.tab === 'region') safe('region', renderRegion);
  if (S.tab === 'compare') safe('compare', renderCompare);
  if (S.tab === 'profiles') safe('profiles', renderProfiles);
  if (S.tab === 'checks') safe('checks', renderChecks);
}
function setTab(t, render = true) {
  S.tab = t;
  document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
  document.querySelectorAll('.tab').forEach(s => s.classList.toggle('on', s.id === 'tab-' + t));
  history.replaceState(null, '', '#' + t);
  if (render) renderAll();
}
function setDek(d) {
  S.dek = d; $('dekade').value = d;
  renderAll();
}
function seg(id, attr, onPick) {
  $(id).querySelectorAll('button').forEach(b => b.onclick = () => {
    $(id).querySelectorAll('button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-checked', x === b); });
    onPick(b.dataset[attr]);
  });
}
function stopPlay() {
  clearInterval(S.timer); S.timer = null; $('play').textContent = '▶';
}
function wireControls() {
  document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => setTab(b.dataset.tab));
  $('full-btn').onclick = () => { S.full = !S.full; safe('full balance', renderFull); };
  seg('unit-seg', 'unit', u => { S.unit = u; S.views = {}; renderAll(); });
  seg('cum-seg', 'cum', c => { S.cum = c === '1'; if (S.year) { S.year = false; $('year-mode').checked = false; } renderAll(); });
  $('dekade').oninput = e => { stopPlay(); setDek(+e.target.value); };
  $('year-mode').onchange = e => { S.year = e.target.checked; stopPlay(); renderAll(); };
  $('play').onclick = () => {
    if (S.timer) return stopPlay();
    if (S.year) { S.year = false; $('year-mode').checked = false; }
    if (S.dek >= ND) S.dek = 0;
    $('play').textContent = '❚❚';
    S.timer = setInterval(() => { if (S.dek >= ND) return stopPlay(); setDek(S.dek + 1); }, 450);
    setDek(S.dek + 1);
  };
  $('map-var').onchange = e => { S.mapVar = e.target.value; S.cmpVar = S.mapVar; $('cmp-var').value = S.cmpVar; renderAll(); };
  $('cmp-var').onchange = e => { S.cmpVar = e.target.value; S.mapVar = S.cmpVar; $('map-var').value = S.mapVar; renderAll(); };
  for (const f of ['bodemtype', 'landgebruik', 'beheer']) $('f-' + f).onchange = e => { S.filters[f] = e.target.value; S.prof = null; renderProfiles(); };
  document.querySelectorAll('.lhm-seg').forEach(sg => sg.querySelectorAll('button').forEach(b => b.onclick = () => {
    S.lhmCat = b.dataset.cat;
    document.querySelectorAll('.lhm-seg button').forEach(x => { const on = x.dataset.cat === S.lhmCat; x.classList.toggle('on', on); x.setAttribute('aria-checked', on); });
    renderAll();
  }));
  $('csv').onclick = e => { e.preventDefault(); regionCSV(); };
  $('csv-cmp').onclick = compareCSV;
  $('csv-prof').onclick = profilesCSV;
  let rt;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderAll, 150); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderAll);
}

init();
