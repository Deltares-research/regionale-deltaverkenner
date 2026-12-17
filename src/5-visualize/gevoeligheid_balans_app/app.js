'use strict';
/* Sensitivity analysis peil x capillary rise: how the water balance shifts - static app, no dependencies.
   Data: data/5-visualization/gevoeligheid_balans/gevoeligheid_balans.json, written by src/4-analyze/gevoeligheid_balans.py
   from the region workbooks (data/4-output/YYYYMMDD/gevoeligheid_peil_capillair_<Regio>.xlsx or the zip with all of them).
   All volumes in the data are Mm3 per dekade. */

const DATA_URL = new URLSearchParams(location.search).get('data') || '../../../data/5-visualization/gevoeligheid_balans/gevoeligheid_balans.json';
const ND = 36;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ROMAN = ['I', 'II', 'III'];
const dekLabel = d => `${MONTHS[Math.floor((d - 1) / 3)]} ${ROMAN[(d - 1) % 3]}`;
const ALL = 'all';
const OWN = 'own';

/* term catalogue: label, colour key, kind ('vol' volume, 'pct' ratio) */
const T = {
  p: { label: 'Precipitation on land', short: 'P land', c: 'p' },
  kwel: { label: 'Kwel into the land', short: 'Kwel land', c: 'kwel' },
  ber_opp: { label: 'Sprinkling from surface water (aanvoer opp)', short: 'Sprinkling opp', c: 'ber_opp' },
  ber_gw: { label: 'Sprinkling from groundwater (aanvoer GW)', short: 'Sprinkling GW', c: 'ber_gw' },
  peil: { label: 'Level supply to zone 2 (peilaanvulling)', short: 'Level supply (peil)', c: 'peil' },
  door: { label: 'Doorspoeling', short: 'Doorspoeling', c: 'door' },
  eta: { label: 'Actual evapotranspiration land (ETa)', short: 'ETa land', c: 'eta' },
  afv_land: { label: 'Discharge from land to open water', short: 'Discharge land', c: 'afv_land' },
  wegz: { label: 'Wegzijging from the land', short: 'Wegzijging land', c: 'wegz' },
  ds_land: { label: 'Storage change land (root zone + zone 2)', short: 'Storage land', c: 'ds_land' },
  ow_p: { label: 'Precipitation on open water', short: 'P open water', c: 'p' },
  ow_kwel: { label: 'Kwel into open water', short: 'Kwel open water', c: 'kwel' },
  extern: { label: 'Extern: let into the open water from outside the region', short: 'Extern (inlet)', c: 'extern' },
  ow_e: { label: 'Evaporation open water', short: 'E open water', c: 'ow_e' },
  ow_wegz: { label: 'Wegzijging from open water', short: 'Wegzijging open water', c: 'wegz' },
  afv_regio: { label: 'Discharge from the region (afvoer regio)', short: 'Discharge region', c: 'afv_regio' },
  ds_ow: { label: 'Storage change open water (bucket without level management)', short: 'Storage open water', c: 'ds_ow' },
  /* summaries */
  buiten: { label: 'Water from outside the region (extern + sprinkling GW + doorspoeling)', short: 'From outside the region', c: 'extern' },
  beregening: { label: 'Sprinkling (opp + GW)', short: 'Sprinkling', c: 'ber_opp' },
  sw_land: { label: 'Intake of the land from open water (opp + peil + doorspoeling)', short: 'Land intake from open water', c: 'peil' },
  epot: { label: 'Potential ET land (Epot × Kc)', short: 'Epot × Kc', c: 'eta' },
  tekort: { label: 'Moisture deficit (demand not met)', short: 'Deficit', c: 'wegz' },
  eta_pct: { label: 'ETa / potential (land)', short: 'ETa / potential', c: 'eta', kind: 'pct' },
  ds_tot: { label: 'Storage change region (land + open water)', short: 'Storage region', c: 'ds_land' },
};
/* the three balances; labels per balance where a flux plays another role */
const BAL = {
  land: { label: 'Land', in: ['p', 'kwel', 'ber_opp', 'ber_gw', 'peil', 'door'], out: ['eta', 'afv_land', 'wegz'], ds: ['ds_land'], rename: {} },
  ow: { label: 'Open water', in: ['ow_p', 'ow_kwel', 'afv_land', 'extern'], out: ['ow_e', 'ow_wegz', 'ber_opp', 'peil', 'door', 'afv_regio'], ds: ['ds_ow'],
    rename: { afv_land: 'Inflow from land', ber_opp: 'To land: sprinkling', peil: 'To land: level supply (peil)', door: 'To land: doorspoeling' } },
  region: { label: 'Region', in: ['p', 'ow_p', 'kwel', 'ow_kwel', 'extern', 'ber_gw'], out: ['eta', 'ow_e', 'wegz', 'ow_wegz', 'afv_regio'], ds: ['ds_land', 'ds_ow'], rename: {} },
};
const METRICS = ['buiten', 'extern', 'peil', 'beregening', 'ber_opp', 'ber_gw', 'eta', 'eta_pct', 'afv_land', 'afv_regio', 'ds_land', 'ds_ow', 'tekort'];
const RESP_TERMS = ['buiten', 'extern', 'peil', 'beregening', 'ber_opp', 'ber_gw', 'sw_land', 'eta', 'eta_pct', 'tekort', 'afv_land', 'afv_regio', 'ow_e', 'ow_wegz', 'ds_land', 'ds_ow', 'ds_tot'];
const KPI = ['buiten', 'extern', 'peil', 'beregening', 'eta', 'afv_regio', 'ds_land'];

const S = {
  data: null, sel: 'Deelregio17', period: 'year', unit: 'vol', tab: 'change', comp: 'region',
  ref: { f: OWN, c: 1 }, cas: { f: 0.8, c: 1 }, metric: 'buiten', respTerm: 'extern', cmpTerm: 'extern', cache: {},
};
const $ = id => document.getElementById(id);
const sum = a => a.reduce((x, y) => x + y, 0);
const z = x => (x === null || x === undefined || !Number.isFinite(x)) ? 0 : x;
const col = k => `var(--c-${k})`;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/* ------------------------------------------------------------------ data */
async function getData() {
  if (window.GB_DATA) return window.GB_DATA;
  const r = await fetch(DATA_URL);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}

async function init() {
  try {
    S.data = await getData();
  } catch (e) {
    document.querySelector('main').innerHTML = `<div class="card"><h3>No data found</h3><p>Could not load
      <code>${esc(DATA_URL)}</code> (${esc(e.message)}). Run <code>python src/5-visualize/gevoeligheid_balans_app/serve.py</code>
      from the repository root (it exports the workbooks and serves this page).</p></div>`;
    return;
  }
  const D = S.data;
  D.byKey = Object.fromEntries(D.regions.map(r => [r.key, r]));
  for (const r of D.regions) {
    r.caseOf = {};
    for (const [id, c] of Object.entries(r.cases)) r.caseOf[`${c.fraction === null ? OWN : c.fraction}|${c.factor}`] = id;
  }
  if (!D.byKey[S.sel]) S.sel = D.regions[0].key;
  const fOpts = [...D.fractions.map(f => `<option value="${f}">${f}</option>`), `<option value="${OWN}">own (0.6 / 0.8 / 0.8)</option>`].join('');
  const cOpts = D.factors.map(c => `<option value="${c}">× ${c.toFixed(1)}</option>`).join('');
  for (const id of ['ref-f', 'cas-f']) $(id).innerHTML = fOpts;
  for (const id of ['ref-c', 'cas-c']) $(id).innerHTML = cOpts;
  $('metric').innerHTML = METRICS.map(k => `<option value="${k}">Δ ${esc(T[k].short)}</option>`).join('');
  $('resp-term').innerHTML = RESP_TERMS.map(k => `<option value="${k}">${esc(T[k].short)}</option>`).join('');
  $('cmp-term').innerHTML = RESP_TERMS.map(k => `<option value="${k}">${esc(T[k].short)}</option>`).join('');
  const nErr = D.checks.filter(c => !c.ok && c.severity === 'error').length, nWarn = D.checks.filter(c => !c.ok && c.severity === 'warning').length;
  $('dataset-meta').textContent = `${D.folder} · ${D.regions.length} regions × ${Object.keys(D.regions[0].cases).length} cases · streefpeil_fractie × max_capillaire_opstijging`;
  $('global-status').className = `status-pill ${nErr ? 'bad' : 'ok'}`;
  $('global-status').innerHTML = `<span class="ico">${nErr ? '✗' : '✓'}</span>${nErr ? `${nErr} check(s) failed` : 'All balances close'}${nWarn ? ` · ${nWarn} warning(s)` : ''}`;
  $('global-status').style.cursor = 'pointer';
  $('global-status').onclick = () => setTab('checks');
  const q = new URLSearchParams(location.search);
  if (q.get('regio')) { const r = D.regions.find(r => String(r.nummer) === q.get('regio') || r.key === q.get('regio')); if (r) S.sel = r.key; }
  wireControls();
  syncPickers();
  const h = location.hash.slice(1);
  if (['change', 'response', 'compare', 'checks'].includes(h)) setTab(h, false);
  renderAll();
}

const regionName = key => { if (key === ALL) return "All deelregio's"; const r = S.data.byKey[key]; return r.nummer ? `${r.nummer} · ${r.naam}` : r.naam; };
/* 'All' = the 21 deelregio's; Kampereiland lies inside a deelregio and is not added */
const keysOf = sel => sel === ALL ? S.data.regions.filter(r => r.nummer !== null).map(r => r.key) : [sel];
const areaOf = sel => sum(keysOf(sel).map(k => { const a = S.data.byKey[k].area_km2; return a.land + a.ow_peil + a.ow_np; }));
const caseId = (key, cs) => S.data.byKey[key].caseOf[`${cs.f}|${cs.c}`];
const caseName = cs => cs.f === OWN ? `own streefpeil (0.6 / 0.8 / 0.8), capillary × ${cs.c.toFixed(1)}` : `streefpeil_fractie ${cs.f}, capillary × ${cs.c.toFixed(1)}`;
const caseShort = cs => `${cs.f === OWN ? 'own' : cs.f} · ×${cs.c.toFixed(1)}`;

/** All balance terms (Mm3 per dekade) of one region and case, summed over the regions of a selection. */
function terms(sel, cs) {
  const id = `${sel}|${cs.f}|${cs.c}`;
  if (S.cache[id]) return S.cache[id];
  const out = {};
  const add = (k, arr) => { const o = out[k] || (out[k] = new Array(ND).fill(0)); for (let i = 0; i < ND; i++) o[i] += z(arr[i]); };
  for (const key of keysOf(sel)) {
    const r = S.data.byKey[key], s = r.cases[caseId(key, cs)].s;
    for (const [k, v] of Object.entries(s)) add(k, v);
    add('kwel', r.kwel); add('wegz', r.wegz);
  }
  const f = (fn) => Array.from({ length: ND }, (_, i) => fn(i));
  const o = out;
  o.ds_land = f(i => o.p[i] + o.kwel[i] + o.ber_opp[i] + o.ber_gw[i] + o.peil[i] + o.door[i] - o.eta[i] - o.afv_land[i] - o.wegz[i]);
  o.ds_ow = f(i => o.ow_p[i] + o.ow_kwel[i] + o.afv_land[i] + o.extern[i] - o.ow_e[i] - o.ow_wegz[i] - o.ber_opp[i] - o.peil[i] - o.door[i] - o.afv_regio[i]);
  o.ds_tot = f(i => o.ds_land[i] + o.ds_ow[i]);
  o.buiten = f(i => o.extern[i] + o.ber_gw[i] + o.door[i]);
  o.beregening = f(i => o.ber_opp[i] + o.ber_gw[i]);
  o.sw_land = f(i => o.ber_opp[i] + o.peil[i] + o.door[i]);
  return (S.cache[id] = o);
}

/* ------------------------------------------------------------ periods & units */
const inPeriod = i => { const [a, b] = S.data.summer; const s = i + 1 >= a && i + 1 <= b; return S.period === 'year' || (S.period === 'summer' ? s : !s); };
const sumP = arr => { let t = 0; for (let i = 0; i < ND; i++) if (inPeriod(i)) t += z(arr[i]); return t; };
const periodLabel = () => ({ year: 'whole year', summer: `summer half-year (dekade ${S.data.summer[0]}–${S.data.summer[1]})`, winter: 'winter half-year' })[S.period];
/** total of a term over the period (Mm3, or % for the ETa ratio) */
function total(sel, cs, k) {
  const o = terms(sel, cs);
  if (k === 'eta_pct') { const p = sumP(o.epot); return p ? 100 * sumP(o.eta) / p : NaN; }
  return sumP(o[k]);
}
/** convert a volume (Mm3) to the display unit for a selection */
const conv = (x, sel = S.sel) => S.unit === 'mm' ? x / areaOf(sel) * 1e3 : x;
const kindOf = k => T[k]?.kind === 'pct' ? 'pct' : 'vol';
const unit = (kind = 'vol') => kind === 'pct' ? '%' : S.unit === 'mm' ? 'mm' : 'Mm³';
const dispTotal = (sel, cs, k) => kindOf(k) === 'pct' ? total(sel, cs, k) : conv(total(sel, cs, k), sel);
function fmt(x, kind = 'vol') {
  if (!Number.isFinite(x)) return '–';
  const a = Math.abs(x);
  const s = kind === 'pct' ? x.toFixed(1) : a >= 100 ? x.toFixed(0) : a >= 10 ? x.toFixed(1) : a >= 0.995 ? x.toFixed(1) : a >= 0.0995 ? x.toFixed(2) : a === 0 ? '0' : x.toFixed(3);
  return s.replace(/^-(0(\.0+)?)$/, '$1');
}
const fmtD = (x, kind = 'vol') => { const s = fmt(x, kind); return /^0(\.0+)?$/.test(s) ? '±0' : (x > 0 ? '+' : '') + s.replace('-', '−'); };
const fmtU = (x, kind = 'vol') => `${fmt(x, kind)} ${unit(kind)}`;
const fmtDU = (x, kind = 'vol') => `${fmtD(x, kind)} ${kind === 'pct' ? 'pp' : unit(kind)}`;
/* relative change; not for storage terms (a change of a signed storage change has no meaningful %) */
const pct = (d, r, k = '') => Math.abs(r) > 1e-6 && Math.abs(d) >= 1e-4 && !k.startsWith('ds') ? `${d >= 0 ? '+' : '−'}${Math.abs(d / r * 100).toFixed(Math.abs(d / r) < 0.1 ? 1 : 0)}%` : '';
function axisFmt(t) {
  const a = Math.abs(t);
  if (a === 0) return '0';
  if (a >= 1e4) return +(t / 1e3).toPrecision(3) + 'k';
  return String(+t.toPrecision(4));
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
  $(id).innerHTML = items.map(it => `<span class="k">${swatch(it.color, it.kind || 'sw')}${esc(it.label)}</span>`).join('');
}
const hover = (node, html) => { node.addEventListener('mousemove', ev => showTip(typeof html === 'function' ? html() : html, ev)); node.addEventListener('mouseleave', hideTip); };

/* colour ramps (as in the region app): diverging red (negative) - grey - blue (positive) */
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, t) => { const A = hex(a), B = hex(b); return `rgb(${A.map((x, i) => Math.round(x + (B[i] - x) * t)).join(',')})`; };
function ramp(stops, t) {
  t = Math.max(0, Math.min(1, t));
  const f = t * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(f));
  return mix(stops[i], stops[i + 1], f - i);
}
const dark = () => matchMedia('(prefers-color-scheme: dark)').matches;
const DIV_NEG = () => dark() ? ['#383838', '#a83a3b', '#f5aaa9'] : ['#efefef', '#ec4647', '#9f2a2b'];
const DIV_POS = () => dark() ? ['#383838', '#2370cd', '#9dc8f7'] : ['#efefef', '#338ced', '#0f4a96'];
const divColor = (x, m) => x >= 0 ? ramp(DIV_POS(), x / (m || 1)) : ramp(DIV_NEG(), -x / (m || 1));
const inkOn = (x, m) => Math.abs(x) / (m || 1) > 0.6 ? '#fff' : 'var(--text-primary)';

/* ------------------------------------------------------- change decomposition */
/**
 * The change of a balance from reference to case, split into where it comes from (sources) and where it goes (uses).
 * Inflow up / outflow down / storage drawn down are sources; the rest are uses. Both halves are equal.
 * Returns [{k, label, color, d (signed change of the term), side: 'src'|'use', v (>= 0), values (per dekade, signed: + source, - use)}].
 */
function budget(comp, sel = S.sel) {
  const B = BAL[comp], a = terms(sel, S.ref), b = terms(sel, S.cas);
  const items = [];
  const push = (k, sign) => {
    const d = sumP(b[k]) - sumP(a[k]);
    const per = b[k].map((x, i) => sign * (x - a[k][i]));
    const tot = sign * d;
    const role = sign > 0 ? 'in' : k.startsWith('ds') ? 'ds' : 'out';
    const name = B.rename[k] || T[k].short;
    const what = tot >= 0
      ? (role === 'in' ? `more ${name.toLowerCase()}` : role === 'ds' ? `${name.toLowerCase()}: drawn down more` : `less ${name.toLowerCase()}`)
      : (role === 'in' ? `less ${name.toLowerCase()}` : role === 'ds' ? `${name.toLowerCase()}: more left in storage` : `more ${name.toLowerCase()}`);
    items.push({ k, label: name, what, color: col(T[k].c), d, side: tot >= 0 ? 'src' : 'use', v: Math.abs(tot), values: per, role });
  };
  B.in.forEach(k => push(k, 1));
  B.out.forEach(k => push(k, -1));
  B.ds.forEach(k => push(k, -1));
  return items;
}

/* ================================================================== BALANCE CHANGE */
function renderChange() {
  const sel = S.sel, a = S.ref, b = S.cas;
  $('region-title').textContent = regionName(sel);
  const A = keysOf(sel).map(k => S.data.byKey[k].area_km2);
  const land = sum(A.map(x => x.land)), owp = sum(A.map(x => x.ow_peil)), ownp = sum(A.map(x => x.ow_np));
  const peilLand = sum(A.map(x => x.land * z(x.peil_frac)));
  $('region-sub').textContent = `land ${land.toFixed(0)} km² (${(100 * peilLand / land).toFixed(0)}% with level management '+ peil'), open water ${owp.toFixed(1)} km² with and ${ownp.toFixed(1)} km² without level management · `
    + `reference: ${caseName(a)} · case: ${caseName(b)}`;
  renderWarn();
  renderKPIs();
  renderStory();
  renderConcept();
  renderMatrix();
  renderBudget();
  renderBalTable();
  renderDekade();
}

function renderWarn() {
  const parts = [];
  if (S.ref.f === S.cas.f && S.ref.c === S.cas.c) parts.push('The case equals the reference: pick another case (click a cell of the grid) to see a change.');
  const noPeil = keysOf(S.sel).filter(k => S.data.byKey[k].area_km2.peil_frac === 0 && S.data.byKey[k].area_km2.ow_peil === 0);
  if (noPeil.length) parts.push(`${noPeil.map(regionName).join(', ')}: no land or open water under level management, so streefpeil_fractie has no effect.`);
  $('warn').hidden = !parts.length;
  $('warn').innerHTML = parts.length ? `<span class="ico">ⓘ</span>${parts.map(esc).join(' ')}` : '';
}

function renderKPIs() {
  $('kpis').innerHTML = KPI.map(k => {
    const kind = kindOf(k), ra = dispTotal(S.sel, S.ref, k), rb = dispTotal(S.sel, S.cas, k), d = rb - ra;
    const extra = k === 'eta' ? ` · ${fmt(total(S.sel, S.ref, 'eta_pct'), 'pct')} → ${fmt(total(S.sel, S.cas, 'eta_pct'), 'pct')}% of potential` : '';
    return `<div class="kpi" title="${esc(T[k].label)}"><div class="l">${swatch(col(T[k].c))}${esc(T[k].short)}</div>
      <div class="v">${fmtDU(d, kind)}</div>
      <div class="s">${fmt(ra, kind)} → ${fmt(rb, kind)} ${unit(kind)}${pct(d, ra, k) ? ` (${pct(d, ra, k)})` : ''}${extra}</div></div>`;
  }).join('');
}

/** One or two sentences: the largest sources and uses of the region's change. */
function renderStory() {
  const items = budget('region').filter(x => conv(x.v) >= 5e-4);
  const tot = sum(items.filter(x => x.side === 'src').map(x => x.v));
  if (!items.length || conv(tot) < 1e-3 * Math.max(1, Math.abs(conv(total(S.sel, S.ref, 'p'))))) {
    $('story').innerHTML = `The region's water balance is (nearly) the same in the reference and the case (${periodLabel()}).`;
    return;
  }
  const list = side => items.filter(x => x.side === side).sort((x, y) => y.v - x.v).slice(0, 3)
    .map(x => `${esc(x.what)} <b>${fmt(conv(x.v))}</b> (${(100 * x.v / tot).toFixed(0)}%)`).join(', ');
  const land = budget('land').filter(x => conv(x.v) >= 5e-4), ltot = sum(land.filter(x => x.side === 'src').map(x => x.v));
  const lu = land.filter(x => x.side === 'use').sort((x, y) => y.v - x.v).slice(0, 2).map(x => `${esc(x.what)} ${fmt(conv(x.v))}`).join(', ');
  const ls = land.filter(x => x.side === 'src').sort((x, y) => y.v - x.v).slice(0, 2).map(x => `${esc(x.what)} ${fmt(conv(x.v))}`).join(', ');
  $('story').innerHTML = `From reference to case, <b>${fmt(conv(tot))} ${unit()}</b> of water shifts in the region's balance (${periodLabel()}).
    It comes from: ${list('src')}. It goes to: ${list('use')}.
    ${ltot > 0 ? `In the land itself ${fmt(conv(ltot))} ${unit()} shifts: from ${ls}; to ${lu}.` : ''}`;
}

/* ------------------------------------------------------------- concept figure */
function arrowShape(x1, y1, x2, y2, w) {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, nx = -uy, ny = ux;
  const hw = Math.max(w, 1.5) / 2, head = Math.min(L * 0.45, Math.max(9, hw * 1.6)), hh = Math.max(hw + 4, hw * 1.7);
  const bx = x2 - ux * head, by = y2 - uy * head;
  const p = [[x1 + nx * hw, y1 + ny * hw], [bx + nx * hw, by + ny * hw], [bx + nx * hh, by + ny * hh], [x2, y2],
    [bx - nx * hh, by - ny * hh], [bx - nx * hw, by - ny * hw], [x1 - nx * hw, y1 - ny * hw]];
  return p.map(q => q.map(v => v.toFixed(1)).join(',')).join(' ');
}

function renderConcept() {
  const host = $('concept'); host.innerHTML = '';
  const W = 900, H = 520;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Water balance of the case with the change from the reference' }, host);
  const ta = terms(S.sel, S.ref), tb = terms(S.sel, S.cas);
  const V = k => sumP(tb[k]), R = k => sumP(ta[k]);
  const flows = ['p', 'ow_p', 'eta', 'ow_e', 'kwel', 'ow_kwel', 'wegz', 'ow_wegz', 'ber_gw', 'extern', 'afv_regio', 'afv_land', 'ber_opp', 'peil', 'door'];
  const maxF = Math.max(...flows.flatMap(k => [Math.abs(V(k)), Math.abs(R(k))]), 1e-9);
  const width = v => Math.abs(v) / maxF * 34;
  el('rect', { class: 'frame', x: 70, y: 96, width: 760, height: 316, rx: 14 }, svg);
  el('text', { class: 't-name', x: 80, y: 404 }, svg, 'region boundary');
  el('rect', { class: 'box-land', x: 120, y: 180, width: 380, height: 150, rx: 10 }, svg);
  el('rect', { class: 'box-ow', x: 600, y: 200, width: 180, height: 120, rx: 10 }, svg);
  el('text', { class: 't-box', x: 135, y: 202 }, svg, 'Land');
  el('text', { class: 't-box', x: 612, y: 222 }, svg, 'Open water');
  const dsText = (k, x, y) => {
    el('text', { class: 't-name', x, y }, svg, 'storage change');
    el('text', { class: 't-val', x, y: y + 16 }, svg, `${fmtD(conv(V(k)))} ${unit()}`);
    const d = conv(V(k) - R(k));
    el('text', { class: 't-d' + (Math.abs(d) < 5e-4 ? ' zero' : ''), x, y: y + 31 }, svg, `(${fmtD(d)} vs ref.)`);
  };
  dsText('ds_land', 135, 300 - 30);
  dsText('ds_ow', 612, 270);
  /* arrow: from (x1,y1) to (x2,y2); label anchored at (lx,ly) */
  const arrow = (k, x1, y1, x2, y2, lx, ly, anchor = 'start', name = T[k].short) => {
    const v = V(k), r = R(k);
    const all = keysOf(S.sel).length;
    if (Math.abs(v) < 1e-9 && Math.abs(r) < 1e-9) return;
    // vertical arrows: put the label clear of the shaft (and of the head, which is wider)
    if (x1 === x2 && anchor === 'start') lx = x1 + Math.max(width(v), width(r)) * 0.85 + 8;
    const g = el('g', { class: 'flux' }, svg);
    const p = el('polygon', { points: arrowShape(x1, y1, x2, y2, width(v)) }, g);
    p.style.fill = col(T[k].c);
    if (Math.abs(width(r) - width(v)) > 0.6) el('polygon', { class: 'ghost', points: arrowShape(x1, y1, x2, y2, width(r)) }, g);
    const t = el('text', { x: lx, y: ly, 'text-anchor': anchor }, g);
    el('tspan', { class: 't-name', x: lx, dy: 0 }, t, name);
    el('tspan', { class: 't-val', x: lx, dy: 15 }, t, fmt(conv(v)));
    const d = conv(v - r);
    el('tspan', { class: 't-d' + (Math.abs(d) < 5e-4 ? ' zero' : ''), dx: 5 }, t, `(${fmtD(d)})`);
    hover(g, `<div class="tt-h">${esc(T[k].label)}</div><table>
      <tr><td>Reference</td><td class="v">${fmtU(conv(r))}</td></tr><tr><td>Case</td><td class="v">${fmtU(conv(v))}</td></tr>
      <tr><td>Change</td><td class="v">${fmtDU(conv(v - r))}${pct(v - r, r, k) ? ` (${pct(v - r, r, k)})` : ''}</td></tr></table>
      <div class="muted small">${esc(periodLabel())}${all > 1 ? ` · ${all} regions` : ''}</div>`);
  };
  // atmosphere
  arrow('p', 200, 30, 200, 178, 210, 40, 'start', 'Precipitation');
  arrow('eta', 330, 178, 330, 30, 340, 40, 'start', 'ETa');
  arrow('ow_p', 650, 60, 650, 198, 660, 70, 'start', 'P');
  arrow('ow_e', 730, 198, 730, 60, 740, 70, 'start', 'E');
  // subsurface
  arrow('kwel', 200, 480, 200, 332, 210, 470, 'start', 'Kwel');
  arrow('wegz', 330, 332, 330, 480, 340, 470, 'start', 'Wegzijging');
  arrow('ow_kwel', 650, 480, 650, 322, 660, 470, 'start', 'Kwel');
  arrow('ow_wegz', 730, 322, 730, 480, 740, 470, 'start', 'Wegz.');
  // outside the region
  arrow('ber_gw', 10, 300, 118, 300, 10, 262, 'start', 'Sprinkling GW');
  arrow('extern', 895, 225, 782, 225, 895, 160, 'end', 'Extern (inlet)');
  arrow('afv_regio', 782, 292, 895, 292, 895, 340, 'end', 'Discharge region');
  // land <-> open water
  arrow('afv_land', 502, 205, 598, 205, 550, 150, 'middle', 'Discharge land');
  arrow('ber_opp', 598, 255, 502, 255, 550, 228, 'middle', 'Sprinkling opp');
  arrow('peil', 598, 300, 502, 300, 550, 274, 'middle', 'Level supply');
  arrow('door', 598, 325, 502, 325, 550, 345, 'middle', 'Doorspoeling');
}

/* --------------------------------------------------------------- case matrix */
function renderMatrix() {
  const D = S.data, k = S.metric, kind = kindOf(k);
  const cols = [...D.fractions, OWN];
  const base = dispTotal(S.sel, S.ref, k);
  const val = (f, c) => dispTotal(S.sel, { f, c }, k) - base;
  const all = D.factors.flatMap(c => cols.map(f => val(f, c)));
  const m = Math.max(...all.map(Math.abs)) || 1;
  let h = `<table class="mx"><thead><tr><th class="rh">capillary ×</th>${cols.map(f => `<th class="${f === OWN ? 'ownh' : ''}">${f === OWN ? 'own' : f}</th>`).join('')}</tr></thead><tbody>`;
  for (const c of D.factors) {
    h += `<tr><th class="rh">${c.toFixed(1)}</th>`;
    for (const f of cols) {
      const v = val(f, c), isCase = S.cas.f == f && S.cas.c === c, isRef = S.ref.f == f && S.ref.c === c;
      h += `<td data-f="${f}" data-c="${c}" class="${isCase ? 'case' : ''}${isRef ? ' ref' : ''}" style="background:${divColor(v, m)};color:${inkOn(v, m)}"
        title="${esc(caseName({ f, c }))}: Δ ${esc(T[k].short)} ${esc(fmtDU(v, kind))} vs the reference">${fmtD(v, kind)}</td>`;
    }
    h += '</tr>';
  }
  h += `</tbody></table><div class="muted small">streefpeil_fractie →</div>`;
  $('matrix').innerHTML = h;
  $('matrix').querySelectorAll('td').forEach(td => td.onclick = ev => {
    const cs = { f: td.dataset.f === OWN ? OWN : +td.dataset.f, c: +td.dataset.c };
    if (ev.shiftKey) S.ref = cs; else S.cas = cs;
    syncPickers(); renderAll();
  });
  $('matrix-note').innerHTML = `Cells: change of <b>${esc(T[k].label)}</b> from the reference (${unit(kind) === '%' ? 'percentage points' : unit(kind)}, ${esc(periodLabel())}).
    Blue: more, red: less. Pick the quantity with <i>Colour by</i> at the top.`;
}

/* ------------------------------------------------------------- budget figure */
function renderBudget() {
  const host = $('budget'); host.innerHTML = '';
  const comps = ['region', 'land', 'ow'];
  const data = comps.map(c => ({ c, items: budget(c) }));
  const W = Math.max(520, host.clientWidth || 800), lw = 120, rw = 70, bh = 18, gap = 6, rowH = bh * 2 + gap + 24;
  const H = rowH * comps.length + 6;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Where the change of each balance comes from and where it goes' }, host);
  const maxT = Math.max(1e-12, ...data.map(d => sum(d.items.filter(x => x.side === 'src').map(x => x.v))));
  const X = v => v / maxT * (W - lw - rw);
  const seen = new Map();
  data.forEach(({ c, items }, j) => {
    const y0 = 4 + j * rowH;
    el('text', { x: 0, y: y0 + 12, style: 'font-weight:600;fill:var(--text-primary);font-size:12px' }, svg, BAL[c].label);
    ['src', 'use'].forEach((side, q) => {
      const y = y0 + 18 + q * (bh + gap);
      el('text', { x: lw - 8, y: y + bh / 2 + 4, 'text-anchor': 'end' }, svg, side === 'src' ? 'comes from' : 'goes to');
      const segs = items.filter(x => x.side === side && conv(x.v) >= 5e-4).sort((p, r) => r.v - p.v);
      let x = lw;
      segs.forEach((s, i) => {
        const w = X(s.v), last = i === segs.length - 1;
        const g = el('g', {}, svg);
        const p = el('path', { d: barPath(x, y, Math.max(0.5, w - (last ? 0 : 2)), bh, last ? 'right' : null) }, g);
        p.style.fill = s.color;
        if (w > 70) el('text', { x: x + 5, y: y + bh / 2 + 4, style: 'fill:#fff;font-size:10.5px;pointer-events:none' }, g, s.label.length * 5.6 < w - 8 ? s.label : '');
        hover(g, `<div class="tt-h">${esc(BAL[c].label)} · ${side === 'src' ? 'comes from' : 'goes to'}</div>
          <div>${esc(s.what)}: <b>${fmtU(conv(s.v))}</b></div><div class="muted small">${esc(T[s.k].label)}: ${fmtU(conv(sumP(terms(S.sel, S.ref)[s.k])))} → ${fmtU(conv(sumP(terms(S.sel, S.cas)[s.k])))}</div>`);
        if (!seen.has(s.k + s.label)) seen.set(s.k + s.label, { color: s.color, label: s.label });
        x += w;
      });
      if (segs.length) el('text', { class: 'v', x: x + 6, y: y + bh / 2 + 4, style: 'fill:var(--text-primary);font-variant-numeric:tabular-nums' }, svg, fmt(conv(sum(segs.map(s => s.v)))));
      else el('text', { x: lw, y: y + bh / 2 + 4 }, svg, 'no change');
    });
  });
  legend('lg-budget', [...new Map([...seen.values()].map(v => [v.label, v])).values()]);
}

/* -------------------------------------------------------------- balance table */
function balRows() {
  const ta = terms(S.sel, S.ref), tb = terms(S.sel, S.cas), rows = [];
  for (const c of ['land', 'ow', 'region']) {
    const B = BAL[c];
    rows.push({ zone: `${B.label} balance` });
    const line = (k, role) => {
      const a = sumP(ta[k]), b = sumP(tb[k]);
      if (Math.abs(a) < 1e-9 && Math.abs(b) < 1e-9) return;
      rows.push({ c, k, role, label: B.rename[k] || T[k].short, a, b });
    };
    rows.push({ sub: 'in' }); B.in.forEach(k => line(k, 'in'));
    rows.push({ sub: 'out' }); B.out.forEach(k => line(k, 'out'));
    B.ds.forEach(k => line(k, 'ds'));
  }
  rows.push({ zone: 'Summaries' });
  for (const k of ['buiten', 'beregening', 'sw_land', 'epot', 'tekort']) rows.push({ c: 'sum', k, role: 'sum', label: T[k].short, a: sumP(ta[k]), b: sumP(tb[k]) });
  return rows;
}
function renderBalTable() {
  const rows = balRows();
  $('bal-table').innerHTML = `<table class="bal"><thead><tr><th></th><th>Reference</th><th>Case</th><th class="d">Change</th><th></th></tr></thead><tbody>`
    + rows.map(r => r.zone ? `<tr class="zone"><td colspan="5">${esc(r.zone)}</td></tr>`
      : r.sub ? `<tr class="sub"><td colspan="5">${r.sub === 'in' ? 'in' : 'out'}</td></tr>`
      : `<tr${r.role === 'ds' ? ' class="sum"' : ''} title="${esc(T[r.k].label)}"><td>${swatch(col(T[r.k].c))}${esc(r.label)}</td><td>${fmt(conv(r.a))}</td><td>${fmt(conv(r.b))}</td>
        <td class="d">${fmtD(conv(r.b - r.a))}</td><td class="muted">${pct(r.b - r.a, r.a, r.k)}</td></tr>`).join('')
    + `</tbody></table><div class="muted small">${unit()}, ${esc(periodLabel())}. Storage change = in − out (closes the balance). Region in/out are the fluxes across the region's boundary.</div>`;
}
function balCSV() {
  const rows = balRows().filter(r => r.k);
  downloadCSV(`gevoeligheid_balans_${S.sel}_${S.period}_${caseShort(S.ref)}_vs_${caseShort(S.cas)}.csv`.replace(/[ ·×()/]+/g, '_'),
    ['balance', 'term', 'role', `reference (${caseShort(S.ref)}) ${unit()}`, `case (${caseShort(S.cas)}) ${unit()}`, `change ${unit()}`],
    rows.map(r => [r.c, r.label, r.role, +conv(r.a).toFixed(4), +conv(r.b).toFixed(4), +conv(r.b - r.a).toFixed(4)]));
}
function downloadCSV(name, header, rows) {
  const q = x => typeof x === 'string' && /[",;\n]/.test(x) ? `"${x.replace(/"/g, '""')}"` : x;
  const blob = new Blob([[header, ...rows].map(r => r.map(q).join(',')).join('\n')], { type: 'text/csv' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/* ------------------------------------------------------------- stacked chart */
/**
 * Stacked bars (pos up, neg down) and lines over n categories.
 * cfg: {n, xlab(i) -> string|null, head(i) -> html, pos, neg: [{label,color,values}], lines: [{label,color,values,dash,width}],
 *       band: i -> bool, height, unit}
 */
function stackChart(host, cfg) {
  host.innerHTML = '';
  const W = Math.max(320, host.clientWidth || 600), H = cfg.height || 220, n = cfg.n;
  const m = { l: 52, r: 10, t: 10, b: cfg.xTitle ? 36 : 24 };
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': cfg.aria || '' }, host);
  const iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / n;
  const X = i => m.l + i * bw, XC = i => m.l + (i + 0.5) * bw;
  const pos = cfg.pos || [], neg = cfg.neg || [], lines = cfg.lines || [];
  let lo = 0, hi = 0;
  for (let i = 0; i < n; i++) {
    hi = Math.max(hi, sum(pos.map(q => Math.max(0, q.values[i]))));
    lo = Math.min(lo, -sum(neg.map(q => Math.max(0, q.values[i]))));
  }
  lines.forEach(s => s.values.forEach(x => { if (Number.isFinite(x)) { lo = Math.min(lo, x); hi = Math.max(hi, x); } }));
  const sc = niceScale(lo, hi, 5);
  const Y = x => m.t + ih - (x - sc.min) / (sc.max - sc.min) * ih;
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) {
    el('line', { x1: m.l, x2: W - m.r, y1: Y(t), y2: Y(t) }, g);
    el('text', { x: m.l - 6, y: Y(t) + 3.5, 'text-anchor': 'end' }, tk, axisFmt(t));
  }
  if (cfg.unit) el('text', { x: 4, y: m.t + 4, 'text-anchor': 'start', class: 'tick', style: 'font-size:10px' }, svg, cfg.unit);
  if (cfg.band) for (let i = 0; i < n; i++) if (cfg.band(i)) el('rect', { class: 'cur-band', x: X(i), y: m.t, width: bw, height: ih }, svg);
  const barW = Math.min(cfg.maxBar || 24, Math.max(1, bw - 2)), off = (bw - barW) / 2;
  const stack = (series, dir) => {
    for (let i = 0; i < n; i++) {
      const segs = series.map(s => ({ s, v: Math.max(0, s.values[i]) })).filter(o => o.v > 0);
      let cum = 0;
      segs.forEach((o, j) => {
        let p0 = Y(dir * cum), p1 = Y(dir * (cum + o.v));
        cum += o.v;
        if (j > 0) p0 += dir > 0 ? -1 : 1;
        const h = dir > 0 ? p0 - p1 : p1 - p0;
        if (h <= 0.4) return;
        const last = j === segs.length - 1;
        const bp = el('path', { d: barPath(X(i) + off, dir > 0 ? p1 : p0, barW, h, last ? (dir > 0 ? 'top' : 'bottom') : null) }, svg);
        bp.style.fill = o.s.color;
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
  for (let i = 0; i < n; i++) { const l = cfg.xlab(i, W); if (l) el('text', { x: XC(i) + (cfg.xOff || 0) * bw, y: m.t + ih + 15, 'text-anchor': 'middle' }, xa, l); }
  if (cfg.xTitle) el('text', { x: m.l + iw / 2, y: H - 3, 'text-anchor': 'middle', class: 'tick' }, svg, cfg.xTitle);
  const hl = el('line', { class: 'hover-line', y1: m.t, y2: m.t + ih, visibility: 'hidden' }, svg);
  const ov = el('g', {}, svg);
  for (let i = 0; i < n; i++) {
    const r = el('rect', { x: X(i), y: m.t, width: bw, height: ih, fill: 'transparent' }, ov);
    r.addEventListener('mousemove', ev => {
      hl.setAttribute('x1', XC(i)); hl.setAttribute('x2', XC(i)); hl.setAttribute('visibility', 'visible');
      const row = (s, v, kind = 'sw') => `<tr><td>${swatch(s.color, kind)}</td><td>${esc(s.label)}</td><td class="v">${v}</td></tr>`;
      const nz = s => Math.abs(s.values[i]) >= 5e-4;
      let h = `<div class="tt-h">${cfg.head(i)}</div><table>`;
      const P = pos.filter(nz), N = neg.filter(nz);
      if (P.length) h += `<tr><td colspan="3" class="muted">comes from</td></tr>` + P.map(s => row(s, fmt(s.values[i]))).join('');
      if (N.length) h += `<tr><td colspan="3" class="muted">goes to</td></tr>` + N.map(s => row(s, fmt(s.values[i]))).join('');
      h += lines.map(s => row(s, fmt(s.values[i]), s.dash ? 'ln dash' : 'ln')).join('');
      if (!P.length && !N.length && !lines.length) h += '<tr><td class="muted">no change</td></tr>';
      showTip(h + `</table><div class="muted small">${cfg.unit || ''}</div>`, ev);
    });
    r.addEventListener('mouseleave', () => { hl.setAttribute('visibility', 'hidden'); hideTip(); });
    if (cfg.onClick) { r.style.cursor = 'pointer'; r.addEventListener('click', () => cfg.onClick(i)); }
  }
}

/** split a budget into pos (sources) / neg (uses) series per category, with fixed colours per term. */
function budgetSeries(itemsPerCat) {
  const keys = new Map();
  itemsPerCat.forEach(items => items.forEach(x => keys.set(x.k, x)));
  const pos = [], neg = [];
  for (const [k, x] of keys) {
    const vals = itemsPerCat.map(items => { const it = items.find(y => y.k === k); return it ? it.val : 0; });
    if (vals.some(v => v > 5e-4)) pos.push({ label: x.label, color: x.color, values: vals.map(v => Math.max(0, v)) });
    if (vals.some(v => v < -5e-4)) neg.push({ label: x.label, color: x.color, values: vals.map(v => Math.max(0, -v)) });
  }
  return { pos, neg, legend: [...keys.values()].filter(x => itemsPerCat.some(items => Math.abs(items.find(y => y.k === x.k)?.val ?? 0) > 5e-4)).map(x => ({ label: x.label, color: x.color })) };
}

function renderDekade() {
  const items = budget(S.comp);
  const per = Array.from({ length: ND }, (_, i) => items.map(x => ({ k: x.k, label: x.label, color: x.color, val: conv(x.values[i]) })));
  const { pos, neg, legend: lg } = budgetSeries(per);
  legend('lg-dek', lg);
  const band = S.period === 'year' ? null : inPeriod;
  stackChart($('ch-dek'), {
    n: ND, pos, neg, band, unit: unit(), height: 230, aria: 'Change of the balance per dekade',
    xlab: (i, W) => i % 3 === 1 && (W >= 560 || (i - 1) % 6 === 0) ? MONTHS[(i - 1) / 3] : null,
    head: i => `${dekLabel(i + 1)} <span class="muted">(dekade ${i + 1}) · ${esc(BAL[S.comp].label)}</span>`,
  });
  // cumulative storage, reference vs case
  const ta = terms(S.sel, S.ref), tb = terms(S.sel, S.cas);
  const cum = a => { let t = 0; return a.map(x => (t += conv(x))); };
  const lines = [
    { label: `Land · reference`, color: col('ds_land'), values: cum(ta.ds_land), dash: true },
    { label: `Land · case`, color: col('ds_land'), values: cum(tb.ds_land) },
  ];
  if (keysOf(S.sel).some(k => S.data.byKey[k].area_km2.ow_np > 0)) lines.push(
    { label: `Open water · reference`, color: col('ds_ow'), values: cum(ta.ds_ow), dash: true },
    { label: `Open water · case`, color: col('ds_ow'), values: cum(tb.ds_ow) });
  legend('lg-store', lines.map(l => ({ label: l.label, color: l.color, kind: l.dash ? 'ln dash' : 'ln' })));
  stackChart($('ch-store'), {
    n: ND, lines, unit: unit(), height: 200, band, aria: 'Cumulative storage change',
    xlab: (i, W) => i % 3 === 1 && (W >= 560 || (i - 1) % 6 === 0) ? MONTHS[(i - 1) / 3] : null,
    head: i => `${dekLabel(1)} – ${dekLabel(i + 1)} <span class="muted">(cumulative)</span>`,
  });
}

/* ================================================================== RESPONSE */
function renderResponse() {
  document.querySelectorAll('.sel-title').forEach(e => { e.textContent = regionName(S.sel); });
  const D = S.data, k = S.respTerm, kind = kindOf(k);
  const host = $('ch-resp'); host.innerHTML = '';
  const W = Math.max(420, host.clientWidth || 700), H = 300, m = { l: 56, r: 16, t: 14, b: 38 };
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `Response of ${T[k].label}` }, host);
  const fr = D.fractions, x0 = Math.min(...fr), x1 = Math.max(...fr), ownX = x1 + (x1 - x0) * 0.16;
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const X = f => m.l + ((f === OWN ? ownX : f) - x0) / (ownX + (x1 - x0) * 0.06 - x0) * iw;
  const val = (f, c) => dispTotal(S.sel, { f, c }, k);
  const allV = D.factors.flatMap(c => [...fr, OWN].map(f => val(f, c)));
  const sc = niceScale(Math.min(...allV, kind === 'pct' ? Infinity : 0), Math.max(...allV), 5);
  const Y = v => m.t + ih - (v - sc.min) / (sc.max - sc.min) * ih;
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) { el('line', { x1: m.l, x2: W - m.r, y1: Y(t), y2: Y(t) }, g); el('text', { x: m.l - 6, y: Y(t) + 3.5, 'text-anchor': 'end' }, tk, axisFmt(t)); }
  for (const f of fr) el('text', { x: X(f), y: H - m.b + 15, 'text-anchor': 'middle' }, tk, f === 0.95 ? '' : String(f));
  el('text', { x: X(OWN), y: H - m.b + 15, 'text-anchor': 'middle' }, tk, 'own');
  el('text', { x: m.l + (X(x1) - m.l) / 2, y: H - 4, 'text-anchor': 'middle' }, tk, 'streefpeil_fractie (all + peil types)');
  el('text', { x: 4, y: m.t - 2, class: 'tick', style: 'font-size:10px' }, svg, unit(kind));
  el('line', { class: 'base', x1: (X(x1) + X(OWN)) / 2, x2: (X(x1) + X(OWN)) / 2, y1: m.t, y2: m.t + ih, 'stroke-dasharray': '3 3' }, svg);
  const fcol = c => col(c === 1 ? 'f10' : c < 1.35 ? 'f12' : 'f15');
  const series = D.factors.map(c => ({ c, label: `capillary × ${c.toFixed(1)}`, color: fcol(c) }));
  legend('lg-resp', [...series.map(s => ({ label: s.label, color: s.color, kind: 'ln' })), { label: 'own streefpeil values', color: col('own'), kind: 'dot' }]);
  for (const s of series) {
    const p = el('path', { d: fr.map((f, i) => `${i ? 'L' : 'M'}${X(f)},${Y(val(f, s.c))}`).join(''), fill: 'none', 'stroke-width': 2, 'stroke-linejoin': 'round' }, svg);
    p.style.stroke = s.color;
    for (const f of [...fr, OWN]) {
      const isOwn = f === OWN;
      const dot = el('circle', { cx: X(f), cy: Y(val(f, s.c)), r: 4, 'stroke-width': 2 }, svg);
      dot.style.fill = isOwn ? col('own') : s.color; dot.style.stroke = 'var(--surface-1)';
      if (isOwn) { dot.setAttribute('r', 4.5); dot.style.stroke = s.color; }
    }
  }
  for (const [cs, cls] of [[S.ref, 'ref'], [S.cas, 'case']]) {
    const r = el('circle', { cx: X(cs.f), cy: Y(val(cs.f, cs.c)), r: 9, fill: 'none', 'stroke-width': 2, 'stroke-dasharray': cls === 'ref' ? '3 2' : null }, svg);
    r.style.stroke = `var(--ring-${cls})`;
  }
  // hover per x position
  const xs = [...fr, OWN];
  xs.forEach((f, i) => {
    const xa = i ? (X(xs[i - 1]) + X(f)) / 2 : m.l, xb = i < xs.length - 1 ? (X(f) + X(xs[i + 1])) / 2 : W - m.r;
    const r = el('rect', { x: xa, y: m.t, width: xb - xa, height: ih, fill: 'transparent', style: 'cursor:pointer' }, svg);
    r.addEventListener('mousemove', ev => showTip(`<div class="tt-h">streefpeil_fractie ${f === OWN ? 'own (0.6 / 0.8 / 0.8)' : f}</div><table>`
      + series.map(s => `<tr><td>${swatch(s.color, 'ln')}</td><td>${esc(s.label)}</td><td class="v">${fmtU(val(f, s.c), kind)}</td><td class="muted">${fmtD(val(f, s.c) - dispTotal(S.sel, S.ref, k), kind)}</td></tr>`).join('')
      + `</table><div class="muted small">${esc(T[k].label)} · ${esc(periodLabel())}; grey: change from the reference. Click: make this the case (capillary factor kept).</div>`, ev));
    r.addEventListener('mouseleave', hideTip);
    r.addEventListener('click', () => { S.cas = { f, c: S.cas.c }; syncPickers(); renderAll(); });
  });

  // balance shift per fraction (case's factor) and per factor (case's fraction)
  const cats = [...fr, OWN];
  const comp = S.comp;
  const save = S.cas;
  const perCase = list => list.map(cs => { S.cas = cs; const it = budget(comp).map(x => ({ k: x.k, label: x.label, color: x.color, val: conv(x.side === 'src' ? x.v : -x.v) })); return it; });
  const bf = perCase(cats.map(f => ({ f, c: save.c })));
  const bc = perCase(D.factors.map(c => ({ f: save.f, c })));
  S.cas = save;
  const sf = budgetSeries(bf), scc = budgetSeries(bc);
  legend('lg-shift', [...new Map([...sf.legend, ...scc.legend].map(x => [x.label, x])).values()]);
  stackChart($('ch-shift-f'), {
    n: cats.length, pos: sf.pos, neg: sf.neg, unit: unit(), height: 260, maxBar: 40, xTitle: `streefpeil_fractie (capillary × ${save.c.toFixed(1)})`,
    xlab: i => cats[i] === OWN ? 'own' : String(cats[i]), aria: 'Balance shift per streefpeil_fractie',
    head: i => `streefpeil_fractie ${cats[i] === OWN ? 'own' : cats[i]}, capillary × ${save.c.toFixed(1)} <span class="muted">vs reference ${esc(caseShort(S.ref))}</span>`,
    onClick: i => { S.cas = { f: cats[i], c: save.c }; syncPickers(); renderAll(); },
  });
  stackChart($('ch-shift-c'), {
    n: D.factors.length, pos: scc.pos, neg: scc.neg, unit: unit(), height: 260, maxBar: 40, xTitle: `capillary factor (streefpeil ${save.f === OWN ? 'own' : save.f})`,
    xlab: i => `× ${D.factors[i].toFixed(1)}`, aria: 'Balance shift per capillary factor',
    head: i => `capillary × ${D.factors[i].toFixed(1)}, streefpeil ${save.f === OWN ? 'own' : save.f} <span class="muted">vs reference ${esc(caseShort(S.ref))}</span>`,
    onClick: i => { S.cas = { f: save.f, c: D.factors[i] }; syncPickers(); renderAll(); },
  });
}

/* ================================================================== COMPARE */
const CMP_COLS = ['buiten', 'extern', 'peil', 'beregening', 'eta', 'eta_pct', 'afv_land', 'afv_regio', 'ds_land', 'ds_ow'];
function renderCompare() {
  const k = S.cmpTerm, kind = kindOf(k), regs = S.data.regions;
  const d = r => dispTotal(r.key, S.cas, k) - dispTotal(r.key, S.ref, k);
  const rows = regs.map(r => ({ r, v: d(r) })).sort((a, b) => b.v - a.v);
  const host = $('ch-compare'); host.innerHTML = '';
  const W = Math.max(420, host.clientWidth || 700), rowH = 20, lw = Math.min(260, W * 0.36), m = { t: 4, b: 20, r: 70 };
  const H = m.t + m.b + rowH * rows.length;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, class: 'hbar', role: 'img', 'aria-label': `Change of ${T[k].label} per region` }, host);
  const vals = rows.map(x => x.v), sc = niceScale(Math.min(0, ...vals), Math.max(0, ...vals), 5);
  const X = x => lw + (x - sc.min) / (sc.max - sc.min) * (W - lw - m.r);
  const g = el('g', { class: 'grid' }, svg), tk = el('g', { class: 'tick' }, svg);
  for (const t of sc.ticks) { el('line', { x1: X(t), x2: X(t), y1: m.t, y2: H - m.b }, g); el('text', { x: X(t), y: H - 5, 'text-anchor': 'middle' }, tk, axisFmt(t)); }
  const mx = Math.max(...vals.map(Math.abs)) || 1;
  rows.forEach(({ r, v }, j) => {
    const y = m.t + j * rowH, gr = el('g', { class: 'row', style: 'cursor:pointer' }, svg);
    el('rect', { class: 'hit', x: 0, y, width: W, height: rowH, fill: 'transparent' }, gr);
    const lab = el('text', { x: lw - 8, y: y + rowH / 2 + 4, 'text-anchor': 'end' }, gr, `${r.nummer ?? ''} ${r.naam}`.trim());
    if (r.key === S.sel) { lab.style.fill = 'var(--text-primary)'; lab.style.fontWeight = 600; }
    const x0 = X(0), x1 = X(v), w = Math.abs(x1 - x0);
    if (w > 0.4) { const p = el('path', { d: barPath(Math.min(x0, x1), y + 4, w, rowH - 8, v >= 0 ? 'right' : 'left') }, gr); p.style.fill = divColor(v >= 0 ? mx : -mx, mx); }
    el('text', { class: 'v', x: Math.max(x0, x1) + 6, y: y + rowH / 2 + 4, style: 'font-size:11px' }, gr, fmtD(v, kind));
    hover(gr, `<div class="tt-h">${esc(regionName(r.key))}</div><table><tr><td>Reference</td><td class="v">${fmtU(dispTotal(r.key, S.ref, k), kind)}</td></tr>
      <tr><td>Case</td><td class="v">${fmtU(dispTotal(r.key, S.cas, k), kind)}</td></tr><tr><td>Change</td><td class="v">${fmtDU(v, kind)}</td></tr></table>`);
    gr.addEventListener('click', () => { S.sel = r.key; setTab('change'); });
  });
  el('line', { class: 'base', x1: X(0), x2: X(0), y1: m.t, y2: H - m.b }, svg);

  const tab = regs.map(r => [r, ...CMP_COLS.map(c => dispTotal(r.key, S.cas, c) - dispTotal(r.key, S.ref, c))]);
  $('cmp-table').innerHTML = `<table class="dt"><thead><tr><th class="l">Region</th>${CMP_COLS.map(c => `<th title="${esc(T[c].label)}">Δ ${esc(T[c].short)}${kindOf(c) === 'pct' ? ' (pp)' : ''}</th>`).join('')}</tr></thead><tbody>`
    + tab.map(([r, ...v]) => `<tr data-k="${esc(r.key)}" class="${r.key === S.sel ? 'sel' : ''}"><td class="l">${esc(regionName(r.key))}</td>${v.map((x, i) => `<td>${fmtD(x, kindOf(CMP_COLS[i]))}</td>`).join('')}</tr>`).join('')
    + '</tbody></table>';
  $('cmp-table').querySelectorAll('tr[data-k]').forEach(tr => tr.onclick = () => { S.sel = tr.dataset.k; setTab('change'); });
  S.cmpCSV = () => downloadCSV(`gevoeligheid_regios_${S.period}_${caseShort(S.ref)}_vs_${caseShort(S.cas)}.csv`.replace(/[ ·×()/]+/g, '_'),
    ['region', ...CMP_COLS.map(c => `delta ${c} (${kindOf(c) === 'pct' ? 'pp' : unit()})`)], tab.map(([r, ...v]) => [r.key, ...v.map(x => +x.toFixed(4))]));
}

/* ================================================================== CHECKS */
function renderChecks() {
  const D = S.data;
  const C = D.checks.slice().sort((a, b) => (a.ok - b.ok) || (sev(a) - sev(b)));
  const nOk = C.filter(c => c.ok).length;
  $('checks-table').innerHTML = `<p class="small">${nOk} of ${C.length} checks pass${C.some(c => !c.ok && c.severity === 'info') ? ' (ⓘ: a finding, not an error)' : ''}.</p>
    <table class="dt"><thead><tr><th>Result</th><th class="l">Region</th><th class="l">Check</th><th class="l">Detail</th></tr></thead><tbody>`
    + C.map(c => `<tr class="${c.ok || c.severity === 'info' ? '' : 'fail'}"><td class="${c.ok ? 'ok' : 'bad'}"><span class="stat"><span class="ico">${c.ok ? '✓' : c.severity === 'error' ? '✗' : c.severity === 'info' ? 'ⓘ' : '⚠'}</span>${c.ok ? 'ok' : c.severity}</span></td>
      <td class="l">${esc(c.regio)}</td><td class="l">${esc(c.name)}</td><td class="l">${esc(c.detail)}</td></tr>`).join('') + '</tbody></table>';
  const r = D.byKey[S.sel] || D.regions[0], mt = r.meta;
  $('method').innerHTML = `
    <p>Source: <code>data/4-output/${esc(D.folder)}</code>, one workbook per region (${esc(r.file)} for ${esc(r.key)})${D.overview ? ` and the summary <code>${esc(D.overview)}</code>` : ''}.
    Each workbook holds 24 grid cases (streefpeil_fractie ${D.fractions.join(', ')} for all '+ peil' management types × factor ${D.factors.join(' / ')} on max_capillaire_opstijging) and
    3 cases with the region's own streefpeil_fractie values (${Object.entries(r.own).map(([k, v]) => `${esc(k)} ${v}`).join(', ')}) × the same factors.
    Settings: beregening_regel = ${esc(mt.beregening_regel)}, Staring coupling (cap_koppeling_zone2) = ${esc(mt.cap_koppeling_zone2)}, ow_verdampingsfactor ${esc(mt.ow_verdampingsfactor)},
    ow_diepte_niet_peil_mm ${esc(mt.ow_diepte_niet_peil_mm)}, start fill open water without level management ${esc(mt.ow_s0_niet_peil_fractie)}; meteo, kwel and wegzijging from the region's own column.</p>
    <p>The workbooks give the land and open water fluxes per case and dekade. The app adds the land's kwel and wegzijging and closes three balances:</p>
    <ul>
      <li><b>Land</b>: P + kwel + sprinkling (opp + GW) + level supply (peil) + doorspoeling = ETa + discharge land + |wegzijging| + storage change.</li>
      <li><b>Open water</b>: P + kwel + inflow from land + extern = E + |wegzijging| + intake of the land (opp + peil + doorspoeling) + discharge region + storage change.</li>
      <li><b>Region</b>: the sum; the exchange between land and open water cancels. Water from outside: extern and sprinkling from groundwater (and doorspoeling, 0 here).</li>
    </ul>
    <p>Kwel and wegzijging are the region's input series (mm per dekade, the same for land and open water, and in every case), times the area: kwel per dekade from the open water
    kwel ÷ open water area; wegzijging from the open water where all open water is under level management, otherwise from the region app's input series
    (the bucket without level management stops losing water when empty). Both equal the totals in the workbooks (Parameters H). For ${esc(r.key)}: kwel from ${esc(r.seepage_source.kwel)};
    wegzijging from ${esc(r.seepage_source.wegzijging)}.</p>
    <p>The storage change is what closes each balance. For the land it is the change of root zone + zone 2 (the model's own land balance closes, sheet Controle);
    zone 2 starts full without a spin-up, so the land loses storage over the first year in every case (Deelregio17 reference: −14.3 Mm³, as in the accompanying note).
    That affects absolute numbers more than the differences between cases. Assumed: the land's wegzijging is the full input series (not limited by the model).</p>
    <p>The open water's outflow to the land is the land's intake, not the column 'onttrekking voor land': when the bucket without level management is empty, part of the intake is supplied
    through 'extern' without being booked as withdrawal. With the intake the open water storage change is that bucket's (between empty and ${esc(mt.ow_diepte_niet_peil_mm)} mm full).</p>
    <p>Caveats (from the workbooks): streefpeil_fractie is a fill fraction of zone 2, not a water level; max_capillaire_opstijging (5–10 mm per dekade) and the open water parameters are
    assumptions; with the Staring coupling off, level management has no effect on ETa. These are exploratory model results, not validated predictions.</p>`;
}
const sev = c => ({ error: 0, warning: 1, info: 2 })[c.severity] ?? 3;

/* ================================================================== MAP & LIST */
function renderMap() {
  const host = $('map'), M = S.data.map, k = S.metric, kind = kindOf(k);
  host.innerHTML = '';
  const d = key => dispTotal(key, S.cas, k) - dispTotal(key, S.ref, k);
  const vals = new Map(S.data.regions.map(r => [r.key, d(r.key)]));
  const m = Math.max(...[...vals.values()].map(Math.abs)) || 1;
  if (M) {
    const svg = el('svg', { viewBox: `0 0 ${M.width} ${M.height}`, role: 'img', 'aria-label': `Map coloured by the change of ${T[k].label}` }, host);
    const fs = M.width / 26;
    for (const g of M.regions) {
      const r = S.data.regions.find(q => q.nummer === g.nummer);
      const v = r ? vals.get(r.key) : undefined;
      const p = el('path', { d: g.path, class: 'reg', 'fill-rule': 'evenodd' }, svg);
      p.style.fill = v === undefined ? 'var(--map-none)' : divColor(v, m);
      hover(p, () => `<div class="tt-h">${esc(g.nummer)} · ${esc(g.naam)}</div>${r ? `<div>Δ ${esc(T[k].short)}: <b>${fmtDU(v, kind)}</b></div>
        <div class="muted small">${esc(caseShort(S.cas))} vs ${esc(caseShort(S.ref))} · ${esc(periodLabel())}</div>` : '<div class="muted">No workbook</div>'}`);
      if (r) p.addEventListener('click', () => selectRegion(S.sel === r.key ? ALL : r.key));
    }
    const sel = M.regions.find(g => S.data.byKey[S.sel]?.nummer === g.nummer);
    if (sel) el('path', { d: sel.path, class: 'reg sel', fill: 'none', 'pointer-events': 'none' }, svg);
    for (const g of M.regions) el('text', { x: g.label[0], y: g.label[1], 'text-anchor': 'middle', 'dominant-baseline': 'middle', style: `font-size:${fs}px;stroke-width:${fs / 4}px` }, svg, g.nummer);
    $('map-note').textContent = `Δ ${T[k].short} (case − reference), ${periodLabel()}, ${unit(kind) === '%' ? 'percentage points' : unit(kind)}${S.unit === 'mm' && kind !== 'pct' ? ' over each region\'s area' : ''}. Click a region; again for all.`;
  } else $('map-note').textContent = 'No map: export the regional app first (regiobalans.json holds the map).';
  $('map-legend').innerHTML = `<div class="bar" style="background:linear-gradient(90deg,${[...DIV_NEG()].reverse().join(',')},${DIV_POS().slice(1).join(',')})"></div>
    <div class="ends"><span>${fmtD(-m, kind)}</span><span>0</span><span>${fmtD(m, kind)}</span></div>`;
  const all = dispTotal(ALL, S.cas, k) - dispTotal(ALL, S.ref, k);
  $('region-list').innerHTML = `<li class="agg${S.sel === ALL ? ' sel' : ''}" data-k="${ALL}"><span></span><span>All deelregio's</span><span class="a">${fmtD(all, kind)}</span></li>`
    + S.data.regions.map(r => `<li class="${S.sel === r.key ? 'sel' : ''}" data-k="${esc(r.key)}" title="${esc(r.key)}${r.nummer ? '' : ' (lies inside a deelregio; not on the map and not in All)'}">
      <span class="n">${r.nummer ?? '·'}</span><span>${esc(r.naam)}</span><span class="a">${fmtD(vals.get(r.key), kind)}</span></li>`).join('');
  $('region-list').querySelectorAll('li').forEach(li => li.onclick = () => selectRegion(li.dataset.k));
}
function selectRegion(k) { S.sel = k; renderAll(); }

/* ================================================================== plumbing */
function syncPickers() {
  $('ref-f').value = String(S.ref.f); $('ref-c').value = String(S.ref.c);
  $('cas-f').value = String(S.cas.f); $('cas-c').value = String(S.cas.c);
  $('metric').value = S.metric; $('resp-term').value = S.respTerm; $('cmp-term').value = S.cmpTerm;
  document.querySelectorAll('#comp-seg button, #comp-seg2 button').forEach(b => { b.classList.toggle('on', b.dataset.comp === S.comp); b.setAttribute('aria-checked', b.dataset.comp === S.comp); });
}
function safe(what, f) { try { f(); } catch (e) { console.error(what, e); } }
function renderAll() {
  if (!S.data) return;
  document.querySelectorAll('.unit-lbl').forEach(e => { e.textContent = S.unit === 'mm' ? 'mm over the region (land + open water)' : 'Mm³'; });
  document.querySelectorAll('.prd-lbl').forEach(e => { e.textContent = periodLabel(); });
  safe('map', renderMap);
  if (S.tab === 'change') safe('change', renderChange);
  if (S.tab === 'response') safe('response', renderResponse);
  if (S.tab === 'compare') safe('compare', renderCompare);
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
  seg('period-seg', 'period', p => { S.period = p; renderAll(); });
  seg('unit-seg', 'unit', u => { S.unit = u; renderAll(); });
  const comp = c => { S.comp = c; syncPickers(); renderAll(); };
  seg('comp-seg', 'comp', comp); seg('comp-seg2', 'comp', comp);
  const pick = (which, part) => e => { const v = e.target.value; S[which] = { ...S[which], [part]: part === 'f' ? (v === OWN ? OWN : +v) : +v }; renderAll(); };
  $('ref-f').onchange = pick('ref', 'f'); $('ref-c').onchange = pick('ref', 'c');
  $('cas-f').onchange = pick('cas', 'f'); $('cas-c').onchange = pick('cas', 'c');
  $('swap').onclick = () => { [S.ref, S.cas] = [S.cas, S.ref]; syncPickers(); renderAll(); };
  $('metric').onchange = e => { S.metric = e.target.value; renderAll(); };
  $('resp-term').onchange = e => { S.respTerm = e.target.value; renderAll(); };
  $('cmp-term').onchange = e => { S.cmpTerm = e.target.value; renderAll(); };
  $('csv-bal').onclick = balCSV;
  $('csv-cmp').onclick = () => S.cmpCSV?.();
  let rt;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderAll, 150); });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderAll);
}

init();
