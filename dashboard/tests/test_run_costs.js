const assert = require("node:assert/strict");
const {amounts, summarize, dollars, formatLoss, curveSummary, curveGeometry} = require("../app/static/run-costs.js");

const first = {estimated: {training: 12.111, inference: 1.303, decoding: 0.104, other: 0.5},
               billed: {training: 11}, alternate: {training: 13.111}};
const retry = {estimated: {training: "n/a", inference: "reused", decoding: 0.501}};
const unknown = {estimated: {training: null, inference: "n/a", decoding: "n/a"}};
const rows = [first, retry, unknown];
assert.equal(dollars(amounts(first, "estimated").compute), "$13.52");
assert.equal(dollars(amounts(first, "alternate").compute), "$14.52");
assert.equal(dollars(amounts(retry, "estimated").total), "$0.50");
assert.equal(dollars(amounts(unknown, "estimated").total), "—");
assert.equal(dollars(summarize(rows, "estimated").total), "$14.52");
assert.equal(dollars(summarize(rows, "billed").total), "$11.00");
assert.equal(summarize(rows, "estimated").partial, true);
assert.equal(summarize([first, retry], "estimated").partial, false);
assert.equal(dollars(summarize([retry], "billed").total), "—");
assert.equal(dollars(amounts({estimated:{decoding:0}}, "estimated").total), "$0.00");
assert.equal(dollars(amounts(retry, "estimated").inference), "Reused");
assert.equal(dollars(amounts(retry, "estimated").training), "N/A");

// Loss curve summary and SVG geometry (independent worked arithmetic).
const curve = {
  metric: "train_loss_total_epoch",
  kind: "epoch_mean",
  points: [[200, 2.5], [1000, 1.0], [2000, 0.8], [3000, 0.7], [4000, 0.6]],
};
const fullSum = curveSummary(curve, "full");
assert.equal(fullSum.latestStep, 4000);
assert.equal(fullSum.latestVal, 0.6);
assert.equal(fullSum.canLog, true);
assert.equal(fullSum.deltaSteps, 1000);
assert.ok(Math.abs(fullSum.deltaVal - (-0.1)) < 1e-12);
assert.ok(Math.abs(fullSum.deltaPct - (-100 / 7)) < 1e-9);

const tailSum = curveSummary(curve, "tail");
// Cutoff is 200 + (4000 - 200) / 2 = 2100 -> keeps [3000, 0.7] and [4000, 0.6].
assert.deepEqual(tailSum.points, [[3000, 0.7], [4000, 0.6]]);

const lin = curveGeometry([[0, 1.0], [100, 0.5], [200, 0.0]], 120, 60, {top: 10, right: 10, bottom: 10, left: 10}, "linear");
assert.equal(lin.scale, "linear");
assert.deepEqual(lin.coords, [[10, 10], [60, 30], [110, 50]]);
assert.equal(lin.d, "M 10 10 L 60 30 L 110 50");

// Log Y maps powers of 10 evenly: 100 -> top (10), 10 -> mid (30), 1 -> bottom (50).
const logG = curveGeometry([[0, 100], [50, 10], [100, 1]], 120, 60, {top: 10, right: 10, bottom: 10, left: 10}, "log");
assert.equal(logG.scale, "log");
assert.deepEqual(logG.coords, [[10, 10], [60, 30], [110, 50]]);

// Non-positive values force linear scale and flat series center vertically without NaN.
const flat = curveGeometry([[10, -0.5], [20, -0.5]], 120, 60, {top: 10, right: 10, bottom: 10, left: 10}, "log");
assert.equal(flat.scale, "linear");
assert.deepEqual(flat.coords, [[10, 30], [110, 30]]);
assert.equal(curveSummary({points: [[10, 0], [20, 1]]}, "full").canLog, false);
assert.equal(formatLoss(0.58194), "0.5819");
assert.equal(formatLoss(2.5253), "2.525");
assert.equal(formatLoss(0.00123), "1.23e-3");
