"""Read Antigravity's non-generative /usage report for the Gemini pool."""
from datetime import datetime, timezone
import json
import math
import subprocess

MODEL = "gemini-4-neon-high"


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
    return {"usable": usable, "windows": windows}


def gate():
    now = datetime.now(timezone.utc)
    try:
        cli = subprocess.run(["agy", "--print", "/usage"], capture_output=True, text=True,
                             timeout=15, check=True)
        entry = parse(cli.stdout, now)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        entry = {"usable": False, "windows": {}}
    return {"at": now.isoformat(), "go": entry["usable"], "agents": {"antigravity": entry}}


if __name__ == "__main__":
    print(json.dumps(gate()))
