const assert = require("node:assert/strict");
const {amounts, summarize, dollars} = require("../app/static/run-costs.js");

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
