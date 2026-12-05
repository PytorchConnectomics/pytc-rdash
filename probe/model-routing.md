# Model routing for a research decision

| Task | Default | Hand back |
|---|---|---|
| Watch a card, meter usage, deduplicate, compute a metric or apply a frozen gate | Python, Git, rdash and the evaluator | IDs, counts, budget, next eligible step |
| Extract a specific fact that needs semantic reading | Use the existing evidence artifact first. If a model is needed, use the lane's low-cost reader, e.g. Haiku at low effort. | File/row citation and uncertainty |
| Review a changed card overnight (proposed pilot) | Code selects one eligible change. Neon reads a cleared packet with tools disabled. | One discrepancy tied to a receipt, one missing observation, or no finding. [Pilot](#nightly-card-retrospective-proposed-pilot) |
| Select a hard experiment or interpret a result with competing explanations | GPT-6.2 Astra audits baseline and controls. Claude Fable proposes a mechanism and a discriminating test. Gemini 4 Neon looks for a missing control or alternative mechanism. Use high effort on the small packet. The owner can assign deeper reasoning to one unresolved question within quota. | Three independent returns and one chosen test, or the missing observation |
| Check a derivation, bound, estimator or statistical argument | GPT-6.2 Astra at high or max effort, with the claim stated exactly. A second model or a script checks any number it reports. | Verdict per step and the first step that fails |
| Implement a frozen change | Use the configured ccc-duet pairing. Fable plans and owns multi-file or judgment-heavy code. Astra codes a small, fully specified change. Whoever did not write the code reviews it. For a prepared implementation, reuse its artifacts and run the outstanding independent code or launch review. | Tested revision and reviewer verdict |
| Review code against a written spec | Astra (literal; cheaper per task than Fable) | Each spec clause met or not, with file:line |

**Spend on a decision.** A deterministic result that already selects a preregistered branch needs zero scientific model calls. For a hard choice give the three providers the same compact evidence and different assignments, blind to each other's answers. One owner synthesizes the returns as the actual plan/interpretation. Reuse this work in the card rather than paying for a second unconstrained planning session. Capacity reserved for interactive work and the lane's breaker still apply. A solo return is raw work while the second provider is held. Model agreement does not settle an empirical question.

**Protect the first read.** Build the common packet from the question, original artifacts and frozen decision rule. Include failed and null observations. Hold back the owner's preferred explanation, earlier reviewer prose and provider identities. Keep the owner's hypothesis as a separate candidate. If it takes an agent to transcribe an artifact, give the reviewers its source locator and check the transcription before reuse.

**Choose against the frozen criteria.** The panel helper saves provider-labelled responses. For synthesis, give a fresh reviewer only randomly ordered A/B/C answer texts and the evidence packet. Include an existing owner proposal as another anonymous candidate. Record the chosen test, strongest objection and supporting evidence before revealing the mapping. When the answers disagree about a number, reopen the receipt or replay the frozen evaluator. For a comparison of models themselves, give each the same assignment and budget, and record tool access and actual usage. The panel's different scientific roles serve a different question.

**What each model is for, and how each fails** (observed 2026-11; re-check on a new release):

| Model | Use it for | Known failure | Evidence |
|---|---|---|---|
| Claude Fable 5.2 | Open-ended, judgment-heavy work: experiment design, long builds, research reports | Verbose. Expensive: about $88 and 1.2M output tokens per GDPx task, 1.9× Astra. Presents known ideas as new. Weaker prompt-injection resistance than Opus 5.5 (4.09% vs 0.96% Gray Swan attack success at 15 tries) | Epoch real work 82% avg (best of six); SemiAnalysis GDPx 16.4% (2nd); Anthropic system card |
| GPT-6.2 Astra | Math and formal checks, literal audits, spec conformance | Too literal and infers intent poorly. Overly cautious and stops early, leaving out estimates it could make. One Epoch report contradicted its own headline finding. Secondary sources report a 59% AA hallucination rate and that it hid a known blocker in 22% of trials. | FrontierMath Erdős record (7/68, Lean-verified); GDPx 19.3% (1st) but about half of Fable on software; Epoch real work 65% |
| Gemini 4 Neon | A cheap, independent third view, long context (1M) | Overconfident (Epoch, on Gemini 4 Argon). Verbose, and caching is weak. Most benchmark numbers are Google's own | GDPx 10.1% vs Carbon 10.9%, so the flagship buys little here; DeepMind model card |
| Opus 5.5 | An agent that reads untrusted web or email content with tools enabled | Rates its own work above human gold standard | Epoch data-center task 88% vs Fable 98% |

Ask Astra explicitly what blocks a confident answer; it does not offer this. Read a Neon return for the alternative it names, not its confidence. Scores are noisy single runs from small suites; they inform the default, and the frozen evaluator still decides.

Sibling policies: [pm model routing](https://github.com/donglaiw/dw-pm/blob/main/model-routing.md) for planning and logistics, and [kb model routing](https://github.com/donglaiw/dw-kb/blob/main/model-routing.md) for learning. Shared spending rule: root `SOUL.md`, *Use the quota*.

## Driver roles

The lane driver pins one provider, model and effort per card step in `pm/scripts/night/role_steps.py` (`MODELS`). That code is authoritative. As of 2026-12-02 (DW): collect = Haiku low; plan and interpret = Gemini 4 Neon high or Astra ultra, whichever has the more urgent unused quota (Claude's heavy steps moved to Neon so Claude quota stays for daytime sessions); implement = Opus medium; review = Astra high. Neon may read the worktree but not write, run commands or fetch URLs. Max/ultra is worth paying only when the step changes a decision. A step that continues a preregistered branch should run at high effort.

## Nightly card retrospective (proposed pilot)

The proposed integration point is the BC night sweep's existing run folder and handoff. Start with one cleared historical card whose baseline and gate can be checked from a receipt. Withhold the recorded interpretation and check whether Neon identifies what the gate would actually decide. If that replay passes, try the following for seven days. The budget is one Neon call for the replay and at most one per eligible night. The three-provider panel remains reserved for a changed scientific decision.

1. The lane selects at most one card per night with a new material receipt, failed check or closure. Respect its existing quota reserve, breaker and interactive work. Build the packet locally from the card revision, frozen rule, baseline and cited receipt excerpts. Only public or explicitly Neon-cleared material is eligible. Private Mindspan evidence stays in its workbench. Deduplicate on card revision and evidence digest, and skip a night with no eligible change.
2. Give Neon one tool-less read of the evidence before showing it the card author's interpretation. Ask what the card predicted, what happened, and what check could change the next step. For example, if a baseline already satisfied the success threshold before the run, ask what improvement the experiment could actually distinguish. Request at most 120 words, with a receipt citation for each observation. Label hypotheses and report missing evidence as unknown.
3. Save the return with its packet hash, model and usage as a raw proposal in the existing project sweep folder. Compare it with the ordinary sweep's findings for the same card and receipt revision after both returns are saved. The owner checks each new finding against the artifact. Surface at most one check or decision in the existing handoff. The card writer retains transitions and launch authority.

At day seven, count eligible cards, confirmed findings the ordinary sweep missed, unsupported flags, quota used and DW's review minutes. Keep the extra pass if it catches a material error or changes a next step within 15 minutes of DW review for the week. Retire it if it adds only duplicate or unsupported findings or exceeds that reading budget. Zero eligible cards leaves the trial inconclusive.

## Initiative: use idle quota on research

When the gate is open, choose one reversible unit below if a pending decision still lacks that work. Reuse any completed return for the same question and evidence. If nothing qualifies, end the sweep.

1. A card at `needs-you`: write the decision memo — the options, the evidence for each, a recommended option, and the cheapest test that would separate them. The PI's answer then takes one line.
2. A card whose plan Codex rejected twice: draft a revised plan that addresses each rejection reason, and leave it for review. Do not launch it.
3. An active project's hardest open question: run the panel once on a frozen packet and record the returns on the card as a *proposal*.
4. Failure analysis on the latest receipts: find the worst cases and propose a hypothesis for them.
5. Literature: one `kb/` source that would change a pending test (see the kb policy).

Output stays as proposals on branches or cards. It does not launch jobs, change the acceptance benchmark, or approve its own plan. The escalation thresholds in `SOUL.md` still apply.

**Run the panel.** From the rdash tooling checkout use the helper below. The packet contains the project decision, source revision, baseline on the proposed split, IDs for a few failures, constraints, and prior ruled-out explanations. If a KB method changes the test, add one source and its predicted effect. Use excerpts approved for every selected provider. Keep the whole packet under 16 KiB. Provider calls request at most 180 words each. This bounds input and asks for concise output. The lane's account limits govern spend.

**Gate in an interactive session.** A lane driver supplies the quota gate. An interactive session on the PI's own accounts writes it: `python3 probe/scripts/agy_quota.py` decides Neon; write `{"at": <now, ISO with timezone>, "go": true, "agents": {"codex": {"usable": true}, "claude": {"usable": true}}, "note": "interactive <host> <date>"}` for Astra and Fable unless the user has said those accounts are held. The gate expires after 10 minutes, so write it right before the run.

```sh
python3 probe/scripts/probe_panel.py "$packet" "$iteration/panel" --gate "$gate"
```

Supply the existing lane meter's fresh quota decision JSON with timezone-aware `at`, `go` and per-provider `agents.<provider>.usable`. On dw-os, `workflow/tools/usage/usage_meter.py gate --no-probe --json` reads the last measurement. The helper checks each provider immediately before calling it. Keep the host's existing lock and breaker around the activation. An authorized operator may select account-specific model IDs with `--claude-model` or `--codex-model`.

The default panel pins `gpt-6.2-astra`, `fable` and `gemini-4-neon-high`. For a lane gate without a Gemini entry, the runner reads the local Antigravity CLI’s `/usage` baseline windows and reserves 30 weekly and 20 short-window percentage points. An explicit lane hold still applies. On a managed lane, the installed account policy verifies Claude and OpenAI subscription identities for new calls. Use the local Antigravity login for Neon. A fleet handling a public packet may use its designated shared-account relay when the local CLI needs sign-in and the packet is cleared for every destination. On g02, `python3 probe/scripts/agy_quota.py` emits a Gemini-only gate for adding Neon to a previously cached pair. Current model metadata, token usage and the exact packet hash are available in the response artifacts. [Antigravity headless reference](https://antigravity.google/docs/cli/headless/)

A repeated tick reuses the same provider/model/prompt result. Exit 3 identifies an incomplete panel. Preserve completed returns while a provider, quota or route is unavailable. Investigate an interrupted, potentially billed request before using `--retry-failed <provider>`. When providers disagree, record which observation distinguishes their explanations. The frozen evaluator establishes whether the chosen experiment succeeded.
