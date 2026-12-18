# Runs & Costs

Use **Runs & Costs** in the board navigation or open `/runs-costs?project=alpha`. The
page polls `GET /api/runs-costs` once a minute while visible. It groups observations and
cost records by research project. Search covers experiment names, machines and IDs.
The start date filter applies only to history. Expand an experiment to see its
source and accounting notes. The existing Project → Runs view retains job details.

## How to supply a cost record

Put one reviewed JSON summary per experiment at
`projects/<project>/runs/costs/<run-id>.json` in the workbench. Keep raw artifacts,
signed URLs and credentials out of Git. A local publisher can atomically replace
`$RESEARCH_DASH_CACHE/run-costs/<project>/<run-id>.json` with a full snapshot in
the same format. The default cache comes from the board's Settings. File names
supply the run ID. Use the same ID across retries. Use a new ID for a new
experiment. For a Slurm job use `<host>-<job>` to join its live row.

For example, a synthetic accounting fixture might contain the following.

```json
{
  "schema": "rdash-cost/1",
  "title": "Threshold comparison",
  "date": "2026-11-12",
  "status": "completed",
  "source": "runs/example/receipt.md",
  "estimated": {"training": "n/a", "inference": "reused", "decoding": 2.2, "other": 0.05},
  "alternate": {"decoding": 2.5},
  "billed": {"training": "n/a", "inference": "reused", "decoding": 2.15, "other": 0.04}
}
```

* Required fields are schema, title, start date, status and a short source reference
  or unsigned HTTPS receipt link. An optional `note` explains the pricing and exclusions.
  Each record is limited to 64 KiB. Invalid records generate warnings.
* Supply nonnegative USD amounts at full precision. Include setup, repeated attempts
  and paid failures once under the stage that incurred them. Use `"reused"` for
  imported outputs, `"n/a"` for unused stages, `null` for unknowns and zero only
  for documented zero spend. The board adds known amounts before rounding. The
  compute subtotal includes training, inference and decoding. Other is optional
  and can include disks, IP, storage and network. A missing compute stage or
  explicitly unknown other cost makes the total partial.
* Alternate rates override just the indicated estimates. Billed amounts come
  solely from `billed`. Report a reconciled net amount for the same scope.
  The board never prices reservations, leases, cache hits or planned budgets.
* Active states are queued, allocated, starting, running and cleanup. Include a
  timezone-aware ISO `heartbeat`. Missing or older than ten minutes is stale.
  Optional fields include `machine`, `stage`, `completed`, `total`, `elapsed`,
  `eta_seconds`, `budget_usd` and `curve`. Budget left requires a complete spend subtotal.
  Unknown and stopped are inactive. A completed, failed or cancelled workbench
  record takes precedence over live sources. Update that record when billing arrives.
* Optional `curve` supplies an unsmoothed training loss series for the inline SVG
  plot: `{"metric": "train_loss_total_epoch", "kind": "epoch_mean", "points": [[step, value], ...]}`.
  `kind` is `"epoch_mean"` or `"step"`. `points` holds 1 to 200 strictly increasing
  integer steps with finite numbers. The UI renders unsmoothed points with Full /
  Last 50% and Linear / Log Y toggles as an optimization diagnostic, not a validation score.

## Connect an existing controller

The board can read local mirrors in place. Only the board operator can
configure the absolute paths, in `$RESEARCH_DASH_CACHE/run-sources.json`.

```json
{"alpha": {"trial-1": "/private/mirrors/trial-1"}}
```

Use a dedicated private cache per board. Preserve worker file timestamps when
mirroring. For a remote controller, publish just a sanitized snapshot to the
cache as above or point at an existing local mirror. The reader has no cloud
credentials or deployment step of its own. It creates no worker or sync timer.

* The pipeline controller supplies `control/state.json` or a terminal
  `reports/summary.json`. Active task IDs determine stage. Progress counts
  succeeded tasks. A pending cleanup remains visible. The timestamp belongs
  to the controller file, so a long quiet stage can appear stale.
* A standalone trainer supplies `state.json`, optional `request.json`,
  `mirror/probe.json`, `mirror/progress.jsonl` and optional `metrics.csv` under
  `mirror/`. The latest reported step and its file time drive progress and freshness.
  ETA uses remaining steps times batch size divided by observed examples per second.
  It excludes teardown. When present, epoch-mean training loss from `metrics.csv`
  (or raw `(step, loss)` from `progress.jsonl`) supplies an unsmoothed, subsampled
  `curve` (at most 200 observed points).
* An optional `reports/cost.json` follows the same record format. Live
  observations override status and progress. Raw state, request metadata,
  controller paths, worker telemetry (such as memory counters) and raw logs stay
  off the endpoint.
* Slurm uses the existing inspection transport for configured hosts. Receipts
  and card declarations associate job IDs with projects. For recent unlinked
  jobs the board tries the working directory and otherwise shows Unassigned.
  An unreachable host produces a warning. A service lacking access cannot see
  another account's queue. Scheduler-only rows contribute no USD to history.
