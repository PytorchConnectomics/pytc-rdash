"""Read bounded local controller mirrors. Paths come only from the operator's private cache."""
import csv
import io
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

from .safety import Error, resolve_within

MAX_CURVE_POINTS = 200
CURVE_READ_LIMIT = 4 << 20
MAX_MIRROR_DEPTH = 6
MAX_MIRROR_ENTRIES = 500
EPOCH_LOSS_COLUMNS = ("train_loss_total_epoch", "train_loss_epoch", "loss_epoch")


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


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value) and -10**12 <= value <= 10**12


def _subsample(points, limit=MAX_CURVE_POINTS):
    """Deduplicate by step (latest wins) and downsample strictly without smoothing."""
    ordered = sorted(dict(points).items())
    if len(ordered) <= limit:
        return [[step, val] for step, val in ordered]
    last = len(ordered) - 1
    indices = sorted({0, last, *(round(i * last / (limit - 1)) for i in range(limit))})
    return [[ordered[i][0], ordered[i][1]] for i in indices]


def _find_metrics_csv(mirror):
    if not mirror.is_dir() or mirror.is_symlink():
        return None
    best = None
    seen = 0
    stack = [(mirror, 0)]
    while stack and seen < MAX_MIRROR_ENTRIES:
        directory, depth = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    seen += 1
                    if seen > MAX_MIRROR_ENTRIES:
                        break
                    if entry.is_symlink():
                        continue
                    if entry.is_file(follow_symlinks=False) and entry.name == "metrics.csv":
                        try:
                            path = resolve_within(mirror, Path(entry.path).relative_to(mirror))
                            mtime = entry.stat(follow_symlinks=False).st_mtime
                        except (OSError, Error, ValueError):
                            continue
                        if best is None or mtime > best[0]:
                            best = (mtime, path)
                    elif (depth < MAX_MIRROR_DEPTH and entry.name not in ("checkpoints", ".git")
                          and entry.is_dir(follow_symlinks=False)):
                        stack.append((Path(entry.path), depth + 1))
        except OSError:
            continue
    return best[1] if best is not None else None


def _parse_int_step(raw):
    if raw is None or not str(raw).strip():
        return None
    try:
        num = float(raw)
    except ValueError:
        return None
    if not math.isfinite(num) or num < 0 or num > 10**12 or not num.is_integer():
        return None
    return int(num)


def _read_csv_curve(path):
    try:
        if path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as stream:
            raw = stream.read(CURVE_READ_LIMIT + 1)
    except OSError:
        return None
    if len(raw) > CURVE_READ_LIMIT:
        return None
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8", "replace")))
    fields = reader.fieldnames or []
    metric = next((col for col in EPOCH_LOSS_COLUMNS if col in fields), None)
    if not metric:
        return None
    points = []
    for row in reader:
        text = (row.get(metric) or "").strip()
        if not text:
            continue
        try:
            val = float(text)
        except ValueError:
            continue
        if not _finite(val):
            continue
        step = _parse_int_step(row.get("step"))
        if step is None:
            step = _parse_int_step(row.get("epoch"))
        if step is not None:
            points.append((step, val))
    if not points:
        return None
    return dict(metric=metric, kind="epoch_mean", points=_subsample(points))


def _read_progress_curve(progress):
    try:
        if progress.is_symlink() or not progress.is_file():
            return None
        with progress.open("rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            truncated = size > CURVE_READ_LIMIT
            if truncated:
                stream.seek(size - CURVE_READ_LIMIT)
            lines = stream.read(CURVE_READ_LIMIT).splitlines()
    except OSError:
        return None
    if truncated and lines:
        lines = lines[1:]
    points = []
    for line in lines:
        try:
            rec = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(rec, dict):
            continue
        step, loss = rec.get("step"), rec.get("loss")
        if type(step) is int and 0 <= step <= 10**12 and _finite(loss):
            points.append((step, loss))
    if not points:
        return None
    return dict(metric="loss", kind="step", points=_subsample(points))


def _read_curve(root, progress):
    try:
        mirror = resolve_within(root, "mirror")
    except Error:
        return None
    metrics = _find_metrics_csv(mirror)
    if metrics is not None:
        curve = _read_csv_curve(metrics)
        if curve is not None:
            return curve
    return _read_progress_curve(progress)


def _training(root, path, state):
    phase = state["phase"]
    status = {"placing": "queued", "pending": "queued", "placement_failed": "failed",
              "verified": "cleanup", "failed": "cleanup"}.get(phase, phase)
    if phase == "clean":
        status = {0: "completed", None: "unknown"}.get(state.get("exit_code"), "failed")
    result = dict(status=status, stage="training", heartbeat=_stamp(path))
    progress = resolve_within(root, "mirror", "progress.jsonl")
    if phase in ("running", "verified", "failed", "clean"):
        curve = _read_curve(root, progress)
        if curve is not None:
            result["curve"] = curve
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
