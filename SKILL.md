---
name: rdash
description: Drive routine research tasks and dw-os workflow reviews, inspect their records, or run a specified authorized step.
---

# rdash

## Choose the workspace

Start with the decision the user wants to make. A named project, review or previous handoff identifies the owner. The current checkout can help resolve an unnamed task. The location of the installed skill or an available worker does not establish ownership.

- **Research project.** Open the project's existing question, focus or card under its team's `projects/`. Use that workbench's `CLAUDE.md` and team-specific `skills/rdash/SKILL.md` for status, writer locks and authorized job submission. Inspect the existing receipt before a retry.
- **Design of dw-os itself.** Open `workflow/README.md` in the dw-os checkout and find the matching design or dated review. Use that record for status, decisions and the next step. For example, a question about the quality of daily KB intake belongs in the workflow review. The selector, source data and implementation tests belong in the KB checkout.

If a request spans both, give each decision to its owner and link the records. A project can cite a KB method while keeping its scientific verdict in its own notebook. A status request reads the existing record. For a named step with known inputs and evaluator, run the requested authorized action directly.

Use [rdash-full](skills/rdash-full/SKILL.md) when an objective needs an experiment or competing explanations need a discriminating test. Carry the selected workspace and record into that handoff. For a daytime research-lane check-in, surface the highest-priority outstanding decision and record the answer under the card's normal writer lock.

Use [rdash-literature](skills/rdash-literature/SKILL.md) when a card's next experiment depends on outside evidence or when collecting a literature report for its owner.

On dw-os the current daytime question is in `~/reflect/bc/rloop-feedback.md` on g02 or `~/reflect/msi/rloop-feedback.md` on hebb. Check its timestamp and the current board before asking. A personal g02 check-in also reads `~/.local/state/dw-rloop/check-in.md` for a public methods decision. Use the fleet’s `choose ID A|B|C|park` for a public decision. Private answers go to the owning focus or card.
