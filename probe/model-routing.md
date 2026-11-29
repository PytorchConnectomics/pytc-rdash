# Model routing for a research decision

| Task | Default | Hand back |
|---|---|---|
| Watch a card, meter usage, deduplicate, compute a metric or apply a frozen gate | Python, Git, rdash and the evaluator | IDs, counts, budget, next eligible step |
| Extract a specific fact that needs semantic reading | Use the existing evidence artifact first. If a model is needed, use the lane's low-cost reader, e.g. Haiku at low effort. | File/row citation and uncertainty |
| Select a hard experiment or interpret a result with competing explanations | GPT-6.2 Astra audits baseline and controls. Claude Fable proposes a mechanism and a discriminating test. Use high effort on the small packet. The owner can assign deeper reasoning to one unresolved question within quota. | Two independent predictions and one chosen test, or the missing observation |
| A materially different third hypothesis could change that choice | Add Gemini via the lane's Antigravity account when model access, data permission and its budget are confirmed. Save the initial pair before revealing the third answer. | One alternative control and what would falsify it |
| Implement a frozen change or review existing code | Use the configured ccc-duet Claude/Codex pairing for new code. For a prepared implementation, reuse its artifacts and run the outstanding independent code or launch review. | Tested revision and reviewer verdict |

**Spend on a decision.** A deterministic result that already selects a preregistered branch needs zero scientific model calls. For a hard choice give both providers the same compact evidence and different assignments, blind to each other's answers. One owner synthesizes the returns as the actual plan/interpretation. Reuse this work in the card rather than paying for a second unconstrained planning session. Capacity reserved for interactive work and the lane's breaker still apply. A solo return is raw work while the second provider is held. Model agreement does not settle an empirical question.

**Run the panel.** From the rdash tooling checkout use the helper below. The packet contains the project decision, source revision, baseline on the proposed split, IDs for a few failures, constraints, and prior ruled-out explanations. If a KB method changes the test, add one source and its predicted effect. Use excerpts approved for every selected provider. Keep the whole packet under 16 KiB. Provider calls request at most 180 words each. This bounds input and asks for concise output. The lane's account limits govern spend.

```sh
python3 probe/scripts/probe_panel.py "$packet" "$iteration/panel" --gate "$gate"
```

Supply the existing lane meter's fresh quota decision JSON with timezone-aware `at`, `go` and per-provider `agents.<provider>.usable`. On dw-os, `workflow/tools/usage/usage_meter.py gate --no-probe --json` reads the last measurement. The helper checks each provider immediately before calling it. Keep the host's existing lock and breaker around the activation. An authorized operator may select account-specific model IDs with `--claude-model` or `--codex-model`.

For a third perspective, rerun against the same packet and output directory with `--antigravity-model <id-from-agy-models>` after the lane has an authenticated account and an eligibility reading for `antigravity`. The existing two-provider dw-os meter does not produce that reading. Leave the option off until the lane supplies it. A successful response is stored atomically with its provider, model, prompt hash, packet hash and reported usage when available. A repeated or concurrent tick reuses completed responses. An interrupted in-flight request may already have consumed tokens. Exit 3 means a requested provider was held or failed. The helper records an attempt before making a provider call. After reconciling a failed or interrupted attempt, use `--retry-failed <provider>` for that provider only.
