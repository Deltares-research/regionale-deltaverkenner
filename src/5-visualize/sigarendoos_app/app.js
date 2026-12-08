'use strict';
/* Sigarendoos water demand - static app, no dependencies.
   Data: data/5-visualization/sigarendoos/sigarendoos.json, written by src/4-analyze/sigarendoos.py from the
   sigarendoos workbooks (data/4-output/YYYYMMDD/sigarendoos<YEAR>.xlsx), with the regional model and LHM 4.3.3
   demand (2018) and the map of the deelregio's taken from the export of the regional app. */

const DATA_URL = new URLSearchParams(location.search).get('data') || '../../../data/5-visualization/sigarendoos/sigarendoos.json';
const ND = 36;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ROMAN = ['I', 'II', 'III'];
const dekLabel = d => `${MONTHS[Math.floor((d - 1) / 3)]} ${ROMAN[(d - 1) % 3]}`;
const ALL = 'all';
const CATS = ['opp', 'gw', 'peil'];

/* term catalogue: kind 'vol' (m3) or 'mm' */
const Q = {
  dem_total: { label: 'Total demand (opp + GW + peil)', short: 'Total demand', kind: 'vol' },
  dem_sw: { label: 'Demand on surface water (opp + peil)', short: 'Surface water demand', kind: 'vol' },
  dem_opp: { label: 'Sprinkling from surface water (Watervraag Opp)', short: 'Sprinkling (sw)', kind: 'vol', color: 'opp' },
  dem_gw: { label: 'Sprinkling from groundwater (Watervraag GW)', short: 'Sprinkling (gw)', kind: 'vol', color: 'gw' },
  dem_peil: { label: 'Level management of open water (Watervraag Peilbeheer)', short: 'Level management (peil)', kind: 'vol', color: 'peil' },
  tekort: { label: 'Deficit max(0, Out − In)', short: 'Deficit', kind: 'mm' },
  prec: { label: 'Precipitation', short: 'P', kind: 'mm', color: 'prec' },
  kwel: { label: 'Upward seepage (kwel)', short: 'Kwel', kind: 'mm', color: 'kwel' },
  epotk: { label: 'Potential evaporation × Kc', short: 'Kc × Epot', kind: 'mm', color: 'epot' },
  wegz: { label: 'Downward seepage |wegzijging|', short: 'Wegzijging', kind: 'mm', color: 'wegzijging' },
};
const CAT_Q = { opp: 'dem_opp', gw: 'dem_gw', peil: 'dem_peil' };
const QUANT = ['dem_total', 'dem_sw', 'dem_opp', 'dem_gw', 'dem_peil', 'tekort', 'prec', 'epotk', 'kwel', 'wegz'];
const REF_CATS = {
  sw: { label: 'Demand on surface water', sig: ['opp', 'peil'], model: ['opp', 'peil', 'ow'], lhm: ['beregening', 'peilbeheer'],
    note: 'Sigarendoos opp + peil; model aanvoer opp + aanvoer peil + open water (*preliminary estimate, 10% of the area); LHM vraag beregening + peilbeheer (flushing left out: the sigarendoos has none).' },
  opp: { label: 'Sprinkling from surface water', sig: ['opp'], model: ['opp'], lhm: ['beregening'],
    note: 'Sigarendoos Watervraag Opp; model aanvoer opp; LHM vraag_beregening.' },
  gw: { label: 'Sprinkling from groundwater', sig: ['gw'], model: ['gw'], lhm: [],
    note: 'Sigarendoos Watervraag GW; model aanvoer GW. LHM has no surface water demand for sprinkling from groundwater.' },
  peil: { label: 'Level management', sig: ['peil'], model: ['peil', 'ow'], lhm: ['peilbeheer'],
    note: 'Sigarendoos: open water under level management (Watervraag Peilbeheer). Model: peil supply to the groundwater zone + open water (*preliminary estimate). LHM vraag_peilbeheer is net (negative with a surplus).' },
};

const S = {
  data: null, year: null, kc: '1', area: 'sheet', rate: false, period: 'year', cum: false, sel: ALL, tab: 'region',
  mapVar: 'dem_total', cmpVar: 'dem_total', refCat: 'sw', views: {},
};
const $ = id => document.getElementById(id);
const sum = a => a.reduce((x, y) => x + y, 0);
const z = x => (x === null || x === undefined || !Number.isFinite(x)) ? 0 : x;
const col = k => `var(--c-${k})`;

/* ------------------------------------------------------------------ data */
async function getData() {
  if (window.SD_DATA) return window.SD_DATA;
  const r = await fetch(DATA_URL);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}

async function init() {
  try {
    S.data = await getData();
  } catch (e) {
    document.querySelector('main').innerHTML = `<div class="card"><h3>No data found</h3><p>Could not load
      <code>${esc(DATA_URL)}</code> (${esc(e.message)}). Run <code>python src/5-visualize/sigarendoos_app/serve.py</code>
      from the repository root (it exports the workbooks and serves this page).</p></div>`;
    return;
  }
  const D = S.data;
  S.years = D.years.map(y => y.year);
  S.year = S.years[S.years.length - 1];
  $('year-seg').innerHTML = S.years.map(y => `<button data-year="${y}" class="${y === S.year ? 'on' : ''}" role="radio" aria-checked="${y === S.year}">${y}</button>`).join('');
  const opts = QUANT.map(k => `<option value="${k}">${esc(Q[k].short)}</option>`).join('');
  $('map-var').innerHTML = opts; $('map-var').value = S.mapVar;
  $('cmp-var').innerHTML = opts; $('cmp-var').value = S.cmpVar;
  const nReg = D.regions.length;
  $('dataset-meta').textContent = `${D.years.map(y => `${y.source} (${y.folder})`).join(' · ')} · ${nReg} regions`;
  const nErr = D.checks.filter(c => !c.ok && c.severity === 'error').length, nWarn = D.checks.filter(c => !c.ok && c.severity !== 'error').length;
  $('global-status').className = `status-pill ${nErr ? 'bad' : 'ok'}`;
  $('global-status').innerHTML = `<span class="ico">${nErr ? '✗' : '✓'}</span>${nErr ? `${nErr} workbook check(s) failed` : 'All workbook checks pass'}${nWarn ? ` · ${nWarn} warning(s)` : ''}`;
  $('global-status').title = 'See the Checks tab';
  $('global-status').style.cursor = 'pointer';
  $('global-status').onclick = () => setTab('checks');
  wireControls();
  const h = location.hash.slice(1);
  if (['region', 'compare', 'reference', 'areas', 'checks'].includes(h)) setTab(h, false);
  const q = new URLSearchParams(location.search);
  if (q.get('regio')) { const k = D.regions.find(r => String(r.nummer) === q.get('regio') || r.key === q.get('regio')); if (k) S.sel = k.key; }
  renderAll();
}

const yearData = y => S.data.years.find(d => d.year === y);
const regionMeta = key => S.data.regions.find(r => r.key === key);
const regionName = key => { const r = regionMeta(key); return r.nummer ? `${r.nummer} · ${r.naam}` : r.naam; };
/* 'All regions' = the 21 deelregio's; sub-areas such as Kampereiland are not added (they lie inside a deelregio) */
const keysOf = sel => sel === ALL ? S.data.regions.filter(r => r.nummer !== null).map(r => r.key) : [sel];
const landArea = key => sum(Object.values(S.data.areas[key]?.beheer ?? {}).map(z)) + sum(Object.values(S.data.areas[key]?.open_water ?? {}).map(z));
const tekortKey = () => S.kc === '12' ? 'tekort12' : 'tekort';
const kcVal = () => S.kc === '12' ? 1.2 : 1;
function catArea(yr, key, cat) {
  const r = yr.regions[key];
  return z(S.area === 'sheet' ? r.area_sheet[cat] : r.area_tables[cat]);
}

/** Sum (volumes) or land-area weighted mean (mm, regions with meteo only) over regions, for one year. */
function view(keys, year) {
  const id = `${keys.join(',')}|${year}|${S.kc}|${S.area}`;
  if (S.views[id]) return S.views[id];
  const yr = yearData(year), tk = tekortKey(), kc = kcVal();
  const v = { year, days: yr.days, s: {}, area: { opp: 0, gw: 0, peil: 0 }, land: 0 };
  const zeros = () => new Array(ND).fill(0);
  for (const k of ['dem_opp', 'dem_gw', 'dem_peil', 'tekort', 'prec', 'kwel', 'epotk', 'wegz']) v.s[k] = zeros();
  let wsum = 0;
  for (const key of keys) {
    const r = yr.regions[key];
    if (!r) continue;
    for (const c of CATS) {
      const A = catArea(yr, key, c);
      v.area[c] += A;
      for (let i = 0; i < ND; i++) v.s[CAT_Q[c]][i] += z(r.series[tk][i]) * A / 1000;
    }
    const w = keys.length === 1 ? 1 : (r.meteo ? landArea(key) : 0);
    v.land += landArea(key);
    wsum += w;
    for (let i = 0; i < ND; i++) {
      v.s.tekort[i] += w * z(r.series[tk][i]);
      v.s.prec[i] += w * z(r.series.prec[i]);
      v.s.kwel[i] += w * z(r.series.kwel[i]);
      v.s.epotk[i] += w * kc * z(r.series.epot[i]);
      v.s.wegz[i] += w * -z(r.series.wegz[i]);
    }
  }
  for (const k of ['tekort', 'prec', 'kwel', 'epotk', 'wegz']) v.s[k] = v.s[k].map(x => wsum ? x / wsum : 0);
  v.s.dem_sw = v.s.dem_opp.map((x, i) => x + v.s.dem_peil[i]);
  v.s.dem_total = v.s.dem_sw.map((x, i) => x + v.s.dem_gw[i]);
  v.meteo = keys.some(k => yr.regions[k]?.meteo);
  return (S.views[id] = v);
}

/* reference (2018): model and LHM demand in m3 per dekade for a category */
function refSeries(keys, cat) {
  const R = S.data.reference, c = REF_CATS[cat];
  const out = { sig: new Array(ND).fill(0), model: new Array(ND).fill(0), model_ow: new Array(ND).fill(0), lhm: new Array(ND).fill(0), hasModel: false, hasLhm: false };
  const v = view(keys, R.year);
  for (const k of c.sig) out.sig = out.sig.map((x, i) => x + v.s[CAT_Q[k]][i]);
  for (const key of keys) {
    const r = R.regions[key];
    if (r?.model) {
      out.hasModel = true;
      for (const k of c.model) for (let i = 0; i < ND; i++) {
        if (k === 'ow') out.model_ow[i] += z(r.model.demand_m3.ow[i]); else out.model[i] += z(r.model.demand_m3[k][i]);
      }
    }
    if (r?.lhm && c.lhm.length) {
      out.hasLhm = true;
      for (const k of c.lhm) for (let i = 0; i < ND; i++) out.lhm[i] += z(r.lhm[k][i]);
    }
  }
  out.model_tot = out.model.map((x, i) => x + out.model_ow[i]);
  return out;
}

/* ------------------------------------------------------------- period + units */
const period = () => S.period === 'summer' ? [S.data.summer[0] - 1, S.data.summer[1] - 1] : [0, ND - 1];
const periodLabel = () => S.period === 'summer' ? `summer half-year (dekade ${S.data.summer[0]}–${S.data.summer[1]})` : 'whole year';
const sumP = arr => { const [a, b] = period(); let t = 0; for (let i = a; i <= b; i++) t += z(arr[i]); return t; };
const daysP = days => sumP(days);
const secs = kind => kind === 'vol' ? 86400 : 1;
const pval = (arr, kind, days) => S.rate ? sumP(arr) / (daysP(days) * secs(kind)) : sumP(arr);
function chartVals(arr, kind, days) {
  let t = 0, td = 0;
  return arr.map((x, i) => {
    t += z(x); td += days[i];
    const v = S.cum ? t : z(x);
    return S.rate ? v / ((S.cum ? td : days[i]) * secs(kind)) : v;
  });
}
const unit = kind => kind === 'vol' ? (S.rate ? 'm³/s' : 'm³') : (S.rate ? 'mm/d' : 'mm');
function fmt(x, kind) {
  if (!Number.isFinite(x)) return '–';
  const a = Math.abs(x);
  const t = s => s.replace(/^-(0\.0+)$/, '$1');
  if (kind === 'vol' && S.rate) return t(a >= 100 ? x.toFixed(0) : a >= 10 ? x.toFixed(1) : a >= 1 ? x.toFixed(2) : a >= 0.01 ? x.toFixed(3) : x === 0 ? '0' : x.toPrecision(2));
  if (kind === 'vol') { if (a >= 1e9) return (x / 1e9).toFixed(2) + 'G'; if (a >= 1e6) return (x / 1e6).toFixed(a >= 1e8 ? 0 : a >= 1e7 ? 1 : 2) + 'M'; if (a >= 1e3) return (x / 1e3).toFixed(0) + 'k'; return x.toFixed(0); }
  if (S.rate) return t(a >= 10 ? x.toFixed(1) : a >= 1 ? x.toFixed(2) : x.toFixed(3));
  return t(a >= 100 ? x.toFixed(0) : a >= 10 ? x.toFixed(1) : x.toFixed(2));
}
const fmtU = (x, kind) => `${fmt(x, kind)} ${unit(kind)}`;
const fmtKm2 = a => `${(a / 1e6).toLocaleString('en-US', { maximumFractionDigits: a >= 1e8 ? 0 : 1 })} km²`;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const pct = (a, b) => b ? `${a >= b ? '+' : ''}${((a / b - 1) * 100).toFixed(0)}%` : '–';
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
function legend(id, items) {
  $(id).innerHTML = items.map(it => `<span class="k${it.est ? ' est-k' : ''}">${swatch(it.color, it.kind || 'sw')}${esc(it.label)}</span>`).join('');
}

/**
 * Time chart over 36 dekaden. cfg: {pos, neg: [{label,color,values,est}] stacked bars, lines: [{label,color,values,dash}],
 * kind ('vol'|'mm'), height, days, cumHdr}
 */
function timeChart(host, cfg) {
  host.innerHTML = '';
  const W = Math.max(360, host.clientWidth || 600), H = cfg.height || 220;
  const m = { l: 56, r: 12, t: 10, b: 24 };
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': cfg.aria || '' }, host);
  const iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / ND;
  const X = i => m.l + i * bw, XC = i => m.l + (i + 0.5) * bw;
  const pos = cfg.pos || [], neg = cfg.neg || [], lines = cfg.lines || [];
  let lo = Infinity, hi = -Infinity;
  const upd = x => { if (Number.isFinite(x)) { lo = Math.min(lo, x); hi = Math.max(hi, x); } };
  upd(0);
  for (let i = 0; i < ND; i++) {
    upd(sum(pos.map(q => Math.max(0, q.values[i]))));
    upd(-sum(neg.map(q => Math.max(0, q.values[i]))));
  }
  lines.forEach(s => s.values.forEach(upd));
  const sc = niceScale(lo, hi, 5);
  const Y = x => m.t + ih - (x - sc.min) / (sc.max - sc.min) * ih;
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) {
    el('line', { x1: m.l, x2: W - m.r, y1: Y(t), y2: Y(t) }, g);
    el('text', { x: m.l - 6, y: Y(t) + 3.5, 'text-anchor': 'end' }, tk, axisFmt(t));
  }
  if (S.period === 'summer') { const [a, b] = period(); el('rect', { class: 'cur-band', x: X(a), y: m.t, width: (b - a + 1) * bw, height: ih }, svg); }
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
    const p = el('path', { d, fill: 'none', 'stroke-width': s.width || 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, svg);
    p.style.stroke = s.color;
    if (s.dash) p.setAttribute('stroke-dasharray', s.dash === true ? '5 4' : s.dash);
  }
  const xa = el('g', { class: 'tick' }, svg);
  MONTHS.forEach((mo, k) => { if (W < 560 && k % 2) return; el('text', { x: XC(k * 3 + 1), y: H - 6, 'text-anchor': 'middle' }, xa, mo); });
  const hl = el('line', { class: 'hover-line', y1: m.t, y2: m.t + ih, visibility: 'hidden' }, svg);
  const ov = el('g', {}, svg);
  const tf = x => fmtU(x, cfg.kind);
  for (let i = 0; i < ND; i++) {
    const r = el('rect', { x: X(i), y: m.t, width: bw, height: ih, fill: 'transparent' }, ov);
    r.addEventListener('mousemove', ev => {
      hl.setAttribute('x1', XC(i)); hl.setAttribute('x2', XC(i)); hl.setAttribute('visibility', 'visible');
      const row = (s, sign = '', kind = 'sw') => `<tr><td>${swatch(s.color, kind)}</td><td>${esc(s.label)}</td><td class="v">${sign}${tf(s.values[i])}</td></tr>`;
      const cum = S.cum && !cfg.noCum;
      let h = `<div class="tt-h">${cum && i ? `${dekLabel(1)} – ` : ''}${dekLabel(i + 1)} <span class="muted">(${cum ? `cumulative, dekade 1–${i + 1}` : `dekade ${i + 1}${cfg.days ? `, ${cfg.days[i]} days` : ''}`})</span></div><table>`;
      h += pos.map(s => row(s, '+')).join('') + neg.map(s => row(s, '−')).join('') + lines.map(s => row(s, '', s.dash ? 'ln dash' : 'ln')).join('');
      showTip(h + '</table>', ev);
    });
    r.addEventListener('mouseleave', () => { hl.setAttribute('visibility', 'hidden'); hideTip(); });
  }
}

/**
 * Horizontal bars, one group per row. rows: [{label, values: [..], sel, onClick, tip}], series: [{label, color, est}];
 * stacked: values per series are stacked instead of side by side.
 */
function barRows(host, rows, series, opts = {}) {
  host.innerHTML = '';
  if (!rows.length) { host.innerHTML = '<p class="muted small">Nothing to show.</p>'; return; }
  const W = Math.max(360, host.clientWidth || 600), ns = opts.stacked ? 1 : series.length;
  const bh = opts.barH || (ns > 1 ? 8 : 14), gap = 2, rowH = ns * bh + (ns - 1) * gap + 10, lw = opts.labelW || Math.min(250, W * 0.34);
  const m = { l: lw, r: 74, t: 4, b: 20 }, H = m.t + m.b + rowH * rows.length;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, class: 'hbar', role: 'img', 'aria-label': opts.aria || '' }, host);
  const tot = r => opts.stacked ? [sum(r.values.map(v => Math.max(0, z(v)))), sum(r.values.map(v => Math.min(0, z(v))))] : r.values.map(z);
  const all = rows.flatMap(tot);
  const sc = niceScale(Math.min(0, ...all), Math.max(0, ...all), 4);
  const X = x => m.l + (x - sc.min) / (sc.max - sc.min) * (W - m.l - m.r);
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) {
    el('line', { x1: X(t), x2: X(t), y1: m.t, y2: H - m.b }, g);
    el('text', { x: X(t), y: H - 5, 'text-anchor': 'middle' }, tk, axisFmt(t));
  }
  rows.forEach((d, j) => {
    const y = m.t + j * rowH, gr = el('g', { class: 'row', style: d.onClick ? 'cursor:pointer' : '' }, svg);
    el('rect', { class: 'hit', x: 0, y, width: W, height: rowH, fill: 'transparent' }, gr);
    const lab = el('text', { x: m.l - 8, y: y + rowH / 2 + 4, 'text-anchor': 'end' }, gr, d.label);
    if (d.sel) st(lab, { fill: 'var(--text-primary)', fontWeight: 600 });
    const draw = (x0v, x1v, yy, s, round) => {
      const x0 = X(x0v), x1 = X(x1v), w = Math.abs(x1 - x0);
      if (w <= 0.4) return;
      const p = el('path', { d: barPath(Math.min(x0, x1), yy, w, bh, round ? (x1v >= x0v ? 'right' : 'left') : null) }, gr);
      p.style.fill = s.color;
      if (s.est) st(p, { fillOpacity: 0.4, stroke: s.color, strokeWidth: 1, strokeDasharray: '3 2' });
    };
    if (opts.stacked) {
      let c = 0;
      const nz = d.values.map((v, k) => [z(v), k]).filter(([v]) => v > 0);
      nz.forEach(([v, k], q) => { draw(c, c + v, y + 5, series[k], q === nz.length - 1); c += v; });
      el('text', { class: 'v', x: X(c) + 6, y: y + rowH / 2 + 4 }, gr, opts.fmt(c));
    } else {
      d.values.forEach((v, k) => {
        if (v === null || v === undefined) return;
        const yy = y + 5 + k * (bh + gap);
        draw(0, z(v), yy, series[k], true);
        if (ns === 1 || opts.valueAll) el('text', { class: 'v', x: Math.max(X(0), X(z(v))) + 6, y: yy + bh - 1, style: 'font-size:10px' }, gr, opts.fmt(z(v)));
      });
    }
    if (d.tip) { gr.addEventListener('mousemove', ev => showTip(d.tip, ev)); gr.addEventListener('mouseleave', hideTip); }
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
const SEQ = () => dark() ? ['#1f3550', '#1b64be', '#519ced', '#b6d5f8'] : ['#e3effd', '#84b9f3', '#257de0', '#0e3d7e'];
const qval = (key, k, year = S.year) => { const v = view([key], year); return pval(v.s[k], Q[k].kind, v.days); };

function renderMap() {
  const host = $('map'), M = S.data.map, k = S.mapVar, kind = Q[k].kind;
  host.innerHTML = '';
  const vals = new Map(S.data.regions.map(r => [r.key, qval(r.key, k)]));
  const hi = Math.max(0, ...vals.values()) || 1;
  const cf = x => ramp(SEQ(), x / hi);
  if (M) {
    const svg = el('svg', { viewBox: `0 0 ${M.width} ${M.height}`, role: 'img', 'aria-label': `Map of the deelregio's coloured by ${Q[k].label}` }, host);
    const fs = M.width / 26;
    for (const g of M.regions) {
      const r = S.data.regions.find(q => q.nummer === g.nummer);
      const v = r ? vals.get(r.key) : undefined;
      const p = el('path', { d: g.path, class: 'reg' + (r && S.sel === r.key ? ' sel' : ''), 'fill-rule': 'evenodd' }, svg);
      p.style.fill = v === undefined ? 'var(--map-none)' : cf(v);
      p.addEventListener('mousemove', ev => showTip(`<div class="tt-h">${esc(g.nummer)} · ${esc(g.naam)}</div>
        ${r ? `<div>${esc(Q[k].label)}: <b>${fmtU(v, kind)}</b></div><div class="muted small">${S.year} · ${periodLabel()}</div>` : '<div class="muted">Not in the workbook</div>'}`, ev));
      p.addEventListener('mouseleave', hideTip);
      if (r) p.addEventListener('click', () => selectRegion(S.sel === r.key ? ALL : r.key));
    }
    const sel = M.regions.find(g => regionMeta(S.sel)?.nummer === g.nummer);
    if (sel) el('path', { d: sel.path, class: 'reg sel', fill: 'none', 'pointer-events': 'none' }, svg);
    for (const g of M.regions) el('text', { x: g.label[0], y: g.label[1], 'text-anchor': 'middle', 'dominant-baseline': 'middle', style: `font-size:${fs}px;stroke-width:${fs / 4}px` }, svg, g.nummer);
    $('map-note').textContent = `${Q[k].label} · ${S.year} · ${periodLabel()}. ${kind === 'mm' ? 'Not area-weighted by source: mm over the region. ' : ''}Click a region to select it, again for all.`;
  } else $('map-note').textContent = 'No map: export the regional app first (regiobalans.json holds the map).';
  $('map-legend').innerHTML = `<div class="bar" style="background:linear-gradient(90deg,${SEQ().join(',')})"></div>
    <div class="ends"><span>0</span><span>${fmt(hi, kind)} ${unit(kind)}</span></div>`;
  const allV = view(keysOf(ALL), S.year);
  const mapped = new Set((M?.regions ?? []).map(g => g.nummer));
  $('region-list').innerHTML = `<li class="agg${S.sel === ALL ? ' sel' : ''}" data-k="${ALL}"><span></span><span>All deelregio's</span><span class="a">${fmt(pval(allV.s[k], kind, allV.days), kind)}</span></li>`
    + S.data.regions.map(r => `<li class="${S.sel === r.key ? 'sel' : ''}${mapped.has(r.nummer) ? '' : ' nomap'}" data-k="${esc(r.key)}" title="${esc(r.key)}${r.nummer ? '' : ' (sub-area, not on the map and not in All)'}">
      <span class="n">${r.nummer ?? '·'}</span><span>${esc(r.naam)}</span><span class="a">${yearData(S.year).regions[r.key]?.meteo ? fmt(vals.get(r.key), kind) : 'no meteo'}</span></li>`).join('');
  $('region-list').querySelectorAll('li').forEach(li => li.onclick = () => selectRegion(li.dataset.k));
}
function selectRegion(k) { S.sel = k; renderAll(); }

/* ------------------------------------------------------------------ region */
const otherYear = () => S.years.find(y => y !== S.year) ?? S.year;
const selLabel = () => S.sel === ALL ? "All deelregio's" : regionName(S.sel);

function renderRegion() {
  const keys = keysOf(S.sel), v = view(keys, S.year), vo = view(keys, otherYear());
  $('region-title').textContent = selLabel();
  const A = v.area;
  $('region-sub').textContent = `${S.year} · ${periodLabel()} · Kc = ${kcVal()} · areas ${S.area === 'sheet' ? 'of the workbook' : 'from the area tables'} — sprinkled from surface water ${fmtKm2(A.opp)}, from groundwater ${fmtKm2(A.gw)}, open water with peil ${fmtKm2(A.peil)} of ${fmtKm2(v.land)} land`
    + (v.meteo ? '' : ' · ⚠ no meteo in this workbook: demand is zero');

  // KPI tiles
  const kp = (k, label, color) => {
    const a = pval(v.s[k], Q[k].kind, v.days), b = pval(vo.s[k], Q[k].kind, vo.days);
    return `<div class="kpi"><div class="l">${color ? swatch(col(color)) : ''}${esc(label)}</div><div class="v">${fmtU(a, Q[k].kind)}</div>
      <div class="s">${otherYear()}: ${fmtU(b, Q[k].kind)} (${S.year} ${pct(a, b)})</div></div>`;
  };
  $('kpis').innerHTML = kp('dem_total', `Total demand ${S.year}`) + kp('dem_opp', 'Sprinkling (sw)', 'opp') + kp('dem_gw', 'Sprinkling (gw)', 'gw')
    + kp('dem_peil', 'Level management (peil)', 'peil') + kp('tekort', 'Deficit', 'tekort');

  // demand chart
  const dser = CATS.map(c => ({ label: Q[CAT_Q[c]].short, color: col(c), values: chartVals(v.s[CAT_Q[c]], 'vol', v.days) }));
  const oth = { label: `Total ${otherYear()}`, color: col('total'), dash: true, values: chartVals(vo.s.dem_total, 'vol', vo.days) };
  legend('lg-dem', [...dser.slice().reverse(), { label: oth.label, color: oth.color, kind: 'ln dash' }]);
  timeChart($('ch-dem'), { pos: dser, lines: [oth], kind: 'vol', days: v.days, height: 240 });

  // demand table: categories x (year, other year, Kc 1.2 / 1, reference)
  const R = S.data.reference;
  const rows = [['opp', 'Sprinkling (sw)'], ['gw', 'Sprinkling (gw)'], ['peil', 'Level management (peil)'], ['sw', 'Surface water (opp + peil)'], ['total', 'Total']];
  const ys = S.years.map(y => view(keys, y));
  const qv = (vv, c) => pval(vv.s[c === 'sw' ? 'dem_sw' : c === 'total' ? 'dem_total' : CAT_Q[c]], 'vol', vv.days);
  let refCols = [];
  if (R) {
    const cat = { opp: 'opp', gw: 'gw', peil: 'peil', sw: 'sw' };
    const d18 = yearData(R.year).days;
    refCols = rows.map(([c]) => {
      if (c === 'total') {
        const a = refSeries(keys, 'sw'), b = refSeries(keys, 'gw');
        return { model: a.hasModel ? pval(a.model_tot.map((x, i) => x + b.model_tot[i]), 'vol', d18) : NaN, lhm: NaN };
      }
      const r = refSeries(keys, cat[c]);
      return { model: r.hasModel ? pval(r.model_tot, 'vol', d18) : NaN, lhm: r.hasLhm ? pval(r.lhm, 'vol', d18) : NaN };
    });
  }
  $('dem-table').innerHTML = `<table class="bal"><thead><tr><th></th>${S.years.map(y => `<th>${y}</th>`).join('')}${R ? `<th title="Regional model, baseline ${R.year}">Model ${R.year}</th><th title="LHM 4.3.3 vraag">LHM ${R.year}</th>` : ''}</tr></thead><tbody>`
    + rows.map(([c, l], j) => `<tr class="${c === 'total' ? 'sum' : ''}"><td>${['opp', 'gw', 'peil'].includes(c) ? swatch(col(c)) : ''}${esc(l)}</td>${ys.map(vv => `<td>${fmt(qv(vv, c), 'vol')}</td>`).join('')}`
      + (R ? `<td>${fmt(refCols[j].model, 'vol')}${['peil', 'sw', 'total'].includes(c) ? '*' : ''}</td><td>${fmt(refCols[j].lhm, 'vol')}</td>` : '') + '</tr>').join('')
    + `</tbody></table><div class="muted small" style="margin-top:6px">${unit('vol')} · Kc = ${kcVal()}. ${R ? `Model and LHM: ${R.year} only. * includes the model's preliminary open water estimate. LHM level management is net, without flushing. See the tab Model &amp; LHM.` : ''}</div>`;

  // bucket chart
  const pos = [{ label: 'Precipitation', color: col('prec'), values: chartVals(v.s.prec, 'mm', v.days) },
    { label: 'Kwel', color: col('kwel'), values: chartVals(v.s.kwel, 'mm', v.days) }];
  const neg = [{ label: `${kcVal()} × Epot`, color: col('epot'), values: chartVals(v.s.epotk, 'mm', v.days) },
    { label: '|Wegzijging|', color: col('wegzijging'), values: chartVals(v.s.wegz, 'mm', v.days) }];
  const def = { label: 'Deficit', color: col('tekort'), values: chartVals(v.s.tekort, 'mm', v.days), width: 2.5 };
  legend('lg-buck', [...pos, ...neg, { label: 'Deficit', color: def.color, kind: 'ln' }]);
  timeChart($('ch-buck'), { pos, neg, lines: [def], kind: 'mm', days: v.days, height: 240 });

  // cumulative deficit, both years and both Kc (always mm, cumulative)
  const cumLines = [];
  for (const y of S.years) {
    const yr = yearData(y);
    for (const kc of ['tekort', 'tekort12']) {
      let w = 0; const acc = new Array(ND).fill(0);
      for (const key of keys) {
        const r = yr.regions[key]; if (!r?.meteo) continue;
        const wt = keys.length === 1 ? 1 : landArea(key); w += wt;
        for (let i = 0; i < ND; i++) acc[i] += wt * z(r.series[kc][i]);
      }
      let t = 0;
      cumLines.push({ label: `${y}, Kc = ${kc === 'tekort' ? 1 : 1.2}`, color: col('y' + y) ?? col('tekort'), dash: kc === 'tekort12', values: acc.map(x => (t += w ? x / w : 0)) });
    }
  }
  legend('lg-cumdef', cumLines.map(l => ({ label: l.label, color: l.color, kind: l.dash ? 'ln dash' : 'ln' })));
  timeChart($('ch-cumdef'), { lines: cumLines, kind: 'mm', noCum: true, height: 220, days: v.days });

  // meteo both years
  const met = [];
  for (const y of S.years) {
    const vv = view(keys, y);
    met.push({ label: `P ${y}`, color: col('y' + y), values: chartVals(vv.s.prec, 'mm', vv.days) });
    met.push({ label: `${kcVal()} × Epot ${y}`, color: col('y' + y), dash: true, values: chartVals(vv.s.epotk, 'mm', vv.days) });
  }
  legend('lg-met', met.map(l => ({ label: l.label, color: l.color, kind: l.dash ? 'ln dash' : 'ln' })));
  timeChart($('ch-met'), { lines: met, kind: 'mm', days: v.days, height: 220 });

  renderDataTable(v);
}

function dataRows(v) {
  const cols = [['dekade', 'Dekade'], ['days', 'Days'], ['prec', 'P (mm)'], ['kwel', 'Kwel (mm)'], ['epotk', `${kcVal()}×Epot (mm)`], ['wegz', '|Wegz| (mm)'], ['tekort', 'Deficit (mm)'],
    ['dem_opp', 'Demand opp (m³)'], ['dem_gw', 'Demand GW (m³)'], ['dem_peil', 'Demand peil (m³)'], ['dem_total', 'Total (m³)']];
  const rows = [];
  for (let i = 0; i < ND; i++) rows.push(cols.map(([k]) => k === 'dekade' ? i + 1 : k === 'days' ? v.days[i] : v.s[k][i]));
  return { cols, rows };
}
function renderDataTable(v) {
  const { cols, rows } = dataRows(v);
  $('data-table').innerHTML = `<table class="dt"><thead><tr>${cols.map(([, l]) => `<th>${esc(l)}</th>`).join('')}<th class="l">Dekade</th></tr></thead><tbody>`
    + rows.map(r => `<tr>${r.map((x, j) => `<td>${j < 2 ? x : cols[j][0].startsWith('dem') ? Math.round(x).toLocaleString('en-US') : x.toFixed(2)}</td>`).join('')}<td class="l">${dekLabel(r[0])}</td></tr>`).join('') + '</tbody></table>';
}
function downloadCSV(name, header, rows) {
  const q = x => typeof x === 'string' && /[",;\n]/.test(x) ? `"${x.replace(/"/g, '""')}"` : x;
  const blob = new Blob([[header, ...rows].map(r => r.map(q).join(',')).join('\n')], { type: 'text/csv' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function regionCSV() {
  const v = view(keysOf(S.sel), S.year), { cols, rows } = dataRows(v);
  downloadCSV(`sigarendoos_${S.year}_${S.sel === ALL ? 'alle_deelregios' : S.sel}_kc${S.kc}_${S.area}.csv`, cols.map(c => c[1]), rows);
}

/* ----------------------------------------------------------------- compare */
function renderCompare() {
  const k = S.cmpVar, kind = Q[k].kind;
  $('cmp-title').textContent = `${Q[k].label} · ${periodLabel()} · ${unit(kind)}`;
  const regs = S.data.regions.slice().sort((a, b) => qval(b.key, k) - qval(a.key, k));
  const ser = S.years.map(y => ({ label: String(y), color: col('y' + y) }));
  legend('lg-cmp', ser);
  barRows($('ch-compare'), regs.map(r => ({
    label: `${r.nummer ?? ''} ${r.naam}`.trim(), sel: S.sel === r.key, values: S.years.map(y => qval(r.key, k, y)),
    onClick: () => { selectRegion(r.key); setTab('region'); },
    tip: `<div class="tt-h">${esc(regionName(r.key))}</div><table>${S.years.map(y => `<tr><td>${swatch(col('y' + y))}</td><td>${y}</td><td class="v">${fmtU(qval(r.key, k, y), kind)}</td></tr>`).join('')}</table>`,
  })), ser, { fmt: x => fmt(x, kind), valueAll: true });
  // table
  const terms = ['dem_opp', 'dem_gw', 'dem_peil', 'dem_total', 'tekort'];
  const hdr = ['Region', ...S.years.flatMap(y => terms.map(t => `${Q[t].short} ${y}`))];
  $('cmp-table').innerHTML = `<table class="dt"><thead><tr><th>Region</th>${S.years.map(y => terms.map(t => `<th title="${esc(Q[t].label)} (${unit(Q[t].kind)})">${esc(Q[t].short)}<br>${y}</th>`).join('')).join('')}</tr></thead><tbody>`
    + [...S.data.regions.map(r => r.key), ALL].map(key => {
      const keys = keysOf(key);
      return `<tr data-k="${esc(key)}" class="${S.sel === key ? 'sel' : ''}"><td class="l">${key === ALL ? "<b>All deelregio's</b>" : esc(regionName(key))}</td>`
        + S.years.map(y => { const vv = view(keys, y); return terms.map(t => `<td>${fmt(pval(vv.s[t], Q[t].kind, vv.days), Q[t].kind)}</td>`).join(''); }).join('') + '</tr>';
    }).join('') + '</tbody></table>';
  $('cmp-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { selectRegion(tr.dataset.k); setTab('region'); });
  S.cmpCSV = () => downloadCSV(`sigarendoos_regios_${S.period}_kc${S.kc}_${S.area}.csv`, hdr.map(h => h + (h === 'Region' ? '' : ` (${h.startsWith('Deficit') ? unit('mm') : unit('vol')})`)),
    [...S.data.regions.map(r => r.key), ALL].map(key => [key, ...S.years.flatMap(y => { const vv = view(keysOf(key), y); return terms.map(t => pval(vv.s[t], Q[t].kind, vv.days)); })]));
}

/* --------------------------------------------------------------- reference */
function renderReference() {
  const R = S.data.reference;
  if (!R) { $('tab-reference').innerHTML = '<div class="card"><p>No reference: export the regional app first (data/5-visualization/regiobalans/regiobalans.json).</p></div>'; return; }
  const c = REF_CATS[S.refCat], d18 = yearData(R.year).days;
  $('ref-title').textContent = `${c.label}: sigarendoos ${R.year} vs regional model and LHM 4.3.3 · ${periodLabel()} · ${unit('vol')}`;
  $('ref-sub').textContent = `${c.note} Sigarendoos with Kc = ${kcVal()} and ${S.area === 'sheet' ? 'the workbook areas' : 'the areas of the area tables'}. Click a row to select the region. The model covers only its computed area; LHM and the sigarendoos the whole deelregio.`;
  const ser = [{ label: `Sigarendoos ${R.year}`, color: col('sig') }, { label: `Model ${R.year}${c.model.includes('ow') ? ' (incl. open water*)' : ''}`, color: col('model') }];
  if (c.lhm.length) ser.push({ label: `LHM ${R.year}`, color: 'var(--c-lhm)' });
  legend('lg-ref', ser);
  const regs = S.data.regions.map(r => ({ r, s: refSeries([r.key], S.refCat) }));
  const vals = x => [pval(x.s.sig, 'vol', d18), x.s.hasModel ? pval(x.s.model_tot, 'vol', d18) : null, ...(c.lhm.length ? [x.s.hasLhm ? pval(x.s.lhm, 'vol', d18) : null] : [])];
  regs.sort((a, b) => Math.max(...vals(b).map(z)) - Math.max(...vals(a).map(z)));
  barRows($('ch-ref'), regs.map(x => {
    const vv = vals(x);
    return {
      label: `${x.r.nummer ?? ''} ${x.r.naam}`.trim(), sel: S.sel === x.r.key, values: vv, onClick: () => selectRegion(x.r.key),
      tip: `<div class="tt-h">${esc(regionName(x.r.key))}</div><table>${ser.map((s, k) => `<tr><td>${swatch(s.color)}</td><td>${esc(s.label)}</td><td class="v">${vv[k] === null ? 'n/a' : fmtU(vv[k], 'vol')}</td></tr>`).join('')}</table>`,
    };
  }), ser, { fmt: x => fmt(x, 'vol'), valueAll: true });

  // time chart for the selection
  const keys = keysOf(S.sel), rs = refSeries(keys, S.refCat);
  document.querySelectorAll('.sel-lbl').forEach(e => { e.textContent = selLabel(); });
  const lines = [{ label: `Sigarendoos ${R.year}`, color: col('sig'), values: chartVals(rs.sig, 'vol', d18) }];
  if (rs.hasModel) lines.push({ label: `Model ${R.year}${c.model.includes('ow') ? ' incl. open water*' : ''}`, color: col('model'), values: chartVals(rs.model_tot, 'vol', d18) });
  if (rs.hasLhm) lines.push({ label: `LHM ${R.year}`, color: 'var(--c-lhm)', values: chartVals(rs.lhm, 'vol', d18) });
  legend('lg-reft', lines.map(l => ({ label: l.label, color: l.color, kind: 'ln' })));
  timeChart($('ch-reft'), { lines, kind: 'vol', days: d18, height: 220 });

  // inputs: sigarendoos 2018 vs model (mm per year), selection
  const sv = view(keys, R.year);
  const mIn = { prec: 0, epot: 0, kwel: 0, wegz: 0 };
  let mA = 0;
  for (const key of keys) {
    const m = R.regions[key]?.model; if (!m) continue;
    mA += m.area_m2;
    mIn.prec += m.area_m2 * sum(m.series.prec.map(z)); mIn.epot += m.area_m2 * sum(m.series.epot.map(z));
    mIn.kwel += m.area_m2 * sum(m.series.kwel.map(z)); mIn.wegz += m.area_m2 * -sum(m.series.wegzijging.map(z));
  }
  const sIn = { prec: sum(sv.s.prec), epot: sum(sv.s.epotk) / kcVal(), kwel: sum(sv.s.kwel), wegz: sum(sv.s.wegz) };
  const lbl = { prec: 'Precipitation', epot: 'Epot (meteo)', kwel: 'Kwel', wegz: '|Wegzijging|' };
  $('ref-inputs').innerHTML = mA ? `<table class="bal"><thead><tr><th></th><th>Sigarendoos</th><th>Model</th><th>Difference</th></tr></thead><tbody>`
    + Object.keys(lbl).map(k => { const a = sIn[k], b = mIn[k] / mA; return `<tr><td>${lbl[k]}</td><td>${a.toFixed(0)}</td><td>${b.toFixed(0)}</td><td>${(a - b >= 0 ? '+' : '') + (a - b).toFixed(0)} (${pct(a, b)})</td></tr>`; }).join('')
    + '</tbody></table>' : '<p class="muted small">No model output for this selection.</p>';

  // table per region, all categories
  const cats = ['opp', 'gw', 'peil', 'sw'];
  const hdr = ['Region', ...cats.flatMap(k => [`${k} sigarendoos`, `${k} model`, `${k} LHM`])];
  const data = [...S.data.regions.map(r => r.key), ALL].map(key => [key, ...cats.flatMap(k => {
    const r = refSeries(keysOf(key), k);
    return [pval(r.sig, 'vol', d18), r.hasModel ? pval(r.model_tot, 'vol', d18) : NaN, r.hasLhm ? pval(r.lhm, 'vol', d18) : NaN];
  })]);
  $('ref-table').innerHTML = `<table class="dt"><thead><tr><th>Region</th>${cats.map(k => `<th colspan="3" style="text-align:center">${esc(REF_CATS[k].label)}</th>`).join('')}</tr>
    <tr><th></th>${cats.map(() => '<th>Sigarendoos</th><th>Model</th><th>LHM</th>').join('')}</tr></thead><tbody>`
    + data.map(r => `<tr data-k="${esc(r[0])}"><td class="l">${r[0] === ALL ? "<b>All deelregio's</b>" : esc(regionName(r[0]))}</td>${r.slice(1).map(x => `<td>${fmt(x, 'vol')}</td>`).join('')}</tr>`).join('') + '</tbody></table>'
    + `<div class="muted small">Model level management and surface water include the preliminary open water estimate (${esc(R.open_water_note ?? '')}). LHM: beregening, peilbeheer (net) and their sum; flushing left out.</div>`;
  $('ref-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => selectRegion(tr.dataset.k));
  S.refCSV = () => downloadCSV(`sigarendoos_vs_model_lhm_${R.year}_${S.period}_kc${S.kc}_${S.area}.csv`, hdr.map(h => h === 'Region' ? h : `${h} (${unit('vol')})`), data);
}

/* ------------------------------------------------------------------- areas */
function renderAreas() {
  const D = S.data, B = D.beheer;
  const ser = B.map((b, k) => ({ label: b, color: col('b' + k) }));
  legend('lg-area', ser);
  const regs = D.regions.slice().sort((a, b) => landArea(b.key) - landArea(a.key));
  barRows($('ch-area'), regs.map(r => {
    const a = D.areas[r.key].beheer;
    return {
      label: `${r.nummer ?? ''} ${r.naam}`.trim(), sel: S.sel === r.key, values: B.map(b => z(a[b]) / 1e6), onClick: () => selectRegion(r.key),
      tip: `<div class="tt-h">${esc(regionName(r.key))}</div><table>${B.map((b, k) => `<tr><td>${swatch(col('b' + k))}</td><td>${esc(b)}</td><td class="v">${fmtKm2(z(a[b]))}</td></tr>`).join('')}</table>`,
    };
  }), ser, { stacked: true, fmt: x => x.toFixed(0) });

  // land use x beheer for the selection
  document.querySelectorAll('.sel-lbl').forEach(e => { e.textContent = selLabel(); });
  const keys = keysOf(S.sel), crops = {};
  for (const key of keys) for (const [lu, bb] of Object.entries(D.areas[key].crops)) {
    crops[lu] ??= Object.fromEntries(B.map(b => [b, 0]));
    for (const b of B) crops[lu][b] += z(bb[b]);
  }
  const lus = Object.keys(crops).sort((a, b) => sum(B.map(x => crops[b][x])) - sum(B.map(x => crops[a][x])));
  const km = x => x ? (x / 1e6).toFixed(x >= 1e7 ? 0 : 1) : '';
  $('crop-table').innerHTML = `<table class="dt"><thead><tr><th>Land use</th>${B.map((b, k) => `<th>${swatch(col('b' + k))} ${esc(b)}</th>`).join('')}<th>Total</th></tr></thead><tbody>`
    + lus.map(lu => `<tr><td class="l">${esc(lu)}</td>${B.map(b => `<td>${km(crops[lu][b])}</td>`).join('')}<td><b>${km(sum(B.map(b => crops[lu][b])))}</b></td></tr>`).join('')
    + `<tr class="sel"><td class="l">Total</td>${B.map(b => `<td>${km(sum(lus.map(lu => crops[lu][b])))}</td>`).join('')}<td>${km(sum(lus.flatMap(lu => B.map(b => crops[lu][b]))))}</td></tr></tbody></table>`;

  // demand areas: workbook vs tables
  const yr = yearData(S.year);
  $('darea-table').innerHTML = `<table class="dt"><thead><tr><th>Region</th>${CATS.map(c => `<th>${esc(c)} workbook</th><th>${esc(c)} tables</th>`).join('')}</tr></thead><tbody>`
    + D.regions.map(r => {
      const x = yr.regions[r.key];
      return `<tr data-k="${esc(r.key)}"><td class="l">${esc(regionName(r.key))}</td>${CATS.map(c => {
        const a = z(x.area_sheet[c]), b = z(x.area_tables[c]), bad = Math.abs(a - b) > 1;
        return `<td class="${bad ? 'bad-cell' : ''}">${km(a) || '0'}</td><td>${km(b) || '0'}</td>`;
      }).join('')}</tr>`;
    }).join('') + `</tbody></table><div class="muted small">Red: the demand sheet uses an area that differs from the area tables
      (${D.demand_areas ? Object.entries(D.demand_areas).map(([k, v]) => `${k} = ${v.join(' + ')}`).join('; ') : ''}).</div>`;
  $('darea-table').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => selectRegion(tr.dataset.k));

  // Kc heat table
  const K = D.kc, hi = Math.max(...K.values.flat().map(z));
  $('kc-table').innerHTML = `<table class="dt heat"><thead><tr><th>Land use</th>${MONTHS.map(m => `<th class="m" colspan="3">${m}</th>`).join('')}</tr></thead><tbody>`
    + K.landgebruik.map((lu, j) => `<tr><td class="l" title="${esc(K.codes[j])}">${esc(lu)}</td>${K.values[j].map((x, i) => `<td class="h" style="background:${ramp(SEQ(), z(x) / hi)};color:${z(x) / hi > 0.55 ? '#fff' : 'var(--text-primary)'}" title="${esc(lu)} · ${dekLabel(i + 1)}: Kc ${x}">${x === null ? '' : (+x).toFixed(1).replace(/^0\./, '.')}</td>`).join('')}</tr>`).join('')
    + '</tbody></table>';
}

/* ------------------------------------------------------------------ checks */
function renderChecks() {
  const C = S.data.checks.slice().sort((a, b) => (a.ok - b.ok) || ((a.severity === 'error' ? 0 : 1) - (b.severity === 'error' ? 0 : 1)));
  const nOk = C.filter(c => c.ok).length;
  $('checks-table').innerHTML = `<p class="small">${nOk} of ${C.length} checks pass.</p><table class="dt"><thead><tr><th>Result</th><th>Year</th><th class="l">Region</th><th class="l">Check</th><th class="l">Detail</th></tr></thead><tbody>`
    + C.map(c => `<tr class="${c.ok ? '' : 'fail'}"><td class="${c.ok ? 'ok' : 'bad'}"><span class="stat"><span class="ico">${c.ok ? '✓' : c.severity === 'error' ? '✗' : '⚠'}</span>${c.ok ? 'ok' : c.severity}</span></td>
      <td>${c.year ?? ''}</td><td class="l">${esc(c.regio)}</td><td class="l">${esc(c.name)}</td><td class="l">${esc(c.detail)}</td></tr>`).join('') + '</tbody></table>';
}

/* ---------------------------------------------------------------- plumbing */
function areaWarning() {
  const yr = yearData(S.year);
  const bad = S.data.regions.filter(r => CATS.some(c => Math.abs(z(yr.regions[r.key].area_sheet[c]) - z(yr.regions[r.key].area_tables[c])) > 1));
  const noMet = S.data.regions.filter(r => !yr.regions[r.key].meteo);
  const parts = [];
  if (bad.length) parts.push(S.area === 'sheet'
    ? `The workbook's demand area differs from the area tables for ${bad.map(r => r.nummer ?? r.naam).join(', ')} (open water peil area; see Areas &amp; Kc). Choose <b>Areas: area tables</b> to use the corrected areas.`
    : `Using the areas of the area tables: the level management demand differs from the workbook for ${bad.map(r => r.nummer ?? r.naam).join(', ')}.`);
  if (noMet.length) parts.push(`No meteo in ${S.year} for ${noMet.map(r => r.naam).join(', ')}: its demand is zero.`);
  $('area-warn').hidden = !parts.length;
  $('area-warn').innerHTML = parts.length ? `<span class="ico">⚠</span>${parts.join(' ')}` : '';
}
function safe(what, f) { try { f(); } catch (e) { console.error(what, e); } }
function renderAll() {
  if (!S.data) return;
  document.querySelectorAll('.vol-lbl').forEach(e => { e.textContent = unit('vol'); });
  document.querySelectorAll('.mm-lbl').forEach(e => { e.textContent = unit('mm'); });
  document.querySelectorAll('.per-lbl').forEach(e => { e.textContent = S.cum ? 'cumulative from 1 January' : 'per dekade'; });
  document.querySelectorAll('.yr-lbl').forEach(e => { e.textContent = S.year; });
  document.querySelectorAll('.prd-lbl').forEach(e => { e.textContent = periodLabel(); });
  document.querySelectorAll('.sel-lbl').forEach(e => { e.textContent = selLabel(); });
  $('setting-note').textContent = `Kc = ${kcVal()} · ${S.area === 'sheet' ? 'workbook areas' : 'area-table areas'}`;
  areaWarning();
  safe('map', renderMap);
  if (S.tab === 'region') safe('region', renderRegion);
  if (S.tab === 'compare') safe('compare', renderCompare);
  if (S.tab === 'reference') safe('reference', renderReference);
  if (S.tab === 'areas') safe('areas', renderAreas);
  if (S.tab === 'checks') safe('checks', renderChecks);
}
function setTab(t, render = true) {
  S.tab = t;
  document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
  document.querySelectorAll('.tab').forEach(s => s.classList.toggle('on', s.id === 'tab-' + t));
  history.replaceState(null, '', location.search + '#' + t);
  if (render) renderAll();
}
function seg(id, attr, onPick) {
  $(id).querySelectorAll('button').forEach(b => b.onclick = () => {
    $(id).querySelectorAll('button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-checked', x === b); });
    onPick(b.dataset[attr]);
  });
}
function wireControls() {
  document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => setTab(b.dataset.tab));
  seg('year-seg', 'year', y => { S.year = +y; renderAll(); });
  seg('kc-seg', 'kc', k => { S.kc = k; S.views = {}; renderAll(); });
  seg('area-seg', 'area', a => { S.area = a; S.views = {}; renderAll(); });
  seg('rate-seg', 'rate', r => { S.rate = r === '1'; renderAll(); });
  seg('period-seg', 'period', p => { S.period = p; renderAll(); });
  seg('cum-seg', 'cum', c => { S.cum = c === '1'; renderAll(); });
  seg('refcat-seg', 'cat', c => { S.refCat = c; renderAll(); });
  $('map-var').onchange = e => { S.mapVar = e.target.value; S.cmpVar = S.mapVar; $('cmp-var').value = S.cmpVar; renderAll(); };
  $('cmp-var').onchange = e => { S.cmpVar = e.target.value; S.mapVar = S.cmpVar; $('map-var').value = S.mapVar; renderAll(); };
  $('csv').onclick = e => { e.preventDefault(); regionCSV(); };
  $('csv-cmp').onclick = () => S.cmpCSV?.();
  $('csv-ref').onclick = () => S.refCSV?.();
  let rt;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderAll, 150); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderAll);
}

init();
