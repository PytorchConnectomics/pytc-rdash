---
name: rdash
description: Drive a routine research task or dw-os design review, check its status, or execute a specified authorized step.
---

# rdash

Start with [Choose the workspace](../../SKILL.md#choose-the-workspace) in the shared driver. For a research project, if the team skill resolves back here, use the shared driver and the workbench's `CLAUDE.md`.

## Creating a card

Author new cards under `projects/<project>/cards/YYYY-MM-DD_<slug>.md` following [`schema.md`](../../schema.md) and [`dashboard/TEMPLATE.md`](../../dashboard/TEMPLATE.md) (which consolidates former `radd-task` and `radd-hypo`):

- **Concrete run / engineering task ("run this"):** write a job card (`stage: jobs`, `hypothesis: none`, `probe-contract` `kind: engineering`) with real commands, measured resource sizing under `## How to run`, and `- [ ]` checkboxes under `## Acceptance`.
- **Research question / comparison ("which is true?"):** switch to [`/rdash-full`](../rdash-full/SKILL.md) and write a hypothesis card (`stage: formulating`, `kind: science|exploration`) with verified baseline, confounds, and decision rule before running.
- **Validate & refresh status:** run `python3 -B rdash/probe/scripts/check_readiness.py projects/<project> --task cards/<file>.md` and `python3 -B rdash/dashboard/bin/radd_status.py <project> --task cards/<file>.md --write`. Never hand-write live job/artifact status.
