# rdash — the research tooling shared by the jams

The board (`dashboard/`), the probe protocol (`probe/`), the planner-loop handoff templates
(`rloop/focus/planner-loop/`), the agent skills (`skills/`), coding standards and reusable
library docs (`tools/`). **No project content lives here.** Projects live in the team repos,
`pytc-jam` (BC) and `pytc-jam-msi` (Mindspan), which use a separate tooling checkout at
`rdash/`. DW's private `dw-research` pins the tool as a submodule.

A board fix made by either team lands here through a PR. Each workbench adopts the reviewed tooling revision in its checkout.

## Choosing a workspace

rdash drives the task. The workspace owns its question, evidence and decision. A scientific objective uses the team's project records. A dw-os design objective uses the operating repository's `workflow/` workspace, even when the implementation belongs to another component. The [interactive driver](SKILL.md#choose-the-workspace) resolves both.

## Using it from a team repo

[`/rdash`](SKILL.md) handles a routine board or job request. [`/rdash-full`](skills/rdash-full/SKILL.md) owns a benchmarked objective from planning through handoff. A lane driver reads
[`/rloop`](rloop/SKILL.md) when an eligible card needs work. Both use the same
[Probe method](probe/SKILL.md) and [model routing](probe/model-routing.md).
Workbench policy supplies the accounts, writable paths, job routes and bounds.

```bash
RDASH_REPO_ROOT="$PWD" rdash/dashboard/app/research_dash.sh start
```

Host tables, runs roots and cluster facts are per team and live in each team repo's
`projects/config/`. The team's `skills/rdash/SKILL.md` supplies workbench-specific usage.

## Contributing

PRs only; tests must pass:

```bash
python3 -m unittest discover -s dashboard/tests -t .
(cd probe && python3 -m unittest discover -s tests)
```

Seeded 2026-11-08 from `dw-research` by its exporter (history-free). The `SHARED_FROM.json`
marker records the source revision; it is informational once this repository is canonical.
