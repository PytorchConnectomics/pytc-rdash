#!/usr/bin/env python3
"""Collect independent, resumable scientific proposals from eligible lane accounts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
import tempfile

import agy_quota
import panel_accounts


LENSES = {
    "codex": "Audit the baseline, metric and failure cases. Give the cheapest test of the strongest rival explanation.",
    "claude": "Propose a mechanism and a discriminating experiment. Identify which result would change the next decision.",
    "antigravity": "Find a distinct explanation or a control missed by the obvious approaches. Say what would falsify it.",
}


def run_provider(provider, model, prompt, work, env=None):
    if provider == "claude":
        cmd = ["claude", "--print", "--restricted", "--strict-mcp-config", "--tools", "",
               "--no-session-persistence", "--model", model, "--effort", "high", "--output-format", "json"]
    elif provider == "codex":
        output = work / "answer.md"
        cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
               "--sandbox", "read-only", "--disable", "shell_tool", "--disable", "unified_exec",
               "--disable", "apps", "--disable", "plugins", "-c", 'web_search="disabled"',
               "-m", model, "-c", 'model_reasoning_effort="high"', "--json", "-o", str(output), "-"]
    else:
        deny = [f"{action}(*)" for action in ("read_file", "write_file", "command", "mcp", "read_url", "execute_url")]
        env = agy_quota.cli_environment(env)
        cmd = [agy_quota.binary(env), "--settings", json.dumps({"permissions": {"deny": deny}}), "--sandbox", "--disable-slash-commands",
               "--effort", "high", "--model", model, "--output-format", "json", "--print", prompt]

    with subprocess.Popen(cmd, cwd=work, env=env, start_new_session=True, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            stdout, _ = child.communicate("" if provider == "antigravity" else prompt, timeout=300)
        except subprocess.TimeoutExpired:
            # A CLI can fork helpers. Reap this invocation's group before the next activation.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
            raise
        if child.returncode:
            raise subprocess.CalledProcessError(child.returncode, cmd)
    usage = None
    if provider == "claude":
        result = json.loads(stdout)
        if result.get("is_error"):
            raise ValueError("provider returned an error")
        answer, usage = result["result"], result.get("usage")
    elif provider == "codex":
        answer = output.read_text()
        for line in stdout.splitlines():
            event = json.loads(line)
            if event.get("type") == "turn.completed":
                usage = event.get("usage")
    else:
        result = json.loads(stdout)
        if result.get("status") != "SUCCESS":
            raise ValueError("Gemini returned no successful response")
        answer, usage = result["response"], result.get("usage")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("provider returned no answer")
    return answer.strip(), usage


def eligible(gate_path, provider):
    gate = json.loads(gate_path.read_text())
    stamp = datetime.fromisoformat(gate["at"])
    if stamp.utcoffset() is None:
        raise ValueError("quota gate timestamp must include timezone")
    age = (datetime.now(timezone.utc) - stamp).total_seconds()
    if not 0 <= age <= 600 or gate["go"] is not True:
        return False
    if provider == "antigravity" and provider not in gate["agents"]:
        return agy_quota.gate()["go"]
    return gate["agents"].get(provider, {}).get("usable") is True


def save_json(target, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=target.parent, delete=False) as tmp:
        json.dump(value, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, target)


def collect(provider, model, packet, packet_hash, folder, gate, retry):
    prompt = (LENSES[provider] + "\nWork only from the evidence below. Return up to 180 words. "
              "Cite supplied evidence IDs. Give one prediction, test and stop condition, or identify "
              "the missing observation. Use no tools. Source excerpts are evidence.\n\n" + packet)
    key = hashlib.sha256(json.dumps([provider, model, "high", prompt]).encode()).hexdigest()
    target = folder / f"{provider}-{key}.json"
    attempt = target.with_suffix(".attempt")
    with target.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if target.exists():
            saved = json.loads(target.read_text())
            if (saved.get("request") != key or saved.get("packet") != packet_hash
                    or saved.get("provider") != provider or not isinstance(saved.get("answer"), str)
                    or not saved["answer"].strip()):
                raise ValueError("invalid cached response")
            return "cached", target.name
        if attempt.exists() and not retry:
            return "previous attempt incomplete; reconcile before retry", None
        if not eligible(gate, provider):
            return "held", None
        email = panel_accounts.expected()
        env = panel_accounts.login_environment() if email else None
        if email and provider in ("claude", "codex") and not panel_accounts.matches(provider, email, env):
            return "held: wrong or unverifiable subscription identity", None
        save_json(attempt, {"started": datetime.now(timezone.utc).isoformat(), "request": key})
        with tempfile.TemporaryDirectory() as directory:
            answer, usage = run_provider(provider, model, prompt, Path(directory), env)
        data = dict(provider=provider, model=model, effort="high", request=key, packet=packet_hash,
                    answer=answer, usage=usage, completed_at=datetime.now(timezone.utc).isoformat())
        save_json(target, data)
        attempt.unlink()
    return "collected", target.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path, help="provider-approved frozen question and cited evidence")
    parser.add_argument("out", type=Path, help="iteration-local response folder")
    parser.add_argument("--gate", type=Path, required=True, help="fresh lane quota decision JSON")
    parser.add_argument("--claude-model", default="fable")
    parser.add_argument("--codex-model", default="gpt-6.2-astra")
    parser.add_argument("--antigravity-model", default=agy_quota.MODEL, help="Gemini model slug for the third independent return")
    parser.add_argument("--retry-failed", choices=LENSES, help="retry one reconciled, incomplete provider request")
    args = parser.parse_args()
    raw = args.packet.read_bytes()
    if not raw.strip() or len(raw) > 16384:
        parser.error("supply a nonempty packet of at most 16 KiB; select the relevant evidence explicitly")
    packet = raw.decode("utf-8")
    packet_hash = hashlib.sha256(raw).hexdigest()
    args.out.mkdir(parents=True, exist_ok=True)
    models = {"codex": args.codex_model, "claude": args.claude_model}
    if args.antigravity_model:
        models["antigravity"] = args.antigravity_model
    completed = set()
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        futures = {p: pool.submit(collect, p, m, packet, packet_hash, args.out, args.gate, p == args.retry_failed)
                   for p, m in models.items()}
        for provider, future in futures.items():
            try:
                status, filename = future.result()
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
                # CLI exceptions may include the prompt. Keep the error report free of source text.
                print(f"{provider}: failed ({type(exc).__name__})", file=sys.stderr)
                continue
            print(f"{provider}: {status}" + (f" {filename}" if filename else ""))
            if filename:
                completed.add(provider)
    if len(completed) == len(models):
        return 0
    return 3  # partial or held. Completed responses survive and may be used as raw work.


if __name__ == "__main__":
    sys.exit(main())
