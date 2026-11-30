"""Verify the effective local subscription identities before running a managed panel."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time

CONFIG = Path.home() / ".local/share/dw-rloop/panel-account.json"


def expected():
    return json.loads(CONFIG.read_text())["email"] if CONFIG.exists() else None


def login_environment():
    env = os.environ.copy()
    for key in ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY",
                "OPENAI_API_KEY", "CODEX_API_KEY", "CLAUDE_CONFIG_DIR", "CODEX_HOME",
                "ANTHROPIC_BASE_URL", "OPENAI_BASE_URL", "CLAUDE_CODE_USE_BEDROCK",
                "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY"):
        env.pop(key, None)
    paths = [str(Path.home() / ".local/bin"), "/opt/homebrew/bin", *os.get_exec_path(env)]
    env["PATH"] = os.pathsep.join(dict.fromkeys(paths))
    return env


def codex_account(env):
    proc = subprocess.Popen(["codex", "app-server"], env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    buffer = b""
    deadline = time.monotonic() + 8
    try:
        for ident, (method, params) in enumerate([
                ("initialize", {"clientInfo": {"name": "rdash", "version": "1"}}),
                ("account/read", {"refreshToken": False})]):
            proc.stdin.write(json.dumps(dict(id=ident, method=method, params=params)).encode() + b"\n")
            proc.stdin.flush()
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError("account read timed out")
                if b"\n" not in buffer:
                    if not select.select([proc.stdout], [], [], max(0, deadline - time.monotonic()))[0]:
                        raise TimeoutError("account read timed out")
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        raise ValueError("account read ended early")
                    buffer += chunk
                    continue
                line, buffer = buffer.split(b"\n", 1)
                message = json.loads(line)
                if message.get("id") == ident:
                    result = message["result"]
                    break
        account = result.get("account") or {}
        return account.get("email") if account.get("type") == "chatgpt" else None
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
        proc.stdout.close()


def matches(provider, email, env):
    try:
        if provider == "codex":
            identity = codex_account(env)
        else:
            reply = subprocess.run(["claude", "auth", "status", "--json"], cwd=Path.home(),
                                   stdin=subprocess.DEVNULL, env=env, capture_output=True, text=True,
                                   timeout=8, check=True)
            data = json.loads(reply.stdout)
            identity = data.get("email") if data.get("loggedIn") and data.get("authMethod") == "claude.ai" else None
        return bool(identity and identity.casefold() == email.casefold())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return False


if __name__ == "__main__":
    email = expected()
    sys.exit(0 if email and all(matches(p, email, login_environment()) for p in ("claude", "codex")) else 1)
