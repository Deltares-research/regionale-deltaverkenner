'use strict';
/* Water balance inspector - static app, no dependencies.
   Data: model runs from serve.py (api/run, src/analyze/waterbalance_model.py), or exported JSON files
   (src/analyze/waterbalance.py or waterbalance_model.py: one file per region + index.json). */

const DATA_DIR = new URLSearchParams(location.search).get('data') || '../../../data/5-visualization/waterbalance/';
const ND = 36;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ROMAN = ['I', 'II', 'III'];
const dekLabel = d => `${MONTHS[Math.floor((d - 1) / 3)]} ${ROMAN[(d - 1) % 3]}`;
const AGG = '__agg__';
/* days per dekade: days 1-10, 11-20 and 21-end of each month, so the third dekade has 8-11 days */
let NDAYS = [], CUMDAYS = [];
function setYear(y) {
  NDAYS = [];
  for (let m = 0; m < 12; m++) NDAYS.push(10, 10, new Date(y, m + 1, 0).getDate() - 20);
  let t = 0;
  CUMDAYS = NDAYS.map(n => (t += n));
}
setYear(2018);

/* flux catalogue - label (English) + original column name. Colours are CSS vars --c-<key>. */
const OW_NOTE = "Open water (sheet Open_water) of the bucket(s) the selection belongs to; for a subset of a bucket's profiles a share pro rata to land area. mm = per m² of the selection's land area.";
/* open water terms shown in the conceptual figure (v.s.ow_<key>) */
const OW_FIG = ['neerslag', 'verdamping', 'verdamping_pot', 'kwel', 'wegzijging', 'extern', 'afvoer', 'voorraad_begin', 'voorraad_eind'];
/* land terms exchanged with the open water, summed over all profiles of a bucket (v.s.owl_<key>) */
const OW_LAND = ['overstort2', 'afvoer_spoeling_bypass', 'aanvoer_opp', 'aanvoer_peil', 'doorspoeling'];
const FLUX = {
  neerslag: { label: 'Precipitation' },
  aanvoer_opp: { label: 'Irrigation from surface water', short: 'Irrigation (sw)' },
  aanvoer_gw: { label: 'Irrigation from groundwater', short: 'Irrigation (gw)', note: 'External source: not withdrawn from zone 2.' },
  doorspoeling: { label: 'Flushing supply', short: 'Flushing in', note: 'Acts on the surface water only, not on the soil.' },
  capillaire_opstijging: { label: 'Capillary rise', short: 'Capillary rise' },
  eta: { label: 'Actual evapotranspiration', short: 'ETa' },
  percolatie: { label: 'Percolation' },
  afvoer_spoeling_bypass: { label: 'Flushing discharge', short: 'Flushing out', note: 'Acts on the surface water only, not on the soil.' },
  kwel: { label: 'Upward seepage (kwel)', short: 'Kwel' },
  wegzijging: { label: 'Downward seepage (wegzijging)', short: 'Wegzijging', neg: true },
  overstort2: { label: 'Overflow zone 2 (overstort)', short: 'Overflow' },
  ow_neerslag: { label: 'Precipitation on open water', short: 'P open water', col: 'neerslag_m3', note: OW_NOTE },
  ow_verdamping: { label: 'Open water evaporation', short: 'E open water', col: 'verdamping_m3', note: OW_NOTE + ' Dashed: potential (Makkink × factor); smaller only when a niet peilbeheerd bucket runs dry.' },
  ow_verdamping_pot: { label: 'Potential open water evaporation', col: 'verdamping_pot_m3', note: OW_NOTE },
  ow_kwel: { label: 'Kwel into open water', short: 'Kwel OW', col: 'kwel_m3', note: OW_NOTE },
  ow_wegzijging: { label: 'Wegzijging from open water', short: 'Wegzijging OW', col: 'wegzijging_m3', note: OW_NOTE },
  ow_extern: { label: 'Inlet from outside the region (extern)', short: 'Inlet (extern)', col: 'extern_m3', note: OW_NOTE + ' Peilbeheerd: inlet to keep the level; niet peilbeheerd: supply to the land the bucket could not deliver.' },
  ow_afvoer: { label: 'Discharge out of the region (afvoer)', short: 'Out of region', col: 'afvoer_m3', note: OW_NOTE },
  aanvoer_peil: { label: 'Level-management supply to zone 2 (aanvoer peil)', short: 'Supply peil', note: 'Surface water that tops zone 2 up to the target level (profiles with "+ peil").' },
};
const Z1_IN = ['neerslag', 'aanvoer_opp', 'aanvoer_gw', 'capillaire_opstijging'];
const Z1_OUT = ['eta', 'percolatie'];
const Z2_IN = ['percolatie', 'kwel', 'aanvoer_peil'];
const Z2_OUT = ['capillaire_opstijging', 'overstort2', 'wegzijging'];
const col = k => `var(--c-${k})`;
const fname = k => FLUX[k]?.label ?? k;

const S = {
  index: [], data: null, model: null, unit: 'mm', sel: AGG, dek: 19, year: false, cum: false, tab: 'inspect', timer: null,
  filters: { bodemtype: '', landgebruik: '', beregening: '', peilklasse: '' }, cmpVar: 'eta', lhmCat: 'totaal', sort: null, view: null, ds: 0,
};
const $ = id => document.getElementById(id);

/* ------------------------------------------------------------------ data */
// The standalone build (build_standalone.py) embeds all JSON in window.WB_DATA; otherwise fetch from the server.
async function getJSON(name) {
  if (window.WB_DATA) {
    if (!(name in window.WB_DATA)) throw new Error(`${name} is not embedded in this file`);
    return window.WB_DATA[name];
  }
  const r = await fetch(DATA_DIR + name);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}: ${name}`);
  return r.json();
}

/* Model mode: served by serve.py, which runs the model (api/options, api/run). Otherwise (standalone build,
   ?data=..., or a plain web server) the app reads exported JSON files. */
const API = '/api/';
async function getOptions() {
  if (window.WB_DATA || new URLSearchParams(location.search).get('data')) return null;
  try {
    const r = await fetch(API + 'options');
    if (!r.ok) return null;
    const o = await r.json();
    return Array.isArray(o.regions) ? o : null;
  } catch { return null; }
}

/* weather years for the region: the template series (2018) always, the meteo years only where available */
function fillYears() {
  const d = S.index[+$('dataset').value], sel = $('run-year'), cur = sel.value;
  const years = d.years ? S.model.years : [];
  sel.innerHTML = `<option value="">${S.model.template_year} (template)</option>`
    + years.map(y => `<option${y === S.model.template_year ? ' title="Same weather as the template; seepage from meteo.xlsx"' : ''}>${y}</option>`).join('');
  sel.value = years.includes(+cur) ? cur : '';
  sel.disabled = !years.length;
}

async function init() {
  S.model = await getOptions();
  if (S.model) {
    S.index = S.model.regions.map(o => ({ label: o.region, region: o.region, years: o.years }));
    document.querySelectorAll('.model-only').forEach(e => { e.hidden = false; });
    $('dataset').title = 'Region to run the model for (land use: baseline)';
    $('run-afr').checked = !!S.model.afregeling;
    $('run-year').onchange = () => loadDataset(S.ds, true);
    $('run-afr').onchange = () => loadDataset(S.ds, true);
  } else {
    try {
      S.index = await getJSON('index.json');
    } catch (e) {
      document.querySelector('main').innerHTML = `<div class="card"><h3>No data found</h3><p>Could not load
        <code>${DATA_DIR}index.json</code>. Run <code>python src/apps/waterbalance_app/serve.py</code>
        from the repository root (it runs the model and serves this page).</p></div>`;
      return;
    }
  }
  const ds = $('dataset');
  ds.innerHTML = S.index.map((d, i) => `<option value="${i}">${esc(d.label)}</option>`).join('');
  ds.onchange = () => loadDataset(+ds.value);
  wireControls();
  // URL hash: #<tab> or #<tab>/<region>, so a view of one region can be bookmarked
  const [h, reg] = decodeURIComponent(location.hash.slice(1)).split('/');
  if (TABS.includes(h)) setTab(h);
  const i0 = Math.max(0, S.index.findIndex(d => d.region === reg));
  ds.value = i0;
  await loadDataset(i0);
}
const TABS = ['inspect', 'closure', 'compare', 'region'];
const FILTERS = ['bodemtype', 'landgebruik', 'beregening', 'peilklasse'];

/* run the model on the server (model mode); returns null if a newer request superseded this one */
let runToken = 0;
async function runModel(d) {
  const token = ++runToken;
  const q = new URLSearchParams({ regio: d.region, jaar: $('run-year').value, afregeling: $('run-afr').checked ? 1 : 0 });
  const meta = $('dataset-meta');
  meta.textContent = `Running the model for ${d.region}…`;
  document.body.classList.add('busy');
  try {
    const r = await fetch(API + 'run?' + q);
    const j = await r.json();
    if (token !== runToken) return null;
    if (!r.ok) throw new Error(j.error || `${r.status} ${r.statusText}`);
    return j;
  } catch (e) {
    if (token === runToken) meta.textContent = `Model run failed: ${e.message}`;
    return null;
  } finally {
    if (token === runToken) document.body.classList.remove('busy');
  }
}

/* keep = same region with another weather year or calibration: keep the filters and the selected profile */
async function loadDataset(i, keep = false) {
  S.ds = i;
  if (S.model) {
    fillYears();
    const data = await runModel(S.index[i]);
    if (!data) return;
    S.data = data;
  } else {
    S.data = await getJSON(S.index[i].file);
  }
  setYear(S.data.year ?? 2018);
  const m = S.data.meta;
  $('dataset-meta').textContent = S.data.model
    ? `${m['Regio'] ?? ''} · ${S.data.source} · scenario ${m['Landgebruiksscenario'] ?? ''} · ${S.data.profiles.length} profiles`
    : `${S.data.folder ? S.data.folder + '/' : ''}${S.data.source} · ${S.data.year ?? 2018} · ${m['Regio'] ?? ''} · scenario ${m['Landgebruiksscenario'] ?? ''} · ${S.data.profiles.length} profiles`;
  $('dataset-meta').title = m['Afregeling per regio'] ? `Calibration: ${m['Afregeling per regio']}` : '';
  setTab(S.tab);
  // management 'beregend_opp + peil' splits into sprinkling (beregend_opp) and the open water bucket the
  // profile belongs to (peilbeheerd for '+ peil', else niet peilbeheerd), filtered independently
  for (const p of S.data.profiles) {
    const peil = p.peil ?? /\+\s*peil/.test(p.beheer);
    p.beregening = p.beheer.replace(/\s*\+\s*peil\b/, '').trim();
    p.peilklasse = peil ? 'peilbeheerd' : 'niet peilbeheerd';
  }
  for (const f of FILTERS) {
    const vals = [...new Set(S.data.profiles.map(p => p[f]))].sort();
    $('f-' + f).innerHTML = `<option value="">All</option>` + vals.map(v => `<option>${esc(v)}</option>`).join('');
    if (!(keep && vals.includes(S.filters[f]))) S.filters[f] = '';
    $('f-' + f).value = S.filters[f];
  }
  if (!(keep && S.data.profiles.some(p => p.id === S.sel))) S.sel = AGG;
  renderAll();
}

const filtered = () => S.data.profiles.filter(p =>
  Object.entries(S.filters).every(([k, v]) => !v || p[k] === v));

/** Aggregate profiles: area-weighted mean (mm) or sum (m3). ks always area-weighted. */
function buildView(profs, unit) {
  const A = profs.reduce((s, p) => s + p.area_m2, 0);
  const v = { area: A, n: profs.length, unit, s: {}, resExport: { zone1: [], zone2: [] } };
  const keys = Object.keys(profs[0].series);
  if (!keys.includes('aanvoer_peil')) keys.push('aanvoer_peil'); // older output: no level management
  const acc = (get) => {
    const out = new Array(ND).fill(0);
    for (const p of profs) { const a = get(p); for (let i = 0; i < ND; i++) out[i] += a[i] * p.area_m2; }
    return out;
  };
  // 'mmd' is built in mm; the conversion to rates happens at display time (it depends on the period)
  const scale = (arr, isKs) => arr.map(x => (isKs || unit !== 'm3') ? x / A : x / 1000);
  const zero = new Array(ND).fill(0);
  for (const k of keys) v.s[k] = scale(acc(p => p.series[k] ?? zero), k === 'ks');
  for (const z of ['zone1', 'zone2']) v.resExport[z] = scale(acc(p => p.residual_mm[z]));
  // ETa = Epot·Kc·ks − tekort_vocht (checked on export), so the ET gap Epot·Kc − ETa splits into
  // a moisture-stress reduction Epot·Kc·(1 − ks) and tekort_vocht (zone 1 storage exhausted).
  // Written as a linear combination so it aggregates correctly over profiles.
  // zone 1 storage just before ET: begin + precipitation − percolation + capillary rise + sprinkling.
  // The model refills to smax1 at this moment when sprinkling; the storages at the dekade ends are after ET.
  v.s.voorraad1_voor_et = v.s.voorraad1_begin.map((x, i) => x + v.s.neerslag[i] - v.s.percolatie[i] + v.s.capillaire_opstijging[i] + v.s.beregening[i]);
  v.s.reductie_ks = v.s.epot_x_kc.map((x, i) => x - v.s.eta[i] - v.s.tekort_vocht[i]);
  v.s.aanvoer_ow = v.s.aanvoer_opp.map((x, i) => x + v.s.aanvoer_peil[i] + v.s.doorspoeling[i]);
  // open water (Open_water sheet, m3 per bucket): every profile drains to one bucket (peilklasse); the
  // selection gets the share of each bucket pro rata to its land area (all of it when all profiles are selected)
  v.owShare = [];
  if (S.data.open_water) {
    for (const k of OW_FIG) v.s['ow_' + k] = new Array(ND).fill(0);
    for (const k of OW_LAND) v.s['owl_' + k] = new Array(ND).fill(0);
    for (const b of S.data.open_water) {
      const landB = sum(S.data.profiles.filter(p => p.peilklasse === b.klasse).map(p => p.area_m2));
      const selB = sum(profs.filter(p => p.peilklasse === b.klasse).map(p => p.area_m2));
      if (!landB || !selB) continue;
      const f = selB / landB, toU = m3 => f * m3 * (unit !== 'm3' ? 1000 / A : 1);
      v.owShare.push({ klasse: b.klasse, f, area: f * b.area_m2 });
      for (const k of OW_FIG) for (let i = 0; i < ND; i++) v.s['ow_' + k][i] += toU(b.series[k][i]);
      // the land side of the same share: the bucket's own profiles x f, so the open water balance closes
      for (const p of S.data.profiles) if (p.peilklasse === b.klasse)
        for (const k of OW_LAND) for (let i = 0; i < ND; i++) v.s['owl_' + k][i] += toU((p.series[k]?.[i] ?? 0) * p.area_m2 / 1000);
    }
  }
  // storage capacity per zone: largest storage of each profile in the year. Every profile percolates
  // and overflows at some point, so this equals smax1 / smax2. Aggregated like the storages.
  v.cap = {};
  for (const z of [1, 2]) {
    const c = sum(profs.map(p => Math.max(...p.series[`voorraad${z}_begin`], ...p.series[`voorraad${z}_einde`]) * p.area_m2));
    v.cap[z] = unit !== 'm3' ? c / A : c / 1000;
  }
  // critical level of zone 1 (ks < 1 below it): crit_frac x smax1, aggregated like the capacity
  if (profs.every(p => p.crit_frac != null)) {
    const c = sum(profs.map(p => p.crit_frac * Math.max(...p.series.voorraad1_begin, ...p.series.voorraad1_einde) * p.area_m2));
    v.crit1 = unit !== 'm3' ? c / A : c / 1000;
  }
  // independent closure computation from the exported values
  const s = v.s;
  v.res = { zone1: [], zone2: [] };
  for (let i = 0; i < ND; i++) {
    // the flushing terms (doorspoeling, afvoer_spoeling_bypass) act on the surface water only
    v.res.zone1[i] = s.neerslag[i] + s.beregening[i] + s.capillaire_opstijging[i]
      - s.eta[i] - s.percolatie[i] - (s.voorraad1_einde[i] - s.voorraad1_begin[i]);
    v.res.zone2[i] = s.percolatie[i] + s.kwel[i] + s.aanvoer_peil[i] + s.wegzijging[i] - s.capillaire_opstijging[i]
      - s.overstort2[i] - (s.voorraad2_einde[i] - s.voorraad2_begin[i]);
  }
  // tolerance per dekade in the current unit (JSON is rounded to 1e-9 mm, so 1e-6 is ample)
  v.tol = S.data.tolerance_mm * (unit !== 'm3' ? 1 : A / 1000);
  return v;
}

/* value of a flux (positive magnitude) / storage for the current period */
const fluxAt = (v, k, i) => (FLUX[k]?.neg ? -1 : 1) * v.s[k][i];
const sum = a => a.reduce((x, y) => x + y, 0);
/* the period shown in the diagram and balance table, as dekade indices [i0, i1]:
   one dekade, the whole year, or (cumulative mode) 1 January up to the chosen dekade */
const period = () => S.year ? [0, ND - 1] : S.cum ? [0, S.dek - 1] : [S.dek - 1, S.dek - 1];
const nPeriod = () => { const [a, b] = period(); return b - a + 1; };
function periodLabel(long = false) {
  if (S.year) return long ? 'the whole year' : 'year';
  if (S.cum) return S.dek === 1 ? `${dekLabel(1)} (dekade 1)` : `${dekLabel(1)} – ${dekLabel(S.dek)} (dekade 1–${S.dek})`;
  return `${dekLabel(S.dek)} (dekade ${S.dek})`;
}
const sumRange = f => { const [a, b] = period(); let t = 0; for (let i = a; i <= b; i++) t += f(i); return t; };
const periodDays = () => sumRange(i => NDAYS[i]);
/* mm/d: fluxes, ΔS and residuals are divided by the number of days of the period; storages stay in mm */
const perDay = () => S.unit === 'mmd';
const rateP = x => perDay() ? x / periodDays() : x;
function periodVal(v, k) { return rateP(sumRange(i => fluxAt(v, k, i))); }
function periodStore(v, z) {
  const [a, b] = period();
  return { b: v.s[`voorraad${z}_begin`][a], e: v.s[`voorraad${z}_einde`][b] };
}
const periodRes = (v, z) => rateP(sumRange(i => v.res[z][i]));
/* closure test on a period value in display units (tolerance is per dekade, in mm or m3) */
const closes = (v, r, f = 1) => Math.abs(perDay() ? r * periodDays() : r) <= f * v.tol * nPeriod();
/* running total from 1 January when the cumulative view is on */
const cumul = arr => { if (!S.cum) return arr; let t = 0; return arr.map(x => (t += x)); };
/* chart series: running total (cumulative view), then per day (mm/d: mean rate of the dekade, or since 1 January) */
const toChart = arr => { const c = cumul(arr); return perDay() ? c.map((x, i) => x / (S.cum ? CUMDAYS[i] : NDAYS[i])) : c; };
const active = (v, k) => v.s[k].some(x => Math.abs(x) > 1e-12);

/* ------------------------------------------------------------- formatting */
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const unitLbl = () => ({ mm: 'mm', m3: 'm³', mmd: 'mm/d' })[S.unit];
/* storages (states) are never rates */
const baseUnit = () => S.unit === 'm3' ? 'm3' : 'mm';
const stoLbl = () => S.unit === 'm3' ? 'm³' : 'mm';
function fmt(x, unit = S.unit) {
  if (!Number.isFinite(x)) return '–';
  const a = Math.abs(x);
  if (unit === 'mmd') return (a >= 10 ? x.toFixed(1) : a >= 1 ? x.toFixed(2) : x.toFixed(3)).replace(/^-(0\.0+)$/, '$1');
  if (unit === 'mm') return (a >= 1000 ? x.toFixed(0) : a >= 100 ? x.toFixed(1) : x.toFixed(2)).replace(/^-(0\.0+)$/, '$1');
  if (a >= 1e6) return (x / 1e6).toFixed(2) + 'M';
  if (a >= 1e3) return (x / 1e3).toFixed(1) + 'k';
  return x.toFixed(0);
}
const fmtU = x => `${fmt(x)} ${unitLbl()}`;
const fmtS = x => `${fmt(x, baseUnit())} ${stoLbl()}`;
function fmtRes(x) {
  if (x === 0) return '0';
  const a = Math.abs(x);
  return a < 1e-3 ? x.toExponential(1) : x.toPrecision(3);
}
function axisFmt(t) {
  const a = Math.abs(t);
  if (a === 0) return '0';
  if (a < 1e-3) return t.toExponential(0);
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
const swatch = (c, kind = 'sw') => `<span class="${kind}" style="${kind === 'ln' || kind === 'ln dash' ? 'border-color' : 'background'}:${c}"></span>`;

function legend(id, items, inactive = []) {
  $(id).innerHTML = items.map(it => `<span class="k">${swatch(it.color, it.kind || 'sw')}${esc(it.label)}</span>`).join('')
    + (inactive.length ? `<span class="k muted">Zero in this selection: ${inactive.map(fname).join(', ')}</span>` : '');
}

/**
 * Time chart over 36 dekaden. cfg: {pos, neg: [{label,color,values}] stacked bars,
 * lines: [{label,color,values,dash}], dots: [{label,color,values}], domain, yfmt, height, zero, tipFmt}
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
        el('path', { d: barPath(X(i) + off, dir > 0 ? p1 : p0, barW, h, last ? (dir > 0 ? 'top' : 'bottom') : null) }, svg).style.fill = o.s.color;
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

  // x axis: month labels centred on their three dekaden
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
      h += (cfg.tipExtra ? cfg.tipExtra(i) : '') + '</table><div class="muted small">Click to show this dekade in the diagram</div>';
      showTip(h, ev);
    });
    r.addEventListener('mouseleave', () => { hl.setAttribute('visibility', 'hidden'); hideTip(); });
    r.addEventListener('click', () => { S.year = false; $('year-mode').checked = false; setDek(i + 1); });
  }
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
// geometry (viewBox 850 x 560); zone heights follow the storage capacities
const VB_W = 1000;
function geometry(cap1, cap2) {
  const g = { cx0: 290, cx1: 630, surf: 125, gap: 44, zb: 450, aq0: 470, aq1: 552, sw0: 710, sw1: 840 };
  const avail = g.zb - g.surf - g.gap;
  const h1 = avail * cap1 / ((cap1 + cap2) || 1);
  g.z1b = g.surf + h1; g.z2t = g.z1b + g.gap; g.z2b = g.zb;
  const yo = (g.z2t + g.z2b) / 2, mx = (g.cx1 + g.sw0) / 2, y1m = (g.surf + g.z1b) / 2;
  g.arrows = [
    { k: 'neerslag', pts: [[385, 14], [385, g.surf - 2]], lab: [375, 44, 'end'] },
    { k: 'eta', pts: [[455, g.surf - 2], [455, 14]], lab: [467, 44, 'start'], ghost: 'epot_x_kc' },
    { k: 'aanvoer_gw', pts: [[250, g.aq0 + 20], [250, 80], ...bez([250, 80], [250, 30], [325, 35], [328, g.surf - 2]).slice(1)], lab: [240, 30, 'end'], pipe: true },
    { k: 'aanvoer_opp', pts: bez([730, 175], [730, 70], [565, 60], [555, g.surf - 2]), lab: [542, 96, 'end'] },
    // flushing: through the surface water only, never into the soil column
    // flushing: supply from outside into the surface water; the bypass leaves zone 1 straight to the surface water
    { k: 'doorspoeling', pts: [[VB_W - 8, 175], [g.sw1 + 2, 175]], lab: [(g.sw1 + VB_W) / 2, 139, 'middle'] },
    { k: 'afvoer_spoeling_bypass', pts: [[g.cx1 + 2, y1m], [g.sw0 - 2, y1m]], lab: [mx, y1m - 24, 'middle'] },
    // open water (only with an Open_water sheet)
    { k: 'ow_neerslag', pts: [[770, 14], [770, 128]], lab: [762, 44, 'end'] },
    { k: 'ow_verdamping', pts: [[810, 128], [810, 14]], lab: [818, 44, 'start'], ghost: 'ow_verdamping_pot' },
    { k: 'ow_kwel', pts: [[750, g.aq1 - 4], [750, 442]], lab: [742, 505, 'end'] },
    { k: 'ow_wegzijging', pts: [[800, 442], [800, g.aq1 - 4]], lab: [808, 505, 'start'] },
    { k: 'ow_extern', pts: [[VB_W - 8, 265], [g.sw1 + 2, 265]], lab: [(g.sw1 + VB_W) / 2, 229, 'middle'] },
    { k: 'ow_afvoer', pts: [[g.sw1 + 2, 400], [VB_W - 8, 400]], lab: [(g.sw1 + VB_W) / 2, 364, 'middle'] },
    { k: 'percolatie', pts: [[385, g.z1b + 2], [385, g.z2t - 2]], lab: [373, g.z1b + 18, 'end'] },
    { k: 'capillaire_opstijging', pts: [[470, g.z2t - 2], [470, g.z1b + 2]], lab: [482, g.z1b + 18, 'start'] },
    { k: 'overstort2', pts: [[g.cx1 + 2, yo - 12], [g.sw0 - 2, yo - 12]], lab: [mx, yo - 36, 'middle'] },
    { k: 'aanvoer_peil', pts: [[g.sw0 - 2, yo + 14], [g.cx1 + 2, yo + 14]], lab: [mx, yo + 36, 'middle'] },
    { k: 'kwel', pts: [[390, g.aq1 - 4], [390, g.z2b + 2]], lab: [378, 505, 'end'] },
    { k: 'wegzijging', pts: [[470, g.z2b + 2], [470, g.aq1 - 4]], lab: [482, 505, 'start'] },
  ];
  return g;
}

function drawConcept(v) {
  const host = $('concept');
  host.innerHTML = '';
  const svg = el('svg', { viewBox: `0 0 ${VB_W} 560`, role: 'img', 'aria-label': 'Conceptual two-zone soil water balance' }, host);
  const per = periodLabel();
  const G = geometry(v.cap[1], v.cap[2]);
  const ARROWS = G.arrows.filter(a => v.s[a.k]); // open water arrows only when the output has open water

  // reference for arrow widths
  const keys = ARROWS.flatMap(a => a.ghost ? [a.k, a.ghost] : [a.k]);
  let ref = 0;
  // reference: largest single dekade, or the largest annual total when sums over several dekaden are shown;
  // in mm/d always the largest dekade rate (rates of longer periods are averages, so never larger)
  if (perDay()) keys.forEach(k => v.s[k].forEach((x, i) => { ref = Math.max(ref, Math.abs(x) / NDAYS[i]); }));
  else if (S.year || S.cum) keys.forEach(k => { ref = Math.max(ref, Math.abs(sum(v.s[k]))); });
  else keys.forEach(k => v.s[k].forEach(x => { ref = Math.max(ref, Math.abs(x)); }));
  const width = x => x <= 0 || ref <= 0 ? 0 : 2 + 16 * x / ref;

  // --- landscape
  const st = (e, s) => { Object.assign(e.style, s); return e; };
  st(el('rect', { x: G.cx0, y: G.aq0, width: G.sw1 - G.cx0, height: G.aq1 - G.aq0, rx: 6 }, svg), { fill: 'var(--aquifer)' });
  el('text', { x: 490, y: G.aq1 - 10, 'text-anchor': 'start', class: 'lbl' }, svg, 'Deep groundwater / regional aquifer');
  // surface water
  const swx = (G.sw0 + G.sw1) / 2;
  st(el('rect', { x: G.sw0, y: 130, width: G.sw1 - G.sw0, height: 310, rx: 8 }, svg), { fill: 'var(--water)' });
  el('text', { x: swx, y: 196, 'text-anchor': 'middle', class: 'zone-t' }, svg, 'Surface water');
  el('text', { x: swx, y: 211, 'text-anchor': 'middle', class: 'lbl' }, svg, v.owShare.length ? '(open water)' : '(boezem)');
  if (v.owShare.length) el('text', { x: swx, y: 226, 'text-anchor': 'middle', class: 'lbl' }, svg,
    v.owShare.map(o => `${o.klasse}${o.f < 0.9999 ? ` ${Math.round(100 * o.f)}%` : ''}`).join(' + '));
  const ain = periodVal(v, 'aanvoer_ow'), aout = periodVal(v, 'water_afgevoerd');
  [['water aangevoerd', fmtU(ain), 296], ['water afgevoerd', fmtU(aout), 332], ['net afgevoerd', (aout - ain >= 0 ? '+' : '') + fmtU(aout - ain), 368]]
    .forEach(([l, val, y]) => {
      el('text', { x: swx, y, 'text-anchor': 'middle', class: 'lbl' }, svg, l);
      el('text', { x: swx, y: y + 14, 'text-anchor': 'middle', class: 'val' }, svg, val);
    });

  // zones: box height = capacity on a shared scale; fill = storage / capacity
  const panelX = 196, brX = 206, lh = 15, nLines = 4;
  let nextTop = 152; // below the crop stress panel
  const zone = (z, y0, y1, fill, title) => {
    const H = y1 - y0, sb = periodStore(v, z), cap = v.cap[z] || 1;
    st(el('rect', { x: G.cx0, y: y0, width: G.cx1 - G.cx0, height: H, rx: Math.min(4, H / 2) }, svg), { fill });
    const lv = Math.max(0, Math.min(1, sb.e / cap)) * H;
    st(el('rect', { x: G.cx0, y: y1 - lv, width: G.cx1 - G.cx0, height: lv, rx: Math.min(4, lv / 2) }, svg), { fill: 'var(--water)' });
    st(el('line', { x1: G.cx0, x2: G.cx1, y1: y1 - lv, y2: y1 - lv, 'stroke-width': 2 }, svg), { stroke: 'var(--water-line)' });
    const lb = Math.max(0, Math.min(1, sb.b / cap)) * H;
    st(el('line', { x1: G.cx0, x2: G.cx1, y1: y1 - lb, y2: y1 - lb, 'stroke-width': 1, 'stroke-dasharray': '4 3' }, svg), { stroke: 'var(--text-secondary)' });
    // dimension bracket showing the capacity
    for (const y of [y0, y1]) st(el('line', { x1: brX - 4, x2: G.cx0, y1: y, y2: y, 'stroke-width': 1, 'stroke-dasharray': '2 3' }, svg), { stroke: 'var(--axis)' });
    st(el('line', { x1: brX, x2: brX, y1: y0, y2: y1, 'stroke-width': 1.5 }, svg), { stroke: 'var(--text-secondary)' });
    // text panel, centred on the zone but never overlapping the previous panel
    const top = Math.max((y0 + y1) / 2 - nLines * lh / 2, nextTop);
    nextTop = top + nLines * lh + 12;
    const line = (i, txt, cls) => el('text', { x: panelX, y: top + 11 + i * lh, 'text-anchor': 'end', class: cls }, svg, txt);
    line(0, title, 'zone-t');
    line(1, `capacity ${fmtS(cap)}`, 'lbl');
    line(2, `${fmtS(sb.e)} · ${Math.round(100 * sb.e / cap)}% full`, 'val');
    line(3, `ΔS ${sb.e - sb.b >= 0 ? '+' : ''}${fmtU(rateP(sb.e - sb.b))}`, 'lbl');
    if (z !== 1) return;
    const yOf = x => y1 - Math.max(0, Math.min(1, x / cap)) * H;
    if (v.crit1 != null) {
      const yc = yOf(v.crit1);
      st(el('line', { x1: G.cx0, x2: G.cx1, y1: yc, y2: yc, 'stroke-width': 1.5, 'stroke-dasharray': '2 3' }, svg), { stroke: 'var(--c-reductie_ks)' });
      el('text', { x: G.cx0 + 6, y: yc - 3, class: 'lbl' }, svg, `critical ${fmtS(v.crit1)}`);
    }
    // the state before ET is only defined for one dekade
    if (!S.year && !S.cum) {
      const pre = v.s.voorraad1_voor_et[S.dek - 1], yp = yOf(pre);
      st(el('line', { x1: G.cx0, x2: G.cx1, y1: yp, y2: yp, 'stroke-width': 2, 'stroke-dasharray': '6 3' }, svg), { stroke: 'var(--c-storage-pre)' });
      el('text', { x: G.cx1 - 6, y: yp - 3, 'text-anchor': 'end', class: 'lbl' }, svg, `before ET ${fmtS(pre)}`);
    }
  };
  zone(1, G.surf, G.z1b, 'var(--soil1)', 'Zone 1 · root zone');
  zone(2, G.z2t, G.z2b, 'var(--soil2)', 'Zone 2 · groundwater');
  // ground surface + vegetation ticks
  st(el('line', { x1: G.cx0 - 50, x2: G.sw0, y1: G.surf, y2: G.surf, 'stroke-width': 2 }, svg), { stroke: 'var(--axis)' });
  // crop moisture stress for the period. Effective ks = 1 − reduction / (Epot·Kc), which equals ks for
  // a single dekade and profile and weights it by potential ET over a year or a selection.
  const pot = periodVal(v, 'epot_x_kc'), red = periodVal(v, 'reductie_ks'), tek = periodVal(v, 'tekort_vocht'), eta = periodVal(v, 'eta');
  const ksEff = pot > 1e-12 ? Math.max(0, Math.min(1, 1 - red / pot)) : null;
  const relEt = pot > 1e-12 ? eta / pot : null;
  // vegetation: wilts (shorter, browner) with stress
  const kv = ksEff ?? 1, vh = 4 + 6 * kv;
  const vcol = `color-mix(in oklab, var(--c-eta) ${Math.round(100 * kv)}%, var(--c-aanvoer_gw))`;
  for (let x = G.cx0 + 8; x < G.cx1; x += 16) st(el('path', { d: `M${x},${G.surf} l-3,${-vh * 0.8} M${x},${G.surf} l0,${-vh} M${x},${G.surf} l3,${-vh * 0.8}`, 'stroke-width': 1.2, fill: 'none' }, svg), { stroke: vcol, opacity: 0.7 });
  // stress panel: Epot·Kc split into ETa | reduction by moisture stress | storage exhausted
  const sp = el('g', { class: 'flux' }, svg), bx0 = 16, bw = 180, by = 78;
  el('text', { x: bx0, y: 70, class: 'zone-t' }, sp, 'Crop moisture stress');
  if (pot > 1e-12) {
    let x = bx0;
    for (const [val, c] of [[eta, col('eta')], [red, 'var(--c-reductie_ks)'], [tek, 'var(--c-tekort_vocht)']]) {
      const w = bw * Math.max(0, val) / pot;
      if (w > 0.5) st(el('rect', { x, y: by, width: Math.max(0, w - 2), height: 12, rx: 3 }, sp), { fill: c });
      x += w;
    }
  } else st(el('rect', { x: bx0, y: by, width: bw, height: 12, rx: 3, 'stroke-dasharray': '3 3', fill: 'none' }, sp), { stroke: 'var(--muted)' });
  el('text', { x: bx0, y: by + 28, class: 'val' }, sp, ksEff == null ? 'ks –  (no potential ET)' : `ks ${ksEff.toFixed(2)} · ETa ${Math.round(100 * relEt)}% of potential`);
  el('text', { x: bx0, y: by + 43, class: 'lbl' }, sp, `moisture stress −${fmtU(red)}`);
  el('text', { x: bx0, y: by + 58, class: 'lbl' }, sp, `storage exhausted −${fmtU(tek)}`);
  el('rect', { x: bx0 - 4, y: 54, width: bw + 8, height: by + 64 - 54, fill: 'transparent' }, sp);
  sp.addEventListener('mousemove', ev => showTip(`<div class="tt-h">Crop moisture stress · ${per}</div><table>
    <tr><td>${swatch(col('eta'))}Actual ETa</td><td class="v">${fmtU(eta)}</td></tr>
    <tr><td>${swatch('var(--c-reductie_ks)')}Reduction by moisture stress, Epot·Kc·(1 − ks)</td><td class="v">${fmtU(red)}</td></tr>
    <tr><td>${swatch('var(--c-tekort_vocht)')}Storage exhausted (tekort_vocht)</td><td class="v">${fmtU(tek)}</td></tr>
    <tr><td>Potential (Epot × Kc), full bar</td><td class="v">${fmtU(pot)}</td></tr>
    <tr><td>Effective ks</td><td class="v">${ksEff == null ? '–' : ksEff.toFixed(3)}</td></tr></table>
    <div class="muted small">Vegetation colour and height in the diagram follow ks.</div>`, ev));
  sp.addEventListener('mouseleave', hideTip);

  // --- arrows
  for (const a of ARROWS) {
    const val = periodVal(v, a.k);
    const w = width(val);
    const gA = el('g', { class: 'flux' }, svg);
    const pts = a.pts;
    if (a.pipe) st(el('path', { d: 'M' + pts.slice(0, 2).map(p => p.join(',')).join('L'), 'stroke-width': w + 8, fill: 'none', 'stroke-linecap': 'round' }, gA), { stroke: 'var(--axis)' });
    if (a.ghost) {
      const gv = periodVal(v, a.ghost), gw = width(gv);
      if (gw > 0) st(el('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), 'stroke-width': gw, fill: 'none', 'stroke-dasharray': '3 3' }, gA), { stroke: col(a.k), opacity: 0.3 });
    }
    if (w === 0) {
      el('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), class: 'zero', fill: 'none', 'stroke-width': 1.2 }, gA);
    } else {
      const [px, py] = pts[pts.length - 2], [tx, ty] = pts[pts.length - 1];
      const len = Math.hypot(tx - px, ty - py) || 1, ux = (tx - px) / len, uy = (ty - py) / len;
      const L = Math.max(10, w * 1.2 + 6), hw = Math.max(7, w * 0.9 + 4);
      const body = pts.slice(0, -1).concat([[tx - ux * L * 0.7, ty - uy * L * 0.7]]);
      st(el('path', { d: 'M' + body.map(p => p.join(',')).join('L'), 'stroke-width': w, fill: 'none', 'stroke-linejoin': 'round' }, gA), { stroke: col(a.k) });
      const bx = tx - ux * L, by = ty - uy * L;
      st(el('polygon', { points: `${tx},${ty} ${bx - uy * hw},${by + ux * hw} ${bx + uy * hw},${by - ux * hw}` }, gA), { fill: col(a.k) });
    }
    // fat invisible hit target
    el('path', { d: 'M' + pts.map(p => p.join(',')).join('L'), 'stroke-width': Math.max(w, 6) + 12, stroke: 'transparent', fill: 'none' }, gA);
    const [lx, ly, an] = a.lab;
    el('text', { x: lx, y: ly, 'text-anchor': an, class: 'lbl' }, gA, FLUX[a.k].short || FLUX[a.k].label);
    el('text', { x: lx, y: ly + 15, 'text-anchor': an, class: 'val' }, gA, fmtU(val));
    if (a.ghost) el('text', { x: lx, y: ly + 30, 'text-anchor': an, class: 'lbl' }, gA, `pot. ${fmtU(periodVal(v, a.ghost))}`);
    gA.addEventListener('mousemove', ev => showTip(`<div class="tt-h">${esc(FLUX[a.k].label)}</div>
      <div><span class="muted">column</span> ${FLUX[a.k].col ? 'Open_water: ' + FLUX[a.k].col : a.k + '_' + baseUnit()}${perDay() ? ` ÷ ${periodDays()} days` : ''}</div>
      <div><span class="muted">${per}</span> <b>${fmtU(val)}</b></div>
      ${a.ghost ? `<div><span class="muted">potential</span> ${fmtU(periodVal(v, a.ghost))}</div>` : ''}
      ${FLUX[a.k].note ? `<div class="muted small">${FLUX[a.k].note}</div>` : ''}`, ev));
    gA.addEventListener('mouseleave', hideTip);
  }
  $('concept-note').textContent = per;
}

/* ------------------------------------------------------------ balance table */
function balanceTable(v) {
  const U = unitLbl();
  const row = (k, sign) => {
    const x = periodVal(v, k), muted = Math.abs(x) < 1e-12 ? ' class="muted"' : '';
    return `<tr${muted}><td>${swatch(col(k))}${esc(fname(k))} <span class="muted small">${k}</span></td><td>${sign}${fmt(x)}</td></tr>`;
  };
  const zone = (z, ins, outs, title) => {
    const ti = sum(ins.map(k => periodVal(v, k))), to = sum(outs.map(k => periodVal(v, k)));
    const sb = periodStore(v, z), ds = rateP(sb.e - sb.b), r = periodRes(v, `zone${z}`);
    const ok = closes(v, r);
    return `<tr class="zone"><td colspan="2">${title}</td></tr>`
      + ins.map(k => row(k, '+')).join('') + `<tr class="sum"><td>Total in</td><td>${fmt(ti)}</td></tr>`
      + outs.map(k => row(k, '−')).join('') + `<tr class="sum"><td>Total out</td><td>${fmt(to)}</td></tr>`
      + `<tr><td>Storage begin → end${perDay() ? ' <span class="muted small">(mm)</span>' : ''}</td><td>${fmt(sb.b, baseUnit())} → ${fmt(sb.e, baseUnit())}</td></tr>`
      + `<tr><td>ΔS</td><td>${ds >= 0 ? '+' : ''}${fmt(ds)}</td></tr>`
      + `<tr class="sum ${ok ? 'ok' : 'bad'}"><td>Residual (in − out − ΔS)</td><td><span class="stat"><span class="ico">${ok ? '✓' : '✗'}</span>${fmtRes(r)}</span></td></tr>`;
  };
  // whole profile (zone 1 + zone 2; internal fluxes cancel)
  const extIn = ['neerslag', 'aanvoer_opp', 'aanvoer_gw', 'aanvoer_peil', 'kwel'];
  const extOut = ['eta', 'overstort2', 'wegzijging'];
  const ti = sum(extIn.map(k => periodVal(v, k))), to = sum(extOut.map(k => periodVal(v, k)));
  const s1 = periodStore(v, 1), s2 = periodStore(v, 2), ds = rateP((s1.e - s1.b) + (s2.e - s2.b));
  const r = ti - to - ds, ok = closes(v, r, 2);
  const head = perDay() ? `mm/d <span class="muted small">(÷ ${periodDays()} d)</span>` : U;
  $('balance-table').innerHTML = `<table class="bal"><thead><tr><th>Term</th><th>${head}</th></tr></thead><tbody>`
    + zone(1, Z1_IN, Z1_OUT, 'Zone 1 · root zone')
    + zone(2, Z2_IN, Z2_OUT, 'Zone 2 · groundwater zone')
    + `<tr class="zone"><td colspan="2">Whole profile (zone 1 + 2)</td></tr>
       <tr><td>External in (P + irrigation + supply peil + kwel)</td><td>+${fmt(ti)}</td></tr>
       <tr><td>External out (ETa + overflow + wegzijging)</td><td>−${fmt(to)}</td></tr>
       <tr><td>ΔS zone 1 + zone 2</td><td>${ds >= 0 ? '+' : ''}${fmt(ds)}</td></tr>
       <tr class="sum ${ok ? 'ok' : 'bad'}"><td>Residual</td><td><span class="stat"><span class="ico">${ok ? '✓' : '✗'}</span>${fmtRes(r)}</span></td></tr>
       <tr class="zone"><td colspan="2">Evapotranspiration: ETa = Epot·Kc·ks − tekort</td></tr>
       <tr><td>${swatch(col('eta'))}Potential (Epot × Kc)</td><td>${fmt(periodVal(v, 'epot_x_kc'))}</td></tr>
       <tr><td>${swatch(col('reductie_ks'))}Reduction by moisture stress (1 − ks)</td><td>−${fmt(periodVal(v, 'reductie_ks'))}</td></tr>
       <tr><td>${swatch(col('tekort_vocht'))}Storage exhausted <span class="muted small">tekort_vocht</span></td><td>−${fmt(periodVal(v, 'tekort_vocht'))}</td></tr>
       <tr class="sum"><td>Actual (ETa)</td><td>${fmt(periodVal(v, 'eta'))}</td></tr>
       <tr class="zone"><td colspan="2">Exchange with surface water</td></tr>
       ${row('aanvoer_opp', '')}${row('aanvoer_peil', '')}${row('doorspoeling', '')}
       <tr class="sum"><td>Supplied (aanvoer_opp + aanvoer_peil + doorspoeling)</td><td>${fmt(periodVal(v, 'aanvoer_ow'))}</td></tr>
       ${row('overstort2', '')}${row('afvoer_spoeling_bypass', '')}
       <tr class="sum"><td>Discharged <span class="muted small">water_afgevoerd</span></td><td>${fmt(periodVal(v, 'water_afgevoerd'))}</td></tr>
       <tr class="sum"><td>Net discharge (afgevoerd − aangevoerd)</td><td>${fmt(periodVal(v, 'water_afgevoerd') - periodVal(v, 'aanvoer_ow'))}</td></tr>
       </tbody></table>`;
  $('bal-period').textContent = periodLabel(true);
}

function updateTimebar() {
  $('dekade-label').textContent = S.year ? 'Whole year (36 dekaden)' : `${S.cum ? 'Up to dekade' : 'Dekade'} ${S.dek} · ${dekLabel(S.dek)}`;
  document.querySelectorAll('.per-lbl').forEach(e => { e.textContent = S.cum ? 'cumulative from 1 January' : 'per dekade'; });
  $('dekade').disabled = S.year;
}

/* --------------------------------------------------------------- inspect tab */
function selectedProfiles() {
  const f = filtered();
  if (S.sel === AGG) return f;
  const p = S.data.profiles.find(q => q.id === S.sel);
  return p ? [p] : f;
}

function renderInspect() {
  const profs = selectedProfiles();
  if (!profs.length) { $('profile-title').textContent = 'No profiles match the filter'; return; }
  const v = S.view = buildView(profs, S.unit);
  const U = unitLbl();
  document.querySelectorAll('.unit-lbl').forEach(e => { e.textContent = U; });
  document.querySelectorAll('.sto-lbl').forEach(e => { e.textContent = stoLbl(); });
  if (S.sel === AGG) {
    $('profile-title').textContent = `${S.unit !== 'm3' ? 'Area-weighted mean' : 'Sum'} of ${v.n} profile${v.n > 1 ? 's' : ''}`;
    $('profile-sub').textContent = `${Object.values(S.filters).filter(Boolean).join(' · ') || 'All profiles'} · ${(v.area / 1e6).toFixed(2)} km²`;
  } else {
    const p = profs[0];
    $('profile-title').textContent = p.id.replaceAll('|', ' · ');
    $('profile-sub').textContent = `Soil: ${p.bodemtype} · Land use: ${p.landgebruik} · Management: ${p.beheer} · ${(p.area_m2 / 1e4).toFixed(1)} ha`;
  }
  updateTimebar();

  safe('conceptual figure', () => drawConcept(v));
  safe('balance table', () => balanceTable(v));

  // storages and ks are states: never accumulated
  const s1 = [
    { label: 'Before ET (after rain, capillary rise and sprinkling)', color: 'var(--c-storage-pre)', values: v.s.voorraad1_voor_et },
    { label: 'End of dekade (after ET)', color: col('storage'), values: v.s.voorraad1_einde },
    { label: 'Capacity (smax1)', color: 'var(--text-secondary)', values: new Array(ND).fill(v.cap[1]), dash: true },
  ];
  if (v.crit1 != null) s1.push({ label: 'Critical level: moisture stress (ks < 1) below it', color: col('reductie_ks'), values: new Array(ND).fill(v.crit1), dash: true });
  legend('lg-s1', s1.map(s => ({ label: s.label, color: s.color, kind: s.dash ? 'ln dash' : 'ln' })));
  timeChart($('ch-s1'), { lines: s1, height: 200, state: true, tipFmt: fmtS, domain: [0, v.cap[1] * 1.05] });
  timeChart($('ch-s2'), { lines: [{ label: 'Storage zone 2, end of dekade', color: col('storage'), values: v.s.voorraad2_einde }], height: 180, state: true, tipFmt: fmtS });

  const mk = k => ({ key: k, label: fname(k), color: col(k), values: toChart(v.s[k].map((_, i) => fluxAt(v, k, i))) });
  const fluxChart = (id, lg, ins, outs, z) => {
    const ai = ins.filter(k => active(v, k)), ao = outs.filter(k => active(v, k));
    // cumulative ΔS = storage at the end of the dekade − storage on 1 January
    const ds = toChart(v.s[`voorraad${z}_einde`].map((e, i) => e - v.s[`voorraad${z}_begin`][i]));
    const dsS = { label: S.cum ? `ΔS zone ${z} since 1 January` : `ΔS zone ${z}`, color: 'var(--c-ds)', values: ds };
    const res = toChart(v.res['zone' + z]);
    legend(lg, [...ai.map(k => ({ label: `+ ${fname(k)}`, color: col(k) })), ...ao.map(k => ({ label: `− ${fname(k)}`, color: col(k) })),
      { label: dsS.label, color: dsS.color, kind: 'dot' }], [...ins, ...outs].filter(k => !active(v, k)));
    timeChart($(id), {
      pos: ai.map(mk), neg: ao.map(mk), dots: [dsS], height: 260,
      tipExtra: i => `<tr><td></td><td class="muted">residual</td><td class="v">${fmtRes(res[i])}</td></tr>`,
    });
  };
  fluxChart('ch-z1', 'lg-z1', Z1_IN, Z1_OUT, 1);
  fluxChart('ch-z2', 'lg-z2', Z2_IN, Z2_OUT, 2);

  // surface water: discharged to it (water_afgevoerd = overstort2 + bypass) up, supplied from it
  // (aanvoer_opp + aanvoer_peil + doorspoeling) down, line = net discharge. Same terms as the surface water box.
  const SW_OUT = ['overstort2', 'afvoer_spoeling_bypass'], SW_IN = ['aanvoer_opp', 'aanvoer_peil', 'doorspoeling'];
  const swOut = SW_OUT.filter(k => active(v, k)), swIn = SW_IN.filter(k => active(v, k));
  const net = { label: 'Net discharge (afgevoerd − aangevoerd)', color: 'var(--c-ds)',
    values: toChart(v.s.water_afgevoerd.map((x, i) => x - v.s.aanvoer_ow[i])) };
  legend('lg-sw', [...swOut.map(k => ({ label: `+ ${fname(k)}`, color: col(k) })), ...swIn.map(k => ({ label: `− ${fname(k)}`, color: col(k) })),
    { label: net.label, color: net.color, kind: 'ln' }], [...SW_OUT, ...SW_IN].filter(k => !active(v, k)));
  if (!v.owShare.length) {
    $('sw-title').textContent = 'Surface water exchange';
    $('sw-sub').textContent = ': discharged to surface water up, supplied from it down; line = net discharge';
    timeChart($('ch-sw'), { pos: swOut.map(mk), neg: swIn.map(mk), lines: [net], height: 230, zero: true });
  } else safe('open water chart', () => openWaterChart(v));

  const et = [
    { label: 'Potential (Epot × Kc)', color: col('eta'), values: toChart(v.s.epot_x_kc), dash: true },
    { label: 'Actual (ETa)', color: col('eta'), values: toChart(v.s.eta) },
  ];
  const rks = { label: 'Reduction by moisture stress, Epot·Kc·(1−ks)', color: 'var(--c-reductie_ks)', values: toChart(v.s.reductie_ks) };
  const tek = { label: 'Storage exhausted (tekort_vocht)', color: 'var(--c-tekort_vocht)', values: toChart(v.s.tekort_vocht) };
  legend('lg-et', [{ label: et[0].label, color: et[0].color, kind: 'ln dash' }, { label: et[1].label, color: et[1].color, kind: 'ln' },
    { label: 'Gap Epot·Kc − ETa:', color: 'transparent' }, { label: rks.label, color: rks.color }, { label: tek.label, color: tek.color }]);
  timeChart($('ch-et'), { lines: et, pos: [rks, tek], height: 200 });
  timeChart($('ch-ks'), { lines: [{ label: 'ks', color: col('storage'), values: v.s.ks }], domain: [0, 1], height: 200, tipFmt: x => x.toFixed(3), state: true });

  const r1 = { label: 'Zone 1', color: 'var(--c-zone1)', values: toChart(v.res.zone1) }, r2 = { label: 'Zone 2', color: 'var(--c-zone2)', values: toChart(v.res.zone2) };
  legend('lg-res', [{ label: 'Zone 1 residual', color: r1.color, kind: 'dot' }, { label: 'Zone 2 residual', color: r2.color, kind: 'dot' }]);
  const mx = Math.max(...v.res.zone1.map(Math.abs), ...v.res.zone2.map(Math.abs));
  const dom = Math.max(...r1.values.map(Math.abs), ...r2.values.map(Math.abs)) * 1.3 || 1e-15;
  timeChart($('ch-res'), { dots: [r1, r2], domain: [-dom, dom], height: 170, yfmt: t => t === 0 ? '0' : t.toExponential(1), nticks: 4, tipFmt: fmtRes });
  const mxE = Math.max(...v.resExport.zone1.map(Math.abs), ...v.resExport.zone2.map(Math.abs));
  const ok = mx <= v.tol;
  const SU = stoLbl(); // the closure note is in mm (or m3) per dekade, also in the mm/d view
  $('res-note').innerHTML = `<span class="stat ${ok ? 'ok' : 'bad'}"><span class="ico">${ok ? '✓' : '✗'}</span>
    ${ok ? 'Balance closes in every dekade' : 'Balance does NOT close in every dekade'}</span>:
    max |residual| recomputed in browser ${fmtRes(mx)} ${SU} (from values rounded to 1e-9 mm),
    from the full-precision Python export ${fmtRes(mxE)} ${SU}. Tolerance ${fmtRes(v.tol)} ${SU} per dekade.
    The axis is scaled to the residuals themselves, so floating-point noise looks large here.`;

  dataTable(v);
}

/* open water balance of the bucket(s) of the selection (pro rata for a subset): in up, out down, dot = ΔS.
   doorspoeling comes from outside the region to the land and reaches the open water through the bypass,
   so it is drawn as a reference line, not as a term of the open water balance. */
function openWaterChart(v) {
  const s = v.s;
  const T = (k, label, color) => ({ k, label, color, values: s[k] });
  const ins = [
    T('owl_overstort2', 'Overflow zone 2 from the land', col('overstort2')),
    T('owl_afvoer_spoeling_bypass', 'Flushing water from the land (bypass)', col('afvoer_spoeling_bypass')),
    T('ow_neerslag', 'Precipitation on open water', col('ow_neerslag')),
    T('ow_kwel', 'Kwel into open water', col('ow_kwel')),
    T('ow_extern', 'Inlet from outside the region (extern)', col('ow_extern')),
  ];
  const outs = [
    T('owl_aanvoer_opp', 'Supply to the land: irrigation (aanvoer opp)', col('aanvoer_opp')),
    T('owl_aanvoer_peil', 'Supply to the land: level management (aanvoer peil)', col('aanvoer_peil')),
    T('ow_verdamping', 'Open water evaporation', col('ow_verdamping')),
    T('ow_wegzijging', 'Wegzijging from open water', col('ow_wegzijging')),
    T('ow_afvoer', 'Discharge out of the region (afvoer)', col('ow_afvoer')),
  ];
  const act = t => t.values.some(x => Math.abs(x) > 1e-12);
  const ai = ins.filter(act), ao = outs.filter(act);
  const dsArr = s.ow_voorraad_eind.map((x, i) => x - s.ow_voorraad_begin[i]);
  const resArr = dsArr.map((d, i) => sum(ins.map(t => t.values[i])) - sum(outs.map(t => t.values[i])) - d);
  const ser = t => ({ label: t.label, color: t.color, values: toChart(t.values) });
  const ds = { label: S.cum ? 'ΔS open water since 1 January' : 'ΔS open water', color: 'var(--c-ds)', values: toChart(dsArr) };
  const fl = { label: 'Flushing supply (doorspoeling), from outside to the land', color: col('doorspoeling'), values: toChart(s.owl_doorspoeling), dash: true };
  const res = toChart(resArr);
  const sub = v.owShare.map(o => `${o.klasse}${o.f < 0.9999 ? ` (${Math.round(100 * o.f)}% pro rata)` : ''}`).join(' + ');
  $('sw-title').textContent = `Open water balance: ${sub}`;
  $('sw-sub').textContent = ': in up, out down; dot = storage change';
  legend('lg-sw', [...ai.map(t => ({ label: `+ ${t.label}`, color: t.color })), ...ao.map(t => ({ label: `− ${t.label}`, color: t.color })),
    { label: ds.label, color: ds.color, kind: 'dot' }, { label: fl.label, color: fl.color, kind: 'ln dash' }],
    [...ins, ...outs].filter(t => !act(t)).map(t => t.label));
  timeChart($('ch-sw'), { pos: ai.map(ser), neg: ao.map(ser), dots: [ds], lines: [fl], height: 260, zero: true,
    tipExtra: i => `<tr><td></td><td class="muted">residual</td><td class="v">${fmtRes(res[i])}</td></tr>` });
}

const TABLE_COLS = ['voorraad1_begin', 'voorraad1_voor_et', 'voorraad1_einde', 'voorraad2_begin', 'voorraad2_einde', 'neerslag', 'epot_x_kc', 'eta',
  'beregening', 'aanvoer_opp', 'aanvoer_gw', 'doorspoeling', 'capillaire_opstijging', 'percolatie', 'afvoer_spoeling_bypass',
  'aanvoer_peil', 'kwel', 'wegzijging', 'overstort2', 'water_afgevoerd', 'reductie_ks', 'tekort_vocht', 'ks'];
function dataTable(v) {
  // per dekade; in mm/d the fluxes (not the storages) are divided by the days of the dekade
  const isSto = c => c.startsWith('voorraad');
  const sfx = c => c === 'ks' ? '' : isSto(c) || !perDay() ? '_' + baseUnit() : '_mm_d';
  const conv = (c, x, i) => perDay() && c !== 'ks' && !isSto(c) ? x / NDAYS[i] : x;
  const rsfx = perDay() ? '_mm_d' : '';
  const head = ['dekade', 'period', 'days', ...TABLE_COLS.map(c => c + sfx(c)), 'rest_zone1' + rsfx, 'rest_zone2' + rsfx];
  const rows = [];
  for (let i = 0; i < ND; i++) rows.push([i + 1, dekLabel(i + 1), NDAYS[i], ...TABLE_COLS.map(c => conv(c, v.s[c][i], i)),
    conv('rest', v.res.zone1[i], i), conv('rest', v.res.zone2[i], i)]);
  S.tableCsv = [head.join(','), ...rows.map(r => r.join(','))].join('\n');
  $('data-table').innerHTML = `<table class="dt"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>`
    + rows.map(r => `<tr${!S.year && r[0] === S.dek ? ' style="background:var(--wash)"' : ''} data-d="${r[0]}">${r.map((x, j) => `<td${j === 1 ? ' class="l"' : ''}>${j < 3 ? x : j >= head.length - 2 ? fmtRes(x) : head[j] === 'ks' ? x.toFixed(3) : fmt(x, isSto(head[j]) ? baseUnit() : S.unit)}</td>`).join('')}</tr>`).join('')
    + '</tbody></table>';
  $('data-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { S.year = false; $('year-mode').checked = false; setDek(+tr.dataset.d); });
}

/* --------------------------------------------------------------- closure tab */
function renderClosure() {
  $('export-checks').innerHTML = S.data.checks.map(c => `<li class="${c.ok ? 'ok' : 'bad'}"><span class="stat"><span class="ico">${c.ok ? '✓' : '✗'}</span>${c.ok ? 'pass' : 'FAIL'}</span><span>${esc(c.name)}</span><span class="d">${esc(c.detail)}</span></li>`).join('');
  const U = stoLbl(); // annual totals: mm also in the mm/d view
  document.querySelectorAll('.sto-lbl').forEach(e => { e.textContent = U; });
  const rows = filtered().map(p => {
    const v = buildView([p], S.unit);
    const tot = ks => sum(ks.map(k => sum(v.s[k].map((_, i) => fluxAt(v, k, i)))));
    const z = (n, ins, outs) => {
      const i = tot(ins), o = tot(outs), ds = v.s[`voorraad${n}_einde`][ND - 1] - v.s[`voorraad${n}_begin`][0];
      return [i, o, ds, i - o - ds];
    };
    const a = z(1, Z1_IN, Z1_OUT), b = z(2, Z2_IN, Z2_OUT);
    const mxB = Math.max(...v.res.zone1.map(Math.abs), ...v.res.zone2.map(Math.abs));
    const mxE = Math.max(...p.residual_mm.zone1.map(Math.abs), ...p.residual_mm.zone2.map(Math.abs));
    const ok = mxB <= v.tol && mxE <= S.data.tolerance_mm && Math.abs(a[3]) <= v.tol * ND && Math.abs(b[3]) <= v.tol * ND;
    return { id: p.id, vals: [p.area_m2 / 1e4, ...a, ...b, mxB, mxE], ok };
  });
  const heads = ['Area (ha)', 'Z1 in', 'Z1 out', 'ΔS₁', 'rest₁', 'Z2 in', 'Z2 out', 'ΔS₂', 'rest₂', `max |rest| browser (${U})`, 'max |rest| export (mm)'];
  if (S.sort) rows.sort((x, y) => S.sort.dir * (S.sort.col < 0 ? x.id.localeCompare(y.id) : x.vals[S.sort.col] - y.vals[S.sort.col]));
  const isRes = j => [4, 8, 9, 10].includes(j);
  $('closure-table').innerHTML = `<table class="dt"><thead><tr><th data-c="-1">Profile</th>${heads.map((h, j) => `<th data-c="${j}">${h}</th>`).join('')}<th>Closes</th></tr></thead><tbody>`
    + rows.map(r => `<tr data-id="${esc(r.id)}"><td class="l">${esc(r.id)}</td>${r.vals.map((x, j) => `<td>${j === 0 ? x.toFixed(1) : isRes(j) ? fmtRes(x) : fmt(x, baseUnit())}</td>`).join('')}
      <td><span class="stat ${r.ok ? 'ok' : 'bad'}"><span class="ico">${r.ok ? '✓' : '✗'}</span>${r.ok ? 'yes' : 'no'}</span></td></tr>`).join('')
    + '</tbody></table>';
  $('closure-table').querySelectorAll('th[data-c]').forEach(th => th.onclick = () => {
    const c = +th.dataset.c;
    S.sort = { col: c, dir: S.sort?.col === c ? -S.sort.dir : (c < 0 ? 1 : -1) };
    renderClosure();
  });
  $('closure-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { S.sel = tr.dataset.id; setTab('inspect'); renderAll(); });
}

/* --------------------------------------------------------------- compare tab */
const CMP_VARS = ['neerslag', 'eta', 'epot_x_kc', 'reductie_ks', 'tekort_vocht','percolatie', 'capillaire_opstijging', 'beregening', 'aanvoer_opp', 'aanvoer_gw',
  'aanvoer_peil', 'kwel', 'wegzijging', 'overstort2', 'water_afgevoerd', 'delta_s1', 'delta_s2'];
const CMP_LABEL = { epot_x_kc: 'Potential ET (Epot × Kc)', tekort_vocht: 'ET deficit: storage exhausted (tekort_vocht)', reductie_ks: 'ET reduction by moisture stress', beregening: 'Irrigation, total', water_afgevoerd: 'Discharge to surface water', delta_s1: 'ΔS zone 1 over the year', delta_s2: 'ΔS zone 2 over the year' };
function renderCompare() {
  const sel = $('cmp-var');
  if (!sel.options.length) {
    sel.innerHTML = CMP_VARS.map(k => `<option value="${k}">${esc(CMP_LABEL[k] || fname(k))}</option>`).join('');
    sel.value = S.cmpVar;
    sel.onchange = () => { S.cmpVar = sel.value; renderCompare(); };
  }
  const k = S.cmpVar;
  const rows = filtered().map(p => {
    const v = buildView([p], S.unit);
    let x;
    if (k === 'delta_s1' || k === 'delta_s2') { const z = k.slice(-1); x = v.s[`voorraad${z}_einde`][ND - 1] - v.s[`voorraad${z}_begin`][0]; }
    else x = sum(v.s[k].map((_, i) => fluxAt(v, k, i)));
    if (perDay()) x /= CUMDAYS[ND - 1]; // mean rate over the year
    return { id: p.id, x };
  }).sort((a, b) => b.x - a.x);
  $('cmp-title').textContent = perDay() ? 'Mean rate over the year per profile' : 'Annual total per profile';
  const host = $('ch-compare');
  host.innerHTML = '';
  if (!rows.length) return;
  const W = Math.max(480, host.clientWidth), rowH = 20, m = { l: 300, r: 70, t: 22, b: 8 };
  const H = m.t + m.b + rows.length * rowH;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}` }, host);
  const lo = Math.min(0, ...rows.map(r => r.x)), hi = Math.max(0, ...rows.map(r => r.x));
  const sc = niceScale(lo, hi, 5), X = x => m.l + (x - sc.min) / (sc.max - sc.min) * (W - m.l - m.r);
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  sc.ticks.forEach(t => { el('line', { x1: X(t), x2: X(t), y1: m.t, y2: H - m.b }, g); el('text', { x: X(t), y: 12, 'text-anchor': 'middle' }, tk, axisFmt(t)); });
  const color = ['delta_s1', 'delta_s2'].includes(k) ? col('storage')
    : { beregening: col('aanvoer_opp'), water_afgevoerd: col('overstort2'), epot_x_kc: col('eta') }[k] || col(k);
  rows.forEach((r, i) => {
    const y = m.t + i * rowH, bh = 12, x0 = X(0), x1 = X(r.x);
    const isSel = r.id === S.sel;
    el('text', { x: m.l - 8, y: y + rowH / 2 + 4, 'text-anchor': 'end', 'font-weight': isSel ? 700 : 400 }, svg, r.id.replaceAll('|', ' · '));
    const w = Math.abs(x1 - x0);
    if (w > 0.3) el('path', { d: barPath(Math.min(x0, x1), y + (rowH - bh) / 2, w, bh, null) }, svg).style.fill = color;
    el('text', { x: r.x >= 0 ? x1 + 6 : x1 - 6, y: y + rowH / 2 + 4, 'text-anchor': r.x >= 0 ? 'start' : 'end' }, svg, fmt(r.x));
    const hit = el('rect', { x: 0, y, width: W, height: rowH, fill: 'transparent', style: 'cursor:pointer' }, svg);
    hit.addEventListener('mousemove', ev => showTip(`<div class="tt-h">${esc(r.id)}</div>${esc(sel.selectedOptions[0].text)}: <b>${fmtU(r.x)}</b>`, ev));
    hit.addEventListener('mouseleave', hideTip);
    hit.addEventListener('click', () => { S.sel = r.id; setTab('inspect'); renderAll(); });
  });
  if (sc.min < 0) el('line', { class: 'base', x1: X(0), x2: X(0), y1: m.t, y2: H - m.b }, svg);
}

/* ------------------------------------------------------- region & open water */
/* Open water buckets (sheet Open_water, m3, all terms positive). Colours reuse the matching land flux. */
const OW = {
  neerslag: { label: 'Precipitation on open water', color: col('neerslag') },
  kwel: { label: 'Kwel into open water', color: col('kwel') },
  instroom_land: { label: 'Discharge from the land', color: col('overstort2') },
  extern: { label: 'External (extern): inlet; in brackets: shortage directly to the land', color: 'var(--c-extern)' },
  verdamping: { label: 'Open water evaporation', color: col('eta') },
  wegzijging: { label: 'Wegzijging from open water', color: col('wegzijging') },
  onttrekking_land: { label: 'Supply to the land (aanvoer opp + peil)', color: col('aanvoer_opp') },
  afvoer: { label: 'Discharge out of the region (afvoer)', color: 'var(--c-afvoer)' },
};
const OW_IN = ['neerslag', 'kwel', 'instroom_land', 'extern'], OW_OUT = ['verdamping', 'wegzijging', 'onttrekking_land', 'afvoer'];
/* extern flows into the peilbeheerd bucket (inlet that keeps the level); for the niet peilbeheerd bucket (and a bucket
   without area) it is the shortage the bucket could not deliver, which goes directly to the land (model: openwater.py) */
const externDirect = b => b.klasse !== 'peilbeheerd' || b.area_m2 <= 0;
const owIn = b => externDirect(b) ? OW_IN.filter(k => k !== 'extern') : OW_IN;

/** Region series (land = all profiles, ignoring the filter; + open water) in m3, or in mm over the region area. */
function buildRegion(unit) {
  const land = buildView(S.data.profiles, 'm3'), buckets = S.data.open_water;
  const aLand = land.area, aOw = sum(buckets.map(b => b.area_m2)), A = aLand + aOw;
  const cv = arr => unit === 'm3' ? arr.slice() : arr.map(x => x / A * 1000);
  const owSum = k => land.s.neerslag.map((_, i) => sum(buckets.map(b => b.series[k][i])));
  const ls = land.s;
  const r = {
    area: A, aLand, aOw,
    // name -> {label, color, values (current unit), group}
    terms: {
      neerslag_land: { label: 'Precipitation on land', color: col('neerslag'), values: cv(ls.neerslag), dir: 1 },
      neerslag_ow: { label: 'Precipitation on open water', color: col('neerslag'), values: cv(owSum('neerslag')), dir: 1, ow: true },
      kwel_land: { label: 'Kwel on land', color: col('kwel'), values: cv(ls.kwel), dir: 1 },
      kwel_ow: { label: 'Kwel into open water', color: col('kwel'), values: cv(owSum('kwel')), dir: 1, ow: true },
      aanvoer_gw: { label: 'Irrigation from groundwater (aanvoer GW)', color: col('aanvoer_gw'), values: cv(ls.aanvoer_gw), dir: 1 },
      doorspoeling: { label: 'Flushing supply (doorspoeling)', color: col('doorspoeling'), values: cv(ls.doorspoeling), dir: 1 },
      extern: { label: 'External: inlet / shortage open water', color: 'var(--c-extern)', values: cv(owSum('extern')), dir: 1 },
      eta_land: { label: 'ETa land', color: col('eta'), values: cv(ls.eta), dir: -1 },
      verdamping_ow: { label: 'Open water evaporation', color: col('eta'), values: cv(owSum('verdamping')), dir: -1, ow: true },
      wegzijging_land: { label: 'Wegzijging land', color: col('wegzijging'), values: cv(ls.wegzijging.map(x => -x)), dir: -1 },
      wegzijging_ow: { label: 'Wegzijging open water', color: col('wegzijging'), values: cv(owSum('wegzijging')), dir: -1, ow: true },
      afvoer: { label: 'Discharge out of the region (afvoer)', color: 'var(--c-afvoer)', values: cv(owSum('afvoer')), dir: -1 },
    },
    dsLand: cv(ls.voorraad1_einde.map((x, i) => x + ls.voorraad2_einde[i] - ls.voorraad1_begin[i] - ls.voorraad2_begin[i])),
    dsOw: cv(owSum('voorraad_eind').map((x, i) => x - owSum('voorraad_begin')[i])),
    landToOw: cv(ls.water_afgevoerd), owToLand: cv(owSum('onttrekking_land')),
    buckets: buckets.map(b => ({ ...b, s: Object.fromEntries(Object.entries(b.series).map(([k, a]) => [k, cv(a)])), res: cv(b.residual_m3) })),
  };
  // open water part of a term: lighter shade of the land colour
  for (const t of Object.values(r.terms)) if (t.ow) t.color = `color-mix(in oklab, ${t.color} 50%, var(--surface-1))`;
  const T = Object.values(r.terms);
  r.res = land.s.neerslag.map((_, i) => sum(T.map(t => t.dir * t.values[i])) - r.dsLand[i] - r.dsOw[i]);
  // tolerance per dekade in the current unit: tolerance_mm over the region area (at least 1e-3 m3)
  r.tol = Math.max(S.data.tolerance_mm * A / 1000, 1e-3) * (unit === 'm3' ? 1 : 1000 / A);
  return r;
}

function renderRegion() {
  const has = !!S.data.open_water;
  $('region-none').hidden = has; $('region-body').hidden = !has;
  updateTimebar();
  if (!has) return;
  const R = buildRegion(S.unit), U = unitLbl();
  const pv = arr => rateP(sumRange(i => arr[i]));
  const km2 = a => `${(a / 1e6).toFixed(1)} km²`;
  $('region-sub').innerHTML = `Land ${km2(R.aLand)} (${S.data.profiles.length} profiles, all, regardless of the filter) · open water ${km2(R.aOw)}
    (${R.buckets.filter(b => b.area_m2 > 0).map(b => `${esc(b.klasse)} ${km2(b.area_m2)}`).join(', ') || 'none'}) · total ${km2(R.area)}.
    ${S.unit === 'm3' ? '' : 'mm = per m² of the whole region (land + open water).'}`;
  document.querySelectorAll('.reg-period').forEach(e => { e.textContent = periodLabel(true); });
  document.querySelectorAll('.reg-unit').forEach(e => { e.textContent = U; });
  const head = perDay() ? `mm/d <span class="muted small">(÷ ${periodDays()} d)</span>` : U;

  // --- region balance table
  const ins = Object.entries(R.terms).filter(([, t]) => t.dir > 0), outs = Object.entries(R.terms).filter(([, t]) => t.dir < 0);
  const row = (t, sign) => { const x = pv(t.values); return `<tr${Math.abs(x) < 1e-12 ? ' class="muted"' : ''}><td>${swatch(t.color)}${esc(t.label)}</td><td>${sign}${fmt(x)}</td></tr>`; };
  const ti = sum(ins.map(([, t]) => pv(t.values))), to = sum(outs.map(([, t]) => pv(t.values)));
  const dl = pv(R.dsLand), dw = pv(R.dsOw), rr = pv(R.res), ok = closes({ tol: R.tol }, rr);
  const sg = x => (x >= 0 ? '+' : '') + fmt(x);
  const extTot = pv(R.terms.aanvoer_gw.values) + pv(R.terms.extern.values) + pv(R.terms.doorspoeling.values);
  $('region-table').innerHTML = `<table class="bal"><thead><tr><th>Term</th><th>${head}</th></tr></thead><tbody>
    <tr class="zone"><td colspan="2">In</td></tr>${ins.map(([, t]) => row(t, '+')).join('')}<tr class="sum"><td>Total in</td><td>${fmt(ti)}</td></tr>
    <tr class="zone"><td colspan="2">Out</td></tr>${outs.map(([, t]) => row(t, '−')).join('')}<tr class="sum"><td>Total out</td><td>${fmt(to)}</td></tr>
    <tr class="zone"><td colspan="2">Storage change</td></tr>
    <tr><td>ΔS land (zone 1 + zone 2)</td><td>${sg(dl)}</td></tr>
    <tr><td>ΔS open water <span class="muted small">peilbeheerd: 0 (constant level)</span></td><td>${sg(dw)}</td></tr>
    <tr class="sum ${ok ? 'ok' : 'bad'}"><td>Residual (in − out − ΔS)</td><td><span class="stat"><span class="ico">${ok ? '✓' : '✗'}</span>${fmtRes(rr)}</span></td></tr>
    <tr class="zone"><td colspan="2">Water from outside the region</td></tr>
    ${row(R.terms.aanvoer_gw, '')}${row(R.terms.extern, '')}${row(R.terms.doorspoeling, '')}
    <tr class="sum"><td>Total from outside</td><td>${fmt(extTot)}</td></tr>
    <tr class="zone"><td colspan="2">Internal exchange land ↔ open water <span class="muted small">(not in the region balance)</span></td></tr>
    <tr><td>${swatch(col('overstort2'))}Land → open water <span class="muted small">water_afgevoerd</span></td><td>${fmt(pv(R.landToOw))}</td></tr>
    <tr><td>${swatch(col('aanvoer_opp'))}Open water → land <span class="muted small">aanvoer opp + aanvoer peil</span></td><td>${fmt(pv(R.owToLand))}</td></tr>
    </tbody></table>`;

  // --- open water table: one column per bucket
  const B = R.buckets;
  const cell = (b, k) => fmt(pv(b.s[k]));
  const direct = (b, k) => k === 'extern' && externDirect(b);
  const bCell = (b, k, sign) => direct(b, k)
    ? `<td class="muted" title="Shortage the bucket could not deliver: from outside the region directly to the land, not through the bucket">(${cell(b, k)})</td>`
    : `<td>${sign}${cell(b, k)}</td>`;
  const bRow = (k, sign) => `<tr${B.every(b => Math.abs(pv(b.s[k])) < 1e-12) ? ' class="muted"' : ''}><td>${swatch(OW[k].color)}${esc(OW[k].label)}</td>${B.map(b => bCell(b, k, sign)).join('')}</tr>`;
  const bSum = (ks, lbl) => `<tr class="sum"><td>${lbl}</td>${B.map(b => `<td>${fmt(sum(ks.filter(k => !direct(b, k)).map(k => pv(b.s[k]))))}</td>`).join('')}</tr>`;
  const bRes = B.map(b => { const x = pv(b.res); return { x, ok: closes({ tol: R.tol }, x) }; });
  $('ow-table').innerHTML = `<table class="bal"><thead><tr><th>Term (${head})</th>${B.map(b => `<th>${esc(b.klasse)}<div class="muted small">${km2(b.area_m2)}</div></th>`).join('')}</tr></thead><tbody>
    ${OW_IN.map(k => bRow(k, '+')).join('')}${bSum(OW_IN, 'Total in')}
    ${OW_OUT.map(k => bRow(k, '−')).join('')}${bSum(OW_OUT, 'Total out')}
    <tr><td>Storage begin → end <span class="muted small">(${stoLbl()})</span></td>${B.map(b => { const [a, z] = period(); return `<td>${fmt(b.s.voorraad_begin[a], baseUnit())} → ${fmt(b.s.voorraad_eind[z], baseUnit())}</td>`; }).join('')}</tr>
    <tr class="sum"><td>Residual (in − out − ΔS)</td>${bRes.map(r => `<td><span class="stat ${r.ok ? 'ok' : 'bad'}"><span class="ico">${r.ok ? '✓' : '✗'}</span>${fmtRes(r.x)}</span></td>`).join('')}</tr>
    <tr><td class="muted">Potential evaporation (Makkink × factor)</td>${B.map(b => `<td class="muted">${cell(b, 'verdamping_pot')}</td>`).join('')}</tr>
    </tbody></table>`;

  // --- charts (per dekade or cumulative; mm/d per day)
  const act = t => t.values.some(x => Math.abs(x) > 1e-12);
  const ser = t => ({ label: t.label, color: t.color, values: toChart(t.values) });
  const tIn = ins.map(([, t]) => t).filter(act), tOut = outs.map(([, t]) => t).filter(act);
  const dsT = { label: S.cum ? 'ΔS land + open water since 1 January' : 'ΔS land + open water', color: 'var(--c-ds)', values: toChart(R.dsLand.map((x, i) => x + R.dsOw[i])) };
  const resC = toChart(R.res);
  legend('lg-reg', [...tIn.map(t => ({ label: `+ ${t.label}`, color: t.color })), ...tOut.map(t => ({ label: `− ${t.label}`, color: t.color })),
    { label: dsT.label, color: dsT.color, kind: 'dot' }]);
  timeChart($('ch-reg'), { pos: tIn.map(ser), neg: tOut.map(ser), dots: [dsT], height: 280,
    tipExtra: i => `<tr><td></td><td class="muted">residual</td><td class="v">${fmtRes(resC[i])}</td></tr>` });

  const ext = ['aanvoer_gw', 'extern', 'doorspoeling'].map(k => R.terms[k]).filter(act);
  const extLine = { label: 'Total from outside', color: 'var(--c-ds)', values: toChart(R.terms.aanvoer_gw.values.map((x, i) => x + R.terms.extern.values[i] + R.terms.doorspoeling.values[i])) };
  legend('lg-ext', [...ext.map(t => ({ label: t.label, color: t.color })), { label: extLine.label, color: extLine.color, kind: 'ln' }]);
  timeChart($('ch-ext'), { pos: ext.map(ser), lines: [extLine], height: 200, zero: true });

  const host = $('ow-charts');
  host.innerHTML = B.filter(b => b.area_m2 > 0 || Object.values(b.s).some(a => a.some(x => Math.abs(x) > 1e-12))).map((b, j) => `
    <div class="card"><div class="card-h"><h3>Open water: ${esc(b.klasse)} <span class="per-lbl"></span>: in up, out down; dot = storage change</h3><span class="muted reg-unit">${U}</span></div>
    <div class="legend" id="lg-ow${j}"></div><div class="chart" id="ch-ow${j}"></div></div>`).join('');
  B.filter(b => b.area_m2 > 0 || Object.values(b.s).some(a => a.some(x => Math.abs(x) > 1e-12))).forEach((b, j) => {
    const mk = k => ({ label: OW[k].label, color: OW[k].color, values: toChart(b.s[k]) });
    const ai = owIn(b).filter(k => b.s[k].some(x => Math.abs(x) > 1e-12)), ao = OW_OUT.filter(k => b.s[k].some(x => Math.abs(x) > 1e-12));
    const ds = { label: 'ΔS', color: 'var(--c-ds)', values: toChart(b.s.voorraad_eind.map((x, i) => x - b.s.voorraad_begin[i])) };
    const res = toChart(b.res);
    legend(`lg-ow${j}`, [...ai.map(k => ({ label: `+ ${OW[k].label}`, color: OW[k].color })), ...ao.map(k => ({ label: `− ${OW[k].label}`, color: OW[k].color })),
      { label: ds.label, color: ds.color, kind: 'dot' }], [...owIn(b), ...OW_OUT].filter(k => !ai.includes(k) && !ao.includes(k)).map(k => OW[k].label));
    timeChart($(`ch-ow${j}`), { pos: ai.map(mk), neg: ao.map(mk), dots: [ds], height: 240,
      tipExtra: i => `<tr><td></td><td class="muted">residual</td><td class="v">${fmtRes(res[i])}</td></tr>` });
  });
  safe('LHM comparison', () => lhmCompare(R));
  document.querySelectorAll('.per-lbl').forEach(e => { e.textContent = S.cum ? 'cumulative from 1 January' : 'per dekade'; });
}

/* ------------------------------------------------- comparison with LHM demand */
/* LHM 4.3.3 demand (vraag) of the deelregio vs the model's demand on surface water; supply and shortage are not used.
   Model level management = peil supply to zone 2 + net loss of the open water, max(0, E + wegz − P − kwel) per dekade. */
const LHM_CATS = {
  totaal: { label: 'Total', lhm: 'totaal' },
  beregening: { label: 'Sprinkling', lhm: 'beregening' },
  peilbeheer: { label: 'Level management', lhm: 'peilbeheer' },
  doorspoeling: { label: 'Flushing', lhm: 'doorspoeling' },
};
function lhmCompare(R) {
  const L = S.data.lhm;
  $('lhm-card').hidden = !L;
  if (!L) return;
  const A = R.area, cv = arr => S.unit === 'm3' ? arr.slice() : arr.map(x => x / A * 1000);
  const land = buildView(S.data.profiles, 'm3').s;
  const owLoss = land.neerslag.map((_, i) => sum(R.buckets.map(b => Math.max(0,
    b.series.verdamping[i] + b.series.wegzijging[i] - b.series.neerslag[i] - b.series.kwel[i]))));
  const T = {  // model terms in the current unit
    aanvoer_opp: { label: 'Sprinkling from surface water (aanvoer opp)', color: col('aanvoer_opp'), values: cv(land.aanvoer_opp) },
    aanvoer_peil: { label: 'Peil supply to zone 2 (aanvoer peil)', color: col('aanvoer_peil'), values: cv(land.aanvoer_peil) },
    ow_loss: { label: 'Open water net loss max(0, E + wegz − P − kwel)', color: col('ow_verdamping'), values: cv(owLoss) },
    doorspoeling: { label: 'Flushing (doorspoeling)', color: col('doorspoeling'), values: cv(land.doorspoeling) },
  };
  const CAT_RDV = { totaal: ['aanvoer_opp', 'aanvoer_peil', 'ow_loss', 'doorspoeling'], beregening: ['aanvoer_opp'], peilbeheer: ['aanvoer_peil', 'ow_loss'], doorspoeling: ['doorspoeling'] };
  const lhmS = k => cv(L.series[k]);
  const rdvS = c => land.neerslag.map((_, i) => sum(CAT_RDV[c].map(k => T[k].values[i])));
  const pv = arr => rateP(sumRange(i => arr[i]));
  $('lhm-sub').textContent = `${L.source}, deelregio ${L.region}. Model: all ${S.data.profiles.length} profiles and the open water (regardless of the filter). `
    + (S.unit === 'm3' ? '' : 'mm = per m² of the whole region (land + open water) of the model, for LHM as well, so the volumes compare.');
  document.querySelectorAll('.lhm-period').forEach(e => { e.textContent = periodLabel(true); });
  const sg = x => (x >= 0 ? '+' : '') + fmt(x);
  const ratio = (a, b) => Math.abs(b) > 1e-9 ? `${Math.round(100 * a / b)}%` : '–';
  const line = (lbl, a, b, cls = '') => `<tr class="${cls}"><td>${lbl}</td><td>${a == null ? '<span class="muted">–</span>' : fmt(a)}</td>
    <td>${b == null ? '<span class="muted">–</span>' : fmt(b)}</td><td>${a == null || b == null ? '' : sg(a - b)}</td><td>${a == null || b == null ? '' : ratio(a, b)}</td></tr>`;
  const head = perDay() ? `mm/d <span class="muted small">(÷ ${periodDays()} d)</span>` : unitLbl();
  const ext = R.terms.extern.values.map((x, i) => x + R.terms.doorspoeling.values[i]);
  $('lhm-table').innerHTML = `<table class="bal cmp"><thead><tr><th>Demand (${head})</th><th>Model</th><th>LHM</th><th>Model − LHM</th><th>Model / LHM</th></tr></thead><tbody>
    ${line(`${swatch(T.aanvoer_opp.color)}Sprinkling from surface water <span class="muted small">aanvoer opp · vraag_beregening</span>`, pv(rdvS('beregening')), pv(lhmS('beregening')))}
    ${line(`${swatch(T.aanvoer_peil.color)}Level management <span class="muted small">peil + open water loss · vraag_peilbeheer (net)</span>`, pv(rdvS('peilbeheer')), pv(lhmS('peilbeheer')))}
    ${line(`<span class="indent">${esc(T.aanvoer_peil.label)}</span>`, pv(T.aanvoer_peil.values), null, 'muted')}
    ${line(`<span class="indent">${esc(T.ow_loss.label)}</span>`, pv(T.ow_loss.values), null, 'muted')}
    ${line(`${swatch(T.doorspoeling.color)}Flushing <span class="muted small">doorspoeling · vraag_doorspoeling (Mozart + district model)</span>`, pv(rdvS('doorspoeling')), pv(lhmS('doorspoeling')))}
    ${line('<b>Total demand on surface water</b> <span class="muted small">vraag_Totaal</span>', pv(rdvS('totaal')), pv(lhmS('totaal')), 'sum')}
    ${line(`${swatch('var(--c-extern)')}Inlet from outside the region <span class="muted small">extern + doorspoeling: the open water nets discharge from the land</span>`, pv(ext), null, 'muted')}
    ${line(`${swatch(col('aanvoer_gw'))}Sprinkling from groundwater <span class="muted small">not a surface water demand in LHM</span>`, pv(R.terms.aanvoer_gw.values), null, 'muted')}
    </tbody></table>`;

  const c = S.lhmCat, ks = CAT_RDV[c];
  const act = k => T[k].values.some(x => Math.abs(x) > 1e-12);
  const bars = ks.filter(act).map(k => ({ label: `Model: ${T[k].label}`, color: T[k].color, values: toChart(T[k].values) }));
  const ref = { label: `LHM: vraag_${c === 'totaal' ? 'Totaal' : c}`, color: 'var(--c-lhm)', values: toChart(lhmS(LHM_CATS[c].lhm)) };
  const lines = [ref];
  if (bars.length > 1) lines.push({ label: 'Model: sum', color: 'var(--c-ds)', values: toChart(rdvS(c)), dash: true });
  legend('lg-lhm', [...bars, ...lines.map(l => ({ label: l.label, color: l.color, kind: l.dash ? 'ln dash' : 'ln' }))],
    ks.filter(k => !act(k)).map(k => T[k].label));
  timeChart($('ch-lhm'), { pos: bars, lines, height: 250, zero: true });
}

/* ------------------------------------------------------------------ sidebar */
function renderSidebar() {
  const f = filtered();
  if (S.sel !== AGG && !f.some(p => p.id === S.sel)) S.sel = AGG;
  $('n-profiles').textContent = `(${f.length})`;
  const okP = p => Math.max(...p.residual_mm.zone1.map(Math.abs), ...p.residual_mm.zone2.map(Math.abs)) <= S.data.tolerance_mm;
  const allOk = f.every(okP);
  const item = (id, name, area, ok, cls = '') => `<li class="${cls}${S.sel === id ? ' sel' : ''}" data-id="${esc(id)}" role="option" aria-selected="${S.sel === id}">
    <span class="stat ${ok ? 'ok' : 'bad'}" title="${ok ? 'balance closes' : 'balance does not close'}"><span class="ico">${ok ? '✓' : '✗'}</span></span>
    <span>${esc(name)}</span><span class="a">${area}</span></li>`;
  const km2 = a => a >= 1e6 ? (a / 1e6).toFixed(1) + ' km²' : (a / 1e4).toFixed(1) + ' ha';
  $('profile-list').innerHTML = item(AGG, S.unit !== 'm3' ? 'All in filter (area-weighted)' : 'All in filter (sum)', km2(sum(f.map(p => p.area_m2))), allOk, 'agg')
    + f.map(p => item(p.id, `${p.landgebruik} · ${p.beheer}${S.filters.bodemtype ? '' : ' · ' + p.bodemtype}`, km2(p.area_m2), okP(p))).join('');
  $('profile-list').querySelectorAll('li').forEach(li => li.onclick = () => { S.sel = li.dataset.id; renderAll(); });

  const all = S.data.profiles, nOk = all.filter(okP).length;
  const mx = Math.max(...all.flatMap(p => [...p.residual_mm.zone1, ...p.residual_mm.zone2].map(Math.abs)));
  const good = nOk === all.length && S.data.checks.every(c => c.ok);
  const gs = $('global-status');
  gs.className = 'status-pill ' + (good ? 'ok' : 'bad');
  gs.innerHTML = `<span class="ico">${good ? '✓' : '✗'}</span> ${nOk}/${all.length} profiles close · max |rest| ${fmtRes(mx)} mm`;
  gs.title = 'Per-dekade water balance closure of zone 1 and zone 2, full-precision export';
}

/* ----------------------------------------------------------------- controls */
function renderAll() {
  safe('sidebar', renderSidebar);
  if (S.tab === 'inspect') safe('inspect', renderInspect);
  if (S.tab === 'closure') safe('closure', renderClosure);
  if (S.tab === 'compare') safe('compare', renderCompare);
  if (S.tab === 'region') safe('region', renderRegion);
}
/* re-render after a change of the period (dekade, cumulative, whole year) */
function renderPeriod() {
  if (S.tab === 'region') safe('region', renderRegion);
  else safe('inspect', renderInspect);
}
function setDek(d) {
  S.dek = d;
  $('dekade').value = d;
  renderPeriod();
}
/* make runtime errors visible instead of silently freezing part of the page */
function showError(msg) {
  let b = $('err-banner');
  if (!b) {
    b = document.createElement('div');
    b.id = 'err-banner';
    b.style.cssText = 'position:fixed;bottom:12px;right:12px;z-index:99;max-width:520px;padding:10px 14px;border-radius:8px;background:#d03b3b;color:#fff;font:13px system-ui;white-space:pre-wrap';
    b.onclick = () => b.remove();
    document.body.appendChild(b);
  }
  b.textContent = '✗ Error (click to dismiss):\n' + msg;
}
addEventListener('error', e => showError(`${e.message}\n${e.filename?.split('/').pop()}:${e.lineno}`));
addEventListener('unhandledrejection', e => showError(String(e.reason?.stack || e.reason)));
function safe(name, fn) {
  try { fn(); } catch (err) { console.error(name, err); showError(`${name}: ${err.message}\n${(err.stack || '').split('\n')[1] || ''}`); }
}
function setTab(t) {
  S.tab = t;
  const reg = S.index[S.ds]?.region;
  history.replaceState(null, '', '#' + t + (reg ? '/' + encodeURIComponent(reg) : ''));
  $('timebar').hidden = !['inspect', 'region'].includes(t);
  document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
  document.querySelectorAll('.tab').forEach(s => s.classList.toggle('on', s.id === 'tab-' + t));
}
function wireControls() {
  for (const f of FILTERS) $('f-' + f).onchange = e => { S.filters[f] = e.target.value; renderAll(); };
  document.querySelectorAll('.lhm-seg button').forEach(b => b.onclick = () => {
    S.lhmCat = b.dataset.cat;
    document.querySelectorAll('.lhm-seg button').forEach(x => { const on = x === b; x.classList.toggle('on', on); x.setAttribute('aria-checked', on); });
    renderAll();
  });
  document.querySelectorAll('#unit-seg button').forEach(b => b.onclick = () => {
    S.unit = b.dataset.unit;
    document.querySelectorAll('#unit-seg button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-checked', x === b); });
    renderAll();
  });
  document.querySelectorAll('#cum-seg button').forEach(b => b.onclick = () => {
    S.cum = b.dataset.cum === '1';
    document.querySelectorAll('#cum-seg button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-checked', x === b); });
    renderPeriod();
  });
  document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => { setTab(b.dataset.tab); renderAll(); });
  $('dekade').oninput = e => setDek(+e.target.value);
  $('year-mode').onchange = e => { S.year = e.target.checked; stop(); renderPeriod(); };
  $('play').onclick = () => S.timer ? stop() : play();
  $('csv').onclick = e => {
    e.preventDefault();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([S.tableCsv], { type: 'text/csv' }));
    a.download = `waterbalance_${(S.sel === AGG ? 'selection' : S.sel).replace(/[^\w-]+/g, '_')}_${S.unit}.csv`;
    a.click();
  };
  document.addEventListener('keydown', e => {
    if (!['inspect', 'region'].includes(S.tab) || S.year || e.target.matches('input,select')) return;
    if (e.key === 'ArrowRight') setDek(S.dek % ND + 1);
    if (e.key === 'ArrowLeft') setDek((S.dek + ND - 2) % ND + 1);
  });
  let rt;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderAll, 150); });
}
function play() {
  S.year = false; $('year-mode').checked = false; $('play').textContent = '❚❚';
  S.timer = setInterval(() => setDek(S.dek % ND + 1), 700);
}
function stop() { clearInterval(S.timer); S.timer = null; $('play').textContent = '▶'; }

init();
