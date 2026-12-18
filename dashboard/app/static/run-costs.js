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

if (typeof module !== "undefined") module.exports = {amounts, summarize, dollars};
else start();

function start() {
  const byId = id => document.getElementById(id);
  const closed = new Set();
  const expanded = new Set();
  let data, loading = false;
  const fmt = new Intl.DateTimeFormat("en-US", {dateStyle: "medium", timeStyle: "short"});
  const when = stamp => stamp ? fmt.format(new Date(stamp)) : "Unknown";
  const node = (tag, cls, text) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  };
  const duration = seconds => {
    if (seconds == null) return "—";
    const minutes = Math.ceil(seconds / 60);
    return minutes >= 60 ? Math.floor(minutes / 60) + "h " + minutes % 60 + "m" : minutes + "m";
  };

  function detailsFor(row, section) {
    const key = section + "/" + row.project + "/" + row.id;
    const details = node("details", "evidence");
    details.open = expanded.has(key);
    details.ontoggle = () => {
      if (details.isConnected) details.open ? expanded.add(key) : expanded.delete(key);
    };
    details.append(node("summary", "", row.title), node("small", "", row.id));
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
