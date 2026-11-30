"""Read Antigravity's non-generative /usage report for the Gemini pool."""
from datetime import datetime, timezone
import json
import math
import os
import shutil
from pathlib import Path
import subprocess
import sys

import panel_accounts

MODEL = "gemini-4-neon-high"


def cli_environment(env=None):
    env = dict(os.environ if env is None else env)
    if sys.platform == "linux" and panel_accounts.expected():
        # On hebb, agy selects a different login store when it detects an SSH session.
        # Both quota checks and model calls use the local user's signed-in session.
        for name in ("SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY", "SSH_AUTH_SOCK"):
            env.pop(name, None)
    return env


def binary(env):
    return shutil.which("agy", path=env.get("PATH")) or str(Path.home() / ".local/bin/agy")


def parse(report, now):
    windows = {}
    for line in report.splitlines():
        parts = line.split("\t")
        if len(parts) != 4 or parts[0] != "Gemini Models":
            continue
        name = {"Weekly Limit Remaining": "weekly", "Five Hour Limit Remaining": "short"}.get(parts[1])
        if not name or not parts[2].endswith("%"):
            continue
        remaining = float(parts[2][:-1])
        reset = datetime.fromisoformat(parts[3].replace("Z", "+00:00"))
        if not math.isfinite(remaining) or not 0 <= remaining <= 100 or reset <= now:
            continue
        windows[name] = {"remaining_pp": remaining, "resets": reset.isoformat()}
    # Keep the same interactive reserves as autonomous Claude work.
    usable = (windows.get("weekly", {}).get("remaining_pp", 0) > 30
              and windows.get("short", {}).get("remaining_pp", 0) > 20)
    return {"usable": usable, "windows": windows,
            "reason": ("available" if usable else "quota-reserve") if len(windows) == 2 else "unreadable"}


def gate():
    now = datetime.now(timezone.utc)
    try:
        env = cli_environment()
        cli = subprocess.run([binary(env), "--print", "/usage"], env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=15)
        if cli.returncode:
            message = (cli.stdout + cli.stderr).lower()
            login = any(s in message for s in ("authentication required", "please sign in", "not logged in"))
            entry = {"usable": False, "windows": {}, "reason": "login-required" if login else "unreadable"}
        else:
            entry = parse(cli.stdout, now)
    except FileNotFoundError:
        entry = {"usable": False, "windows": {}, "reason": "cli-missing"}
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        entry = {"usable": False, "windows": {}, "reason": "unreadable"}
    return {"at": now.isoformat(), "go": entry["usable"], "agents": {"antigravity": entry}}


if __name__ == "__main__":
    print(json.dumps(gate()))
