---
id: PROJECT-SLUG
title: Research question
project: PROJECT
track: model
stage: idea
state: working
hypothesis: one falsifiable sentence, or none for engineering work
verdict: open
evidence: none
prior: none
created: YYYY-MM-DD
updated: YYYY-MM-DD
---

# Research question

## Question and rationale

What is uncertain, why does it matter, and what motivates this idea?

## Proposed hypothesis

State a falsifiable claim and its mechanism. Label alternatives explicitly.

## Proposed probe

Prediction, cheapest discriminating experiment, baseline, evaluation criteria,
and proposed budget. Once adopted, replace the working definition with a link
to the canonical project probe record; retain dated proposal history.

## Acceptance

- [ ] Record the result and its scope against the stated baseline.
- [ ] Record limitations and claims this probe must not make.

Only a person settles an item, with a trailing ` — evidence: <references>` and
an appended dated discussion entry. Optional frontmatter `verdict` is `open`,
`met`, `failed`, or `inconclusive`; record the human rationale in discussion.
Job completion and artifact presence never establish acceptance or verdict.

## Connections

- Literature:
- Project record:
- Probes and run IDs:
- Agent sessions (source, ID/link, date, short summary):
- Evidence (source, observation date, validity):

## Ideas and discussion

- YYYY-MM-DD — Author/source: original idea, question, or proposed revision.

## Next decision

What evidence or human input would determine the next step?

## Needs you

Present only while frontmatter `state: needs-you`. One to three numbered options and
a `Recommendation:` line; the board treats anything else as a malformed bell. A
session stops in a waiting state only by writing this block; otherwise `state` is
`working`, `paused` (parked by a person) or `done`.

1. <option, one line, with what it costs>
2. <option>
Recommendation: <which one and why, one line>

## Optional live measurements

Add `results` inside the existing `probe-status` JSON object, for example:

```json
"results": [{"name": "val NERL", "path": "results/metric.json", "key": "nerl",
             "baseline": 0.604428, "direction": "higher",
             "source": "contract baseline reference"}]
```

Copy the actual contract baseline; omit it if no baseline is declared. The
example is illustrative, not a measurement for a new card. The board reads
JSON data only (at most 1 MiB), never generators. Missing and unreadable results
are not zero. Relative paths use the project's results/ or logs/ root; external
content requires operator roots documented in dashboard/README.md. Generated
`radd-status` blocks remain handoff snapshots; the board collapses and age-labels
them below the live artifact table. Refresh the snapshot with `--write` for a
handoff, not to refresh the board. Health and session attach remain deferred.

---

## Card authoring rules (consolidated into `/rdash` and `/rdash-full`)

Path: `projects/<project>/cards/YYYY-MM-DD_<slug>.md` (lowercase `[a-z0-9._-]`, ≤80 chars before `.md`; full frontmatter spec in [`schema.md`](../schema.md)). One card = one task or question; writing a card does **not** authorize execution.

| Type | Use via | `stage` | `probe-contract` `kind` | Core sections |
|---|---|---|---|---|
| **Hypothesis / science card** ("which is true?") | `/rdash-full` | `idea` → `formulating` → `probing` → `reviewing` | `science` (requires `method`) or `exploration` | `## Objective`, `## Hypothesis` (H1, H0, confounds), `## Decision procedure`, `## Acceptance` (baseline + scope + forbidden claims), `## Evidence` (verified vs user-reported vs missing), `## Authority`, `## Status` |
| **Job / task card** ("run this") | `/rdash` | `jobs` until landed (`hypothesis: none`) | `engineering` | `## Objective`, `## How to run` (real commands, host, env, measured resource sizing), `## Acceptance` (`- [ ]` checkboxes — board parses this exact heading), `## Evidence`, `## Authority`, `## Status` |

If a "run this" request hides a comparison or "which is better" question, author it as a hypothesis card with its baseline and decision rule *before* running. Always label facts as **verified here** (with file/job locator), **user-reported** (dated, unverified), or **missing**.

### Fences, validation, and status snapshots

Include one `probe-contract` JSON fence (`schema_version: 1`, `kind`, and project-relative `references` pointing to headings in the same card) and one `probe-status` JSON fence (`schema_version: 1`, `host`, `artifacts`, `jobs`, optional `results`/`sessions`) above `<!-- radd-status:begin -->` / `<!-- radd-status:end -->`. Validate and refresh snapshots from the workbench root:

```bash
python3 -B rdash/probe/scripts/check_readiness.py projects/<project> --task cards/<file>.md
python3 -B rdash/dashboard/bin/radd_status.py <project> --task cards/<file>.md --write
```

Exit 0 from `check_readiness.py` checks structure only (never scientific validity or launch permission). Unreachable paths/jobs report `unknown`, never guessed. Move landed job cards off `stage: jobs` and promote durable conclusions to `lessons/`.
