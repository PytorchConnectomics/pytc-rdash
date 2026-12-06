---
name: rswarm
description: Initialize, inspect, steer, pause, or review an autonomous multi-provider research swarm campaign on one benchmarked question. Use when running or managing a multi-track swarm (not a single card via rloop or interactive step via rdash).
---

# rswarm

Drive an autonomous multi-provider research campaign on **one benchmarked scientific question**.
One campaign owns **one** `focus/F-NNN.md` notebook (passing [`schema.md`](../../schema.md) lint)
plus one row in `pm/swarms.md` (rendering `/swarm/<ID>/` on the dashboard). Do **not** mint an
`rdash` card per swarm arm — arms stay lightweight files inside `focus/F-NNN/swarm/`, and only
confirmed milestones (`>= S2/E1`, e.g. whole-volume or held-out graduation) open a regular `rdash`
card or `lessons/` file.

Use `/rdash` for interactive single steps, `/rdash-full` for interactive Probe experiment design,
and [`/rloop`](../../rloop/SKILL.md) for linear single-card lane drivers.

Full coordination rationale and defect audit: `dw-os/workflow/design/research-swarm.md` (grounded in
Aletheia `arXiv:2602.10177v3` and Cogentic `arXiv:2609.40324v2`). Reference implementation:
`pytc-jam/projects/nisb-base-26/scripts/f030_swarm.py` & `f030_arm.py`.

## Non-negotiable invariants

1. **Frozen evaluator behind a wall.** Evaluator code, held-out/val splits, and reference baselines
   are sha256-pinned before launch and never writable by any agent. Held-out splits stay unread
   during the campaign.
2. **Opinion-free code driver + rotating providers.** Deterministic Python owns scheduling, budget,
   `record.jsonl`, Slurm polling, and commits (suppressing no-op commits on unchanged `PENDING`
   ticks). Track owners rotate across providers (`codex`, `gemini`, plus a **1-in-4 minimal
   single-agent control track** on `claude`/`opus`); no single provider (especially not Fable) may
   monopolize proposing, building, and merging.
3. **Track-owned builds + deterministic CPU pre-audit gate.** For code arms, the *same* track owner
   writes the patch + synthetic `UNIT_TEST.py` in an isolated scratch clone with reference scripts
   mounted read-only (`_ref/`, excluded from diffs). Python runs patch safety, `py_compile`, YAML
   parse, and `UNIT_TEST.py` (max 1 local repair retry) into `checks/<id>.json` before billing any
   LLM verifier.
4. **Blind adversarial dual pre-launch audit.** Every verifier runs on a provider **strictly
   disjoint** from `owner_provider` (enforced in code) and is **blind to `track.md`, `belief.md`,
   and `BUILD.md` prose**. Individual audit enforces blockers `B1`–`B4` (vacuous/gameable pass
   clauses, duplicates, unverified/misquoted citations, code/step-0/semantic defects); cross-arm
   portfolio audit enforces `B5` (shared blind spots, missing controls, overlap) and fails closed.
   Control arms run `B4` safety checks only.
5. **Two-artifact memory + post-run fidelity auditor.** Separate immutable `record.jsonl`
   (code-written) from `verified_ledger.md` (**written only by the driver from cross-provider
   post-run audits and checked diagnostics**; track owners run read-only). Post-run audit checks
   real run logs, can **veto** a vacuous mechanical pass to `E0-vacuous`, **never promotes** a
   failed metric, salvages verified sub-findings from failed runs, scope-tags dead ends
   (`dead:<scope>` vs `caution:<prior-scope>`), and emits an untruncated `provenance/<id>.md` plus
   a `[S0–S3 / E0–E3]` bullet under `## Daily`.
6. **Abstention, obstruction-triggered diagnostics, and opinion-free Process Advisor.** Track
   owners may `ABSTAIN` with a typed blocker and request a 0-GPU-h read-only diagnostic instead of
   forcing speculative arms. The Process Advisor runs daily or after ≥2 consecutive failures to flag
   harness/tooling bugs only and is barred (and linted) from recommending scientific picks or
   loosening `B1`–`B5` gates.

## Actions

### 1. `status <campaign-id>` (read-only)
1. Look up `<campaign-id>` in `pm/swarms.md` (repo, notebook path, branch/ref, host).
2. Fetch the campaign branch (`git fetch origin <branch>`); read `state.json`, `verified_ledger.md`,
   recent `record.jsonl` rows, `diagnostics/`, and `## Daily` of `focus/F-NNN.md`.
3. Run `<driver> --report` to print the Swarm-vs-Control scoreboard (confirmed `>= S1/E1` findings
   per GPU-h, vacuous vetoes, CPU/individual/cross-arm catches, abstentions, diagnostics).
4. Report conclusion first: active/pending job, scored progress toward review gate, verified
   findings, and blockers. Spend zero model calls and change zero files.

### 2. `init <project> <F-NNN>` (scaffold a new campaign)
Do not launch anything until all five preconditions are recorded and approved by the PI:
- Frozen evaluator script SHA256 + read-only split wall + measured baseline receipt (`baselines.json`).
- Explicit objective, GPU-hour budget envelope, host/nice policy, and campaign stop condition.
- 10-arm / 30 GPU-h (or dated) review gate with rollback criterion against the 1-in-4 control arm.
- Provider rotation table in `config.json` with verified disjoint `tracks` and `auditors` (check
  authorized CLIs on the driver host first).
- Pre-seeded 0-GPU-h diagnostic queue for any known protocol/regularizer confounds.

Then scaffold on a dedicated campaign branch (`<project>-cards` or `swarm/<F-NNN>`):
1. Create `focus/<F-NNN>.md` (`state: working`, `## Goal and evaluator`, `## Authority`, `## Ladder`,
   `## Jobs`, `## Daily` using `- works:` / `- fails:` / `- next:` bullets) and confirm `schema lint`
   passes.
2. Create `focus/<F-NNN>/swarm/` (`config.json`, `baselines.json`, `verified_ledger.md`,
   `feedback.md`, `state.json`, `README.md`) and project arm/driver scripts + unit tests covering
   provider disjointness, CPU gate, never-promote clamping, and no-op tick suppression.
3. Register one row in `pm/swarms.md` (activates `/swarm/<ID>/` on the dashboard) and install the
   event-driven timer on the designated host only after dry-run and unit tests pass.

### 3. `steer <campaign-id> "<instruction>"` · `pause` · `resume`
- **Steer:** prepend a dated entry to `focus/<F-NNN>/swarm/feedback.md` on the campaign branch,
  commit and push — never hand-edit `state.json` or `verified_ledger.md`.
- **Pause / Resume:** `touch` or `rm` `focus/<F-NNN>/swarm/PAUSE` (or flip `state: paused` in
  `focus/<F-NNN>.md`), commit and push. In-flight cluster jobs are not cancelled unless explicitly
  requested.

### 4. `review <campaign-id>` (rollback & graduation gate)
Run at the campaign's review threshold (default: 10 scored arms, 30 GPU-h, or review date):
1. Run `<driver> --report` and audit `provenance/*.md` + `audits/` + `process_advisories/`.
2. Prune any role (cross-arm verifier, process advisor, extra tracks) with zero real catches or
   trailing the `T3-control` arm on confirmed non-vacuous findings per GPU-hour; keep the structural
   walls (frozen evaluator, CPU gate, blind cross-provider auditor, `record.jsonl`,
   `verified_ledger.md`).
3. Graduate confirmed `>= S2/E1` wins out of the swarm into a standard `rdash` card (via `/rdash` or
   `/rdash-full`) and a `lessons/` entry for whole-volume or held-out evaluation.

## Evolution rule
Keep the driver project-local until a campaign passes its first 10-arm review or a second campaign
needs the exact same engine; only then extract the project-agnostic core into
`research/rdash/rswarm/` with a thin per-project arm adapter (`validate`, `stage`, `sbatch`,
`collate`).
