# Skills — canonical methods and additional adapters

The scientific method is owned here by **[probe](../probe/SKILL.md)**, with
accepted procedure in `probe/protocol/` and proposed changes in `probe/reviews/`.
General reusable skills and the thin adapters below are owned by **dw-kb**.
Read only the selected skill; do not copy its definition into project notes.

Locate `kb/skills/` in a full dw-os checkout, or the sibling `dw-kb/skills/` in
a BC checkout (the established BC location is
`/projects/weilab/weidf/lib/dw-kb/skills/`). An explicitly supplied or installed
skill path also works. The catalog is also on GitHub (requires repository access):
[dw-kb/skills/SKILLS_INDEX.md](https://github.com/donglaiw/dw-kb/blob/main/skills/SKILLS_INDEX.md).

- **Full catalog/index:** `dw-kb/skills/SKILLS_INDEX.md` (includes `research/`, `engineering/`, `logistics/`, `harness/`, and the pinned third-party collections inside them)
- **Software-engineering craft (AI Hero):** `dw-kb/skills/harness/aihero/INDEX.md` —
  debugging, testing, module design, and writing for agents. These govern
  whether *code* is correct; `probe` governs whether a *scientific claim* is
  supported. Keep both.
- **Curated agent-repo adapters:** `dw-kb/skills/AGENT_REPOS.md` — literature
  triage, biomedical tool selection, evidence review, code surveys and ZGCM
  recipes. In dw-os these are symlinked into root `.agents/skills/` and
  `.claude/skills/` (`pm/scripts/link-skills.py`); editable definitions remain in dw-kb.
- **AI-Research-SKILLs** (Orchestra, by category): `dw-kb/skills/research/AI-Research-SKILLs/`
- **Advisory focus review:** `dw-kb/skills/research/research-depth/`
- **Preregistration adapter:** `dw-kb/skills/research/preregister-experiment/`
  resolves the project's adopted probe method; it does not duplicate gate rules.
- **Code conventions:** `dw-kb/skills/engineering/code-writing-rules/`
- **Performance and slides:** `dw-kb/skills/research/kaiming-ml-perf/`,
  `dw-kb/skills/logistics/slide/`

To use a skill, read its `SKILL.md` under `dw-kb/skills/` before starting.

Preferred for this lab (paths under `dw-kb/skills/`):

| Task | Skill |
|------|-------|
| Image segmentation | `research/AI-Research-SKILLs/18-multimodal/segment-anything/` |
| Multi-GPU training | `research/AI-Research-SKILLs/08-distributed-training/pytorch-lightning/` |
| Training monitoring | `research/AI-Research-SKILLs/13-mlops/tensorboard/` |
| Training recipes | `research/AI-Research-SKILLs/10-optimization/ml-training-recipes/` |
| Paper figures / writing | `research/AI-Research-SKILLs/20-ml-paper-writing/` |
| Research ideation | `research/AI-Research-SKILLs/21-research-ideation/brainstorming-research-ideas/` |
| Full autonomous research | `research/AI-Research-SKILLs/0-autoresearch-skill/` |
| Advisory focus/pivot review within an assigned project | `research/research-depth/` |
| Preregistration through the project's adopted probe protocol | `research/preregister-experiment/` |
| Code discipline | `engineering/code-writing-rules/` |
| A hard bug or a performance regression in research code | `harness/aihero-skills/skills/engineering/diagnosing-bugs/` |
| Deciding what to test, and where the seam goes | `harness/aihero-skills/skills/engineering/tdd/` with `harness/aihero-skills/skills/engineering/codebase-design/` |
| Sharpening an underspecified request before building | `harness/aihero-skills/skills/productivity/grilling/` |
| Writing or editing a `CLAUDE.md`, `SKILL.md`, or any agent-read doc | `harness/aihero-skills/skills/productivity/writing-for-agents/` |

## Bundled here

- **[probe](../probe/SKILL.md)** — the scientific experiment loop (see above).
- **[rswarm](rswarm/SKILL.md)** — initialize, inspect, steer, pause, or review an autonomous
  multi-provider research swarm campaign on one benchmarked question (1 `focus/F-NNN.md` notebook +
  `focus/F-NNN/swarm/` arms, rotating providers, CPU gate, blind dual audit, verified ledger, and
  1-in-4 control arm). Do not mint an `rdash` card per arm; graduate confirmed wins back to `rdash`.
- **[radd-hypo](radd-hypo/SKILL.md)** — write one hypothesis or task as a
  self-contained contract card under `projects/<project>/cards/`, validated by
  `probe/scripts/check_readiness.py`, so a fresh Claude or Codex session can
  execute it from the card alone. Install by symlink, as with `probe/`:
  `ln -s "$PWD/skills/radd-hypo" ~/.claude/skills/radd-hypo`.

- **[radd-task](radd-task/SKILL.md)** — capture one unit of work as a job card in
  a project's `jobs` column, with the real submit commands and a `probe-status`
  fence tracking its artifacts and SLURM jobs. Triggered by a prompt starting
  `radd-task:`. Use `radd-hypo` instead when the request is really a question.

- **[extend-workbench](extend-workbench/SKILL.md)** — how any agent adds a project,
  card, notebook, host config or lesson to a workbench as a PR that passes the
  workbench checks. Shipped so students' agents extend the repo without the maintainer.

- **[pr-review](pr-review/SKILL.md)** — review a PR and write exactly one recommendation
  (merge / close / needs-change) with evidence; the maintainer decides. Never merges.

(`resume-fleet.sh` stays in this repo — it's an operational fleet script, not a skill.)
