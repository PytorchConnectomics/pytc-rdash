"""Read bounded local controller mirrors. Paths come only from the operator's private cache."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .safety import resolve_within


def read_object(path, limit=65536):
    if not path.is_file():
        raise ValueError("missing record")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("oversized record")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    return data


def _stamp(path):
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")


def _training(root, path, state):
    phase = state["phase"]
    status = {"placing": "queued", "pending": "queued", "placement_failed": "failed",
              "verified": "cleanup", "failed": "cleanup"}.get(phase, phase)
    if phase == "clean":
        status = {0: "completed", None: "unknown"}.get(state.get("exit_code"), "failed")
    result = dict(status=status, stage="training", heartbeat=_stamp(path))
    if phase != "running":
        return result
    probe = resolve_within(root, "mirror", "probe.json")
    if probe.is_file():
        config = read_object(probe)
        result["total"] = config["max_steps"]
        if type(result["total"]) is not int or result["total"] < 1:
            raise ValueError("invalid step limit")
        if "device" in config:
            result["machine"] = config["device"]
    progress = resolve_within(root, "mirror", "progress.jsonl")
    if not progress.is_file():
        result["status"] = "starting"
        return result
    with progress.open("rb") as stream:
        stream.seek(max(0, os.fstat(stream.fileno()).st_size - 65536))
        lines = stream.read(65536).splitlines()
    if not lines:
        raise ValueError("no progress")
    last = json.loads(lines[-1])
    step = result["completed"] = last["step"]
    result["heartbeat"] = _stamp(progress)
    rate, batch = last.get("examples_per_second"), last.get("batch")
    if (type(rate) in (float, int) and 0 < rate < 10**12 and type(batch) is int
            and 0 < batch < 10**9 and "total" in result and 0 < step < result["total"]):
        result["eta_seconds"] = round((result["total"] - step) * batch / rate)
    return result


def observe(root, run_id):
    """Return allowlisted operational fields plus a separate optional cost record."""
    if not isinstance(root, str) or not Path(root).is_absolute():
        raise ValueError("local absolute paths only")
    root = resolve_within(Path(root).anchor, root)
    report = resolve_within(root, "reports", "cost.json")
    costs = read_object(report) if report.is_file() else None
    standalone = resolve_within(root, "state.json")
    if standalone.is_file():
        request = resolve_within(root, "request.json")
        if request.is_file() and read_object(request).get("run", run_id) != run_id:
            raise ValueError("controller run id mismatch")
        return _training(root, standalone, read_object(standalone, 4 << 20)), costs
    path = resolve_within(root, "control", "state.json")
    if not path.is_file():
        path = resolve_within(root, "reports", "summary.json")
    if not path.is_file() and costs:
        return {}, costs
    data = read_object(path, 8 << 20)
    if data.get("run_id", run_id) != run_id:
        raise ValueError("ledger run id mismatch")
    tasks = data["tasks"]
    if not isinstance(tasks, dict) or not all(isinstance(t, dict) for t in tasks.values()):
        raise ValueError("invalid task ledger")
    active = {key.split("/")[0] for key, t in tasks.items() if t.get("active_attempt")}
    status = {"succeeded": "completed", "canceled": "cancelled",
              "active": "running" if active else "queued"}.get(data["run_state"], data["run_state"])
    if data.get("cleanup_pending"):
        status = "cleanup"
    stage = {"train": "training", "infer": "inference", "decode": "decoding"}
    result = dict(status=status, heartbeat=_stamp(path), total=len(tasks),
                  completed=sum(t.get("state") == "succeeded" for t in tasks.values()),
                  stage=" + ".join(stage.get(k, k) for k in sorted(active)) or "pipeline")
    if data.get("label") in ("synthetic", "simulated", "smoke"):
        result["machine"] = data["label"]
    return result, costs
