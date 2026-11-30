---
name: rdash
description: Inspect a workbench, create or update a straightforward task, run an authorized named step, or collect an existing job's receipt.
---

# rdash

Resolve the owning workbench and use its team-specific `skills/rdash/SKILL.md` for status, card authoring, locks and the authorized submission route. Inspect an existing receipt before considering a retry. A named job with known inputs, evaluator and next action stays on this path. Use ordinary commands for checks and arithmetic. Run the requested authorized step without a planning panel.

Use [rdash-full](skills/rdash-full/SKILL.md) when the user asks for end-to-end research, a new experiment has to be selected, or the evidence leaves rival explanations unresolved. An explicitly requested scientific objective in an existing `/rdash` conversation can delegate there directly. During daylight, surface the highest-priority outstanding decision for the active lane when the user checks in. Record an answer under the card's normal writer lock.

On dw-os the current daytime question is in `~/reflect/bc/rloop-feedback.md` on g02 or `~/reflect/msi/rloop-feedback.md` on hebb. Check its timestamp and the current board before asking. A personal g02 check-in also reads `~/.local/state/dw-rloop/check-in.md` for a public methods decision. Use the fleet’s `choose ID A|B|C|park` for a public decision. Private answers go to the owning focus or card.
