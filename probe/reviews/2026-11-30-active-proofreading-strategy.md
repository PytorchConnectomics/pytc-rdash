# Active proofreading: spending human and automatic proofreading on large EM volumes

**Status:** `proposed` (2026-11-30, from DW's question in an interactive g02 session; DW decides adoption).
**Scope:** any project that segments neurons in a volume too large to proofread completely: how human
proofreading hours, automatic proofreading and retraining are allocated as the volume grows. It does not
change `probe/protocol/`; a project adopts any part of it explicitly, in its own plan.

## Observation and evidence

DW, 2026-11-30: "not only for dLGN. think from the active learning perspective, what's a good overarching
strategy to segment large-scale volumes that make the most out of human proofreading hours and auto
proofreading".

The prompt came from `pytc-jam/projects/yale-dLGN-26` (card DLGN-PLAN-002, whole-volume growth plan,
20 → 40 → 80 → 160 → 320 µm → whole on a 20 µm chunk grid). Facts from that project that shape the
proposal, all recorded in its cards:

- the decoder (ABISS, mean agglomeration t0.5) was chosen by an unsupervised morphology metric, on which
  longer axons and hidden merges look the same; 2,803 decoder disagreements on one box are unlabelled;
- every crop examined has runs of 5–6 blank sections;
- there is no ground truth, no measured proofreading rate and no measured GPU cost per chunk.

These are observations from one volume. Nothing below has been measured on any volume yet.

## Proposed strategy

1. **One currency.** Count correct reconstruction gained per **measured human-second**: inspection, repair and
   verification, not clicks. Score on a frozen, randomly chosen, length-weighted set of independently traced
   paths (profiles counted in isotropically oriented planes), never used for selection or training. Two numbers:
   share of paths correct end to end, and false joins per object. A long merged segment can look successful
   on a single sampled path, so the per-object count is kept separate. Every human queue (yes/no
   merges, split joins, box proofreading, dense labels for retraining) reports gain per hour on that score;
   hours move to the queue with the highest marginal gain.
2. **Graph decisions first, after checking their reach.** The cheapest decisive human action is yes/no on a
   candidate merge or split between segments, then sparse clicks or skeleton points. Dense painting is kept for
   systematic model failures (a new tissue class such as myelin), in small cubes. Before building on graph decisions, measure
   what share of real errors a graph edit can fix; merges inside base fragments or caused by the affinity need a
   model or decoder fix instead.
3. **Priority** = P(error) × impact (path length or connectivity changed; merges between large objects first,
   since merges compound with volume), plus a diversity term (cluster candidates by embedding) and a fixed
   random share (~30 %) that catches confident errors and keeps rate estimates unbiased; active labels are
   importance-weighted when estimating rates.
4. **Three-way triage** by a learned edge/object classifier: auto-apply above a high threshold, auto-reject
   below a low one, humans in the uncertain band, sized to the hours available; random audits of automatic
   decisions bound their error rate.
5. **Automatic proofreading from biological constraints:** one soma per neuron (cut segments holding two), axon/dendrite type
   consistency, myelinated means axon, joining endpoints that face each other across blank runs, low-resolution soma and
   nucleus maps as anchors.
6. **Two-speed learning:** human decisions retrain the cheap edge/merge classifier often (daily); the affinity
   model retrains once per growth level on dense boxes concentrated at systematic failures.
7. **Fix artifacts upstream** (alignment, blank sections); no repeated proofreading of the same artifact class.
8. **Grow contiguously, gate each level** on absolute error rates on held-out chunks, measured hours per chunk,
   and largest-segment share against crop size (merge percolation).
9. **Proofread to the analysis need** (arbors of sampled cell types, synapse partners) rather than uniform dense
   correctness.

### How it could make research worse

Active selection can look productive by surfacing quick, obvious edits that barely change the reconstruction
(Astra). A faster interface can be mistaken for better selection (Neon). Priority scores computed from an
unvalidated decoder inherit its blind spots, and every allocation rule above depends on quantities that are not
yet measured (Fable).

## Validation: one bounded trial before adoption

On one volume (candidate: yale-dLGN-26 at its 40 µm level, after its evaluation set is frozen):

- freeze the evaluation paths, the model, the decoder and all automatic edits;
- draw candidates from **one pool**; randomize each draw to the priority queue or to uniform random (Neon:
  length-weighted random edges); **same interface** in both arms;
- equal timed hours (~8 per arm), annotators crossed over / rotated, scorers blind to arm;
- log seconds per decision and the share of errors not fixable by a graph edit.

Decision rule (fix the exact number before the trial starts): active selection is adopted (items 3–4) if it
improves correct paths per hour by a clear margin (Neon proposed ≥ 25 %, Fable predicted ≈ 2×) **without**
more false joins per object, and graph-fixable errors are the majority (Neon: > 70 %). If the paired
interval includes no gain, stop building queues and put hours into detector validation, the decoder and
dense retraining.

## Panel

Three-model Probe panel, blind, GPT-6.2 Astra / Claude Fable / Gemini 4 Neon high, all three returned. Packet
`packet3.md`, sha256 `4b90cb6b1f66…`, 3.7 KB; packet, gate and returns on bc under
`/projects/weilab/weidf/runs/yale-dLGN-26/results/plan_wholevol/panel3/`.

| | Astra | Fable | Neon | changed |
|---|---|---|---|---|
| flaw | no baseline: active picks may be quick, low-value edits | every rule rests on unmeasured rates; decoder metric rewards hidden merges | UI speedup confounded with selection; decision time varies; some merges not edge-fixable | items 1–2, risks |
| key choice | gain in correct end-to-end paths per annotator-minute; false joins per object separately | impact-weighted yes/no edges over box proofreading | gain per measured human-second; audit edge-fixable share first | items 1–2 |
| test | paired chunks, randomized active vs uniform from one pool, equal timed sessions, blind scoring | randomized boxes, priority vs random, ~8 h per arm, crossover; predicts ≥ 2× | 50/50 interleaved, same UI, 4 h; predicts no gain | Validation |

## Decision

`proposed`, 2026-11-30. Open: DW's choice of the trial volume and its decision threshold; whether any item is
adopted before the trial (items 1, 7 and 9 need no trial to be useful).

## Adoption

None yet. yale-dLGN-26 links this record from DLGN-PLAN-002; its own gates and evaluation remain its own.
