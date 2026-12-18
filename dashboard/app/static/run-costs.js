"use strict";

const stages = ["training", "inference", "decoding"];
const money = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});

function dollars(value) {
  if (value === "reused") return "Reused";
  if (value === "n/a") return "N/A";
  return Number.isFinite(value) ? money.format(value) : "—";
}

function knownSum(values) {
  const known = values.filter(Number.isFinite);
  return known.length ? known.reduce((a, b) => a + b, 0) : null;
}

function amounts(row, basis) {
  const costs = basis === "alternate" ? {...row.estimated, ...row.alternate} : {...row[basis]};
  const compute = knownSum(stages.map(key => costs[key]));
  const partial = stages.some(key => costs[key] == null) || costs.other === null;
  return {...costs, compute, total: knownSum([compute, costs.other]), partial};
}

function summarize(rows, basis) {
  const prices = rows.map(row => amounts(row, basis));
  const totals = {partial: prices.some(p => p.partial)};
  for (const key of [...stages, "compute", "other", "total"]) {
    totals[key] = knownSum(prices.map(price => price[key]));
  }
  return totals;
}

function formatLoss(value) {
  if (!Number.isFinite(value)) return "—";
  const mag = Math.abs(value);
  if (mag === 0) return "0";
  if (mag >= 100) return value.toFixed(1);
  if (mag >= 1) return value.toFixed(3);
  if (mag >= 0.01) return value.toFixed(4);
  return value.toExponential(2);
}

function curveSummary(curve, range = "full") {
  if (!curve || !Array.isArray(curve.points) || !curve.points.length) return null;
  const full = curve.points;
  let points = full;
  if (range === "tail" && full.length > 2) {
    const cutoff = full[0][0] + (full[full.length - 1][0] - full[0][0]) / 2;
    const tail = full.filter(p => p[0] >= cutoff);
    points = tail.length >= 2 ? tail : full.slice(-2);
  }
  const [latestStep, latestVal] = full[full.length - 1];
  let minVal = Infinity, maxVal = -Infinity;
  for (const [, val] of points) {
    if (val < minVal) minVal = val;
    if (val > maxVal) maxVal = val;
  }
  let deltaSteps = null, deltaVal = null, deltaPct = null;
  if (full.length >= 2) {
    const span = latestStep - full[0][0];
    const target = latestStep - (span >= 1000 ? 1000 : span / 2);
    let ref = full[0];
    let bestDist = Math.abs(ref[0] - target);
    for (let i = 1; i < full.length - 1; i++) {
      const dist = Math.abs(full[i][0] - target);
      if (dist < bestDist) {
        bestDist = dist;
        ref = full[i];
      }
    }
    deltaSteps = latestStep - ref[0];
    deltaVal = latestVal - ref[1];
    deltaPct = ref[1] !== 0 ? (deltaVal / Math.abs(ref[1])) * 100 : null;
  }
  return {
    points, latestStep, latestVal, minVal, maxVal,
    canLog: minVal > 0, deltaSteps, deltaVal, deltaPct, fullCount: full.length,
  };
}

function curveGeometry(points, width, height, pad, scale = "linear") {
  const p = pad || {top: 8, right: 10, bottom: 20, left: 48};
  const innerWidth = Math.max(1, width - p.left - p.right);
  const innerHeight = Math.max(1, height - p.top - p.bottom);
  const xMin = points[0][0], xMax = points[points.length - 1][0];
  let yMin = Infinity, yMax = -Infinity;
  for (const [, v] of points) {
    if (v < yMin) yMin = v;
    if (v > yMax) yMax = v;
  }
  const effectiveScale = scale === "log" && yMin > 0 ? "log" : "linear";
  const mapY = v => effectiveScale === "log" ? Math.log10(v) : v;
  const lo = mapY(yMin), hi = mapY(yMax);
  const coords = points.map(([step, val]) => {
    const x = xMax === xMin ? p.left + innerWidth / 2 : p.left + ((step - xMin) / (xMax - xMin)) * innerWidth;
    const y = hi === lo ? p.top + innerHeight / 2 : p.top + (1 - (mapY(val) - lo) / (hi - lo)) * innerHeight;
    return [Number(x.toFixed(1)), Number(y.toFixed(1))];
  });
  const d = coords.map(([x, y], i) => (i === 0 ? "M " : " L ") + x + " " + y).join("");
  return {d, coords, xMin, xMax, yMin, yMax, scale: effectiveScale, innerWidth, innerHeight};
}

if (typeof module !== "undefined") {
  module.exports = {amounts, summarize, dollars, formatLoss, curveSummary, curveGeometry};
} else start();

function start() {
  const byId = id => document.getElementById(id);
  const closed = new Set();
  const expanded = new Set();
  const curvePrefs = new Map();
  let data, loading = false;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const fmt = new Intl.DateTimeFormat("en-US", {dateStyle: "medium", timeStyle: "short"});
  const when = stamp => stamp ? fmt.format(new Date(stamp)) : "Unknown";
  const node = (tag, cls, text) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  };
  const svgEl = (tag, attrs, text) => {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, String(v));
    if (text != null) el.textContent = text;
    return el;
  };
  const deltaText = sum => {
    if (sum.deltaVal == null || !sum.deltaSteps) return "";
    const sign = sum.deltaVal > 0 ? "+" : sum.deltaVal < 0 ? "−" : "";
    const absVal = formatLoss(Math.abs(sum.deltaVal));
    const pctSign = sum.deltaPct > 0 ? "+" : sum.deltaPct < 0 ? "−" : "";
    const pct = sum.deltaPct == null ? "" : " (" + pctSign + Math.abs(sum.deltaPct).toFixed(1) + "%)";
    return " · Δ last " + sum.deltaSteps.toLocaleString() + " steps: " + sign + absVal + pct;
  };
  const duration = seconds => {
    if (seconds == null) return "—";
    const minutes = Math.ceil(seconds / 60);
    return minutes >= 60 ? Math.floor(minutes / 60) + "h " + minutes % 60 + "m" : minutes + "m";
  };

  function sparkline(curve) {
    const sum = curveSummary(curve, "full");
    if (!sum || sum.points.length < 2) return null;
    const geom = curveGeometry(sum.points, 115, 22, {top: 3, right: 4, bottom: 3, left: 2}, "linear");
    const svg = svgEl("svg", {class: "sparkline", viewBox: "0 0 115 22", role: "img",
      "aria-label": "Training loss " + formatLoss(sum.latestVal)});
    svg.append(
      svgEl("title", {}, "Latest " + formatLoss(sum.latestVal) + " (step " + sum.latestStep.toLocaleString() + ")" + deltaText(sum)),
      svgEl("path", {d: geom.d, fill: "none", stroke: "#257d64", "stroke-width": 1.6, "stroke-linejoin": "round"}),
      svgEl("circle", {cx: geom.coords[geom.coords.length - 1][0], cy: geom.coords[geom.coords.length - 1][1], r: 2.3, fill: "#164d3d"})
    );
    return svg;
  }

  function curvePanel(curve, key) {
    const box = node("div", "curve-box");
    const renderCurve = () => {
      const pref = curvePrefs.get(key) || {range: "full", scale: "linear"};
      const sum = curveSummary(curve, pref.range);
      if (!sum) return;
      const scale = pref.scale === "log" && sum.canLog ? "log" : "linear";
      const W = 340, H = 132, pad = {top: 10, right: 10, bottom: 22, left: 48};
      const geom = curveGeometry(sum.points, W, H, pad, scale);
      const top = node("div", "curve-head");
      top.append(node("small", "curve-stats",
        "Latest " + formatLoss(sum.latestVal) + " (step " + sum.latestStep.toLocaleString() + ")" + deltaText(sum)));
      const controls = node("div", "curve-controls");
      const addToggle = (label, active, disabled, onClick) => {
        const btn = node("button", "curve-btn" + (active ? " on" : ""), label);
        btn.type = "button";
        btn.setAttribute("aria-pressed", String(active));
        btn.disabled = disabled;
        btn.onclick = () => { onClick(); renderCurve(); };
        controls.append(btn);
      };
      addToggle("Full", pref.range === "full", false, () => curvePrefs.set(key, {...pref, range: "full"}));
      addToggle("Last 50%", pref.range === "tail", sum.fullCount < 3, () => curvePrefs.set(key, {...pref, range: "tail"}));
      addToggle("Linear", scale === "linear", false, () => curvePrefs.set(key, {...pref, scale: "linear"}));
      addToggle("Log Y", scale === "log", !sum.canLog, () => curvePrefs.set(key, {...pref, scale: "log"}));
      top.append(controls);

      const svg = svgEl("svg", {class: "loss-chart", viewBox: "0 0 " + W + " " + H, role: "img",
        "aria-label": curve.metric + " training loss curve"});
      svg.append(svgEl("title", {}, curve.metric + ": " + sum.points.length + " unsmoothed points, step " +
        geom.xMin.toLocaleString() + " to " + geom.xMax.toLocaleString() + ", latest " + formatLoss(sum.latestVal)));
      const yMid = scale === "log" ? Math.sqrt(geom.yMin * geom.yMax) : (geom.yMin + geom.yMax) / 2;
      const ticks = geom.yMin === geom.yMax
        ? [[pad.top + geom.innerHeight / 2, geom.yMin]]
        : [[pad.top, geom.yMax], [pad.top + geom.innerHeight / 2, yMid], [H - pad.bottom, geom.yMin]];
      for (const [y, val] of ticks) {
        svg.append(
          svgEl("line", {x1: pad.left, y1: y.toFixed(1), x2: W - pad.right, y2: y.toFixed(1), class: "grid"}),
          svgEl("text", {x: pad.left - 5, y: (y + 3).toFixed(1), class: "axis-y"}, formatLoss(val))
        );
      }
      if (geom.xMin === geom.xMax) {
        svg.append(svgEl("text", {x: pad.left + geom.innerWidth / 2, y: H - 5, class: "axis-x mid"},
          "step " + geom.xMax.toLocaleString()));
      } else {
        svg.append(
          svgEl("text", {x: pad.left, y: H - 5, class: "axis-x start"}, geom.xMin.toLocaleString()),
          svgEl("text", {x: W - pad.right, y: H - 5, class: "axis-x end"}, "step " + geom.xMax.toLocaleString())
        );
      }
      if (geom.coords.length >= 2) {
        svg.append(svgEl("path", {d: geom.d, class: "curve-line"}));
      }
      if (geom.coords.length <= 60) {
        for (const [x, y] of geom.coords.slice(0, -1)) {
          svg.append(svgEl("circle", {cx: x, cy: y, r: 1.8, class: "curve-dot"}));
        }
      }
      const [lx, ly] = geom.coords[geom.coords.length - 1];
      svg.append(svgEl("circle", {cx: lx, cy: ly, r: 3.1, class: "curve-end"}));

      const kindLabel = curve.kind === "epoch_mean" ? "epoch mean" : "batch step";
      const caption = node("small", "curve-caption",
        curve.metric + " · " + kindLabel + " (unsmoothed) · Training loss only (optimization diagnostic, not validation score).");
      box.replaceChildren(top, svg, caption);
    };
    renderCurve();
    return box;
  }

  function detailsFor(row, section) {
    const key = section + "/" + row.project + "/" + row.id;
    const details = node("details", "evidence");
    details.open = expanded.has(key);
    details.ontoggle = () => {
      if (details.isConnected) details.open ? expanded.add(key) : expanded.delete(key);
    };
    details.append(node("summary", "", row.title), node("small", "", row.id));
    if (row.curve && Array.isArray(row.curve.points) && row.curve.points.length) {
      details.append(curvePanel(row.curve, key));
    }
    if (row.note) details.append(node("p", "", row.note));
    if (row.source.startsWith("https://")) {
      const link = node("a", "", "Open receipt ↗");
      link.href = row.source;
      link.target = "_blank";
      link.rel = "noreferrer noopener";
      details.append(link);
    } else {
      details.append(node("small", "", row.source));
    }
    return details;
  }

  function statusFor(row) {
    const state = row.stale ? "stale" : row.status;
    const label = row.stale ? "Stale · " + row.status : state;
    const pill = node("span", "state " + state, label);
    if (row.stale) pill.title = "No recent observation. This is the last reported state.";
    return pill;
  }

  function progress(row) {
    const box = node("div", "progress");
    if (row.completed != null && row.total > 0) {
      const meter = node("progress");
      meter.value = row.completed;
      meter.max = row.total;
      meter.setAttribute("aria-label", row.title);
      box.append(meter, node("small", "", row.completed.toLocaleString() + " / " + row.total.toLocaleString()));
    } else {
      box.append(node("span", "", row.elapsed || "—"));
    }
    if (row.eta_seconds != null && !row.stale) {
      box.append(node("small", "", "About " + duration(row.eta_seconds) + " left"));
    }
    const spark = sparkline(row.curve);
    if (spark) box.append(spark);
    return box;
  }

  function table(headers, rows) {
    const wrap = node("div", "scroll");
    const table = node("table");
    const header = table.createTHead().insertRow();
    for (const label of headers) {
      const th = node("th", "", label);
      th.scope = "col";
      header.append(th);
    }
    const body = table.createTBody();
    for (const values of rows) {
      const tr = body.insertRow();
      values.forEach((value, i) => {
        const cell = tr.insertCell();
        cell.dataset.label = headers[i];
        cell.append(value ?? "—");
      });
    }
    wrap.append(table);
    return wrap;
  }

  function breakdown(sum) {
    const bar = node("div", "breakdown");
    if (sum.total) {
      for (const key of [...stages, "other"]) {
        if (!sum[key]) continue;
        const part = node("div", key);
        part.style.flexGrow = String(sum[key]);
        part.title = key + " " + dollars(sum[key]);
        bar.append(part);
      }
    }
    return bar;
  }

  function section(id, rows, basis) {
    const live = id === "live";
    const section = byId(id);
    const heading = node("div", "section-head");
    heading.append(node("h2", "", live ? "Live runs" : "Experiment history"));
    if (live) {
      const current = rows.filter(r => !r.stale && r.status === "running").length;
      const stale = rows.filter(r => r.stale).length;
      heading.append(node("span", "small", current + " running · " +
        (rows.length - current - stale) + " other active · " + stale + " stale"));
    } else {
      const sum = summarize(rows, basis);
      heading.append(node("span", "small", rows.length + " experiments · " +
        (sum.partial ? "Known subtotal " : "Total ") + dollars(sum.total)));
    }
    section.replaceChildren(heading);
    if (!rows.length) {
      section.append(node("p", "empty", live ? "No live runs reported for this selection." :
        "No experiment cost records for this selection."));
      return;
    }
    const projects = [...data.projects, {id:"", label:"Unassigned jobs"}];
    for (const project of projects) {
      const group = rows.filter(row => row.project === project.id);
      if (!group.length) continue;
      const key = id + "/" + project.id;
      const box = node("details", "project");
      box.open = !closed.has(key);
      box.ontoggle = () => {
        if (box.isConnected) box.open ? closed.delete(key) : closed.add(key);
      };
      const summary = node("summary");
      summary.append(node("strong", "", project.label), node("span", "count", group.length));
      if (project.id && project.id.replace(/[-_]/g, " ") !== project.label) summary.append(node("span", "slug", project.id));
      box.append(summary);
      if (live) {
        box.append(table(["Experiment", "Status", "Stage", "Compute", "Progress / elapsed",
                          "Last update", basis === "billed" ? "Billed" : "Est. spend", "Budget left"],
          group.map(row => {
            const {total: spend, partial} = amounts(row, basis);
            const remaining = row.budget_usd != null && spend != null && !partial ? row.budget_usd - spend : null;
            return [detailsFor(row, id), statusFor(row), row.stage, row.machine, progress(row),
              when(row.heartbeat), dollars(spend) + (partial && spend != null ? "*" : ""), dollars(remaining)];
          })));
      } else {
        const sum = summarize(group, basis);
        summary.append(node("span", "subtotal", (sum.partial ? "Known " : "") + dollars(sum.total)));
        if (sum.total) box.append(breakdown(sum));
        const cells = p => [...stages, "compute", "other", "total"].map(key => dollars(p[key]));
        const lines = group.map(row => {
          const price = amounts(row, basis);
          const result = cells(price);
          if (price.partial && price.total != null) result[result.length - 1] += "*";
          return [detailsFor(row, id), row.date, statusFor(row), ...result];
        });
        lines.push([sum.partial ? "Known subtotal" : "Subtotal", "", "", ...cells(sum)]);
        box.append(table(["Experiment", "Date", "Status", "Training", "Inference",
                          "Decoding", "Compute", "Other", "Total"], lines));
      }
      section.append(box);
    }
    if (!live) {
      section.append(node("p", "guide", "Compute includes training, inference and decoding. Other includes reported disk, network and storage charges. " +
        "A dash means unknown. * indicates a partial cost. Totals use unrounded values. Expand a name for sources."));
      if (basis === "alternate") section.append(node("p", "guide", "The alternate rate applies where recorded. Other stages retain their original estimate."));
    }
  }

  function render() {
    if (!data) return;
    const filter = byId("project").value;
    const term = byId("search").value.toLowerCase().trim();
    const since = byId("since").value;
    const basis = byId("basis").value;
    const selected = data.runs.filter(r => (!filter || r.project === filter) &&
      (r.title + " " + r.id + " " + (r.machine || "")).toLowerCase().includes(term));
    section("live", selected.filter(r => r.active), basis);
    section("history", selected.filter(r => !r.scheduler && (!since || r.date >= since)), basis);
    byId("warnings").replaceChildren(...data.warnings.map(w => node("p", "", w)));
  }

  async function refresh() {
    if (loading) return;
    loading = true;
    byId("refresh").disabled = true;
    try {
      const response = await fetch("/api/runs-costs", {cache:"no-store", signal: AbortSignal.timeout(45000)});
      if (!response.ok) throw new Error("HTTP " + response.status);
      const next = await response.json();
      const project = byId("project");
      const filter = data ? project.value : new URLSearchParams(location.search).get("project");
      data = next;
      project.replaceChildren(new Option("All projects", ""),
        ...data.projects.map(p => new Option(p.label, p.id)));
      if (data.projects.some(p => p.id === filter)) project.value = filter;
      render();
      byId("clock").textContent = "Updated " + when(data.as_of) + " · every minute";
      byId("error").textContent = "";
    } catch (error) {
      if (data) {
        for (const row of data.runs) if (row.active) row.stale = true;
        render();
      }
      byId("error").textContent = "Refresh failed. " + (data ? "Showing the last snapshot. " : "") + error.message;
    } finally {
      byId("refresh").disabled = false;
      loading = false;
    }
  }
  for (const id of ["search", "project", "basis", "since"]) byId(id).oninput = render;
  byId("refresh").onclick = refresh;
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 60000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
}
