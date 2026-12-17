(() => {
  "use strict";
  const data = window.SENSITIVITY_DATA;
  const $ = id => document.getElementById(id);
  const metrics = {
    buiten: ["Total from outside the region", "million m³"],
    extern: ["External open-water intake / shortage", "million m³"],
    peil: ["Level-management supply to land", "million m³"],
    beregening: ["Irrigation · surface + groundwater", "million m³"],
    beregening_opp: ["Irrigation · surface water", "million m³"],
    beregening_gw: ["Irrigation · groundwater", "million m³"],
    eta: ["Actual evapotranspiration · land", "million m³"],
    epot: ["Potential crop evapotranspiration · land", "million m³"],
    eta_pct: ["Actual / potential ET · land", "%"],
    tekort: ["Residual soil-water shortage · land", "million m³"],
    ow_verdamping: ["Open-water evaporation", "million m³"],
    verdamping_totaal: ["Actual evaporation · land + open water", "million m³"],
    afvoer_land: ["Discharge from land", "million m³"],
    afvoer_regio: ["Discharge from region", "million m³"],
    doorspoeling: ["Flushing", "million m³"]
  };
  const fmt = value => value == null ? "–" : new Intl.NumberFormat("en-GB", {maximumFractionDigits: 2}).format(value);
  const signed = value => value == null ? "–" : `${value > 0 ? "+" : ""}${fmt(value)}`;
  const cases = data.cases;
  const byId = Object.fromEntries(cases.map(c => [c.id, c]));
  const grid = cases.filter(c => c.fraction !== null);
  const refs = cases.filter(c => c.fraction === null);
  const fractions = [...new Set(grid.map(c => c.fraction))].sort((a, b) => a - b);
  const factors = [...new Set(grid.map(c => c.factor))].sort((a, b) => a - b);
  const colours = ["#087e83", "#d3792c", "#7056aa", "#bd4261", "#416ca9"];
  const getCase = () => byId[$("case").value];
  const option = (select, value, label) => {
    const o = document.createElement("option");
    o.value = value;
    o.textContent = label;
    select.appendChild(o);
  };
  const label = c => c.fraction === null
    ? `${c.id} · management targets · factor ${fmt(c.factor)}`
    : `${c.id} · target ${fmt(c.fraction)} · factor ${fmt(c.factor)}`;

  Object.entries(metrics).forEach(([key, info]) => option($("metric"), key, info[0]));
  $("metric").value = "buiten";
  [...refs, ...grid].forEach(c => option($("case"), c.id, label(c)));
  $("case").value = "R1";
  $("source").textContent = `${data.source} · generated ${data.created} · ${cases.length} cases · summer: dekade ${data.summer[0]}–${data.summer[1]}`;

  function chart(element, lines, opts) {
    const w = 780, h = 275, left = 64, right = 18, top = 14, bottom = 45;
    const width = w - left - right, height = h - top - bottom;
    const values = lines.flatMap(line => line.points.map(p => p[1]).filter(Number.isFinite));
    if (!values.length) {
      element.textContent = "No values available for this quantity.";
      return;
    }
    let ymin = Math.min(0, ...values), ymax = Math.max(0, ...values);
    if (ymin === ymax) ymax = ymin + 1;
    const pad = (ymax - ymin) * 0.06;
    ymax += pad;
    if (ymin < 0) ymin -= pad;
    const x = v => left + (v - opts.xmin) / (opts.xmax - opts.xmin) * width;
    const y = v => top + (ymax - v) / (ymax - ymin) * height;
    const escape = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);
    let svg = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${escape(opts.aria)}">`;
    if (opts.summer) {
      const a = Math.max(opts.xmin, opts.summer[0] - 0.5);
      const b = Math.min(opts.xmax, opts.summer[1] + 0.5);
      svg += `<rect x="${x(a)}" y="${top}" width="${x(b) - x(a)}" height="${height}" fill="#f3f5e6"/>`;
    }
    for (let i = 0; i <= 4; i++) {
      const value = ymin + (ymax - ymin) * i / 4;
      svg += `<line x1="${left}" x2="${w - right}" y1="${y(value)}" y2="${y(value)}" stroke="#e1e9e9"/><text x="${left - 8}" y="${y(value) + 4}" text-anchor="end">${escape(fmt(value))}</text>`;
    }
    for (const tick of opts.ticks) {
      svg += `<text x="${x(tick)}" y="${h - 23}" text-anchor="middle">${escape(fmt(tick))}</text>`;
    }
    svg += `<text x="${left + width / 2}" y="${h - 4}" text-anchor="middle">${escape(opts.xlabel)}</text>`;
    for (const line of lines) {
      let path = "", connected = false;
      for (const [px, py] of line.points) {
        if (!Number.isFinite(py)) { connected = false; continue; }
        path += `${connected ? " L" : " M"} ${x(px)} ${y(py)}`;
        connected = true;
      }
      svg += `<path d="${path}" fill="none" stroke="${line.color}" stroke-width="2.5"${line.dash ? ' stroke-dasharray="6 4"' : ""}/>`;
      if (opts.markers) {
        for (const [px, py] of line.points) {
          if (Number.isFinite(py)) svg += `<circle cx="${x(px)}" cy="${y(py)}" r="4" fill="${line.color}"><title>${escape(line.name)} · ${escape(fmt(px))}: ${escape(fmt(py))}</title></circle>`;
        }
      }
    }
    element.innerHTML = `${svg}</svg>`;
  }

  function perDekade(row, key) {
    if (key === "buiten") return (row.extern + row.beregening_gw + row.doorspoeling) / 1e6;
    if (key === "beregening") return (row.beregening_opp + row.beregening_gw) / 1e6;
    if (key === "verdamping_totaal") return (row.eta + row.ow_verdamping) / 1e6;
    if (key === "eta_pct") return row.epot ? 100 * row.eta / row.epot : null;
    return row[key] / 1e6;
  }

  function render() {
    const period = $("period").value, key = $("metric").value, selected = getCase(), baseline = byId.R1;
    const val = c => c[period][key];
    const unit = metrics[key][1];
    $("context").textContent = `${label(selected)} · ${period === "year" ? "whole year" : `summer, dekade ${data.summer.join("–")}`} · differences compared with R1`;
    $("highlights").innerHTML = ["buiten", "peil", "beregening", "eta"].map(k => {
      const change = selected[period][k] - baseline[period][k];
      return `<article class="card highlight"><span>${metrics[k][0]}</span><strong>${fmt(selected[period][k])}</strong><small>million m³ · ${signed(change)} vs R1</small></article>`;
    }).join("");

    $("matrix-unit").textContent = unit;
    const vals = grid.map(val).filter(Number.isFinite), min = Math.min(...vals), max = Math.max(...vals);
    let table = `<table class="matrix"><thead><tr><th scope="col">Factor / target</th>${fractions.map(f => `<th scope="col">${fmt(f)}</th>`).join("")}</tr></thead><tbody>`;
    for (const factor of factors) {
      table += `<tr><th scope="row">${fmt(factor)}×</th>`;
      for (const fraction of fractions) {
        const c = grid.find(item => item.factor === factor && item.fraction === fraction);
        const v = val(c), intensity = max === min ? 0 : (v - min) / (max - min);
        table += `<td><button class="cell ${selected.id === c.id ? "active" : ""}" data-case="${c.id}" style="--intensity:${0.08 + intensity * 0.7}" title="${label(c)}">${fmt(v)}</button></td>`;
      }
      table += "</tr>";
    }
    $("matrix").innerHTML = `${table}</tbody></table>`;
    $("references").innerHTML = refs.map(c =>
      `<button class="reference ${selected.id === c.id ? "active" : ""}" data-case="${c.id}"><span><strong>${c.id}</strong> · factor ${fmt(c.factor)}×</span><strong>${fmt(val(c))} <small>${unit}</small></strong></button>`
    ).join("");

    $("response-title").textContent = metrics[key][0];
    $("response-unit").textContent = unit;
    $("response-legend").innerHTML = factors.map((factor, i) =>
      `<span><i class="swatch" style="background:${colours[i % colours.length]}"></i>Capillary factor ${fmt(factor)}×</span>`
    ).join("");
    chart($("response-chart"), factors.map((factor, i) => ({
      name: `Factor ${fmt(factor)}×`, color: colours[i % colours.length],
      points: grid.filter(c => c.factor === factor).sort((a, b) => a.fraction - b.fraction).map(c => [c.fraction, val(c)])
    })), {xmin: fractions[0], xmax: fractions[fractions.length - 1], ticks: fractions, xlabel: "Common level target fraction",
      markers: true, aria: `${metrics[key][0]} by level target and capillary factor`});

    $("time-title").textContent = metrics[key][0];
    $("time-unit").textContent = key === "eta_pct" ? "% per dekade" : "million m³ / dekade";
    chart($("time-chart"), [
      {name: "R1", color: "#b57b45", dash: true, points: baseline.series.map(r => [r.dekade, perDekade(r, key)])},
      {name: selected.id, color: "#087e83", points: selected.series.map(r => [r.dekade, perDekade(r, key)])}
    ], {xmin: 1, xmax: 36, ticks: [1, 6, 12, 18, 24, 30, 36], xlabel: "Dekade", summer: data.summer,
      aria: `${metrics[key][0]} per dekade for ${selected.id} and R1`});
    $("time-note").textContent = key === "eta_pct"
      ? "The period ratio is total actual ET divided by total potential ET, not the mean of dekade ratios."
      : "Dekade values are converted from m³ to million m³.";

    $("detail").innerHTML = `<table><thead><tr><th scope="col">Indicator</th><th scope="col">${selected.id}</th><th scope="col">R1</th><th scope="col">Difference</th><th scope="col">Unit</th></tr></thead><tbody>` +
      Object.entries(metrics).map(([k, info]) => {
        const a = selected[period][k], b = baseline[period][k], delta = a == null || b == null ? null : a - b;
        return `<tr><th scope="row">${info[0]}</th><td>${fmt(a)}</td><td>${fmt(b)}</td><td>${signed(delta)}</td><td>${k === "eta_pct" ? "% (difference: pp)" : info[1]}</td></tr>`;
      }).join("") + "</tbody></table>";
    const check = selected.checks;
    const residual = typeof check.residual_m3 === "number" && check.residual_m3 !== 0 && Math.abs(check.residual_m3) < 0.01
      ? check.residual_m3.toExponential(2) : fmt(check.residual_m3);
    $("checks").textContent = `Source workbook checks for ${selected.id}: land balance ${check.land}; open-water balance ${check.open_water}; maximum open-water residual ${residual} m³. These are source checks, not independent validation.`;
  }

  document.addEventListener("click", event => {
    const button = event.target.closest("[data-case]");
    if (button) { $("case").value = button.dataset.case; render(); }
  });
  ["case", "period", "metric"].forEach(id => $(id).addEventListener("change", render));
  $("download").addEventListener("click", () => {
    const period = $("period").value;
    const csvValue = value => `"${String(value ?? "").replace(/"/g, '""')}"`;
    const rows = [
      ["case", "group", "level_fraction", "capillary_factor", "period", ...Object.keys(metrics)],
      ...cases.map(c => [c.id, c.group, c.fraction, c.factor, period, ...Object.keys(metrics).map(k => c[period][k])])
    ];
    const blob = new Blob([rows.map(row => row.map(csvValue).join(",")).join("\r\n")], {type: "text/csv;charset=utf-8"});
    const url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = `gevoeligheid_deelregio17_${period}.csv`; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  render();
})();
