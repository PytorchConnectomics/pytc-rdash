"""Exercise the actual panel entry point, substituting local providers only."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/probe_panel.py"
STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
if name == "codex" and "app-server" in sys.argv:
    for line in sys.stdin:
        request = json.loads(line)
        account = {"email": os.environ.get("STUB_LOGIN"), "type": "chatgpt"}
        result = {"account": account} if request["method"] == "account/read" else {}
        print(json.dumps({"id": request["id"], "result": result}), flush=True)
    sys.exit(0)
if name == "claude" and "auth" in sys.argv:
    print(json.dumps({"email": os.environ.get("STUB_LOGIN"), "loggedIn": True, "authMethod": "claude.ai"}))
    sys.exit(0)
if os.getenv("STUB_LOGIN"):
    if name == "agy" and sys.platform == "linux":
        assert "SSH_CONNECTION" not in os.environ
    if name in ("codex", "claude"):
        assert "CLAUDE_CODE_OAUTH_TOKEN" not in os.environ and "OPENAI_API_KEY" not in os.environ
text = sys.argv[-1] if name == "agy" else sys.stdin.read()
if text == "/usage":
    print("Gemini Models\\tWeekly Limit Remaining\\t100%\\t2099-01-01T00:00:00Z")
    print("Gemini Models\\tFive Hour Limit Remaining\\t100%\\t2099-01-01T00:00:00Z")
    sys.exit(0)
assert "E1" in text
with open(os.environ["CALLS"], "a") as log:
    print(name, file=log)
if os.getenv("FAIL") == name:
    sys.exit(1)
if name == "claude":
    print(json.dumps({"result": "Claude evidence E1", "usage": {"input_tokens": 10}}))
elif name == "codex":
    Path(sys.argv[sys.argv.index("-o") + 1]).write_text("Codex evidence E1")
    print(json.dumps({"type":"turn.completed","usage":{"input_tokens":10}}))
else:
    print(json.dumps({"status":"SUCCESS","response":"Third perspective E1","usage":{"total_tokens":37}}))
'''


class PanelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("claude", "codex", "agy"):
            binary = self.root / name
            binary.write_text(STUB)
            binary.chmod(0o755)
        self.calls = self.root / "calls"
        self.calls.touch()
        self.packet = self.root / "packet.md"
        self.packet.write_text("E1: frozen baseline")
        self.out = self.root / "outputs"
        self.gate = self.root / "gate.json"
        self.set_gate()

    def set_gate(self, *providers, go=True, age=0):
        stamp = datetime.now(timezone.utc) - timedelta(seconds=age)
        self.gate.write_text(json.dumps({"go": go, "at": stamp.isoformat(),
                             "agents": {p: {"usable": True} for p in providers}}))

    def invoke(self, *options, fail="", **overrides):
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"],
                   HOME=str(self.root), CALLS=str(self.calls), FAIL=fail)
        env.update(overrides)
        return subprocess.run([sys.executable, str(SCRIPT), str(self.packet), str(self.out),
                               "--gate", str(self.gate), *options], env=env, capture_output=True,
                              text=True, timeout=10)

    def test_managed_host_uses_the_local_logins_and_rechecks_held_providers(self):
        profile = self.root / ".local/share/dw-rloop/panel-account.json"
        profile.parent.mkdir(parents=True)
        profile.write_text(json.dumps({"email": "owner@example.org"}))
        self.set_gate("claude", "codex")
        remote = {"SSH_CONNECTION": "test", "CLAUDE_CODE_OAUTH_TOKEN": "unused", "OPENAI_API_KEY": "unused"}
        self.assertEqual(self.invoke(STUB_LOGIN="other@example.org", **remote).returncode, 3)
        self.assertEqual(self.calls.read_text().splitlines(), ["agy"])
        self.assertFalse(list(self.out.glob("*.attempt")))
        self.assertEqual(self.invoke(STUB_LOGIN="owner@example.org", **remote).returncode, 0)
        self.assertCountEqual(self.calls.read_text().splitlines(), ["agy", "codex", "claude"])

    def test_resumes_only_missing_provider_and_reuses_pair_for_third(self):
        self.set_gate("claude", "codex", "antigravity")
        self.assertEqual(self.invoke(fail="claude").returncode, 3)
        self.assertEqual(self.invoke().returncode, 3)
        self.assertEqual(self.invoke("--retry-failed", "claude").returncode, 0)
        self.set_gate(go=False)
        self.assertEqual(self.invoke().returncode, 0)
        self.assertCountEqual(self.calls.read_text().splitlines(), ["claude", "codex", "claude", "agy"])
        rows = [json.loads(p.read_text()) for p in self.out.glob("*.json")]
        self.assertEqual(len({r["packet"] for r in rows}), 1)
        self.assertTrue(all(r["answer"] and r["request"] for r in rows))
        self.assertEqual(next(r["usage"] for r in rows if r["provider"] == "codex")["input_tokens"], 10)

    def test_unchanged_concurrent_ticks_then_new_evidence(self):
        self.set_gate("claude", "codex")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.invoke(), (0, 1)))
        self.assertTrue(all(p.returncode == 0 for p in results))
        self.assertCountEqual(self.calls.read_text().splitlines(), ["claude", "codex", "agy"])
        self.packet.write_text("E1: amended baseline")
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(len(list(self.out.glob("*.json"))), 6)

    def test_gate_and_packet_limits_prevent_calls(self):
        self.set_gate("codex", "claude", go=False)
        self.assertEqual(self.invoke().returncode, 3)
        self.set_gate("codex", "claude", age=700)
        self.assertEqual(self.invoke().returncode, 3)
        self.packet.write_text("E1" * 9000)
        self.assertEqual(self.invoke().returncode, 2)
        self.assertEqual(self.calls.read_text(), "")
