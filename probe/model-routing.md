# Model routing for a research decision

| Task | Default | Hand back |
|---|---|---|
| Watch a card, meter usage, deduplicate, compute a metric or apply a frozen gate | Python, Git, rdash and the evaluator | IDs, counts, budget, next eligible step |
| Extract a specific fact that needs semantic reading | Use the existing evidence artifact first. If a model is needed, use the lane's low-cost reader, e.g. Haiku at low effort. | File/row citation and uncertainty |
| Select a hard experiment or interpret a result with competing explanations | GPT-6.2 Astra audits baseline and controls. Claude Fable proposes a mechanism and a discriminating test. Gemini 4 Neon looks for a missing control or alternative mechanism. Use high effort on the small packet. The owner can assign deeper reasoning to one unresolved question within quota. | Three independent returns and one chosen test, or the missing observation |
| Implement a frozen change or review existing code | Use the configured ccc-duet Claude/Codex pairing for new code. For a prepared implementation, reuse its artifacts and run the outstanding independent code or launch review. | Tested revision and reviewer verdict |

**Spend on a decision.** A deterministic result that already selects a preregistered branch needs zero scientific model calls. For a hard choice give the three providers the same compact evidence and different assignments, blind to each other's answers. One owner synthesizes the returns as the actual plan/interpretation. Reuse this work in the card rather than paying for a second unconstrained planning session. Capacity reserved for interactive work and the lane's breaker still apply. A solo return is raw work while the second provider is held. Model agreement does not settle an empirical question.

**Run the panel.** From the rdash tooling checkout use the helper below. The packet contains the project decision, source revision, baseline on the proposed split, IDs for a few failures, constraints, and prior ruled-out explanations. If a KB method changes the test, add one source and its predicted effect. Use excerpts approved for every selected provider. Keep the whole packet under 16 KiB. Provider calls request at most 180 words each. This bounds input and asks for concise output. The lane's account limits govern spend.

**Gate in an interactive session.** A lane driver supplies the quota gate. An interactive session on the PI's own accounts writes it: `python3 probe/scripts/agy_quota.py` decides Neon; write `{"at": <now, ISO with timezone>, "go": true, "agents": {"codex": {"usable": true}, "claude": {"usable": true}}, "note": "interactive <host> <date>"}` for Astra and Fable unless the user has said those accounts are held. The gate expires after 10 minutes, so write it right before the run.

```sh
python3 probe/scripts/probe_panel.py "$packet" "$iteration/panel" --gate "$gate"
```

Supply the existing lane meter's fresh quota decision JSON with timezone-aware `at`, `go` and per-provider `agents.<provider>.usable`. On dw-os, `workflow/tools/usage/usage_meter.py gate --no-probe --json` reads the last measurement. The helper checks each provider immediately before calling it. Keep the host's existing lock and breaker around the activation. An authorized operator may select account-specific model IDs with `--claude-model` or `--codex-model`.

The default panel pins `gpt-6.2-astra`, `fable` and `gemini-4-neon-high`. For a lane gate without a Gemini entry, the runner reads the local Antigravity CLI’s `/usage` baseline windows and reserves 30 weekly and 20 short-window percentage points. An explicit lane hold still applies. On a managed lane, the installed account policy verifies Claude and OpenAI subscription identities for new calls. Use the local Antigravity login for Neon. A fleet handling a public packet may use its designated shared-account relay when the local CLI needs sign-in and the packet is cleared for every destination. On g02, `python3 probe/scripts/agy_quota.py` emits a Gemini-only gate for adding Neon to a previously cached pair. Current model metadata, token usage and the exact packet hash are available in the response artifacts. [Antigravity headless reference](https://antigravity.google/docs/cli/headless/)

A repeated tick reuses the same provider/model/prompt result. Exit 3 identifies an incomplete panel. Preserve completed returns while a provider, quota or route is unavailable. Investigate an interrupted, potentially billed request before using `--retry-failed <provider>`. When providers disagree, record which observation distinguishes their explanations. The frozen evaluator establishes whether the chosen experiment succeeded.
