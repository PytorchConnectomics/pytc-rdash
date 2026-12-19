# standards.md — Coding Standards & Contracts

Read before writing or modifying code. For workflow routing see [CLAUDE.md](CLAUDE.md); for project layout and card frontmatter see [schema.md](schema.md). Enforce contracts with code:

- Project layout & card frontmatter: `python3 -m dashboard.app.schema lint` ([dashboard/app/schema.py](dashboard/app/schema.py))
- Docs, schema parity & spec checks: `python3 -m dashboard.app.doc_lint` ([dashboard/app/doc_lint.py](dashboard/app/doc_lint.py))
- Writer locks: `python3 -m dashboard.app.agent_lock --help` ([dashboard/app/agent_lock.py](dashboard/app/agent_lock.py))

## Source of Truth Boundaries

| Information | Canonical home |
|-------------|----------------|
| Scientific question, hypotheses, decisions, limitations, lessons, project reviews | Owning team workbench `projects/<name>/` (`notes/`, `lessons/`, `focus/`, `cards/`) |
| Accepted research-loop procedure | [probe/protocol/PROBE_PROTOCOL.md](probe/protocol/PROBE_PROTOCOL.md) at the project's adopted revision; project settings stay in local `loop.md` |
| Method proposals and reviews | `probe/reviews/` (read on demand; not executable policy until adopted) |
| Application code, runtime config, data, checkpoints, run artifacts | Owning code repository and its storage (`$RDASH_RESULTS`); specs cite permitted locators only |
| Personal allocation, priorities, commitments, coordination, WIP limits | `dw-os` planner (`NOW.md`, `pm/`) and `workflow/` |
| Outside-source synthesis and reusable knowledge | `dw-kb` |
| Collaborative narratives and slides | Google Docs/Slides derived from canonical Markdown and evidence |

Link external sources rather than creating a second editable copy. Keep private data, credentials, and restricted filesystem paths out of shared records.

## Evaluation Bank

`probe/evals/` (`cases.json` and `failure-replay/`) is human-owned. Agents and self-improvement loops may run it, never add, edit, or delete cases, verifiers, or recorded scores without DW's explicit approval.

## Project Spec Format

Executable `projects/<name>/spec.md` files require five non-empty H2 sections, checked by `python3 -m dashboard.app.doc_lint --spec <path>`:

- **GOAL** — question, scientific rationale, task, target objects, data modality
- **ENVIRONMENT** — owning code repo, execution host, permitted input/code/output locators, env/libraries
- **DATA SPEC** — file naming, explicit array shapes (e.g. `(267, 2048, 2048, 2)`), channel indexing (`im[:,:,0]`), resolution, dtypes
- **TASKS** — per-script location, purpose, copy-pastable CLI usage, status tag
- **MILESTONES** — ordered items tagged `DONE`, `CURRENT`, `TODO`, or `BLOCKED` (or an `rdash-milestones` block)

Record unresolved exploratory fields explicitly; never fabricate paths, shapes, or metrics. Use tables for paths, signatures, and outputs, and concrete next actions. Projects using Probe record their adopted protocol revision and gates in `loop.md` without copying `probe/protocol/` or silently upgrading revisions.

## Coding Standards

### Debugging, testing, and module design

Read the matching skill under `dw-kb/skills/harness/aihero-skills/skills/` before non-trivial work (`engineering/diagnosing-bugs/`, `engineering/tdd/`, `engineering/codebase-design/`). Three rules apply regardless of stack:

- **Build a feedback loop before forming a theory.** Start with one fast, deterministic command that reproduces the symptom; exiting 0 is not verification.
- **Name the seams under test before writing tests.** Concentrate tests on the critical path and record intentional omissions.
- **Expected values come from an independent source.** Use a known-good literal, worked example, published figure, or independent implementation—never recompute expectations with the code under test.

Scientific validity stays governed by the project's adopted `probe/protocol/` revision and gates.

### PyTC conventions

- **Stack:** PyTorch + PyTorchConnectomics; `em_util` ([tools/em_util.md](tools/em_util.md)), `pytc` ([tools/pytc.md](tools/pytc.md)), VAST Lite ([tools/vast.md](tools/vast.md))
- **HDF5 & axes:** dataset `"main"` with gzip (`write_h5`); ZYX for volumes, XYZ for Neuroglancer

### Scripts, config, CLI, and errors

- Put new application/pipeline code in the project's owning code repo; keep existing colocated scripts in place when continuing or reproducing work. Reusable Probe utilities belong in `probe/scripts/`.
- Number ordered standalone pipeline scripts (`01_preprocess.py`, `02_train.py`); factor shared helpers only when multiple scripts reuse non-trivial logic.
- Never hardcode data paths in new code; read from project runtime config (or preserve adjacent `data.yaml` loading in existing standalone scripts).
- Accept CLI args via `sys.argv` and support `job_id`/`job_num` for parallel chunking where applicable.
- On job failure, attempt at most one logical fix (e.g. halve batch size, verify path); if it fails twice, log the error and stop.

## Agent Locking Convention

Take a writer lock before editing or launching; read-only checks take no lock. Exact scopes, CLI flags, JSON format, and 6-hour staleness rules live in [dashboard/app/agent_lock.py](dashboard/app/agent_lock.py) (`python3 -m dashboard.app.agent_lock --help`) and `dashboard/app/safety.py`:

- **Card lock (`--card <ref>`):** default scope for a single card (including a new card) and its exclusive scripts/runs; concurrent sessions on different cards do not block each other.
- **Project lock (omit `--card`):** project-wide files (`spec.md`, `state.yaml`, `loop.md`, `lessons/`); add `--all` only when rewriting across all cards (supervisor scope).
- Identify the session via `RDASH_SESSION_ID`; unreadable locks fail closed. Reconcile live job/run state before `release --stale`; locks are advisory and gitignored.

## Session Logs & Host Config

- Write session logs to `projects/<name>/logs/YYYY-MM-DD_<task-slug>.md` with Date, Task, Commands/SLURM IDs, Outcome (`success | failure | blocked`), State change, and Notes.
- Cluster partitions, home paths, and conda environments belong in each workbench's `projects/config/` and `pm/clusters/`, never hardcoded here.
